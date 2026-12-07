#!/usr/bin/env python3
"""calib_rileva_ab.py — tabellone ChArUco nei video ORIGINALI di logger02 (A = sinistra, B = destra), per la
calibrazione stereo da zero (Daniele 05-06/12). Niente video affiancato ricodificato: si legge ogni .h264 della sua scheda.

Accoppiamento: il numero di fotogramma è comune alle due schede e t_a_us è l'ora della A per entrambe
(accoppia_stereo.py): una coppia è buona se il numero è uguale E |t_a(B) - t_a(A)| < --max-us.
Rilevazione 1 fotogramma ogni --passo (numero pari con passo 2: i vicini a +-2 per il controllo "fermo" ci sono),
a 1x con parametri ArUco larghi, poi a 2x solo se a 1x i corner sono pochi; corner raffinati sull'originale.

Uscita: .pkl nel formato di calib_detect_sbs_deep (rows = (frame, L, R, nl, nr, clip, i)) da passare a
  calib_charuco_dual.py --unit logger02 --views-pkl <pkl>
più <pkl>.json con i conteggi (coppie, scartate per sync, fotogrammi con tabellone per lato).

Uso: calib_rileva_ab.py --dir asmile-loggers/_calib/logger02_20261206 --out views.pkl [--da-frame N] [--procs 6]
"""
import argparse, csv, glob, json, os, pickle, sys
from multiprocessing import Pool
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
from calib_charuco_dual import gray_frames, make_board  # noqa: E402
from calib_detect_sbs_deep import refine_corners  # noqa: E402

W, H = 1280, 800
_G = {}


def _init(dict_name, sx, sy, sq, mk):
    cv2.setNumThreads(1)
    board = make_board(dict_name, sx, sy, sq, mk)
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    p.cornerRefinementWinSize = 5
    p.adaptiveThreshWinSizeMax = 63
    p.adaptiveThreshWinSizeStep = 6
    p.minMarkerPerimeterRate = 0.01
    p.errorCorrectionRate = 0.9
    _G["det"] = cv2.aruco.CharucoDetector(board, cv2.aruco.CharucoParameters(), p)
    _G["veloce"] = cv2.aruco.ArucoDetector(board.getDictionary(), cv2.aruco.DetectorParameters())   # 6 ms contro 200
    _G["board"] = board


def _una(gray, sc):
    g = gray if sc == 1 else cv2.resize(gray, None, fx=sc, fy=sc, interpolation=cv2.INTER_CUBIC)
    cc, ci, mc, mi = _G["det"].detectBoard(g)
    nm = 0 if mi is None else len(mi)
    if cc is None or len(cc) < 6:
        return None, nm
    _, img = _G["board"].matchImagePoints(cc, ci)
    img = img.reshape(-1, 2) / sc + (0.5 / sc - 0.5)
    return dict(ids=ci.ravel().astype(int), img=img.astype(np.float32)), nm


def rileva(gray):
    _, ids, _ = _G["veloce"].detectMarkers(gray)        # tabellone presente? (parametri normali, 30x piu' veloce)
    if ids is None or len(ids) < 2:
        return None
    d, nm = _una(gray, 1)
    if nm and (d is None or len(d["ids"]) < 20):        # marker visti ma pochi corner (3-4 m): si riprova a 2x
        d2, _ = _una(gray, 2)
        if d2 is not None and (d is None or len(d2["ids"]) > len(d["ids"])):
            d = d2
    if d is not None:
        d["img"] = refine_corners(gray, d["img"])
    return d


def frames_csv(h264):
    with open(h264[:-5] + "_frames.csv") as f:
        return [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]


def lavora(job):
    h264, passo, da = job
    fr = frames_csv(h264)
    out = []
    for i, g in enumerate(gray_frames(h264, W, H)):
        if i >= len(fr):
            break
        n, ta = fr[i]
        if n < da or n % passo:
            continue
        out.append((n, ta, i, rileva(g)))
    return h264, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--passo", type=int, default=2)
    ap.add_argument("--da-frame", type=int, default=0, help="taglia la prima parte: fotogrammi prima di N ignorati")
    ap.add_argument("--max-us", type=int, default=2000)
    ap.add_argument("--procs", type=int, default=6)
    ap.add_argument("--dict", default="DICT_5X5_1000")
    ap.add_argument("--squares", default="11x8")
    ap.add_argument("--square-len", type=float, default=0.050)
    ap.add_argument("--marker-len", type=float, default=0.037)
    a = ap.parse_args()
    sx, sy = map(int, a.squares.lower().split("x"))
    clips = sorted(glob.glob(os.path.join(a.dir, "clip_*_[AB]_*.h264")))
    clips = [c for c in clips if os.path.exists(c[:-5] + "_frames.csv")]
    jobs = [(c, a.passo, a.da_frame) for c in clips]
    per = {"A": {}, "B": {}}
    with Pool(a.procs, _init, (a.dict, sx, sy, a.square_len, a.marker_len)) as pool:
        for k, (h, out) in enumerate(pool.imap_unordered(lavora, jobs)):
            lato = "A" if "_A_" in os.path.basename(h) else "B"
            for n, ta, i, d in out:
                per[lato][n] = (ta, d, os.path.basename(h), i)
            print(f"{k + 1}/{len(jobs)} {os.path.basename(h)}: {sum(d is not None for _, _, _, d in out)}/{len(out)} col tabellone", flush=True)
    rows, sync_ko, solo = [], 0, {"A": 0, "B": 0}
    for n in sorted(set(per["A"]) | set(per["B"])):
        if n not in per["A"] or n not in per["B"]:
            lato = "A" if n in per["A"] else "B"
            solo[lato] += 1
            continue
        ta, L, clip, i = per["A"][n]
        tb, R, _, _ = per["B"][n]
        if abs(tb - ta) > a.max_us:
            sync_ko += 1
            continue
        if L is None and R is None:
            continue
        rows.append((n, L, R, 0 if L is None else len(L["ids"]), 0 if R is None else len(R["ids"]), clip, i))
    pickle.dump(dict(rows=rows, meta=dict(dict=a.dict, sx=sx, sy=sy, square_len=a.square_len, marker_len=a.marker_len)),
                open(a.out, "wb"))
    info = dict(clip=len(clips), frame_A=len(per["A"]), frame_B=len(per["B"]), solo_A=solo["A"], solo_B=solo["B"],
                coppie_scartate_sync=sync_ko, righe_con_tabellone=len(rows),
                con_A=sum(r[1] is not None for r in rows), con_B=sum(r[2] is not None for r in rows),
                con_entrambe=sum(r[1] is not None and r[2] is not None for r in rows))
    json.dump(info, open(a.out + ".json", "w"), indent=1)
    print(json.dumps(info))


if __name__ == "__main__":
    main()
