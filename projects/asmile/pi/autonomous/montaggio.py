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


# ---- epoche (02/12): ogni rimontaggio = un'epoca con la sua calib e il suo montaggio (config/epoche_camera_<unita>.json)
ROOT = os.path.abspath(os.path.join(CONFIG_DIR, ".."))
CACHE = os.path.expanduser("~/.asmile_seg_models/epoca_sessioni.json")


def epoche(unita="asmile-001"):
    p = os.path.join(CONFIG_DIR, f"epoche_camera_{unita.replace('asmile-', '')}.json")
    return json.load(open(p))["epoche"] if os.path.exists(p) else []


def epoca_sessione(sessione_dir, unita="asmile-001"):
    """(Mac) -> dict(calib=path assoluto, montaggio=path assoluto, nome, dy) dell'epoca con cui le camere della sessione sono
    allineate (|dy| piu' piccolo, misurato una volta e tenuto in cache). Senza epoche: la calib della config."""
    ep = epoche(unita)
    nome = os.path.basename(sessione_dir.rstrip("/"))
    if not ep:
        return None
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    if nome not in cache:
        import sys
        sys.path.insert(0, os.path.join(ROOT, "training", "depth")); sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
        from allineamento_stereo import dy_sessione
        from stereo_common import Calib
        misure = []
        for e in ep:
            dy, n = dy_sessione(sessione_dir, Calib.load(os.path.join(ROOT, e["calib"])).rectify(), n=6)
            misure.append((abs(dy) if dy is not None else 1e9, e["nome"], dy))
        best = min(misure)
        cache[nome] = dict(epoca=best[1], dy=best[2], tutte={m[1]: m[2] for m in misure})
        os.makedirs(os.path.dirname(CACHE), exist_ok=True); json.dump(cache, open(CACHE, "w"), indent=1)
    c = cache[nome]
    e = next(x for x in ep if x["nome"] == c["epoca"])
    return dict(nome=e["nome"], dy=c["dy"], calib=os.path.join(ROOT, e["calib"]), montaggio=os.path.join(ROOT, e["montaggio"]))
