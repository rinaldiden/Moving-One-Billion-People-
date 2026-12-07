#!/usr/bin/env python3
"""depth_giro.py — come VEDE e come STIMA logger02 su un giro (Daniele 07/12: "guarda depth da video e dimmi").

Coppie A/B dal numero di fotogramma + t_a_us (come calib_marker_lontano.py), rettifica con la calibrazione DELLA SESSIONE
(logger/depth/registro_calib.py), SGBM a piena risoluzione, e per ogni coppia campionata:
  - video: sinistra = A rettificata, destra = distanza a colori (0-25 m) con i metri scritti su una griglia di punti;
  - controllo di scala dalla strada: piano stimato coi punti bassi (RANSAC) fascia per fascia di distanza; l'altezza delle
    camere dal piano deve essere la stessa a ogni distanza (metro: 0,712 m). Una scala che cambia con la distanza si vede qui.
07/12: scarto verticale fra le camere misurato SUL GIRO (SIFT sulle coppie rettificate, modello dy = a + b*x + c*y): dopo il
rimontaggio era +2,8 px uniforme (calibrazione 06/12: <0,4) e l'SGBM non trovava piu' le corrispondenze. Si corregge la B
spostandola di dy(x, y) prima dell'SGBM (--dy auto, default) e si scrive nel riepilogo: e' il monitor dello scarto.
Uso: depth_giro.py --dir <cartella con clip A e B del giro> --out <prefisso> [--passo 15] [--calib file.json] [--dy auto|0]
Uscite: <out>.mp4, <out>_fasce.csv (una riga per coppia e fascia), riepilogo a schermo.
"""
import argparse, csv, glob, json, os, re, sys
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
from calib_charuco_dual import gray_frames  # noqa: E402

W, H = 1280, 800
FASCE = [(2, 3), (3, 4), (4, 5.5), (5.5, 7.5), (7.5, 10), (10, 14), (14, 22)]
ZMAX = 25.0


def mappe(calib):
    c = json.load(open(calib))
    K1, K2, d1, d2 = (np.array(c[k], float) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    R, T = np.array(c["R"], float), np.array(c["T"], float).reshape(3, 1)
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(K1, d1, K2, d2, (W, H), R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    return (cv2.initUndistortRectifyMap(K1, d1, R1, P1, (W, H), cv2.CV_32FC1),
            cv2.initUndistortRectifyMap(K2, d2, R2, P2, (W, H), cv2.CV_32FC1),
            float(P1[0, 0]), float(np.linalg.norm(T)), float(P1[0, 2]), float(P1[1, 2]), float(c.get("d0_px", 0.0)),
            c.get("cam_height_m"))


def fotogrammi(clips, passo):
    """{numero: (t_a_us, immagine)} solo per i numeri multipli di passo"""
    out = {}
    for h in clips:
        with open(h[:-5] + "_frames.csv") as f:
            fr = [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]
        for i, g in enumerate(gray_frames(h, W, H)):
            if i >= len(fr):
                break
            if fr[i][0] % passo == 0:
                out[fr[i][0]] = (fr[i][1], g)
    return out


def piano_fasce(X, Y, Z, rng):
    """altezza delle camere dal piano della strada per fascia: punti nella metà bassa, piano RANSAC per fascia"""
    res = {}
    for lo, hi in FASCE:
        m = (Z >= lo) & (Z < hi) & (Y > 0.3) & (np.abs(X) < 4)
        if m.sum() < 400:
            continue
        P = np.stack([X[m], Y[m], Z[m]], 1)
        if len(P) > 20000:
            P = P[rng.choice(len(P), 20000, replace=False)]
        best, bn = None, 0
        for _ in range(150):
            s = P[rng.choice(len(P), 3, replace=False)]
            nr = np.cross(s[1] - s[0], s[2] - s[0]); nn = np.linalg.norm(nr)
            if nn < 1e-9:
                continue
            nr /= nn
            if abs(nr[1]) < 0.85:                       # la strada e' quasi orizzontale (normale verso l'alto)
                continue
            dd = -nr @ s[0]
            ins = np.abs(P @ nr + dd) < 0.03 * (lo + hi) / 2
            if ins.sum() > bn:
                bn, best = ins.sum(), (nr, dd)
        if best is None or bn < 200:
            continue
        Q = P[np.abs(P @ best[0] + best[1]) < 0.03 * (lo + hi) / 2]
        c = Q.mean(0); _, _, vt = np.linalg.svd(Q - c, full_matrices=False)
        nr = vt[2] * np.sign(vt[2][1]); res[(lo, hi)] = (float(abs(nr @ c)), len(Q))
    return res


def misura_dy(FA, FB, num, m1x, m1y, m2x, m2y):
    """scarto verticale A-B sulle coppie rettificate: (a, b, c) di dy = a + b*(x-640)/640 + c*(y-400)/400, punti, residuo"""
    sift = cv2.SIFT_create(2000); bf = cv2.BFMatcher(); P = []
    for n in num[::max(1, len(num) // 60)]:
        L = cv2.remap(FA[n][1], m1x, m1y, cv2.INTER_LINEAR); R = cv2.remap(FB[n][1], m2x, m2y, cv2.INTER_LINEAR)
        ka, da = sift.detectAndCompute(L, None); kb, db = sift.detectAndCompute(R, None)
        if da is None or db is None:
            continue
        for m in bf.knnMatch(da, db, k=2):
            if len(m) == 2 and m[0].distance < 0.7 * m[1].distance:
                a, b = ka[m[0].queryIdx].pt, kb[m[0].trainIdx].pt
                if 0 < a[0] - b[0] < 200 and abs(a[1] - b[1]) < 12:
                    P.append((a[0], a[1], a[1] - b[1]))
    P = np.array(P)
    x, y, dy = P[:, 0], P[:, 1], P[:, 2]
    A = np.stack([np.ones_like(x), (x - W / 2) / (W / 2), (y - H / 2) / (H / 2)], 1)
    ok = np.abs(dy - np.median(dy)) < 3
    for _ in range(3):
        c, *_ = np.linalg.lstsq(A[ok], dy[ok], rcond=None)
        r = dy - A @ c
        ok = np.abs(r) < 3 * np.median(np.abs(r[ok])) + 0.3
    return c, int(ok.sum()), float(np.median(np.abs(r[ok])))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--passo", type=int, default=15); ap.add_argument("--calib", default="")
    ap.add_argument("--max-us", type=int, default=2000); ap.add_argument("--dy", default="auto")
    a = ap.parse_args()
    cA = sorted(glob.glob(os.path.join(a.dir, "clip_*_A_*.h264"))); cB = sorted(glob.glob(os.path.join(a.dir, "clip_*_B_*.h264")))
    sess = re.search(r"clip_(\d{8}_\d{6})_A", os.path.basename(cA[0])).group(1)
    calib = a.calib
    if not calib:
        import registro_calib
        calib = registro_calib.calib_per_sessione("logger02", sess)[0]
    (m1x, m1y), (m2x, m2y), f, B, cx, cy, d0, h_cal = mappe(calib)
    print(f"sessione {sess}  calib {os.path.basename(calib)}  f {f:.1f}  B {B*1000:.1f} mm", flush=True)
    FA, FB = fotogrammi(cA, a.passo), fotogrammi(cB, a.passo)
    num = [n for n in sorted(set(FA) & set(FB)) if abs(FA[n][0] - FB[n][0]) <= a.max_us]
    print(f"coppie {len(num)} (A {len(FA)}, B {len(FB)})", flush=True)
    uu, vv = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    cdy = np.zeros(3)
    if a.dy == "auto":
        cdy, npt, res = misura_dy(FA, FB, num, m1x, m1y, m2x, m2y)
        print(f"scarto verticale A-B: {cdy[0]:+.2f} px (+{cdy[1]:.2f} sul lato, +{cdy[2]:.2f} in altezza), {npt} punti, residuo {res:.2f} px"
              f" -> corretto" + ("  ATTENZIONE: calibrazione 06/12 <0,4 px, le camere si sono mosse" if abs(cdy[0]) > 0.5 else ""), flush=True)
    sposta_y = (vv - (cdy[0] + cdy[1] * (uu - W / 2) / (W / 2) + cdy[2] * (vv - H / 2) / (H / 2))).astype(np.float32)
    # 07/12: a MEZZA risoluzione, blocco 7, unicita' 5 (come #001): 90% di punti validi nella meta' bassa contro 58% a piena
    sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=96, blockSize=7, P1=8 * 49, P2=32 * 49, disp12MaxDiff=1,
                               uniquenessRatio=5, speckleWindowSize=100, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    vw = cv2.VideoWriter(a.out + ".mp4", cv2.VideoWriter_fourcc(*"mp4v"), 5, (2 * W // 2, H // 2))
    rng = np.random.default_rng(0)
    righe = []
    for n in num:
        L = cv2.remap(FA[n][1], m1x, m1y, cv2.INTER_LINEAR); R = cv2.remap(FB[n][1], m2x, m2y, cv2.INTER_LINEAR)
        if a.dy == "auto":
            R = cv2.remap(R, uu, sposta_y, cv2.INTER_LINEAR)      # riga y della A = riga y - dy della B
        mezza = lambda im: cv2.resize(im, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
        d = cv2.resize(sg.compute(mezza(L), mezza(R)).astype(np.float32) / 8.0, (W, H), interpolation=cv2.INTER_NEAREST) - d0
        ok = d > 0.5
        Z = np.where(ok, f * B / np.maximum(d, 1e-3), np.nan)
        X = (uu - cx) * Z / f; Y = (vv - cy) * Z / f
        for (lo, hi), (h, k) in piano_fasce(X[ok & (Z < 22)], Y[ok & (Z < 22)], Z[ok & (Z < 22)], rng).items():
            righe.append(dict(frame=n, t_a_s=round(FA[n][0] / 1e6, 2), fascia=f"{lo}-{hi}", altezza_m=round(h, 4), punti=k))
        col = cv2.applyColorMap(np.uint8(255 * (1 - np.clip(np.nan_to_num(Z, nan=ZMAX), 0, ZMAX) / ZMAX)), cv2.COLORMAP_TURBO)
        col[~ok] = 0
        for y in range(250, H, 90):
            for x in range(100, W, 180):
                z = np.nanmedian(Z[y - 4:y + 5, x - 4:x + 5])
                if np.isfinite(z) and z < 40:
                    cv2.putText(col, f"{z:.1f}", (x - 25, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        sx = cv2.cvtColor(L, cv2.COLOR_GRAY2BGR)
        cv2.putText(sx, f"{sess} f{n}", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)
        vw.write(cv2.resize(np.hstack([sx, col]), (W, H // 2)))
    vw.release()
    with open(a.out + "_fasce.csv", "w", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=["frame", "t_a_s", "fascia", "altezza_m", "punti"]); w.writeheader(); w.writerows(righe)
    print(f"\naltezza camere dalla strada per fascia (metro {h_cal} m):")
    for lo, hi in FASCE:
        hs = np.array([r["altezza_m"] for r in righe if r["fascia"] == f"{lo}-{hi}"])
        if len(hs) >= 5:
            print(f"  {lo:>4}-{hi:<4} m  mediana {np.median(hs):.3f}  (p25 {np.percentile(hs, 25):.3f}, p75 {np.percentile(hs, 75):.3f}, n {len(hs)})")
    print(f"video: {a.out}.mp4")


if __name__ == "__main__":
    main()
