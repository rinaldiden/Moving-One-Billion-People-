#!/usr/bin/env python3
"""Autotest sintetico dello stimatore a targhe (altezza 110 mm): con misure generate dalla geometria (B, d0 noti, rumore h 0,25 px, d 0,35 px) lo stimatore deve ritrovarli.
Atteso: scala sd 2,2% (10 targhe) / 0,9% (30) / 0,5% (100); d0 libero sd 0,56 / 0,25 / 0,14 px; d0 con baseline nota sd 0,21 / 0,13 / 0,07 px. NON e' una prova sui dati reali."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import controllo_montaggio as C
rng = np.random.default_rng(3)
f, B, H = 1250.0, 0.1976, 0.110
for N in (10, 30, 100):
    eB, ed, ed2 = [], [], []
    for _ in range(300):
        Z = rng.uniform(4, 18, N); h = f * H / Z + rng.normal(0, 0.25, N); d = f * B / Z + 0.4 + rng.normal(0, 0.35, N)
        e = C.stima_targhe([[dict(hL=h[i], d=d[i])] for i in range(N)], B * 1000, f, boot=60)
        eB.append(e["B_targhe_mm"] / (B * 1000) - 1); ed.append(e["d0_libero_px"] - 0.4); ed2.append(e["d0_baseline_in_uso_px"] - 0.4)
    print(N, "scala sd %.2f%% | d0 libero sd %.2f px | d0 con baseline nota sd %.2f px" % (100 * np.std(eB), np.std(ed), np.std(ed2)))
