#!/usr/bin/env python3
"""confronto_asmile_0612.py — tabella PRIMA (policy di oggi) / IERI (Asmile nuovo del 05/12) / OGGI (06/12, parametri congelati in
parametri_congelati_20261206.json) sui giri di taratura (114254, 171330, 173452) e sul giro di PROVA PULITO 151327, con due modi di
contare le frenate di Asmile: 'ogni' = ogni azione che frena (rallenta, frena_dolce, stop_linea, emergenza: come asmile_nuovo.py) e
'forti' = senza 'rallenta' (piu' vicino alla policy di prima, che conta solo STOP/EMERGENZA). Legge le serie gia' rigiocate
(~/.asmile_seg_models/pi/runs/tempo_v5/nuovo_<sess>_<tag>.json). Uscita: training/virtuale/confronto_asmile_0612.json + stampa.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5   # noqa: E402
import asmile_nuovo as AN           # noqa: E402

GIRI = {"session_20261203_114254": ("finale", "dopo0612"), "session_20261203_171330": ("finale", "dopo0612"),
        "session_20261203_173452": ("finale", "dopo0612"), "session_20261201_151327": ("ieri", "prova151327")}


def stati(ser, forti):
    fr = ("frena_dolce", "stop_linea", "emergenza") if forti else AN.FRENA
    return [(x[0], x[1], "EMERGENZA" if x[2] == "emergenza" else ("STOP" if x[2] in fr else "NORMALE"), False, f"{x[3]} {x[4]}", x[3]) for x in ser]


def main():
    out = {}
    for sess, (t_ieri, t_oggi) in GIRI.items():
        testa, fot, ev, tf, *_ = V5.leggi(sess); t0v = testa["t0_ms"] / 1000.0; minuti = len(fot) * 0.2 / 60
        r = dict(minuti_in_moto=round(minuti, 1), frenate_daniele=len(ev))
        m, _, _ = V5.misura(AN.prima(sess), ev, tf, t0v, minuti); r["prima"] = {k: m[k] for k in ("prese", "emergenze", "in_piu", "in_piu_al_minuto")}
        for nome, tag in (("ieri", t_ieri), ("oggi", t_oggi)):
            ser = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_{tag}.json")))["serie"]
            for modo in ("ogni", "forti"):
                m, pr, _ = V5.misura(stati(ser, modo == "forti"), ev, tf, t0v, minuti)
                r[f"{nome}_{modo}"] = {k: m[k] for k in ("prese", "emergenze", "in_piu", "in_piu_al_minuto")}
        out[sess] = r
        print(sess, json.dumps(r))
    json.dump(out, open(os.path.join(HERE, "confronto_asmile_0612.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
