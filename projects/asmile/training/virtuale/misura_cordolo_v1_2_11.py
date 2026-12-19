"""misura_cordolo_v1_2_11.py (19/12, punto 6) — la stereo di bordo vede il cordolo di sbieco a 8-12 m (291-295 s di notte) come qualcosa SOPRA il piano strada? Conta per fotogramma le celle a 8-12 m, |x| <= 1,5 m, alte 0,08-0,35 m, e le confronta coi giri di giorno. Uso: python misura_cordolo_v1_2_11.py <albero> <out.json>"""
import sys, os, json, numpy as np
A = sys.argv[1]
for p in ("pi/autonomous", "training/traiettoria", "logger/depth", "pi/steering", "training/virtuale"):
    sys.path.insert(0, os.path.join(A, p))
import asmile_nuovo as AN
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
C = os.path.expanduser("~/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers/asmile-001/_maestro_v1_2_11/session_20261219_180454/bordo_video.npz")
giri = {"n1912": (C, 11961.733), "g1912": (os.path.join(RUN, "bordo_g1912_144600_video.npz"), 0.0),
        "g1637": (os.path.join(RUN, "bordo_g1612c_163753_video.npz"), 0.0), "g1642": (os.path.join(RUN, "bordo_g1612c_164246_video.npz"), 0.0)}
out = {}
for g, (f, t0) in giri.items():
    z = np.load(f)
    R = AN.OggettiRicchi(float(z["f"]), float(z["cx"]), float(z["cy"]), os.path.join(A, "config", "montaggio_camera_001.json"))
    o = R.o
    T = z["t_ms"] / 1000.0 - t0; V = z["v"]
    righe = []
    for i in range(len(T)):
        if V[i] < 1.0:
            continue
        Zg = z["Z"][i].astype(np.float32)
        X = (o.u[None, :] - o.cx) * Zg / o.f
        h = o.h_cam - Zg * np.tan(o.ang)[:, None]
        sel = np.isfinite(Zg) & (Zg >= 8.0) & (Zg <= 12.0) & (np.abs(X) <= 1.5)
        n_sel = int(sel.sum())
        basso = sel & (h >= 0.08) & (h <= 0.35)
        # 3 celle basse vicine nella stessa riga di distanza (un bordo continuo), non sparse
        nb = int(basso.sum())
        righe.append((round(float(T[i]), 1), n_sel, nb, round(float(np.nanmedian(h[sel])) if n_sel else 0.0, 3)))
    out[g] = righe
json.dump(out, open(sys.argv[2], "w"))
for g, rr in out.items():
    a = np.array([r[2] for r in rr]); tt = np.array([r[0] for r in rr])
    print(g, "fotogrammi", len(a), "celle basse p50/p90/p99", np.percentile(a, [50, 90, 99]).round(1), "frac >=3:", round(float((a >= 3).mean()), 3))
    if g == "n1912":
        w = (tt >= 289) & (tt <= 294.5)
        print("  cordolo 289-294.5:", [r for r in rr if 289 <= r[0] <= 294.5])
