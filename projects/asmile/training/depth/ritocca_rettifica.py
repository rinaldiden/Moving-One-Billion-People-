#!/usr/bin/env python3
"""ritocca_rettifica.py — dopo un RIMONTAGGIO le due camere ruotano un poco fra loro e la rettifica non vale piu' (02/12
mattina #001: dy -7 px, stereo senza piano strada). Qui si ritocca SOLO la rotazione relativa R (3 angoli piccoli),
lasciando ottiche (K, distorsione) e baseline della calib validata: si minimizza lo scarto verticale dei punti corrispondenti
dopo la rettifica, su molti fotogrammi del giro (bici in moto = scene diverse, punti vicini e lontani).
Non tocca la calib in uso: scrive logger/depth/calib_<unita>.CANDIDATO_<data>_ritocco.json + rapporto; la si prova con
allineamento_stereo.py e stima_montaggio.py (piani strada e altezza 0,83 m tornano?) prima di metterla in uso.
Uso: ~/.asmile_depth_venv/bin/python training/depth/ritocca_rettifica.py <sessione>... [--calib ...] [--fotogrammi 40]
"""
import argparse, json, os, subprocess, sys, time
import numpy as np, cv2
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from stereo_common import Calib   # noqa: E402


def coppie(sd, n, passo=150, salta=300):
    v = lambda c: os.path.join(sd, f"video_{c}.h264") if os.path.exists(os.path.join(sd, f"video_{c}.h264")) else f"{sd}_{c}.h264"
    dec = lambda c: subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v(c), "-fps_mode", "passthrough",
                                      "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    pR, pL = dec("right"), dec("left"); i = -1; out = []
    try:
        while len(out) < n:
            bR, bL = pR.stdout.read(1024000), pL.stdout.read(1024000)
            if len(bR) < 1024000 or len(bL) < 1024000:
                break
            i += 1
            if i >= salta and i % passo == 0:
                out.append((np.frombuffer(bR, np.uint8).reshape(800, 1280).copy(), np.frombuffer(bL, np.uint8).reshape(800, 1280).copy()))
    finally:
        pR.kill(); pL.kill()
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessioni", nargs="+")
    ap.add_argument("--calib", default=os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json"))
    ap.add_argument("--fotogrammi", type=int, default=40); ap.add_argument("--unita", default="asmile-001")
    a = ap.parse_args()
    cal = Calib.load(a.calib); R0 = cal.rectify()
    sift = cv2.SIFT_create(4000); bf = cv2.BFMatcher()
    P1s, P2s = [], []
    for sd in a.sessioni:
        for g1, g2 in coppie(sd, a.fotogrammi // len(a.sessioni)):
            # punti sulle immagini RETTIFICATE con la calib attuale (stesse convenzioni di avoid: 'right' = cam0 = m1)
            r1 = cv2.remap(g1, R0["m1x"], R0["m1y"], cv2.INTER_LINEAR); r2 = cv2.remap(g2, R0["m2x"], R0["m2y"], cv2.INTER_LINEAR)
            k1, d1 = sift.detectAndCompute(r1, None); k2, d2 = sift.detectAndCompute(r2, None)
            if d1 is None or d2 is None:
                continue
            mm = [m for m, n2 in bf.knnMatch(d1, d2, k=2) if m.distance < 0.7 * n2.distance]
            p1 = np.float32([k1[m.queryIdx].pt for m in mm]); p2 = np.float32([k2[m.trainIdx].pt for m in mm])
            if len(p1) < 30:
                continue
            dx, dy = p1[:, 0] - p2[:, 0], p1[:, 1] - p2[:, 1]
            ok = (np.abs(dy - np.median(dy)) < 6) & (dx > -2) & (dx < 250)
            P1s.append(p1[ok]); P2s.append(p2[ok])
    p1 = np.vstack(P1s); p2 = np.vstack(P2s)
    print(f"{len(p1)} punti corrispondenti; dy prima: mediana {np.median(p1[:, 1] - p2[:, 1]):+.2f} px", flush=True)
    # dai punti rettificati ai raggi delle camere originali (inversa della rettifica attuale), poi rettifica con R ritoccata
    def raggi(p, K, d, Rr, P):
        # rettificato -> raggio nel sistema rettificato -> sistema camera originale (Rr^T)
        xy = (p - P[:2, 2]) / P[0, 0]
        ray = np.hstack([xy, np.ones((len(xy), 1))]) @ Rr          # = (Rr^T ray^T)^T
        return ray / ray[:, 2:3]
    ray1 = raggi(p1, cal.K1, cal.d1, R0["R1"], R0["P1"]); ray2 = raggi(p2, cal.K2, cal.d2, R0["R2"], R0["P2"])

    def rett(rv):
        Rc = cv2.Rodrigues(np.asarray(rv, float))[0] @ cal.R
        R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(cal.K1, cal.d1, cal.K2, cal.d2, cal.size, Rc, cal.T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
        return Rc, R1, R2, P1, P2

    def res(rv):
        _, R1, R2, P1, P2 = rett(rv)
        q1 = ray1 @ R1.T; q2 = ray2 @ R2.T
        y1 = q1[:, 1] / q1[:, 2] * P1[1, 1] + P1[1, 2]; y2 = q2[:, 1] / q2[:, 2] * P2[1, 1] + P2[1, 2]
        return y1 - y2
    print(f"controllo ricostruzione (rotazione nulla): dy mediana {np.median(res([0, 0, 0])):+.2f} px", flush=True)
    sol = least_squares(res, np.zeros(3), loss="soft_l1", f_scale=1.0)
    r = res(sol.x)
    ang = np.degrees(sol.x)
    print(f"ritocco rotazione (gradi, Rodrigues): {ang.round(3)}; dy dopo: mediana {np.median(r):+.2f} px, |dy| p90 {np.percentile(np.abs(r), 90):.2f}")
    Rc = rett(sol.x)[0]
    nuova = Calib(cal.K1, cal.d1, cal.K2, cal.d2, Rc, cal.T, size=cal.size, baseline_mm=cal.baseline_mm)
    out = os.path.join(ROOT, "logger", "depth", f"calib_{a.unita}.CANDIDATO_{time.strftime('%Y%m%d')}_ritocco.json")
    nuova.save(out)
    json.dump(dict(base=os.path.basename(a.calib), sessioni=[os.path.basename(s) for s in a.sessioni], punti=int(len(p1)),
                   dy_prima=float(np.median(p1[:, 1] - p2[:, 1])), dy_dopo=float(np.median(r)), dy_abs_p90_dopo=float(np.percentile(np.abs(r), 90)),
                   rotazione_deg=ang.tolist(), nota="solo R ritoccata; K, distorsione e T della calib validata. Da provare prima di usarla."),
              open(out + ".report.json", "w"), indent=1)
    print("scritto", out)


if __name__ == "__main__":
    main()
