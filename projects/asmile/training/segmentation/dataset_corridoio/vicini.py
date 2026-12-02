#!/usr/bin/env python3
"""vicini.py — per la PILA DI 3 FOTOGRAMMI (piano 02/12 punto 7): per ogni fotogramma #001 del dataset corridoio salva i due
precedenti (PASSI = 2 e 4 fotogrammi prima = 133 e 267 ms a 15 fps), con lo STESSO ritaglio (crop x0 del manifest) e la
stessa rettifica. Il modello a pila prende (t, t-2, t-4) come 3 canali: sul Pi costa solo il primo strato (gia' a 3 canali
per i pesi ImageNet) e seg_ombra tiene in memoria gli ultimi fotogrammi decodificati.
Uscita: _dataset_corridoio/img_prec/<come img>/fNNNNNN_p2.png e _p4.png. Riprende da dove era (salta i gia' fatti).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/vicini.py
"""
import csv, os, sys
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import costruisci as C   # noqa: E402

PASSI = (2, 4)
W, H = 512, 288


def percorso(rel, p):
    return os.path.join(C.OUT, "img_prec", rel.split(os.sep, 1)[1][:-4] + f"_p{p}.png")


def main():
    inv = {r["sessione"]: r for r in csv.DictReader(open(C.INVENTARIO))}
    man = [r for r in csv.DictReader(open(C.MANIFEST)) if r["unita"] == "asmile-001"]
    per = {}
    for r in man:
        if not all(os.path.exists(percorso(r["file"], p)) for p in PASSI):
            per.setdefault(r["sessione"], []).append(r)
    R = C.Calib.load(C.CALIB_001).rectify(); cw, ch, y0 = C.CROP_001
    tot = 0
    for s, rows in sorted(per.items()):
        iv = inv.get(s)
        if not iv:
            continue
        serve = {}
        for r in rows:
            for p in PASSI:
                serve.setdefault(int(r["frame"]) - p, []).append((r, p))
        if not serve:
            continue
        mx = max(serve)
        for i, g in enumerate(C.gray_frames(os.path.join(C.ASM, iv["video"]), 1280, 800)):
            if i > mx:
                break
            if i not in serve:
                continue
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            for r, p in serve[i]:
                x0 = int(r["crop"].split(",")[0])
                out = percorso(r["file"], p); os.makedirs(os.path.dirname(out), exist_ok=True)
                cv2.imwrite(out, cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_AREA)); tot += 1
        print(s, len(rows), flush=True)
    print("FATTO", tot)


if __name__ == "__main__":
    main()
