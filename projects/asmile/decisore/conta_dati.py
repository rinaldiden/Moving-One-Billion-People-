#!/usr/bin/env python3
"""conta_dati.py (26/12) -- quanti dati VERI ha il decisore: giri, giorni, decisioni in moto, bersagli validi, casi rari per classe
(dagli st della catena 1.3.0, banco intatto escluso dai conteggi per regola ma contato come passi), + fonti della fase B.
Uso: ~/.asmile_depth_venv/bin/python decisore/conta_dati.py  -> decisore/conta_dati_<data>.json"""
import collections, json, os, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import dataset as D   # noqa: E402

ASM = os.path.dirname(QUI)
PERSONE = ("persona", "pedone", "bici", "ciclista")
VEICOLI = ("veicolo", "auto", "camion", "bus", "furgone")


def rari(st, dec):
    """classi di casi rari del passo (piu' di una possibile)"""
    out = set(); a = dec.get("azione"); r = dec.get("regola") or "-"
    if a == "emergenza":
        out.add("emergenza")
    if a == "stop_linea" or r == "L1":
        out.add("stop")
    for o in st.get("oggetti") or ():
        c = (o.get("classe") or "").lower(); d = o.get("d") or 99; dentro = (o.get("xr0") or 9) < 0.65 and (o.get("xr1") or -9) > -0.65
        if any(p in c for p in PERSONE) and d < 6 and dentro:
            out.add("persona_vicina_nel_corridoio")
        if any(p in c for p in VEICOLI) and d < 10 and (o.get("xr0") or 9) < 0.3 and (o.get("xr1") or -9) > -0.3:
            out.add("veicolo_al_centro")
    if a in ("frena_dolce", "stop_linea", "emergenza"):
        out.add("frenata")
    if a == "sterzo_correzione":
        out.add("sterzata")
    return out


def main():
    import gzip, pickle
    intatti = D.banco_intatto()
    R = dict(sessioni={}, totale=collections.Counter(), rari=collections.Counter(), rari_giorni=collections.defaultdict(set),
             rari_validi=collections.Counter(), episodi=collections.Counter())
    ok_r = D.regole_dentro("v130")
    for s in D.sessioni():
        g = D.giorno(s)
        d = pickle.load(gzip.open(os.path.join(D.ST_DIR, f"{s}.pkl.gz"), "rb")); recs = d["recs"]
        moto = [r for r in recs if r["v"] > 1.0 and not r["st"].get("ferma")]
        R["sessioni"][s] = dict(giorno=g, passi=len(recs), in_moto=len(moto), s_moto=round(len(moto) * 0.2), intatto=g in intatti,
                                albero=os.path.basename(d["meta"].get("albero", "")))
        R["totale"]["passi"] += len(recs); R["totale"]["in_moto"] += len(moto)
        if g in intatti:
            R["totale"]["in_moto_banco_intatto"] += len(moto); continue
        prev = set()
        for r in moto:
            dec = r["dec"]["v130"]; reg = dec.get("regola") or "-"
            valido = reg in ok_r
            R["totale"]["validi"] += valido
            q = rari(r["st"], dec)
            for c in q:
                R["rari"][c] += 1; R["rari_giorni"][c].add(g); R["rari_validi"][c] += valido
                if c not in prev:
                    R["episodi"][c] += 1                     # episodio = passi consecutivi della stessa classe
            prev = q
    R["rari_giorni"] = {k: sorted(v) for k, v in R["rari_giorni"].items()}
    # fase B
    cd = os.path.join(ASM, "training/perception_pipeline/casi_dubbi")
    M = [json.loads(l) for l in open(os.path.join(cd, "decisioni_maestro.jsonl")) if l.strip()]
    Dn = [json.loads(l) for l in open(os.path.join(cd, "decisioni_daniele.jsonl")) if l.strip()]
    R["fase_B"] = dict(decisioni_maestro=len(M), maestro_per_decisione=dict(collections.Counter(x.get("decisione") for x in M)),
                       maestro_giri=len({x.get("sessione") for x in M}), decisioni_daniele=len(Dn), daniele_giri=len({x.get("sessione") for x in Dn}))
    out = {k: (dict(v) if isinstance(v, collections.Counter) else v) for k, v in R.items()}
    json.dump(out, open(os.path.join(QUI, "conta_dati_20261226.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in out.items() if k != "sessioni"}, indent=1, ensure_ascii=False))
    print("giri:", len(out["sessioni"]), "con moto:", sum(1 for v in out["sessioni"].values() if v["in_moto"] > 0),
          "giorni:", sorted({v["giorno"] for v in out["sessioni"].values()}))


if __name__ == "__main__":
    main()
