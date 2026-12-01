#!/usr/bin/env python3
"""metriche.py — IoU per classe (tutte le classi di classi_pi.json) e per le 12 macro di avoid, sul ritaglio intero e
solo dentro il corridoio + margine (poligono di corridoi.jsonl). Classi senza pixel veri ne' predetti = assenti (non
entrano nella media 'miou_presenti')."""
import json, os
import numpy as np, cv2, torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
_COR = {}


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
            img = cv2.imread(os.path.join(D, r["file"]), 0); lab = cv2.imread(os.path.join(D, "lab", r["file"].split(os.sep, 1)[1]), 0)
            if img.shape[1] != w or img.shape[0] != h:
                img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
            xs.append(img); ys.append(lab)
        x = torch.from_numpy(np.stack(xs).astype(np.float32))[:, None].to(dev)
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
