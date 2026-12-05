#!/usr/bin/env python3
"""rigioca_regole_daniele.py — la policy di oggi contro la policy coi NUMERI DI DANIELE (training/freno/regole_da_daniele.json),
rigiocate sulla CATENA DI BORDO tutta Asmile (segmentazione round4 c1 INT8 -> stereo -> oggetti.py + linea/cartello di stop dalle
maschere -> corridoio di bordo -> regole), come rigioca_corridoio_v5.py (funzioni importate, niente copiato, pi/ NON toccato).

Sessioni: 03/12 114254, 171330, 173452 = TENUTE DA PARTE (regole_da_daniele.py non le usa per i numeri).
Tre varianti sugli STESSI oggetti:
  oggi        policy di oggi (config/policy_001.json), nessuna regola per lo stop (stop line solo in 'ombra')
  linea_oggi  + la proposta di ieri (rigioca_corridoio_v5 --linea): STOP se d_linea - 0,3 <= spazio profilo 'frenata' (1,2 s, 1,1 m/s2, 1 m)
  daniele     policy di oggi con varco_v_max di Daniele + REGOLA STOP DI DANIELE: comincia quando
              a_nec = v^2 / (2 (d_linea - D_residua - v t_latenza)) >= A_inizio, a_voluta = a_nec fra A_inizio e A_picco; linea vista in
              almeno 2 degli ultimi 3 fotogrammi (0,4 s a 5 Hz); tenuta finche' fermi o linea non vista da 1 s; fermi 2 s -> ignora 10 s.
Misure: frenate di Daniele prese, frenate in piu' al minuto (misura() di rigioca_corridoio_v5) e per OGNI STOP di Daniele: quando
Daniele comincia (t, distanza dalla linea vista da Asmile riportata sull'odometro), quando Asmile comanda (anticipo; + latenza
dell'attuatore = quando la decel arriverebbe), decel chiesta vs decel media di Daniele.
Cache degli oggetti della catena: ~/.asmile_seg_models/pi/runs/tempo_v5/blobs_<sess>_bordo.json.gz (la catena gira una volta).
Uscita: training/virtuale/risultati_regole_daniele.json + sezione 'rigioco' in training/freno/regole_da_daniele.json/.md
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_regole_daniele.py [--sessioni a,b]
"""
import argparse, gzip, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "training", "freno"))
import rigioca_corridoio_v5 as V5          # noqa: E402
import rigioca_moto_relativo as RG          # noqa: E402
import regole_da_daniele as RD              # noqa: E402

SESSIONI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]
OUT = os.path.join(HERE, "risultati_regole_daniele.json")
CONF_N, CONF_SU = 2, 3         # linea vista in almeno 2 degli ultimi 3 campioni
RILASCIO_S = 1.0


def blobs(sess, testa, fot, Xb):
    f = os.path.join(V5.RUN, f"blobs_{sess}_bordo.json.gz")
    if os.path.exists(f):
        return [tuple(x) for x in json.load(gzip.open(f, "rt"))], True
    st, _, _ = V5.catena_bordo(sess, testa, fot, {"bordo": list(Xb)})
    cs = st["bordo"]
    json.dump(cs, gzip.open(f, "wt"))
    return cs, False


def gira(cs, trio, variante, RS, P_over=None):
    """-> [(t, v, stato, allerta, motivo, cat, classe, d, a_voluta, linea_attiva, a_linea, d_linea)]"""
    carica, Mondo, Policy = trio
    import importlib
    R = importlib.import_module("policy.regole")
    P = carica()
    if P_over:
        for (sez, k), val in P_over.items():
            P[sez][k] = val
    m, p, out = Mondo(P), Policy(P), []
    S = P["segnaletica"]; fermo_da, ignora_fino = None, -1.0
    visti, in_linea, t_ultima = [], False, -9.0
    for t, v, bl, _ in cs:
        sc = m.aggiorna(t, v, bl)
        o = p.passo(t, sc); cr = o.get("critico") or {}
        riga = (t, v, o["stato"], o.get("allerta", False), o["motivo"], cr.get("cat"), cr.get("classe"), cr.get("d"), o.get("a_voluta"))
        st = sc.get("stop")
        if v < 0.3:
            fermo_da = t if fermo_da is None else fermo_da
            if t - fermo_da >= S["stop_fermo_s"]:
                ignora_fino = t + S["stop_ignora_s"]; in_linea = False
        else:
            fermo_da = None
        lin, alin = False, None                    # la regola della linea DA SOLA (anche se un'altra regola sta gia' frenando)
        if variante == "linea_oggi":
            if st is not None and t > ignora_fino and v > V5.LINEA_V_MIN and st["d"] - S["stop_davanti_m"] <= R.spazio(v, P["profili"]["frenata"]):
                lin, alin = True, R.decel_per_fermarsi(v, st["d"] - S["stop_davanti_m"], P["profili"]["frenata"])
                if o["stato"] not in ("STOP", "EMERGENZA"):
                    riga = (t, v, "STOP", False, f"linea di stop a {st['d']:.1f} m (linea_oggi)", "segnaletica", "stop line", st["d"], alin)
        elif variante == "daniele":
            visti = (visti + [st is not None])[-CONF_SU:]
            if st is not None:
                t_ultima = t
            if in_linea and (v < 0.3 or t - t_ultima > RILASCIO_S or t <= ignora_fino):
                in_linea = False
            if st is not None and t > ignora_fino and sum(visti) >= CONF_N:
                deff = st["d"] - RS["D_residua_m"] - v * RS["t_latenza_s"]
                anec = v * v / (2 * max(deff, 0.1))
                if in_linea or (v > RS["v_min_ms"] and anec >= RS["A_inizio_ms2"]):
                    in_linea, lin = True, True
                    alin = round(min(RS["A_picco_max_ms2"], max(RS["A_inizio_ms2"], anec)), 2)
                    if o["stato"] not in ("STOP", "EMERGENZA"):
                        riga = (t, v, "STOP", False, f"linea di stop a {st['d']:.1f} m (regola Daniele, a_nec {anec:.2f})", "segnaletica",
                                "stop line", st["d"], alin)
            elif in_linea:
                lin, alin = True, RS["A_inizio_ms2"]
                if o["stato"] not in ("STOP", "EMERGENZA"):
                    riga = (t, v, "STOP", False, "linea di stop (tengo, regola Daniele)", "segnaletica", "stop line", None, alin)
        riga = riga + (lin, alin, st["d"] if st is not None else None)
        out.append(riga)
    return out


def linea_odometro(cs, D, t0, t1):
    """posizione della linea (odometro, m) dalle linee/cartelli che ASMILE vede fra t0 e t1 (mediana dei piu' vicini 1,5-12 m)."""
    c = []
    for t, v, bl, _ in cs:
        if t0 <= t <= t1:
            for o in bl:
                if o.get("fonte") == "stop" and 1.0 <= o["d"] <= 12.0:
                    c.append((o["d"], float(D["s"][RD.a_in(D, t)]) + o["d"]))
    if not c:
        return None, 0
    c.sort()
    return float(np.median([x[1] for x in c[: max(3, len(c) // 2)]])), len(c)


def stop_per_stop(ev, ser, cs, D, RS):
    out = []
    for e in ev:
        if e["causa"] != "stop":
            continue
        t0 = e["t_ms"] / 1000.0; pr = RD.profilo(D, t0, e["durata_s"])
        if pr is None:
            continue
        sl, n = linea_odometro(cs, D, t0 - 8.0, (pr["t_fermo"] or t0 + e["durata_s"]) + 1.0)
        r = dict(video=f"{int(e['t_video_s'] // 60):02d}:{e['t_video_s'] % 60:04.1f}", v0_kmh=round(pr["v0"] * 3.6, 1), fermo=pr["t_fermo"] is not None,
                 daniele_dec_media=round(pr["dec_media"], 2), daniele_dec_picco=round(pr["dec_picco"], 2), linea_vista_da_asmile=n)
        if sl is not None:
            r["daniele_d_inizio"] = round(sl - pr["s0"], 2)
            if pr["s_fermo"] is not None:
                r["daniele_d_residua"] = round(sl - pr["s_fermo"], 2)
        for nome, s in ser.items():
            cmd = [x for x in s if t0 - 8.0 <= x[0] <= t0 + 3.0 and x[2] in ("STOP", "EMERGENZA") and x[1] > 0.3]
            lin = [x for x in s if t0 - 8.0 <= x[0] <= t0 + 3.0 and x[9] and x[1] > 0.3]      # la regola della linea da sola
            q = {}
            if cmd:
                q["primo_comando_anticipo_s"] = round(t0 - cmd[0][0], 2); q["per"] = cmd[0][4][:70]
            if lin:
                x = lin[0]
                q.update(linea_anticipo_s=round(t0 - x[0], 2), linea_decel_arriva_vs_daniele_s=round(t0 - (x[0] + RS["t_latenza_s"]), 2),
                         linea_d_comando=x[11], linea_a_voluta=x[10], linea_comandava_davvero=bool("linea" in (x[4] or "")))
                if sl is not None:
                    q["linea_d_comando_odometro"] = round(sl - float(D["s"][RD.a_in(D, x[0])]), 2)
            r[nome] = q
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessioni", default=",".join(SESSIONI)); a = ap.parse_args()
    J = json.load(open(RD.OUT_JSON)); RS = J["parametri_proposti"]["stop"]
    vmax_varco = next((t["v_p50_ms"] for t in J["regole"]["stretto"]["tabella"] if t["larghezza_m"] == [1.1, 1.3]), None)
    over = {("corridoio", "varco_v_max_ms"): vmax_varco} if vmax_varco else {}
    trio = RG.carica_policy(ASM); t_start = time.time()
    ris = dict(_nota="Policy di oggi vs numeri di Daniele, catena di bordo tutta Asmile (round4 c1 INT8 + stereo + stop dalle maschere), "
                     "corridoio di bordo, sessioni tenute da parte. Open loop: la velocita' e' quella di Daniele, Asmile non rallenta davvero; "
                     "'decel arriva' = comando + latenza dell'attuatore (profili_frenata 1,2 s).",
               regola_stop=RS, override=[f"{k[0]}.{k[1]}={v}" for k, v in over.items()], sessioni={}, totale={})
    tot = {}
    for sess in a.sessioni.split(","):
        testa, fot, ev, tf, Xv5, Xb, Xvero = V5.leggi(sess)
        t0v = testa["t0_ms"] / 1000; minuti = len(fot) * 0.2 / 60
        cs, cache = blobs(sess, testa, fot, Xb)
        D = RD.sensori(testa["sensori"])
        ser = {"oggi": gira(cs, trio, "oggi", RS), "linea_oggi": gira(cs, trio, "linea_oggi", RS),
               "daniele": gira(cs, trio, "daniele", RS, over)}
        rs = dict(minuti_in_moto=round(minuti, 1), cache=cache, varianti={})
        for nome, s in ser.items():
            m, prese, in_piu = V5.misura(s, ev, tf, t0v, minuti)
            m["in_piu_per_linea"] = sum(1 for x in in_piu if "linea" in (x["motivo"] or ""))
            m["prese_stop"] = sum(1 for x in ev if x["causa"] == "stop" and prese[x["t_ms"]])
            m["stop_daniele"] = sum(1 for x in ev if x["causa"] == "stop")
            rs["varianti"][nome] = dict(m, frenate_in_piu_linea=[x for x in in_piu if "linea" in (x["motivo"] or "")])
            tot.setdefault(nome, []).append(m)
        rs["stop"] = stop_per_stop(ev, ser, cs, D, RS)
        ris["sessioni"][sess] = rs
        print(sess, {k: {q: v[q] for q in ("prese", "frenate_daniele", "in_piu", "in_piu_al_minuto", "prese_stop", "stop_daniele", "in_piu_per_linea")}
                     for k, v in rs["varianti"].items()}, flush=True)
    for nome, lst in tot.items():
        s = {k: sum(x[k] for x in lst) for k in ("frenate_daniele", "prese", "in_piu", "in_piu_per_linea", "prese_stop", "stop_daniele", "emergenze")}
        mm = sum(r["minuti_in_moto"] for r in ris["sessioni"].values()); s["minuti_in_moto"] = round(mm, 1)
        s["in_piu_al_minuto"] = round(s["in_piu"] / mm, 2)
        ris["totale"][nome] = s
    # riassunto dello stop
    stops = [r for rs in ris["sessioni"].values() for r in rs["stop"]]
    sm = {}
    for nome in ("oggi", "linea_oggi", "daniele"):
        an = [r[nome]["linea_anticipo_s"] for r in stops if "linea_anticipo_s" in r[nome]]
        ar = [r[nome]["linea_decel_arriva_vs_daniele_s"] for r in stops if "linea_decel_arriva_vs_daniele_s" in r[nome]]
        av = [r[nome]["linea_a_voluta"] for r in stops if r[nome].get("linea_a_voluta") is not None]
        sm[nome] = dict(stop_presi_per_linea=len(an), stop_presi_qualsiasi=sum(1 for r in stops if "primo_comando_anticipo_s" in r[nome]),
                        anticipo_comando_s=RD.riass(an), decel_arriva_rispetto_a_daniele_s=RD.riass(ar), a_voluta=RD.riass(av))
    sm["daniele_reale"] = dict(n=len(stops), linea_vista_da_asmile=sum(1 for r in stops if r["linea_vista_da_asmile"]),
                               dec_media=RD.riass([r["daniele_dec_media"] for r in stops]), d_inizio=RD.riass([r.get("daniele_d_inizio") for r in stops]),
                               d_residua=RD.riass([r.get("daniele_d_residua") for r in stops]))
    ris["stop_riassunto"] = sm
    ris["minuti_mac"] = round((time.time() - t_start) / 60, 1)
    json.dump(ris, open(OUT, "w"), indent=1, ensure_ascii=False)
    # sezione rigioco in regole_da_daniele.json/.md
    T = ris["totale"]
    md = ["| variante | Daniele prese | stop presi | in piu' | al minuto | in piu' per la linea | emergenze |", "|---|---|---|---|---|---|---|"]
    for k, s in T.items():
        md.append(f"| {k} | {s['prese']}/{s['frenate_daniele']} | {s['prese_stop']}/{s['stop_daniele']} | {s['in_piu']} | {s['in_piu_al_minuto']} | {s['in_piu_per_linea']} | {s['emergenze']} |")
    md += ["", f"Stop di Daniele: {sm['daniele_reale']}", ""]
    for k in ("oggi", "linea_oggi", "daniele"):
        md.append(f"- {k}: {sm[k]}")
    J["rigioco"] = dict(file="training/virtuale/risultati_regole_daniele.json", data=time.strftime("%Y-%m-%d %H:%M"), totale=T, stop=sm,
                        riassunto_md="\n".join(md))
    json.dump(J, open(RD.OUT_JSON, "w"), indent=1, ensure_ascii=False)
    RD.scrivi_md(J)
    print(json.dumps(dict(totale=T, stop=sm), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
