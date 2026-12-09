#!/usr/bin/env python3
"""correzione_in_corsa_001.py — asmile-calib 09/12: montaggio di #001 stimato dal giro (pitch/roll della rotazione relativa R), lente e
yaw/baseline INVARIATI (metodo 08/12: solo cio' che il dy vede). Fit su una sessione, verifica su sessioni/fotogrammi MAI usati nel fit.
Abbinamento per ORARIO DI SCATTO (frames_*.csv), non per indice: off = scarto di fotogrammi (di solito 1 nei giri 03-07/12).
Uso: correzione_in_corsa_001.py --fit session_A [--verifica session_B ...] --calib <json> [--scrivi <json candidato>]"""
import argparse, json, os, sys
import numpy as np, cv2
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); sys.path.insert(0, os.path.join(D, ".."))
import dy_giro_001 as G
from stereo_common import Calib

def off_sessione(sess):
    L, R = [np.array([int(l.split(",")[2]) for l in open(f"{G.LOG}/{sess}/frames_{c}.csv").read().split("\n")[1:] if l.strip()], np.int64) for c in ("left", "right")]
    j = np.clip(np.searchsorted(R, L), 1, len(R) - 1); c = np.where(np.abs(R[j] - L) < np.abs(R[j - 1] - L), j, j - 1)
    o = c - np.arange(len(L)); u, n = np.unique(o, return_counts=True)
    return int(u[np.argmax(n)]), float(n.max() / len(L))

def misura(sess, cal, passo=60, salta=60, off=None):
    off = off_sessione(sess)[0] if off is None else off
    R = cal.rectify(); X, Y, DY, DX, F = [], [], [], [], []
    for i, r in G.coppie(sess, R, passo, salta, off):
        if r is None: continue
        p, dx, dy = r; k = np.abs(dy - np.median(dy)) < 3
        X += list(p[k, 0]); Y += list(p[k, 1]); DY += list(dy[k]); DX += list(dx[k]); F += [i] * int(k.sum())
    return [np.array(v) for v in (X, Y, DY, DX, F)]

def stat(X, Y, DY, F=None):
    A = np.c_[np.ones(len(X)), X - 640, Y - 400]; c = np.linalg.lstsq(A, DY, rcond=None)[0]
    z = {}
    for r_ in range(3):
        for c_ in range(3):
            k = (np.minimum(X // 427, 2) == c_) & (np.minimum(Y // 267, 2) == r_)
            z[f"r{r_}c{c_}"] = round(float(np.median(DY[k])), 2) if k.sum() > 15 else None
    zv = [abs(v) for v in z.values() if v is not None]
    pf = [float(np.median(DY[F == f])) for f in np.unique(F)] if F is not None else []
    return dict(n=int(len(X)), mediana=round(float(np.median(DY)), 3), p95_abs=round(float(np.percentile(np.abs(DY), 95)), 2),
                p95_abs_da_mediana=round(float(np.percentile(np.abs(DY - np.median(DY)), 95)), 2),
                a_px=round(float(c[0]), 3), bx_mpx=round(float(c[1]) * 1e3, 3), cy_mpx=round(float(c[2]) * 1e3, 3),
                zone=z, zona_peggiore_px=round(max(zv), 2) if zv else None,
                per_fotogramma=[round(min(pf), 2), round(max(pf), 2)] if pf else None)

def ruota(cal, dp_rad, dr_rad):
    """candidato: R' = E(dp,dr) @ R (rotazione piccola intorno a x = pitch, a z = roll, nel sistema della camera)."""
    E = cv2.Rodrigues(np.array([dp_rad, 0.0, dr_rad]))[0]
    return Calib(cal.K1, cal.d1, cal.K2, cal.d2, E @ cal.R, cal.T, size=cal.size, baseline_mm=cal.baseline_mm)

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--fit", required=True); ap.add_argument("--verifica", nargs="*", default=[])
    ap.add_argument("--calib", required=True); ap.add_argument("--scrivi"); ap.add_argument("--passo", type=int, default=60)
    a = ap.parse_args(); cal = Calib.load(a.calib); out = {}
    X, Y, DY, DX, F = misura(a.fit, cal, a.passo); s0 = stat(X, Y, DY, F); print("FIT prima", s0)
    # Jacobiano numerico: sonda +0,05 gradi su pitch e roll, stesse coppie
    e = np.radians(0.05); J = np.zeros((2, 2))
    for k, (dp, dr) in enumerate(((e, 0), (0, e))):
        s = stat(*misura(a.fit, ruota(cal, dp, dr), a.passo)[:3]); J[:, k] = [s["a_px"] - s0["a_px"], s["bx_mpx"] - s0["bx_mpx"]]
    print("Jacobiano (righe a,bx; colonne pitch,roll per +0,05 gradi):", J.round(3).tolist())
    x = np.linalg.solve(J, -np.array([s0["a_px"], s0["bx_mpx"]])) * e          # radianti
    cand = ruota(cal, *x); print("correzione: pitch %.4f gradi, roll %.4f gradi" % tuple(np.degrees(x)))
    out["correzione_gradi"] = dict(pitch=round(float(np.degrees(x[0])), 4), roll=round(float(np.degrees(x[1])), 4))
    out["fit"] = dict(sessione=a.fit, prima=s0, dopo=stat(*misura(a.fit, cand, a.passo)[:3]))
    for v in a.verifica:
        o = off_sessione(v)[0]
        out[v] = dict(off=o, prima=stat(*misura(v, cal, a.passo)[:3]), dopo=stat(*misura(v, cand, a.passo)[:3]))
        print(v, "PRIMA", {k: out[v]["prima"][k] for k in ("mediana", "p95_abs", "zona_peggiore_px")}, "DOPO", {k: out[v]["dopo"][k] for k in ("mediana", "p95_abs", "zona_peggiore_px")})
    if a.scrivi:
        c = json.load(open(a.calib)); c["R"] = cand.R.tolist()
        c["_candidato"] = dict(data="2026-12-09", da=os.path.basename(a.calib), correzione_gradi=out["correzione_gradi"], fit=a.fit,
                               nota="solo pitch/roll di R dal giro; lente, yaw, T invariati; NON sul Pi; verifica su sessioni mai usate nel fit")
        json.dump(c, open(a.scrivi, "w"), indent=1)
    print(json.dumps(out)[:300]); json.dump(out, open((a.scrivi or "/dev/null") + ".report.json" if a.scrivi else "/dev/null", "w"), indent=1, default=str)

if __name__ == "__main__": main()
