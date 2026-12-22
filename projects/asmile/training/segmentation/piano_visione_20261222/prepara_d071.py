#!/usr/bin/env python3
"""prepara_d071.py — D071 Fase 2.1: set della rete intera con l'etichetta NUOVA del cordolo (stereo fine, etichetta_d071.py).
Parte dal set della rete intera (rete_intera_20261221/prepara_set.py, stesse 61 classi dal maestro, stessi gruppi, stessa fuga):
  - fotogrammi 'allena' CON l'etichetta fine: etichetta61 rifatta con la fascia del cordolo fine (fino a 12 m) al posto di quella di
    bordo; campo peso = --peso-fine (piu' campionati);
  - fotogrammi 'allena' SENZA l'etichetta fine: la classe cordolo (46) diventa ignora (255): la vecchia idea di cordolo (stereo
    72x128 e maestro) non si insegna piu'; il resto dell'etichetta resta.
Giri scartati a occhio (occhio_ok.json, 'scartate'): l'etichetta fine non si usa, vanno coi vecchi.
Prima di scrivere: prepara_set.controlla (fuga di dati, bloccante) e nessun fotogramma d'esame/controllo (gruppo ricalcolato).
Uscite locali: ~/.asmile_seg_models/pi/bordo_snello/d071/set/{img,lab}/... + allena.jsonl + stato.json. Mai su git.
Uso: prepara_d071.py [--peso-fine 4] [--controlla]"""
import argparse, json, os, sys
import numpy as np, cv2
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "segmentation", "rete_intera_20261221")]
import prepara_set as PS
T = PS.T
D71 = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071/")
OUT = D71 + "set/"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--peso-fine", type=float, default=4.0); ap.add_argument("--controlla", action="store_true")
    a = ap.parse_args()
    if a.controlla:
        PS.controlla([json.loads(l) for l in open(OUT + "allena.jsonl")]); return
    R = [json.loads(l) for l in open(PS.OUT + "set.jsonl")]
    R = [r for r in R if r["insieme"] == "allena"]
    ok = json.load(open(D71 + "occhio_ok.json"))                              # controllo a occhio per giro (Fase 1.1)
    scarta = set(ok.get("scartate", []))
    righe = []; n = dict(scartate=sorted(scarta), fine=0, fine_con_cordolo=0, vecchi=0, vecchi_cordolo_tolto=0)
    for r in R:
        sess, fr = r["sessione"], f"f{r['frame']:06d}"
        z = dict(np.load(f"{T.CACHE}{sess}/{fr}.npz")); z["_frame"] = r["frame"]
        assert PS.gruppo(sess, float(z["t_video"])) == "allena", (sess, fr)
        pf = f"{D71}lab_fine/{sess}/{fr}.png"
        rel = f"asmile-001/{sess}/{fr}.png"
        if os.path.exists(pf) and sess not in scarta:
            lc = cv2.imread(pf, 0); lab = PS.etichetta61(z, sess, lc)
            peso = a.peso_fine; n["fine"] += 1; n["fine_con_cordolo"] += int((lab == PS.CORDOLO).sum() >= 30)
            prov = "maestro 61 classi (rete_intera) + fascia cordolo dalla STEREO FINE senza Asmile in uso, fino a 12 m (etichetta_d071)"
        else:
            lab = cv2.imread(os.path.join(PS.OUT, "lab", rel), 0)
            m = lab == PS.CORDOLO; n["vecchi_cordolo_tolto"] += int(m.any()); lab = lab.copy(); lab[m] = 255
            peso = 1.0; n["vecchi"] += 1
            prov = "maestro 61 classi (rete_intera); cordolo -> ignora (niente etichetta fine)"
        for sub, im in (("img", z["rif"]), ("lab", lab)):
            q = os.path.join(OUT, sub, rel); os.makedirs(os.path.dirname(q), exist_ok=True); cv2.imwrite(q, im)
        u, c = np.unique(lab[lab != 255], return_counts=True)
        righe.append(dict(r, file="img/" + rel, _root=OUT, pixel={str(int(x)): int(y) for x, y in zip(u, c)}, peso=peso, provenienza=prov))
    PS.controlla(righe)
    with open(OUT + "allena.jsonl", "w") as f:
        for r in righe:
            f.write(json.dumps(r) + "\n")
    json.dump(n, open(OUT + "stato.json", "w"), indent=1); print("set", n)


if __name__ == "__main__":
    main()
