#!/usr/bin/env python3
"""calib_piano_fasce.py — controllo di scala SENZA misure a mano (07/12): altezza delle camere dal piano della strada,
fascia per fascia di distanza, dai fotogrammi rettificati di A e B (SGBM). Se la stereo ha la scala giusta a ogni
distanza, ogni fascia da' la stessa altezza (metro: 0,712 m). Una scala che cambia con la distanza si vede qui.
Uso: calib_piano_fasce.py <calib.json> [clip A ...]   (default: clip piazza vuota 8,10,12,38,39 della calibrazione 06/12)"""
import csv, glob, json, subprocess, sys
import cv2, numpy as np
D = "asmile-loggers/_calib/logger02_20261206/"
FASCE = [(2, 3), (3, 4), (4, 5.5), (5.5, 7.5), (7.5, 10), (10, 14), (14, 22)]


def rettifica(p):
    c = json.load(open(p))
    K1, K2, d1, d2 = (np.array(c[k], float) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    R, T = np.array(c["R"], float), np.array(c["T"], float).reshape(3, 1)
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(K1, d1, K2, d2, (1280, 800), R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    return (cv2.initUndistortRectifyMap(K1, d1, R1, P1, (1280, 800), cv2.CV_32FC1),
            cv2.initUndistortRectifyMap(K2, d2, R2, P2, (1280, 800), cv2.CV_32FC1), Q, float(c.get("d0_px", 0.0)))


def frame(h, i):
    p = subprocess.run(["ffmpeg", "-v", "quiet", "-i", h, "-fps_mode", "passthrough", "-vf", f"select=eq(n\\,{i})",
                        "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(p, np.uint8).reshape(800, 1280)


def nums(h):
    return [int(r["frame"]) for r in csv.DictReader(open(h[:-5] + "_frames.csv"))]


def coppia(ca, k=300):
    hA = D + f"clip_20261206_154405_A_{ca}.h264"; n = nums(hA)[k]
    for hB in sorted(glob.glob(D + "clip_20261206_154653_B_*.h264")):
        nb = nums(hB)
        if n in nb:
            return frame(hA, k), frame(hB, nb.index(n))


def main():
    calib = sys.argv[1]; clips = sys.argv[2:] or ["00008", "00010", "00012", "00038", "00039"]
    m1, m2, Q, d0 = rettifica(calib)
    sg = cv2.StereoSGBM_create(0, 192, 5, 8 * 25, 32 * 25, disp12MaxDiff=1, uniquenessRatio=10, speckleWindowSize=100,
                               speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    tutti = []
    for ca in clips:
        gA, gB = coppia(ca)
        a, b = cv2.remap(gA, *m1, cv2.INTER_LINEAR), cv2.remap(gB, *m2, cv2.INTER_LINEAR)
        d = sg.compute(a, b).astype(np.float32) / 16 - d0
        X = cv2.reprojectImageTo3D(d, Q)
        ok = (d > 4) & np.isfinite(X).all(2) & (np.arange(800)[:, None] > 420)
        tutti.append(X[ok])
    P = np.concatenate(tutti)
    near = P[(P[:, 2] > 2) & (P[:, 2] < 4)]                  # piano di riferimento solo da 2-4 m
    rng = np.random.default_rng(0); best = None
    for _ in range(800):
        s = near[rng.choice(len(near), 3, replace=False)]; nr = np.cross(s[1] - s[0], s[2] - s[0]); nn = np.linalg.norm(nr)
        if nn < 1e-9: continue
        nr /= nn; dd = -nr @ s[0]; inl = np.abs(near @ nr + dd) < 0.02
        if best is None or inl.sum() > best[0]: best = (inl.sum(), nr, dd)
    _, nr, dd = best
    if dd < 0: nr, dd = -nr, -dd
    print(f"{calib}: piano da 2-4 m -> altezza {dd:.3f} m (metro 0,712)")
    for z0, z1 in FASCE:
        Pz = P[(P[:, 2] > z0) & (P[:, 2] < z1)]
        dist = Pz @ nr + dd                                  # distanza dal piano vicino
        vic = Pz[np.abs(dist) < 0.25]                        # solo strada (niente panchine/muri)
        if len(vic) < 200:
            print(f"  {z0:>4}-{z1:<4} m: pochi punti ({len(vic)})"); continue
        # altezza delle camere da questa fascia: piano con la stessa normale, offset dalla mediana
        h = float(np.median(-(vic @ nr)))
        print(f"  {z0:>4}-{z1:<4} m: punti {len(vic):6d}  altezza camere da questa fascia {h:.3f} m  rapporto {h / 0.712:.3f}")


if __name__ == "__main__":
    main()
