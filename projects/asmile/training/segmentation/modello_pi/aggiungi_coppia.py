#!/usr/bin/env python3
"""aggiungi_coppia.py — il piccolino STEREO (Daniele 02/12: "sono due le cam a bordo, il piccolino deve saperlo"): per ogni
fotogramma del dataset distanza v2 (dataset_distanza_v2/indice.jsonl) salva anche l'immagine dell'ALTRA camera, rettificata con
la calib dell'epoca della sessione e con lo stesso ritaglio (img = riferimento 'right' rettificato m1, imgB = 'left' rettificato
m2, 512x288). Con le distanze della stereo esatta (dist) il piccolino impara a confrontare le due camere invece di indovinare.
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/aggiungi_coppia.py [--dati ~/.asmile_seg_models/pi/dataset_distanza_v2]
"""
import argparse, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import etichetta_distanza as ED   # noqa: E402
sys.path.insert(0, os.path.join(ED.ASM, "pi", "autonomous"))
from montaggio import epoca_sessione   # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

X0, Y0, CW, CH = 64, 152, 1152, 648


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dati", default=os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza_v2"))
    a = ap.parse_args()
    per_s = {}
    for l in open(os.path.join(a.dati, "indice.jsonl")):
        r = json.loads(l); per_s.setdefault(r["sessione"], set()).add(r["frame"])
    t0, tot = time.time(), 0
    for n, frames in sorted(per_s.items()):
        od = os.path.join(a.dati, "imgB", n); os.makedirs(od, exist_ok=True)
        manca = {i for i in frames if not os.path.exists(os.path.join(od, f"f{i:06d}.png"))}
        if not manca:
            continue
        ep = epoca_sessione(os.path.join(ED.LOG, n))
        R = ED.Calib.load(ep["calib"]).rectify()
        ultimo = max(manca)
        for i, (gR, gL) in enumerate(CS.zip_coppie(os.path.join(ED.LOG, n + "_right.h264"), os.path.join(ED.LOG, n + "_left.h264"))):
            if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
                continue
            if i > ultimo:
                break
            if i not in manca:
                continue
            Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            cv2.imwrite(os.path.join(od, f"f{i:06d}.png"), cv2.resize(Rr[Y0:Y0 + CH, X0:X0 + CW], (512, 288), interpolation=cv2.INTER_AREA))
            tot += 1
        print(f"{n}: {len(frames)} coppie ({(time.time() - t0) / 60:.1f} min)", flush=True)
    print(f"FINE: {tot} immagini della seconda camera", flush=True)


if __name__ == "__main__":
    main()
