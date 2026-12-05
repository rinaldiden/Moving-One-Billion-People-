#!/usr/bin/env python3
"""corridoio_curva.py — PROPOSTA (copia, NON e' in pi/): il corridoio ARANCIONE (linea Tesla T4) corretto come chiede Daniele
(correzioni 4, 5, 6, 7, 11 sul video 03/12 11:42, 05/12):
  "stai piu' diretta sull'encoder per qualche metro e dopo stimala di piu'"; "il corridoio deve seguire meglio la curva, soprattutto
  con sterzate oltre una soglia (non i piccoli raddrizzamenti sul dritto)"; "a meta' e in uscita curva non come prima".
T4 (oggi): k(s) = k0 + dk*min(s, sc), poi la curvatura torna al dritto con exp(-(s - sc)/1,5 m) SUBITO (sc = 0,15 s * v, ~0,4 m):
  -> in curva il corridoio si raddrizza dopo 2-3 m e "vede" il muro esterno (05:27, 04:27, 04:28, 04:46).
NUOVO (tre numeri, tarati SOLO sui file di train, misurati sui giri):
  1) PRIMI METRI DIRETTI sull'encoder: per s <= S_DIRETTO la curvatura e' quella dell'encoder (+ clotoide), nessun ritorno al dritto;
  2) SOGLIA CURVA: |k0| >= K_SOGLIA (curva vera) -> il ritorno al dritto e' lento (L_CURVA); sotto (raddrizzamenti sul dritto)
     resta quello di T4 (L_DRITTO 1,5 m): i piccoli colpi di sterzo non piegano il corridoio lontano;
  3) USCITA: se lo sterzo sta tornando al centro (dk di segno opposto a k0) la clotoide porta la curvatura verso 0 e li' si ferma
     (non la fa passare dall'altra parte: in uscita il percorso va dritto, non controsterza).
Funzione pura, batch su numpy: profilo_k(s, k0, dk, v, par) e x_su_griglia(...). Usata da misura_corridoio_curva.py (misure) e da
training/virtuale/asmile_nuovo.py (rigioco e video).
"""
import math
import numpy as np

T4 = dict(t_clotoide_s=0.15, S_diretto_m=0.0, K_soglia=9.0, L_dritto_m=1.5, L_curva_m=1.5, uscita_ferma_a_zero=False, k_max=0.45)
# valori scelti da misura_corridoio_curva.py (griglia sui file di train; scritti qui dopo la misura, vedi risultati_corridoio_curva.json)
NUOVO = dict(t_clotoide_s=0.15, S_diretto_m=0.0, K_soglia=0.12, L_dritto_m=1.5, L_curva_m=3.0, uscita_ferma_a_zero=True, k_max=0.45)
# MISURA 05/12 (risultati_corridoio_curva.json, 26386 campioni di train): "primi metri diretti sull'encoder" (S_diretto 2-6 m) e'
# PEGGIO ovunque (S 3 m: dritto 5 m 8,5 -> 11,5 cm, uscita 38 -> 66 cm): lo sterzo istantaneo contiene i raddrizzamenti, il ritorno al
# dritto li filtra. Soglia curva |k| >= 0,12 (raggio <= 8 m) con L 3 m + uscita ferma a zero = la migliore, guadagno PICCOLO
# (punteggio 52,7 -> 52,0). L 10 m migliora la meta' curva (p90 a 10 m 392 -> 312 cm) ma peggiora il resto (p90 totale 264 -> 394).


def profilo_k(s, k0, dk, v, par):
    """curvatura lungo il percorso. s [M], k0/dk/v [N] -> k [N, M]."""
    k0 = np.atleast_1d(np.asarray(k0, float)); dk = np.atleast_1d(np.asarray(dk, float)); v = np.atleast_1d(np.asarray(v, float))
    sc = np.maximum(v, 0.5) * par["t_clotoide_s"]
    k = k0[:, None] + dk[:, None] * np.minimum(s[None, :], sc[:, None])
    if par.get("uscita_ferma_a_zero"):
        esce = (np.sign(dk) != np.sign(k0)) & (k0 != 0)
        k = np.where(esce[:, None] & (np.sign(k) != np.sign(k0)[:, None]), 0.0, k)
    L = np.where(np.abs(k0) >= par["K_soglia"], par["L_curva_m"], par["L_dritto_m"])
    s_hold = np.maximum(sc, par["S_diretto_m"])
    with np.errstate(over="ignore", invalid="ignore"):
        dec = np.where(np.isfinite(L)[:, None], np.exp(-np.maximum(s[None, :] - s_hold[:, None], 0.0) / np.where(np.isfinite(L), L, 1.0)[:, None]), 1.0)
    return np.clip(k * dec, -par["k_max"], par["k_max"])


def percorso(k0, dk, v, par, smax=20.0, ds=0.1):
    """(z, x, s) [N, M] del centro del percorso, coordinate camera (z avanti, x + destra)."""
    s = np.arange(int(smax / ds) + 2) * ds; sm = s[:-1] + ds / 2
    k = profilo_k(sm, k0, dk, v, par)
    psi = np.concatenate([np.zeros((k.shape[0], 1)), np.cumsum(k, 1) * ds], 1)
    pm = psi[:, :-1] + 0.5 * np.diff(psi, axis=1)
    z = np.concatenate([np.zeros((k.shape[0], 1)), np.cumsum(np.cos(pm), 1) * ds], 1)
    x = np.concatenate([np.zeros((k.shape[0], 1)), np.cumsum(np.sin(pm), 1) * ds], 1)
    return z, x, s


def x_su_griglia(k0, dk, v, par, ZG):
    """x del percorso alle profondita' ZG (z resa crescente come prove_corridoio.vero()). -> [N, len(ZG)]"""
    z, x, s = percorso(k0, dk, v, par)
    X = np.empty((z.shape[0], len(ZG)))
    for r in range(z.shape[0]):
        zm = np.maximum.accumulate(z[r]); keep = np.concatenate([[True], np.diff(zm) > 1e-6])
        X[r] = np.interp(ZG, zm[keep], x[r][keep])
    return X, z, x, s
