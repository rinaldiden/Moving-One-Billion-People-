#!/usr/bin/env python3
"""
nuovo_run.py - Monte Carlo del "set nuovo SENZA scacchiera": lente tipica OV9281 + montaggio nominale + correzione in corsa dal giro.
Per ogni istanza casuale (lenti con tolleranza realistica fra unita' + montaggio +-1 grado + altezza camere) esegue:
  tappa 1: giro 1 -> calibra_in_corsa(nominale) -> VERDE/ROSSO (consegna = candidata se VERDE, altrimenti nominale);
  tappa 2: SPOSTAMENTO del montaggio (0,1-0,5 gradi) -> giro 2 -> calibra_in_corsa(calib consegnata alla tappa 1).
Il GIUDICE e' la verita' del gemello (gate.truth_eval, 2-20 m, 9 zone). Falso VERDE = VERDE ma la verita' non rispetta l'uscita.
Uso: python nuovo_run.py --n 6 --seed0 7000 --workers 2 --out esito_nuovo_dev.json
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

NEGATIVI = [("yaw +0.05", "yaw", 0.05), ("yaw -0.1", "yaw", -0.1), ("yaw +0.15", "yaw", 0.15), ("scala +1.5%", "scala", 0.015), ("scala +2%", "scala", 0.02),
            ("scala +3%", "scala", 0.03)]


def _guasta(C0, kind, val):
    """Calib di partenza con un errore invisibile al dy: rotazione di yaw (gradi) della camera destra, oppure scala della baseline (frazione)."""
    import cv2
    from stereo_common import Calib
    R, T = C0.R.copy(), C0.T.copy()
    if kind == "yaw":
        R = cv2.Rodrigues(np.radians([0, val, 0]).reshape(3, 1))[0] @ R
    else:
        T = T * (1.0 + val)
    return Calib(C0.K1, C0.d1, C0.K2, C0.d2, R, T, size=C0.size, baseline_mm=float(np.linalg.norm(T)) * 1000)


def _relmax(A):
    if not A or A.get("rho_glob") is None:
        return None
    rg = A["rho_glob"]
    v = [abs(A["rho_" + l][j] / rg - 1) + 1.64 * A["sig_" + l][j] for l in ("col", "riga") for j in range(3) if A["rho_" + l][j] is not None]
    return max(v) if v else None


OPZ_NUOVO = dict(libera_e1c=False, griglia_a=30.0, kappa_fisso=1.0)      # baseline misurata col calibro (+-0,5 mm): la scala non si stima dal moto
OPZ_TURNO = dict(forza_k=1.0, forza_a=0.0, liberi=["wx", "wz", "ty", "tz"], libera_e1c=False, griglia_a=15.0, finestra=(0.6, 1.6))
CACHE = os.environ.get("NUOVO_CACHE", "/private/tmp/claude-501/scratch_nuovo/cache")


def _riassunto(ev):
    ok, bad = None, None
    import nuovo_online as NO
    ok, bad = NO.vero(ev)
    ok10, bad10 = NO.vero(ev, max_Z=10.0)
    okc, badc = NO.vero_corridoio(ev)
    cells = {z: [None if ev["depth"][z][str(Z)] is None else round(float(ev["depth"][z][str(Z)]["p95abs"]), 2) for Z in (2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0)] for z in NO.ZNAME}
    return dict(cells=cells, vero_c=bool(okc), peggiori_c=badc[:4], vero=bool(ok), vero_fino_10m=bool(ok10), n_violazioni=len(bad), peggiori=bad[:4], dy_p95=[None if x is None else round(x, 2) for x in ev["dy_p95"]],
                err5=[None if ev["depth"][z]["5.0"] is None else round(ev["depth"][z]["5.0"]["med"], 2) for z in NO.ZNAME],
                err20=[None if ev["depth"][z]["20.0"] is None else round(ev["depth"][z]["20.0"]["med"], 2) for z in NO.ZNAME],
                fuori_dominio=int(sum(ev["fuori_dominio"])))


def task(args):
    tipo, seed, scale, tol_over = args
    import cv2
    cv2.setNumThreads(1)
    import pickle
    import nuovo_acquisisci as NA
    import nuovo_online as NO
    import gate
    t0 = time.time()
    out = dict(tipo=tipo, seed=seed, scale=scale)
    try:
        os.makedirs(CACHE, exist_ok=True)
        fn = os.path.join(CACHE, f"{tipo}_{seed}_{scale}_{json.dumps(tol_over, sort_keys=True) if tol_over else 'std'}.pkl".replace(" ", "").replace('"', "").replace("{", "").replace("}", "").replace(":", "-").replace(",", "_"))
        if os.path.exists(fn):
            d = pickle.load(open(fn, "rb"))
        else:
            d = NA.acquisisci(tipo, seed, scale, fn, tol_over)
        inst, nom = NA.crea_istanza(tipo, seed, scale, tol_over)
        out["meta"] = dict(drot_deg=inst.meta["drot_deg"], h_true=inst.meta["h_true"], h_metro=d["h_metro"], baseline_mm=inst.meta["baseline_mm"],
                           pp1=[float(x) for x in inst.meta["pp1"]], pp2=[float(x) for x in inst.meta["pp2"]], f1=inst.meta["f1"], f2=inst.meta["f2"], shift_deg=d["shift_deg"])
        SOLO = os.environ.get("NUOVO_SOLO_TURNO") == "1"
        ev_nom = gate.truth_eval(inst, nom)
        out["nominale"] = _riassunto(ev_nom)
        # ---- tappa 1
        r1 = NO.calibra_in_corsa(nom, d["segs1"], d["h_metro"], opz=OPZ_NUOVO) if not SOLO else dict(verdetto="NON ESEGUITA", motivi=[], guida=[], candidato=nom, candidata_stimata=None)
        out["t1"] = dict(ver=r1.get("verifica_candidata"), h_ratio_blocchi=r1.get("h_ratio_blocchi"), verdetto=r1["verdetto"], motivi=r1["motivi"][:6], guida=r1["guida"][:4], stima=r1.get("info"), h_ratio=r1.get("h_ratio"))
        ev_stim = gate.truth_eval(inst, r1["candidata_stimata"]) if r1.get("candidata_stimata") is not None else None
        ev1 = gate.truth_eval(inst, r1["candidato"])
        out["t1"]["consegnata"] = _riassunto(ev1)
        out["t1"]["stimata_se_accettata"] = None if ev_stim is None else _riassunto(ev_stim)
        wd, wcell, _ = gate.zone_worsening(ev_nom, ev1)
        out["t1"]["peggior_cella_delta_pct"] = round(float(wd), 3)
        out["t1"]["falso_verde"] = bool(r1["verdetto"] == "VERDE" and not out["t1"]["consegnata"]["vero"])
        out["t1"]["falso_verde_fino_10m"] = bool(r1["verdetto"] == "VERDE" and not out["t1"]["consegnata"]["vero_fino_10m"])
        out["t1"]["vero_verde"] = bool(r1["verdetto"] == "VERDE" and out["t1"]["consegnata"]["vero"])
        if r1.get("candidata_stimata") is not None:
            mk1 = NA.marker_emulati(inst, seed)
            cm1, im1 = NO.fit_marker(r1["candidata_stimata"], mk1)
            if cm1 is not None:
                vm1 = NO.verdetto_dopo(cm1, d["segs1"], d["h_metro"])
                evm1 = gate.truth_eval(inst, cm1)
                out["t1"]["con_marker"] = dict(fit=im1, verdetto=vm1["verdetto"], motivi=vm1["motivi"], consegnata=_riassunto(evm1))
                out["t1"]["con_marker"]["falso_verde"] = bool(vm1["verdetto"] == "VERDE" and not out["t1"]["con_marker"]["consegnata"]["vero"])
        # ---- tappa 2: spostamento di montaggio, parte dalla calib consegnata
        SOLO_T1 = os.environ.get("NUOVO_SOLO_T1") == "1"
        if tipo.startswith("NUOVO") and d.get("segs2") and not SOLO_T1:
            inst2, _ = NA.crea_istanza(tipo, seed, scale, tol_over, extra_rot_deg=np.array(inst.meta["drot_deg"]) + np.array(d["shift_deg"]))
            ev_pre = gate.truth_eval(inst2, r1["candidato"])
            out["t2_prima"] = _riassunto(ev_pre)
            r2 = NO.calibra_in_corsa(r1["candidato"], d["segs2"], d["h_metro"]) if not SOLO else dict(verdetto="NON ESEGUITA", motivi=[], candidato=r1["candidato"])
            ev2 = gate.truth_eval(inst2, r2["candidato"])
            out["t2"] = dict(verdetto=r2["verdetto"], motivi=r2["motivi"][:6], consegnata=_riassunto(ev2))
            wd2, _, _ = gate.zone_worsening(ev_pre, ev2)
            out["t2"]["peggior_cella_delta_pct"] = round(float(wd2), 3)
            out["t2"]["falso_verde"] = bool(r2["verdetto"] == "VERDE" and not out["t2"]["consegnata"]["vero"])
            # ---- prova CENTRALE: l'unita' ha una calib buona (fatta una volta), poi le camere si spostano e la correzione in corsa deve riportarla
            C0 = NA.calib_iniziale(inst, nom)
            ev_c0_prima = gate.truth_eval(inst, C0)
            ev_c0_dopo = gate.truth_eval(inst2, C0)
            r3 = NO.calibra_in_corsa(C0, d["segs2"], d["h_metro"], opz=OPZ_TURNO)
            ev3 = gate.truth_eval(inst2, r3["candidato"])
            ev3s = gate.truth_eval(inst2, r3["candidata_stimata"]) if r3.get("candidata_stimata") is not None else None
            wd3, wc3, _ = gate.zone_worsening(ev_c0_dopo, ev3)
            out["turno"] = dict(ver=r3.get("verifica_candidata"), ver_nom=r3.get("verifica_nominale"), h_ratio_blocchi=r3.get("h_ratio_blocchi"), restringimento=r3.get("restringimento"), verdetto=r3["verdetto"], motivi=r3["motivi"][:6], stima=r3.get("info"), h_ratio=r3.get("h_ratio"),
                                calib_buona_prima_dello_spostamento=_riassunto(ev_c0_prima), dopo_spostamento_senza_correzione=_riassunto(ev_c0_dopo),
                                consegnata=_riassunto(ev3), stimata=None if ev3s is None else _riassunto(ev3s), peggior_cella_delta_pct=round(float(wd3), 3))
            out["turno"]["falso_verde"] = bool(r3["verdetto"] == "VERDE" and not out["turno"]["consegnata"]["vero"])
            out["turno"]["vero_verde"] = bool(r3["verdetto"] == "VERDE" and out["turno"]["consegnata"]["vero"])
            # ---- con 2 MARKER a distanza nota (6,5 e 13 m): yaw e scala fissati dai marker, verdetto dai controlli del giro (indipendenti)
            mk = NA.marker_emulati(inst2, seed)
            if r3.get("candidata_stimata") is not None and os.environ.get("NUOVO_NO_MARKER") != "1":
                cm, im = NO.fit_marker(r3["candidata_stimata"], mk)
                if cm is not None:
                    vm = NO.verdetto_dopo(cm, d["segs2"], d["h_metro"])
                    evm = gate.truth_eval(inst2, cm)
                    out["turno"]["con_marker"] = dict(fit=im, verdetto=vm["verdetto"], motivi=vm["motivi"], rho_glob=vm["rho_glob"], h_ratio=vm["h_ratio"], consegnata=_riassunto(evm))
                    out["turno"]["con_marker"]["falso_verde"] = bool(vm["verdetto"] == "VERDE" and not out["turno"]["con_marker"]["consegnata"]["vero"])
            # ---- casi NEGATIVI: la calib di partenza ha un errore di YAW (d0) o di SCALA che il dy non vede. Deve uscire ROSSO se la verita' viola l'uscita.
            out["neg"] = []
            for nome, kind, val in NEGATIVI:
                C0n = _guasta(C0, kind, val)
                rn = NO.calibra_in_corsa(C0n, d["segs2"], d["h_metro"], opz=OPZ_TURNO)
                evn = gate.truth_eval(inst2, rn["candidata_stimata"]) if rn.get("candidata_stimata") is not None else None
                evi = gate.truth_eval(inst2, C0n)
                A = rn.get("verifica_candidata") or {}
                hb = rn.get("h_ratio_blocchi") or []
                row = dict(nome=nome, verdetto=rn["verdetto"], motivi=rn["motivi"][:3], input_vero=_riassunto(evi)["vero"], input_vero_c=_riassunto(evi)["vero_c"], stimata_vero=None if evn is None else _riassunto(evn)["vero"], stimata_vero_c=None if evn is None else _riassunto(evn)["vero_c"],
                           rho_glob=A.get("rho_glob"), h_med=float(np.median(hb)) if hb else None, relmax=_relmax(A))
                row["falso_verde"] = bool(rn["verdetto"] == "VERDE" and row["stimata_vero"] is False)
                if rn.get("candidata_stimata") is not None and os.environ.get("NUOVO_NO_MARKER") != "1":
                    cm, im = NO.fit_marker(rn["candidata_stimata"], mk)
                    if cm is not None:
                        vm = NO.verdetto_dopo(cm, d["segs2"], d["h_metro"])
                        evm = gate.truth_eval(inst2, cm)
                        row["con_marker"] = dict(a_px=im["a_px"], kappa=im["kappa"], verdetto=vm["verdetto"], vero=_riassunto(evm)["vero"], vero10=_riassunto(evm)["vero_fino_10m"])
                        row["con_marker"]["falso_verde"] = bool(vm["verdetto"] == "VERDE" and not row["con_marker"]["vero"])
                row["cells_stimata"] = None if evn is None else _riassunto(evn)["cells"]
                row["cells_input"] = _riassunto(evi)["cells"]
                out["neg"].append(row)
        out["errore"] = None
    except Exception as e:  # noqa: BLE001
        import traceback
        out["errore"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc()[-1800:]
    out["secondi"] = round(time.time() - t0, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--seed0", type=int, required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--tipi", default="NUOVO_200mm,NUOVO_150mm")
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--tol", default=None, help='json: override tolleranze, es. {"pp_px":40}')
    ap.add_argument("--out", required=True)
    ap.add_argument("--no-marker", action="store_true", help="salta i marker emulati (risparmia tempo)")
    ap.add_argument("--solo-t1", action="store_true", help="solo tappa 1: set nuovo da lente tipica + nominale (senza calib precedente)")
    ap.add_argument("--solo-turno", action="store_true", help="salta tappe 1 e 2 (solo la prova centrale: spostamento in corsa)")
    a = ap.parse_args()
    if a.solo_turno:
        os.environ["NUOVO_SOLO_TURNO"] = "1"
    if a.solo_t1:
        os.environ["NUOVO_SOLO_T1"] = "1"
    if a.no_marker:
        os.environ["NUOVO_NO_MARKER"] = "1"
    assert a.workers <= 2, "Mac: un lavoro pesante alla volta, workers <= 2"
    tol = json.loads(a.tol) if a.tol else None
    tasks = [(t, a.seed0 + i, a.scale, tol) for t in a.tipi.split(",") for i in range(a.n)]
    t0 = time.time()
    rows = []
    with mp.Pool(a.workers) as pool:
        for k, r in enumerate(pool.imap_unordered(task, tasks), 1):
            rows.append(r)
            print(f"  {k}/{len(tasks)} {r['tipo']} {r['seed']} {r['secondi']}s err={r.get('errore')}", flush=True)
    rows.sort(key=lambda r: (r["tipo"], r["seed"]))
    json.dump(dict(args=vars(a), secondi=round(time.time() - t0), righe=rows), open(a.out, "w"), indent=1, default=float)
    print("fatto", round(time.time() - t0), "s ->", a.out)


if __name__ == "__main__":
    main()
