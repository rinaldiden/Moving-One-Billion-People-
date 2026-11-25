#!/usr/bin/env python3
"""vo_ruota_ble_logger001.py — QUANTO SBAGLIA la velocita' da odometria visiva stereo? Riferimento: ruota BLE CooSpo.
logger02 non ha mai avuto la ruota BLE nei dati scaricati: l'unico riferimento e' asmile-logger001 (stesse OV9281, ma Camarray
SBS 2560x800 su un Pi, base ~216 mm, calib SUA: calib_asmile-logger001.CANDIDATO_20261121.json, fatta il 21/11 = stesso giorno).
Lo STESSO passo di odometria (vo_stereo_logger02.Passo) gira sul giro del 21/11 14:30 (clip_20261121_143032, 36078 fotogrammi =
frames.csv completo) e si confronta con ble_speed_ms (circonferenza 1.576 m misurata col metro, aggiornamento ~1 Hz, ritardo ~0.3 s).
Misura l'errore del METODO + calib di quell'unita'; per logger02 vale come ordine di grandezza (scala logger02 +-3-5% in piu', vedi calib).
Uscite: asmile-loggers/_work/logger02_velocita/vo_logger001_20261121_143032.csv (+ stampa delle statistiche);
        training/set_manovre/errore_vo_ruota_ble_logger001.json (piccolo, su git).
"""
import csv, glob, json, os, subprocess, sys
import cv2, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from logger02_comune import ROOT, WORK
from vo_stereo_logger02 import Passo

LOG = os.path.join(ROOT, "asmile-loggers", "asmile-logger")
PREF = "20261121_143032"; SENS = "20261121_143034"
CAL = os.path.join(ROOT, "logger", "depth", "calib_asmile-logger001.CANDIDATO_20261121.json")
OUT = os.path.join(WORK, f"vo_logger001_{PREF}.csv")
OUTJ = os.path.join(HERE, "errore_vo_ruota_ble_logger001.json")


def ble():
    d = pd.read_csv(os.path.join(LOG, "_sensors", "sensors", f"sensors_{SENS}.csv"), low_memory=False,
                    usecols=["t_ms", "ble_t_ms", "ble_wheel_rev", "ble_wheel_evt", "ble_speed_ms"])
    b = d.dropna(subset=["ble_t_ms"]).drop_duplicates("ble_t_ms")
    return b.ble_t_ms.values / 1000.0, b.ble_speed_ms.values


def vo():
    if os.path.exists(OUT): return pd.read_csv(OUT)
    c = json.load(open(CAL))
    K1, K2, d1, d2 = (np.array(c[k]) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    sz = tuple(c["size"])
    R1, R2, P1, P2, *_ = cv2.stereoRectify(K1, d1, K2, d2, sz, np.array(c["R"]), np.array(c["T"]).reshape(3, 1), flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    m1 = cv2.initUndistortRectifyMap(K1, d1, R1, P1, sz, cv2.CV_32FC1); m2 = cv2.initUndistortRectifyMap(K2, d2, R2, P2, sz, cv2.CV_32FC1)
    P = Passo(float(P1[0, 0]), float(P1[0, 2]), float(P1[1, 2]), float(np.linalg.norm(c["T"])), float(c.get("d0_px") or 0.0))
    fr = pd.read_csv(os.path.join(LOG, "_sensors", "frames", f"clip_{PREF}_frames.csv"))
    tb, vb = ble()
    mov = tb[vb > 0.5]
    t_fr = fr.t_ms.values / 1000.0
    j = np.clip(np.searchsorted(mov, t_fr), 1, len(mov) - 1)
    vicino = np.minimum(np.abs(t_fr - mov[j]), np.abs(t_fr - mov[j - 1])) < 15
    rows, g = [], 0
    for f in sorted(glob.glob(os.path.join(LOG, f"clip_{PREF}_*.h264"))):
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-r", "15", "-i", f, "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
        n = 2560 * 800
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n: break
            if g < len(fr) and vicino[g]:
                im = np.frombuffer(buf, np.uint8).reshape(800, 2560)
                L = cv2.remap(im[:, :1280], *m1, cv2.INTER_LINEAR); R_ = cv2.remap(im[:, 1280:], *m2, cv2.INTER_LINEAR)
                rows.append(P.step(int(fr.t_ms.values[g]) * 1000, L, R_))
            else:
                P.prev = None
            g += 1
        p.wait()
    d = pd.DataFrame(rows); d.to_csv(OUT, index=False)
    print("fotogrammi elaborati", len(d), "di", g)
    return d


def main():
    d = vo()
    tb, vb = ble()
    c = np.sqrt(d.cx**2 + d.cy**2 + d.cz**2); w = np.sqrt(d.wx**2 + d.wy**2 + d.wz**2)
    rip = (c < 3e-4) & (w < 3e-5)            # fotogramma RIPETUTO nel video (immagine identica: moto esattamente zero)
    s = d[(d.modo == "stereo") & ~rip].copy()
    s["t"] = s.t_us / 1e6
    s["v"] = np.sqrt(s.cx**2 + s.cy**2 + s.cz**2) / s.dt_s
    s = s.set_index(pd.to_datetime(s.t, unit="s"))
    v1 = s.v.rolling("1s", center=True).median().values; t = s.t.values
    # ritardo del BLE: massima correlazione (non dipende dalla scala)
    best = None
    for lag in np.arange(-1.0, 2.01, 0.05):
        vbi = np.interp(t + lag, tb, vb); m = (vbi > 1.5) & np.isfinite(v1)
        cc = np.corrcoef(v1[m], vbi[m])[0, 1]
        if best is None or cc > best[1]: best = (lag, cc)
    lag = best[0]
    vbi = np.interp(t + lag, tb, vb)
    m = (vbi > 1.5) & np.isfinite(v1)
    r = v1[m] / vbi[m]; e = v1[m] - vbi[m]
    # una sola scala k, fittata su blocchi di 60 s PARI e provata sui DISPARI (e viceversa)
    blk = (t[m] // 60).astype(int) % 2
    test = {}
    for fit in (0, 1):
        k = np.median(vbi[m][blk == fit] / v1[m][blk == fit])
        et = k * v1[m][blk != fit] - vbi[m][blk != fit]
        test[f"fit_{'pari' if fit == 0 else 'dispari'}"] = dict(k=round(float(k), 3), n=int((blk != fit).sum()),
            errore_assoluto_mediano_ms=round(float(np.median(np.abs(et))), 2), errore_p95_ms=round(float(np.percentile(np.abs(et), 95)), 2),
            errore_relativo_mediano=round(float(np.median(np.abs(et) / vbi[m][blk != fit])), 3))
    out = dict(
        riferimento="ruota BLE CooSpo su asmile-logger001, circonferenza 1.576 m (metro 10 giri), giro 21/11 14:30; BLE coerente coi giri ruota",
        video=f"clip_{PREF} (36078 fotogrammi = frames.csv completo; decodifica con -r 15: lo stream ha timestamp a 1.2 MHz)", calib=os.path.basename(CAL),
        metodo="vo_stereo_logger02.Passo (stesso codice di logger02), VO mediana su 1 s vs BLE interpolato; scartati i fotogrammi ripetuti",
        fotogrammi_ripetuti_frazione=round(float(rip.mean()), 3),
        ritardo_ble_s=round(float(lag), 2), corr_vo_ble=round(float(best[1]), 3), secondi_confronto=round(float(m.sum()) / 15.0, 1),
        GREZZO=dict(rapporto_vo_su_ble_mediano=round(float(np.median(r)), 3), rapporto_p10_p90=[round(float(x), 3) for x in np.percentile(r, [10, 90])],
                    errore_assoluto_mediano_ms=round(float(np.median(np.abs(e))), 2), errore_p95_ms=round(float(np.percentile(np.abs(e), 95)), 2),
                    per_fascia={f"{a}-{b} m/s": round(float(np.median(r[(vbi[m] >= a) & (vbi[m] < b)])), 3) if ((vbi[m] >= a) & (vbi[m] < b)).sum() > 20 else None
                                for a, b in ((1.5, 3), (3, 5), (5, 7))}),
        DOPO_UNA_SCALA_tenuta_fuori=test,
        esito="CONFRONTO NON RIUSCITO: nessun errore del metodo misurato",
        lettura=("Su logger001 la VO stereo NON segue la ruota: scala ~2.7 volte troppo piccola e correlazione bassa (vedi corr_vo_ble), anche "
                 "dopo una scala unica tenuta fuori (errore relativo 37-85%). Spostamento per fotogramma ~0.07 m contro ~0.27 m della ruota, "
                 "senza bimodalita' (non sono fotogrammi doppi). Causa piu' probabile: la calib CANDIDATA del 21/11 (gate ROSSO, |dy| stereo ~2 px, "
                 "d0=0 mentre la calib col metro dell'08/11 dava d0=+26 px): la distanza dei punti e' sbagliata e quindi anche lo spostamento. "
                 "NON VERIFICATO. Quindi questo NON e' un errore del metodo applicabile a logger02 (la cui calib ha metro 25/11 +-3% e il "
                 "controllo accelerometro con guadagno ~1). Riferimento diretto su logger02: assente (nessuna ruota BLE nei suoi dati)."))
    json.dump(out, open(OUTJ, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    main()
