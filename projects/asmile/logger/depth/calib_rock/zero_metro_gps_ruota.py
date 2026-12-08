#!/usr/bin/env python3
"""Ruota tarata dal GPS (08/12): su #001 (unico con GPS+encoder nei CSV; i logger HW3 non hanno ne' GPS ne' ruota) distanza GPS = integrale di gps_speed_ms nelle finestre di
30 s in marcia STEADY (mediana > 2 m/s, p10 > 1 m/s, p90-p10 < 1,5 m/s, encoder monotono) contro la variazione di enc_wheel_cum. Ripetibilita' fra sessioni = incertezza della scala della ruota dal GPS.
Uso: zero_metro_gps_ruota.py <cartella _sensors/sensors>  -> stampa e scrive zero_metro_gps_ruota_001.json"""
import csv, glob, json, os, sys
import numpy as np
res = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "sensors_2026*.csv"))):
    t, e, sp = [], [], []
    try:
        for x in csv.DictReader(open(f)):
            if x["gps_speed_ms"] == "" or x["enc_wheel_cum"] == "" or x["gps_fix"] in ("", "0"):
                continue
            t.append(float(x["t_ms"]) / 1000); e.append(float(x["enc_wheel_cum"])); sp.append(float(x["gps_speed_ms"]))
    except Exception:
        continue
    t, e, sp = map(np.array, (t, e, sp))
    if len(t) < 2000:
        continue
    G = E = 0.0; nw = 0
    for s in np.arange(t[0], t[-1] - 30, 30.0):
        m = (t >= s) & (t < s + 30)
        if m.sum() < 200:
            continue
        v = sp[m]
        if np.median(v) < 2.0 or np.percentile(v, 10) < 1.0 or np.percentile(v, 90) - np.percentile(v, 10) > 1.5:
            continue
        de = e[m][-1] - e[m][0]
        if de <= 0 or (np.diff(e[m]) < 0).any():
            continue
        G += float(np.sum(v[:-1] * np.diff(t[m]))); E += de; nw += 1
    if nw >= 2 and E > 0:
        res[os.path.basename(f)] = dict(finestre=nw, dist_gps_m=G, m_per_tick=G / E)
r = np.array([v["m_per_tick"] for v in res.values()]); w = np.array([v["dist_gps_m"] for v in res.values()])
print(len(r), "sessioni; media pesata %.3e; sd fra sessioni %.1f%%; distanza GPS %.0f m" % (np.average(r, weights=w), 100 * np.sqrt(np.cov(r, aweights=w)) / np.average(r, weights=w), w.sum()))
json.dump(res, open("zero_metro_gps_ruota_001.json", "w"), indent=1)
