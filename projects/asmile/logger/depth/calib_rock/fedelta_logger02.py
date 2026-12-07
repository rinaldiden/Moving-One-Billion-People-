#!/usr/bin/env python3
"""
fedelta_logger02.py - FEDELTA' del gemello di logger02 sulle viste ChArUco VERE del 06/12 (viste.pkl: corner rilevati sui video veri).

Per ogni vista stereo vera: posa del tabellone con LM congiunto (cam1+cam2, calib verde), il gemello RENDE quella posa
(istanza senza errori = la calib stessa, scala 0), lo STESSO detector (parametri di calib_charuco_dual.collect) rileva i corner
resi, e si confrontano id per id:
  - scarto corner gemello-vs-vero (la posa e' quella della vista vera, quindi l'errore di posa si cancella), per zona 3x3 e camera;
  - residuo dei corner (vero e gemello) dal modello della calib dopo la posa: e' il "rumore di corner": se il gemello e' piu' pulito
    del vero il gemello e' troppo ottimista (lezione #001 11/11: corner 0.07-0.1 px contro 0.3-0.5);
  - tasso di rilevamento.
I video originali della calibrazione 06/12 NON ci sono piu' sul Mac (cancellati: restano solo i _frames.csv): nitidezza e rumore dei
pixel si ritarano coi fotogrammi veri del giro 07/12 (vedi fedelta_pixel_logger02.py), non con questo script.
Uso: fedelta_logger02.py [--n 120] [--blur S] [--noise S] [--out file.json]   (CALIB_ROCK_PROFILO=logger02)
"""
import argparse
import json
import os
import pickle
import sys
import time

import cv2
import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
DEPTH = os.path.dirname(HERE)
ASMILE = os.path.dirname(os.path.dirname(DEPTH))
sys.path.insert(0, HERE)
sys.path.insert(0, DEPTH)
os.environ.setdefault("CALIB_ROCK_PROFILO", "logger02")
import twin, render  # noqa: E402
import calib_charuco_dual as ccd  # noqa: E402

CALIB = os.path.join(DEPTH, "calib_logger02.20261206.json")
VISTE = os.path.join(ASMILE, "agents", "prove", "calib_logger02_20261206", "viste.pkl")
BOARD = "A2_11x8_50mm"


def real_detector(board):
    dp = cv2.aruco.DetectorParameters()
    dp.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    dp.cornerRefinementWinSize = 5
    dp.cornerRefinementMaxIterations = 100
    dp.cornerRefinementMinAccuracy = 0.01
    return cv2.aruco.CharucoDetector(board, cv2.aruco.CharucoParameters(), dp)


def project_both(obj, rv, tv, cal):
    p1 = cv2.projectPoints(obj, rv, tv, cal.K1, cal.d1)[0].reshape(-1, 2)
    Rb = cv2.Rodrigues(rv)[0]
    R2 = cal.R @ Rb
    t2 = cal.R @ np.asarray(tv).reshape(3, 1) + cal.T.reshape(3, 1)
    p2 = cv2.projectPoints(obj, cv2.Rodrigues(R2)[0], t2, cal.K2, cal.d2)[0].reshape(-1, 2)
    return p1, p2


def joint_pose(oL, pL, oR, pR, cal):
    ok, rv, tv = cv2.solvePnP(oL, pL, cal.K1, cal.d1, flags=cv2.SOLVEPNP_ITERATIVE)
    if not ok:
        return None
    def res(x):
        p1, _ = project_both(oL, x[:3], x[3:], cal)
        _, p2 = project_both(oR, x[:3], x[3:], cal)
        return np.r_[(p1 - pL).ravel(), (p2 - pR).ravel()]
    s = least_squares(res, np.r_[rv.ravel(), tv.ravel()], loss="huber", f_scale=1.0)
    return s.x[:3], s.x[3:], res(s.x)


def stats(x):
    x = np.asarray(x, float)
    return None if len(x) < 5 else dict(p50=round(float(np.median(x)), 3), p95=round(float(np.percentile(x, 95)), 3), n=len(x))


def run(n_views=120, blur=None, noise=None, seed=77, min_corners=12, verbose=True, codec_q=None, bend_mm=None):
    cal = twin.nominal_calib(CALIB, "logger02")
    inst, _ = twin.make_instance(CALIB, 0, 0.0, lens_var=False, unit="logger02")
    board = render.make_board(BOARD)
    det = real_detector(board)
    allc = board.getChessboardCorners().reshape(-1, 3)
    rows = [r for r in pickle.load(open(VISTE, "rb"))["rows"] if r[1] is not None and r[2] is not None
            and len(r[1]["ids"]) >= min_corners and len(r[2]["ids"]) >= min_corners]
    pick = np.linspace(0, len(rows) - 1, min(n_views, len(rows))).astype(int)
    rng = np.random.default_rng(seed)
    d = {c: [[] for _ in range(9)] for c in (1, 2)}
    rr = {c: [[] for _ in range(9)] for c in (1, 2)}     # residuo vero dal modello
    rt = {c: [[] for _ in range(9)] for c in (1, 2)}     # residuo gemello dal modello
    det_real = det_twin = tot = 0
    n_real = []
    n_twin = []
    t0 = time.time()
    for k in pick:
        r = rows[k]
        L, R = r[1], r[2]
        oL, oR = allc[L["ids"]].astype(np.float64), allc[R["ids"]].astype(np.float64)
        jp = joint_pose(oL, L["img"].astype(np.float64), oR, R["img"].astype(np.float64), cal)
        if jp is None:
            continue
        rv, tv, _ = jp
        pl = render.board_plane(BOARD, rv, tv)
        e = rng.uniform(0.85, 1.1)
        tot += 2
        for ci, real in ((1, L), (2, R)):
            im = render.render(inst, ci, [pl], rng, exposure=e, blur=blur, noise=noise, codec_q=codec_q, bend_mm=bend_mm)
            cc, ids, _, _ = det.detectBoard(im)
            if cc is None or len(cc) < 6:
                continue
            det_twin += 1
            tid = ids.ravel().astype(int)
            timg = cc.reshape(-1, 2)
            n_real.append(len(real["ids"])); n_twin.append(len(tid))
            com, ia, ib = np.intersect1d(real["ids"], tid, return_indices=True)
            if len(com) < 8:
                continue
            pr, pt = real["img"][ia].astype(float), timg[ib].astype(float)
            z = ccd.zone_of(pr)
            sc = np.linalg.norm(pr - pt, axis=1)
            obj = allc[com].astype(np.float64)
            m1, m2 = project_both(obj, rv, tv, cal)
            mm = m1 if ci == 1 else m2
            er, et = np.linalg.norm(pr - mm, axis=1), np.linalg.norm(pt - mm, axis=1)
            for j in range(len(com)):
                d[ci][z[j]].append(sc[j]); rr[ci][z[j]].append(er[j]); rt[ci][z[j]].append(et[j])
        det_real += 2
    out = dict(profilo="logger02", calib=os.path.basename(CALIB), viste_usate=int(len(pick)), righe_stereo_disponibili=len(rows),
               rilevate_gemello=f"{det_twin}/{tot}", corner_medi_per_vista=dict(vero=float(np.mean(n_real)) if n_real else None,
                                                                             gemello=float(np.mean(n_twin)) if n_twin else None),
               blur=blur, noise=noise, codec_q=codec_q, bend_mm=bend_mm, secondi=round(time.time() - t0),
               scarto_corner_gemello_vs_vero_px={f"cam{c}": [stats(x) for x in d[c]] for c in (1, 2)},
               residuo_vero_dal_modello_px={f"cam{c}": [stats(x) for x in rr[c]] for c in (1, 2)},
               residuo_gemello_dal_modello_px={f"cam{c}": [stats(x) for x in rt[c]] for c in (1, 2)})
    allv = lambda dd: np.concatenate([np.asarray(x) for c in (1, 2) for x in dd[c] if len(x)]) if any(len(x) for c in (1, 2) for x in dd[c]) else np.array([np.nan])
    out["riassunto"] = dict(scarto_p50=float(np.median(allv(d))), scarto_p95=float(np.percentile(allv(d), 95)),
                            residuo_vero_rms=float(np.sqrt(np.mean(allv(rr) ** 2))), residuo_gemello_rms=float(np.sqrt(np.mean(allv(rt) ** 2))),
                            residuo_vero_p50=float(np.median(allv(rr))), residuo_gemello_p50=float(np.median(allv(rt))))
    if verbose:
        print(json.dumps(out["riassunto"]), flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--blur", type=float, default=None)
    ap.add_argument("--noise", type=float, default=None)
    ap.add_argument("--codec", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    r = run(a.n, a.blur, a.noise, codec_q=a.codec)
    if a.out:
        json.dump(r, open(a.out, "w"), indent=1)
    else:
        print(json.dumps(r, indent=1))
