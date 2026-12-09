#!/usr/bin/env python3
"""allineamento_stereo.py — scarto verticale (dy) fra le due camere RETTIFICATE di una sessione: ORB + match sui fotogrammi,
mediana di dy. Rettifica buona |dy| < 1 px; sopra DY_MAX la stereo non e' affidabile (SGBM cerca solo lungo la riga).
02/12: dopo il rimontaggio della mattina #001 ha dy circa -7 px (01/12: 0 / -1): niente piano strada, distanze stereo
spazzatura. Chi lo usa: estrai_distanza.py (niente etichette di distanza da sessioni disallineate), controlli dopo il giro.
Uso: ~/.asmile_depth_venv/bin/python training/depth/allineamento_stereo.py <cartella_sessione>... [--calib ...]
"""
import argparse, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from stereo_common import Calib   # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "training"))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

DY_MAX = 2.0


def _video(sd, cam):
    v = os.path.join(sd, f"video_{cam}.h264")
    return v if os.path.exists(v) else f"{sd}_{cam}.h264"


def dy_sessione(sd, R, n=20, passo=200, salta=300):
    """-> (dy mediana px, n fotogrammi usati) oppure (None, 0)."""
    # 09/12: coppie per orario di scatto (coppie_stereo). Per indice, sulle sessioni con la destra partita prima, il moto in
    # avanti spostava la mediana di dy (03/12 173452: -1,58 px invece di ~0) e poteva far scegliere l'epoca sbagliata.
    gen = CS.zip_coppie(_video(sd, "right"), _video(sd, "left"))
    try:
        primo = next(gen)                                  # qui si vede se i frames_*.csv ci sono e indicizzano i video
    except (FileNotFoundError, ValueError, StopIteration) as e:
        print(f"{os.path.basename(sd.rstrip('/'))}: dy non misurabile senza coppie per orario ({e})", file=sys.stderr)
        return None, 0
    import itertools
    gen_tutto = itertools.chain([primo], gen)
    orb = cv2.ORB_create(3000); bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    i, dys = -1, []
    try:
        for gR, gL in gen_tutto:
            if len(dys) >= n:
                break
            i += 1
            if i < salta or i % passo or gL is None:
                continue
            a = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            b = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            k1, d1 = orb.detectAndCompute(a, None); k2, d2 = orb.detectAndCompute(b, None)
            if d1 is None or d2 is None:
                continue
            m = bf.match(d1, d2)
            if len(m) < 30:
                continue
            p1 = np.float32([k1[x.queryIdx].pt for x in m]); p2 = np.float32([k2[x.trainIdx].pt for x in m])
            dx, dy = p1[:, 0] - p2[:, 0], p1[:, 1] - p2[:, 1]
            ok = (np.abs(dy) < 25) & (dx > -2) & (dx < 200)
            if ok.sum() > 30:
                dys.append(float(np.median(dy[ok])))
    finally:
        gen.close()
    return (float(np.median(dys)), len(dys)) if dys else (None, 0)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessioni", nargs="+")
    ap.add_argument("--calib", default=os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json"))
    a = ap.parse_args()
    R = Calib.load(a.calib).rectify()
    for sd in a.sessioni:
        dy, n = dy_sessione(sd, R)
        esito = "n.d." if dy is None else ("OK" if abs(dy) <= DY_MAX else "DISALLINEATA")
        print(f"{os.path.basename(sd)}: dy {dy if dy is None else f'{dy:+.2f}'} px su {n} fotogrammi -> {esito}")


if __name__ == "__main__":
    main()
