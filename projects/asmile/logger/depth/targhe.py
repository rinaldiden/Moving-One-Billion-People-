#!/usr/bin/env python3
"""
targhe.py - rilevatore di targhe + raffinamento sub-pixel del quadrilatero + misura GEOMETRICA stereo (08/12/2026).
Serve al controllo di montaggio (controllo_montaggio.py): le targhe sono oggetti di misura standard gratuiti (altezza 110 mm IT/UE/CH).

PRIVACY (repo pubblico): nessuna immagine ne' ritaglio di targa viene salvato, nessun OCR; si conservano solo numeri geometrici
(angoli, larghezza, altezza, disparita'). Le immagini restano in memoria.

MODELLO: Koushim/yolov8-license-plate-detection (Hugging Face), YOLOv8n, 1 classe, tag licenza MIT. Dichiarazione: l'inferenza usa la libreria
`ultralytics` (AGPL-3.0): uso LOCALE sul Mac, nessuna redistribuzione ne' modello/pesi nel repo. I pesi stanno fuori dal repo (cache HF).

TAGLIE (Tirano: molte svizzere): IT/UE posteriore 520x110 mm, CH posteriore 500x110 (e 300x160 quadrata), moto/quadrate diverse. L'ALTEZZA 110 mm e' comune ai
rettangolari IT e CH e NON risente dell'imbardata della targa (solo la larghezza si accorcia): e' il riferimento principale. La larghezza si usa solo quando il rapporto
w/h identifica il tipo (IT 4,73 contro CH 4,55, separati da una fascia vuota). Scartate: quadrate (rapporto < 3,2), inclinate (rollio nell'immagine > 10 gradi),
sfocate (larghezza del bordo > 2,6 px), piccole (altezza < MIN_H_PX px, larghezza < MIN_W_PX px), bordi mal fittati (residuo > 0,45 px o meno del 55% di inlier).
"""
import os
import numpy as np
import cv2

MODELLO_HF = ("Koushim/yolov8-license-plate-detection", "best.pt")
MIN_H_PX = 11.0          # altezza minima del quadrilatero (110 mm -> a 1117 px di focale e' il limite ~12 m)
MIN_W_PX = 45.0
ROLL_MAX_DEG = 10.0
RAPPORTO_MIN = 3.2       # sotto: targa quadrata/moto -> scartata
TIPI = {"IT/UE 520x110": 520.0 / 110.0, "CH 500x110": 500.0 / 110.0}
BANDA_TIPO = 0.05        # |rapporto - atteso| (in valore relativo) entro cui la larghezza identifica il tipo (targa non imbardata)
SHARP_MAX = 3.4          # larghezza del bordo (contrasto/gradiente): blur sigma ~1,07 px del M12 = ~2,7 px; oltre 3,4 = sfocata davvero
RES_MAX = 0.45
INL_MIN = 0.55

_MODEL = {}
STATS = {}      # imbuto: quante targhe superano ogni stadio (contatori, nessun dato di targa)


def _st(k):
    STATS[k] = STATS.get(k, 0) + 1


def carica_modello():
    if "m" not in _MODEL:
        from huggingface_hub import hf_hub_download
        from ultralytics import YOLO
        p = hf_hub_download(MODELLO_HF[0], MODELLO_HF[1], cache_dir=os.path.expanduser("~/.cache/huggingface/hub"))
        _MODEL["m"] = YOLO(p)
    return _MODEL["m"]


def rileva(gray, conf=0.35, imgsz=1280):
    """Riquadri (x1,y1,x2,y2,conf) delle targhe in un'immagine grigia 8 bit."""
    m = carica_modello()
    img = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR) if gray.ndim == 2 else gray
    r = m.predict(img, imgsz=imgsz, conf=conf, verbose=False, device="cpu")[0]
    return [(float(b[0]), float(b[1]), float(b[2]), float(b[3]), float(c)) for b, c in zip(r.boxes.xyxy.cpu().numpy(), r.boxes.conf.cpu().numpy())]


def _fit_linea(xs, vs, soglia=0.6, iters=120, seed=0):
    """Retta v = a x + b con RANSAC + minimi quadrati sugli inlier. Ritorna (a, b, frazione_inlier, rms) o None."""
    xs, vs = np.asarray(xs, float), np.asarray(vs, float)
    n = len(xs)
    if n < 8:
        return None
    rng = np.random.default_rng(seed)
    best, bn = None, 0
    for _ in range(iters):
        i, j = rng.choice(n, 2, replace=False)
        if abs(xs[i] - xs[j]) < 1e-6:
            continue
        a = (vs[i] - vs[j]) / (xs[i] - xs[j])
        b = vs[i] - a * xs[i]
        inl = np.abs(vs - (a * xs + b)) < soglia
        if inl.sum() > bn:
            best, bn = inl, int(inl.sum())
    if best is None or bn < 6:
        return None
    A = np.c_[xs[best], np.ones(best.sum())]
    a, b = np.linalg.lstsq(A, vs[best], rcond=None)[0]
    res = vs[best] - (a * xs[best] + b)
    return float(a), float(b), float(bn / n), float(np.sqrt(np.mean(res ** 2)))


def _picco_subpixel(prof, lo, hi):
    """Indice sub-pixel del massimo di |prof| in [lo,hi) (parabola sui 3 campioni)."""
    seg = np.abs(prof[lo:hi])
    if len(seg) < 3:
        return None, 0.0
    k = int(np.argmax(seg))
    if k == 0 or k == len(seg) - 1:
        return None, float(seg[k])
    y0, y1, y2 = seg[k - 1], seg[k], seg[k + 1]
    den = y0 - 2 * y1 + y2
    d = 0.0 if abs(den) < 1e-9 else 0.5 * (y0 - y2) / den
    return lo + k + d, float(y1)


def _segmenta_rettangolo(g, cx, cy, bw, bh):
    """Rettangolo (minAreaRect) della regione uniforme che contiene il centro del riquadro: soglia di Otsu nel ritaglio, classe del centro, contorno esterno (i caratteri
    si riempiono), contorno piu' grande che contiene il centro. Ritorna 4 angoli (ritaglio) o None."""
    u8 = np.clip(g, 0, 255).astype(np.uint8)
    t, _ = cv2.threshold(u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    best = None
    for pol in (0, 1):
        m = ((u8 > t) if pol == 0 else (u8 <= t)).astype(np.uint8) * 255
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(0.06 * bw)), max(3, int(0.15 * bh)))))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        for c in cs:
            if cv2.pointPolygonTest(c, (float(cx), float(cy)), False) < 0:
                continue
            ar = cv2.contourArea(c)
            if ar < 0.25 * bw * bh or ar > 2.2 * bw * bh:
                continue
            (rx, ry), (rw, rh), ang = cv2.minAreaRect(c)
            if min(rw, rh) < 3:
                continue
            fill = ar / (rw * rh)
            if fill < 0.80:
                continue
            if best is None or fill > best[0]:
                best = (fill, cv2.boxPoints(((rx, ry), (rw, rh), ang)))
    return None if best is None else best[1]


def _bordo_lungo_lato(gs, P0, P1, raggio, n=40, margine=0.12):
    """Punti di bordo sub-pixel lungo il lato P0->P1: per n campioni, profilo lungo la normale (+-raggio px), massimo di |derivata| con parabola. Ritorna (punti Nx2, picchi)."""
    from scipy.ndimage import map_coordinates
    d = P1 - P0
    L = np.linalg.norm(d)
    t = d / L
    nrm = np.array([-t[1], t[0]])
    pts, pk = [], []
    ss = np.linspace(margine, 1 - margine, n)
    off = np.arange(-raggio, raggio + 0.01, 0.5)
    for s in ss:
        c = P0 + s * d
        xs = c[0] + off * nrm[0]
        ys = c[1] + off * nrm[1]
        prof = map_coordinates(gs, [ys, xs], order=1, mode="nearest")
        der = np.gradient(prof, 0.5)
        k = int(np.argmax(np.abs(der)))
        if 0 < k < len(der) - 1:
            y0, y1, y2 = abs(der[k - 1]), abs(der[k]), abs(der[k + 1])
            den = y0 - 2 * y1 + y2
            dk = 0.0 if abs(den) < 1e-9 else 0.5 * (y0 - y2) / den
            o = off[k] + dk * 0.5
            pts.append(c + o * nrm)
            pk.append(float(abs(der[k])))
    return np.array(pts), np.array(pk)


def _retta_da_punti(P, soglia=0.5, iters=100, seed=0):
    """Retta totale (punto, direzione) con RANSAC + SVD sugli inlier; ritorna (p0, t, frazione, rms)."""
    n = len(P)
    if n < 8:
        return None
    rng = np.random.default_rng(seed)
    best, bn = None, 0
    for _ in range(iters):
        i, j = rng.choice(n, 2, replace=False)
        d = P[j] - P[i]
        L = np.linalg.norm(d)
        if L < 1e-6:
            continue
        nr = np.array([-d[1], d[0]]) / L
        inl = np.abs((P - P[i]) @ nr) < soglia
        if inl.sum() > bn:
            best, bn = inl, int(inl.sum())
    if best is None or bn < 6:
        return None
    Q = P[best]
    c = Q.mean(0)
    u, sv, vt = np.linalg.svd(Q - c)
    t = vt[0]
    nr = np.array([-t[1], t[0]])
    rms = float(np.sqrt(np.mean(((Q - c) @ nr) ** 2)))
    return c, t, bn / n, rms


def raffina_quad(gray, box, up=1):
    """Quadrilatero SUB-PIXEL della targa: (1) rettangolo iniziale dalla regione uniforme che contiene il centro del riquadro (Otsu + contorno + minAreaRect);
    (2) per ciascuno dei 4 lati, punti di bordo sub-pixel lungo la normale (picco della derivata con parabola) e retta con RANSAC; (3) angoli = intersezioni.
    Ritorna dict(angoli 4x2 [TL,TR,BR,BL] in coordinate immagine, w, h, roll_deg, rapporto, qualita...) oppure dict(scartata=motivo)."""
    x1, y1, x2, y2, c = box
    Hh, Ww = gray.shape[:2]
    bw, bh = x2 - x1, y2 - y1
    if bh < MIN_H_PX * 0.6 or bw < MIN_W_PX * 0.6:
        return dict(scartata="piccola")
    px, py = max(6.0, 0.25 * bw), max(6.0, 0.7 * bh)
    X0, Y0 = int(max(0, np.floor(x1 - px))), int(max(0, np.floor(y1 - py)))
    X1, Y1 = int(min(Ww, np.ceil(x2 + px))), int(min(Hh, np.ceil(y2 + py)))
    crop = gray[Y0:Y1, X0:X1].astype(np.float32)
    if crop.shape[0] < 10 or crop.shape[1] < 20:
        return dict(scartata="bordo immagine")
    g = cv2.GaussianBlur(crop, (0, 0), 1.0)
    cxl, cyl = 0.5 * (x1 + x2) - X0, 0.5 * (y1 + y2) - Y0
    rc = _segmenta_rettangolo(g, cxl, cyl, bw, bh)
    if rc is None:
        return dict(scartata="regione non rettangolare")
    # ordina TL,TR,BR,BL (lato lungo = orizzontale)
    c0 = rc.mean(0)
    ang = np.arctan2(rc[:, 1] - c0[1], rc[:, 0] - c0[0])
    rc = rc[np.argsort(ang)]            # in senso orario (y verso il basso): TR? riordina per posizione
    rc = np.array(sorted(rc.tolist(), key=lambda p: p[1]))
    top, bot = sorted(rc[:2].tolist(), key=lambda p: p[0]), sorted(rc[2:].tolist(), key=lambda p: p[0])
    Q = np.array([top[0], top[1], bot[1], bot[0]], float)
    gs = cv2.GaussianBlur(crop, (0, 0), 0.7)
    lati = [(Q[0], Q[1]), (Q[1], Q[2]), (Q[3], Q[2]), (Q[0], Q[3])]      # top, right, bottom, left
    rette = []
    qmin, rmax = 1.0, 0.0
    for P0, P1 in lati:
        raggio = max(2.5, 0.25 * min(np.linalg.norm(Q[3] - Q[0]), np.linalg.norm(Q[1] - Q[0])))
        pts, pk = _bordo_lungo_lato(gs, P0, P1, raggio)
        r = _retta_da_punti(pts) if len(pts) >= 12 else None
        if r is None:
            return dict(scartata="fit rette")
        rette.append((r, pk))
        qmin, rmax = min(qmin, r[2]), max(rmax, r[3])
    if qmin < INL_MIN or rmax > RES_MAX:
        return dict(scartata="bordi mal fittati", qualita=float(qmin), rms=float(rmax))
    def inter(a, b):
        (p, t), (q, u) = (a[0][0], a[0][1]), (b[0][0], b[0][1])
        M = np.array([[t[0], -u[0]], [t[1], -u[1]]])
        if abs(np.linalg.det(M)) < 1e-6:
            return None
        s = np.linalg.solve(M, q - p)
        return p + s[0] * t
    top_, right_, bot_, left_ = rette
    TL, TR, BR, BL = inter(top_, left_), inter(top_, right_), inter(bot_, right_), inter(bot_, left_)
    if any(v is None for v in (TL, TR, BR, BL)):
        return dict(scartata="rette parallele")
    ang_ = np.array([TL, TR, BR, BL]) + np.array([X0, Y0])
    at = np.degrees(np.arctan2(*(ang_[1] - ang_[0])[::-1])); ab = np.degrees(np.arctan2(*(ang_[2] - ang_[3])[::-1]))
    al = np.degrees(np.arctan2(*(ang_[3] - ang_[0])[::-1])) - 90; ar = np.degrees(np.arctan2(*(ang_[2] - ang_[1])[::-1])) - 90
    if abs(at - ab) > 2.5 or abs(al - ar) > 4.0 or abs(al) > 14 or abs(ar) > 14:
        return dict(scartata="bordi non paralleli", qualita=float(qmin), rms=float(rmax))
    w = 0.5 * (np.linalg.norm(ang_[1] - ang_[0]) + np.linalg.norm(ang_[2] - ang_[3]))
    h = 0.5 * (np.linalg.norm(ang_[3] - ang_[0]) + np.linalg.norm(ang_[2] - ang_[1]))
    roll = float(0.5 * (at + ab))
    sharp = []
    for r, pk in (top_, bot_):
        pass
    # nitidezza: contrasto attraverso il bordo / picco della derivata (px), sui bordi top e bottom
    sh = []
    for (r, pk), (P0, P1) in ((top_, lati[0]), (bot_, lati[2])):
        from scipy.ndimage import map_coordinates
        d = P1 - P0; t = d / np.linalg.norm(d); nrm = np.array([-t[1], t[0]])
        mid = r[0]
        a1 = map_coordinates(gs, [[mid[1] + 3 * nrm[1] - X0 * 0], [mid[0] + 3 * nrm[0]]], order=1, mode="nearest")[0]
        a2 = map_coordinates(gs, [[mid[1] - 3 * nrm[1]], [mid[0] - 3 * nrm[0]]], order=1, mode="nearest")[0]
        sh.append(abs(a1 - a2) / max(float(np.median(pk)), 1e-6))
    sharp = float(np.mean(sh))
    out = dict(angoli=ang_, w=float(w), h=float(h), roll_deg=roll, rapporto=float(w / h), cx=float(ang_[:, 0].mean()), cy=float(ang_[:, 1].mean()),
               x_sx=float(0.5 * (ang_[0, 0] + ang_[3, 0])), x_dx=float(0.5 * (ang_[1, 0] + ang_[2, 0])), qualita=float(qmin), rms=float(rmax), nitidezza_px=sharp, conf=c)
    if h < MIN_H_PX or w < MIN_W_PX:
        out["scartata"] = "piccola"
    elif abs(roll) > ROLL_MAX_DEG:
        out["scartata"] = "inclinata"
    elif out["rapporto"] < RAPPORTO_MIN:
        out["scartata"] = "quadrata/moto"
    elif sharp > SHARP_MAX:
        out["scartata"] = "sfocata"
    return out


def tipo_da_rapporto(r):
    """IT/UE o CH se il rapporto w/h cade in una fascia (+-BANDA_TIPO) e non nell'altra; None se ambiguo. Una targa imbardata ha rapporto PIU' BASSO: le fasce sono
    asimmetriche solo da sotto (non si fidano della larghezza se il rapporto e' nella zona di sovrapposizione IT-imbardata/CH-frontale)."""
    a, b = TIPI["IT/UE 520x110"], TIPI["CH 500x110"]
    inA = abs(r / a - 1) <= BANDA_TIPO and r > (a + b) / 2 + 0.05
    inB = abs(r / b - 1) <= 0.03 and r < (a + b) / 2 - 0.05
    if inA and not inB:
        return "IT/UE 520x110"
    if inB and not inA:
        return "CH 500x110"
    return None


def linee_orizzontali(gray, box):
    """Bordo SUPERIORE e INFERIORE della targa come due rette sub-pixel (picco del gradiente verticale con parabola, RANSAC) cercate nelle colonne centrali del riquadro
    YOLO (il riquadro puo' tagliare la targa in larghezza: l'altezza resta ben definita). Ritorna dict(h, roll_deg, cy, xr_min/xr_max, rette, qualita, rms, nitidezza_px, conf) o dict(scartata=...)."""
    x1, y1, x2, y2, conf = box
    Hh, Ww = gray.shape[:2]
    bw, bh = x2 - x1, y2 - y1
    if bh < MIN_H_PX * 0.6 or bw < MIN_W_PX * 0.6:
        return dict(scartata="piccola")
    X0, X1 = int(max(0, np.floor(x1))), int(min(Ww, np.ceil(x2)))
    Y0, Y1 = int(max(0, np.floor(y1 - 0.5 * bh))), int(min(Hh, np.ceil(y2 + 0.5 * bh)))
    crop = gray[Y0:Y1, X0:X1].astype(np.float32)
    if crop.shape[0] < 10 or crop.shape[1] < 20:
        return dict(scartata="bordo immagine")
    g = cv2.GaussianBlur(crop, (0, 0), 0.8)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 8.0
    oy = y1 - Y0
    cols = np.arange(int(0.10 * crop.shape[1]), int(0.90 * crop.shape[1]))
    def cerca(y_att):
        lo, hi = int(max(1, y_att - 0.35 * bh)), int(min(crop.shape[0] - 1, y_att + 0.35 * bh))
        xs, ys, pk, sg = [], [], [], []
        for x in cols:
            y, p = _picco_subpixel(gy[:, x], lo, hi)
            if y is not None:
                xs.append(x); ys.append(y); pk.append(p); sg.append(np.sign(gy[int(round(y)), x]))
        return np.array(xs), np.array(ys), np.array(pk), np.array(sg)
    t, b = cerca(oy), cerca(oy + bh)
    if len(t[0]) < 8 or len(b[0]) < 8:
        return dict(scartata="bordi non trovati")
    ft, fb = _fit_linea(t[0], t[1], 0.6), _fit_linea(b[0], b[1], 0.6)
    if ft is None or fb is None:
        return dict(scartata="fit rette")
    q, rms = min(ft[2], fb[2]), max(ft[3], fb[3])
    if q < INL_MIN or rms > RES_MAX:
        return dict(scartata="bordi mal fittati", qualita=float(q), rms=float(rms))
    at, ab = np.degrees(np.arctan(ft[0])), np.degrees(np.arctan(fb[0]))
    if abs(at - ab) > 2.5:
        return dict(scartata="bordi non paralleli", qualita=float(q), rms=float(rms))
    xm = 0.5 * crop.shape[1]
    yt, yb = ft[0] * xm + ft[1], fb[0] * xm + fb[1]
    if yb <= yt:
        return dict(scartata="bordi incrociati")
    h = float((yb - yt) * np.cos(np.radians(0.5 * (at + ab))))
    if not (0.55 < h / bh < 1.6):
        return dict(scartata="altezza incoerente col riquadro")
    pk = float(np.median(np.r_[t[2], b[2]]))
    con = np.median([abs(g[min(crop.shape[0] - 1, int(yt) + 3), x] - g[max(0, int(yt) - 3), x]) for x in cols[::4]])
    nit = float(con / max(pk, 1e-6))
    out = dict(h=h, roll_deg=float(0.5 * (at + ab)), cy=float(Y0 + 0.5 * (yt + yb)), x1=float(x1), x2=float(x2), yt_a_xm=float(Y0 + yt), yb_a_xm=float(Y0 + yb), xm=float(X0 + xm),
               rette=dict(top=(float(ft[0]), float(ft[1] + Y0), float(X0)), bot=(float(fb[0]), float(fb[1] + Y0), float(X0))), qualita=float(q), rms=float(rms), nitidezza_px=nit,
               conf=float(conf), w_box=float(bw), rapporto_box=float(bw / h))
    if h < MIN_H_PX:
        out["scartata"] = "piccola"
    elif abs(out["roll_deg"]) > ROLL_MAX_DEG:
        out["scartata"] = "inclinata"
    elif nit > SHARP_MAX:
        out["scartata"] = "sfocata"
    return out


def disparita_ncc(rA, rB, la, y_tol=2):
    """Disparita' SUB-PIXEL del centro targa per correlazione (NCC) fra le immagini RETTIFICATE: modello = fascia tra i bordi superiore e inferiore (70% interno) e
    colonne centrali del riquadro nella A; ricerca lungo la stessa riga nella B. Ritorna (d, picco NCC, secondo picco) o None."""
    x1, x2 = la["x1"], la["x2"]
    yt, yb = la["yt_a_xm"], la["yb_a_xm"]
    if not np.all(np.isfinite([x1, x2, yt, yb])) or x2 - x1 < 10 or yb - yt < 4:
        return None
    hh = yb - yt
    ya0, ya1 = int(round(yt + 0.15 * hh)), int(round(yb - 0.15 * hh))
    xa0, xa1 = int(round(x1 + 0.1 * (x2 - x1))), int(round(x2 - 0.1 * (x2 - x1)))
    if ya1 - ya0 < 4 or xa1 - xa0 < 12 or ya0 < 0 or xa0 < 0 or ya1 > rA.shape[0] or xa1 > rA.shape[1]:
        return None
    tpl = rA[ya0:ya1, xa0:xa1].astype(np.float32)
    if tpl.std() < 3.0:
        return None
    ys0, ys1 = max(0, ya0 - y_tol), min(rB.shape[0], ya1 + y_tol)
    xs0 = max(0, xa0 - 160)
    xs1 = min(rB.shape[1], xa1 + 10)
    strip = rB[ys0:ys1, xs0:xs1].astype(np.float32)
    if strip.shape[0] < tpl.shape[0] or strip.shape[1] < tpl.shape[1]:
        return None
    try:
        res = cv2.matchTemplate(strip, np.ascontiguousarray(tpl), cv2.TM_CCOEFF_NORMED)
    except cv2.error:
        return None
    r = res.max(axis=0)
    k = int(np.argmax(r))
    if k == 0 or k == len(r) - 1:
        return None
    y0_, y1_, y2_ = r[k - 1], r[k], r[k + 1]
    den = y0_ - 2 * y1_ + y2_
    dk = 0.0 if abs(den) < 1e-9 else 0.5 * (y0_ - y2_) / den
    xb = xs0 + k + dk
    sec = float(np.max(np.r_[r[:max(0, k - 4)], r[k + 5:]])) if len(r) > 10 else 0.0
    return float(xa0 - xb), float(y1_), sec


# ---------------------------------------------------------------------------------------------- misura stereo
def misura_coppia(gA, gB, rt, conf=0.3, y_tol=6.0, ncc_min=0.55):
    """Targhe della coppia A (sinistra fisica) / B (destra fisica). Il rilevatore gira SOLO sulla A (la B puo' avere esposizione/contrasto diversi e perdere la targa);
    tutto il resto sulle immagini RETTIFICATE: bordi sup/inf sub-pixel della targa in A (altezza), disparita' del centro per NCC, riquadro corrispondente in B (spostato di d)
    e stessi bordi sub-pixel in B (altezza di controllo A/B). Ritorna lista di dict di SOLE MISURE (niente immagini)."""
    out = []
    boxes = rileva(gA, conf)
    if not boxes:
        return out
    for _ in boxes:
        _st('1_riquadri_YOLO_in_A')
    rA = cv2.remap(gA, rt.r["m1x"], rt.r["m1y"], cv2.INTER_LINEAR)
    rB = cv2.remap(gB, rt.r["m2x"], rt.r["m2y"], cv2.INTER_LINEAR)
    for b in boxes:
        x1, y1, x2, y2, c = b
        corn = rt.pts(np.array([[x1, y1], [x2, y1], [x1, y2], [x2, y2]]), 1)
        if not np.all(np.isfinite(corn)):
            continue
        br = (float(corn[[0, 2], 0].mean()), float(corn[[0, 1], 1].mean()), float(corn[[1, 3], 0].mean()), float(corn[[2, 3], 1].mean()), c)
        a_ = linee_orizzontali(rA, br)
        if "h" not in a_ or "scartata" in a_:
            _st('x_scartata_A_' + str(a_.get('scartata')))
            continue
        _st('2_bordi_sub_pixel_A_ok')
        dn = disparita_ncc(rA, rB, dict(x1=br[0], x2=br[2], yt_a_xm=a_["yt_a_xm"], yb_a_xm=a_["yb_a_xm"]))
        if dn is None or dn[1] < ncc_min or dn[2] > 0.85 * dn[1]:
            _st('x_ncc_non_affidabile')
            continue
        _st('3_disparita_NCC_ok')
        bB = (br[0] - dn[0], br[1], br[2] - dn[0], br[3], c)
        b_ = linee_orizzontali(rB, bB)
        if "h" not in b_ or "scartata" in b_:
            _st('x_scartata_B_' + str(b_.get('scartata')))
            continue
        if not (0.85 < a_["h"] / b_["h"] < 1.18):
            _st('x_altezze_A_B_incoerenti')
            continue
        _st('4_bordi_B_ok_altezze_coerenti')
        out.append(dict(hA=a_["h"], hB=b_["h"], d_ncc=dn[0], ncc=dn[1], ncc_secondo=dn[2], rollA=a_["roll_deg"], rmsA=a_["rms"], rmsB=b_["rms"], nitA=a_["nitidezza_px"],
                        nitB=b_["nitidezza_px"], conf=float(c), w_box=a_["w_box"], rapporto_box=a_["rapporto_box"], cx_raw=0.5 * (x1 + x2), cy_raw=0.5 * (y1 + y2),
                        cx_rect=float(a_["xm"]), cy_rect=float(a_["cy"]), dy_bordi=float(0.5 * ((a_["yt_a_xm"] + a_["yb_a_xm"]) - (b_["yt_a_xm"] + b_["yb_a_xm"])))))
    return out
