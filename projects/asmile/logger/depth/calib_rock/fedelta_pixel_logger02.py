#!/usr/bin/env python3
"""
fedelta_pixel_logger02.py - nitidezza (sfocatura) e rumore del gemello contro i fotogrammi VERI di logger02 (giro 07/12).

Perche' non con la ripresa del tabellone 06/12: i suoi video non sono piu' sul Mac (solo i _frames.csv). Nel giro 07/12 c'e' il
marker A4 (DICT_4X4_50 id 1, quadrato nero 180 mm) fermo a 6,2-6,5 m (lato ~36 px): e' un bordo nitido VERO, ripreso dalla stessa
catena (lente M12 -> OV9281 -> H.264). Misura: profilo perpendicolare al bordo del quadrato nero, mediato lungo il lato, adattato a
una funzione d'errore -> sigma di sfocatura (px). Stessa misura sul gemello che rende lo stesso marker, stessa posa, stessa camera.
Rumore: deviazione robusta delle alte frequenze su una zona piatta (strada/cielo) del fotogramma vero contro la stessa stima sul gemello.
Uso: CALIB_ROCK_PROFILO=logger02 fedelta_pixel_logger02.py --frames <cartella npy> [--blur S --noise S --codec Q]
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np
from scipy.optimize import curve_fit
from scipy.special import erf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("CALIB_ROCK_PROFILO", "logger02")
import twin, render  # noqa: E402

CALIB = os.path.join(os.path.dirname(HERE), "calib_logger02.20261206.json")
MK = 0.180


def make_det():
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    return cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), p)


def find_marker(det, img):
    c, ids, _ = det.detectMarkers(img)
    if ids is None:
        return None
    for q, i in zip(c, ids.ravel()):
        if i == 1:
            return q.reshape(4, 2).astype(np.float64)
    return None


def edge_sigma(img, quad, margin=0.18, half=4.0, step=0.25):
    """sigma (px) del bordo esterno del quadrato nero: profili perpendicolari mediati lungo il lato."""
    f = img.astype(np.float32)
    xs = np.arange(-half, half + 1e-6, step)
    sig = []
    for k in range(4):
        a, b = quad[k], quad[(k + 1) % 4]
        d = b - a
        L = np.linalg.norm(d)
        t = d / L
        n = np.array([-t[1], t[0]])
        cen = quad.mean(0)
        if np.dot(n, a - cen) < 0:
            n = -n                     # normale verso l'esterno
        ss = np.linspace(margin, 1 - margin, 12) * L
        P = a[None, None, :] + ss[:, None, None] * t[None, None, :] + xs[None, :, None] * n[None, None, :]
        prof = cv2.remap(f, P[..., 0].astype(np.float32), P[..., 1].astype(np.float32), cv2.INTER_LINEAR).mean(0)
        g = lambda x, a0, b0, x0, s: a0 + b0 * erf((x - x0) / (np.sqrt(2) * abs(s) + 1e-6))
        try:
            popt, _ = curve_fit(g, xs, prof, p0=[prof.mean(), (prof[0] - prof[-1]) / 2, 0.0, 1.0], maxfev=2000)
        except Exception:
            continue
        # contrasto minimo: dentro (nero) e fuori (bianco) devono differire
        if abs(popt[1]) > 25:
            sig.append(abs(popt[3]))
    return float(np.median(sig)) if len(sig) >= 2 else None


def flat_noise(img):
    """sigma robusta delle alte frequenze nella zona piu' piatta (griglia 8x5 di blocchi: il 25% a varianza minore)."""
    f = img.astype(np.float32)
    hp = f - cv2.GaussianBlur(f, (0, 0), 2.0)
    bs = 80
    v = []
    for y in range(0, 800 - bs, bs):
        for x in range(0, 1280 - bs, bs):
            blk = f[y:y + bs, x:x + bs]
            if blk.std() < 0.5:        # nero/saturo: niente
                continue
            h = hp[y:y + bs, x:x + bs]
            v.append((blk.std(), 1.4826 * np.median(np.abs(h - np.median(h))), blk.mean()))
    v.sort()
    k = max(3, len(v) // 4)
    return float(np.median([a[1] for a in v[:k]])), float(np.median([a[2] for a in v[:k]]))


def marker_plane(rv, tv):
    dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    ppm = 4.0     # px/mm
    inner = int(round(MK * 1000 * ppm))
    mk = cv2.aruco.generateImageMarker(dic, 1, inner, borderBits=1)
    pad = int(0.06 * 1000 * ppm)
    tex = cv2.copyMakeBorder(mk, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=255)
    R = cv2.Rodrigues(np.asarray(rv, float).reshape(3, 1))[0]
    t = np.asarray(tv, float).ravel()
    off = (MK / 2 + 0.06)
    p0 = R @ np.array([-off, -off, 0.0]) + t
    w = tex.shape[1] / (ppm * 1000)
    return render.Plane(p0, R[:, 0].copy(), R[:, 1].copy(), w, tex.shape[0] / (ppm * 1000), tex, 1.0 / (ppm * 1000))


def run(frames_dir, blur=None, noise=None, codec_q=None, frames=None, verbose=True):
    cal = twin.nominal_calib(CALIB, "logger02")
    inst, _ = twin.make_instance(CALIB, 0, 0.0, lens_var=False, unit="logger02")
    det = make_det()
    objm = np.array([[-MK / 2, -MK / 2, 0], [MK / 2, -MK / 2, 0], [MK / 2, MK / 2, 0], [-MK / 2, MK / 2, 0]], np.float64)
    rng = np.random.default_rng(5)
    real_s, twin_s, rn, tn, rl, tl = [], [], [], [], [], []
    nfr = 0
    for fa in sorted(glob.glob(os.path.join(frames_dir, "*_A.npy"))):
        n = int(os.path.basename(fa)[:6])
        if frames and n not in frames:
            continue
        A = np.load(fa)
        B = np.load(fa.replace("_A", "_B"))
        qa = find_marker(det, A)
        if qa is None:
            continue
        side = float(np.mean([np.linalg.norm(qa[k] - qa[(k + 1) % 4]) for k in range(4)]))
        if side < 24:       # troppo lontano: il bordo non si misura (meno di ~4 px per cella)
            continue
        z0 = cal.K1[0, 0] * MK / side            # IPPE ha due soluzioni: si parte dalla frontale alla distanza coerente col lato in px
        xy = (qa.mean(0) - cal.K1[:2, 2]) / cal.K1[0, 0] * z0
        ok, rv, tv = cv2.solvePnP(objm, qa, cal.K1, cal.d1, np.zeros((3, 1)), np.array([[xy[0]], [xy[1]], [z0]]),
                                  useExtrinsicGuess=True, flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            continue
        nfr += 1
        sa = edge_sigma(A, qa)
        qb = find_marker(det, B)
        sb = edge_sigma(B, qb) if qb is not None else None
        if sa:
            real_s.append(sa)
        if sb:
            real_s.append(sb)
        pl = marker_plane(rv.ravel(), tv.ravel())
        for ci, img in ((1, A), (2, B)):
            im = render.render(inst, ci, [pl], rng, exposure=1.0, blur=blur, noise=noise, codec_q=codec_q)
            q = find_marker(det, im)
            if q is not None:
                s = edge_sigma(im, q)
                if s:
                    twin_s.append(s)
        a_n, a_l = flat_noise(A)
        rn.append(a_n); rl.append(a_l)
    out = dict(fotogrammi_con_marker=nfr, sigma_bordo_vero_px=dict(p50=float(np.median(real_s)) if real_s else None, n=len(real_s)),
               sigma_bordo_gemello_px=dict(p50=float(np.median(twin_s)) if twin_s else None, n=len(twin_s)),
               rumore_zona_piatta_vero=dict(sigma=float(np.median(rn)) if rn else None, livello_grigio=float(np.median(rl)) if rl else None),
               blur=blur, noise=noise, codec_q=codec_q)
    if verbose:
        print(json.dumps(out), flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--frames", required=True)
    ap.add_argument("--blur", type=float, default=None)
    ap.add_argument("--noise", type=float, default=None)
    ap.add_argument("--codec", type=int, default=None)
    a = ap.parse_args()
    run(a.frames, a.blur, a.noise, a.codec)
