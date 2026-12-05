#!/usr/bin/env python3
"""controlla_test.py — MOSAICI per controllare a occhio le etichette SAM 3 del test vero (SAM 3 sbaglia: le maschere dubbie
si scartano in scarti.json, e diventano 'ignora' per quella classe in quell'immagine).
Ogni casella = un pezzo della classe (contorno chiaro), ritaglio allargato attorno, numero in alto a sinistra.
Uscita: ~/.asmile_seg_models/pi/copia_veloce/controllo/<gruppo>_<quando>_<k>.jpg + caselle.json (numero -> file, gruppo).
Uso: controlla_test.py [--gruppi cartello_stop,linea_stop] [--max 400] [--per-foglio 48]
"""
import argparse, json, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_vero as TV  # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/copia_veloce/controllo")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--gruppi", default="cartello_stop,linea_stop,persona,strisce")
    ap.add_argument("--max", type=int, default=400); ap.add_argument("--per-foglio", type=int, default=48)
    ap.add_argument("--quando", default="giorno,sera")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    rows = TV.indice(); caselle = json.load(open(os.path.join(OUT, "caselle.json"))) if os.path.exists(os.path.join(OUT, "caselle.json")) else {}
    T = 120
    for g in a.gruppi.split(","):
        for q in a.quando.split(","):
            tiles = []
            for r in rows:
                if r["quando"] != q:
                    continue
                lab = cv2.imread(r["lab"], 0); m = np.isin(lab, TV.GRUPPI[g]).astype(np.uint8)
                if m.sum() < TV.MIN_PX:
                    continue
                img = cv2.imread(r["img"], 0)
                ys, xs = np.nonzero(m); cx, cy = int(xs.mean()), int(ys.mean())
                span = max(xs.max() - xs.min(), ys.max() - ys.min(), 30) * 1.6
                x0, y0 = int(max(0, cx - span / 2)), int(max(0, cy - span / 2)); x1, y1 = int(min(512, x0 + span)), int(min(288, y0 + span))
                c = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
                cnt, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                cv2.drawContours(c, cnt, -1, (0, 255, 255), 1)
                t = cv2.resize(c[y0:y1, x0:x1], (T, T), interpolation=cv2.INTER_NEAREST)
                full = cv2.resize(c, (T, int(T * 288 / 512)))
                tiles.append((np.vstack([t, full]), r["file"]))
                if len(tiles) >= a.max:
                    break
            for k in range(0, len(tiles), a.per_foglio):
                part = tiles[k:k + a.per_foglio]; cols = 8
                th = part[0][0].shape[0]
                sheet = np.zeros((th * ((len(part) + cols - 1) // cols), T * cols, 3), np.uint8)
                for j, (t, f) in enumerate(part):
                    n = k + j; key = f"{g}_{q}_{n}"; caselle[key] = dict(file=f, gruppo=g)
                    t = t.copy(); cv2.putText(t, str(n), (2, 12), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
                    sheet[(j // cols) * th:(j // cols + 1) * th, (j % cols) * T:(j % cols + 1) * T] = t
                cv2.imwrite(os.path.join(OUT, f"{g}_{q}_{k // a.per_foglio}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 85])
            print(g, q, len(tiles), "immagini")
    json.dump(caselle, open(os.path.join(OUT, "caselle.json"), "w"), indent=0)


if __name__ == "__main__":
    main()
