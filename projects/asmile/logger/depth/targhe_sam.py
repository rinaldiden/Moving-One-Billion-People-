#!/usr/bin/env python3
"""
targhe_sam.py - SECONDA VERSIONE delle targhe (08/12): maschera stretta con SAM 3 + quad fit sub-pixel + LARGHEZZA come riferimento.
Privacy: nessuna immagine/maschera/ritaglio salvato, nessun OCR; si conservano solo numeri geometrici.

Pipeline per fotogramma A (sinistra fisica):
  1. YOLO (targhe.py, Koushim MIT) -> riquadri lassi;
  2. SAM 3 (ultralytics SAM3SemanticPredictor, MPS, un SAM 3 alla volta) con il riquadro come prompt; fra le maschere restituite si tiene quella che combacia col riquadro
     (IoU) ed e' un rettangolo pieno (area/rettangolo minimo >= 0,80);
  3. quad: minAreaRect della maschera -> 4 lati -> per ogni lato punti di bordo sub-pixel lungo la normale (picco della derivata, parabola) -> RANSAC -> angoli = intersezioni
     (il quad fit e' RAFFINATO SUL GRADIENTE, non sul bordo della maschera: la maschera e' gonfia dell'alone di sfocatura);
  4. controllo anti-paraurti/portatarga: rapporto larghezza/altezza del quad fra RAPPORTO_LO e RAPPORTO_HI (IT 4,73, CH 4,55, abbassato dall'imbardata e dalla sfocatura), bordi paralleli,
     roll <= 10 gradi, h >= 10 px, residuo retta <= 0,45 px;
  5. angoli -> rettificati con la calibrazione in uso; larghezza w (media lati sup/inf) e altezza h; disparita' del centro per NCC fra le immagini rettificate.
"""
import os
import cv2
import numpy as np

import targhe as T

MODELLI = os.path.expanduser("~/.asmile_seg_models")
RAPPORTO_LO, RAPPORTO_HI = 3.9, 5.0
FILL_MIN = 0.80
IOU_MIN = 0.45
MIN_H = 10.0
_P = {}


def carica_sam(device="mps"):
    """SAM 3 una volta sola (regola: un SAM 3 alla volta su MPS)."""
    if "p" not in _P:
        from ultralytics.models.sam import SAM3SemanticPredictor
        _P["p"] = SAM3SemanticPredictor(overrides=dict(conf=0.25, task="segment", mode="predict", model=os.path.join(MODELLI, "sam3.pt"), device=device, verbose=False, save=False, show=False))
    return _P["p"]


def _iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def maschere_per_boxes(gray, boxes):
    """Una passata di SAM 3 per fotogramma (set_image una volta), un prompt-riquadro per targa. Ritorna per ogni riquadro il miglior contorno (Nx2) o None. Niente salvataggi."""
    p = carica_sam()
    img = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    p.set_image(img)
    out = []
    try:
        for b in boxes:
            best = None
            try:
                r = p(bboxes=[list(map(float, b[:4]))], labels=[1])
                r = r[0] if isinstance(r, (list, tuple)) else r
            except Exception:
                r = None
            if r is not None and r.masks is not None and len(r.masks):
                for k in range(len(r.masks)):
                    mk = r.masks.data[k].cpu().numpy().astype(np.uint8)
                    if mk.shape != gray.shape:
                        mk = cv2.resize(mk, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_NEAREST)
                    ys, xs = np.nonzero(mk)
                    if len(xs) < 30:
                        continue
                    bb = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
                    iou = _iou(bb, b[:4])
                    cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                    c = max(cs, key=cv2.contourArea)
                    (cx, cy), (w, h), ang = cv2.minAreaRect(c)
                    if min(w, h) < 3:
                        continue
                    fill = cv2.contourArea(c) / (w * h)
                    if iou < IOU_MIN or fill < FILL_MIN:
                        continue
                    sc = iou * fill
                    if best is None or sc > best[0]:
                        best = (sc, c.reshape(-1, 2).astype(np.float32))
            out.append(None if best is None else best[1])
    finally:
        p.reset_image()
    return out


def contorno_interno(gray, contorno):
    """La maschera SAM include spesso il portatarga/la cornice scura. La targa e' il rettangolo uniforme PIU' CHIARO (o piu' scuro) DENTRO la maschera: Otsu sui soli pixel
    della maschera, chiusura (riempie i caratteri), componente con rapporto di targa; si prova prima chiaro poi scuro. Ritorna contorno (Nx2) o None."""
    x, y, w, h = cv2.boundingRect(contorno.astype(np.int32))
    H_, W_ = gray.shape
    x0, y0, x1, y1 = max(0, x - 2), max(0, y - 2), min(W_, x + w + 2), min(H_, y + h + 2)
    roi = gray[y0:y1, x0:x1]
    mk = np.zeros(roi.shape, np.uint8)
    cv2.fillPoly(mk, [(contorno - np.array([x0, y0])).astype(np.int32)], 255)
    vals = roi[mk > 0]
    if len(vals) < 40:
        return None
    t = float(cv2.threshold(vals.reshape(-1, 1).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    best = None
    for pol in (0, 1):
        m = (((roi > t) if pol == 0 else (roi <= t)) & (mk > 0)).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(0.07 * w)), max(3, int(0.18 * h)))))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        for c in cs:
            ar = cv2.contourArea(c)
            if ar < 0.2 * w * h:
                continue
            (rx, ry), (rw, rh), ang = cv2.minAreaRect(c)
            if min(rw, rh) < 3:
                continue
            fill = ar / (rw * rh)
            r = max(rw, rh) / min(rw, rh)
            if fill < 0.85 or not (3.4 <= r <= 5.6):
                continue
            sc = fill * min(1.0, ar / (0.3 * w * h))
            if best is None or sc > best[0]:
                best = (sc, c.reshape(-1, 2).astype(np.float32) + np.array([x0, y0], np.float32))
    return None if best is None else best[1]


def quad_da_contorno(gray, contorno):
    """minAreaRect del contorno -> angoli TL,TR,BR,BL -> raffinamento sul gradiente lato per lato. dict(angoli,w,h,rapporto,roll_deg,qualita,rms) oppure dict(scartata=motivo)."""
    rc = cv2.boxPoints(cv2.minAreaRect(contorno))
    rc = np.array(sorted(rc.tolist(), key=lambda p: p[1]))
    top, bot = sorted(rc[:2].tolist(), key=lambda p: p[0]), sorted(rc[2:].tolist(), key=lambda p: p[0])
    Q = np.array([top[0], top[1], bot[1], bot[0]], float)
    H_, W_ = gray.shape
    x0, y0 = int(max(0, Q[:, 0].min() - 12)), int(max(0, Q[:, 1].min() - 12))
    x1, y1 = int(min(W_, Q[:, 0].max() + 12)), int(min(H_, Q[:, 1].max() + 12))
    crop = gray[y0:y1, x0:x1].astype(np.float32)
    gs = cv2.GaussianBlur(crop, (0, 0), 0.7)
    Qc = Q - np.array([x0, y0])
    lati = [(Qc[0], Qc[1]), (Qc[1], Qc[2]), (Qc[3], Qc[2]), (Qc[0], Qc[3])]      # top, right, bottom, left
    wl, hl = np.linalg.norm(Qc[1] - Qc[0]), np.linalg.norm(Qc[3] - Qc[0])
    rette = []
    qmin, rmax = 1.0, 0.0
    for P0, P1 in lati:
        corto = min(wl, hl)
        raggio = max(2.5, min(5.0, 0.3 * corto))     # la maschera e' gonfia dell'alone: il bordo vero sta entro ~3-4 px verso l'interno/esterno
        pts, pk = T._bordo_lungo_lato(gs, P0, P1, raggio, n=40, margine=0.10)
        r = T._retta_da_punti(pts) if len(pts) >= 12 else None
        if r is None:
            return dict(scartata="fit rette")
        rette.append((r, pk)); qmin, rmax = min(qmin, r[2]), max(rmax, r[3])
    if qmin < T.INL_MIN or rmax > T.RES_MAX:
        return dict(scartata="bordi mal fittati", qualita=float(qmin), rms=float(rmax))
    def inter(a, b):
        (p, t), (q, u) = (a[0][0], a[0][1]), (b[0][0], b[0][1])
        M = np.array([[t[0], -u[0]], [t[1], -u[1]]])
        if abs(np.linalg.det(M)) < 1e-6:
            return None
        s = np.linalg.solve(M, q - p)
        return p + s[0] * t
    t_, r_, b_, l_ = rette
    pts4 = [inter(t_, l_), inter(t_, r_), inter(b_, r_), inter(b_, l_)]
    if any(v is None for v in pts4):
        return dict(scartata="rette parallele")
    ang = np.array(pts4) + np.array([x0, y0])
    at = np.degrees(np.arctan2(*(ang[1] - ang[0])[::-1])); ab = np.degrees(np.arctan2(*(ang[2] - ang[3])[::-1]))
    al = np.degrees(np.arctan2(*(ang[3] - ang[0])[::-1])) - 90; ar = np.degrees(np.arctan2(*(ang[2] - ang[1])[::-1])) - 90
    if abs(at - ab) > 2.5 or abs(al - ar) > 4.0 or abs(al) > 14 or abs(ar) > 14:
        return dict(scartata="bordi non paralleli")
    w = 0.5 * (np.linalg.norm(ang[1] - ang[0]) + np.linalg.norm(ang[2] - ang[3]))
    h = 0.5 * (np.linalg.norm(ang[3] - ang[0]) + np.linalg.norm(ang[2] - ang[1]))
    out = dict(angoli=ang, w=float(w), h=float(h), rapporto=float(w / h), roll_deg=float(0.5 * (at + ab)), qualita=float(qmin), rms=float(rmax))
    if h < MIN_H:
        out["scartata"] = "piccola"
    elif abs(out["roll_deg"]) > T.ROLL_MAX_DEG:
        out["scartata"] = "inclinata"
    elif not (RAPPORTO_LO <= out["rapporto"] <= RAPPORTO_HI):
        out["scartata"] = "rapporto fuori 3,9-5,0 (paraurti/portatarga/non targa)"
    return out


def misura_coppia_sam(gA, gB, rt, boxes, ncc_min=0.6):
    """Per i riquadri YOLO di A: SAM 3 -> quad -> w,h rettificati + disparita' NCC. Ritorna lista di dict di SOLE MISURE."""
    out = []
    if not boxes:
        return out
    cont = maschere_per_boxes(gA, boxes)
    rA = rB = None
    for b, c in zip(boxes, cont):
        T._st("1_riquadri_YOLO")
        if c is None:
            T._st("x_nessuna_maschera_rettangolare"); continue
        T._st("2_maschera_SAM3_ok")
        import targhe_3d as T3
        ci = T3._interno(gA, c)         # regione chiara dentro la maschera (esclude il portatarga scuro) se e' un quadrilatero pieno, altrimenti la maschera
        T._st("2b_regione_interna" if ci is not c else "2b_maschera_intera")
        q = quad_da_contorno(gA, ci)
        if "angoli" not in q or "scartata" in q:
            T._st("x_quad_" + str(q.get("scartata"))); continue
        T._st("3_quad_sub_pixel_ok_rapporto_ok")
        R = rt.pts(q["angoli"], 1)
        if not np.all(np.isfinite(R)):
            continue
        wR = 0.5 * (np.linalg.norm(R[1] - R[0]) + np.linalg.norm(R[2] - R[3]))
        hR = 0.5 * (np.linalg.norm(R[3] - R[0]) + np.linalg.norm(R[2] - R[1]))
        if rA is None:
            rA = cv2.remap(gA, rt.r["m1x"], rt.r["m1y"], cv2.INTER_LINEAR)
            rB = cv2.remap(gB, rt.r["m2x"], rt.r["m2y"], cv2.INTER_LINEAR)
        ytop, ybot = 0.5 * (R[0, 1] + R[1, 1]), 0.5 * (R[3, 1] + R[2, 1])
        xl, xr = 0.5 * (R[0, 0] + R[3, 0]), 0.5 * (R[1, 0] + R[2, 0])
        # finestra NCC: interno del quad (10% dai bordi in x, 15% in y)
        dn = T.disparita_ncc(rA, rB, dict(x1=xl, x2=xr, yt_a_xm=ytop, yb_a_xm=ybot))
        if dn is None or dn[1] < ncc_min or dn[2] > 0.85 * dn[1]:
            T._st("x_ncc_non_affidabile"); continue
        T._st("4_disparita_NCC_ok")
        out.append(dict(w=float(wR), h=float(hR), rapporto=float(wR / hR), d=float(dn[0]), ncc=float(dn[1]), roll=q["roll_deg"], rms=q["rms"], qualita=q["qualita"],
                        cx_raw=float(q["angoli"][:, 0].mean()), cy_raw=float(q["angoli"][:, 1].mean()), cx_rect=float(R[:, 0].mean()), cy_rect=float(R[:, 1].mean()), conf=float(b[4])))
    return out
