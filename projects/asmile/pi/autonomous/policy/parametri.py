"""parametri.py — carica config/policy_<unita>.json + profili_frenata di soglie_attuazione_<unita>.json. Nessun numero nel codice."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def _pulisci(d):
    if isinstance(d, dict):
        return {k: _pulisci(v) for k, v in d.items() if not k.startswith("_")}
    return d


def carica(unita="asmile-001", path=None):
    nome = unita.replace("asmile-", "")
    p = path or os.path.join(ROOT, "config", f"policy_{nome}.json")
    P = _pulisci(json.load(open(p)))
    doc = json.load(open(os.path.join(ROOT, P["soglie_attuazione"])))
    s = doc["profili_frenata"]
    # tetto unico (Daniele 23/12): nessuno stato puo' superare tetto_autonomo_kmh di soglie_attuazione; manca = errore, mai 99 m/s
    tetto_ms = doc["tetto_autonomo_kmh"] / 3.6
    for st in P["stati"].values():
        st["v_max_ms"] = min(st["v_max_ms"], tetto_ms)
    P["profili"] = {k: dict(t=s[k]["t_latenza_s"], a=s[k]["decel_ms2"], c=s[k]["cuscinetto_m"],
                            amax=s[k].get("decel_picco_max_ms2", s[k]["decel_ms2"])) for k in ("frenata", "emergenza")}
    P["_file"] = os.path.relpath(p, ROOT)
    return P
