#!/usr/bin/env python3
"""metriche.py — IoU per classe (tutte le classi di classi_pi.json) e per le 12 macro di avoid, sul ritaglio intero e
solo dentro il corridoio + margine (poligono di corridoi.jsonl). Classi senza pixel veri ne' predetti = assenti (non
entrano nella media 'miou_presenti')."""
import json, os
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
_COR = {}
_CLJ = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
_ID = {v["chiave"].split(":", 1)[1]: v["id"] for v in _CLJ}
# Classi che SAM 3 sbaglia spesso sotto 0,70 (casi 2-verification: animali su muri e tetti, griglia su finestre senza
# inferriata, gradino alla base dei muri; porte giganti sui muri): sotto 0,70 i loro pixel diventano 'ignora'.
ALTA_SOGLIA = {_ID[k] for k in ("dog", "cat", "bird", "horse", "animal", "door", "metal grille", "step")}
SOGLIA_ALTA = 0.70
PILA = False      # 02/12 punto 7: True = ingresso a 3 canali (t, t-2, t-4); lo accende train.py --pila3


def leggi_img(D, r, pila=None):
    """grigio (H, W) o, con PILA, pila (H, W, 3) = (t, t-2, t-4) da img_prec/ (vicini.py); senza precedenti (logger02,
    reale aumentato) il fotogramma ripetuto, cioe' "scena ferma"."""
    img = cv2.imread(os.path.join(D, r["file"]), 0)
    if not (PILA if pila is None else pila) or img is None:
        return img
    base = os.path.join(D, "img_prec", r["file"].split(os.sep, 1)[1][:-4])
    pr = [cv2.imread(base + f"_p{p}.png", 0) for p in (2, 4)]
    pr = [x if x is not None and x.shape == img.shape else img for x in pr]
    return np.dstack([img] + pr)


def leggi_lab(D, r):
    """Etichetta SAM 3 + pulizia: rilevamenti incerti (<0,70) delle classi ALTA_SOGLIA -> 255 nel loro riquadro."""
    lab = cv2.imread(os.path.join(D, "lab", r["file"].split(os.sep, 1)[1]), 0)
    dets = [d for d in r.get("det", []) if d["id"] in ALTA_SOGLIA and d.get("sicuro") and d["conf"] < SOGLIA_ALTA]
    if dets:
        sx = lab.shape[1] / HR_W.get(r["unita"], lab.shape[1]); sy = lab.shape[0] / HR_H.get(r["unita"], lab.shape[0])
        for d in dets:
            x0, y0, x1, y1 = d["box"]
            sl = (slice(int(y0 * sy), int(y1 * sy) + 1), slice(int(x0 * sx), int(x1 * sx) + 1))
            sub = lab[sl]; sub[sub == d["id"]] = 255
    return lab


HR_W = {"asmile-001": 1152, "logger02": 932}
HR_H = {"asmile-001": 648, "logger02": 524}


def corridoi(D):
    if not _COR:
        for l in open(os.path.join(D, "corridoi.jsonl")):
            r = json.loads(l); _COR[r["file"]] = r["corridoio_margine"]
    return _COR


def iou_da_conf(cm, nomi):
    tp = np.diag(cm).astype(float); fp = cm.sum(0) - tp; fn = cm.sum(1) - tp
    den = tp + fp + fn
    iou = np.where(den > 0, tp / np.maximum(den, 1), np.nan)
    pres = cm.sum(1) > 0
    per = {nomi[i]: (None if np.isnan(iou[i]) else round(float(iou[i]), 4)) for i in range(len(nomi))}
    return dict(miou_presenti=float(np.nanmean(np.where(pres, iou, np.nan))) if pres.any() else 0.0,
                per_classe=per, pixel_veri={nomi[i]: int(cm.sum(1)[i]) for i in range(len(nomi))},
                acc_pixel=float(tp.sum() / max(cm.sum(), 1)))


@torch.no_grad()
def valuta(net, rows, w, h, dev, D, CL, corridoio=False):
    nc = len(CL); nomi = [v["chiave"] for v in CL]
    macro_l = json.load(open(os.path.join(HERE, "macro_avoid.json")))
    mnomi = macro_l["macro"]; i2m = np.array([macro_l["id_a_macro"][str(i)] for i in range(nc)])
    cm = np.zeros((nc, nc), np.int64); cmc = np.zeros((nc, nc), np.int64)
    net.eval(); cor = corridoi(D) if corridoio else {}
    for k in range(0, len(rows), 16):
        b = rows[k:k + 16]; xs, ys = [], []
        for r in b:
            img = leggi_img(D, r); lab = leggi_lab(D, r)
            if img.shape[1] != w or img.shape[0] != h:
                img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
            xs.append(img); ys.append(lab)
        X = np.stack(xs).astype(np.float32)
        x = torch.from_numpy(X.transpose(0, 3, 1, 2) if X.ndim == 4 else X[:, None]).to(dev)
        o = net(x)
        o = F.interpolate(o, size=ys[0].shape, mode="bilinear", align_corners=False).argmax(1).cpu().numpy()
        for r, p, y in zip(b, o, ys):
            m = y != 255
            cm += np.bincount(y[m].astype(np.int64) * nc + p[m], minlength=nc * nc).reshape(nc, nc)
            if corridoio and r["file"] in cor:
                pm = np.zeros_like(y, np.uint8)
                cv2.fillPoly(pm, [np.array(cor[r["file"]], np.int32)], 1)
                mm = m & (pm > 0)
                cmc += np.bincount(y[mm].astype(np.int64) * nc + p[mm], minlength=nc * nc).reshape(nc, nc)
    net.train()
    out = iou_da_conf(cm, nomi)
    cmm = np.zeros((len(mnomi), len(mnomi)), np.int64)
    np.add.at(cmm, (i2m[:, None].repeat(nc, 1), i2m[None, :].repeat(nc, 0)), cm)
    out["macro"] = iou_da_conf(cmm, mnomi)
    out["n_immagini"] = len(rows)
    if corridoio:
        out["corridoio"] = iou_da_conf(cmc, nomi)
        cmm2 = np.zeros_like(cmm); np.add.at(cmm2, (i2m[:, None].repeat(nc, 1), i2m[None, :].repeat(nc, 0)), cmc)
        out["corridoio"]["macro"] = iou_da_conf(cmm2, mnomi)
    return out
