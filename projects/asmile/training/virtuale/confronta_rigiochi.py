#!/usr/bin/env python3
"""confronta_rigiochi.py — tabella PRIMA/DOPO di due rigiochi della catena di bordo (rigioca_corridoio_v5.py, stessa prova
171330+173452): frenate di Daniele prese su 23, episodi, emergenze, frenate in piu' al minuto, e la lista delle frenate di
Daniele PERSE dal 'dopo' che il 'prima' prendeva (le pericolose) e di quelle GUADAGNATE, per corridoio (bordo, v5).
Uso: confronta_rigiochi.py <prima.json> <dopo.json> [--md out.md]
"""
import argparse, json


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("prima"); ap.add_argument("dopo"); ap.add_argument("--md"); a = ap.parse_args()
    A, B = json.load(open(a.prima)), json.load(open(a.dopo))
    L = [f"prima: {a.prima}", f"dopo:  {a.dopo}", "",
         "| corridoio | prese /23 prima | dopo | episodi prima | dopo | emergenze prima | dopo | in piu'/min prima | dopo |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k in ("bordo", "v5"):
        x, y = A["totale"]["bordo_asmile"][k], B["totale"]["bordo_asmile"][k]
        L.append(f"| {k} | {x['prese']} | {y['prese']} | {x['episodi_in_moto']} | {y['episodi_in_moto']} | {x['emergenze']} | "
                 f"{y['emergenze']} | {x['in_piu_al_minuto']} | {y['in_piu_al_minuto']} |")
    fa = {(f["sessione"], f["video"]): f for f in A["frenate_catena_di_bordo"]}
    for k, campo in (("bordo", "presa_corridoio_bordo"), ("v5", "presa_v5")):
        L += ["", f"corridoio {k}:"]
        for f in B["frenate_catena_di_bordo"]:
            p = fa[(f["sessione"], f["video"])]
            if p[campo] and not f[campo]:
                L.append(f"  PERSA  {f['sessione'][-6:]} {f['video']} causa {f['causa_maestro']} | col corridoio v5 dopo: {f['diagnosi']} | vede: {f['asmile_vedeva']}")
            elif f[campo] and not p[campo]:
                L.append(f"  PRESA  {f['sessione'][-6:]} {f['video']} causa {f['causa_maestro']} | col corridoio v5: {f['diagnosi']} | vede: {f['asmile_vedeva']}")
    s = "\n".join(L); print(s)
    if a.md:
        open(a.md, "w").write(s + "\n")


if __name__ == "__main__":
    main()
