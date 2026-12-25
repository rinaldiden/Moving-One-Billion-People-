#!/usr/bin/env python3
"""richieste.py — registro di OGNI richiesta di Daniele al capo, con lo stato (Daniele 24/12: «di quello che ti dico non devi perdere
una singola parola! ogni volta verifica se hai eseguito, salvato o passato all'agente giusto»).

Errore che lo ha fatto nascere: il 23/12 Daniele ha dato la password del router per prenotare l'IP del Pi; il capo non l'ha fatto e il
24/12 #001 e' sparito dalla rete due volte (mock e deploy fermi). Una richiesta senza riga qui e' persa: il capo, a fine di ogni giro e
prima di dire «fatto», lancia `richieste.py aperte` e risponde di ognuna.

Uso:
  richieste.py nuova "<parole di Daniele>" --cosa "<cosa va fatto>" [--chi <agente>]
  richieste.py stato <id> fatto|passato|salvato|aperta|annullata --prova "<file, comando o esito che lo dimostra>"
  richieste.py aperte            # elenco di tutto cio' che non e' fatto (uscita 1 se ce n'e')
"""
import argparse
import json
import os
import sys
import time

REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "richieste_daniele.jsonl")
CHIUSI = ("fatto", "annullata")


def carica():
    if not os.path.exists(REG):
        return {}
    righe = {}
    for l in open(REG, encoding="utf-8"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        righe.setdefault(d["id"], {}).update(d)
    return righe


def scrivi(d):
    with open(REG, "a", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    n = sp.add_parser("nuova"); n.add_argument("parole"); n.add_argument("--cosa", required=True); n.add_argument("--chi", default="capo")
    s = sp.add_parser("stato"); s.add_argument("id"); s.add_argument("stato", choices=("fatto", "passato", "salvato", "aperta", "annullata"))
    s.add_argument("--prova", required=True)
    sp.add_parser("aperte")
    a = ap.parse_args()
    r = carica()
    t = time.strftime("%Y-%m-%d %H:%M")
    if a.cmd == "nuova":
        i = "R%03d" % (len(r) + 1)
        scrivi(dict(id=i, t=t, parole=a.parole, cosa=a.cosa, chi=a.chi, stato="aperta", prova=""))
        print(i)
    elif a.cmd == "stato":
        if a.id not in r:
            sys.exit("id sconosciuto: " + a.id)
        if a.stato == "fatto" and not a.prova.strip():
            sys.exit("«fatto» senza prova non vale")
        scrivi(dict(id=a.id, t_stato=t, stato=a.stato, prova=a.prova))
        print(a.id, a.stato)
    else:
        aperte = [d for d in r.values() if d.get("stato") not in CHIUSI]
        for d in aperte:
            print("%s [%s] %s -> %s (%s) %s" % (d["id"], d["stato"], d["parole"][:90], d["cosa"][:90], d.get("chi"), d.get("prova", "")[:60]))
        print("aperte: %d" % len(aperte))
        sys.exit(1 if aperte else 0)


if __name__ == "__main__":
    main()
