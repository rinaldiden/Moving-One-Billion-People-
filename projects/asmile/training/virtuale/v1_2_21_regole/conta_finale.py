#!/usr/bin/env python3
"""conta_finale.py [tag]: per il rapporto v1.2.21, frenate/emergenze/sterzate NUOVE della nuova rispetto alla base nei 4 giri, divise per
cosa ha fatto Daniele (ruota nei 3 s dopo) e per regola."""
import collections, json, os, sys
LO = os.path.expanduser("~/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers/asmile-001/")
L = LO + "_maestro_v1_2_21/rigiochi_regole/"
tag = sys.argv[1] if len(sys.argv) > 1 else "v1221"
FR = ("frena_dolce", "stop_linea", "emergenza")
out = {}
for g in ("g1637", "g1642", "g1134", "g1726"):
    A = json.load(open(L + f"rigioco_{g}_base.json"))["serie"]; B = json.load(open(L + f"rigioco_{g}_{tag}.json"))["serie"]
    r = collections.Counter(); prev = {}
    for a, b in zip(A, B):
        for tipo, cond_b, cond_a in (("frena", b["az"] in FR, a["az"] in FR), ("emergenza", b["az"] == "emergenza", a["az"] == "emergenza")):
            if cond_b and not cond_a:
                if tipo in prev and b["t"] - prev[tipo] < 1.5:
                    prev[tipo] = b["t"]; continue
                prev[tipo] = b["t"]
                vm = min(s["v"] for s in A if b["t"] <= s["t"] <= b["t"] + 3)
                es = "ferma" if vm < 0.55 else ("passa" if vm >= 0.8 * b["v"] else "rallenta")
                r[f"{tipo}_{es}"] += 1; r[f"{tipo}_{b['reg']}"] += 1
    out[g] = dict(r)
print(json.dumps(out, indent=1, sort_keys=True))
