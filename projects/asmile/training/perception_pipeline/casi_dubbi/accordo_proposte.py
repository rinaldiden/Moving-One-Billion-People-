#!/usr/bin/env python3
"""accordo_proposte.py — Daniele 04/12: "ogni tanto, 1 caso su 5, nascondi la proposta finche' non hai risposto: se il tasso
di accordo cala quando non vedi la proposta, sai che ti sta trascinando". Legge decisioni_daniele.jsonl (righe di
pagina_casi.py con proposta_nascosta/accordo; l'ultima riga per caso vince) e stampa l'accordo con la proposta del maestro
VISTA contro NASCOSTA. Avviso se la differenza supera SOGLIA punti con almeno MIN_NASCOSTI casi nascosti.
Uso: python3 accordo_proposte.py"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
REG = os.path.join(HERE, "decisioni_daniele.jsonl")
SOGLIA, MIN_NASCOSTI = 15, 10


def conta():
    ultimo = {}
    if os.path.exists(REG):
        for l in open(REG):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if r.get("accordo") is not None and r.get("caso_id"):
                ultimo[r["caso_id"]] = r
    g = {True: [0, 0], False: [0, 0]}                  # nascosta -> [d'accordo, totale]
    for r in ultimo.values():
        x = g[bool(r.get("proposta_nascosta"))]; x[0] += bool(r["accordo"]); x[1] += 1
    return g


def riassunto():
    g = conta()
    pc = lambda x: f"{100 * x[0] / x[1]:.0f}% (n={x[1]})" if x[1] else "- (n=0)"
    t = f"Accordo con la proposta del maestro: vista {pc(g[False])}, nascosta {pc(g[True])}"
    if g[True][1] >= MIN_NASCOSTI and g[False][1]:
        diff = 100 * g[False][0] / g[False][1] - 100 * g[True][0] / g[True][1]
        if diff > SOGLIA:
            t += f" — ATTENZIONE: {diff:.0f} punti in piu' quando la vedi: il maestro ti sta trascinando"
    elif g[True][1] < MIN_NASCOSTI:
        t += f" (servono almeno {MIN_NASCOSTI} casi nascosti per dirlo)"
    return t


if __name__ == "__main__":
    print(riassunto())
