#!/usr/bin/env python3
"""diagnosi_prova_correzione.py — logger02: quanto scende il dy (scarto verticale A-B) con una correzione SOFTWARE di rotazione
(pitch+roll della B), provata su punti MAI usati nel fit. Quattro modi, stessi dati (npz di diagnosi_estrai.py):
  base         nessuna correzione (la calibrazione di partenza)
  sessione     pitch+roll fittati su meta' delle coppie (pari), giudicati sull'altra meta' (dispari)
  in_corsa     causale: per ogni coppia la correzione e' la mediana delle stime delle coppie dei 60 s PRIMA (>=5), mai la coppia stessa
  per_coppia   fit su meta' a caso delle corrispondenze della coppia, giudicato sull'altra meta' (limite alto, serve a sapere il fondo di rumore)
Metriche sulle coppie di verifica: |mediana dy| per coppia (p50/p95/max), zone 6x4 su tutta l'immagine (angoli compresi):
massimo della mediana di zona; e la dispersione delle singole corrispondenze (rumore di misura, non della calibrazione).
Uso: python3 logger02/diagnosi_prova_correzione.py <npz>...  [--json out.json]"""
import sys, json, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagnosi_analisi import fit, disegno

def carica(fn):
    z = np.load(fn); n = z["n"]; off = np.r_[0, np.cumsum(n)]
    return dict(z=z, off=off, f=float(z["f"]), cx=float(z["cx"]), cy=float(z["cy"]), t=z["t"], g=z["g"],
                M=[z["m"][off[i]:off[i + 1]] for i in range(len(n))])

def applica(m, p, cols, f, cx, cy):
    x, y, dy, d, X = disegno(m, f, cx, cy)
    return dy - X[:, list(cols)] @ p

def zone(ms, rs, nx=6, ny=4, W=1280, H=800):
    M = np.full((ny, nx), np.nan)
    m = np.vstack(ms); r = np.concatenate(rs)
    for j in range(ny):
        for i in range(nx):
            k = (m[:, 0] // (W / nx) == i) & (m[:, 1] // (H / ny) == j)
            if k.sum() >= 50: M[j, i] = np.median(r[k])
    return M

def metriche(ms, rs):
    med = np.array([np.median(r) for r in rs]); a = np.abs(np.concatenate(rs)); Z = zone(ms, rs)
    return dict(n_coppie=len(rs), coppia_abs_p50=float(np.percentile(np.abs(med), 50)), coppia_abs_p95=float(np.percentile(np.abs(med), 95)),
                coppia_abs_max=float(np.abs(med).max()), zona_max=float(np.nanmax(np.abs(Z))), zone_valide=int((~np.isnan(Z)).sum()),
                corr_p50=float(np.percentile(a, 50)), corr_p90=float(np.percentile(a, 90)), corr_p95=float(np.percentile(a, 95)), Z=Z)

def prova(D, cols=(0, 2), seme=0):
    rng = np.random.default_rng(seme)
    f, cx, cy, t, M = D["f"], D["cx"], D["cy"], D["t"], D["M"]
    idx = np.arange(len(M)); pari, disp = idx[idx % 2 == 0], idx[idx % 2 == 1]
    out = {}
    # base: tutte le coppie dispari (stesse del test)
    out["base"] = metriche([M[i] for i in disp], [M[i][:, 2].astype(float) for i in disp])
    # sessione: fit su pari, test su dispari
    mp = np.vstack([M[i] for i in pari]); p, _, _ = fit(mp, f, cx, cy, cols=cols)
    out["sessione"] = metriche([M[i] for i in disp], [applica(M[i], p, cols, f, cx, cy) for i in disp]); out["sessione"]["p"] = p.tolist()
    # in corsa causale (stime per coppia, finestra 60 s precedenti, su TUTTE le coppie; si giudica sulle dispari)
    P = np.array([fit(M[i], f, cx, cy, cols=cols)[0] for i in idx])
    ph = []
    for i in idx:
        k = np.where((t < t[i]) & (t >= t[i] - 60))[0]
        ph.append(np.median(P[k], 0) if len(k) >= 5 else np.full(len(cols), np.nan))
    ph = np.array(ph); ok = [i for i in disp if not np.isnan(ph[i, 0])]
    if ok:
        out["in_corsa"] = metriche([M[i] for i in ok], [applica(M[i], ph[i], cols, f, cx, cy) for i in ok])
    # per coppia: meta' a caso
    ms, rs = [], []
    for i in disp:
        m = M[i]; s = rng.random(len(m)) < 0.5
        if s.sum() < 40 or (~s).sum() < 40: continue
        pp, _, _ = fit(m[s], f, cx, cy, cols=cols); ms.append(m[~s]); rs.append(applica(m[~s], pp, cols, f, cx, cy))
    out["per_coppia"] = metriche(ms, rs)
    return out

if __name__ == "__main__":
    risultati = {}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    for fn in args:
        s = os.path.basename(fn)[:-4]; D = carica(fn)
        r = prova(D); risultati[s] = {k: {kk: vv for kk, vv in v.items() if kk != "Z"} for k, v in r.items()}
        print(s, f"({len(D['M'])} coppie)")
        for k, v in r.items():
            print(f"  {k:10s} coppie {v['n_coppie']:3d} | |mediana dy| per coppia p50 {v['coppia_abs_p50']:.2f} p95 {v['coppia_abs_p95']:.2f} max {v['coppia_abs_max']:.2f} | zone(6x4) max|med| {v['zona_max']:.2f} ({v['zone_valide']}/24) | singole corrisp. |dy| p50 {v['corr_p50']:.2f} p90 {v['corr_p90']:.2f} p95 {v['corr_p95']:.2f}")
    if "--json" in sys.argv:
        json.dump(risultati, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
