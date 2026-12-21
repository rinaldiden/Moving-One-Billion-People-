#!/usr/bin/env python3
"""giudica.py — CRITERIO "NETTAMENTE MIGLIORE" della rete intera (scritto PRIMA di guardare gli esami, 21/12 ~18:40; Daniele:
«DEVE uscire NETTAMENTE MIGLIORE di quella che ci gira ora»). Tutto deve valere, se no NON e' candidata:
  C1 cordolo nel parchetto: somiglianza al maestro >= 0,75 (in uso 0,54); pezzi visti >= 0,60 (in uso 0,50);
     cordoli inventati davanti <= in uso.
  C2 mIoU contro il maestro per MACRO-classe (valuta_rete.MACRO: una convenzione di nome diversa, es. 'veicolo' contro 'auto',
     non conta) piu' alta su OGNI gruppo d'esame (parchetto, 16/12 17:00, 19/12 notte) con l'intervallo al 95% della differenza
     tutto sopra zero, e in media >= +0,03. (La mIoU per classe esatta si riporta, non decide.)
  C3 nessuna classe di sicurezza peggiore oltre il rumore su nessun gruppo d'esame (intervallo al 95% tutto sotto zero E calo
     > 0,02): persona, veicolo, bici, palo, albero, muri, cordolo, marciapiede, strisce, linea di stop, semaforo.
  C4 ostacoli inventati nel corridoio davanti: non piu' di in uso su ogni gruppo d'esame.
  C5 banco stop (ALZATO il 21/12 ~19:10, D062 «vederli tutti», PRIMA di ogni esame): stop presi sul giro 11/12 (10 veri)
     >= in uso + 3 (in uso 2 -> almeno 5 su 10), zebratura 14:44:58 non presa, fotogrammi con stop falso davanti sul banco fisso
     <= in uso (3). Obiettivo D062 (si riporta, non decide qui): >= 7 su 10.
  C6 tempo sul Mac (1 thread, p50 e p99) entro +-5% di in uso (poi misura sul Pi prima della firma).
Uso: giudica.py <dir del risultato>   (legge valuta_rete.json, stop.json, ms.json; scrive verdetto.json)"""
import json, os, sys

D = sys.argv[1]
V = json.load(open(os.path.join(D, "valuta_rete.json"))); S = json.load(open(os.path.join(D, "stop.json"))); M = json.load(open(os.path.join(D, "ms.json")))
esami = [g for g in V if g != "controllo"]
c = {}
p = V["esame_parco"]
c["C1"] = dict(ok=p["nuova"]["cordolo"]["iou_maestro"] >= 0.75 and p["nuova"]["cordolo"]["pezzi"] >= 0.60
               and p["nuova"]["cordolo"]["inventati"] <= p["in_uso"]["cordolo"]["inventati"],
               nuova=p["nuova"]["cordolo"], in_uso=p["in_uso"]["cordolo"])
dm = [(g, V[g]["differenze"]["miou_macro"], V[g]["nuova"]["miou_macro"] - V[g]["in_uso"]["miou_macro"]) for g in esami]
c["C2"] = dict(ok=all(x[1] and x[1][0] > 0 for x in dm) and sum(x[2] for x in dm) / len(dm) >= 0.03, gruppi=dm)
peggio = []
for g in esami:
    for n, iv in V[g]["differenze"]["sicurezza"].items():
        a, b = V[g]["nuova"]["sicurezza"][n], V[g]["in_uso"]["sicurezza"][n]
        if iv and a is not None and b is not None and iv[1] < 0 and (a - b) < -0.02:
            peggio.append((g, n, round(b, 3), round(a, 3), iv))
c["C3"] = dict(ok=not peggio, peggiori=peggio)
c["C4"] = dict(ok=all(V[g]["nuova"]["ostacoli_inventati"] <= V[g]["in_uso"]["ostacoli_inventati"] for g in esami),
               gruppi={g: (V[g]["in_uso"]["ostacoli_inventati"], V[g]["nuova"]["ostacoli_inventati"]) for g in esami})
c["C5"] = dict(ok=S["nuova"]["giro_presi"] >= S["in_uso"]["giro_presi"] + 3 and not S["nuova"]["zebratura"]
               and S["nuova"]["fisso_falsi_corridoio"] <= S["in_uso"]["fisso_falsi_corridoio"], **S)
c["C6"] = dict(ok=abs(M["nuova"]["p50"] / M["in_uso"]["p50"] - 1) <= 0.05 and abs(M["nuova"]["p99"] / M["in_uso"]["p99"] - 1) <= 0.05, **M)
ver = dict(criteri=c, passa=all(v["ok"] for v in c.values()),
           obiettivo_D062_stop=dict(presi=S["nuova"]["giro_presi"], su=10, raggiunto=S["nuova"]["giro_presi"] >= 7))
ver["verdetto"] = ("CANDIDATA (passa tutti i criteri): riga IN PROVA, palla ad asmile-bordo-misura, misura sul Pi, firma di Daniele"
                   if ver["passa"] else "NON candidata: non passa " + ", ".join(k for k, v in c.items() if not v["ok"]))
json.dump(ver, open(os.path.join(D, "verdetto.json"), "w"), indent=1, ensure_ascii=False, default=str)
print(ver["verdetto"])
for k, v in c.items():
    print(k, "OK" if v["ok"] else "NO")
