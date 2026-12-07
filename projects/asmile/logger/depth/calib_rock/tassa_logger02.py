#!/usr/bin/env python3
"""
tassa_logger02.py - TASSA DI RILEVAZIONE per zona e VALIDAZIONE della fedelta' del gemello di logger02 (critico 07/12).

Il gemello trovava 40,3 corner/vista contro 23,8 del vero (69% contro 37% dei 58,8 corner del tabellone dentro l'immagine):
piu' facile del vero, quindi i falsi candidati di A erano una stima PER DIFETTO. Qui:
 1. si ricostruiscono ESATTAMENTE le 141 viste ferme della calibrazione verde (calib_charuco_dual.views_from_pkl con still 3 px, move 12 px)
    e la divisione fit/scelta/gate (split_three 10 blocchi, guard 1): fit 61, scelta 28, GATE 43 (blocchi [14,27],[70,83],[126,140], uguali al log).
 2. TARATURA (solo viste fit+scelta = 89): deformazione del tabellone (griglia) e tassa di rilevazione per zona 3x3 e camera:
    p = (corner veri rilevati in zona) / (corner rilevati dal gemello in zona), a parita' di posa; il gemello scarta a caso in proporzione.
 3. VALIDAZIONE (le 43 viste del GATE, MAI usate nel fit ne' nella taratura qui): parametri fissati, si confronta resa per zona, scarto corner, residuo.
Dichiarazione: i parametri di blur/rumore (giro 07/12 = dati indipendenti), campo di lente 0,20 px (assunto, non tarato) e deformazione (tarata qui sulle
viste fit+scelta) NON sono mai stati guardati sul blocco GATE.
Uso: CALIB_ROCK_PROFILO=logger02 tassa_logger02.py [--out tassa_detect_logger02.json] [--val-out fedelta_validata_logger02_20261207.json]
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
sys.path.insert(0, HERE)
sys.path.insert(0, DEPTH)
os.environ.setdefault("CALIB_ROCK_PROFILO", "logger02")
import twin, render, autocal  # noqa: E402
import calib_charuco_dual as ccd  # noqa: E402
import fedelta_logger02 as F  # noqa: E402

W, H = twin.W, twin.H
PKL = F.VISTE
K_SHRINK = 30.0


def blocchi():
    b = ccd.make_board("DICT_5X5_1000", 11, 8, 0.05, 0.037)
    views, _ = ccd.views_from_pkl(PKL, b, 12.0, 3.0)
    fit, sel, gate, h = ccd.split_three(views, 10, 1)
    assert len(views) == 141 and len(gate) == 43 and h["hold_view_ranges"] == [[14, 27], [70, 83], [126, 140]], "non riproduce la calibrazione verde"
    return fit, sel, gate


def thin(d, ptab, cam, rng):
    """Scarta a caso i corner del gemello con la tassa della zona (p = prob. di TENERE)."""
    if d is None or ptab is None:
        return d
    z = ccd.zone_of(d["img"])
    keep = rng.random(len(z)) < np.asarray(ptab[cam])[z]
    if keep.sum() < 6:
        return None
    return dict(ids=d["ids"][keep], obj=d["obj"][keep], img=d["img"][keep])


def eval_views(views, bend, ptab=None, seed=11, noise=None, blur=None):
    cal = twin.nominal_calib(F.CALIB, "logger02")
    inst, _ = twin.make_instance(F.CALIB, 0, 0.0, lens_var=False, unit="logger02")
    board = render.make_board(F.BOARD)
    det = autocal.make_detector(board)
    allc = board.getChessboardCorners().reshape(-1, 3)
    rng = np.random.default_rng(seed)
    acc = {c: dict(vis=np.zeros(9), real=np.zeros(9), tw=np.zeros(9), tw_keep=np.zeros(9)) for c in (0, 1)}
    sc = {c: [[] for _ in range(9)] for c in (0, 1)}
    rr = {c: [[] for _ in range(9)] for c in (0, 1)}
    rt = {c: [[] for _ in range(9)] for c in (0, 1)}
    nv = 0
    det_tw = 0
    per_view_real, per_view_tw = [], []
    for v in views:
        L, R = v["L"], v["R"]
        if L is None or R is None:
            continue
        oL, oR = L["obj"].astype(np.float64), R["obj"].astype(np.float64)
        jp = F.joint_pose(oL, L["img"].astype(np.float64), oR, R["img"].astype(np.float64), cal)
        if jp is None:
            continue
        rv, tv, _ = jp
        nv += 1
        m1, m2 = F.project_both(allc.astype(np.float64), rv, tv, cal)
        pl = render.board_plane(F.BOARD, rv, tv)
        e = rng.uniform(0.85, 1.1)
        pvr = pvt = 0
        for ci, (real, mm) in enumerate(((L, m1), (R, m2))):
            inside = (mm[:, 0] >= 0) & (mm[:, 0] < W) & (mm[:, 1] >= 0) & (mm[:, 1] < H)
            acc[ci]["vis"] += np.bincount(ccd.zone_of(mm[inside]), minlength=9)
            acc[ci]["real"] += np.bincount(ccd.zone_of(real["img"]), minlength=9)
            im = render.render(inst, ci + 1, [pl], rng, exposure=e, bend_mm=bend, noise=noise, blur=blur)
            d = autocal._detect(det, board, im)
            if d is not None:
                acc[ci]["tw"] += np.bincount(ccd.zone_of(d["img"]), minlength=9)
            d = thin(d, ptab, ci, rng)
            pvr += len(real["ids"])
            if d is None:
                continue
            det_tw += 1
            pvt += len(d["ids"])
            acc[ci]["tw_keep"] += np.bincount(ccd.zone_of(d["img"]), minlength=9)
            com, ia, ib = np.intersect1d(real["ids"], d["ids"], return_indices=True)
            if len(com) < 8:
                continue
            pr, pt = real["img"][ia].astype(float), d["img"][ib].astype(float)
            z = ccd.zone_of(pr)
            mc = F.project_both(allc[com].astype(np.float64), rv, tv, cal)[ci]
            s = np.linalg.norm(pr - pt, axis=1)
            er, et = np.linalg.norm(pr - mc, axis=1), np.linalg.norm(pt - mc, axis=1)
            for j in range(len(com)):
                sc[ci][z[j]].append(s[j]); rr[ci][z[j]].append(er[j]); rt[ci][z[j]].append(et[j])
        per_view_real.append(pvr / 2.0)
        per_view_tw.append(pvt / 2.0)
    allv = lambda dd: np.concatenate([np.asarray(x) for c in (0, 1) for x in dd[c] if len(x)])
    return dict(viste=nv, rilevazioni_gemello=f"{det_tw}/{2 * nv}",
                corner_per_vista=dict(vero=float(np.mean(per_view_real)), gemello=float(np.mean(per_view_tw))),
                zona=dict(visibili_per_vista=[[round(float(x) / nv, 2) for x in acc[c]["vis"]] for c in (0, 1)],
                          vero_per_vista=[[round(float(x) / nv, 2) for x in acc[c]["real"]] for c in (0, 1)],
                          gemello_nativo_per_vista=[[round(float(x) / nv, 2) for x in acc[c]["tw"]] for c in (0, 1)],
                          gemello_dopo_tassa_per_vista=[[round(float(x) / nv, 2) for x in acc[c]["tw_keep"]] for c in (0, 1)]),
                scarto_mediana=float(np.median(allv(sc))), scarto_p95=float(np.percentile(allv(sc), 95)),
                residuo_vero_p50=float(np.median(allv(rr))), residuo_vero_rms=float(np.sqrt(np.mean(allv(rr) ** 2))),
                residuo_gemello_p50=float(np.median(allv(rt))), residuo_gemello_rms=float(np.sqrt(np.mean(allv(rt) ** 2))),
                scarto_per_zona_p50=[[None if not x else round(float(np.median(x)), 3) for x in sc[c]] for c in (0, 1)],
                _acc={c: {k: v.tolist() for k, v in acc[c].items()} for c in (0, 1)})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, "tassa_detect_logger02.json"))
    ap.add_argument("--val-out", default=os.path.join(HERE, "fedelta_validata_logger02_20261207.json"))
    ap.add_argument("--bends", default="0.3,0.5,0.7")
    a = ap.parse_args()
    fit, sel, gate = blocchi()
    tune = fit + sel
    t0 = time.time()
    # 1) deformazione: sul blocco di taratura (fit+scelta), residuo del gemello vs vero
    grid = {}
    sub = tune[::2]
    for b in [float(x) for x in a.bends.split(",")]:
        r = eval_views(sub, b)
        grid[b] = (r["residuo_gemello_p50"], r["residuo_gemello_rms"], r["residuo_vero_p50"], r["residuo_vero_rms"])
        print("bend", b, "residuo gemello p50/rms %.3f/%.3f  vero %.3f/%.3f" % grid[b], round(time.time() - t0), "s", flush=True)
    best = min(grid, key=lambda b: abs(grid[b][0] - grid[b][2]) + abs(grid[b][1] - grid[b][3]))
    print("bend scelto sulla taratura:", best, flush=True)
    # 2) tassa per zona sulle viste fit+scelta
    r = eval_views(tune, best)
    p = []
    for c in (0, 1):
        real = np.array(r["_acc"][c]["real"]); tw = np.array(r["_acc"][c]["tw"])
        # restringimento verso la resa globale della camera (K_SHRINK corner di prior): le zone con pochi corner (alto-sx di A: 1 vero su 14 del gemello)
        # non danno una tassa affidabile (1/14 = 0,07 azzerava ogni copertura: statistica, non fisica)
        glob = real.sum() / tw.sum()
        p.append([float(min(1.0, (real[z] + K_SHRINK * glob) / (tw[z] + K_SHRINK))) for z in range(9)])
    tab = dict(descrizione="p = probabilita' di TENERE un corner del gemello, per camera (0=A sinistra, 1=B destra) e zona 3x3; taratura SOLO su viste fit+scelta (89) della calib verde",
               p_tenere=p, bend_mm=best, viste_taratura=r["viste"], corner_per_vista_taratura=r["corner_per_vista"],
               visibili_per_vista=r["zona"]["visibili_per_vista"], vero_per_vista=r["zona"]["vero_per_vista"], gemello_nativo_per_vista=r["zona"]["gemello_nativo_per_vista"])
    json.dump(tab, open(a.out, "w"), indent=1)
    print("tassa", json.dumps(p), flush=True)
    # 3) validazione sul GATE (parametri fissati)
    v = eval_views(gate, best, ptab=p, seed=4243)
    v0 = eval_views(gate, best, ptab=None, seed=4243)
    out = dict(nota="VALIDAZIONE su 43 viste GATE (mai usate ne' nel fit della calib verde ne' nella taratura). Parametri fissati: bend %.2f mm, tassa per zona da fit+scelta, blur/rumore da giro 07/12, campo lente 0.20 px assunto." % best,
               griglia_bend_taratura={str(k): v_ for k, v_ in grid.items()}, bend_scelto=best,
               gate_con_tassa={k: x for k, x in v.items() if k != "_acc"}, gate_senza_tassa={k: x for k, x in v0.items() if k != "_acc"},
               taratura_corner_per_vista=r["corner_per_vista"], secondi=round(time.time() - t0))
    json.dump(out, open(a.val_out, "w"), indent=1)
    print(json.dumps(out["gate_con_tassa"]["corner_per_vista"]), json.dumps({k: out["gate_con_tassa"][k] for k in ("scarto_mediana", "scarto_p95", "residuo_vero_p50", "residuo_gemello_p50", "residuo_vero_rms", "residuo_gemello_rms")}))
    print("senza tassa", json.dumps(out["gate_senza_tassa"]["corner_per_vista"]), flush=True)
