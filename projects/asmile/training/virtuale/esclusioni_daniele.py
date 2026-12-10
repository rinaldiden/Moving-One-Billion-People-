#!/usr/bin/env python3
"""esclusioni_daniele.py — frenate "di Daniele" da NON contare nel rigioco e nelle metriche, lette dal REGISTRO delle sue decisioni
(training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl), in generale (non per un giro solo).

Una riga del registro esclude una frenata se ha sessione + frenata ("mm:ss.s" del video) e un uso fra USI_ESCLUSI:
  solo_freno_come : frenata di PROVA (es. bici lanciata contro il muro apposta, correzione 27): fuori dal conteggio e dal perche',
                    resta solo per COME si frena
  non_daniele     : frenata del modello/limiter, non di Daniele (correzione 28): fuori
  sosta_volontaria: Daniele si ferma per sua volonta' (caffe', negozio): Asmile non deve frenare li' (lo fara' solo a destinazione col
                    percorso A->B). Caso 103 del 10/12 (151327 08:42.1): fuori dal conteggio delle prese
  solo_allerta    : Daniele ha frenato, ma dice che Asmile deve solo tenere d'occhio (caso 102 del 10/12, 171330 09:20.6): fuori
Se per la stessa frenata ci sono piu' righe vale l'ULTIMA (Daniele puo' cambiare idea).
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.abspath(os.path.join(HERE, "..", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl"))
USI_ESCLUSI = ("solo_freno_come", "non_daniele", "sosta_volontaria", "solo_allerta")
TOLL_S = 0.6


def _sec(mmss):
    m, s = str(mmss).split(":")
    return int(m) * 60 + float(s)


def esclusioni(sess, registro=REGISTRO):
    """-> {t_video_s: dict(uso, motivo, quando)} delle frenate escluse per questa sessione (ultima decisione vince)."""
    out = {}
    if not os.path.exists(registro):
        return out
    for l in open(registro):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("sessione") != sess or not d.get("frenata"):
            continue
        try:
            t = round(_sec(d["frenata"]), 1)
        except (ValueError, TypeError):
            continue
        usi = [u for u in str(d.get("uso", "")).split("+")]
        out[t] = dict(uso=d.get("uso"), motivo=d.get("motivo") or d.get("nota"), quando=d.get("quando"), esclusa=any(u in USI_ESCLUSI for u in usi))
    return {t: v for t, v in out.items() if v["esclusa"]}


def filtra_frenate(sess, ev, registro=REGISTRO):
    """ev: frenate (dict con t_video_s) -> (tenute, escluse con il motivo)."""
    esc = esclusioni(sess, registro)
    ten, fuori = [], []
    for x in ev:
        m = [v for t, v in esc.items() if abs(t - x["t_video_s"]) <= TOLL_S]
        if m:
            fuori.append(dict(video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}", uso=m[0]["uso"], motivo=m[0]["motivo"]))
        else:
            ten.append(x)
    return ten, fuori


if __name__ == "__main__":
    import sys
    for s in sys.argv[1:]:
        print(s, esclusioni(s))
