#!/usr/bin/env python3
"""riconta_serie.py — RICONTA una versione gia' rigiocata (serie salvate nuovo_<sess>_<tag>.json) con le frenate di Daniele di OGGI.

Perche' (10/12 mattina): le risposte di Daniele ai casi 102 (solo allerta) e 103 (sosta volontaria per un caffe') tolgono due frenate
dal conteggio (esclusioni_daniele.py, usi solo_allerta / sosta_volontaria). Per confrontare v1.1, v1.2 di ieri e v1.2 di oggi sullo
STESSO metro non si rigioca niente: si rimisurano le serie gia' salvate con V5.misura (stessa presa: frena da 2 s prima a 0,5 s dopo
l'inizio della frenata di Daniele; stesse frenate in piu').
Uscita: training/virtuale/risultati_asmile_nuovo_<tag>_riconta.json (stesso formato di asmile_nuovo: sessioni.<s>.dopo,
frenate_daniele, in_piu_dopo, regole_per_frenata; totale.dopo).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/riconta_serie.py v1_1 v1_2_v12c
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import asmile_nuovo as AN                  # noqa: E402
import rigioca_corridoio_v5 as V5          # noqa: E402
import rigioca_moto_relativo as RG         # noqa: E402
import regole_asmile as RA                 # noqa: E402
import congela_v1_1 as C11                 # noqa: E402


def riconta(tag):
    ris = dict(_nota=f"riconta_serie.py: serie nuovo_<sess>_{tag}.json rimisurate con le frenate di Daniele di oggi (esclusioni del "
                     "registro, anche solo_allerta e sosta_volontaria del 10/12). Niente rigioco.", sessioni={})
    tot = dict(frenate_daniele=0, prese=0, episodi_in_moto=0, emergenze=0, in_piu=0, minuti_in_moto=0.0)
    for s in C11.SESS:
        testa, fot, ev, tf, _, _, _ = V5.leggi(s)
        r = json.load(open(os.path.join(V5.RUN, f"nuovo_{s}_{tag}.json")))
        ser, t0v = r["serie"], testa["t0_ms"] / 1000.0
        minuti = len(ser) * 0.2 / 60
        m, pr, inp = V5.misura(AN.a_stati(ser), ev, tf, t0v, minuti)
        fren = []
        for x in ev:
            tt = x["t_ms"] / 1000
            w = [q for q in ser if tt - RG.ANTICIPO_S <= q[0] <= tt + RG.TOLL_S and q[2] in AN.FRENA]
            fren.append(dict(video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}", v0_kmh=round(x["v0_kmh"], 1),
                             causa=x["causa"], dopo="SI" if w else "NO",   # come asmile_nuovo (il numero "prese" resta quello di V5.misura)
                             dopo_regola=(f"{w[0][2]} [{w[0][3]}] {w[0][4][:60]}" if w else "")))
        rpf = {k: sum(1 for e in inp if e["motivo"].startswith(k + " ")) for k in [t[0] for t in RA.TABELLA]}
        ris["sessioni"][s] = dict(dopo=m, frenate_daniele=fren, in_piu_dopo=inp, regole_per_frenata={k: v for k, v in rpf.items() if v})
        for k in ("frenate_daniele", "prese", "episodi_in_moto", "emergenze", "in_piu"):
            tot[k] += m[k]
        tot["minuti_in_moto"] = round(tot["minuti_in_moto"] + minuti, 1)
    tot["in_piu_al_minuto"] = round(tot["in_piu"] / max(tot["minuti_in_moto"], 1e-6), 2)
    ris["totale"] = dict(dopo=tot)
    out = os.path.join(HERE, f"risultati_asmile_nuovo_{tag}_riconta.json")
    json.dump(ris, open(out, "w"), indent=1, ensure_ascii=False)
    print(tag, tot, "->", out)


if __name__ == "__main__":
    for t in sys.argv[1:]:
        riconta(t)
