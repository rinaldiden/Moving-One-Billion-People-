#!/usr/bin/env python3
"""confronta.py — un allenamento NUOVO del modello Pi contro quello IN USO, sullo stesso test fisso (sessioni 'prova' di
split.json, mai viste in allenamento). Daniele 01/12: il modello si aggiorna coi giri e le regole nuove, ma solo se non peggiora.

Verdetto:
  MEGLIO / UGUALE -> si puo' esportare e provare sul Pi (la prova su strada la decide Daniele);
  PEGGIO          -> se la media delle 12 macro cala di piu' di 0,02, o una macro che conta per frenare
                     (persona, linea_stop, ostacolo, strada, veicolo, marciapiede_cordolo) cala di piu' di 0,03 (persona: 0,01),
                     o cala di piu' di 0,03 il richiamo del pericolo nel corridoio / degli stop di Daniele (metriche_sicurezza.py).
Scrive <nuovo>/confronto.json. Codice di uscita 0 = MEGLIO/UGUALE, 1 = PEGGIO.
Uso: confronta.py <run_in_uso> <run_nuovo>     (cartelle in ~/.asmile_seg_models/pi/runs/)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CONTANO = ("persona", "linea_stop", "ostacolo", "strada", "veicolo", "marciapiede_cordolo")
TOL_MEDIA, TOL_MACRO = 0.02, 0.03
TOL_PERSONA = 0.01      # 02/12: ohem30 passava MEGLIO con persona 0,246 -> 0,218; e' la classe piu' debole e quella che conta di piu'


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
        if m in CONTANO and d is not None and d < -(TOL_PERSONA if m == "persona" else TOL_MACRO):
            peggio.append(f"{m} {va:.3f} -> {vb:.3f}")
    # misure di sicurezza (metriche_sicurezza.py, 02/12): richiamo del pericolo nel corridoio sul test fisso e sugli eventi veri
    try:
        import metriche_sicurezza as MS
        sa = json.load(open(os.path.join(vecchio, "sicurezza.json"))) if os.path.exists(os.path.join(vecchio, "sicurezza.json")) else MS.valuta(vecchio)
        sb = MS.valuta(nuovo)
        for nome, ka, kb in (("richiamo pericolo nel corridoio (test fisso)", sa["fotogramma_pericolo_corridoio"]["richiamo"], sb["fotogramma_pericolo_corridoio"]["richiamo"]),
                             ("stop di Daniele visti", sa.get("eventi_veri", {}).get("stop_daniele", {}).get("visti"), sb.get("eventi_veri", {}).get("stop_daniele", {}).get("visti"))):
            print(f"{nome:44s} {ka}  ->  {kb}")
            if ka is not None and kb is not None and kb < ka - TOL_MACRO:
                peggio.append(f"{nome} {ka} -> {kb}")
        fa, fb = sa["fotogramma_pericolo_corridoio"]["falsi_allarmi"], sb["fotogramma_pericolo_corridoio"]["falsi_allarmi"]
        print(f"{'falsi allarmi nel corridoio (test fisso)':44s} {fa}  ->  {fb}")
    except Exception as e:
        print("misure di sicurezza non calcolate:", e)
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
