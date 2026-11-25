#!/usr/bin/env python3
"""logger02_comune.py — funzioni comuni per manovre/velocita' di logger02 (HW3: 2 x ESP32-P4, A=camera SINISTRA + IMU, B=destra).
Solo lettura dei dati GIA' scaricati in asmile-loggers/logger02/ (nessun accesso al logger).

Formato (firmware HW3):
  clip_<ts>_A_<n>.h264 + _frames.csv  (frame,t_us,t_a_us,bytes)   t_us = orologio della A (riparte a ogni avvio)
  clip_<ts>_B_<n>.h264 + _frames.csv  (frame,t_us,t_a_us,bytes)   t_a_us = orologio della A stimato dalla B
  sensors_<ts>_<n>.csv  (t_us,frame,imu_ax_g..imu_gz_dps,batt_v)  IMU MPU6050 sulla A, 50 Hz, t_us orologio della A
  salute_<ts>_<n>.csv   (ora ISO, t_us, ...)                      ora vera <-> t_us della A
Sessione = prefisso <ts> della A. La B ha un suo <ts> (orologio suo): la abbino per nome vicino (<30 min) e
sovrapposizione degli intervalli t_a_us, MAI mescolando sessioni (tutte ripartono da t~9 s).
"""
import csv, datetime, functools, glob, json, os, re, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
D02 = os.path.join(ROOT, "asmile-loggers", "logger02")
WORK = os.path.join(ROOT, "asmile-loggers", "_work", "logger02_velocita")   # intermedi pesanti: NON su git
DEPTH = os.path.join(ROOT, "logger", "depth")


def name_ep(pref):
    return datetime.datetime.strptime(pref, "%Y%m%d_%H%M%S").timestamp()


def clips(pref, side):
    out = []
    for f in sorted(glob.glob(os.path.join(D02, f"clip_{pref}_{side}_*.h264"))):
        fc = f[:-5] + "_frames.csv"
        if os.path.getsize(f) == 0 or not os.path.exists(fc) or os.path.getsize(fc) == 0:
            continue
        out.append((f, fc))
    return out


def frames(pref, side):
    """array (t_us, t_a_us, idx_nel_clip, clip_id) + lista clip"""
    rows, cl = [], []
    for ci, (f, fc) in enumerate(clips(pref, side)):
        try:
            for i, r in enumerate(csv.DictReader(open(fc))):
                rows.append((int(r["t_us"]), int(r["t_a_us"]), i, ci))
        except Exception:
            continue
        cl.append(f)
    return np.array(rows, dtype=np.int64).reshape(-1, 4), [f for f, _ in clips(pref, side)]


def imu(pref):
    rows = []
    for f in sorted(glob.glob(os.path.join(D02, f"sensors_{pref}*.csv"))):
        try:
            for r in csv.DictReader(open(f)):
                try:
                    rows.append([int(r["t_us"])] + [float(r[c]) for c in ("imu_ax_g", "imu_ay_g", "imu_az_g", "imu_gx_dps", "imu_gy_dps", "imu_gz_dps")])
                except (ValueError, TypeError, KeyError):
                    pass
        except Exception:
            pass
    X = np.array(rows).reshape(-1, 7)
    if len(X):
        X = X[np.argsort(X[:, 0])]
        X = X[np.r_[True, np.diff(X[:, 0]) > 0]]
    return X


def ora_vera(pref):
    """(t_us -> epoch) dalla salute della A: offset mediano ora - t_us. None se manca."""
    off = []
    for f in sorted(glob.glob(os.path.join(D02, f"salute_{pref}_*.csv")))[:3]:
        try:
            for r in csv.DictReader(open(f)):
                ep = datetime.datetime.fromisoformat(r["ora"]).timestamp()
                off.append(ep - int(r["t_us"]) / 1e6)
        except Exception:
            pass
    return float(np.median(off)) if off else None


def sessioni_A():
    s = set()
    for f in glob.glob(os.path.join(D02, "clip_*_A_*.h264")):
        m = re.match(r"clip_(\d{8}_\d{6})_A_\d{5}\.h264$", os.path.basename(f))
        if m: s.add(m.group(1))
    return sorted(s)


def abbina_B(pref, FA=None, tol_us=3000):
    """prefisso B della stessa sessione: quello con piu' fotogrammi A che trovano un fotogramma B entro tol (t_a_us).
    Sessioni di avvii diversi ripartono tutte da t~9 s: una sovrapposizione di intervalli non basta, conta l'aggancio fine."""
    if FA is None: FA, _ = frames(pref, "A")
    if not len(FA): return None
    best = None
    for f in glob.glob(os.path.join(D02, "clip_*_B_00000.h264")):
        m = re.match(r"clip_(\d{8}_\d{6})_B_", os.path.basename(f))
        if not m or abs(name_ep(m.group(1)) - name_ep(pref)) > 1800: continue
        FB, _ = frames(m.group(1), "B")
        if not len(FB): continue
        idx, dt = coppie(FA, FB, tol_us)
        n = int((idx >= 0).sum())
        if n > 0.05 * len(FA) and (best is None or n > best[1]): best = (m.group(1), n)
    return best[0] if best else None


def coppie(FA, FB, tol_us=5000):
    """per ogni fotogramma A l'indice del fotogramma B piu' vicino (t_a_us) e lo scarto; -1 se oltre tol"""
    if not len(FB): return np.full(len(FA), -1), np.full(len(FA), np.nan)
    tb = FB[:, 1]; o = np.argsort(tb); tb = tb[o]
    j = np.clip(np.searchsorted(tb, FA[:, 0]), 1, len(tb) - 1)
    jj = np.where(np.abs(tb[j] - FA[:, 0]) < np.abs(tb[j - 1] - FA[:, 0]), j, j - 1)
    dt = (tb[jj] - FA[:, 0]).astype(float)
    idx = o[jj]; idx[np.abs(dt) > tol_us] = -1
    return idx, dt


# --------------------------------------------------------------------------- calibrazione per data (SOLO logger02)
# Le camere si sono mosse nel case fra un giro e l'altro (rapporti calib_logger02_20261123/24.md): una calib per periodo.
CALIBS = [  # (da epoch inclusa, file, nota)
    ("2026-11-17T00:00", "calib_logger02.CANDIDATO_v2_20261123.json", "v2 (giro 23/11 mattina); prima del 23/11 montaggio NON verificato"),
    ("2026-11-23T13:00", "calib_logger02.CANDIDATO_v3_giro2_20261123.json", "v3 (giro2 23/11 13:46, rosso nei primi 6 min)"),
    ("2026-11-23T19:47", "calib_logger02.CANDIDATO_v4_20261124.json", "v4 (case fissato 24/11, metro +-3% a 1.2-1.9 m)"),
    ("2026-11-24T15:30", "calib_logger02.CANDIDATO_v6_20261125.json", "v6 (dopo rimessa a fuoco 24/11 ~15:30, metro 25/11)"),
]


def calib_per(pref):
    ep = name_ep(pref)
    sel = None
    for da, f, nota in CALIBS:
        if ep >= datetime.datetime.fromisoformat(da).timestamp(): sel = (f, nota)
    return os.path.join(DEPTH, sel[0]), sel[1]


def probe_size(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", path],
                       capture_output=True, text=True).stdout.strip().split(",")
    return int(r[0]), int(r[1])


def load_calib(path, size):
    """JSON adattato alla risoluzione della sessione: 720<->800 = finestra verticale, cy +-40 (stessa regola di logger02_v2/common.py)"""
    c = json.load(open(path)); Wc, Hc = c["size"]; Ws, Hs = size
    if (Wc, Hc) != (Ws, Hs):
        assert Wc == Ws, "larghezza diversa"
        dy = (Hs - Hc) / 2.0
        for k in ("K_left", "K_right"): c[k][1][2] += dy
        c["size"] = [Ws, Hs]
    return c


def rettifica(c):
    import cv2
    K1 = np.array(c["K_left"]); K2 = np.array(c["K_right"]); d1 = np.array(c["dist_left"]); d2 = np.array(c["dist_right"])
    R = np.array(c["R"]); T = np.array(c["T"]).reshape(3, 1)
    T = T / np.linalg.norm(T) * 0.200 if abs(np.linalg.norm(T) - 0.2) > 0.03 else T  # |T| 200 mm (confermato dai pixel 199+-4)
    sz = tuple(c["size"])
    R1, R2, P1, P2, *_ = cv2.stereoRectify(K1, d1, K2, d2, sz, R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    m1 = cv2.initUndistortRectifyMap(K1, d1, R1, P1, sz, cv2.CV_32FC1)
    m2 = cv2.initUndistortRectifyMap(K2, d2, R2, P2, sz, cv2.CV_32FC1)
    return dict(m1=m1, m2=m2, f=float(P1[0, 0]), cx=float(P1[0, 2]), cy=float(P1[1, 2]), B=float(np.linalg.norm(T)),
                d0=float(c.get("d0_px", 0.0) or 0.0), R1=R1)


def decode(path, size):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
    W, H = size
    n = len(p.stdout) // (W * H)
    return np.frombuffer(p.stdout[:n * W * H], np.uint8).reshape(n, H, W)
