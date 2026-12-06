#!/usr/bin/env python3
"""marker_lontani_tutti.py — TUTTE le posizioni del marker A4 lontano, fino a 21,7 m (Daniele 06/12 sera).

Daniele: "i passi li confermo dalle cam ogni 2,17 m e vanno fino a 21,7 metri. Ricalcola da tutte le pose, senza
tralasciare nessuna posizione". calib_marker_lontano.py teneva solo le pose con >= 5 fotogrammi fermi decodificati:
oltre i 13 m il marker è 9-13 px e ArUco lo legge solo in qualche fotogramma, quindi x7..x10 (15,2-21,7 m) uscivano.

Qui:
  1. si rilegge OGNI fotogramma della parte lontana (A e B), solo nella zona dove sta il marker (ROI presa dalle
     rilevazioni lontane già fatte), ingrandita 3x e 4x con parametri ArUco larghi; ID 1 soltanto;
  2. si uniscono alle rilevazioni già in cache (controlli_lontani.json.rilevazioni.pkl);
  3. per camera: gruppi FERMI (centro entro 2 px dalla mediana del gruppo, buchi <= 80 fotogrammi): il marker sta
     fermo in un punto, quindi bastano anche 1-2 letture per lato — la mediana dei 4 angoli è la posizione;
  4. accoppia gruppo A e gruppo B della stessa posa (stesso tempo ±120 fotogrammi, stessa grandezza ±20%);
  5. salva gli angoli GREZZI (non rettificati) di A e B per posizione: così ogni calibrazione (anche con la
     divergenza corretta) si rivaluta senza rileggere i video.
Il multiplo di 2,17 m NON viene dalla stereo (sarebbe circolare): viene dalla grandezza del marker (Z_lato) e dall'ordine
della camminata, ed è da confermare a occhio sulla tabella stampata.

Uso: marker_lontani_tutti.py --dir asmile-loggers/_calib/logger02_20261206 \
        --cache agents/prove/calib_logger02_20261206/controlli_lontani.json.rilevazioni.pkl \
        --out agents/prove/calib_logger02_20261206/marker_lontani_tutti.json [--da 38400 --a 41700]
"""
import argparse, csv, glob, json, os, pickle, sys
from multiprocessing import Pool
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
from calib_charuco_dual import gray_frames  # noqa: E402

W, H = 1280, 800
PASSO_M = 2.170
LATO_M = 0.180
_G = {}


def _init():
    cv2.setNumThreads(1)
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    p.cornerRefinementWinSize = 3
    p.minMarkerPerimeterRate = 0.005
    p.adaptiveThreshWinSizeMin = 3
    p.adaptiveThreshWinSizeMax = 53
    p.adaptiveThreshWinSizeStep = 4
    p.polygonalApproxAccuracyRate = 0.05
    p.errorCorrectionRate = 0.8
    _G["det"] = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), p)


def _cerca_roi(g, roi):
    x0, y0, x1, y1 = roi
    crop = g[y0:y1, x0:x1]
    for sc in (3, 4, 2):
        gg = cv2.resize(crop, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
        c, ids, _ = _G["det"].detectMarkers(gg)
        if ids is None:
            continue
        for cc, i in zip(c, ids.ravel()):
            if i == 1:
                m = (cc.reshape(4, 2) + 0.5) / sc - 0.5
                return m + np.array([x0, y0], float)
    return None


def lavora(job):
    h264, roi, da, a = job
    with open(h264[:-5] + "_frames.csv") as f:
        fr = [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]
    out = []
    for i, g in enumerate(gray_frames(h264, W, H)):
        if i >= len(fr):
            break
        n, ta = fr[i]
        if n < da or n > a:
            continue
        m = _cerca_roi(g, roi)
        if m is not None:
            out.append((n, ta, m))
    return h264, out


def lato_px(m):
    return float(np.mean([np.linalg.norm(m[k] - m[(k + 1) % 4]) for k in range(4)]))


def gruppi_fermi(det, tol_px=2.0, buco=80):
    """det: {frame: (ta, m)} -> lista di gruppi [(frame...), mediana angoli]. Marker fermo = centro entro tol_px."""
    gs = []
    for n in sorted(det):
        m = det[n][1]
        c = m.mean(0)
        g = gs[-1] if gs else None
        if g and n - g["fr"][-1] <= buco and np.abs(np.median([x.mean(0) for x in g["m"]], 0) - c).max() <= tol_px:
            g["fr"].append(n); g["m"].append(m)
        else:
            gs.append(dict(fr=[n], m=[m]))
    for g in gs:
        g["med"] = np.median(np.array(g["m"]), 0)
        g["lato"] = lato_px(g["med"])
    return gs


def accoppia(gA, gB, finestra=120, rapp=0.20):
    pose, usatiB = [], set()
    for a in gA:
        best = None
        for j, b in enumerate(gB):
            if j in usatiB:
                continue
            gap = max(b["fr"][0] - a["fr"][-1], a["fr"][0] - b["fr"][-1], 0)
            if gap > finestra or abs(a["lato"] / b["lato"] - 1) > rapp:
                continue
            if best is None or gap < best[0]:
                best = (gap, j)
        if best is not None:
            usatiB.add(best[1])
            pose.append((a, gB[best[1]], best[0]))
    return pose


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True); ap.add_argument("--cache", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--da", type=int, default=38400); ap.add_argument("--a", type=int, default=41700)
    ap.add_argument("--lato-max-px", type=float, default=45.0, help="oltre: è il marker sul tabellone vicino, non lontano")
    ap.add_argument("--procs", type=int, default=6)
    a = ap.parse_args()
    cache = pickle.load(open(a.cache, "rb"))
    det = {"A": {}, "B": {}}
    for L in "AB":
        for n, (ta, m) in cache[L].items():
            if a.da <= n <= a.a and lato_px(m) <= a.lato_max_px:
                det[L][n] = (ta, m)
    roi = {}
    for L in "AB":
        cs = np.array([m.mean(0) for _, m in det[L].values()])
        x0, y0 = np.maximum(cs.min(0) - 70, 0).astype(int)
        x1, y1 = np.minimum(cs.max(0) + 70, [W, H]).astype(int)
        roi[L] = (int(x0), int(y0), int(x1), int(y1))
    cache2 = a.out + ".rilevazioni_roi.pkl"
    if os.path.exists(cache2):
        nuove = pickle.load(open(cache2, "rb"))
    else:
        jobs = []
        for c in sorted(glob.glob(os.path.join(a.dir, "clip_*_[AB]_*.h264"))):
            fcsv = c[:-5] + "_frames.csv"
            if not os.path.exists(fcsv):
                continue
            with open(fcsv) as f:
                rr = list(csv.DictReader(f))
            if not rr or int(rr[-1]["frame"]) < a.da or int(rr[0]["frame"]) > a.a:
                continue
            L = "A" if "_A_" in os.path.basename(c) else "B"
            jobs.append((c, roi[L], a.da, a.a))
        nuove = {"A": {}, "B": {}}
        with Pool(a.procs, _init) as pool:
            for h, out in pool.imap_unordered(lavora, jobs):
                L = "A" if "_A_" in os.path.basename(h) else "B"
                for n, ta, m in out:
                    nuove[L][n] = (ta, m)
                print(f"  {os.path.basename(h)}: {len(out)} letture del marker", flush=True)
        pickle.dump(nuove, open(cache2, "wb"))
    n_prima = {L: len(det[L]) for L in "AB"}
    for L in "AB":
        for n, v in nuove[L].items():
            if lato_px(v[1]) <= a.lato_max_px:
                det[L].setdefault(n, v)
    gA, gB = gruppi_fermi(det["A"]), gruppi_fermi(det["B"])
    pose = []
    for ga, gb, gap in accoppia(gA, gB):
        lp = 0.5 * (ga["lato"] + gb["lato"])
        pose.append(dict(frame_A=[ga["fr"][0], ga["fr"][-1]], frame_B=[gb["fr"][0], gb["fr"][-1]],
                         n_A=len(ga["fr"]), n_B=len(gb["fr"]), gap_frame=int(gap), lato_px=round(lp, 2),
                         Z_lato_grezzo_m=round(1117.0 * LATO_M / lp, 2),
                         angoli_A=ga["med"].round(3).tolist(), angoli_B=gb["med"].round(3).tolist()))
    pose.sort(key=lambda p: p["frame_A"][0])
    rep = dict(nota=("angoli GREZZI (mediana per posa ferma); Z_lato_grezzo = 1117 px * 0,180 m / lato in px, "
                     "indipendente dalla stereo, solo per riconoscere il multiplo di 2,17 m"),
               roi=roi, letture_cache=n_prima, letture_totali={L: len(det[L]) for L in "AB"},
               gruppi=dict(A=len(gA), B=len(gB)), pose=pose)
    json.dump(rep, open(a.out, "w"), indent=1)
    print(f"letture A {n_prima['A']}->{len(det['A'])}  B {n_prima['B']}->{len(det['B'])}; gruppi A {len(gA)} B {len(gB)}; pose {len(pose)}")
    for p in pose:
        print(f"  A {p['frame_A']} n{p['n_A']:3d}  B {p['frame_B']} n{p['n_B']:3d}  lato {p['lato_px']:6.2f} px  "
              f"Z_lato {p['Z_lato_grezzo_m']:6.2f} m  ~{p['Z_lato_grezzo_m'] / PASSO_M:4.1f} passi")


if __name__ == "__main__":
    main()
