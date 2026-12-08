#!/usr/bin/env python3
"""
zero_metro_estrai.py - estrae dal giro VERO di logger02 (07/12, 15:23) i dati per la prova "zero misure manuali":
  - punti SIFT (e descrittori uint8) di coppie A/B campionate lungo tutto il giro (feature naturali: servono al dy e al controllo per zona);
  - pose FERME del marker A4 (180 mm, usato come PROXY di una targa 520x110: nessuna targa vera rilevata) a 3 distanze, angoli GREZZI A e B,
    ricostruite dalle rilevazioni gia' fatte (controlli_giro_1523.json.rilevazioni.pkl) con le stesse funzioni di marker_lontani_tutti.py.
Nessun file video o calib e' modificato; l'uscita e' un pickle in una cartella di lavoro (non nel repo).
Uso: ~/.asmile_depth_venv/bin/python zero_metro_estrai.py --dir <giro> --pkl <rilevazioni.pkl> --controlli <controlli_giro_1523.json> --out <out.pkl> [--passo 130]
"""
import argparse, glob, os, pickle, sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ASMILE = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ASMILE, "logger02"))
sys.path.insert(0, os.path.dirname(HERE))
import marker_lontani_tutti as MLT  # noqa: E402
import depth_giro as DG  # noqa: E402

W, H = 1280, 800


def sift(img, nfeat=3000, border=14):
    s = cv2.SIFT_create(nfeatures=nfeat, contrastThreshold=0.015)
    m = np.zeros(img.shape, np.uint8)
    m[border:-border, border:-border] = 255
    k, d = s.detectAndCompute(img, m)
    return np.array([x.pt for x in k], np.float32).reshape(-1, 2), np.clip(np.round(d), 0, 255).astype(np.uint8)


def pose_marker(pkl, controlli):
    """Pose FERME scelte in controlli_giro_1523.json (frame_da..frame_a, multiplo di 2,17 m): angoli GREZZI A/B = mediana delle rilevazioni in quell'intervallo."""
    import json
    c = pickle.load(open(pkl, "rb"))
    cj = json.load(open(controlli))
    out = []
    for p in cj["pose"]:
        if p["n"] < 5:
            continue
        fa = [n for n in c["A"] if p["frame_da"] <= n <= p["frame_a"]]
        fb = [n for n in c["B"] if p["frame_da"] - 15 <= n <= p["frame_a"] + 15]
        if len(fa) < 3 or len(fb) < 3:
            continue
        mA = np.median(np.array([c["A"][n][1] for n in fa]), 0)
        mB = np.median(np.array([c["B"][n][1] for n in fb]), 0)
        out.append(dict(frame_da=p["frame_da"], frame_a=p["frame_a"], multiplo=p["multiplo"], vero_m=p["vero_m"], n_A=len(fa), n_B=len(fb), angoli_A=mA, angoli_B=mB,
                        Z_stereo_verde=p["Z_stereo_m"], lato_px_verde=p["lato_px"]))
    return out


def coppie_naturali(cA, cB, passo):
    """Coppie A/B per istante (t_a_us entro 2 ms), una ogni `passo` fotogrammi di A. Si decodifica solo cio' che serve."""
    import csv
    def righe(clips):
        R = []
        for ci, h in enumerate(clips):
            with open(h[:-5] + "_frames.csv") as f:
                for i, r in enumerate(csv.DictReader(f)):
                    R.append((ci, i, int(r["frame"]), int(r["t_a_us"])))
        return R
    RA, RB = righe(cA), righe(cB)
    tB = np.array([r[3] for r in RB])
    want = {}
    for r in RA[::passo]:
        j = int(np.argmin(np.abs(tB - r[3])))
        if abs(tB[j] - r[3]) <= 2000:
            want[(r[0], r[1])] = (r, RB[j])
    needA = {(k[0], k[1]) for k in want}
    needB = {(v[1][0], v[1][1]) for v in want.values()}
    def decodifica(clips, need):
        img = {}
        for ci, h in enumerate(clips):
            idx = {i for (c, i) in need if c == ci}
            if not idx:
                continue
            for i, g in enumerate(DG.gray_frames(h, W, H)):
                if i in idx:
                    img[(ci, i)] = g.copy()
                if i >= max(idx):
                    break
        return img
    IA, IB = decodifica(cA, needA), decodifica(cB, needB)
    out = []
    for k, (ra, rb) in want.items():
        ga, gb = IA.get((ra[0], ra[1])), IB.get((rb[0], rb[1]))
        if ga is not None and gb is not None:
            out.append((ra[2], ga, gb))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--npy", required=True, help="cartella con NNNNNN_A.npy / NNNNNN_B.npy gia' estratti dal giro")
    ap.add_argument("--pkl", required=True)
    ap.add_argument("--controlli", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--passo", type=int, default=130)
    a = ap.parse_args()
    # I video h264 del giro 15:23 non ci sono piu' sul Mac (cancellati il 07/12): i fotogrammi A/B sono quelli GIA' ESTRATTI (npy, uno ogni 30 fotogrammi)
    nat = []
    for fa in sorted(glob.glob(os.path.join(a.npy, "*_A.npy"))):
        fb = fa.replace("_A.npy", "_B.npy")
        if not os.path.exists(fb):
            continue
        kA, dA = sift(np.load(fa))
        kB, dB = sift(np.load(fb))
        nat.append(dict(frame=int(os.path.basename(fa)[:6]), kA=kA, dA=dA, kB=kB, dB=dB))
    out = dict(naturali=nat, pose_marker=pose_marker(a.pkl, a.controlli), passo=30, n_coppie=len(nat), sessione="logger02_giro_20261207_1523")
    pickle.dump(out, open(a.out, "wb"))
    print("coppie naturali", len(nat), "pose marker", len(out["pose_marker"]), "multipli", [(p["multiplo"], p["n_A"], p["n_B"]) for p in out["pose_marker"]])


if __name__ == "__main__":
    main()
