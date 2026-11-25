#!/usr/bin/env python3
"""vo_stereo_logger02.py — ODOMETRIA VISIVA STEREO di logger02 (A=sinistra, B=destra), solo sul Mac, dati gia' scaricati.

Per ogni fotogramma A (circa 16.8 fps) nei tratti in moto (vibrazione IMU, piu' 20 s di margine):
  1. coppia A/B per t_a_us (|dt| <= 5 ms, dai frames.csv), rettifica con la calib logger02 DEL PERIODO (logger02_comune.CALIBS);
  2. punti buoni sulla sinistra rettificata, disparita' con LK sinistra->destra (|dy| <= 2 px), Z = f*B/(d-d0);
  3. tracciamento LK sinistra k-1 -> k con controllo avanti/indietro;
  4. solvePnPRansac (punti 3D del fotogramma k-1, 2D del k) -> moto della camera in METRI (scala dalla base 200 mm).
Senza B (o B fuori sincrono): solo rotazione + direzione del moto (matrice essenziale, MONO = senza scala) e velocita' vuota.
Colonne (una riga per fotogramma A elaborato, moto da k-1 a k nel sistema della sinistra rettificata: x dx, y giu', z avanti):
  t_us (orologio A), dt_s, b_dt_us, luma, n_pt, n_st (punti con disparita'), n_tr, n_inl, z_med, dy_st (|dy| mediano stereo),
  cx,cy,cz [m] spostamento camera, wx,wy,wz [rad] rotazione camera (rotvec), espansione (divergenza del flusso, >0 = ci avviciniamo),
  modo (stereo|mono|nessuno)
Uscita: asmile-loggers/_work/logger02_velocita/vo_<sessione>.csv (NON su git, rigenerabile).
Uso: python3 vo_stereo_logger02.py [sessione ...]   (senza argomenti: tutte le sessioni A con >=30 s di moto IMU e B abbinata)
"""
import os, subprocess, sys, time
import cv2, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from logger02_comune import *

cv2.setNumThreads(2)
MOV_SA_G = 0.08      # std di |a| in 1 s sopra cui la bici e' "in moto" (vibrazione strada); da fermo 0.001-0.03
MARGINE_S = 20


SGBM = cv2.StereoSGBM_create(minDisparity=0, numDisparities=128, blockSize=5, P1=8 * 25, P2=32 * 25, uniquenessRatio=10,
                             speckleWindowSize=50, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM)


def punti_griglia(L, nx=8, ny=5, per=30):
    """punti distribuiti su tutta l'immagine (anche la strada, poco contrastata): GFTT per cella con soglia relativa alla cella"""
    H, W = L.shape; out = []
    for i in range(ny):
        for j in range(nx):
            y0, y1, x0, x1 = i * H // ny, (i + 1) * H // ny, j * W // nx, (j + 1) * W // nx
            p = cv2.goodFeaturesToTrack(L[y0:y1, x0:x1], per, 0.02, 10, blockSize=7)
            if p is not None: out.append(p.reshape(-1, 2) + [x0, y0])
    return np.concatenate(out).astype(np.float32) if out else np.zeros((0, 2), np.float32)


class Sorgente:
    """legge in ordine i fotogrammi di una lista di clip (ffmpeg in streaming, niente video intero in RAM)"""
    def __init__(self, clips, size):
        self.clips, self.W, self.H = clips, size[0], size[1]
        self.ci, self.i, self.p = -1, 0, None

    def get(self, ci, i):
        if ci != self.ci or i < self.i:
            if self.p: self.p.kill()
            self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", self.clips[ci], "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                                      stdout=subprocess.PIPE, bufsize=self.W * self.H * 4)
            self.ci, self.i = ci, 0
        n = self.W * self.H
        while True:
            buf = self.p.stdout.read(n)
            if len(buf) < n: return None
            self.i += 1
            if self.i - 1 == i:
                return np.frombuffer(buf, np.uint8).reshape(self.H, self.W)


class Passo:
    """un passo di odometria visiva stereo (sinistra/destra GIA' rettificate, t in microsecondi). Riusabile per altre unita'."""
    lk = dict(winSize=(21, 21), maxLevel=4, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    lk2 = dict(winSize=(15, 15), maxLevel=1, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))

    def __init__(self, f, cx, cy, B, d0=0.0, sgbm=None):
        self.f, self.cx, self.cy, self.B, self.d0 = f, cx, cy, B, d0
        self.K = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]]); self.prev = None
        self.sgbm = sgbm or SGBM

    def step(self, t_us, L, R_):
        f, cx, cy, B, d0, K, lk, lk2 = self.f, self.cx, self.cy, self.B, self.d0, self.K, self.lk, self.lk2
        prev = self.prev
        luma = float(L[::8, ::8].mean())
        pts = punti_griglia(L)
        Z = np.full(len(pts), np.nan); dy_st = np.nan
        if R_ is not None and len(pts) > 10:
            # disparita' iniziale da SGBM a meta' risoluzione, poi rifinita con LK (sub-pixel) partendo da quella
            Dh = self.sgbm.compute(cv2.pyrDown(L), cv2.pyrDown(R_)).astype(np.float32) / 16.0
            xi = np.clip((pts[:, 0] / 2).astype(int), 0, Dh.shape[1] - 1); yi = np.clip((pts[:, 1] / 2).astype(int), 0, Dh.shape[0] - 1)
            d_in = 2 * Dh[yi, xi]
            has = d_in > 0
            guess = pts.copy(); guess[has, 0] -= d_in[has]
            pr, st, _ = cv2.calcOpticalFlowPyrLK(L, R_, pts.reshape(-1, 1, 2), guess.reshape(-1, 1, 2).astype(np.float32),
                                                 flags=cv2.OPTFLOW_USE_INITIAL_FLOW, **lk2)
            pr = pr.reshape(-1, 2); st = (st.ravel() == 1) & has & (np.abs(pts[:, 0] - pr[:, 0] - d_in) < 3)
            d = pts[:, 0] - pr[:, 0]; dy = pr[:, 1] - pts[:, 1]
            ok = st & (np.abs(dy) < 2.0) & (d - d0 > 1.0) & (d < 400)
            Z[ok] = f * B / (d[ok] - d0)
            Z[Z > 40] = np.nan
            if ok.sum() > 10: dy_st = float(np.median(np.abs(dy[st & (np.abs(dy) < 6)])))
        r = dict(t_us=int(t_us), luma=round(luma, 1), n_pt=len(pts), n_st=int(np.isfinite(Z).sum()), dy_st=dy_st, modo="nessuno")
        if prev is not None and t_us - prev["t"] < 200000:
            r["dt_s"] = (t_us - prev["t"]) / 1e6
            p0 = prev["pts"]
            if len(p0) > 10:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev["L"], L, p0.reshape(-1, 1, 2), None, **lk)
                pb_, st2, _ = cv2.calcOpticalFlowPyrLK(L, prev["L"], p1, None, **lk)
                p1 = p1.reshape(-1, 2)
                good = (st.ravel() == 1) & (st2.ravel() == 1) & (np.linalg.norm(pb_.reshape(-1, 2) - p0, axis=1) < 1.0)
                r["n_tr"] = int(good.sum())
                if good.sum() > 15:
                    # espansione: componente radiale media del flusso (dal punto principale), normalizzata
                    rr = p0[good] - [cx, cy]; fl = p1[good] - p0[good]
                    nr = np.linalg.norm(rr, axis=1) + 1e-6
                    r["espansione"] = float(np.median((rr * fl).sum(1) / nr**2))
                    Z0 = prev["Z"][good]; sz = np.isfinite(Z0)
                    done = False
                    if sz.sum() >= 12:
                        P3 = np.c_[(p0[good][sz, 0] - cx) * Z0[sz] / f, (p0[good][sz, 1] - cy) * Z0[sz] / f, Z0[sz]]
                        okp, rv, tv, inl = cv2.solvePnPRansac(P3, p1[good][sz].astype(np.float64), K, None, iterationsCount=200,
                                                              reprojectionError=1.5, confidence=0.999, flags=cv2.SOLVEPNP_ITERATIVE)
                        if okp and inl is not None and len(inl) >= 10:
                            Rm = cv2.Rodrigues(rv)[0]; C = -Rm.T @ tv.ravel(); w = cv2.Rodrigues(Rm.T)[0].ravel()
                            r.update(n_inl=len(inl), z_med=float(np.median(Z0[sz][inl.ravel()])), cx=C[0], cy=C[1], cz=C[2],
                                     wx=w[0], wy=w[1], wz=w[2], modo="stereo"); done = True
                    if not done:
                        E, m = cv2.findEssentialMat(p0[good], p1[good], K, cv2.RANSAC, 0.999, 1.0)
                        if E is not None and E.shape == (3, 3):
                            n, Rm, tv, m2 = cv2.recoverPose(E, p0[good], p1[good], K, mask=m)
                            C = -Rm.T @ tv.ravel(); w = cv2.Rodrigues(Rm.T)[0].ravel()
                            r.update(n_inl=int(n), wx=w[0], wy=w[1], wz=w[2], ux=C[0], uy=C[1], uz=C[2], modo="mono")
        self.prev = dict(t=t_us, L=L, pts=pts, Z=Z)
        return r


def finestre_moto(X):
    t = X[:, 0] / 1e6; a = np.linalg.norm(X[:, 1:4], axis=1)
    b = np.floor(t).astype(int)
    d = pd.DataFrame(dict(b=b, a=a)).groupby("b").a.std()
    mv = d.index[d.values > MOV_SA_G].values
    return mv


def elabora(pref, out):
    FA, clA = frames(pref, "A")
    pb = abbina_B(pref, FA)
    FB, clB = frames(pb, "B") if pb else (np.zeros((0, 4), np.int64), [])
    X = imu(pref)
    mv = finestre_moto(X) if len(X) else np.array([])
    tA = FA[:, 0] / 1e6
    vicino = np.zeros(len(FA), bool)
    if len(mv):
        j = np.searchsorted(mv, tA)
        dmin = np.minimum(np.abs(tA - mv[np.clip(j, 0, len(mv) - 1)]), np.abs(tA - mv[np.clip(j - 1, 0, len(mv) - 1)]))
        vicino = dmin <= MARGINE_S
    size = probe_size(clA[0])
    cpath, cnota = calib_per(pref)
    S = rettifica(load_calib(cpath, size))
    f, cx, cy, B, d0 = S["f"], S["cx"], S["cy"], S["B"], S["d0"]
    idxB, dtB = coppie(FA, FB, 5000)
    SA, SB = Sorgente(clA, size), (Sorgente(clB, probe_size(clB[0])) if len(clB) else None)
    P = Passo(f, cx, cy, B, d0)
    rows = []
    t0 = time.time()
    for k in np.where(vicino)[0]:
        ia = SA.get(FA[k, 3], FA[k, 2])
        if ia is None: P.prev = None; continue
        L = cv2.remap(ia, *S["m1"], cv2.INTER_LINEAR)
        R_ = None
        if SB is not None and idxB[k] >= 0:
            jb = idxB[k]; ib = SB.get(FB[jb, 3], FB[jb, 2])
            if ib is not None and ib.shape == ia.shape: R_ = cv2.remap(ib, *S["m2"], cv2.INTER_LINEAR)
        r = P.step(int(FA[k, 0]), L, R_)
        r["b_dt_us"] = float(dtB[k]) if idxB[k] >= 0 else np.nan
        rows.append(r)
        if len(rows) % 2000 == 0:
            print(pref, len(rows), "/", int(vicino.sum()), f"{len(rows) / (time.time() - t0):.1f} fps", flush=True)
    d = pd.DataFrame(rows)
    d.attrs = {}
    d.to_csv(out, index=False)
    with open(out + ".meta", "w") as fo:
        fo.write(f"sessione_A={pref}\nsessione_B={pb}\ncalib={os.path.basename(cpath)}\ncalib_nota={cnota}\nsize={size}\n"
                 f"f={f}\nB={B}\nd0={d0}\nmoto_imu_s={len(mv)}\nfotogrammi={int(vicino.sum())}\n")
    print(pref, "fatto", len(d), "righe", f"{time.time() - t0:.0f} s", flush=True)


def sessioni_moto(min_s=30):
    out = []
    for p in sessioni_A():
        X = imu(p)
        if len(X) < 500: continue
        if len(finestre_moto(X)) >= min_s: out.append(p)
    return out


if __name__ == "__main__":
    os.makedirs(WORK, exist_ok=True)
    ss = sys.argv[1:] or sessioni_moto()
    for p in ss:
        out = os.path.join(WORK, f"vo_{p}.csv")
        if os.path.exists(out) and os.path.exists(out + ".meta"):
            print(p, "gia' fatto"); continue
        elabora(p, out)
