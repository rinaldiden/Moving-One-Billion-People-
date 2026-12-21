#!/usr/bin/env python3
"""diagnosi_grafico.py — grafico del dy di logger02 nel tempo (solo numeri, nessun fotogramma).
Alto: dy mediano per giro, dal 07/12 (dopo il rimontaggio) a oggi, tutto sulla scala della calibrazione del rimontaggio:
  - punti 'storico' = logger02/storico_calib.csv (monitor, calibrazione 06/12) + 2,85 px (scarto fra le due calibrazioni,
    misurato rimisurando gli stessi giri con entrambe: 2,82 / 2,86 / 2,87);
  - barre 'video' = misura diretta sul video (rimontaggio) per coppia: 5-95 percentile.
Basso: pitch relativo A-B per coppia dentro i giri con video.
Uso: python3 logger02/diagnosi_grafico.py <dir_npz> <out.png>"""
import sys, os, csv, glob, datetime
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagnosi_prova_correzione import carica
from diagnosi_analisi import fit
QUI = os.path.dirname(os.path.abspath(__file__)); SHIFT = 2.85
def dt(s): return datetime.datetime.strptime(s, "%Y%m%d_%H%M%S")
d_npz, out = sys.argv[1], sys.argv[2]
fig, ax = plt.subplots(2, 1, figsize=(13, 8))
xs, ys, zl, zh = [], [], [], []
for r in csv.DictReader(open(os.path.join(QUI, "storico_calib.csv"))):
    if r["esito"] != "ok" or r["sessione_a"] < "20261207_000000" or r["sessione_a"] >= "20261221": continue
    z = [float(v) for v in eval(r["dy_zone"].replace("null", "nan"), {"nan": float("nan")}) if v == v and v is not None] if r["dy_zone"] else []
    xs.append(dt(r["sessione_a"])); ys.append(float(r["dy_mediano"]) + SHIFT)
    zl.append(min(z) + SHIFT if z else np.nan); zh.append(max(z) + SHIFT if z else np.nan)
ax[0].errorbar(xs, ys, yerr=[np.array(ys) - np.array(zl), np.array(zh) - np.array(ys)], fmt="o", color="gray", capsize=3, label="monitor (calib 06/12) + 2,85 px; barra = min-max delle 9 zone")
vid = []
for fn in sorted(glob.glob(os.path.join(d_npz, "2026*.npz"))):
    s = os.path.basename(fn)[:-4]; D = carica(fn); f, cx, cy = D["f"], D["cx"], D["cy"]
    md = np.array([np.median(m[:, 2]) for m in D["M"]]); t = D["t"]
    t0 = dt(s) + datetime.timedelta(seconds=0)
    ax[0].errorbar([t0 + datetime.timedelta(minutes=(t[len(t) // 2] - t[0]) / 60)], [np.median(md)],
                   yerr=[[np.median(md) - np.percentile(md, 5)], [np.percentile(md, 95) - np.median(md)]], fmt="s", color="C3", capsize=4)
    P = np.array([fit(m, f, cx, cy, cols=(0, 2))[0] for m in D["M"]]); vid.append((s, t, P))
ax[0].errorbar([], [], fmt="s", color="C3", label="video (calib rimontaggio) per coppia, 5-95%")
ax[0].axhline(0, color="k", lw=0.5); ax[0].axhspan(-0.5, 0.5, color="g", alpha=0.08, label="+-0,5 px")
ax[0].set_ylabel("dy mediano (px)"); ax[0].set_title("logger02: scarto verticale fra le due camere per giro, dal rimontaggio del 07/12"); ax[0].legend(loc="upper left", fontsize=8); ax[0].grid(alpha=0.3)
off = 0; tk, tl = [], []
cols = plt.cm.tab10.colors
for i, (s, t, P) in enumerate(vid):
    x = (t - t[0]) / 60 + off
    ax[1].plot(x, P[:, 0], ".", ms=3, color=cols[i % 10]); tk.append(off + (t[-1] - t[0]) / 120); tl.append(s[4:8] + " " + s[9:13]); off += (t[-1] - t[0]) / 60 + 1.5
ax[1].set_xticks(tk); ax[1].set_xticklabels(tl, rotation=30, fontsize=8); ax[1].axhline(0, color="k", lw=0.5)
ax[1].set_ylabel("pitch relativo A-B per coppia (px)"); ax[1].set_title("dentro ogni giro (una coppia ogni ~1,5 s): stabile a +-0,2 px; nessun salto agli urti"); ax[1].grid(alpha=0.3)
plt.tight_layout(); plt.savefig(out, dpi=110); print("scritto", out)
