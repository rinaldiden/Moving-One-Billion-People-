#!/usr/bin/env python3
"""sync_ab_logger02.py — SCARTO TEMPORALE VERO fra le esposizioni di A (sinistra) e B (destra), misurato dalle immagini.
I frames.csv dicono quanto la B CREDE di essere allineata (t_a_us, scarto ~0.02 ms): prima del fix firmware del 23/11 19:47
il rapporto calib diceva "0-30 ms". Se la B scatta dt dopo la A mentre la bici imbarda a w rad/s, TUTTE le disparita'
si spostano di f*w*dt pixel (rotazione pura fra le due esposizioni): il fondo lontano (disparita' ~d0) lo mostra bene.
Metodo: fotogrammi in moto con imbardata, SGBM a meta' risoluzione, 5o percentile delle disparita' valide (= fondo lontano),
regressione robusta contro w_y camera dal giroscopio (assi da assi_imu_logger02.json). dt = pendenza / f.
Uscita: training/set_manovre/sync_ab_logger02.json (una voce per sessione).
"""
import json, os, sys
import cv2, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from logger02_comune import *
from vo_stereo_logger02 import Sorgente, SGBM
from assi_imu_logger02 import Integrale

OUTJ = os.path.join(HERE, "sync_ab_logger02.json")


def misura(pref, A, max_frames=1500):
    vo = pd.read_csv(os.path.join(WORK, f"vo_{pref}.csv"))
    s = next((x for x in A["sessioni"] if x["sessione"] == pref and "R_imu_to_cam_rett_sx" in x), None)
    Ric = np.array(s["R_imu_to_cam_rett_sx"] if s else A["R_imu_to_cam_rett_sx"])
    off = s["offset_s"] if s else A["offset_temporale_s"]["valore"]
    bias = np.array(s["bias_gyro_dps"]) if s else np.zeros(3)
    X = imu(pref); t = X[:, 0] / 1e6
    Ig = Integrale(t, np.radians(X[:, 4:7] - bias) @ Ric.T)
    FA, clA = frames(pref, "A"); pb = abbina_B(pref, FA); FB, clB = frames(pb, "B")
    idxB, dtB = coppie(FA, FB, 5000)
    size = probe_size(clA[0]); S = rettifica(load_calib(calib_per(pref)[0], size))
    # fotogrammi con imbardata visiva apprezzabile + altrettanti dritti, in ordine
    v = vo[(vo.modo == "stereo") & vo.dt_s.notna()].copy()
    w = np.abs(v.wy / v.dt_s)
    cand = v[(w > 0.15)].t_us.values.tolist() + v[(w < 0.03)].t_us.values[::4].tolist()
    cand = np.array(sorted(set(cand)))
    if len(cand) > max_frames: cand = cand[np.linspace(0, len(cand) - 1, max_frames).astype(int)]
    kk = np.searchsorted(FA[:, 0], cand)
    SA, SB = Sorgente(clA, size), Sorgente(clB, probe_size(clB[0]))
    rows = []
    for k in kk:
        if k >= len(FA) or idxB[k] < 0: continue
        ia = SA.get(FA[k, 3], FA[k, 2]); jb = idxB[k]; ib = SB.get(FB[jb, 3], FB[jb, 2])
        if ia is None or ib is None: continue
        L = cv2.remap(ia, *S["m1"], cv2.INTER_LINEAR); R_ = cv2.remap(ib, *S["m2"], cv2.INTER_LINEAR)
        D = SGBM.compute(cv2.pyrDown(L), cv2.pyrDown(R_)).astype(np.float32) / 16.0
        d = D[D > 0.5]
        if len(d) < 2000: continue
        tf = FA[k, 0] / 1e6 + off
        wy = float(Ig.media(np.array([tf - 0.03]), np.array([tf + 0.03]))[0, 1])
        rows.append((wy, 2 * float(np.percentile(d, 5))))
    a = np.array(rows)
    if len(a) < 100: return dict(sessione=pref, errore="pochi fotogrammi")
    # regressione robusta (Theil-Sen su campione)
    from scipy.stats import theilslopes
    sl, ic, lo, hi = theilslopes(a[:, 1], a[:, 0])
    f = S["f"]
    return dict(sessione=pref, sessione_B=pb, n=len(a), firmware_dopo_fix=bool(name_ep(pref) >= datetime.datetime.fromisoformat("2026-11-23T19:47").timestamp()),
                pendenza_px_per_rad_s=round(sl, 2), dt_ms=round(1000 * sl / f, 1), dt_ms_ic95=[round(1000 * lo / f, 1), round(1000 * hi / f, 1)],
                fondo_disparita_px_a_imbardata_zero=round(ic, 2), scarto_csv_b_dt_us_mediano=round(float(np.nanmedian(np.abs(dtB[idxB >= 0]))), 1))


if __name__ == "__main__":
    import datetime
    A = json.load(open(os.path.join(HERE, "assi_imu_logger02.json")))
    old = json.load(open(OUTJ)) if os.path.exists(OUTJ) else {}
    for p in sys.argv[1:]:
        r = misura(p, A); old[p] = r; print(r, flush=True)
    old["_nota"] = ("dt>0 = la B espone DOPO la A (segno da verificare con il controllo dopo-fix ~0). Spostamento disparita' = f*w*dt; "
                    "con |dt|>5 ms e imbardata 20 gradi/s l'errore sul fondo supera 2 px: la stereo in curva non vale.")
    json.dump(old, open(OUTJ, "w"), indent=1, ensure_ascii=False)
