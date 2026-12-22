#!/usr/bin/env python3
"""velocita_ruota.py — UNICA fonte della velocita' di #001 per il maestro e i rigiochi: l'ENCODER RUOTA (enc_wheel_cum).

Daniele 21/12/2026: «la velocita' ha encoder ruota come fonte, deve funzionare … non devo dirtelo ogni volta! lo devi sapere».
Il 21/12 uno script nuovo ha letto lim_speed_ms (vuota per tutto il giro: il limiter non gira) e ha dato 0 km/h ovunque.
lim_speed_ms e gps_speed_ms NON sono la velocita': il GPS serve solo come controllo (ruota/gps ~1,02 il 21/12).
test_fonte_velocita.py fallisce se uno script nuovo sotto training/ legge quelle colonne come velocita'.

Uso:  from velocita_ruota import velocita_ruota
      v = velocita_ruota(t_ms, cum)        # liste o array, m/s, stessa lunghezza; None dove non calcolabile
"""
import json, os

_CORR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "config", "corridoio_001.json")
try:
    M_PER_COUNT = float(json.load(open(_CORR))["m_per_count_ruota"])
except (OSError, ValueError, KeyError):
    M_PER_COUNT = 2.1219e-05


def velocita_ruota(t_ms, cum, finestra_ms=500, min_ms=300):
    """velocita' (m/s) dall'encoder ruota su una finestra all'indietro di ~0,5 s. None dove manca il dato."""
    out, i = [], 0
    for j in range(len(t_ms)):
        while t_ms[j] - t_ms[i] > finestra_ms:
            i += 1
        dt = t_ms[j] - t_ms[i]
        if dt >= min_ms and cum[j] is not None and cum[i] is not None:
            out.append((cum[j] - cum[i]) * M_PER_COUNT / (dt / 1000.0))
        else:
            out.append(None)
    return out


def metri_ruota(cum):
    """strada fatta (m) dal conteggio cumulato dell'encoder ruota (enc_wheel_cum): la stessa fonte della velocita' (D072: il punto di
    fermata dello STOP si porta avanti con questo). None se manca il dato."""
    return None if cum is None else cum * M_PER_COUNT


if __name__ == "__main__":
    t = [0, 100, 200, 300, 400, 500]
    c = [0, 4713, 9426, 14139, 18852, 23565]          # 4713 count ogni 100 ms = 1 m/s
    v = velocita_ruota(t, c)
    assert v[:3] == [None, None, None] and abs(v[-1] - 1.0) < 0.01, v
    print("ok", [None if x is None else round(x, 3) for x in v])
