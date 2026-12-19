#!/usr/bin/env python3
"""corse_rigioco_v128b.py — (16/12 sera) dalle serie del rigioco veloce (rigioca_v1_2_8.py) le CORSE di sterzo chieste dalle regole:
corsa = decisioni consecutive (buco < 0,35 s) con lo stesso lato. Per ogni giro e versione: quante corse, durata p50/p90/max, quante
oltre 1 s, quante VERSO IL MURO (il lato verso cui si sterza e' misurato sotto il minimo in almeno una decisione della corsa), quante
tenute col margine "non misurato", e cosa chiede ogni versione negli istanti delle corse sbagliate del giro 15:25.
Uso: python3 corse_rigioco_v128b.py   (legge asmile-loggers/_maestro_v1_2_8/rigioco_<giro>_<tag>.json)
"""
import json, os

A = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
D = os.path.join(A, "asmile-loggers", "_maestro_v1_2_8")
HW, MEZZO = 0.65, 0.55
# corse del giro 15:25 col manubrio dall'altra parte o giudicate al contrario (registro sterzo + corse_verita.csv): t_ms di inizio
SBAGLIATE_1525 = {15: 492576, 22: 521419, 28: 537878, 30: 541096, 32: 544384}


def mmin(v, ver):
    return (0.20 + 0.03 * v) if ver.startswith("v128") else (0.30 + 0.05 * v)


def corse(ser, ver):
    out = []; cur = None
    for d in ser:
        if cur and (d["sl"] != cur["lato"] or d["t"] - cur["t1"] > 0.35):
            out.append(cur); cur = None
        if d["sl"]:
            mb = [None if m is None else m + HW - MEZZO for m in d["marg"]]
            verso = mb[0] if d["sl"] == "sx" else mb[1]
            if cur is None:
                cur = dict(lato=d["sl"], t0=d["t"], t1=d["t"], reg=d["reg"], muro=False, nonmis=False, mot=d["mot"])
            cur["t1"] = d["t"]
            cur["muro"] |= verso is not None and verso < mmin(d["v"], ver)
            cur["nonmis"] |= "non misurato" in d["mot"]
    if cur:
        out.append(cur)
    for c in out:
        c["dur"] = round(c["t1"] - c["t0"] + 0.1, 2)          # + un passo (~0,1 s): l'ultima decisione vale fino alla successiva
    return out


def q(x, f):
    x = sorted(x)
    return x[min(int(f * len(x)), len(x) - 1)] if x else None


if __name__ == "__main__":
    righe = []
    for g in ("g1612b", "g1612a", "g1412c"):
        for ver in ("v128", "v128b"):
            p = os.path.join(D, f"rigioco_{g}_{ver}.json")
            if not os.path.exists(p):
                continue
            ser = json.load(open(p))["serie"] if "serie" in json.load(open(p)) else json.load(open(p))["ser"]
            C = corse(ser, ver)
            du = [c["dur"] for c in C]
            r = dict(giro=g, ver=ver, corse=len(C), p50=q(du, .5), p90=q(du, .9), max=max(du) if du else None,
                     oltre_1s=sum(d > 1.05 for d in du), verso_muro=sum(c["muro"] for c in C), non_misurato=sum(c["nonmis"] for c in C),
                     secondi=round(sum(du), 1))
            righe.append(r); print(json.dumps(r))
            if g == "g1612b":
                for n, tm in SBAGLIATE_1525.items():
                    t = tm / 1000.0
                    w = [d for d in ser if t - 0.05 <= d["t"] <= t + 0.6]
                    print(f"   corsa {n} ({ver}):", [(round(d["t"] - t, 2), d["sl"], d["reg"], d["mot"][:70]) for d in w[:4]])
    json.dump(righe, open(os.path.join(D, "corse_rigioco_v128b.json"), "w"), indent=1)
