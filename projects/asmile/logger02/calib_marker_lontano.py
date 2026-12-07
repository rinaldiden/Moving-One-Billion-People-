#!/usr/bin/env python3
"""calib_marker_lontano.py — controlli di distanza oltre i 4 m per la calibrazione di logger02 (Daniele 06/12).

Il marker A4 (DICT_4X4_50 ID 1, quadrato nero 180 mm) è stato messo a terra a MULTIPLI DI 2170 mm da O (x3 ... x10:
6,51 ... 21,70 m). Qui: si cerca il marker in A e in B nei fotogrammi accoppiati (numero di fotogramma + t_a_us), si
tengono le pose FERME (centro che non si sposta), e per ogni posa:
  - Z stereo dalla calibrazione (punti rettificati, disparità media dei 4 angoli)
  - Z dalla grandezza del marker (f * lato / lato in pixel): indipendente dalla stereo, controllo grossolano
  - il multiplo di 2,17 m più vicino e l'errore %.
Non entra nel fit: è il controllo (gate) della calibrazione.

Uso: calib_marker_lontano.py --dir <cartella video> --calib <calib.json> --out controlli.json [--lato 0.180]
"""
import argparse, csv, glob, json, os, sys
from multiprocessing import Pool
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
from calib_charuco_dual import gray_frames  # noqa: E402

W, H = 1280, 800
PASSO_M = 2.170
_G = {}


def _init():
    cv2.setNumThreads(1)
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    p.minMarkerPerimeterRate = 0.01
    _G["det"] = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), p)


def _cerca(g, sc):
    gg = g if sc == 1 else cv2.resize(g, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
    c, ids, _ = _G["det"].detectMarkers(gg)
    if ids is None:
        return None
    for cc, i in zip(c, ids.ravel()):
        if i == 1:
            return (cc.reshape(4, 2) + 0.5) / sc - 0.5
    return None


def lavora(job):
    h264, passo = job
    with open(h264[:-5] + "_frames.csv") as f:
        fr = [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]
    out = []
    for i, g in enumerate(gray_frames(h264, W, H)):
        if i >= len(fr):
            break
        n, ta = fr[i]
        if n % passo:
            continue
        m = _cerca(g, 1)
        if m is None:
            m = _cerca(g, 2)                               # lontano: marker piccolo, si riprova ingrandito
        if m is not None:
            out.append((n, ta, m))
    return h264, out


def rettifica(calib):
    c = json.load(open(calib))
    K1, K2, d1, d2 = (np.array(c[k], float) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    R, T = np.array(c["R"], float), np.array(c["T"], float).reshape(3, 1)
    sz = tuple(c.get("size", (W, H)))
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(K1, d1, K2, d2, sz, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    return dict(K1=K1, d1=d1, K2=K2, d2=d2, R1=R1, R2=R2, P1=P1, P2=P2, B=float(np.linalg.norm(T)),
                f=float(P1[0, 0]), d0=float(c.get("d0_px", 0.0)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True); ap.add_argument("--calib", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--lato", type=float, default=0.180); ap.add_argument("--passo", type=int, default=2)
    ap.add_argument("--max-us", type=int, default=2000); ap.add_argument("--fermo-px", type=float, default=0.6)
    ap.add_argument("--procs", type=int, default=6)
    a = ap.parse_args()
    clips = [c for c in sorted(glob.glob(os.path.join(a.dir, "clip_*_[AB]_*.h264"))) if os.path.exists(c[:-5] + "_frames.csv")]
    import pickle
    cache = a.out + ".rilevazioni.pkl"                  # le rilevazioni costano ~10 min: si rifanno solo se manca il file
    if os.path.exists(cache):
        per = pickle.load(open(cache, "rb"))
    else:
        per = {"A": {}, "B": {}}
        with Pool(a.procs, _init) as pool:
            for h, out in pool.imap_unordered(lavora, [(c, a.passo) for c in clips]):
                lato = "A" if "_A_" in os.path.basename(h) else "B"
                for n, ta, m in out:
                    per[lato][n] = (ta, m)
        pickle.dump(per, open(cache, "wb"))
    S = rettifica(a.calib)
    coppie = []
    for n in sorted(set(per["A"]) & set(per["B"])):
        (ta, mA), (tb, mB) = per["A"][n], per["B"][n]
        if abs(ta - tb) <= a.max_us:
            coppie.append((n, ta, mA, mB))
    # pose ferme: centro del marker (A e B) che si sposta meno di fermo-px rispetto ai vicini a +-passo
    idx = {c[0]: c for c in coppie}
    fermi = []
    for n, ta, mA, mB in coppie:
        ok = True
        for nb in (n - a.passo, n + a.passo):
            if nb not in idx or max(np.abs(idx[nb][2].mean(0) - mA.mean(0)).max(), np.abs(idx[nb][3].mean(0) - mB.mean(0)).max()) > a.fermo_px:
                ok = False
        if ok:
            fermi.append((n, ta, mA, mB))
    # segmenti: fermi consecutivi (salto <= 3 passi) nello stesso posto (centro A entro 3 px)
    segs, cur = [], []
    for c in fermi:
        if cur and (c[0] - cur[-1][0] > 3 * a.passo or np.abs(c[2].mean(0) - cur[0][2].mean(0)).max() > 3):
            segs.append(cur); cur = []
        cur.append(c)
    if cur:
        segs.append(cur)
    pose = []
    for sg in segs:
        if len(sg) < 5:
            continue
        mA = np.median(np.array([s[2] for s in sg]), 0); mB = np.median(np.array([s[3] for s in sg]), 0)
        rA = cv2.undistortPoints(mA.reshape(-1, 1, 2), S["K1"], S["d1"], R=S["R1"], P=S["P1"]).reshape(-1, 2)
        rB = cv2.undistortPoints(mB.reshape(-1, 1, 2), S["K2"], S["d2"], R=S["R2"], P=S["P2"]).reshape(-1, 2)
        d = float(np.mean(rA[:, 0] - rB[:, 0])) - S["d0"]
        Z = S["f"] * S["B"] / d if d > 0 else float("nan")
        lato_px = float(np.mean([np.linalg.norm(rA[k] - rA[(k + 1) % 4]) for k in range(4)]))
        Zs = S["f"] * a.lato / lato_px
        cx, cy = rA.mean(0)
        X = (cx - S["P1"][0, 2]) * Z / S["f"]; Y = (cy - S["P1"][1, 2]) * Z / S["f"]
        Dorizz = float(np.hypot(Z, X))
        k = max(1, round(Z / PASSO_M)); vero = k * PASSO_M
        pose.append(dict(frame_da=sg[0][0], frame_a=sg[-1][0], n=len(sg), t_a_s=round(sg[0][1] / 1e6, 1),
                         disparita_px=round(d, 3), dy_px=round(float(np.mean(rA[:, 1] - rB[:, 1])), 3),
                         Z_stereo_m=round(Z, 3), Z_lato_m=round(Zs, 3), X_m=round(X, 3), Y_m=round(Y, 3),
                         lato_px=round(lato_px, 2), multiplo=k, vero_m=round(vero, 3),
                         errore_pct=round((Z - vero) / vero * 100, 2)))
    rep = dict(calib=os.path.basename(a.calib), B_m=round(S["B"], 5), f_rett_px=round(S["f"], 2), d0_px=S["d0"],
               frame_marker_A=len(per["A"]), frame_marker_B=len(per["B"]), coppie=len(coppie), fermi=len(fermi), pose=pose)
    json.dump(rep, open(a.out, "w"), indent=1)
    for p in pose:
        print(f"{p['t_a_s']:8.1f}s  Z stereo {p['Z_stereo_m']:6.2f}  Z lato {p['Z_lato_m']:6.2f}  X {p['X_m']:+5.2f}  "
              f"vero {p['multiplo']}x2,17={p['vero_m']:5.2f}  errore {p['errore_pct']:+5.2f}%  (dy {p['dy_px']:+.2f}, n {p['n']})")


if __name__ == "__main__":
    main()
