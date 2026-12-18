#!/usr/bin/env python3
"""calib_rimontaggio.py — calibrazione di logger02 per l'EPOCA dopo il rimontaggio del 07/12 (asmile-calib, 18/12).

Problema: dopo il rimontaggio le due camere hanno uno scarto verticale A-B di ~2,8 px (calib 06/12: <0,4). La lente
(K, distorsione) e T restano quelle del tabellone del 06/12; cambia solo la ROTAZIONE relativa. Qui si rifitta una
piccola rotazione Q della camera B (R' = Q R, T' = Q T) SUL GIRO 07/12 15:23, senza metro e senza marker:
  - pitch e roll: scarto verticale dei punti SIFT naturali (epipolare) su TUTTA l'immagine;
  - yaw (convergenza, quella che cambia la distanza e che il dy non vede): disparita' dei punti LONTANI (montagne,
    palazzi a >300 m): a distanza infinita la disparita' deve essere 0.
Si fitta su meta' dei fotogrammi (tempo pari) e si verifica sull'altra meta' (mai usata). Marker, strada, metro NON entrano
nel fit: servono solo per giudicare.

Uso:
  calib_rimontaggio.py estrai --dir <clip A e B del giro> --out matches.pkl [--passo 30]
  calib_rimontaggio.py fit --matches matches.pkl --calib calib_logger02.20261206.json --out nuova.json [--senza-yaw]
Le immagini restano locali (asmile-loggers.noindex), nel repo solo questo script e i json.
"""
import argparse, csv, glob, json, os, pickle, sys
import cv2
import numpy as np
from scipy.optimize import least_squares

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
W, H = 1280, 800


def carica(calib):
    c = json.load(open(calib))
    K1, K2, d1, d2 = (np.array(c[k], float) for k in ("K_left", "K_right", "dist_left", "dist_right"))
    return c, K1, K2, d1, d2, np.array(c["R"], float), np.array(c["T"], float).reshape(3, 1)


def rettifica(K1, K2, d1, d2, R, T):
    R1, R2, P1, P2, _, _, _ = cv2.stereoRectify(K1, d1, K2, d2, (W, H), R, T, flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    return R1, R2, P1, P2


def mappe(K1, K2, d1, d2, R, T):
    R1, R2, P1, P2 = rettifica(K1, K2, d1, d2, R, T)
    return (cv2.initUndistortRectifyMap(K1, d1, R1, P1, (W, H), cv2.CV_32FC1),
            cv2.initUndistortRectifyMap(K2, d2, R2, P2, (W, H), cv2.CV_32FC1), (R1, R2, P1, P2))


# ------------------------------------------------------------------------------------------------ estrazione
def estrai(a):
    from calib_charuco_dual import gray_frames
    cA = sorted(glob.glob(os.path.join(a.dir, "clip_*_A_*.h264")))
    cB = sorted(glob.glob(os.path.join(a.dir, "clip_*_B_*.h264")))

    def fotogrammi(clips):
        out = {}
        for h in clips:
            with open(h[:-5] + "_frames.csv") as f:
                fr = [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]
            for i, g in enumerate(gray_frames(h, W, H)):
                if i >= len(fr):
                    break
                if fr[i][0] % a.passo == 0:
                    out[fr[i][0]] = (fr[i][1], g)
        return out
    FA, FB = fotogrammi(cA), fotogrammi(cB)
    num = [n for n in sorted(set(FA) & set(FB)) if abs(FA[n][0] - FB[n][0]) <= 2000]
    print(f"coppie {len(num)} (A {len(FA)}, B {len(FB)})", flush=True)
    c, K1, K2, d1, d2, R, T = carica(a.calib)
    (m1x, m1y), (m2x, m2y), (R1, R2, P1, P2) = mappe(K1, K2, d1, d2, R, T)
    sift = cv2.SIFT_create(3000, contrastThreshold=0.015)
    bf = cv2.BFMatcher()
    righe = []
    for j, n in enumerate(num):
        L = cv2.remap(FA[n][1], m1x, m1y, cv2.INTER_LINEAR); Rr = cv2.remap(FB[n][1], m2x, m2y, cv2.INTER_LINEAR)
        ka, da = sift.detectAndCompute(L, None); kb, db = sift.detectAndCompute(Rr, None)
        if da is None or db is None or len(ka) < 20 or len(kb) < 20:
            continue
        for m in bf.knnMatch(da, db, k=2):
            if len(m) == 2 and m[0].distance < 0.75 * m[1].distance:
                p, q = ka[m[0].queryIdx].pt, kb[m[0].trainIdx].pt
                if -12 < p[0] - q[0] < 220 and abs(p[1] - q[1]) < 12:
                    righe.append((n, j, p[0], p[1], q[0], q[1], m[0].distance / m[1].distance, ka[m[0].queryIdx].size))
    M = np.array(righe, float)
    pickle.dump(dict(M=M, num=num, calib=os.path.basename(a.calib), passo=a.passo), open(a.out, "wb"))
    print(f"{len(M)} corrispondenze su {len(num)} coppie -> {a.out}")


# ------------------------------------------------------------------------------------------------ fit
def raggi(M, S):
    """punti rettificati con la calibrazione di partenza -> raggi normalizzati nei sistemi delle camere (L, B)"""
    R1, R2, P1, P2 = S
    def inv(Rx, P, x, y):
        v = np.linalg.inv(P[:, :3]) @ np.stack([x, y, np.ones_like(x)])
        return (Rx.T @ v).T
    return inv(R1, P1, M[:, 2], M[:, 3]), inv(R2, P2, M[:, 4], M[:, 5])


def rett_con_Q(q, nL, nB, K1, K2, d1, d2, R, T):
    Q = cv2.Rodrigues(np.asarray(q, float).reshape(3, 1))[0]
    R1, R2, P1, P2 = rettifica(K1, K2, d1, d2, Q @ R, Q @ T)
    a = (P1[:, :3] @ (R1 @ nL.T)).T; b = (P2[:, :3] @ (R2 @ nB.T)).T
    a = a[:, :2] / a[:, 2:3]; b = b[:, :2] / b[:, 2:3]
    return a, b, (R1, R2, P1, P2)


def zona(x, y):
    return (np.clip((y // (H / 3)).astype(int), 0, 2) * 3 + np.clip((x // (W / 3)).astype(int), 0, 2))


NOMI_ZONE = ["alto-sx", "alto-c", "alto-dx", "mezzo-sx", "centro", "mezzo-dx", "basso-sx", "basso-c", "basso-dx"]


def valuta(a, b, titolo):
    dy = a[:, 1] - b[:, 1]
    out = dict(n=int(len(dy)), dy_mediano=float(np.median(dy)), abs_mediana=float(np.median(np.abs(dy))),
               abs_p95=float(np.percentile(np.abs(dy), 95)), zone={})
    z = zona(a[:, 0], a[:, 1])
    for k in range(9):
        m = z == k
        if m.sum() >= 30:
            out["zone"][NOMI_ZONE[k]] = dict(n=int(m.sum()), dy_mediano=round(float(np.median(dy[m])), 3),
                                             abs_mediana=round(float(np.median(np.abs(dy[m]))), 3),
                                             abs_p95=round(float(np.percentile(np.abs(dy[m]), 95)), 3))
    print(f"[{titolo}] n {out['n']}  dy mediano {out['dy_mediano']:+.3f}  |dy| mediana {out['abs_mediana']:.3f}  p95 {out['abs_p95']:.3f}")
    for k, v in out["zone"].items():
        print(f"      {k:9s} n {v['n']:6d}  dy {v['dy_mediano']:+.3f}  |dy| med {v['abs_mediana']:.3f}  p95 {v['abs_p95']:.3f}")
    return out


def lontani(a, b, nmax=8.0):
    """disparita' dei punti lontani: d = xa - xb. Con yaw giusto, a distanza infinita d = 0."""
    d = a[:, 0] - b[:, 0]
    return d


def fit(args):
    P = pickle.load(open(args.matches, "rb"))
    M = P["M"]
    c, K1, K2, d1, d2, R, T = carica(args.calib)
    S0 = rettifica(K1, K2, d1, d2, R, T)
    nL, nB = raggi(M, S0)
    giro = M[:, 1]
    fit_m = (giro % 2 == 0)
    ver_m = ~fit_m
    print(f"corrispondenze {len(M)}: fit {fit_m.sum()} (coppie pari) / verifica {ver_m.sum()} (coppie dispari)")
    a0, b0, _ = rett_con_Q([0, 0, 0], nL, nB, K1, K2, d1, d2, R, T)
    print("PRIMA (calib 06/12, nessuna correzione):")
    valuta(a0[ver_m], b0[ver_m], "verifica prima")

    # punti lontani: disparita' <= dmax nella calibrazione di partenza (mai usati per pitch/roll)
    def res(q, m, con_yaw):
        a, b, _ = rett_con_Q(q, nL[m], nB[m], K1, K2, d1, d2, R, T)
        r = [(a[:, 1] - b[:, 1])]
        if con_yaw:
            d = a[:, 0] - b[:, 0]
            lon = d0[m] < args.lontano_px
            r.append(np.where(lon, d, 0.0) * args.peso_yaw)
        return np.concatenate(r)
    d0 = a0[:, 0] - b0[:, 0]
    print(f"punti lontani (disparita' < {args.lontano_px} px): fit {int((d0[fit_m] < args.lontano_px).sum())}, verifica {int((d0[ver_m] < args.lontano_px).sum())}")
    sol = least_squares(res, np.zeros(3), args=(fit_m, not args.senza_yaw), loss="soft_l1", f_scale=0.3,
                        x_scale=1e-3)
    q = sol.x
    print(f"Q (rotvec camera B, gradi): pitch/x {np.degrees(q[0]):+.4f}  yaw/y {np.degrees(q[1]):+.4f}  roll/z {np.degrees(q[2]):+.4f}")
    a1, b1, S1 = rett_con_Q(q, nL, nB, K1, K2, d1, d2, R, T)
    print("DOPO, sulle coppie di VERIFICA (mai nel fit):")
    ris = valuta(a1[ver_m], b1[ver_m], "verifica dopo")
    if M.shape[1] > 6:
        forti = ver_m & (M[:, 6] < 0.6)
        print("DOPO, verifica solo corrispondenze SICURE (rapporto SIFT < 0,6):")
        ris["sicure"] = valuta(a1[forti], b1[forti], "verifica sicure dopo")
        print("PRIMA, stesse corrispondenze sicure:")
        valuta(a0[forti], b0[forti], "verifica sicure prima")
    print("DOPO, sulle coppie del fit:")
    valuta(a1[fit_m], b1[fit_m], "fit dopo")
    dl = (a1[:, 0] - b1[:, 0])
    lon = d0 < args.lontano_px
    for nome, m in (("fit", fit_m), ("verifica", ver_m)):
        mm = m & lon
        if mm.sum():
            print(f"disparita' dei punti lontani ({nome}): prima mediana {np.median(d0[mm]):+.3f} px  dopo {np.median(dl[mm]):+.3f} px (n {mm.sum()})")
    out = dict(q_rotvec_rad=q.tolist(), q_gradi=np.degrees(q).tolist(), verifica=ris,
               yaw_usato=not args.senza_yaw)
    if args.out:
        Q = cv2.Rodrigues(q.reshape(3, 1))[0]
        n = dict(c)
        n["R"] = (Q @ R).tolist()
        n["T"] = (Q @ T).ravel().tolist()
        n["baseline_mm"] = float(np.linalg.norm(Q @ T) * 1000)
        n["version"] = "20261207_rimontaggio"
        n["timestamp"] = __import__("datetime").datetime.now().isoformat(timespec="seconds")
        n["epoca_rimontaggio"] = dict(q_rotvec_rad=q.tolist(), q_gradi=np.degrees(q).tolist(),
                                      base="calib_logger02.20261206.json (lente e T da tabellone 06/12, R ruotata di Q sulla camera B)",
                                      fit_su="coppie pari del giro 20261207_152309/152311, SIFT naturale (dy) + punti lontani (yaw)",
                                      verifica="coppie dispari", risultato_verifica=ris)
        json.dump(n, open(args.out, "w"), indent=1)
        print("scritto", args.out)
    return out


def dy_su(args):
    """dy di corrispondenze estratte GIA' con la calibrazione da giudicare (estrai --calib <quella>): nessun fit."""
    P = pickle.load(open(args.matches, "rb"))
    M = P["M"]
    a = M[:, [2, 3]]; b = M[:, [4, 5]]
    out = valuta(a, b, "dy " + P.get("calib", "?"))
    if M.shape[1] > 6:
        out["sicure"] = valuta(a[M[:, 6] < 0.6], b[M[:, 6] < 0.6], "dy sicure")
    pm = [np.median((M[M[:, 1] == k, 3] - M[M[:, 1] == k, 5])) for k in np.unique(M[:, 1]) if (M[:, 1] == k).sum() >= 50]
    print(f"mediana dy per coppia ({len(pm)} coppie): p95 |.| {np.percentile(np.abs(pm), 95):.2f}  max {np.max(np.abs(pm)):.2f}")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("estrai"); e.add_argument("--dir", required=True); e.add_argument("--out", required=True)
    e.add_argument("--passo", type=int, default=30)
    e.add_argument("--calib", default=os.path.join(QUI, "..", "logger", "depth", "calib_logger02.20261206.json"))
    f = sp.add_parser("fit"); f.add_argument("--matches", required=True); f.add_argument("--calib", required=True)
    f.add_argument("--out", default=""); f.add_argument("--senza-yaw", action="store_true")
    f.add_argument("--lontano-px", type=float, default=3.0); f.add_argument("--peso-yaw", type=float, default=0.3)
    g = sp.add_parser("dy"); g.add_argument("--matches", required=True)
    a = ap.parse_args()
    {"estrai": estrai, "fit": fit, "dy": dy_su}[a.cmd](a)


if __name__ == "__main__":
    main()
