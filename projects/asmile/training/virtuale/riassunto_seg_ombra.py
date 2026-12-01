#!/usr/bin/env python3
"""riassunto_seg_ombra.py — riassunto di un registro di seg_ombra (modello piccolino in ombra sul Pi, notte 01/12):
quanti campioni, ms del modello (mediana/p95), eta' dell'immagine, stati del 5V, e per ogni macro classe in quanti
campioni compare nella zona corridoio e a che distanza minima (piano strada). Uso: python3 riassunto_seg_ombra.py <seg_*.jsonl>"""
import json, sys
import numpy as np


def main():
    ms, eta, st, zona, n = [], [], {}, {}, 0
    for l in open(sys.argv[1]):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") != "campione":
            continue
        n += 1; ms.append(r["ms_modello"]); st[r["stato_5v"]] = st.get(r["stato_5v"], 0) + 1
        if r.get("eta_img_s") is not None:
            eta.append(r["eta_img_s"])
        for k, (px, z) in r["zona"].items():
            zona.setdefault(k, []).append(z)
    if not n:
        print(f"{sys.argv[1]}: nessun campione"); return
    print(f"## seg_ombra {sys.argv[1].split('/')[-1]}: {n} campioni")
    print(f"- modello: {np.median(ms):.0f} ms mediana, p95 {np.percentile(ms, 95):.0f} ms; eta' immagine "
          + (f"{np.median(eta):.2f} s mediana, p95 {np.percentile(eta, 95):.2f} s" if eta else "n.d."))
    print(f"- 5V: {json.dumps(st)}")
    print("| classe nel corridoio | campioni | % | distanza min mediana (m) |\n|---|---|---|---|")
    for k, zs in sorted(zona.items(), key=lambda x: -len(x[1])):
        print(f"| {k} | {len(zs)} | {100 * len(zs) / n:.0f}% | {np.median(zs):.1f} |")


if __name__ == "__main__":
    main()
