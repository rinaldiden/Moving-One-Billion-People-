#!/usr/bin/env python3
"""rigioca_avoid_d048.py — v1.2.10 (D048, 19/12): rigioca il decisore di avoid collision (avoid_collision/decisione.py dell'albero dato)
sugli OGGETTI registrati da Asmile nei registri di bordo (righe campione/pronto/stretto/frenata/emergenza: oggetti, v, t_ms), una volta
come la v1.2.9 (basso spento) e una come la v1.2.10 (basso acceso). Approssimato: rigioca solo i fotogrammi che il registro ha scritto
(~4 al secondo piu' gli eventi), non la visione; serve a vedere QUALI emergenze/frenate cambiano e se una vera si perde.

Uso: python3 rigioca_avoid_d048.py <albero> <asmile_*.jsonl> [--json out.json]
Solo Mac, sola lettura dei registri.
"""
import argparse, datetime, json, os, sys

RIGHE = ("campione", "pronto", "stretto", "frenata", "emergenza")


def leggi(path):
    out = []
    for l in open(path):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("cosa") in RIGHE and "oggetti" in d and d.get("t_ms") is not None:
            out.append((d["t_ms"] / 1000.0, float(d.get("v") or 0.0), d["oggetti"], d.get("t_wall")))
    out.sort(key=lambda x: x[0])
    return out


def episodi(serie):
    eps, cur = [], None
    for t, v, liv, crit, tw in serie:
        if liv in ("frenata", "emergenza") and v >= 0.5:
            if cur and t - cur["t1"] <= 0.8:
                cur["t1"] = t; cur["emergenza"] |= liv == "emergenza"
            else:
                cur = dict(t0=t, t1=t, v=v, emergenza=liv == "emergenza", crit=crit, ora=tw); eps.append(cur)
    return eps


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("albero"); ap.add_argument("reg"); ap.add_argument("--json")
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(a.albero, "pi", "autonomous"))
    from avoid_collision.decisione import Decisore, profili
    from avoid_collision.percezione import carica_config
    cfg = carica_config(); P = profili()
    righe = leggi(a.reg)
    ris = {}
    for nome, attivo in (("v129", False), ("v1210", True)):
        c = dict(cfg, decisione=dict(cfg["decisione"], basso=dict(cfg["decisione"].get("basso", {}), attivo=attivo)))
        D = Decisore(c, P, 0.65); serie = []
        for t, v, ogg, tw in righe:
            blobs = [dict(o, xs0=o["xr0"], xs1=o["xr1"]) for o in ogg if o.get("d") is not None and "xr0" in o]
            r = D.passo(t, v, blobs, False)
            crit = None
            if r["livello"] in ("frenata", "emergenza"):
                cand = [b for b in blobs if b["d"] == r.get("d")] or blobs
                if cand:
                    b = min(cand, key=lambda b: b["d"])
                    crit = dict(classe=b.get("classe"), d=b["d"], h=b.get("h"), xr0=b["xr0"], xr1=b["xr1"], basso=bool(b.get("_basso")))
            serie.append((t, v, r["livello"], crit, tw))
        ris[nome] = episodi(serie)
    def chiave(e):
        return round(e["t0"], 1)
    out = dict(reg=os.path.basename(a.reg), righe=len(righe))
    for k in ("v129", "v1210"):
        e = ris[k]
        out[k] = dict(episodi=len(e), emergenze=sum(x["emergenza"] for x in e), frenate_solo=sum(not x["emergenza"] for x in e))
    def sov(x, L):
        return any(y["t0"] - 0.5 <= x["t1"] and x["t0"] <= y["t1"] + 0.5 for y in L)
    tolte = [x for x in ris["v129"] if not sov(x, ris["v1210"])]
    da_em_a_fr = [x for x in ris["v129"] if x["emergenza"] and sov(x, ris["v1210"]) and
                  not any(y["emergenza"] for y in ris["v1210"] if y["t0"] - 0.5 <= x["t1"] and x["t0"] <= y["t1"] + 0.5)]
    nuove = [x for x in ris["v1210"] if not sov(x, ris["v129"])]
    def fmt(x):
        ora = datetime.datetime.fromtimestamp(x["ora"]).strftime("%H:%M:%S") if x.get("ora") and x["ora"] > 1.79e9 + 7e6 else f"t{x['t0']:.1f}"
        return dict(ora=ora, t=round(x["t0"], 1), dur=round(x["t1"] - x["t0"], 1), kmh=round(x["v"] * 3.6, 1), emergenza=x["emergenza"], oggetto=x["crit"])
    out["tolte"] = [fmt(x) for x in tolte]; out["emergenza_diventa_frenata"] = [fmt(x) for x in da_em_a_fr]; out["nuove"] = [fmt(x) for x in nuove]
    print(json.dumps({k: out[k] for k in ("reg", "righe", "v129", "v1210")}, ensure_ascii=False))
    print("  tolte:", len(tolte), " emergenza->frenata:", len(da_em_a_fr), " nuove:", len(nuove))
    for lab, L in (("TOLTA", out["tolte"]), ("EM->FR", out["emergenza_diventa_frenata"]), ("NUOVA", out["nuove"])):
        for x in L:
            print(f"   {lab} {x['ora']} {x['kmh']} km/h {x['oggetto']}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
