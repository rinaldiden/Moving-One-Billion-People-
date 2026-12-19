#!/usr/bin/env python3
"""durata_correzioni_daniele.py — v1.2.8b (16/12 sera): quanto durano le correzioni di sterzo di DANIELE (per la durata delle correzioni
di Asmile, Daniele 16/12 15:30 «ha sterzato troppo a lungo»).
Correzione = scostamento del manubrio dalla sua linea lenta (mediana mobile 2 s = la curva della strada) oltre SOGLIA gradi, in moto
(ruota > 1,5 m/s), con il motore dello sterzo NON comandato (steer_out_a == 0 o vuoto, +-0,3 s). Durata = da quando lo scostamento
supera meta' del picco a quando torna sotto meta' (larghezza a meta' altezza), tenute solo quelle con picco >= SOGLIA.
Solo Mac, legge i sensors_*.csv dei giri. Uso: python3 durata_correzioni_daniele.py
"""
import csv, os, statistics

A = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
R = os.path.join(A, "asmile-loggers", "asmile-001")
GIRI = {"16/12 10:29": "giro_20261216_1029_registri/sensors_20261216_102613.csv",
        "14/12 18:13": "giro_20261214_1813_registri/sensors_20261214_175012.csv",
        "16/12 15:25": "giro_20261216_1525_registri/sensors_20261216_152303.csv"}
GRADI_COUNT = 0.02197 / 2.25          # gradi di manubrio per count dell'AMT22
M_COUNT = 2.1219e-05                  # m per count della ruota
SOGLIA = 1.5


def leggi(p):
    T, S, W, U = [], [], [], []
    for r in csv.DictReader(open(p, errors="ignore")):
        try:
            t = int(r["t_ms"]); s = int(r["enc_steer_raw"]); w = int(r["enc_wheel_cum"] or 0)
        except (ValueError, TypeError, KeyError):
            continue
        a = r.get("steer_out_a") or ""
        T.append(t / 1000.0); S.append(s * GRADI_COUNT); W.append(w * M_COUNT)
        try:
            U.append(abs(float(a)) > 0.05)
        except ValueError:
            U.append(False)
    return T, S, W, U


def correzioni(T, S, W, U):
    n = len(T); v = [0.0] * n; j = 0
    for i in range(n):
        while T[i] - T[j] > 0.5:
            j += 1
        v[i] = (W[i] - W[j]) / max(T[i] - T[j], 1e-3)
    # linea lenta: mediana su 2 s (campionata ogni 5 righe per velocita')
    base = [0.0] * n; lo = 0; hi = 0
    for i in range(n):
        while T[i] - T[lo] > 1.0:
            lo += 1
        while hi < n - 1 and T[hi + 1] - T[i] <= 1.0:
            hi += 1
        base[i] = statistics.median(S[lo:hi + 1:5] or [S[i]])
    r = [S[i] - base[i] for i in range(n)]
    out = []; i = 0
    while i < n:
        if abs(r[i]) >= SOGLIA and v[i] > 1.5:
            sg = 1 if r[i] > 0 else -1; a = i
            while a > 0 and r[a - 1] * sg > 0.3:
                a -= 1
            b = i
            while b < n - 1 and r[b + 1] * sg > 0.3:
                b += 1
            pk = max(r[k] * sg for k in range(a, b + 1)); m = pk / 2
            a2 = next(k for k in range(a, b + 1) if r[k] * sg >= m); b2 = max(k for k in range(a, b + 1) if r[k] * sg >= m)
            if not any(U[k] for k in range(a, b + 1)):
                out.append(dict(t=T[a2], durata=T[b2] - T[a2], piena=T[b] - T[a], picco=pk, v=v[i]))
            i = b + 1
        else:
            i += 1
    return out


if __name__ == "__main__":
    tutte = []
    for g, p in GIRI.items():
        p = os.path.join(R, p)
        if not os.path.exists(p):
            print(g, "manca", p); continue
        c = correzioni(*leggi(p))
        d = sorted(x["durata"] for x in c)
        tutte += d
        if d:
            q = lambda f: d[min(int(f * len(d)), len(d) - 1)]
            print(f"{g}: {len(d)} correzioni di Daniele >= {SOGLIA} gradi, durata p25 {q(.25):.2f} p50 {q(.5):.2f} p75 {q(.75):.2f} "
                  f"p90 {q(.9):.2f} s (a meta' picco); intera p50 {statistics.median(x['piena'] for x in c):.2f} s, picco mediano {statistics.median(x['picco'] for x in c):.1f} gradi")
    d = sorted(tutte)
    if d:
        q = lambda f: d[min(int(f * len(d)), len(d) - 1)]
        print(f"TUTTE: {len(d)}, durata p25 {q(.25):.2f} p50 {q(.5):.2f} p75 {q(.75):.2f} p90 {q(.9):.2f} s")
