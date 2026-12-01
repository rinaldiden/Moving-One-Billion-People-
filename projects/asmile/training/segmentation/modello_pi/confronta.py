#!/usr/bin/env python3
"""confronta.py — un allenamento NUOVO del modello Pi contro quello IN USO, sullo stesso test fisso (sessioni 'prova' di
split.json, mai viste in allenamento). Daniele 01/12: il modello si aggiorna coi giri e le regole nuove, ma solo se non peggiora.

Verdetto:
  MEGLIO / UGUALE -> si puo' esportare e provare sul Pi (la prova su strada la decide Daniele);
  PEGGIO          -> se la media delle 12 macro cala di piu' di 0,02, o una macro che conta per frenare
                     (persona, linea_stop, ostacolo, strada, veicolo, marciapiede_cordolo) cala di piu' di 0,03.
Scrive <nuovo>/confronto.json. Codice di uscita 0 = MEGLIO/UGUALE, 1 = PEGGIO.
Uso: confronta.py <run_in_uso> <run_nuovo>     (cartelle in ~/.asmile_seg_models/pi/runs/)
"""
import json, os, sys

CONTANO = ("persona", "linea_stop", "ostacolo", "strada", "veicolo", "marciapiede_cordolo")
TOL_MEDIA, TOL_MACRO = 0.02, 0.03


def leggi(run):
    r = json.load(open(os.path.join(run, "risultati.json")))
    p = r["prova_asmile-001"]
    return dict(media=p["macro"]["miou_presenti"], macro=p["macro"]["per_classe"], miou61=p["miou_presenti"])


def main():
    vecchio, nuovo = sys.argv[1], sys.argv[2]
    a, b = leggi(vecchio), leggi(nuovo)
    peggio = []
    if b["media"] < a["media"] - TOL_MEDIA:
        peggio.append(f"media macro {a['media']:.3f} -> {b['media']:.3f}")
    righe = []
    for m in a["macro"]:
        va, vb = a["macro"].get(m), b["macro"].get(m)
        d = None if va is None or vb is None else vb - va
        righe.append((m, va, vb, d))
        if m in CONTANO and d is not None and d < -TOL_MACRO:
            peggio.append(f"{m} {va:.3f} -> {vb:.3f}")
    verdetto = "PEGGIO" if peggio else ("MEGLIO" if b["media"] > a["media"] + 0.005 else "UGUALE")
    f = lambda v: "  -  " if v is None else f"{v:.3f}"
    print(f"{'macro':22s} {'in uso':>7s} {'nuovo':>7s}  diff")
    for m, va, vb, d in righe:
        print(f"{m:22s} {f(va):>7s} {f(vb):>7s}  {'' if d is None else f'{d:+.3f}'}{'  <-- conta' if m in CONTANO else ''}")
    print(f"{'MEDIA 12 macro':22s} {a['media']:7.3f} {b['media']:7.3f}  {b['media'] - a['media']:+.3f}")
    print(f"{'media 61 classi':22s} {a['miou61']:7.3f} {b['miou61']:7.3f}  {b['miou61'] - a['miou61']:+.3f}")
    print("VERDETTO:", verdetto, ("(" + "; ".join(peggio) + ")") if peggio else "")
    json.dump(dict(in_uso=vecchio, nuovo=nuovo, verdetto=verdetto, peggio=peggio, media=[a["media"], b["media"]],
                   macro={m: [va, vb] for m, va, vb, _ in righe}), open(os.path.join(nuovo, "confronto.json"), "w"), indent=1)
    sys.exit(1 if peggio else 0)


if __name__ == "__main__":
    main()
