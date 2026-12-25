#!/usr/bin/env python3
"""nuove_mr.py <tag> [regola]: frenate/emergenze NUOVE (rispetto a 'base') di una regola nei 4 giri, con cosa ha fatto Daniele nei 3 s
dopo (velocita' dalla ruota): 'passa' = non rallenta (v min >= 80% di v), 'ferma' = scende sotto 2 km/h. Tempi = secondi del video
(g1726, g1134) o dalla prima decisione (g1637, g1642)."""
import json, os, sys
LO = os.path.expanduser("~/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers/asmile-001/")
L = LO + "_maestro_v1_2_21/rigiochi_regole/"
SES = dict(g1726="session_20261224_172619", g1134="session_20261221_113424")
tag = sys.argv[1]; R = sys.argv[2] if len(sys.argv) > 2 else "MR"
FR = ("frena_dolce", "stop_linea", "emergenza")
tot = {}
for g in ("g1637", "g1642", "g1134", "g1726"):
    A = json.load(open(L + f"rigioco_{g}_base.json"))["serie"]; B = json.load(open(L + f"rigioco_{g}_{tag}.json"))["serie"]
    t0 = A[0]["t"]
    if g in SES:
        t0 = int(open(LO + SES[g] + "/frames_right.csv").read().split("\n")[1].split(",")[1]) / 1000.0
    prev = None
    for a, b in zip(A, B):
        if b["az"] in FR and (b["reg"] == R or R == "*") and a["az"] not in FR:
            if prev and b["t"] - prev < 1.5:
                prev = b["t"]; continue
            prev = b["t"]
            vm = min(s["v"] for s in A if b["t"] <= s["t"] <= b["t"] + 3)
            esito = "ferma" if vm < 0.55 else ("passa" if vm >= 0.8 * b["v"] else "rallenta")
            tot.setdefault(g, {}).setdefault(esito, 0); tot[g][esito] += 1
            print(f"{g} {b['t'] - t0:6.1f} {b['az'][:9]:9} {b['reg']:3} {b['v'] * 3.6:4.1f}->{vm * 3.6:4.1f} {esito:8} k{b['k']:+.2f} base {a['az'][:8]} {a['reg']:4} | {b['mot'][:90]}")
print(tot)
