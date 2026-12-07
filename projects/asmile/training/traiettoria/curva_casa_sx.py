#!/usr/bin/env python3
"""curva_casa_sx.py — la curva a SINISTRA di 90 gradi ~100 m dopo casa, prima della piazza (Daniele 02/12: prova di sterzo
del 03/12). Per ogni giro di #001 che parte da casa: dalla partenza (primo tratto in moto) integra l'imbardata (IMU gz,
+ = sinistra) sulla distanza (ruota) e trova la prima svolta a sinistra di 60-120 gradi entro 300 m. Per la curva: posizione
GPS, distanza dalla partenza, velocita', angolo di sterzo (encoder piantone, epoca sterzo del file via sterzo_calib; calib 13/11: centro 4112, 0,02197 gradi/step,
cresce verso DESTRA), velocita' di sterzata, durata. Uscita: tabella + json per la prova (training/traiettoria/curva_casa_sx.json).
Uso: python3 training/traiettoria/curva_casa_sx.py [sensori*.csv ...]  (default: tutti i file sensori dal 13/11)
"""
import csv, glob, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SENS = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_sensors", "sensors")
M_COUNT = 2.1219e-05
sys.path.insert(0, os.path.join(ROOT, "pi", "steering"))
import sterzo_calib as SC   # noqa: E402  sterzo in gradi (+ destra) con centro e VERSO dell'epoca del file (07/12)


def leggi(p):
    T, S, W, G, LA, LO, FX = [], [], [], [], [], [], []
    with open(p) as f:
        for x in csv.DictReader(f):
            try:
                t = int(x["t_ms"]) / 1000; s = float(x["enc_steer_raw"]); w = float(x["enc_wheel_cum"]); g = float(x["imu_gz_dps"])
            except (ValueError, TypeError, KeyError):
                continue
            T.append(t); S.append(s); W.append(w); G.append(g)
            try:
                LA.append(float(x["gps_lat"])); LO.append(float(x["gps_lon"])); FX.append(int(float(x["gps_fix"] or 0)))
            except (ValueError, TypeError, KeyError):
                LA.append(np.nan); LO.append(np.nan); FX.append(0)
    return [np.array(a) for a in (T, S, W, G, LA, LO, FX)]


def curva(p):
    T, S, W, G, LA, LO, FX = leggi(p)
    if len(T) < 1000:
        return None
    dist = (W - W[0]) * M_COUNT
    v = np.gradient(dist, T)
    vs = np.convolve(v, np.ones(25) / 25, "same")
    mv = np.nonzero(vs > 1.0)[0]
    if not len(mv):
        return None
    i0 = mv[0]                                            # partenza
    bias = np.median(G[max(0, i0 - 500):i0]) if i0 > 50 else 0.0
    yaw = np.concatenate([[0], np.cumsum((G[1:] - bias) * np.diff(T))])
    sel = np.nonzero((dist - dist[i0] > 0) & (dist - dist[i0] < 300))[0]
    if len(sel) < 100:
        return None
    # finestra mobile di 25 m: svolta = variazione di imbardata
    for k in sel:
        j = np.searchsorted(dist, dist[k] + 25)
        if j >= len(T):
            break
        dy = yaw[j] - yaw[k]
        if 60 <= dy <= 130:                               # + = sinistra
            seg = slice(k, j)
            st = SC.gradi(S[seg], SC.calib_file(p, raw_sessione=S))   # + = destra, epoca sterzo del file
            sv = np.gradient(st, T[seg])
            ia = k + int(np.argmin(st))                   # punto di massimo sterzo a sinistra
            la, lo = LA[ia], LO[ia]
            return dict(file=os.path.basename(p), distanza_da_partenza_m=round(float(dist[k] - dist[i0]), 1),
                        imbardata_deg=round(float(dy), 1), durata_s=round(float(T[j] - T[k]), 1),
                        v_media_kmh=round(float(np.mean(vs[seg]) * 3.6), 1), v_min_kmh=round(float(np.min(vs[seg]) * 3.6), 1),
                        sterzo_max_sx_deg=round(float(-st.min()), 1), sterzo_vel_max_dps=round(float(np.abs(sv).max()), 1),
                        sterzo_vel_p90_dps=round(float(np.percentile(np.abs(sv), 90)), 1),
                        gps=[round(float(la), 6), round(float(lo), 6)] if np.isfinite(la) else None,
                        partenza_gps=[round(float(np.nanmedian(LA[i0:i0 + 50])), 6), round(float(np.nanmedian(LO[i0:i0 + 50])), 6)] if np.isfinite(LA[i0:i0 + 50]).any() else None)
    return None


def main():
    files = sys.argv[1:] or sorted(f for f in glob.glob(os.path.join(SENS, "sensors_*.csv")) if os.path.getsize(f) > 2e6)
    out = []
    for p in files:
        try:
            c = curva(p)
        except Exception as e:                            # file rotto: si salta e si dice
            print(f"{os.path.basename(p)}: errore {e}"); continue
        if c:
            out.append(c); print(json.dumps(c))
    json.dump(out, open(os.path.join(HERE, "curva_casa_sx.json"), "w"), indent=1)
    print(f"{len(out)} giri con la curva a sinistra entro 300 m dalla partenza")


if __name__ == "__main__":
    main()
