#!/usr/bin/env python3
"""diagnosi_sync.py — logger02: sincronia e continuita' dei fotogrammi A/B per giro, dai soli *_frames.csv (niente video).
Per ogni coppia di sessioni A/B (stesso giro): periodo dei fotogrammi, fotogrammi persi/duplicati, e sfasamento
temporale fra il fotogramma A e il piu' vicino della B (t_a_us e' l'ora della A per entrambe). Solo letture.
Uso: python3 logger02/diagnosi_sync.py [--csv out.csv]"""
import glob, os, re, sys, csv
import numpy as np
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "asmile-loggers", "logger02")

def serie(sess, lato):
    t = []
    for f in sorted(glob.glob(f"{D}/clip_{sess}_{lato}_*_frames.csv")):
        try:
            a = np.loadtxt(f, delimiter=",", skiprows=1, usecols=(2,), ndmin=1)
        except Exception:
            continue
        t.extend(a.tolist())
    return np.array(sorted(t))

def sessioni(lato):
    return sorted({re.search(r"clip_(\d{8}_\d{6})_", os.path.basename(f))[1] for f in glob.glob(f"{D}/clip_*_{lato}_*_frames.csv")})

def main():
    SA, SB = sessioni("A"), sessioni("B")
    out = []
    for sa in SA:
        # B piu' vicina nel nome (<= 90 s)
        h = lambda s: int(s[9:11]) * 3600 + int(s[11:13]) * 60 + int(s[13:15])
        cand = [sb for sb in SB if sb[:8] == sa[:8] and abs(h(sb) - h(sa)) <= 90]
        if not cand: continue
        sb = min(cand, key=lambda s: abs(h(s) - h(sa)))
        a, b = serie(sa, "A"), serie(sb, "B")
        if len(a) < 50 or len(b) < 50: continue
        da, db = np.diff(a) / 1e3, np.diff(b) / 1e3
        j = np.searchsorted(b, a); j = np.clip(j, 1, len(b) - 1)
        off = np.where(abs(b[j] - a) < abs(b[j - 1] - a), b[j] - a, b[j - 1] - a) / 1e3   # ms, B - A
        off = off[abs(off) < 100]
        per = np.median(da)
        out.append(dict(sa=sa, sb=sb, n_a=len(a), n_b=len(b), dur_s=(a[-1] - a[0]) / 1e6, per_a=per, per_b=np.median(db),
            persi_a=int((da > 1.5 * per).sum()), persi_b=int((db > 1.5 * per).sum()),
            dup_a=int((da < 0.3 * per).sum()), dup_b=int((db < 0.3 * per).sum()),
            off_med=np.median(off), off_p5=np.percentile(off, 5), off_p95=np.percentile(off, 95),
            off_abs_p95=np.percentile(abs(off), 95), off_std=off.std(), jit_a=da.std(), jit_b=db.std()))
    keys = list(out[0].keys())
    for r in out:
        print(" ".join(f"{r[k]:.2f}" if isinstance(r[k], float) else str(r[k]) for k in keys))
    if "--csv" in sys.argv:
        w = csv.DictWriter(open(sys.argv[sys.argv.index("--csv") + 1], "w"), keys); w.writeheader(); w.writerows(out)
    print(" ".join(keys))
main()
