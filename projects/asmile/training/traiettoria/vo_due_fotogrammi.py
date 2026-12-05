#!/usr/bin/env python3
"""vo_due_fotogrammi.py — variante (d) del corridoio "due letture": l'IMBARDATA vista dalla camera fra DUE fotogrammi consecutivi
(15 fps = 66 ms), odometria visiva leggera. Daniele 05/12 ("tra encoder, giroscopio e visione dobbiamo sapere dove stiamo andando").

Per ogni coppia (n-1, n) della camera di riferimento m1 (*_right.h264, come maestro_video.py) RETTIFICATA con la calib DELLA SUA
unita' ed epoca (pi/autonomous/montaggio.py epoca_sessione, logger/depth/stereo_common.py Calib; mai calib di un'altra unita'):
  punti KLT (andata e ritorno) -> matrice essenziale con K rettificata (RANSAC) -> rotazione R -> imbardata = rotazione attorno
  all'asse verticale della camera (pitch di montaggio < 1 grado, trascurato). La rotazione non ha bisogno della distanza: nessuna
  distanza da una camera sola (regola DUE CAMERE: le distanze restano della coppia stereo).
SEGNO: yaw_dps del CSV e' la rotazione grezza; imbardata + destra = -yaw_dps (misurato 05/12 su 40 s di 171330, 380-420 s, di sera:
guadagno -1,00 contro il giroscopio). ESITO di quella prova: errore mediano 6 dps, p90 35 dps (giroscopio ~1 dps), correlazione 0,14:
fra due fotogrammi a 500 kbps di sera la rotazione (0,1-0,3 gradi) e' sotto il rumore -> la visione a due fotogrammi NON serve per
l'imbardata; resta solo per stimare il bias su medie lunghe (non fatto). Costo 9,9 ms/coppia su un core del Mac a 640x400.
Uscita: asmile-loggers/_corridoio_realtime/vo_<sessione>.csv  (t_ms, dt_ms, yaw_dps, n_punti, inlier, peso, ms_calcolo)
Costo misurato con cv2.setNumThreads(1) (un core): colonna ms_calcolo (rettifica + KLT + essenziale; la decodifica h264 no,
sul Pi i fotogrammi arrivano gia' grezzi dalla camera).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/vo_due_fotogrammi.py --sessione session_20261203_171330 [--max-s 0]
"""
import argparse, csv, json, math, os, subprocess, sys, time
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "pi", "autonomous")):
    sys.path.insert(0, p)
from stereo_common import Calib            # noqa: E402
from montaggio import epoca_sessione        # noqa: E402

OUTD = os.path.join(ASM, "asmile-loggers", "_corridoio_realtime")
INV = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
SCALA = 0.5                                  # si lavora a 640x400: basta per la rotazione e costa 1/4


def gray_frames(path, w=1280, h=800):
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-f", "h264", "-i", path,
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(w * h)
            if len(b) < w * h:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w)
    finally:
        p.kill()


class VO:
    """imbardata fra il fotogramma precedente e quello nuovo. Tiene SOLO il fotogramma precedente."""
    def __init__(self, calib_path):
        cal = Calib.load(calib_path); R = cal.rectify()
        self.mx = cv2.resize(R["m1x"], None, fx=SCALA, fy=SCALA) * SCALA if R["m1x"].dtype == np.float32 else None
        self.my = cv2.resize(R["m1y"], None, fx=SCALA, fy=SCALA) * SCALA if self.mx is not None else None
        if self.mx is None:                     # mappe intere (CV_16SC2): rettifica a piena risoluzione poi riduce
            self.full = (R["m1x"], R["m1y"])
        P = R["P1"]; self.K = np.array([[P[0, 0] * SCALA, 0, P[0, 2] * SCALA], [0, P[1, 1] * SCALA, P[1, 2] * SCALA], [0, 0, 1]], float)
        self.prev = None; self.prev_pts = None
        h, w = int(800 * SCALA), int(1280 * SCALA)
        self.mask = np.zeros((h, w), np.uint8); self.mask[int(0.05 * h):int(0.85 * h), :] = 255   # niente muso in basso

    def rettifica(self, g):
        if self.mx is not None:
            return cv2.remap(g, self.mx, self.my, cv2.INTER_LINEAR)
        return cv2.resize(cv2.remap(g, *self.full, cv2.INTER_LINEAR), None, fx=SCALA, fy=SCALA, interpolation=cv2.INTER_AREA)

    def passo(self, g):
        img = self.rettifica(g); out = (np.nan, 0, 0)
        if self.prev is not None:
            p0 = self.prev_pts if self.prev_pts is not None and len(self.prev_pts) >= 80 else \
                cv2.goodFeaturesToTrack(self.prev, 250, 0.01, 8, mask=self.mask)
            if p0 is not None and len(p0) >= 15:
                p1, s1, _ = cv2.calcOpticalFlowPyrLK(self.prev, img, p0, None, winSize=(15, 15), maxLevel=3)
                pb, sb, _ = cv2.calcOpticalFlowPyrLK(img, self.prev, p1, None, winSize=(15, 15), maxLevel=3)
                ok = (s1[:, 0] == 1) & (sb[:, 0] == 1) & (np.linalg.norm((pb - p0)[:, 0], axis=1) < 0.7)
                a, b = p0[ok, 0], p1[ok, 0]
                if len(a) >= 15:
                    E, m = cv2.findEssentialMat(a, b, self.K, cv2.RANSAC, 0.999, 0.7)
                    if E is not None and E.shape == (3, 3):
                        n_in, Rm, _, _ = cv2.recoverPose(E, a, b, self.K, mask=m)
                        yaw = math.atan2(Rm[0, 2], Rm[2, 2]) if n_in >= 15 else np.nan   # attorno all'asse verticale (y in giu')
                        out = (yaw, len(a), int(n_in))
        self.prev = img
        self.prev_pts = cv2.goodFeaturesToTrack(img, 250, 0.01, 8, mask=self.mask)
        return out


def fai(sess, max_s=0.0, da_s=0.0, out=None):
    cv2.setNumThreads(1)
    inv = {r["sessione"]: r for r in csv.DictReader(open(INV))}
    r = inv[sess]; sd = os.path.join(ASM, r["dir"]); vid = os.path.join(ASM, r["video"])
    ep = epoca_sessione(sd)
    if not ep:
        raise SystemExit(f"{sess}: epoca camere non trovata (allineamento stereo): non uso calib a caso")
    tR = []
    for x in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))):
        try:
            tR.append(int(x["t_ms"]))
        except (TypeError, ValueError):
            break
    vo = VO(ep["calib"]); os.makedirs(OUTD, exist_ok=True)
    out = out or os.path.join(OUTD, f"vo_{sess}.csv"); righe = []; t0 = time.time()
    for n, g in enumerate(gray_frames(vid)):
        if n >= len(tR) or (max_s and (tR[n] - tR[0]) / 1000 > da_s + max_s):
            break
        if (tR[n] - tR[0]) / 1000 < da_s:
            continue
        c0 = time.perf_counter(); yaw, npt, nin = vo.passo(g); ms = (time.perf_counter() - c0) * 1000
        if n == 0:
            continue
        dt = (tR[n] - tR[n - 1]) / 1000
        ydps = math.degrees(yaw) / dt if np.isfinite(yaw) and 0.03 < dt < 0.2 else np.nan
        peso = 0.0 if not np.isfinite(ydps) else min(1.0, max(0.0, (nin - 15) / 45.0))
        righe.append((tR[n], round(dt * 1000), ydps, npt, nin, round(peso, 2), round(ms, 2)))
        if n % 1500 == 0:
            print(f"  {sess}: {n} fotogrammi, {np.median([q[6] for q in righe]):.1f} ms/coppia, {time.time() - t0:.0f} s", flush=True)
    with open(out, "w") as fh:
        w = csv.writer(fh); w.writerow(["t_ms", "dt_ms", "yaw_dps", "n_punti", "inlier", "peso", "ms_calcolo"])
        for q in righe:
            w.writerow([q[0], q[1], "" if not np.isfinite(q[2]) else f"{q[2]:.3f}", q[3], q[4], q[5], q[6]])
    print(f"{sess}: {len(righe)} coppie -> {out} ({(time.time() - t0) / 60:.1f} min), epoca {ep['nome']}", flush=True)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione", action="append", required=True); ap.add_argument("--max-s", type=float, default=0.0)
    ap.add_argument("--da-s", type=float, default=0.0); ap.add_argument("--uscita", default=None)
    a = ap.parse_args()
    for s in a.sessione:
        fai(s, a.max_s, a.da_s, a.uscita)
