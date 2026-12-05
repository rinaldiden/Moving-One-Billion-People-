#!/usr/bin/env python3
"""misura_filtri_nuovo.py — punto C/D (Daniele 05/12): quanti oggetti VICINI (< 1,5 m, dentro il corridoio) della catena di bordo
spariscono coi filtri F* di regole_asmile.py, e se tra gli oggetti tolti (persone, bici, veicoli, animali, a qualsiasi distanza) ce n'e'
qualcuno che il MAESTRO (SAM 3 + stereo, fotogrammi del maestro) conferma li': stessa classe entro max(1 m, 30% d) di distanza e 1 m di
lato = possibile oggetto VERO perso. Il maestro guarda solo alcuni fotogrammi e ha i suoi errori: e' un controllo, non la verita'.
Legge ~/.asmile_seg_models/pi/runs/tempo_v5/nuovo_<sess>_<tag>.json (asmile_nuovo.py). Uscita: risultati_filtri_nuovo.json
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/misura_filtri_nuovo.py [--tag finale]
"""
import argparse, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402

MOB = {"persona": "persona", "bici": "bici", "veicolo": "veicolo", "animale": "animale"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="finale"); a = ap.parse_args()
    out = {}
    for sess in ("session_20261203_114254", "session_20261203_171330", "session_20261203_173452"):
        nv = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_{a.tag}.json")))
        _, fot, *_ = V5.leggi(sess)
        r = dict(vicini_dentro=0, vicini_tolti=0, vicini_tolti_per={}, mobili_tolti=0, mobili_tolti_con_maestro=0,
                 mobili_tolti_maestro_vicino_lt5m=0, esempi_maestro=[], salti_dist=0)
        for f, vi in zip(fot, nv["viste"]):
            m3 = [q for q in (f.get("sam3") or []) if q.get("d") is not None]
            for o in vi:
                if o.get("stop") or o.get("varco"):
                    continue
                if o["zona"] == "dentro" and o["d"] < 1.5:
                    r["vicini_dentro"] += 1
                    if not o["tenuto"]:
                        r["vicini_tolti"] += 1; r["vicini_tolti_per"][o["perche"]] = r["vicini_tolti_per"].get(o["perche"], 0) + 1
                if o["classe"] in MOB and not o["tenuto"] and o["perche"] != "F10":
                    r["mobili_tolti"] += 1
                    if "sam3" in f:
                        ok = [q for q in m3 if q["classe"] == MOB[o["classe"]] and abs(q["d"] - (o["d"] + V5.MUSO)) <= max(1.0, 0.3 * o["d"]) and abs(q["x"] - o["x"]) <= 1.0]
                        if ok:
                            r["mobili_tolti_con_maestro"] += 1; r["mobili_tolti_maestro_vicino_lt5m"] += o["d"] < 5
                            if len(r["esempi_maestro"]) < 12:
                                r["esempi_maestro"].append(dict(t_ms=f["t_ms"], classe=o["classe"], d=o["d"], filtro=o["perche"], maestro=f"{ok[0]['nome']} {ok[0]['d']} m"))
        out[sess] = r
        print(sess, {k: v for k, v in r.items() if k != "esempi_maestro"})
    json.dump(out, open(os.path.join(HERE, "risultati_filtri_nuovo.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
