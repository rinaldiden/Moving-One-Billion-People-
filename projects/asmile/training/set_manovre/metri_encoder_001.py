#!/usr/bin/env python3
"""metri_encoder_001.py — metri percorsi da asmile #001 col solo encoder ruota (Daniele 27/11: «togli i segnali a ritroso
dell'encoder e somma solo quelli in direzione di marcia»). Serve per misurare il punto lontano della calib di logger02.

Encoder ruota 14 bit (0-16383, enc_wheel_raw nel CSV sensor_hub). Passo fra due letture con lo scavalcamento dello zero;
i passi all'indietro (bici spinta indietro, oscillazioni da ferma) si scartano, si sommano solo quelli in avanti.
Metri per giro ENCODER: 0.3374 (D011, metro 9/11, memoria) e, per confronto, 0.3477 (taratura deployata nel limiter).
Uso: python3 metri_encoder_001.py <sensors_*.csv> [--da t_ms --a t_ms] [--avanti +1|-1]
"""
import argparse, csv

GIRO = 16384
M_GIRO = {"0.3374 (D011)": 0.3374, "0.3477 (limiter)": 0.3477}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv"); ap.add_argument("--da", type=float); ap.add_argument("--a", type=float)
    ap.add_argument("--avanti", type=int, default=0, help="segno dei passi in avanti (0 = quello del moto prevalente)")
    a = ap.parse_args()
    t, raw = [], []
    for r in csv.DictReader(open(a.csv)):
        if r.get("enc_wheel_raw") in ("", None):
            continue
        tm = float(r["t_ms"])
        if (a.da and tm < a.da) or (a.a and tm > a.a):
            continue
        t.append(tm); raw.append(int(float(r["enc_wheel_raw"])))
    passi = []
    for p, q in zip(raw, raw[1:]):
        d = (q - p + GIRO // 2) % GIRO - GIRO // 2          # passo col giro dello zero, in [-8192, 8191]
        passi.append(d)
    segno = a.avanti or (1 if sum(passi) >= 0 else -1)
    avanti = sum(d for d in passi if d * segno > 0) * segno
    indietro = -sum(d for d in passi if d * segno < 0) * segno
    giri = avanti / GIRO
    print(f"letture {len(raw)} da t {t[0]:.0f} a {t[-1]:.0f} ms ({(t[-1]-t[0])/1000:.1f} s); segno avanti {segno:+d}")
    print(f"giri encoder in avanti {giri:.2f}, scartati all'indietro {indietro / GIRO:.2f}")
    for k, m in M_GIRO.items():
        print(f"  metri con {k} m/giro: {giri * m:.2f}")


if __name__ == "__main__":
    main()
