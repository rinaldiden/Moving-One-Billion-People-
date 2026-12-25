#!/usr/bin/env python3
"""stima.py - stima CAUSALE dell'angolo di manubrio (gradi, + = destra) da giroscopio IMU + encoder ruota, senza AMT22.

Modello (bici, cinematica a basse accelerazioni):  yaw_rate = v * tan(delta) / L,  delta = angolo ruota anteriore a terra.
Il manubrio (colonna) -> ruota passa per cremagliera: delta ~ rapporto * colonna (config/corridoio_001.json: teorico 0,47, fit 0,55-0,65).
Invece di dividere omega/v (esplode a v->0) si fa il rapporto di due medie mobili esponenziali:
        kappa = EWMA(omega*v) / EWMA(v^2)      [1/m]   (e' una regressione omega ~ kappa*v, finestra tau_est)
        colonna_hat = c1*kappa + c3*kappa^3     [gradi]  (c1, c3 FITTATI sui giri, validati leave-one-file-out)
Osservabile solo se EWMA(v^2) >= vmin^2: sotto, la stima NON ESISTE (flag), non si inventa.
Tutto causale (utilizzabile a bordo). Il passo L = 1,15 m e' config/corridoio_001.json passo_mm (misura dal 3D, non col metro).
"""
import numpy as np
from scipy.signal import lfilter

L_PASSO = 1.150
DT = 0.02
D2R = np.pi / 180.0


def ewma(x, w, tau, dt=DT):
    """media mobile esponenziale causale PESATA (w=0 dove il dato manca): sum(w*x)/sum(w) con memoria tau."""
    a = dt / tau
    x = np.where(w > 0, x, 0.0)
    num = lfilter([a], [1, -(1 - a)], w * x)
    den = lfilter([a], [1, -(1 - a)], w)
    return num, den


def ffill(x):
    x = x.copy()
    ok = np.isfinite(x)
    if not ok.any():
        return np.zeros_like(x)
    idx = np.where(ok, np.arange(len(x)), 0)
    np.maximum.accumulate(idx, out=idx)
    y = x[idx]
    y[~np.isfinite(y)] = 0.0
    first = np.argmax(ok)
    y[:first] = x[first]
    return y


def bias_giro(g, v, b0, tau=5.0, v_fermo=0.03, gmax=10.0, prior=0.05):
    """bias del giroscopio CAUSALE: media dei campioni a bici ferma (v<v_fermo), tau 5 s come config; prima del fermo vale b0."""
    w = ((v < v_fermo) & np.isfinite(g) & (np.abs(g - b0) < gmax)).astype(float)
    num, den = ewma(np.where(np.isfinite(g), g, 0.0), w, tau)
    return (num + prior * b0) / (den + prior), den


def velocita_pulita(v, vmax=6.0):
    v = v.copy()
    v[(v < 0) | (v > vmax)] = np.nan          # glitch dell'encoder ruota (visti 11,5 e 17,4 m/s il 14/12 e 19/12)
    return v


def preparazione(b, v, bias_oracolo=False, roll=True, b0=(0.0, 0.0, 1.75)):
    """omega di imbardata attorno alla verticale, in rad/s, + = destra, e v pulita (m/s)."""
    v = velocita_pulita(v)
    vv = np.nan_to_num(v, nan=0.0)
    g = []
    for k, c in enumerate(("imu_gx_dps", "imu_gy_dps", "imu_gz_dps")):
        x = b[c]
        if bias_oracolo:
            m = (vv < 0.03) & np.isfinite(x)
            bb = np.median(x[m]) if m.sum() > 100 else b0[k]
            g.append(x - bb)
        else:
            bb, _ = bias_giro(x, vv, b0[k])
            g.append(x - bb)
    gx, gy, gz = (ffill(a) for a in g)
    if roll:
        ax, ay, az = (ffill(b[c]) for c in ("imu_ax_g", "imu_ay_g", "imu_az_g"))
        a = 0.02 / 0.5
        ax, ay, az = (lfilter([a], [1, -(1 - a)], q) for q in (ax, ay, az))     # gravita' filtrata 0,5 s
        n = np.sqrt(ax ** 2 + ay ** 2 + az ** 2) + 1e-9
        wv = (gx * ax + gy * ay + gz * az) / n
    else:
        wv = gz
    return -wv * D2R, v                      # gz_segno = -1 (config): + = destra


def kappa(omega, v, tau=0.25, vmin=1.0):
    """curvatura (1/m, + = destra) e flag di osservabilita'. kappa = omega/v mediato in regressione."""
    w = np.isfinite(v).astype(float)
    vv = np.nan_to_num(v)
    n1, _ = ewma(omega * vv, w, tau)
    n2, d2 = ewma(vv * vv, w, tau)
    with np.errstate(invalid="ignore", divide="ignore"):
        k = n1 / n2
    oss = (n2 >= vmin ** 2) & np.isfinite(k)
    return k, oss, np.sqrt(np.maximum(n2, 0))


def colonna(k, c1, c3=0.0):
    return c1 * k + c3 * k ** 3
