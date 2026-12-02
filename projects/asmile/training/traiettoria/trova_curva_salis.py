#!/usr/bin/env python3
"""trova_curva_salis.py — tutti i passaggi dalla curva a SINISTRA verso piazza Salis (Daniele 02/12: "quella del 25 novembre,
trovane altre; studiale e domani la facciamo in autonomia, rallentando come faccio io e sterzando").
Riconoscimento del POSTO dalle immagini (il GPS ha il fix a tratti): fotogrammi di riferimento della curva del 25/11 12:08
(session_20261125_120812 f54-f118) contro i fotogrammi salvati del dataset corridoio (tutte le sessioni, anche quelle
gia' su TeraBox) e, con --video, contro i video sul Mac. ORB + rapporto di Lowe + omografia RANSAC: punteggio = punti in
accordo. Uscita: training/traiettoria/curva_salis_passaggi.json (sessione, fotogramma, punteggio).
Uso: ~/.asmile_depth_venv/bin/python training/traiettoria/trova_curva_salis.py [--video] [--soglia 40]
"""
import argparse, glob, json, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
HR = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio", "hr", "asmile-001")
RIF_SESS, RIF_F = "session_20261125_120812", [54, 70, 86, 102, 118]
orb = cv2.ORB_create(1500); bf = cv2.BFMatcher(cv2.NORM_HAMMING)


def desc(g):
    g = cv2.resize(g, (640, int(640 * g.shape[0] / g.shape[1])))
    k, d = orb.detectAndCompute(g, None)
    return k, d


def punteggio(a, b):
    (ka, da), (kb, db) = a, b
    if da is None or db is None or len(ka) < 20 or len(kb) < 20:
        return 0
    m = [x for x, y in (p for p in bf.knnMatch(da, db, k=2) if len(p) == 2) if x.distance < 0.75 * y.distance]
    if len(m) < 12:
        return 0
    pa = np.float32([ka[x.queryIdx].pt for x in m]); pb = np.float32([kb[x.trainIdx].pt for x in m])
    H, inl = cv2.findHomography(pa, pb, cv2.RANSAC, 6.0)
    return int(inl.sum()) if inl is not None else 0


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--video", action="store_true"); ap.add_argument("--soglia", type=int, default=40)
    a = ap.parse_args()
    rif = [desc(cv2.imread(os.path.join(HR, RIF_SESS, f"f{f:06d}.jpg"), 0)) for f in RIF_F]
    trovati = {}
    sess = sorted(os.listdir(HR))
    for s in sess:
        if s == RIF_SESS:
            continue
        best = (0, None)
        for f in sorted(os.listdir(os.path.join(HR, s))):
            d = desc(cv2.imread(os.path.join(HR, s, f), 0))
            sc = max(punteggio(r, d) for r in rif)
            if sc > best[0]:
                best = (sc, int(f[1:7]))
        if best[0] >= a.soglia:
            trovati[s] = dict(fonte="fotogrammi salvati", fotogramma=best[1], punteggio=best[0])
            print(f"{s}: f{best[1]} punteggio {best[0]}", flush=True)
    if a.video:
        for v in sorted(glob.glob(os.path.join(ASM, "asmile-loggers", "asmile-001", "session_*_right.h264"))):
            s = os.path.basename(v)[:-len("_right.h264")]
            if s in trovati or os.path.getsize(v) < 5e6:
                continue
            p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v, "-fps_mode", "passthrough",
                                  "-vf", "select=not(mod(n\\,15))", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
            best, i = (0, None), 0
            while True:
                b = p.stdout.read(1024000)
                if len(b) < 1024000:
                    break
                sc = max(punteggio(r, desc(np.frombuffer(b, np.uint8).reshape(800, 1280))) for r in rif)
                if sc > best[0]:
                    best = (sc, i * 15)
                i += 1
            p.kill()
            if best[0] >= a.soglia:
                trovati[s] = dict(fonte="video", fotogramma=best[1], punteggio=best[0])
                print(f"{s} (video): f{best[1]} punteggio {best[0]}", flush=True)
    json.dump(dict(riferimento=dict(sessione=RIF_SESS, fotogrammi=RIF_F), soglia=a.soglia, passaggi=trovati),
              open(os.path.join(HERE, "curva_salis_passaggi.json"), "w"), indent=1)
    print(f"FINE: {len(trovati)} passaggi", flush=True)


if __name__ == "__main__":
    main()
