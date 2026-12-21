#!/usr/bin/env python3
"""valida_decisioni_maestro.py — un perché del maestro diventa LEZIONE solo se è provato (D066, 21/12/2026).

Il doppio a Daniele (21/12 21:00): «con D065 il maestro prende come regola che, se non hai frenato, un motivo c'era, e va a cercarlo.
Così le volte in cui hai solo mancato un ostacolo o eri distratto diventano comportamento da imparare. Darei al maestro anche la
risposta "nessun motivo trovato, chiedo a Daniele". Altrimenti si inventa i perché.»

Ogni riga di decisioni_maestro.jsonl riceve 'stato_prova':
  confermata   -> si può usare per allenare e per i test: fiducia >= 0,8, almeno 2 prove INDIPENDENTI fra percorso vero, segmentazione,
                  fotogramma guardato, stereo, risposta di Daniele; e se il freno di Asmile frenava già (servo > 20 gradi) il fatto che
                  Daniele non abbia frenato non conta come prova: serve il percorso vero o una risposta di Daniele.
  probabile    -> NON è un'etichetta: resta un avviso, si chiede a Daniele una volta per GRUPPO (stesso posto, stesso motivo).
  da_chiedere  -> "nessun motivo trovato": va a Daniele (anche decisione == 'nessun_motivo_trovato').
Uso: python3 valida_decisioni_maestro.py [--scrivi]   (senza --scrivi mostra soltanto i conti)
Chi allena o testa legge SOLO le righe 'confermata' (vedi test_valida_decisioni.py).
"""
import json, os, re, sys
from collections import Counter

QUI = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(QUI, "decisioni_maestro.jsonl")
TIPI = {"percorso": r"percorso vero|traiettoria vera", "segmentazione": r"segmentazione", "fotogramma": r"fotogramm[ai] .*guardat",
        "stereo": r"stereo|disparit", "daniele": r"risposta di daniele|daniele ha risposto|D064|«"}
SERVO = re.compile(r"servo max ([\d.]+)")


def stato(d):
    if d.get("decisione") == "nessun_motivo_trovato":
        return "da_chiedere", "nessun motivo trovato"
    prove = " ".join(d.get("prove") or []).lower() + " " + (d.get("spiegazione") or "").lower()
    tipi = {k for k, rx in TIPI.items() if re.search(rx, prove, re.I)}
    m = SERVO.search(prove); freno_asmile = bool(m and float(m.group(1)) > 20)
    if len(tipi) < 2:
        return "da_chiedere", f"prove indipendenti insufficienti ({sorted(tipi)})"
    if freno_asmile and not ({"percorso", "daniele"} & tipi):
        return "probabile", "Asmile frenava già: il non-frenare di Daniele non prova niente, manca percorso vero o risposta"
    if (d.get("fiducia") or 0) < 0.8:
        return "probabile", f"fiducia {d.get('fiducia')} sotto 0,8"
    return "confermata", f"prove {sorted(tipi)}" + (" (Asmile frenava già)" if freno_asmile else "")


def main():
    righe = [json.loads(l) for l in open(FILE) if l.strip()]
    c, gruppi = Counter(), Counter()
    for d in righe:
        d["stato_prova"], d["stato_perche"] = stato(d)
    # 21/12 D067: si conta solo l'ULTIMA riga per caso (il registro si aggiunge soltanto: le righe nuove superano le vecchie);
    # prima le righe di correzione contavano due volte e i gruppi mostrati a Daniele erano gonfiati (16:55 manovra 11 invece di 8)
    ultime = {d.get("caso_id") or id(d): d for d in righe}
    for d in ultime.values():
        c[d["stato_prova"]] += 1
        if d["stato_prova"] != "confermata":
            gruppi[(d.get("sessione"), d.get("gruppo") or d.get("motivo"))] += 1
    print(dict(c), "| gruppi da chiedere a Daniele:", len(gruppi))
    if "--scrivi" in sys.argv:
        with open(FILE + ".tmp", "w") as fh:
            for d in righe:
                fh.write(json.dumps(d, ensure_ascii=False) + "\n")
        os.replace(FILE + ".tmp", FILE)


if __name__ == "__main__":
    main()
