#!/usr/bin/env python3
"""flusso_radiale.py — 09/12: test "stesso istante?" su UNA coppia rettificata, senza fotogrammi vicini.
In avanti, se le due immagini sono di istanti diversi, ogni punto si sposta in verticale di (y-cy)*dz/z, e 1/z e' proporzionale
alla disparita' dx: dy = a + b*x + c*y + g*(y-cy)*dx. Una calib storta da' a, b, c ma NON g. g diverso da zero = istanti diversi.
Restituisce g (x1000) e il suo t (g/errore). Funzioni usate da dy_dataset e da calibra_flusso (taratura sul video sfasato).
Uso: flusso_radiale.py calibra <sessione_sfasata> | dataset <cartella_ds> <uscita.json> [--max-sessione N]"""
import argparse, json, os, sys
from collections import defaultdict
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.normpath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training")); sys.path.insert(0, os.path.join(ASM, "logger", "depth"))

X0, Y0, CW, CH = 64, 152, 1152, 648


def g_coppia(A, B, sift, bf, cy=144.0):
    """A = riferimento ('right' m1), B = altra ('left' m2), stesse dimensioni. -> (g*1000, t, n) o (None, None, n)."""
    k1, d1 = sift.detectAndCompute(A, None); k2, d2 = sift.detectAndCompute(B, None)
    if d1 is None or d2 is None or len(k1) < 30 or len(k2) < 30:
        return None, None, 0
    m = [x for x, y in bf.knnMatch(d1, d2, k=2) if x.distance < 0.75 * y.distance]
    if len(m) < 30:
        return None, None, len(m)
    p1 = np.float64([k1[x.queryIdx].pt for x in m]); p2 = np.float64([k2[x.trainIdx].pt for x in m])
    dx, dy = p1[:, 0] - p2[:, 0], p1[:, 1] - p2[:, 1]
    ok = (np.abs(dy) < 25) & (dx > 0.5) & (dx < 120)
    if ok.sum() < 30:
        return None, None, int(ok.sum())
    x, y, dx, dy = p1[ok, 0], p1[ok, 1], dx[ok], dy[ok]
    X = np.c_[np.ones_like(x), x - A.shape[1] / 2, y - cy, (y - cy) * dx]
    for _ in range(2):                                  # due giri robusti: via i residui > 3 sigma (falsi abbinamenti)
        c, *_ = np.linalg.lstsq(X, dy, rcond=None); r = dy - X @ c; s = 1.4826 * np.median(np.abs(r)) + 1e-6
        k = np.abs(r) < 3 * s; X, dy = X[k], dy[k]
        if len(dy) < 30:
            return None, None, len(dy)
    c, *_ = np.linalg.lstsq(X, dy, rcond=None); r = dy - X @ c
    s2 = float(r @ r) / max(1, len(dy) - 4); cov = s2 * np.linalg.inv(X.T @ X)
    return float(c[3] * 1000), float(c[3] / np.sqrt(cov[3, 3])), int(len(dy))


def calibra(sess, passo=30):
    """sul video sfasato: g per coppie per ORARIO e per INDICE, stessi fotogrammi, ritaglio 512x288 come i dataset."""
    import coppie_stereo as CS
    from stereo_common import Calib
    sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
    from montaggio import epoca_sessione
    ep = epoca_sessione(CS.cartella_sessione(sess)); R = Calib.load(ep["calib"]).rectify()
    m = CS.mappa_destro(sess)
    sift = cv2.SIFT_create(1500); bf = cv2.BFMatcher(cv2.NORM_L2)
    vl, vr = CS.video_sessione(sess)
    pR, pL = CS._ffmpeg(vr), CS._ffmpeg(vl)
    WH = CS.W * CS.H; L = []; out = []
    i = -1
    crop = lambda g, a: cv2.resize(cv2.remap(g, R[a + "x"], R[a + "y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW], (512, 288), interpolation=cv2.INTER_AREA)
    while True:
        br = pR.stdout.read(WH); bl = pL.stdout.read(WH)
        if len(br) < WH or len(bl) < WH:
            break
        i += 1; L.append(bl); L = L[-4:]
        if i < 60 or i % passo or m[i] < 0 or m[i] == i:
            continue
        gR = np.frombuffer(br, np.uint8).reshape(CS.H, CS.W)
        j = int(m[i]); gO = np.frombuffer(L[-1 - (i - j)], np.uint8).reshape(CS.H, CS.W) if 0 <= i - j < len(L) else None
        gI = np.frombuffer(bl, np.uint8).reshape(CS.H, CS.W)
        if gO is None:
            continue
        A = crop(gR, "m1")
        go, to, _ = g_coppia(A, crop(gO, "m2"), sift, bf); gi, ti, _ = g_coppia(A, crop(gI, "m2"), sift, bf)
        out.append(dict(i=i, orario=(go, to), indice=(gi, ti)))
        print(i, "orario g=%s t=%s | indice g=%s t=%s" % (go and round(go, 3), to and round(to, 1), gi and round(gi, 3), ti and round(ti, 1)), flush=True)
    pR.kill(); pL.kill()
    return out


def dataset(ds, uscita, max_sessione):
    sift = cv2.SIFT_create(1500); bf = cv2.BFMatcher(cv2.NORM_L2)
    per = defaultdict(list)
    for l in open(os.path.join(ds, "indice.jsonl")):
        r = json.loads(l); per[r["sessione"]].append(r)
    out = {}
    for s, rows in sorted(per.items()):
        rows = rows[:: max(1, len(rows) // max_sessione)]; v = []
        for r in rows:
            A = cv2.imread(os.path.join(ds, "img", r["file"]), 0); B = cv2.imread(os.path.join(ds, "imgB", r["file"]), 0)
            if A is None or B is None:
                continue
            g, t, n = g_coppia(A, B, sift, bf)
            v.append(dict(file=r["file"], g=None if g is None else round(g, 4), t=None if t is None else round(t, 2), n=n))
        tt = np.array([x["t"] for x in v if x["t"] is not None])
        out[s] = dict(n=len(v), misurate=int(len(tt)), t_mediana=round(float(np.median(tt)), 2) if len(tt) else None,
                      quota_t_sopra_4=round(float(np.mean(np.abs(tt) > 4)), 3) if len(tt) else None, righe=v)
        print(s, {k: x for k, x in out[s].items() if k != "righe"}, flush=True)
    json.dump(out, open(uscita, "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("modo"); ap.add_argument("a"); ap.add_argument("b", nargs="?")
    ap.add_argument("--max-sessione", type=int, default=80); ap.add_argument("--passo", type=int, default=30)
    a = ap.parse_args()
    cv2.setNumThreads(2)
    if a.modo == "calibra":
        o = calibra(a.a, a.passo)
        if a.b:
            json.dump(o, open(a.b, "w"), indent=1)
    else:
        dataset(a.a, a.b, a.max_sessione)
