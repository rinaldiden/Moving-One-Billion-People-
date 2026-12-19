#!/usr/bin/env python3
"""rigioca_verso_sterzo_v1210.py — v1.2.10 (D049, 19/12): rigioca il controllo encoder/giroscopio dello sterzo (controllo_sterzo.py
dell'albero indicato, lo stesso codice del Pi) su un sensors_*.csv di #001, convertendo l'AMT22 in gradi di manubrio con la calib
data (steering_limits). Serve a provare che col verso corretto (sale verso SX) il guadagno encoder/giroscopio e' POSITIVO e che
non scattano encoder_saltato / non_segue falsi.

Uso: python3 rigioca_verso_sterzo_v1210.py <albero> <sensors.csv> <steering_limits.json> [--json out.json]
Solo Mac, sola lettura dei registri.
"""
import argparse
import csv
import json
import os
import sys

M_PER_COUNT = 0.3374 / 16384.0     # encoder ruota (speed_limiter, D011): 0,3374 m per giro dell'encoder a 14 bit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("albero"); ap.add_argument("csv"); ap.add_argument("calib"); ap.add_argument("--json")
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.albero, "pi", "autonomous"), os.path.join(a.albero, "pi", "steering")]
    os.environ.setdefault("ASMILE_CONFIG_DIR", os.path.join(a.albero, "config"))
    import controllo_sterzo as CS
    import sterzo_calib as SC
    cal = json.load(open(a.calib))
    eventi = []
    c = CS.ControlloSterzo("asmile-001", reg=lambda ev, **k: eventi.append(dict(evento=ev, **k)), avviso=lambda k: None, cal=cal)
    prev = None; guad = []; n = 0; t_last = None
    with open(a.csv, newline="") as f:
        for r in csv.DictReader(f):
            try:
                t = int(r["t_ms"]) / 1000.0; raw = int(float(r["enc_steer_raw"])); cum = float(r["enc_wheel_cum"]); gz = float(r["imu_gz_dps"])
            except (ValueError, TypeError, KeyError):
                continue
            if prev is not None and t > prev[0]:
                v = max(0.0, (cum - prev[1]) * M_PER_COUNT / (t - prev[0]))
            else:
                v = 0.0
            if prev is None or t - prev[0] >= 0.1:
                prev = (t, cum)
            c.update(t, SC.gradi(raw, cal), v, gz)
            n += 1
            g = getattr(getattr(c, "gyro", None), "guadagno", None)
            if g is not None and (t_last is None or t - t_last >= 1.0):
                guad.append(round(g, 3)); t_last = t
    tipi = {}
    for e in eventi:
        k = e.get("evento") or e.get("cosa") or "?"
        tipi[k] = tipi.get(k, 0) + 1
    import statistics
    out = dict(albero=a.albero, csv=os.path.basename(a.csv), calib=os.path.basename(a.calib), verso=cal.get("encoder_pos_increases_to"),
               campioni=n, guadagno_mediana=statistics.median(guad) if guad else None,
               guadagno_min=min(guad) if guad else None, guadagno_max=max(guad) if guad else None,
               guadagni_negativi=sum(1 for g in guad if g < 0), guadagni=len(guad), eventi=tipi, stato_finale=c.stato)
    print(json.dumps(out, ensure_ascii=False))
    if a.json:
        json.dump(dict(out, dettaglio=eventi[:200]), open(a.json, "w"), indent=1, ensure_ascii=False, default=str)


if __name__ == "__main__":
    main()
