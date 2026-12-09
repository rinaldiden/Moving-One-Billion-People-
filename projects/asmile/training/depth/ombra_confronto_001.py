#!/usr/bin/env python3
"""ombra_confronto_001.py — regola d'ombra (dichiarata PRIMA, decisione asmile-depth 2026-11-25) vs le 30 frenate di Daniele.
Regola: ostacolo persistente nel corridoio (>=3 campioni su 4 a 5 Hz, Z entro +-20%), v>1 m/s: FRENA se TTC=Z/v<TTC_S oppure Z<1.0+v^2/(2*2.0).
Uso: ombra_confronto_001.py run.json out.json [--ttc 3.0]"""
import sys, json, csv, os, argparse
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ap = argparse.ArgumentParser(); ap.add_argument("run"); ap.add_argument("out"); ap.add_argument("--ttc", type=float, default=3.0); a = ap.parse_args()
run = json.load(open(a.run))["rows"]
o = list(csv.DictReader(open(os.path.join(ROOT, "agents/prove/freno_001_20261125/ombra_20261125_095036.csv"))))
T = np.array([float(x["t_wall"]) for x in o]); V = np.array([float(x["v"]) for x in o])
fr = list(csv.DictReader(open(os.path.join(ROOT, "agents/registro_frenate/001/frenate_001.csv"))))
tt = np.array([r["t_wall"] for r in run], float) if False else np.array([r["t_wall"] for r in run])
v = np.interp(tt, T, V)
S = np.concatenate([[0], np.cumsum(0.5 * (V[1:] + V[:-1]) * np.diff(T))]); Si = np.interp(tt, T, S)   # distanza percorsa (encoder)
n = len(run); Zp = np.full(n, np.nan); info = [None] * n; cieco = np.array([r["ground"] is None for r in run])
for i in range(n):
    best = None
    for o_ in run[i]["obs"]:
        z = o_["z"]; hit = [z]
        for j in range(max(0, i - 3), i):
            for p in run[j]["obs"]:
                zc_ = p["z"] - (Si[i] - Si[j])      # riporto lo Z del campione j al tempo i col moto della bici
                if abs(zc_ / z - 1) <= 0.2: hit.append(zc_); break
        if len(hit) >= 3 and (best is None or np.median(hit) < best[0]): best = (float(np.median(hit)), o_)
    if best: Zp[i] = best[0]; info[i] = best[1]
ttc = Zp / np.maximum(v, 0.1)
dmin = 1.0 + v ** 2 / (2 * 2.0)
frena = (v > 1.0) & np.isfinite(Zp) & ((ttc < a.ttc) | (Zp < dmin))
# episodi: run di FRENA, buchi <=2 campioni uniti
ep = []; i = 0
while i < n:
    if frena[i]:
        j = i
        while j + 1 < n and (frena[j + 1] or (j + 2 < n and frena[j + 2]) or (j + 3 < n and frena[j + 3] and frena[j + 2] is False and False)): j += 1
        ep.append((i, j)); i = j + 1
    else: i += 1
ep = [(s, e) for s, e in ep]
res = dict(ttc=a.ttc, n_samples=n, frac_cieco=float(cieco.mean()), frac_con_ostacolo=float(np.isfinite(Zp).mean()), frac_moto=float((v > 1).mean()), eventi=[], episodi=[])
D = [(float(r["t_wall"]), r) for r in fr]
for (s, e) in ep:
    ts, te = tt[s], tt[e]; k = s + int(np.argmin(Zp[s:e + 1]))
    daniele = [d for d, _ in D if ts - 1 <= d <= ts + 8]
    res["episodi"].append(dict(s=s, e=e, t0=float(ts), t1=float(te), frame=run[s]["frame"], v=float(v[s]), Z=float(Zp[s]), ttc=float(ttc[s]), falso=bool(v[s] > 1.5 and not daniele), x=info[s]["x"], wm=info[s]["wm"], frame_min=run[k]["frame"], Zmin=float(Zp[k])))
for d, r in D:
    i0 = int(np.argmin(np.abs(tt - d)))
    win = [x for x in res["episodi"] if x["t1"] >= d - 8 and x["t0"] <= d + 1]
    j = slice(max(0, i0 - 5), i0 + 3)
    zc = Zp[j]; zc_i = int(np.nanargmin(zc)) + max(0, i0 - 5) if np.isfinite(zc).any() else None
    ev = dict(t=d, frame=run[i0]["frame"], v0=float(r["v0_kmh"]), v1=float(r["v1_kmh"]), tipo=r["tipo"], dec=float(r["dec_media"]),
              Z_a_td=(float(Zp[i0]) if np.isfinite(Zp[i0]) else None), Zvicino=(float(zc[np.isfinite(zc)].min()) if np.isfinite(zc).any() else None),
              presa=bool(win), anticipo=(float(d - win[0]["t0"]) if win else None), anticipo_fine=(float(d - win[0]["t1"]) if win else None),
              ostacolo_nel_corridoio=bool(np.isfinite(zc).any()), cieco=float(cieco[j].mean()))
    if win: ev["ep_frame"] = win[0]["frame"]; ev["ep_Z"] = win[0]["Z"]
    res["eventi"].append(ev)
res["prese"] = sum(e["presa"] for e in res["eventi"]); res["mancate"] = len(res["eventi"]) - res["prese"]
res["falsi"] = sum(x["falso"] for x in res["episodi"]); res["episodi_n"] = len(res["episodi"])
json.dump(res, open(a.out, "w"), indent=1)
print(f"ttc {a.ttc}: episodi {len(ep)} prese {res['prese']}/30 mancate {res['mancate']} falsi {res['falsi']}  cieco {res['frac_cieco']:.2f}  con ostacolo {res['frac_con_ostacolo']:.2f} moto {res['frac_moto']:.2f}")
