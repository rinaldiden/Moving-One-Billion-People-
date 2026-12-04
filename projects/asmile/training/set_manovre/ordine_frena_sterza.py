#!/usr/bin/env python3
"""ordine_frena_sterza.py — Daniele 04/12: "dobbiamo capire meglio come agire: cosa azionare prima. lo vediamo dalle mie
sessioni 001 e lo decidiamo a tavolino". Dalle manovre di Daniele su #001 (set_manovre.csv: frenate e sterzate dai sensori,
stesso orologio t_ms dello stesso file sensori) conta cosa fa PRIMA: frena e basta, sterza e basta, frena poi sterza,
sterza poi frena, insieme (inizi entro INSIEME_S). Due manovre sono la stessa reazione se gli inizi distano <= FINESTRA_S.
Separa le reazioni a un ostacolo/oggetto (perche' ostacolo_traiettoria / persona_bici, dalle risposte di Daniele e dal maestro)
dal resto (curve, stop, frenate senza perche'). Uso: python3 training/set_manovre/ordine_frena_sterza.py [--json out.json]"""
import argparse, collections, csv, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
SET = os.path.join(HERE, "set_manovre.csv")
FINESTRA_S, INSIEME_S = 3.0, 0.3
OSTACOLO = {"ostacolo_traiettoria", "persona_bici"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--json"); a = ap.parse_args()
    R = [r for r in csv.DictReader(open(SET)) if r["unita"] == "asmile-001" and r["chi"] == "Daniele" and r["tipo"] in ("frenata", "sterzata")]
    per_file = collections.defaultdict(list)
    for r in R:
        per_file[r["file_sensori"]].append(dict(t=int(r["t_ms"]) / 1000, tipo=r["tipo"], perche=r.get("perche") or "",
                                                sess=r.get("sessione_video") or r.get("sessione") or "", frame=r.get("frame"),
                                                v0=r.get("v0_kmh"), dur=r.get("durata_s")))
    reazioni = []
    for f, ev in per_file.items():
        ev.sort(key=lambda e: e["t"]); usati = set()
        for i, e in enumerate(ev):
            if i in usati:
                continue
            grp = [i] + [j for j in range(i + 1, len(ev)) if ev[j]["t"] - e["t"] <= FINESTRA_S and j not in usati]
            usati.update(grp); g = [ev[j] for j in grp]
            tipi = [x["tipo"] for x in g]
            if "frenata" in tipi and "sterzata" in tipi:
                tf = min(x["t"] for x in g if x["tipo"] == "frenata"); ts = min(x["t"] for x in g if x["tipo"] == "sterzata")
                ordine = "insieme" if abs(tf - ts) <= INSIEME_S else ("frena_poi_sterza" if tf < ts else "sterza_poi_frena")
            else:
                ordine = "frena_e_basta" if "frenata" in tipi else "sterza_e_basta"
            perche = {x["perche"] for x in g if x["perche"]}
            reazioni.append(dict(file=os.path.basename(f), t=round(e["t"], 1), ordine=ordine, ostacolo=bool(perche & OSTACOLO),
                                 perche=sorted(perche), sessione=next((x["sess"] for x in g if x["sess"]), ""),
                                 frame=next((x["frame"] for x in g if x["frame"]), ""), v0_kmh=e["v0"]))
    out = {}
    for chi, sel in (("tutte", reazioni), ("davanti_a_ostacolo_o_oggetto", [x for x in reazioni if x["ostacolo"]])):
        c = collections.Counter(x["ordine"] for x in sel)
        es = {k: [dict(sessione=x["sessione"], frame=x["frame"], file=x["file"], t_ms=int(x["t"] * 1000), perche=x["perche"])
                  for x in sel if x["ordine"] == k][:4] for k in c}
        out[chi] = dict(n=len(sel), conteggi=dict(c.most_common()), esempi=es)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if a.json:
        json.dump(dict(out, reazioni=reazioni), open(a.json, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
