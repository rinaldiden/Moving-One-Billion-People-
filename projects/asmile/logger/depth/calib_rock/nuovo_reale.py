#!/usr/bin/env python3
"""
nuovo_reale.py - PROVA SUL GIRO VERO di logger02 (07/12): solo MISURA + spostamento iniettato sulle immagini vere. Nessun logger toccato.

Parte dalla calib verde di logger02 (file NON modificato) e, sui fotogrammi veri A (sinistra) / B (destra), usa lo STESSO stimatore epipolare
del set nuovo (nuovo_online.stima_epipolare con soli pitch/roll/ty/tz liberi); il dy DOPO si misura sempre su fotogrammi non usati nella stima (coppie dispari):
  - misura: rotazione residua L-R sul giro vero (la calib verde sul rimontato ha +2,8 px = 0,13 gradi non risolti);
  - iniezione: la camera B viene RIPROIETTATA con una rotazione esatta (raggio -> rotazione -> proiezione con la lente della calib, remap)
    di 0,1 / 0,3 / 0,5 gradi su pitch, roll, yaw; lo stimatore deve ritrovare l'iniezione (pitch/roll) senza conoscerla.
  - il yaw NON e' visibile al dy (nessun ds della ruota sul giro vero: ruota BLE non connessa il 07/12): dichiarato, NON VERIFICATO sul reale.
Uso: python nuovo_reale.py --frames <dir con NNNNNN_A.npy / _B.npy> --out nuovo_reale_logger02_20261208.json
"""
import argparse
import glob
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from stereo_common import Calib  # noqa: E402
import nuovo_online as NO  # noqa: E402
import nuovo_acquisisci as NA  # noqa: E402

CALIB = os.path.join(os.path.dirname(HERE), "calib_logger02.20261206.json")      # SOLO LETTURA
W, H = 1280, 800


def rot_maps(K, D, R):
    """Mappe cv2.remap che producono l'immagine della camera DOPO una rotazione R (raggio' = R raggio): per ogni pixel di uscita si prende il pixel
    d'ingresso del raggio R^T r; distorsione con la lente della calib. Esatto (nessuna omografia)."""
    u, v = np.meshgrid(np.arange(W, dtype=np.float64), np.arange(H, dtype=np.float64))
    pts = np.stack([u.ravel(), v.ravel()], 1).reshape(-1, 1, 2)
    xy = NO.gate._undist(pts.reshape(-1, 2), K, D, np.eye(3), np.eye(3))      # compatibile cv2 4.13 (undistortPointsIter) e 5.0
    r = np.c_[xy, np.ones(len(xy))] @ R           # R^T r (riga): raggio d'ingresso
    p = cv2.projectPoints(r.reshape(-1, 1, 3), np.zeros(3), np.zeros(3), K, D)[0].reshape(-1, 2)
    return p[:, 0].reshape(H, W).astype(np.float32), p[:, 1].reshape(H, W).astype(np.float32)


def segmento(frA, frB, pairs):
    """Segmento 'solo coppie' per lo stimatore epipolare: (t0 = coppia i, t1 = coppia j)."""
    sift = cv2.SIFT_create(nfeatures=3000, contrastThreshold=0.015)
    m = np.zeros((H, W), np.uint8)
    m[14:-14, 14:-14] = 255
    def feat(img):
        k, d = sift.detectAndCompute(img, m)
        return np.array([x.pt for x in k], np.float32).reshape(-1, 2), np.clip(np.round(d), 0, 255).astype(np.uint8)
    F = {}
    segs = []
    for (i, j) in pairs:
        for n in (i, j):
            if n not in F:
                F[n] = (feat(frA[n]), feat(frB[n]))
        (kA0, dA0), (kB0, dB0) = F[i]
        (kA1, dA1), (kB1, dB1) = F[j]
        segs.append(dict(ds=0.0, ds_true=0.0, kp=[kA0, kB0, kA1, kB1], de=[dA0, dB0, dA1, dB1]))
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--npairs", type=int, default=24)
    a = ap.parse_args()
    cal = Calib.load(CALIB)
    A = sorted(glob.glob(os.path.join(a.frames, "*_A.npy")))
    pick = A[::max(1, len(A) // a.npairs)][:a.npairs]
    frA = {k: np.load(f) for k, f in enumerate(pick)}
    frB = {k: np.load(f.replace("_A", "_B")) for k, f in enumerate(pick)}
    pairs = [(k, k + 1) for k in range(0, len(pick) - 1, 2)]
    out = dict(coppie_fotogrammi=len(pick), segmenti=len(pairs), calib="calib_logger02.20261206.json (solo lettura)", casi=[])
    liberi = ["wx", "wz", "ty", "tz"]

    def misura(frB_):
        """Stima sui segmenti di ADDESTRAMENTO (coppie pari) e misura il dy sui segmenti TENUTI FUORI (coppie dispari, fotogrammi mai usati nella stima)."""
        segs = segmento(frA, frB_, pairs)
        tr, te = segs[0::2], segs[1::2]
        rt = NO.Rett(cal)
        rs = [NO.rett_seg(rt, s, catene=False) for s in tr]
        th, n = NO.stima_epipolare(cal, rt, rs, tr, liberi)
        cand = NO.cand_da_theta(cal, th)
        v0 = NO.verifica_zone(cal, te, 0.712)
        v1 = NO.verifica_zone(cand, te, 0.712)
        return dict(wx_deg=float(np.degrees(th["wx"])), wz_deg=float(np.degrees(th["wz"])), ty=float(th["ty"]), tz=float(th["tz"]), n_punti=n,
                    segmenti_addestramento=len(tr), segmenti_tenuti_fuori=len(te),
                    dy_zona_prima_tenuti_fuori=[None if len(x) < 40 else round(NO.robusto_dy(x), 2) for x in v0["dy"]],
                    dy_zona_dopo_tenuti_fuori=[None if len(x) < 40 else round(NO.robusto_dy(x), 2) for x in v1["dy"]],
                    dy_p95_semplice_dopo=[None if len(x) < 40 else round(float(np.percentile(np.abs(x), 95)), 2) for x in v1["dy"]],
                    dy_p95_semplice_prima=[None if len(x) < 40 else round(float(np.percentile(np.abs(x), 95)), 2) for x in v0["dy"]],
                    n_coppie_per_zona=[int(len(x)) for x in v1["dy"]])

    r0 = misura(frB)
    out["senza_iniezione"] = r0
    print("p95 semplice |dy| (stessa definizione del critico) prima", r0["dy_p95_semplice_prima"], "dopo", r0["dy_p95_semplice_dopo"], flush=True)
    print("calib verde sul giro vero:", {k: v for k, v in r0.items() if k in ("wx_deg", "wz_deg", "n_punti")}, "dy prima", r0["dy_zona_prima_tenuti_fuori"], "dopo (fotogrammi MAI usati)", r0["dy_zona_dopo_tenuti_fuori"], flush=True)
    casi = [("pitch +0.1", (0.1, 0, 0)), ("pitch +0.3", (0.3, 0, 0)), ("pitch -0.5", (-0.5, 0, 0)), ("roll +0.1", (0, 0, 0.1)), ("roll -0.3", (0, 0, -0.3)),
            ("roll +0.5", (0, 0, 0.5)), ("yaw +0.3", (0, 0.3, 0)), ("insieme +0.3/-0.3/+0.3", (0.3, -0.3, 0.3))]
    for nome, rot in casi:
        R = cv2.Rodrigues(np.radians(np.asarray(rot, float)).reshape(3, 1))[0]
        mx, my = rot_maps(cal.K2, cal.d2, R)
        frBr = {k: cv2.remap(frB[k], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for k in frB}
        r = misura(frBr)
        r.update(nome=nome, iniettata_deg=rot, delta_wx_deg=r["wx_deg"] - r0["wx_deg"], delta_wz_deg=r["wz_deg"] - r0["wz_deg"])
        out["casi"].append(r)
        print(nome, "delta wx %.3f wz %.3f" % (r["delta_wx_deg"], r["delta_wz_deg"]), "dy dopo(tenuti fuori)", r["dy_zona_dopo_tenuti_fuori"], flush=True)
        json.dump(out, open(a.out, "w"), indent=1, default=float)
    json.dump(out, open(a.out, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
