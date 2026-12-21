#!/usr/bin/env python3
"""etichette_percorso.py — per ogni fotogramma #001 del dataset del corridoio, il PERCORSO VERO che Daniele ha fatto dopo
(etichetta col senno di poi per insegnare al piccolino il corridoio lungo, 2-5 s, guardando la strada). Daniele 04/12:
"serve questo fatto bene dopo, quindi lo devi fare prima di mandare su terabox".

Verita' = UNICA funzione training/virtuale/percorso_vero.py (21/12, Daniele 22:13 sul 596 s): ruota (metri) + giroscopio
(bias sull'INTERO giro, bias_giro: solo fermate lunghe e stabili), il percorso FINISCE quando la bici resta ferma 0,5 s:
  x laterale (m, + destra) del percorso alle profondita' z = 0,5..15 m nel riferimento della bici in quell'istante
  (null oltre dove e' arrivato, anche se si e' fermata prima), e la posizione (x, z) fra 1, 2, 3, 5 s (dopo una fermata: il
  punto della fermata; fine_percorso dice dove e perche' finisce). Prima (fino al 21/12) il percorso continuava dopo le fermate
  e la svolta fatta da fermo diventava una curva; bias = mediana da fermo (sporcata dalle svolte da fermo).
Le righe vecchie (senza "percorso": "v2_fermata") vanno rifatte: --rifai le riscrive tutte.
Sensori dal file abbinato in inventario_sessioni.csv (stesso avvio, per orologio). Aggiunge solo le righe nuove.

Uscita: asmile-loggers/_dataset_corridoio/percorsi_veri.jsonl (locale, piccolo; resta sul Mac)
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/etichette_percorso.py [--sessione S]
"""
import argparse, csv, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "traiettoria"))
import prove_corridoio as PC  # noqa: E402
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
import percorso_vero as PV    # noqa: E402  UNICA funzione del percorso vero (finisce alla fermata, bias sull'intero giro)

OUT = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio", "percorsi_veri.jsonl")
ORIZZ_S = (1.0, 2.0, 3.0, 5.0)
VERSIONE = "v2_fermata"     # 21/12: percorso_vero.py


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione")
    ap.add_argument("--rifai", action="store_true", help="riscrive il file da zero (righe vecchie prima del 21/12 = percorso dopo la fermata)")
    a = ap.parse_args()
    inv = {r["sessione"]: r for r in csv.DictReader(open(os.path.join(HERE, "inventario_sessioni.csv")))
           if r["unita"] == "asmile-001" and r["esito"] == "ok"}
    fatti = set()
    if os.path.exists(OUT) and not a.rifai:
        fatti = {json.loads(l)["file"] for l in open(OUT) if l.strip()}
    per = {}
    for r in csv.DictReader(open(os.path.join(HERE, "manifest.csv"))):
        if r["unita"] == "asmile-001" and r["file"] not in fatti and (not a.sessione or r["sessione"] == a.sessione):
            per.setdefault(r["sessione"], []).append(r)
    n = 0
    with open(OUT, "w" if a.rifai else "a") as o:
        for s, righe in sorted(per.items()):
            sens = inv.get(s, {}).get("sensori", "")
            if not sens or not os.path.exists(os.path.join(ASM, sens)):
                print(f"{s}: sensori non sul Mac ({sens or 'nessuno'}), salto"); continue
            D = PC.prepara(PC.carica(os.path.join(ASM, sens)))
            bias, nb = PV.bias_giro(D["t"], D["v"], D["gz"])                 # intero file del giro, non la mediana da fermo
            yaw = -(D["gz"] - bias)                                          # #001: gz negativo = destra
            k = 0
            for r in righe:
                t = int(r["t_ms"]) / 1000
                i = int(np.searchsorted(D["t"], t))
                if i <= 0 or i >= len(D["t"]) or abs(D["t"][i] - t) > 0.1:
                    continue
                P = PV.percorso_vero(D["t"], D["v"], yaw, D["t"][i], smax=float(PC.ZG[-1]) * 1.3, tmax=120.0, s=D["s"])
                x = PV.x_su_z(P, PC.ZG)
                rec = {}; Pt = PV.percorso_vero(D["t"], D["v"], yaw, D["t"][i], smax=1e9, tmax=max(ORIZZ_S) + 0.1, s=D["s"])
                for h in ORIZZ_S:
                    q = PV.xz_dopo(Pt, h)
                    if q is not None:
                        rec[f"{h:g}s"] = [round(q[0], 3), round(q[1], 3)]
                o.write(json.dumps(dict(file=r["file"], sessione=s, t_ms=int(r["t_ms"]), sensori=os.path.basename(sens),
                                        v_ms=round(float(D["v"][i]), 2), z_m=[float(z) for z in PC.ZG],
                                        x_m=[None if np.isnan(v) else round(float(v), 3) for v in x], tempo_xz_m=rec,
                                        percorso=VERSIONE, fine_percorso=Pt.fine, fine_dopo_s=round(Pt.t_fine - float(Pt.t[0]), 2),
                                        bias_gz=round(bias, 2))) + "\n")
                k += 1
            n += k
            print(f"{s}: {k} fotogrammi con percorso vero (su {len(righe)})", flush=True)
    print(f"FATTO: {n} etichette nuove in {OUT}")


if __name__ == "__main__":
    main()
