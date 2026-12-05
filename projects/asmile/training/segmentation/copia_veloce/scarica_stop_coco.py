#!/usr/bin/env python3
"""scarica_stop_coco.py — CARTELLI STOP da internet per la copia veloce (fonte b e ritagli per la fonte c).
L'internet che avevamo (~/.asmile_seg_models/pi/internet: Mapillary/sidewalk/COCO scelti per persone e segnaletica a terra) ha
solo 3 immagini col cartello stop (Mapillary non ha la classe "stop", solo "cartello di fronte"). COCO panoptic val2017 (HF
nielsr/coco-panoptic-val2017, licenza CC BY 4.0 delle annotazioni, foto Flickr con le loro licenze) ha la categoria 13 = stop sign.
Qui: si leggono le righe a distanza (parquet, mai l'originale su disco), si tengono solo le foto col cartello stop e:
  1) immagine portata nella nostra visuale (converti_visuale.converti: grigio OV9281, ritaglio 16:9 con la strada alla nostra
     altezza, ottica, rumore, JPEG, istogramma di #001) -> img/coco/<id>.png + lab/coco/<id>.png, nell'etichetta SOLO
     cartello stop + classi a terra (il resto 255 = ignora, lezione round4 sui paletti);
  2) ritaglio del solo cartello (grigio, con la sua maschera) -> ritagli/<id>_<k>.png + _m.png, per incollarlo nei nostri.
Dati scaricati = NON fidati: lanciare con python -I.
Uso: ~/.asmile_depth_venv/bin/python -I training/segmentation/copia_veloce/scarica_stop_coco.py [--max 400]
"""
import argparse, io, json, os, sys
import numpy as np, cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "internet"))
import converti_visuale as CV          # noqa: E402
import scarica_converti as SC          # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/copia_veloce/internet_coco_stop")
CL = json.load(open(os.path.join(HERE, "..", "modello_pi", "classi_pi.json")))["classi"]
ID = {c["chiave"]: c["id"] for c in CL}
TIENI = [ID[k] for k in ("cose:road marking", "cose:stop line", "cose:arrow road marking", "sfondo:strada", "sfondo:strisce",
                         "sfondo:marciapiede", "sfondo:cordolo", "sfondo:tombino", "sfondo:linee_stradali", "cose:stop sign")]
STOP_COCO = 13


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max", type=int, default=400)
    a = ap.parse_args()
    for k in ("img/coco", "lab/coco", "ritagli"):
        os.makedirs(os.path.join(OUT, k), exist_ok=True)
    m = {int(k): v for k, v in SC.MAPPA["coco_panoptic"]["mappa"].items()}
    keep = np.full(256, 255, np.uint8); keep[TIENI] = TIENI
    rif = CV.Riferimento(); fo = open(os.path.join(OUT, "indice.jsonl"), "w"); n_img = n_rit = viste = 0
    for r in SC.righe_parquet("nielsr/coco-panoptic-val2017", ["image", "label", "segments_info", "image_id"]):
        viste += 1
        segs = r["segments_info"]
        if not any(s["category_id"] == STOP_COCO for s in segs):
            continue
        rgb = np.array(Image.open(io.BytesIO(r["image"]["bytes"])).convert("RGB"))
        pan = np.array(Image.open(io.BytesIO(r["label"]["bytes"])).convert("RGB")).astype(np.int64)
        pid = pan[..., 0] + 256 * pan[..., 1] + 65536 * pan[..., 2]
        lab = np.full(pid.shape, 255, np.uint8); cx = None
        g = CV.grigio(rgb)
        for k, s in enumerate(segs):
            v = m.get(s["category_id"])
            if v is not None and not s.get("iscrowd"):
                lab[pid == s["id"]] = v
            if s["category_id"] == STOP_COCO:
                x, y, w, h = [int(round(t)) for t in s["bbox"]]
                if cx is None:
                    cx = x + w / 2
                if w >= 24 and h >= 24:                      # ritaglio per il copia-incolla
                    mk = (pid[y:y + h, x:x + w] == s["id"]).astype(np.uint8) * 255
                    cv2.imwrite(os.path.join(OUT, "ritagli", f"coco{r['image_id']}_{k}.png"), g[y:y + h, x:x + w])
                    cv2.imwrite(os.path.join(OUT, "ritagli", f"coco{r['image_id']}_{k}_m.png"), mk); n_rit += 1
        res = CV.converti(rgb, lab, np.random.default_rng(r["image_id"]), rif, cx)    # ritaglio coi controlli sull'etichetta intera
        if res is not None:
            res = (res[0], keep[res[1]])                                              # poi solo cartello + terra
        if res is not None and (res[1] == ID["cose:stop sign"]).sum() >= 15:
            f = f"coco/coco{r['image_id']}.png"
            cv2.imwrite(os.path.join(OUT, "img", f), res[0]); cv2.imwrite(os.path.join(OUT, "lab", f), res[1])
            cnt = np.bincount(res[1].ravel(), minlength=256)
            fo.write(json.dumps(dict(file=f, sorgente="coco_stop", pixel={str(i): int(cnt[i]) for i in np.nonzero(cnt[:255])[0]})) + "\n")
            fo.flush(); n_img += 1
        if n_img >= a.max:
            break
    print(f"righe viste {viste}, immagini col cartello nella nostra visuale {n_img}, ritagli {n_rit}")


if __name__ == "__main__":
    main()
