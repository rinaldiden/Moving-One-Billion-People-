#!/usr/bin/env python3
"""dy_giro_001.py — asmile-calib 09/12: scarto verticale dy (px) fra le due camere RETTIFICATE di #001 lungo un giro e per zona 3x3.
Per ogni fotogramma campionato: SIFT sui due rettificati, rapporto 0,75, |dy|<25, dx in (-2,200); dy per zona e modello dy=a+b*(x-640)+c*(y-400).
Solo lettura dei video sul Mac. Uso: dy_giro_001.py <sessione> --calib <json> [--passo 120] [--out json]
Il video 'right' e' l'immagine di sinistra rettificata (come in allineamento_stereo.py)."""
import argparse, json, os, subprocess, sys
import numpy as np, cv2
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(D, ".."))
from stereo_common import Calib
LOG = os.path.normpath(os.path.join(D, "../../../asmile-loggers/asmile-001"))

def frames(path, passo, salta, off=0):
    """genera (i, immagine|None): i = indice del fotogramma meno off (off>0: si scartano i primi off)."""
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", path, "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    k = -1
    try:
        while True:
            b = p.stdout.read(1024000)
            if len(b) < 1024000: break
            k += 1; i = k - off
            if i < 0: continue
            yield i, (np.frombuffer(b, np.uint8).reshape(800, 1280) if (i >= salta and i % passo == 0) else None)
    finally:
        p.kill()

def coppie(sess, R, passo, salta, off=0):
    """il fotogramma i del video _left si abbina al fotogramma i+off del video _right (off=1 se le camere sono sfasate di un fotogramma)."""
    sift = cv2.SIFT_create(2500); bf = cv2.BFMatcher(cv2.NORM_L2)
    g = zip(frames(f"{LOG}/{sess}_right.h264", passo, salta, off), frames(f"{LOG}/{sess}_left.h264", passo, salta))
    for (i, a), (_, b) in g:
        if a is None or b is None: continue
        a = cv2.remap(a, R["m1x"], R["m1y"], cv2.INTER_LINEAR); b = cv2.remap(b, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        k1, d1 = sift.detectAndCompute(a, None); k2, d2 = sift.detectAndCompute(b, None)
        if d1 is None or d2 is None or len(k1) < 40 or len(k2) < 40: yield i, None; continue
        m = [x for x, y in bf.knnMatch(d1, d2, k=2) if x.distance < 0.75 * y.distance]
        if len(m) < 30: yield i, None; continue
        p1 = np.float32([k1[x.queryIdx].pt for x in m]); p2 = np.float32([k2[x.trainIdx].pt for x in m])
        dx, dy = p1[:, 0] - p2[:, 0], p1[:, 1] - p2[:, 1]
        ok = (np.abs(dy) < 25) & (dx > -2) & (dx < 200)
        yield i, (p1[ok], dx[ok], dy[ok]) if ok.sum() >= 30 else None

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sess"); ap.add_argument("--calib", required=True)
    ap.add_argument("--passo", type=int, default=120); ap.add_argument("--salta", type=int, default=60); ap.add_argument("--off", type=int, default=0); ap.add_argument("--out")
    a = ap.parse_args(); R = Calib.load(a.calib).rectify()
    ser, X, Y, DY, DX = [], [], [], [], []
    for i, r in coppie(a.sess, R, a.passo, a.salta, a.off):
        if r is None: ser.append(dict(f=i, n=0)); continue
        p, dx, dy = r
        # robusto: tieni i punti entro 3 px dalla mediana (scarta falsi match)
        k = np.abs(dy - np.median(dy)) < 3; p, dx, dy = p[k], dx[k], dy[k]
        A = np.c_[np.ones(len(p)), p[:, 0] - 640, p[:, 1] - 400]
        c = np.linalg.lstsq(A, dy, rcond=None)[0]
        ser.append(dict(f=i, n=int(len(p)), med=round(float(np.median(dy)), 2), a=round(float(c[0]), 2), bx=round(float(c[1]) * 1000, 3), cy=round(float(c[2]) * 1000, 3)))
        X += list(p[:, 0]); Y += list(p[:, 1]); DY += list(dy); DX += list(dx)
    X, Y, DY, DX = map(np.array, (X, Y, DY, DX))
    zone = {}
    for r_ in range(3):
        for c_ in range(3):
            k = (X // 427 == c_) & (Y // 267 == r_) if True else None
            k = (np.minimum(X // 427, 2) == c_) & (np.minimum(Y // 267, 2) == r_)
            zone[f"r{r_}c{c_}"] = (int(k.sum()), round(float(np.median(DY[k])), 2)) if k.sum() > 15 else (int(k.sum()), None)
    ok = [s for s in ser if s.get("n")]
    meds = np.array([s["med"] for s in ok]) if ok else np.array([])
    res = dict(sessione=a.sess, off=a.off, calib=os.path.basename(a.calib), n_fotogrammi=len(ok), n_punti=int(len(DY)),
               dy_mediana=round(float(np.median(DY)), 2) if len(DY) else None,
               dy_p95_abs=round(float(np.percentile(np.abs(DY - np.median(DY)), 95)), 2) if len(DY) else None,
               dy_per_fotogramma_min_max=[float(meds.min()), float(meds.max())] if len(meds) else None, zone=zone, serie=ser)
    if len(DY):
        A = np.c_[np.ones(len(X)), X - 640, Y - 400]; c = np.linalg.lstsq(A, DY, rcond=None)[0]; res["modello_globale"] = dict(a_px=round(float(c[0]), 3), bx_mpx=round(float(c[1]) * 1000, 3), cy_mpx=round(float(c[2]) * 1000, 3), rms_residuo=round(float(np.sqrt(np.mean((DY - A @ c) ** 2))), 3))
    if a.out: json.dump(res, open(a.out, "w"), indent=1)
    s = {k: v for k, v in res.items() if k != "serie"}; print(json.dumps(s))
    print("serie med:", [(x["f"], x.get("med")) for x in ser])

if __name__ == "__main__": main()
