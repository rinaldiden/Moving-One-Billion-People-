#!/usr/bin/env python3
"""prova_muri.py — 22/12: filtro_muri su fotogrammi visti a occhio PRIMA di usarlo (giusti e sbagliati). Scrive occhio/muri_*.jpg
(rif | etichetta senza filtro | con filtro). Criterio: tolti i pezzi alla base dei muri nei vicoli, tenuti i cordoli veri."""
import bisect, fcntl, json, os, sys
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import etichetta_d071 as E
P1, G, S = E.P1, E.G, E.S
CASI = [("session_20261216_152540", [2370, 2640]), ("session_20261216_163753", [1395]), ("session_20261216_095007", [2625]),
        ("session_20261202_113802", [11460]), ("session_20261202_144304", [2475, 8670])]
U = S.Unita("asmile-001", P1.CALIB); lk = open(E.LOCK, "w"); fcntl.flock(lk, fcntl.LOCK_EX)
for sess, ii in CASI:
    sd = os.path.join(P1.LOGS, "asmile-001", sess); tR = E.tempi_video.tempi(os.path.join(sd, "frames_right.csv")); want = {}
    for i in ii:
        z = np.load(f"{P1.CACHE}{sess}/f{i:06d}.npz"); j = bisect.bisect_left(tR, int(z["t_ms"])); want[j] = i
    alt = {}
    for i, g in S.decodifica(E.E.video(sess, "left")):
        if i > max(ii): break
        if i in ii: alt[i] = cv2.remap(g, U.R["m2x"], U.R["m2y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]
    for j, g in S.decodifica(E.E.video(sess, "right")):
        if j > max(want): break
        if j not in want: continue
        i = want[j]; rif = cv2.remap(g, U.R["m1x"], U.R["m1y"], cv2.INTER_LINEAR)[P1.Y0:P1.Y0 + P1.CH, P1.X0:P1.X0 + P1.CW]
        z = dict(np.load(f"{P1.CACHE}{sess}/f{i:06d}.npz")); Dn = cv2.resize(z["disp"], (512, 288))
        Df, win = E.foundation_pieno(rif, alt[i]); zz = dict(z); zz["disp"] = Df; zz["classi"] = np.full_like(z["classi"], 255)
        cn = os.path.join(P1.SEG, sess, "cn_left", f"f{i:06d}.npz")
        if os.path.exists(cn): zz["m2f"] = P1.m2f_da(U, np.load(cn, allow_pickle=True)["lab"], np.where(Df > 0, Df, Dn))
        lab, _ = G.etichetta(zz, zmax=12.0); lab = lab.copy(); lab[~win] = 255; l2, nt = E.filtro_muri(lab.copy(), zz)
        b = cv2.cvtColor(z["rif"], cv2.COLOR_GRAY2BGR); ims = [b]
        for L in (lab, l2):
            a = b.copy(); a[L == 1] = (0, 220, 0); a[L == 255] = (0.6 * a[L == 255] + 0.4 * np.array([0, 220, 220])).astype(np.uint8); ims.append(a)
        cv2.imwrite(f"{E.D71}occhio/muri_{sess[8:]}_{i}.jpg", np.concatenate(ims, 1)); print(sess, i, "tolti", nt, int((lab == 1).sum()), "->", int((l2 == 1).sum()), flush=True)
