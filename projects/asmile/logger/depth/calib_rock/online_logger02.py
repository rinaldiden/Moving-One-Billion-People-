#!/usr/bin/env python3
"""
online_logger02.py - PROVA ONLINE col montaggio ROVINATO APPOSTA (logger02, 07/12).

PARTE 1 (gemello): la camera destra viene ruotata di 0.1-0.5 gradi (pitch, roll, yaw separati e insieme) rispetto alla calib verde;
  il gemello rende le scene da strada (piani texturizzati) e il software online (online.py) parte dalla calib verde, che ORA e' sbagliata.
  Si misura, contro la VERITA' del gemello: rotazione residua (pitch/yaw/roll in gradi) prima e dopo, dy p95 per zona, errore di depth
  per zona e distanza. Due candidati: (a) COMPLETO = dy + moto + ruota (come #001; la ruota BLE di logger02 il 07/12 NON era connessa:
  qui il ds e' simulato con errore dell'encoder), (b) SOLO-dy = pitch/roll dal vincolo epipolare, yaw e scala lasciati al nominale.
PARTE 2 (giro vero): fotogrammi VERI del giro 07/12 ri-rettificati con una calib perturbata (stessa rotazione); lo scarto verticale
  misurato (depth_giro.misura_dy) deve ritrovare l'iniezione per pitch e roll; per lo yaw si dice cosa si vede e cosa no.
Uso: online_logger02.py gemello|giro --frames <cartella npy> --out file.json
"""
import argparse
import json
import os
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
DEPTH = os.path.dirname(HERE)
ASMILE = os.path.dirname(os.path.dirname(DEPTH))
sys.path.insert(0, HERE)
sys.path.insert(0, DEPTH)
os.environ.setdefault("CALIB_ROCK_PROFILO", "logger02")
CALIB = os.path.join(DEPTH, "calib_logger02.20261206.json")

# (nome, (rx pitch, ry yaw, rz roll) gradi della camera destra rispetto alla calib verde)
CASI = [("pitch +0.1", (0.1, 0, 0)), ("pitch +0.3", (0.3, 0, 0)), ("pitch -0.5", (-0.5, 0, 0)),
        ("roll +0.1", (0, 0, 0.1)), ("roll -0.3", (0, 0, -0.3)), ("roll +0.5", (0, 0, 0.5)),
        ("yaw +0.1", (0, 0.1, 0)), ("yaw +0.3", (0, 0.3, 0)), ("yaw -0.5", (0, -0.5, 0)),
        ("insieme +0.3/-0.3/+0.3", (0.3, -0.3, 0.3)), ("insieme -0.5/+0.5/+0.5", (-0.5, 0.5, 0.5))]
SEED0 = 20290700


def residuo_rot_deg(inst, cal):
    """Rotazione residua fra i frame rettificati dalla calib `cal` quando la verita' e' `inst`: deve essere l'identita' (pitch, yaw, roll in gradi)."""
    r = cal.rectify(alpha=0)
    M = r["R2"] @ inst.R @ r["R1"].T
    return np.degrees(cv2.Rodrigues(M)[0].ravel()).round(3).tolist()


def riassunto(ev, gate):
    dy = [x for x in ev["dy_p95"] if x is not None]
    d = ev["depth"]
    cella = lambda zn, Z: (None if d[zn][str(Z)] is None else round(d[zn][str(Z)]["med"], 2))
    p95 = lambda zn, Z: (None if d[zn][str(Z)] is None else round(d[zn][str(Z)]["p95abs"], 2))
    return dict(dy_p95_max_px=round(max(dy), 2) if dy else None, dy_p95_per_zona=[None if x is None else round(x, 2) for x in ev["dy_p95"]],
                err_medio_p95=round(gate.summary_err(ev), 2),
                centro_med_pct={str(Z): cella("centro", Z) for Z in (2.0, 5.0, 10.0, 20.0)},
                centro_p95abs_pct={str(Z): p95("centro", Z) for Z in (2.0, 5.0, 10.0, 20.0)},
                peggior_bordo_p95abs_5m=max([p95(zn, 5.0) or 0 for zn in gate.ZNAME if zn != "centro"]))


def parte_gemello(out_path, only=None):
    import twin, render, sim_drive, online, gate
    cv2.setNumThreads(2)
    res = []
    for k, (nome, rot) in enumerate(CASI):
        if only is not None and k not in only:
            continue
        t0 = time.time()
        seed = SEED0 + k
        rng = np.random.default_rng(seed)
        inst, nom = twin.make_instance(CALIB, seed, 0.0, lens_var=False, extra_rot_deg=rot)
        tex = render.scene_textures(rng)
        tr = sim_drive.simulate_segments(inst, rng, [0, 3, 6], [1.2, 1.4, 1.0], tex)
        ho = sim_drive.simulate_segments(inst, rng, [9, 12], [1.3, 1.1], tex)
        rep = online.online_correct(nom, tr, ho, inst.profile)
        cand_full = rep["candidato"]
        # (b) solo-dy: pitch/roll (+ty,tz) dall'epipolare, yaw 0 e scala 1
        cand_dy = None
        w0 = rep.get("w0_epipolare_deg")
        if w0 is not None:
            g = np.r_[np.radians(w0[0]), 0.0, np.radians(w0[2]), w0[3], w0[4]]
            cand_dy = online.apply_correction(nom, g, 1.0)
        r = dict(caso=nome, rot_iniettata_deg=rot, seed=seed, secondi=None,
                 accettata_completo=bool(rep["accettata"]), motivi=rep["motivi"][:3], w0_epipolare_deg=w0,
                 stima_completo=rep.get("stima", {}).get("w_deg") if rep.get("stima") else None,
                 stima_kappa=rep.get("stima", {}).get("kappa") if rep.get("stima") else None,
                 prima=dict(rot_residua_deg=residuo_rot_deg(inst, nom), **riassunto(gate.truth_eval(inst, nom), gate)),
                 dopo_completo=dict(rot_residua_deg=residuo_rot_deg(inst, cand_full), **riassunto(gate.truth_eval(inst, cand_full), gate)))
        if cand_dy is not None:
            r["dopo_solo_dy"] = dict(rot_residua_deg=residuo_rot_deg(inst, cand_dy), **riassunto(gate.truth_eval(inst, cand_dy), gate))
        r["secondi"] = round(time.time() - t0)
        res.append(r)
        print(nome, "prima", r["prima"]["rot_residua_deg"], r["prima"]["dy_p95_max_px"], "| completo(acc %s)" % r["accettata_completo"],
              r["dopo_completo"]["rot_residua_deg"], r["dopo_completo"]["dy_p95_max_px"], "| solo-dy",
              (r.get("dopo_solo_dy") or {}).get("rot_residua_deg"), (r.get("dopo_solo_dy") or {}).get("dy_p95_max_px"), r["secondi"], "s", flush=True)
        json.dump(res, open(out_path, "w"), indent=1, default=float)
    return res


def parte_giro(frames_dir, out_path, npairs=40):
    import glob
    sys.path.insert(0, os.path.join(ASMILE, "logger02"))
    import depth_giro as dg
    from stereo_common import Calib
    SP = os.path.dirname(os.path.abspath(out_path))
    A = sorted(glob.glob(os.path.join(frames_dir, "*_A.npy")))
    pick = A[::max(1, len(A) // npairs)][:npairs]
    FA, FB, num = {}, {}, []
    for fa in pick:
        n = int(os.path.basename(fa)[:6])
        FA[n] = (0, np.load(fa))
        FB[n] = (0, np.load(fa.replace("_A", "_B")))
        num.append(n)
    base = json.load(open(CALIB))
    cal0 = Calib.load(CALIB)

    def misura(rot):
        c = dict(base)
        R = twin_rot(rot) @ np.array(base["R"], float)
        c["R"] = R.tolist()
        p = os.path.join(SP, "_calib_pert_tmp.json")
        json.dump(c, open(p, "w"))
        m1, m2, f, B, cx, cy, d0, h = dg.mappe(p)
        co, n, res = dg.misura_dy(FA, FB, num, m1[0], m1[1], m2[0], m2[1])
        return dict(a_px=round(float(co[0]), 3), b_px=round(float(co[1]), 3), c_px=round(float(co[2]), 3), n=n, residuo_px=round(res, 3), f_rett=round(f, 1))

    def twin_rot(rot):
        return cv2.Rodrigues(np.radians(np.asarray(rot, float)).reshape(3, 1))[0]

    t0 = time.time()
    r0 = misura((0, 0, 0))
    print("calib verde (nessuna perturbazione):", r0, round(time.time() - t0), "s", flush=True)
    out = dict(coppie=len(num), senza_perturbazione=r0, casi=[])
    for nome, rot in CASI:
        r = misura(rot)
        f = r0["f_rett"]
        da, db, dc = r["a_px"] - r0["a_px"], r["b_px"] - r0["b_px"], r["c_px"] - r0["c_px"]
        att_a = f * np.tan(np.radians(rot[0]))        # pitch: spostamento verticale uniforme (px)
        att_b = 640.0 * np.tan(np.radians(rot[2]))     # roll: rampa con x (px al bordo)
        # il segno della convenzione si legge dal confronto: si riporta anche il valore firmato
        r.update(nome=nome, rot_iniettata_deg=rot, delta_a_px=round(da, 3), delta_b_px=round(db, 3), delta_c_px=round(dc, 3),
                 atteso_pitch_px=round(float(att_a), 3), atteso_roll_bordo_px=round(float(att_b), 3),
                 pitch_ritrovato_deg=round(float(np.degrees(np.arctan(da / f))), 3), roll_ritrovato_deg=round(float(np.degrees(np.arctan(db / 640.0))), 3))
        out["casi"].append(r)
        print(nome, "da %.2f db %.2f dc %.2f | pitch ritrovato %.3f roll ritrovato %.3f (iniettati %s)" % (da, db, dc, r["pitch_ritrovato_deg"], r["roll_ritrovato_deg"], rot), flush=True)
        json.dump(out, open(out_path, "w"), indent=1, default=float)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parte", choices=["gemello", "giro"])
    ap.add_argument("--frames")
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    if a.parte == "gemello":
        parte_gemello(a.out, None if a.only is None else [int(x) for x in a.only.split(",")])
    else:
        parte_giro(a.frames, a.out)
