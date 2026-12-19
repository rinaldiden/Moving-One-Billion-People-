#!/usr/bin/env python3
"""ombra_strada_riassunto.py — v1.2.11 (D053): riassunto GIORNO / NOTTE dell'ombra dalla strada vista contro l'ombra larga della
versione che girava, dalle serie salvate da rigioca_ombra_strada.py (--serie). Stesse misure (marcia >= 1,5 m/s, curve oltre 8
gradi di manubrio di Daniele, spostamenti -1,5..+1 s), con i giri messi insieme.

Uso: python ombra_strada_riassunto.py --giorno a.npz b.npz ... --notte c.npz --json out.json
"""
import argparse
import json

import numpy as np

SHIFT = [round(-1.5 + 0.25 * i, 2) for i in range(11)]


def coppie(files, chi):
    out = {s: ([], []) for s in SHIFT}
    for f in files:
        d = np.load(f)
        T, man, V = d["T"], d["man"], d["V"]
        t, g = (d["t"], d["g"]) if chi == "strada" else (d["larga_t"], d["larga_g"])
        if len(t) == 0:
            continue
        mar = np.interp(t, T, V) >= 1.5
        t, g = t[mar], g[mar]
        for s in SHIFT:
            ok = (t + s >= T[0]) & (t + s <= T[-1])
            out[s][0].append(g[ok]); out[s][1].append(np.interp(t[ok] + s, T, man))
    return {s: (np.concatenate(a) if a else np.zeros(0), np.concatenate(b) if b else np.zeros(0)) for s, (a, b) in out.items()}


def misure(files, chi):
    P = coppie(files, chi); per = {}
    for s, (g, m) in P.items():
        if g.size < 5:
            continue
        e = np.abs(g - m); cv = np.abs(m) > 8.0
        per[str(s)] = dict(n=int(g.size), scarto_mediano=round(float(np.median(e)), 2), scarto_p90=round(float(np.percentile(e, 90)), 2),
                           curve_n=int(cv.sum()),
                           curve_stesso_verso_pct=round(100.0 * float((np.sign(g[cv]) == np.sign(m[cv])).mean()), 1) if cv.any() else None,
                           curve_scarto_mediano=round(float(np.median(e[cv])), 2) if cv.any() else None,
                           curve_scarto_p90=round(float(np.percentile(e[cv], 90)), 2) if cv.any() else None,
                           corr=round(float(np.corrcoef(g, m)[0, 1]), 3) if np.std(g) > 0 else None)
    best = lambda k, f: float(f(per, key=lambda s: per[s][k] if per[s][k] is not None else (1e9 if f is min else -1e9)))
    return dict(a_0=per.get("0.0"), anticipo_s_scarto_tutto=best("scarto_mediano", min),
                anticipo_s_scarto_curve=best("curve_scarto_mediano", min), anticipo_s_correlazione=best("corr", max),
                per_spostamento=per)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--giorno", nargs="+", required=True); ap.add_argument("--notte", nargs="+", required=True); ap.add_argument("--json")
    a = ap.parse_args()
    res = {}
    for nome, files in (("giorno", a.giorno), ("notte", a.notte)):
        res[nome] = dict(giri=files, ombra_strada=misure(files, "strada"), ombra_larga=misure(files, "larga"))
    s = json.dumps(res, ensure_ascii=False, indent=1)
    if a.json:
        open(a.json, "w").write(s)
    for nome in ("giorno", "notte"):
        for chi in ("ombra_strada", "ombra_larga"):
            x = res[nome][chi]; z = x["a_0"]
            print(nome, chi, "curve n %s verso %s%% scarto %s/%s | tutto %s/%s corr %s | anticipo scarto %s curve %s corr %s" % (
                z["curve_n"], z["curve_stesso_verso_pct"], z["curve_scarto_mediano"], z["curve_scarto_p90"], z["scarto_mediano"],
                z["scarto_p90"], z["corr"], x["anticipo_s_scarto_tutto"], x["anticipo_s_scarto_curve"], x["anticipo_s_correlazione"]))


if __name__ == "__main__":
    main()
