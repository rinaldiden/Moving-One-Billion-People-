#!/usr/bin/env python3
"""prepara_internet_stop.py — immagini INTERNET solo per lo STOP (round5, 04/12). Regola di Daniele: internet solo dove migliora.
Lezione round4 (c3_inet): le immagini internet intere spostavano i PALETTI (Mapillary non ha la classe: paletti veri etichettati
come altro -> il modello ne inventava sulle bici/auto). Qui si tengono SOLO le immagini con linea di stop o cartello stop
(Mapillary Vistas 'marking--discrete--stop-line', COCO 'stop sign', gia' portate nella nostra visuale da scarica_converti.py) e
nelle etichette restano solo le classi A TERRA (strada, linee, strisce, marciapiede, cordolo, tombino, linea di stop, frecce)
e il cartello stop; TUTTO il resto (oggetti, muri, cielo...) diventa 255 = ignora: non insegna niente su paletti e oggetti.
Uscita: ~/.asmile_seg_models/pi/internet_stop/{img -> internet/img, lab/, indice.jsonl}. Uso: prepara_internet_stop.py
"""
import json, os
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.expanduser("~/.asmile_seg_models/pi/internet"); DST = os.path.expanduser("~/.asmile_seg_models/pi/internet_stop")
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
ID = {c["chiave"]: c["id"] for c in CL}
TIENI = [ID[k] for k in ("cose:road marking", "cose:stop line", "cose:arrow road marking", "sfondo:strada", "sfondo:strisce",
                         "sfondo:marciapiede", "sfondo:cordolo", "sfondo:tombino", "sfondo:linee_stradali", "cose:stop sign")]
STOP = {str(ID["cose:stop line"]), str(ID["cose:stop sign"])}


def main():
    os.makedirs(os.path.join(DST, "lab"), exist_ok=True)
    if not os.path.lexists(os.path.join(DST, "img")):
        os.symlink(os.path.join(SRC, "img"), os.path.join(DST, "img"))
    lut = np.full(256, 255, np.uint8); lut[TIENI] = TIENI
    out = []
    for l in open(os.path.join(SRC, "indice.jsonl")):
        r = json.loads(l)
        if not STOP & set(r["pixel"]):
            continue
        lab = cv2.imread(os.path.join(SRC, "lab", r["file"]), 0)
        if lab is None:
            continue
        lab = lut[lab]
        p = os.path.join(DST, "lab", r["file"]); os.makedirs(os.path.dirname(p), exist_ok=True); cv2.imwrite(p, lab)
        cnt = np.bincount(lab.ravel(), minlength=256)
        r["pixel"] = {str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
        out.append(r)
    open(os.path.join(DST, "indice.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in out))
    print(f"internet_stop: {len(out)} immagini ({sum(str(ID['cose:stop sign']) in r['pixel'] for r in out)} col cartello stop)")


if __name__ == "__main__":
    main()
