#!/usr/bin/env python3
"""etichette_percorso.py — per ogni fotogramma #001 del dataset del corridoio, il PERCORSO VERO che Daniele ha fatto dopo
(etichetta col senno di poi per insegnare al piccolino il corridoio lungo, 2-5 s, guardando la strada). Daniele 04/12:
"serve questo fatto bene dopo, quindi lo devi fare prima di mandare su terabox".

Verita' = ruota (metri) + giroscopio (imbardata, bias da fermo), come training/traiettoria/prove_corridoio.py (vero()):
  x laterale (m, + destra) del percorso alle profondita' z = 0,5..15 m nel riferimento della bici in quell'istante
  (null oltre dove e' arrivato), e la posizione (x, z) fra 1, 2, 3, 5 s.
Sensori dal file abbinato in inventario_sessioni.csv (stesso avvio, per orologio). Aggiunge solo le righe nuove.

Uscita: asmile-loggers/_dataset_corridoio/percorsi_veri.jsonl (locale, piccolo; resta sul Mac)
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/etichette_percorso.py [--sessione S]
"""
import argparse, csv, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "traiettoria"))
import prove_corridoio as PC  # noqa: E402

OUT = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio", "percorsi_veri.jsonl")
ORIZZ_S = (1.0, 2.0, 3.0, 5.0)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione"); a = ap.parse_args()
    inv = {r["sessione"]: r for r in csv.DictReader(open(os.path.join(HERE, "inventario_sessioni.csv")))
           if r["unita"] == "asmile-001" and r["esito"] == "ok"}
    fatti = set()
    if os.path.exists(OUT):
        fatti = {json.loads(l)["file"] for l in open(OUT) if l.strip()}
    per = {}
    for r in csv.DictReader(open(os.path.join(HERE, "manifest.csv"))):
        if r["unita"] == "asmile-001" and r["file"] not in fatti and (not a.sessione or r["sessione"] == a.sessione):
            per.setdefault(r["sessione"], []).append(r)
    n = 0
    with open(OUT, "a") as o:
        for s, righe in sorted(per.items()):
            sens = inv.get(s, {}).get("sensori", "")
            if not sens or not os.path.exists(os.path.join(ASM, sens)):
                print(f"{s}: sensori non sul Mac ({sens or 'nessuno'}), salto"); continue
            D = PC.prepara(PC.carica(os.path.join(ASM, sens)))
            k = 0
            for r in righe:
                t = int(r["t_ms"]) / 1000
                i = int(np.searchsorted(D["t"], t))
                if i <= 0 or i >= len(D["t"]) or abs(D["t"][i] - t) > 0.1:
                    continue
                x = PC.vero(D, i)
                p0, rec = D["psi"][i], {}
                for h in ORIZZ_S:
                    j = int(np.searchsorted(D["t"], t + h))
                    if j < len(D["t"]):
                        dz, dx = D["pz"][j] - D["pz"][i], D["px"][j] - D["px"][i]
                        rec[f"{h:g}s"] = [round(float(-dz * np.sin(p0) + dx * np.cos(p0)), 3),
                                          round(float(dz * np.cos(p0) + dx * np.sin(p0)), 3)]
                o.write(json.dumps(dict(file=r["file"], sessione=s, t_ms=int(r["t_ms"]), sensori=os.path.basename(sens),
                                        v_ms=round(float(D["v"][i]), 2), z_m=[float(z) for z in PC.ZG],
                                        x_m=[None if np.isnan(v) else round(float(v), 3) for v in x], tempo_xz_m=rec)) + "\n")
                k += 1
            n += k
            print(f"{s}: {k} fotogrammi con percorso vero (su {len(righe)})", flush=True)
    print(f"FATTO: {n} etichette nuove in {OUT}")


if __name__ == "__main__":
    main()
