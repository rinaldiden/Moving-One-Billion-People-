#!/usr/bin/env python3
"""bordi_classi.py — IoU di alcune classi che Daniele ha guardato nei video (08/12, registro_correzioni_video.md) sulle immagini di
PROVA + VAL (sessioni mai viste in allenamento) che le contengono, a 512x288 contro le etichette in uso:
  fioriera (id 42), linea di stop a terra (33), cartello stop (11), persona (0). c1 fp32 qui (08/12): fioriera IoU 0,225 sulle 212
  immagini con fioriera, 0,180 contando i falsi su tutte le 1393 di prova+val; richiamo 0,276 (= il 26,9% del registro; lo 0,118
  del registro non si rifa' con questo metodo).
Per ogni classe: IoU, richiamo (pixel veri che escono giusti) e dove finiscono gli altri pixel veri (prime 5 classi).
Uso: bordi_classi.py <checkpoint.pt> [--out file.json] [--device cpu]
"""
import argparse, json, os, sys
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4"))
os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(HERE, "split_round3.json"))
sys.path.insert(0, HERE)
import train as T          # noqa: E402
import metriche            # noqa: E402
import bordi_misura as BM  # noqa: E402

CLASSI = {"fioriera": 42, "linea di stop a terra": 33, "cartello stop": 11, "persona": 0}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ck"); ap.add_argument("--out"); ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    torch.set_num_threads(4)
    dev = torch.device(a.device)
    net = BM.carica_rete(a.ck, dev)
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
    _, rows = T.carica_indice(0.05)
    te = [r for r in rows if r["sessione"] in sp["prova"] or r["sessione"] in sp["val"]]
    nc = T.NC; cm = {k: np.zeros((nc, nc), np.int64) for k in CLASSI}; nimg = {k: 0 for k in CLASSI}
    D = os.environ["ASMILE_SEG_DATI"]
    sel = te                                            # tutte: la IoU 'su tutte' conta anche i falsi su immagini senza la classe
    cmt = np.zeros((nc, nc), np.int64)
    with torch.no_grad():
        for k in range(0, len(sel), 16):
            b = sel[k:k + 16]
            X = np.stack([cv2.resize(metriche.leggi_img(D, r), (512, 288), interpolation=cv2.INTER_AREA) if metriche.leggi_img(D, r).shape[:2] != (288, 512)
                          else metriche.leggi_img(D, r) for r in b]).astype(np.float32)
            o = net(torch.from_numpy(X[:, None]).to(dev))
            P = F.interpolate(o, size=(288, 512), mode="bilinear", align_corners=False).argmax(1).cpu().numpy()
            for r, p in zip(b, P):
                y = metriche.leggi_lab(D, r); m = y != 255
                c = np.bincount(y[m].astype(np.int64) * nc + p[m], minlength=nc * nc).reshape(nc, nc)
                cmt += c
                for nome, i in CLASSI.items():
                    if str(i) in r["pixel"]:
                        cm[nome] += c; nimg[nome] += 1
    CLN = [v["it"] for v in T.CL]
    out = {}
    for nome, i in CLASSI.items():
        c = cm[nome]; tp = c[i, i]; gt = c[i].sum(); pr = c[:, i].sum()
        dove = sorted(((c[i, j] / max(gt, 1), CLN[j]) for j in range(nc) if j != i), reverse=True)[:5]
        out[nome] = dict(n_immagini=nimg[nome], iou=round(float(tp / max(gt + pr - tp, 1)), 4), richiamo=round(float(tp / max(gt, 1)), 4),
                         precisione=round(float(tp / max(pr, 1)), 4), pixel_veri=int(gt),
                         pixel_veri_finiscono_in={n: round(float(f), 3) for f, n in dove},
                         iou_su_tutte=round(float(cmt[i, i] / max(cmt[i].sum() + cmt[:, i].sum() - cmt[i, i], 1)), 4), n_tutte=len(te))
        print(f"{nome:24s} immagini {nimg[nome]:4d}  IoU {out[nome]['iou']:.3f}  richiamo {out[nome]['richiamo']:.3f}  prec {out[nome]['precisione']:.3f}  IoU su tutte {out[nome]['iou_su_tutte']:.3f}  "
              + ", ".join(f"{n} {f:.3f}" for n, f in out[nome]["pixel_veri_finiscono_in"].items()), flush=True)
    out["_ck"] = a.ck
    if a.out:
        json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
