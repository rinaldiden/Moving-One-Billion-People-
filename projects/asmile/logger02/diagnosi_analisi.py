#!/usr/bin/env python3
"""diagnosi_analisi.py — modello dello scarto verticale fra le due camere rettificate e fit per coppia / per sessione.
dy(x,y) = p0 (1+v^2) + p1 u v + p2 u + q d        u=(x-cx)/f, v=(y-cy)/f, d=disparita' (px)
  p0 = f*rot_x  (pitch relativo, px)   p1 = -f*rot_y (yaw: accoppiamento debole)   p2 = -f*rot_z (roll)   q = componente
  verticale della linea di base (px per px di disparita'). Rotazioni = rotazione da applicare alla B per annullare il dy.
Fit robusto (IRLS Huber). Il yaw puro NON si vede dal dy (sposta solo la disparita'): serve la scala (strada/marker)."""
import numpy as np

def disegno(m, f, cx, cy):
    x, y, dy, d = m[:, 0].astype(float), m[:, 1].astype(float), m[:, 2].astype(float), m[:, 3].astype(float)
    u, v = (x - cx) / f, (y - cy) / f
    return x, y, dy, d, np.c_[(1 + v * v), u * v, u, d]

def fit(m, f, cx, cy, cols=(0, 1, 2, 3), iters=12, soglia=None):
    x, y, dy, d, X = disegno(m, f, cx, cy)
    X = X[:, list(cols)]
    w = np.ones(len(dy)); p = np.zeros(X.shape[1])
    for _ in range(iters):
        p = np.linalg.lstsq(X * w[:, None], dy * w, rcond=None)[0]
        r = dy - X @ p
        s = 1.4826 * np.median(np.abs(r - np.median(r))) + 1e-6
        k = 1.5 * s if soglia is None else soglia
        w = np.where(np.abs(r) < k, 1.0, k / np.abs(r))
    r = dy - X @ p
    return p, r, s

def a_gradi(p, f):
    # p0->pitch, p1->yaw, p2->roll in gradi
    return np.degrees(p[0] / f), np.degrees(-p[1] / f), np.degrees(-p[2] / f)
