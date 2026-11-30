#!/usr/bin/env python3
"""come_frena_001.py — maestro (30/11): come frena DAVVERO #001 col servo, dai log del limiter v3 (attivo_*.csv, 24-25/11).
Episodi = angolo comandato > 1 grado (buchi < 1 s uniti). Per episodio: v iniziale, angolo max, decel max (encoder),
ritardo comando->decel (cross-correlazione angolo/decel), decel media per fascia di angolo (angolo ritardato del lag).
Uso: come_frena_001.py <cartella limiter_v3> [--da YYYYMMDD]  -> stampa + JSON in agents/prove/freno_ostacoli_20261130/"""
import csv, glob, json, os, sys
import numpy as np

def carica(f):
    R = []
    for r in csv.DictReader(open(f)):
        try:
            R.append((float(r["t_wall"]), float(r["t"]), r["fonte"], float(r["v"] or 0), float(r["dec"] or 0),
                      float(r["angolo"] or 0), float(r["dec_imu"] or 0), r["emergenza"] == "True", r["livello"]))
        except ValueError:
            pass
    return R

def episodi(R):
    out, cur, last = [], None, None
    for i, r in enumerate(R):
        if r[5] > 1.0:
            if cur is None or r[1] - last > 1.0:
                if cur: out.append(cur)
                cur = [i, i]
            cur[1] = i; last = r[1]
    if cur: out.append(cur)
    return out

def main():
    d = sys.argv[1]; da = sys.argv[sys.argv.index("--da") + 1] if "--da" in sys.argv else "20261124"
    files = sorted(glob.glob(os.path.join(d, "attivo_*.csv")))
    eps, lagdata = [], []
    for f in files:
        R = carica(f)
        if len(R) < 200: continue
        import time
        giorno = time.strftime("%Y%m%d", time.localtime(R[0][0]))
        if giorno < da: continue
        t = np.array([r[1] for r in R]); v = np.array([r[3] for r in R]); dec = np.array([r[4] for r in R])
        ang = np.array([r[5] for r in R]); enc = np.array([r[2] == "ENC" for r in R])
        for a, b in episodi(R):
            i0 = max(0, a - 50); i1 = min(len(R) - 1, b + 100)        # 1 s prima, 2 s dopo
            if not enc[i0:i1].all() or b - a < 25: continue
            seg = slice(i0, i1)
            base = float(np.median(dec[max(0, a - 50):a])) if a > 5 else 0.0
            eps.append(dict(file=os.path.basename(f), giorno=giorno, t0=round(float(t[a]), 2), dur_s=round(float(t[b] - t[a]), 2),
                            v0_kmh=round(float(v[a]) * 3.6, 1), v_fine_kmh=round(float(v[min(b, len(v) - 1)]) * 3.6, 1),
                            ang_max=round(float(ang[a:b + 1].max()), 1), dec_max=round(float(dec[a:i1].max()), 2),
                            dec_base=round(base, 2), emergenza=bool(any(r[7] for r in R[a:b + 1]))))
            lagdata.append((t[seg], ang[seg], dec[seg] - base))
    # ritardo: massimizza la correlazione fra angolo(t-L) e eccesso di decel, su tutti gli episodi
    best = None
    for L in np.arange(0.0, 1.6, 0.05):
        xs, ys = [], []
        for tt, aa, dd in lagdata:
            xs.append(np.interp(tt - L, tt, aa)); ys.append(dd)
        x = np.concatenate(xs); y = np.concatenate(ys)
        c = float(np.corrcoef(x, y)[0, 1])
        if best is None or c > best[1]: best = (float(L), c)
    L = best[0]
    # decel per fascia di angolo (angolo ritardato di L), solo dove l'angolo e' stabile (|d ang/dt| < 5 gradi/s)
    fasce = [(0, 10), (10, 20), (20, 25), (25, 30), (30, 35), (35, 40), (40, 45), (45, 50.1)]
    tab = {}
    for lo, hi in fasce:
        vals = []
        for tt, aa, dd in lagdata:
            al = np.interp(tt - L, tt, aa); da_ = np.gradient(al, tt)
            m = (al >= lo) & (al < hi) & (np.abs(da_) < 5)
            vals += list(dd[m])
        if len(vals) > 20:
            tab[f"{lo}-{int(hi)}"] = dict(n=len(vals), dec_mediana=round(float(np.median(vals)), 2), p90=round(float(np.percentile(vals, 90)), 2))
    out = dict(file=len(files), episodi=len(eps), ritardo_comando_decel_s=round(L, 2), corr=round(best[1], 3),
               decel_per_angolo=tab, dec_max_episodi_p50_p90_max=[round(float(np.percentile([e["dec_max"] for e in eps], q)), 2) for q in (50, 90, 100)] if eps else None,
               ang_max_visto=max([e["ang_max"] for e in eps]) if eps else None, lista=eps)
    od = os.path.join(os.path.dirname(__file__), "..", "..", "agents", "prove", "freno_ostacoli_20261130"); os.makedirs(od, exist_ok=True)
    json.dump(out, open(os.path.join(od, "come_frena_001.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "lista"}, indent=1))
    for e in sorted(eps, key=lambda e: -e["dec_max"])[:12]: print(e)

if __name__ == "__main__":
    main()
