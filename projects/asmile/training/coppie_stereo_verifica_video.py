#!/usr/bin/env python3
"""coppie_stereo_verifica_video.py — controllo SUI VIDEO dell'abbinamento di coppie_stereo.py (09/12).

Per fotogrammi campionati: rettifica con la calib di #001, SIFT fra il sinistro k e il destro k+o per o in -2..+2,
e misura lo scarto verticale |dy| (p90) dei punti abbinati. La coppia vera (stesso istante) ha |dy| piccolo;
un istante diverso in movimento lo allarga. Confronta l'offset migliore sul video con quello dato dagli orari del CSV.
Solo lettura. Uso: python training/coppie_stereo_verifica_video.py <sessione> [--passo 150] [--calib json] [--out json]
"""
import argparse, json, os, sys
from collections import deque
import numpy as np, cv2
D = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, "..", "logger", "depth"))
import coppie_stereo as CS
from stereo_common import Calib

CAL = os.path.join(D, "..", "logger", "depth", "calib_asmile-001.json")


def dy_p90(a, b, sift, bf):
    k1, d1 = sift.detectAndCompute(a, None); k2, d2 = sift.detectAndCompute(b, None)
    if d1 is None or d2 is None or len(k1) < 40 or len(k2) < 40:
        return None, 0
    m = [x for x, y in bf.knnMatch(d1, d2, k=2) if x.distance < 0.75 * y.distance]
    if len(m) < 30:
        return None, 0
    p1 = np.float32([k1[x.queryIdx].pt for x in m]); p2 = np.float32([k2[x.trainIdx].pt for x in m])
    dx, dy = p1[:, 0] - p2[:, 0], p1[:, 1] - p2[:, 1]
    ok = (np.abs(dy) < 30) & (dx > -2) & (dx < 200)
    if ok.sum() < 30:
        return None, int(ok.sum())
    return float(np.percentile(np.abs(dy[ok] - np.median(dy[ok])), 90)), int(ok.sum())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sess"); ap.add_argument("--passo", type=int, default=150)
    ap.add_argument("--calib", default=CAL); ap.add_argument("--salta", type=int, default=60); ap.add_argument("--out")
    a = ap.parse_args()
    R = Calib.load(a.calib).rectify(); c = CS.Coppie(a.sess)
    vl, vr = CS.video_sessione(a.sess)
    pl, pr = CS._ffmpeg(vl), CS._ffmpeg(vr)
    sift = cv2.SIFT_create(2000); bf = cv2.BFMatcher(cv2.NORM_L2)
    buf = deque(maxlen=6)                     # destri k-2..k+3
    jr = -1; righe = []; WH = CS.W * CS.H
    def leggi_r():
        nonlocal jr
        b = pr.stdout.read(WH)
        if len(b) < WH: return False
        jr += 1; buf.append((jr, b)); return True
    for _ in range(3): leggi_r()
    k = -1
    while True:
        bl = pl.stdout.read(WH)
        if len(bl) < WH: break
        k += 1
        while jr < k + 2:
            if not leggi_r(): break
        if k < a.salta or k % a.passo: continue
        L = cv2.remap(np.frombuffer(bl, np.uint8).reshape(CS.H, CS.W), R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        rr = dict(buf); res = {}
        for o in (-2, -1, 0, 1, 2):
            if k + o not in rr: continue
            Rr = cv2.remap(np.frombuffer(rr[k + o], np.uint8).reshape(CS.H, CS.W), R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            res[o] = dy_p90(Rr, L, sift, bf)
        val = {o: v for o, (v, n) in res.items() if v is not None}
        if len(val) < 3: continue
        best = min(val, key=val.get); s = sorted(val.values())
        csv_off = int(c.jR[k] - k) if k < len(c.jR) and c.jR[k] >= 0 else None
        righe.append(dict(k=k, csv=csv_off, video=best, chiaro=bool(s[1] > 1.5 * s[0] + 0.3),
                          dy={str(o): round(v, 2) for o, v in val.items()}))
    pl.kill(); pr.kill()
    ch = [r for r in righe if r["chiaro"]]
    acc = sum(1 for r in ch if r["csv"] == r["video"])
    out = dict(sessione=os.path.basename(c.sessione), campioni=len(righe), chiari=len(ch), csv_uguale_video=acc,
               off_video={str(o): sum(1 for r in ch if r["video"] == o) for o in (-2, -1, 0, 1, 2)},
               off_csv={str(o): sum(1 for r in ch if r["csv"] == o) for o in (-2, -1, 0, 1, 2)}, righe=righe)
    print(json.dumps({x: y for x, y in out.items() if x != "righe"}))
    if a.out: json.dump(out, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
