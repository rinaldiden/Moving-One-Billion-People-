#!/usr/bin/env python3
"""valida_pavimento.py -- il pavimento contro la REALTA' dei giri (non contro le regole): per ogni passo in cui il pavimento scatta e le regole
(v1221) stanno sotto, tipo di caso e ESITO nel giro vero:
  fermato  = nei 6 s dopo la bici si ferma (v < 0,3) PRIMA di aver percorso la distanza dell'oggetto (l'ostacolo c'era davvero)
  passato  = nei 6 s dopo la ruota ha fatto >= d + 1 m: la bici e' passata dove diceva l'oggetto (o l'ha schivato di lato: LIMITE SUPERIORE dei falsi)
  incerto  = il resto
(distanza percorsa = integrale della velocita' ruota a 5 Hz; la guida e' quella vera di Daniele con le regole 1.2.x accese.)
Tipi: muro_dentro (struttura/statico, dritto), muro_lato (struttura/statico/vetro, di lato o centro fuori asse), curva (|k| >= 0,05), persona, veicolo, altro.
Scrive decisore/pavimento_casi.json (>= 50 casi per tipo se esistono, con sessione e t per riguardarli sul video) e stampa i conteggi.
Uso: ~/.asmile_depth_venv/bin/python decisore/valida_pavimento.py [--versione-pav v1|v2]   (v1 = pavimento della prima consegna, per il confronto)"""
import argparse, collections, gzip, json, os, pickle, sys
import numpy as np
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import dataset as D, pavimento as PV, versioni as VV   # noqa: E401,E402

K_ARCO = PV.K_ARCO


def pav_v1(st):
    """pavimento della prima consegna (senza filtri), per mostrare cosa e' cambiato"""
    v = PV._f(st.get("v"))
    if st.get("ferma") or v < 0.3:
        return dict(azione="niente", decel=0.0, id=None, ferma=True)
    k = PV._f(st.get("k")); sf = PV.spazio_frenata(v); best = dict(azione="niente", decel=0.0, id=None)
    for o in st.get("oggetti") or ():
        d = PV._f(o.get("d"), 99.0)
        if o.get("cat") not in PV.CAT_OSTACOLO or d < 0.2 or PV._f(o.get("n")) < 3 or PV._f(o.get("eta_s")) < 0.4:
            continue
        if PV._f(o.get("h_top")) < 0.5 and o.get("cat") != "vulnerabile":
            continue
        cop, _ = PV._geom(o, k)
        if cop < PV.COPRE_MIN * 2 * PV.MEZZO_BICI:
            continue
        vc = max(v - PV._f(o.get("vp")), 0.0)
        if vc <= 0.1:
            continue
        a = PV.a_necessaria(vc, d - PV.C_FERMI, PV.T_LAT_IN_FRENATA if (st.get("frenando") or PV._f(st.get("a_mis")) >= 0.3) else PV.T_LAT)
        az = "emergenza" if a > PV.A_PICCO else ("frena_dolce" if d <= sf else None)
        if az and PV.GRAV[az] > PV.GRAV[best["azione"]]:
            best = dict(azione=az, decel=min(max(a, PV.A_RALLENTA), PV.A_PICCO), id=o.get("id"))
    return best


def tipo(st, oid):
    o = next((x for x in st["oggetti"] if x.get("id") == oid), None)
    if o is None:
        return ("stop" if st.get("linea_stop") else "altro"), None
    k = PV._f(st.get("k"))
    if abs(k) >= K_ARCO:
        return "curva", o
    if o.get("cat") == "vulnerabile":
        return "persona", o
    if o.get("cat") == "veicolo":
        return "veicolo", o
    if o.get("cat") in ("struttura", "statico", "vetro"):
        _, c = PV._geom(o, k)
        return ("muro_lato" if (o.get("zona") != "dentro" or o.get("da_lato") or abs(c) > PV.CENTRO_MAX) else "muro_dentro"), o
    return "altro", o


def esito(R, i, d):
    """R = recs della sessione; cammino futuro 6 s (30 passi)"""
    cam = 0.0
    for j in range(i + 1, min(i + 31, len(R))):
        cam += R[j - 1]["v"] * (R[j]["t"] - R[j - 1]["t"])
        if R[j]["v"] < 0.3 and cam < d + 1.5:
            return "fermato"
        if cam >= d + 1.0:
            return "passato"
    return "incerto"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pav", default="v2"); a = ap.parse_args()
    f_pav = PV.pavimento if a.pav == "v2" else pav_v1
    V = None
    casi = collections.defaultdict(list); tot_attivi = 0; tot_moto = 0; sotto = 0
    for s in D.sessioni():
        if D.giorno(s) in D.banco_intatto():
            continue
        R = pickle.load(gzip.open(os.path.join(D.ST_DIR, s + ".pkl.gz"), "rb"))["recs"]
        for i, r in enumerate(R):
            st = r["st"]
            if st.get("ferma") or r["v"] < 0.3:
                continue
            tot_moto += 1
            pav = f_pav(st)
            if pav["azione"] == "niente":
                continue
            tot_attivi += 1
            x = r["dec"]["v1221"]
            if not PV.sotto_pavimento(x["azione"], x.get("decel") or 0.0, pav):
                continue
            sotto += 1
            t, o = tipo(st, pav.get("id"))
            d = PV._f(o.get("d"), 99.0) if o else (PV._f((st.get("linea_stop") or {}).get("d"), 99.0) if t == "stop" else 99.0)
            casi[t].append(dict(sessione=s, t=round(r["t"], 2), v=round(r["v"], 2), k=round(PV._f(st.get("k")), 3), pav=pav["azione"], pav_decel=pav["decel"],
                                regola=x["regola"], azione_regole=x["azione"], classe=(o or {}).get("classe"), d=d, esito=esito(R, i, d) if (o or t == "stop") else "n/a"))
    out = dict(pavimento=a.pav, passi_in_moto=tot_moto, passi_pavimento_attivo=tot_attivi, regole_sotto=sotto, tipi={})
    for t, L in sorted(casi.items()):
        c = collections.Counter(x["esito"] for x in L)
        out["tipi"][t] = dict(n=len(L), esiti=dict(c), quota_passato=round(c["passato"] / len(L), 3), quota_fermato=round(c["fermato"] / len(L), 3),
                              giorni=len({x["sessione"][8:16] for x in L}))
    json.dump(dict(riassunto=out, casi={t: L[:400] for t, L in casi.items()}), open(os.path.join(QUI, f"pavimento_casi_{a.pav}.json"), "w"), indent=0, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
