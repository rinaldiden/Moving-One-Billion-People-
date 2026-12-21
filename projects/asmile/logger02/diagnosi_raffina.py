#!/usr/bin/env python3
"""diagnosi_raffina.py — prova: la dispersione di dy fra corrispondenze (0,3 px da fermo, 0,8 px in moto) viene dalla
LOCALIZZAZIONE dei punti SIFT (rumore di misura) o da una vera struttura del dy? Per un campione di coppie in moto rifaccio
ogni corrispondenza con un affinamento a patch (NCC 21x21 su B, parabola sub-pixel in y e x) e confronto la dispersione.
Uso: nice python3 logger02/diagnosi_raffina.py --calib J --a SESS_A --b SESS_B --n 40"""
import argparse, os, sys
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import diagnosi_estrai as E
from diagnosi_analisi import fit
cv2.setNumThreads(2)

def sub(c, i):
    if i <= 0 or i >= len(c) - 1: return 0.0
    a, b, d = c[i - 1], c[i], c[i + 1]; den = a - 2 * b + d
    return 0.0 if abs(den) < 1e-9 else 0.5 * (a - d) / den

def raffina(ra, rb, pts, h=10, s=4):
    out = []
    for (x, y, dy, d) in pts:
        xa, ya = int(round(x)), int(round(y)); xb, yb = int(round(x - d)), int(round(y + dy))
        if min(xa, ya, xb, yb) < h + s + 2 or xa > ra.shape[1] - h - s - 3 or xb > rb.shape[1] - h - s - 3 or ya > ra.shape[0] - h - s - 3 or yb > rb.shape[0] - h - s - 3:
            continue
        T = ra[ya - h:ya + h + 1, xa - h:xa + h + 1]
        if T.std() < 6: continue
        W = rb[yb - h - s:yb + h + s + 1, xb - h - s:xb + h + s + 1]
        r = cv2.matchTemplate(W, T, cv2.TM_CCOEFF_NORMED)
        j, i = np.unravel_index(np.argmax(r), r.shape)
        if r[j, i] < 0.9: continue
        ddy = j - s + sub(r[:, i], j); ddx = i - s + sub(r[j, :], i)
        # coordinata sub-pixel anche del punto A: il template e' centrato su (xa,ya) interi; la posizione vera e' (x,y)
        out.append((xa, ya, (yb + ddy) - ya, xa - (xb + ddx)))
    return np.array(out)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--calib"); ap.add_argument("--a"); ap.add_argument("--b"); ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--movimento", action="store_true"); a = ap.parse_args()
    S = E.rettifica(a.calib); A, B = E.pezzi(a.a, "A"), E.pezzi(a.b, "B"); G = E.imu(a.a)
    C = E.coppie(A, B, 1.5, G)
    if a.movimento:
        gg = np.array([[np.interp(c[0], G[:, 0], G[:, k]) for k in (4, 5, 6)] for c in C])
        gm = np.linalg.norm(gg - np.median(gg, 0), axis=1); C = [C[i] for i in np.where(gm > 8)[0]]
    C = C[::max(1, len(C) // a.n)][:a.n]
    img = E.leggi([(c[1], c[2]) for c in C] + [(c[3], c[4]) for c in C])
    sift = cv2.SIFT_create(4000); R1, R2 = [], []
    for t, ha, ia, hb, ib in C:
        ga, gb = img.get((ha, ia)), img.get((hb, ib))
        if ga is None or gb is None or ga.mean() < 45: continue
        ra = cv2.remap(ga, *S["m1"], cv2.INTER_LINEAR); rb = cv2.remap(gb, *S["m2"], cv2.INTER_LINEAR)
        ka, da = sift.detectAndCompute(ra, None); kb, db = sift.detectAndCompute(rb, None)
        r = []
        for p in cv2.BFMatcher().knnMatch(da, db, k=2):
            if len(p) == 2 and p[0].distance < 0.75 * p[1].distance:
                pa, pb = ka[p[0].queryIdx].pt, kb[p[0].trainIdx].pt
                if abs(pb[1] - pa[1]) < 8 and 0 < pa[0] - pb[0] < 400:
                    r.append((pa[0], pa[1], pb[1] - pa[1], pa[0] - pb[0]))
        if len(r) < 60: continue
        r = np.array(r); q = raffina(ra, rb, r)
        if len(q) < 40: continue
        p1, res1, s1 = fit(r.astype(np.float32), S["f"], S["cx"], S["cy"], cols=(0, 2))
        p2, res2, s2 = fit(q.astype(np.float32), S["f"], S["cx"], S["cy"], cols=(0, 2))
        R1.append(np.abs(res1)); R2.append(np.abs(res2))
        print(f"  t={t/1e6:.0f}s SIFT n={len(r)} p50/p95 {np.percentile(np.abs(res1),50):.2f}/{np.percentile(np.abs(res1),95):.2f} | affinato n={len(q)} p50/p95 {np.percentile(np.abs(res2),50):.2f}/{np.percentile(np.abs(res2),95):.2f} pitch {p1[0]:+.2f} -> {p2[0]:+.2f}", flush=True)
    x1, x2 = np.concatenate(R1), np.concatenate(R2)
    print(f"TOTALE SIFT |dy| p50 {np.median(x1):.2f} p90 {np.percentile(x1,90):.2f} p95 {np.percentile(x1,95):.2f} | affinato p50 {np.median(x2):.2f} p90 {np.percentile(x2,90):.2f} p95 {np.percentile(x2,95):.2f}")
main()
