#!/usr/bin/env python3
"""
targhe_3d.py - targhe VISTE DI TRAVERSO (la maggior parte nei giri veri: auto parcheggiate in obliquo): larghezza e altezza in 3D dai 4 angoli in stereo.
Nessuna immagine/maschera/OCR salvata, solo numeri.

Idea: con i 4 angoli della targa in A e in B (immagini RETTIFICATE) si hanno 4 disparita' d_k; ogni angolo e' un punto 3D P_k = B/(d_k+d0) * (x_k-cx, y_k-cy, f).
La lunghezza 3D dei lati (larghezza W, altezza 110 mm) e' INDIPENDENTE dall'imbardata della targa e proporzionale a B: ogni targa da' 4 equazioni in (B, d0), il
tipo (W = 520 IT/UE o 500 CH) si legge dal rapporto 3D larghezza/altezza (scala-invariante). Niente focale ne' angolo di vista.
Pipeline: YOLO su A -> riquadro in coordinate rettificate -> SAM 3 su A rettificata (prompt = riquadro) -> quad prospettico (approssimazione a 4 vertici + bordi sub-pixel) ->
NCC del centro -> riquadro spostato in B rettificata -> SAM 3 + quad in B -> angoli A/B (stessa riga, |dy| medio <= 2,5 px).
"""
import cv2
import numpy as np

import targhe as T
import targhe_sam as TS

W_IT, W_CH, H_T = 0.520, 0.500, 0.110
DY_MAX = 2.5


def quad_prospettico(gray, contorno, raggio_max=5.0):
    """Quadrilatero (TL,TR,BR,BL) con lati rifiniti sul gradiente, ammessa la prospettiva (lati non paralleli). dict(angoli, qualita, rms) o dict(scartata)."""
    hull = cv2.convexHull(contorno.astype(np.float32))
    per = cv2.arcLength(hull, True)
    poly = None
    for eps in (0.02, 0.03, 0.045, 0.06, 0.08):
        ap = cv2.approxPolyDP(hull, eps * per, True).reshape(-1, 2)
        if len(ap) == 4:
            poly = ap; break
    if poly is None:
        return dict(scartata="non e' un quadrilatero")
    c0 = poly.mean(0)
    ang = np.arctan2(poly[:, 1] - c0[1], poly[:, 0] - c0[0])
    P = poly[np.argsort(ang)]                       # senso orario in coordinate immagine (y in giu'): da -pi: sinistra-alto ...
    # riordina TL, TR, BR, BL: i due con y minore = alto
    P = np.array(sorted(P.tolist(), key=lambda p: p[1]))
    top, bot = sorted(P[:2].tolist(), key=lambda p: p[0]), sorted(P[2:].tolist(), key=lambda p: p[0])
    Q = np.array([top[0], top[1], bot[1], bot[0]], float)
    H_, W_ = gray.shape
    x0, y0 = int(max(0, Q[:, 0].min() - 12)), int(max(0, Q[:, 1].min() - 12))
    x1, y1 = int(min(W_, Q[:, 0].max() + 12)), int(min(H_, Q[:, 1].max() + 12))
    crop = gray[y0:y1, x0:x1].astype(np.float32)
    if crop.shape[0] < 8 or crop.shape[1] < 12:
        return dict(scartata="bordo immagine")
    gs = cv2.GaussianBlur(crop, (0, 0), 0.7)
    Qc = Q - np.array([x0, y0])
    lati = [(Qc[0], Qc[1]), (Qc[3], Qc[2]), (Qc[0], Qc[3]), (Qc[1], Qc[2])]        # top, bottom, left, right
    rette = []
    qmin, rmax = 1.0, 0.0
    corto = min(np.linalg.norm(Qc[3] - Qc[0]), np.linalg.norm(Qc[1] - Qc[0]))
    for P0, P1 in lati:
        raggio = max(2.5, min(raggio_max, 0.3 * corto))
        pts, pk = T._bordo_lungo_lato(gs, P0, P1, raggio, n=40, margine=0.10)
        r = T._retta_da_punti(pts) if len(pts) >= 12 else None
        if r is None:
            return dict(scartata="fit rette")
        rette.append(r); qmin, rmax = min(qmin, r[2]), max(rmax, r[3])
    if qmin < T.INL_MIN or rmax > T.RES_MAX:
        return dict(scartata="bordi mal fittati", qualita=float(qmin), rms=float(rmax))
    def inter(a, b):
        (p, t), (q, u) = (a[0], a[1]), (b[0], b[1])
        M = np.array([[t[0], -u[0]], [t[1], -u[1]]])
        if abs(np.linalg.det(M)) < 1e-6:
            return None
        s = np.linalg.solve(M, q - p)
        return p + s[0] * t
    top_, bot_, lef_, rig_ = rette
    pts4 = [inter(top_, lef_), inter(top_, rig_), inter(bot_, rig_), inter(bot_, lef_)]
    if any(v is None for v in pts4):
        return dict(scartata="rette parallele")
    A = np.array(pts4) + np.array([x0, y0])
    # convesso e con orientamento coerente
    cr = [float((A[(i + 1) % 4] - A[i])[0] * (A[(i + 2) % 4] - A[(i + 1) % 4])[1] - (A[(i + 1) % 4] - A[i])[1] * (A[(i + 2) % 4] - A[(i + 1) % 4])[0]) for i in range(4)]
    if not (all(c > 0 for c in cr) or all(c < 0 for c in cr)):
        return dict(scartata="quadrilatero non convesso")
    if np.linalg.norm(A[1] - A[0]) < 25 or np.linalg.norm(A[3] - A[0]) < 8:
        return dict(scartata="piccola")
    return dict(angoli=A, qualita=float(qmin), rms=float(rmax))


def _interno(gray, contorno):
    """La maschera SAM include spesso il portatarga scuro. Regione piu' CHIARA dentro la maschera (Otsu sui soli pixel della maschera, chiusura per riempire i caratteri):
    se e' un quadrilatero pieno (solidita' >= 0,9, area 25-95% della maschera) sostituisce la maschera; altrimenti resta la maschera."""
    x, y, w, h = cv2.boundingRect(contorno.astype(np.int32))
    H_, W_ = gray.shape
    x0, y0, x1, y1 = max(0, x - 2), max(0, y - 2), min(W_, x + w + 2), min(H_, y + h + 2)
    roi = gray[y0:y1, x0:x1]
    mk = np.zeros(roi.shape, np.uint8)
    cv2.fillPoly(mk, [(contorno - np.array([x0, y0])).astype(np.int32)], 255)
    vals = roi[mk > 0]
    if len(vals) < 60:
        return contorno
    t = float(cv2.threshold(vals.reshape(-1, 1).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0])
    m = ((roi > t) & (mk > 0)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(0.07 * w)), max(3, int(0.18 * h)))))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cs:
        return contorno
    c = max(cs, key=cv2.contourArea)
    ar, am = cv2.contourArea(c), cv2.contourArea(contorno.astype(np.float32))
    hull = cv2.contourArea(cv2.convexHull(c))
    if hull < 1 or ar / hull < 0.9 or not (0.25 <= ar / max(am, 1) <= 0.95):
        return contorno
    return c.reshape(-1, 2).astype(np.float32) + np.array([x0, y0], np.float32)


def _sam_quad(gray, box):
    cs = TS.maschere_per_boxes(gray, [box])
    if cs[0] is None:
        return dict(scartata="nessuna maschera")
    return quad_prospettico(gray, _interno(gray, cs[0]))


def _rect_a_raw(rt, cam, pts):
    """Punti rettificati (x,y) -> coordinate grezze della camera (campionando le mappe di rettifica)."""
    from scipy.ndimage import map_coordinates
    m = (rt.r["m1x"], rt.r["m1y"]) if cam == 1 else (rt.r["m2x"], rt.r["m2y"])
    pts = np.asarray(pts, float)
    x = map_coordinates(m[0], [pts[:, 1], pts[:, 0]], order=1, mode="nearest")
    y = map_coordinates(m[1], [pts[:, 1], pts[:, 0]], order=1, mode="nearest")
    return np.stack([x, y], 1)


def misura_coppia_3d(gA, gB, rt, boxes, ncc_min=0.6):
    """Per ogni riquadro YOLO di A: SAM 3 + quad in A e B GREZZE (nessun ricampionamento), poi angoli RETTIFICATI per la 3D. Il riquadro in B = riquadro A spostato di d (NCC sulle
    immagini rettificate) e riportato alle coordinate grezze con le mappe di rettifica. Ritorna lista di dict di SOLE MISURE."""
    out = []
    if not boxes:
        return out
    rA = cv2.remap(gA, rt.r["m1x"], rt.r["m1y"], cv2.INTER_LINEAR)
    rB = cv2.remap(gB, rt.r["m2x"], rt.r["m2y"], cv2.INTER_LINEAR)
    for b in boxes:
        T._st("1_riquadri_YOLO")
        qa = _sam_quad(gA, b)
        if "angoli" not in qa:
            T._st("x_A_" + str(qa.get("scartata"))); continue
        T._st("2_quad_prospettico_A_ok")
        Ar = rt.pts(qa["angoli"], 1)
        if not np.all(np.isfinite(Ar)):
            continue
        dn = T.disparita_ncc(rA, rB, dict(x1=float(Ar[:, 0].min()), x2=float(Ar[:, 0].max()), yt_a_xm=float(Ar[[0, 1], 1].mean()), yb_a_xm=float(Ar[[2, 3], 1].mean())))
        if dn is None or dn[1] < ncc_min or dn[2] > 0.85 * dn[1]:
            T._st("x_ncc_non_affidabile"); continue
        T._st("3_disparita_NCC_ok")
        qA = qa["angoli"]
        shifted = Ar - np.array([dn[0], 0.0])
        rawB = _rect_a_raw(rt, 2, shifted)
        bB = [float(rawB[:, 0].min() - 3), float(rawB[:, 1].min() - 3), float(rawB[:, 0].max() + 3), float(rawB[:, 1].max() + 3), float(b[4])]
        qb = _sam_quad(gB, bB)
        if "angoli" not in qb:
            T._st("x_B_" + str(qb.get("scartata"))); continue
        Br = rt.pts(qb["angoli"], 2)
        dy = Ar[:, 1] - Br[:, 1]
        d = Ar[:, 0] - Br[:, 0]
        if not np.all(np.isfinite(Br)) or np.abs(dy).mean() > DY_MAX or np.any(d < 1.5) or abs(d.mean() - dn[0]) > 0.15 * dn[0] + 2.0:
            T._st("x_angoli_A_B_incoerenti"); continue
        T._st("4_angoli_A_B_coerenti")
        out.append(dict(A=Ar, B=Br, d_ncc=float(dn[0]), ncc=float(dn[1]), qA=qa["qualita"], qB=qb["qualita"], rmsA=qa["rms"], rmsB=qb["rms"], conf=float(b[4]),
                        cx_raw=float(0.5 * (b[0] + b[2])), cy_raw=float(0.5 * (b[1] + b[3]))))
    return out


def punti3d(A, d, f, cx, cy, B, d0):
    """Angoli -> punti 3D (m) con baseline B e offset d0: P = B/(d+d0) * (x-cx, y-cy, f)."""
    dd = d + d0
    return np.stack([B * (A[:, 0] - cx) / dd, B * (A[:, 1] - cy) / dd, B * f / dd], 1)


def lati3d(o, f, cx, cy, B, d0):
    P = punti3d(o["A"], o["A"][:, 0] - o["B"][:, 0], f, cx, cy, B, d0)
    wt, wb = np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[2] - P[3])
    hl, hr = np.linalg.norm(P[3] - P[0]), np.linalg.norm(P[2] - P[1])
    return wt, wb, hl, hr, P


def stima_3d(tr, B_uso_mm, f, cx, cy, boot=200, seed=1):
    """tr: lista di tracce (liste di osservazioni). Ogni osservazione pesa 1/n della sua targa. Incognite: B (m) e d0 (px); tipo W_i per traccia dal rapporto 3D larghezza/altezza.
    Ritorna dict con le tre varianti (tutto_IT, tutto_CH, tipo_dal_rapporto) e gli scarti; niente dati di targa."""
    from scipy.optimize import least_squares
    out = dict(n_targhe=len(tr), n_osservazioni=int(sum(len(t) for t in tr)))
    if len(tr) < 3:
        return out
    B0 = B_uso_mm / 1000.0

    def residui(p, Wi, ix):
        B, d0 = p
        r = []
        for i in ix:
            wgt = 1.0 / np.sqrt(len(tr[i]))
            for o in tr[i]:
                wt, wb, hl, hr, _ = lati3d(o, f, cx, cy, B, d0)
                r += [wgt * (wt - Wi[i]) / Wi[i], wgt * (wb - Wi[i]) / Wi[i], 0.3 * wgt * (hl - H_T) / H_T, 0.3 * wgt * (hr - H_T) / H_T]
        return np.array(r)

    def fit(ix, Wi):
        s = least_squares(residui, [B0, 0.0], args=(Wi, ix), loss="soft_l1", f_scale=0.03, x_scale=[0.01, 1.0], bounds=([0.5 * B0, -10], [1.5 * B0, 10]))
        return s.x

    allx = np.arange(len(tr))
    def tipi(B, d0):
        rr = []
        for t in tr:
            v = [(lati3d(o, f, cx, cy, B, d0)[0] + lati3d(o, f, cx, cy, B, d0)[1]) / (lati3d(o, f, cx, cy, B, d0)[2] + lati3d(o, f, cx, cy, B, d0)[3]) for o in t]
            rr.append(float(np.median(v)))
        return np.array(rr)
    rng = np.random.default_rng(seed)
    out["varianti"] = {}
    for nome in ("tutto_IT", "tutto_CH", "tipo_dal_rapporto"):
        if nome == "tutto_IT":
            Wi = np.full(len(tr), W_IT)
        elif nome == "tutto_CH":
            Wi = np.full(len(tr), W_CH)
        else:
            B, d0 = fit(allx, np.full(len(tr), W_IT))
            for _ in range(2):
                r = tipi(B, d0)
                Wi = np.where(np.abs(r - 520 / 110) <= np.abs(r - 500 / 110), W_IT, W_CH)
                B, d0 = fit(allx, Wi)
            out["rapporti_3d_per_targa"] = [round(float(x), 2) for x in r]
            out["frazione_CH_assegnata"] = float(np.mean(Wi == W_CH))
        B, d0 = fit(allx, Wi)
        bs = []
        for _ in range(boot):
            ix = rng.integers(0, len(tr), len(tr))
            try:
                bs.append(fit(ix, Wi))
            except Exception:
                pass
        bs = np.array(bs)
        out["varianti"][nome] = dict(B_mm=float(B * 1000), B_sigma_mm=float(np.std(bs[:, 0]) * 1000) if len(bs) > 20 else None, d0_px=float(d0), d0_sigma_px=float(np.std(bs[:, 1])) if len(bs) > 20 else None,
                                     scarto_da_B_in_uso_pct=float(100 * (B / B0 - 1)))
    return out
