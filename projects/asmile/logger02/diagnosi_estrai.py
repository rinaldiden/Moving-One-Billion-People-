#!/usr/bin/env python3
"""diagnosi_estrai.py — logger02: per un giro (sessioni A e B) estrae corrispondenze SIFT fra le due camere RETTIFICATE
con una calibrazione data, su campioni sparsi (1 coppia ogni ~1,5 s + la coppia col giroscopio piu' forte ogni 6 s), e le
salva in un npz (x, y, dy=yB-yA, d=xA-xB per ogni corrispondenza, + tempo, giroscopio, accelerometro, luce, temperatura).
Solo letture dei video locali; nice dal chiamante; niente GPU. Poi: diagnosi_analisi.py.
Uso: nice -n 15 python3 logger02/diagnosi_estrai.py --calib <json> --a 20261207_152309 --b 20261207_152311 --out X.npz [--altezza]
(--a/--b: una o piu' sessioni, separate da virgola; coppie A/B = stesso t_a_us entro 1 ms, come monitor_calib)"""
import argparse, glob, os, sys, json, time
import numpy as np, cv2
cv2.setNumThreads(2)
QUI = os.path.dirname(os.path.abspath(__file__))
ASMILE = os.path.abspath(os.path.join(QUI, ".."))
DIR = os.path.join(ASMILE, "asmile-loggers", "logger02")
sys.path.insert(0, QUI)

def rettifica(path):
    c = json.load(open(path)); sz = tuple(c["size"])
    K1, K2, d1, d2 = (np.array(c[k]) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    R, T = np.array(c["R"]), np.array(c["T"]).reshape(3, 1)
    r = cv2.stereoRectify(K1, d1, K2, d2, sz, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    m1 = cv2.initUndistortRectifyMap(K1, d1, r[0], r[2], sz, cv2.CV_32FC1)
    m2 = cv2.initUndistortRectifyMap(K2, d2, r[1], r[3], sz, cv2.CV_32FC1)
    return dict(m1=m1, m2=m2, f=float(r[2][0, 0]), cx=float(r[2][0, 2]), cy=float(r[2][1, 2]), B=float(np.linalg.norm(T)),
                d0=float(c.get("d0_px", 0.0)), size=sz)

def pezzi(sess, lato):
    out = []
    for s in sess.split(","):
        for f in sorted(glob.glob(os.path.join(DIR, f"clip_{s}_{lato}_*_frames.csv"))):
            h = f.replace("_frames.csv", ".h264")
            if not os.path.exists(h) or os.path.getsize(f) < 40 or os.path.getsize(h) < 1000:
                continue
            try:
                a = np.loadtxt(f, delimiter=",", skiprows=1, usecols=(2,), ndmin=1)
            except Exception:
                continue
            if a.size:
                out.append((h, a))
    return out

def imu(sess):
    """(t_us, gx,gy,gz, ax,ay,az) concatenato dalle sensors_* della sessione A (nome entro 90 s)"""
    s0 = sess.split(",")[0]; hh = lambda s: int(s[9:11]) * 3600 + int(s[11:13]) * 60 + int(s[13:15])
    ids = sorted({os.path.basename(f)[8:23] for f in glob.glob(os.path.join(DIR, f"sensors_{s0[:8]}_*.csv"))})
    ids = [i for i in ids if abs(hh(i) - hh(s0)) <= 90]
    rows = []
    for i in ids:
        for f in sorted(glob.glob(os.path.join(DIR, f"sensors_{i}_*.csv"))):
            try:
                a = np.genfromtxt(f, delimiter=",", skip_header=1, usecols=(0, 2, 3, 4, 5, 6, 7), invalid_raise=False)
                if a.ndim == 2 and len(a): rows.append(a)
            except Exception:
                pass
    if not rows: return None
    a = np.vstack(rows); a = a[np.argsort(a[:, 0])]
    a = a[np.isfinite(a).all(1)]
    return a

def temp(sess, lato):
    out = []
    for s in sess.split(","):
        for f in sorted(glob.glob(os.path.join(DIR, f"salute_{s[:8]}_*.csv"))):
            pass
    return out

def coppie(A, B, passo_s, gyro):
    Ai = [(t, h, i) for h, a in A for i, t in enumerate(a)]
    Bi = [(t, h, i) for h, a in B for i, t in enumerate(a)]
    Ai.sort(); Bi.sort(); bt = np.array([b[0] for b in Bi])
    out, prossimo = [], -1e18
    cand = []
    for t, h, i in Ai:
        j = np.searchsorted(bt, t)
        for k in (j - 1, j):
            if 0 <= k < len(Bi) and abs(bt[k] - t) < 1000:
                cand.append((t, h, i, Bi[k][1], Bi[k][2])); break
    sel = {}
    for c in cand:
        if c[0] >= prossimo:
            sel[c[0]] = c; prossimo = c[0] + passo_s * 1e6
    if gyro is not None:
        # per ogni finestra di 6 s anche la coppia col giroscopio piu' forte (NB: le prime due sessioni estratte il 21/12 usarono per errore l'accelerometro in questa scelta; i valori salvati g = [ax,ay,az,gx,gy,gz] sono corretti)
        tg = np.array([c[0] for c in cand])
        G = np.stack([np.interp(tg, gyro[:, 0], gyro[:, k]) for k in (4, 5, 6)], 1)   # colonne imu: t, ax, ay, az, gx, gy, gz
        gm = np.linalg.norm(G - np.median(G, 0), axis=1)
        w = ((tg - tg[0]) // 6e6).astype(int)
        for ww in np.unique(w):
            ix = np.where(w == ww)[0]
            k = ix[np.argmax(gm[ix])]
            sel[cand[k][0]] = cand[k]
    return [sel[k] for k in sorted(sel)]

def leggi(richieste):
    per = {}
    for h, i in richieste: per.setdefault(h, set()).add(i)
    img = {}
    for h, righe in per.items():
        c = cv2.VideoCapture(h); i, ultimo = 0, max(righe)
        while i <= ultimo:
            if i in righe:
                ok, f = c.read()
                if not ok: break
                img[(h, i)] = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
            elif not c.grab(): break
            i += 1
        c.release()
    return img

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calib", required=True); ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--passo", type=float, default=1.5)
    ap.add_argument("--dmin", type=float, default=0.0, help="disparita minima accettata (negativa per il campo lontano)")
    ap.add_argument("--da-s", type=float, default=None, help="solo coppie dopo questi secondi dall'inizio della sessione A")
    ap.add_argument("--a-s", type=float, default=None, help="solo coppie prima di questi secondi")
    ap.add_argument("--altezza", action="store_true"); ap.add_argument("--max", type=int, default=100000)
    a = ap.parse_args()
    S = rettifica(a.calib)
    A, B = pezzi(a.a, "A"), pezzi(a.b, "B")
    G = imu(a.a)
    C = coppie(A, B, a.passo, G)
    if C and (a.da_s is not None or a.a_s is not None):
        t0 = C[0][0] / 1e6
        C = [c for c in C if (a.da_s is None or c[0] / 1e6 - t0 >= a.da_s) and (a.a_s is None or c[0] / 1e6 - t0 < a.a_s)]
    C = C[:a.max]
    print(f"{a.a}: {len(A)} pezzi A, {len(B)} pezzi B, {len(C)} coppie, IMU {'si' if G is not None else 'NO'}", flush=True)
    sift = cv2.SIFT_create(4000)
    if a.altezza:
        import monitor_calib as mc
        sg = cv2.StereoSGBM_create(minDisparity=0, numDisparities=192, blockSize=7, P1=8 * 49, P2=32 * 49, uniquenessRatio=8,
                                   speckleWindowSize=100, speckleRange=2, disp12MaxDiff=1, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        rng = np.random.default_rng(11)
    # decodifica pezzo per pezzo per non tenere tutto in RAM
    per_h = {}
    for k, c in enumerate(C): per_h.setdefault(c[1], []).append(k)
    risultati = {}
    t0 = time.time(); nfatti = 0
    for ha, ks in sorted(per_h.items()):
        hbs = sorted({C[k][3] for k in ks})
        img = leggi([(C[k][1], C[k][2]) for k in ks] + [(C[k][3], C[k][4]) for k in ks])
        for k in ks:
            t, _, ia, hb, ib = C[k]
            ga, gb = img.get((ha, ia)), img.get((hb, ib))
            if ga is None or gb is None: continue
            lu = float(ga.mean())
            if lu < 45: continue
            ra = cv2.remap(ga, *S["m1"], cv2.INTER_LINEAR); rb = cv2.remap(gb, *S["m2"], cv2.INTER_LINEAR)
            ka, da = sift.detectAndCompute(ra, None); kb, db = sift.detectAndCompute(rb, None)
            if da is None or db is None or len(da) < 2 or len(db) < 2: continue
            r = []
            for p in cv2.BFMatcher().knnMatch(da, db, k=2):
                if len(p) == 2 and p[0].distance < 0.75 * p[1].distance:
                    pa, pb = ka[p[0].queryIdx].pt, kb[p[0].trainIdx].pt
                    if abs(pb[1] - pa[1]) < 8 and a.dmin < pa[0] - pb[0] < 400:
                        r.append((pa[0], pa[1], pb[1] - pa[1], pa[0] - pb[0]))
            if len(r) < 60: continue
            h = np.nan
            if a.altezza and (k % 8 == 0):
                try:
                    hh = mc.altezza(ra, rb, S, sg, rng); h = np.nan if hh is None else hh
                except Exception: pass
            g = np.zeros(6) if G is None else np.array([np.interp(t, G[:, 0], G[:, j]) for j in range(1, 7)])
            risultati[k] = dict(t=t / 1e6, m=np.array(r, np.float32), g=g, lu=lu, h=h)
            nfatti += 1
        print(f"  {os.path.basename(ha)} fatti {nfatti} t={time.time() - t0:.0f}s", flush=True)
        del img
    ks = sorted(risultati)
    np.savez_compressed(a.out, t=np.array([risultati[k]["t"] for k in ks]), g=np.array([risultati[k]["g"] for k in ks]),
        lu=np.array([risultati[k]["lu"] for k in ks]), h=np.array([risultati[k]["h"] for k in ks]),
        n=np.array([len(risultati[k]["m"]) for k in ks]), m=np.vstack([risultati[k]["m"] for k in ks]),
        calib=a.calib, size=np.array(S["size"]), f=S["f"], cx=S["cx"], cy=S["cy"], B=S["B"])
    print("salvato", a.out, nfatti, "coppie")
if __name__ == "__main__":
    main()
