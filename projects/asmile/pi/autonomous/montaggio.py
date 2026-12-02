#!/usr/bin/env python3
"""montaggio.py — altezza e beccheggio (pitch) delle camere PER UNITA', stimati dai video di guida
(training/depth/stima_montaggio.py -> config/montaggio_camera_<unita>.json). Modulo unico per Pi e Mac: chi ha bisogno del
piano strada (seg_ombra, piano fisso di avoid, piccolino, corridoio) legge da qui, mai numeri scritti nel codice.

02/12: il pitch 7,4 gradi scritto in 12 file era sbagliato (misura sui giri 29/11-01/12: -1,0 gradi, altezza 0,827 m contro
0,828 del metro). Senza il file dell'unita' si usa l'altezza del metro e pitch 0 (camera in piano), e si dice nel registro.
Uso:  from montaggio import montaggio;  h, pitch_deg, fonte = montaggio("asmile-001")
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "config"))
ALTEZZA_METRO = {"asmile-001": 0.828}


def montaggio(unita="asmile-001", path=None):
    """-> (altezza_m, pitch_deg con + = camere verso il basso, fonte)"""
    p = path or os.path.join(CONFIG_DIR, f"montaggio_camera_{unita.replace('asmile-', '')}.json")
    if os.path.exists(p):
        d = json.load(open(p))
        return float(d["altezza_m"]), float(d["pitch_deg"]), f"{os.path.basename(p)} ({d.get('fatto', '?')}, {d.get('n_piani', '?')} piani)"
    return ALTEZZA_METRO.get(unita, 0.83), 0.0, "nessun file di montaggio: metro + pitch 0"
