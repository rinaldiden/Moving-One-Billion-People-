#!/usr/bin/env python3
"""rigioca_sterzo_v1211.py — v1.2.11 (lavoro STERZO, punti 2, 3, 17 di V1_2_11_DA_FARE): rigioca sui registri VERI di un giro di #001
il controllo del verso (codice VERO di sterzo_vel_d041.CorsaVel.verso dell'albero indicato) e, con una cinematica semplice, quanti
gradi le corse farebbero tenendo la richiesta fino al target con la velocita' scelta da Asmile (asmile/sterzo.velocita_sterzata).

Ingressi (sola lettura): sterzo_*.jsonl (sterzo_attuazione, sterzo_scelta), sterzo_asmile_loop_*.csv (righe corsa_vel: pos AMT22 in
passi virtuali, i_coul = posizione del MOTORE in gradi, i_cmd = velocita' comandata), sensors_*.csv (buchi del sensor_hub),
asmile_*.jsonl (asmile_comando_sterzo: richieste di Asmile quando cambiano, + 1 al secondo).

  VERSO (punto 2): per ogni corsa, riga per riga, regola v1.2.10 (AMT22 >= 1,5 gradi al contrario, o motore >= 1,5, con il comando nel
     verso della corsa) e regola v1.2.11 (CorsaVel.verso: solo dopo >= 2 gradi di motore, motore contro AMT22). I dati finiscono allo
     stop vero: "sparisce" = la regola nuova non ferma in tutta la finestra registrata.
  CORSE (punto 3): gradi chiesti, fatti (registro), simulati v1.2.10 (stessa cinematica, rilascio come allora) e simulati v1.2.11
     (velocita' di Asmile, corsa fino al target; limiti: Asmile chiede l'altro lato, stop di sicurezza veri, buchi del hub > 0,5 s,
     bici ferma). Cinematica: tempo morto 0,073 s, trapezio amax 60 gradi/s2, vmax = velocita'.
  BUCHI (punto 17): corse aperte durante un buco del sensor_hub; < 0,5 s = la corsa tiene; >= 0,5 s = STOP come oggi.

Uso: python3 rigioca_sterzo_v1211.py <albero> <cartella_registri> --nome giro_1805 [--json out.json]
Solo Mac, sola lettura dei registri.
"""
import argparse
import csv
import glob
import json
import math
import os
import statistics as st
import sys
import types

T_MORTO = 0.073
AMAX = 60.0
SMETTE_S = 0.3
HUB_VECCHIO_S = 0.5


def trova(cart, pat):
    f = sorted(glob.glob(os.path.join(cart, "**", pat), recursive=True))
    return f[-1] if f else None


def jsonl(p):
    out = []
    for l in open(p):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def dist_profilo(t, vmax, amax=AMAX):
    """gradi percorsi al tempo t (dalla partenza, dopo il tempo morto) con un trapezio illimitato in lunghezza."""
    if t <= 0:
        return 0.0
    ta = vmax / amax
    if t <= ta:
        return 0.5 * amax * t * t
    return 0.5 * amax * ta * ta + vmax * (t - ta)


def gradi_in(t, gradi, vmax):
    """gradi fatti dopo t secondi dall'inizio della corsa, verso un target di 'gradi', alla velocita' vmax (con frenata finale)."""
    tt = t - T_MORTO
    if tt <= 0:
        return 0.0
    ta = vmax / AMAX
    if AMAX * ta * ta > gradi:
        ta = math.sqrt(gradi / AMAX); tc = 0.0; vp = AMAX * ta
    else:
        vp = vmax; tc = (gradi - AMAX * ta * ta) / vmax
    T = 2 * ta + tc
    if tt >= T:
        return gradi
    if tt < ta:
        return 0.5 * AMAX * tt * tt
    if tt < ta + tc:
        return 0.5 * AMAX * ta * ta + vp * (tt - ta)
    r = T - tt
    return gradi - 0.5 * AMAX * r * r


def t_arrivo(gradi, vmax):
    ta = vmax / AMAX
    if AMAX * ta * ta > gradi:
        return T_MORTO + 2 * math.sqrt(gradi / AMAX)
    return T_MORTO + 2 * ta + (gradi - AMAX * ta * ta) / vmax


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("albero"); ap.add_argument("cartella"); ap.add_argument("--nome", default="giro"); ap.add_argument("--json")
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.albero, "pi", "steering"), os.path.join(a.albero, "pi", "autonomous")]
    import sterzo_vel_d041 as V
    from asmile.sterzo import velocita_sterzata
    PPG = V.PPG
    f_st = trova(a.cartella, "sterzo_2*.jsonl"); f_loop = trova(a.cartella, "sterzo_asmile_loop_*.csv")
    f_hub = trova(a.cartella, "sensors_*.csv"); f_asm = trova(a.cartella, "asmile_2*.jsonl")
    reg = jsonl(f_st)
    att = [d for d in reg if d.get("cosa") == "sterzo_attuazione"]
    # ---------------------------------------------------------------- righe del loop per corsa
    corse = {}
    with open(f_loop, newline="") as f:
        for r in csv.DictReader(f):
            if r.get("stato") != "corsa_vel":
                continue
            try:
                corse.setdefault(int(r["corsa"]), []).append((int(r["t_ms"]), int(r["pos"]), float(r["i_coul"]), float(r["i_cmd"]), int(r["target"])))
            except (ValueError, KeyError):
                continue
    # ---------------------------------------------------------------- buchi del hub
    buchi = []
    with open(f_hub, newline="") as f:
        rd = csv.reader(f); h = next(rd); i = h.index("t_ms"); prev = None
        for row in rd:
            try:
                t = int(float(row[i]))
            except (ValueError, IndexError):
                continue
            if prev is not None and t - prev > 60:
                buchi.append((prev, t - prev))
            prev = t
    # ---------------------------------------------------------------- richieste di Asmile (quando cambiano, + 1/s)
    rich = []
    for d in jsonl(f_asm) if f_asm else []:
        if d.get("cosa") == "asmile_comando_sterzo":
            rich.append((int(d.get("t_ms_reg") or d.get("t_ms")), d.get("lato") if d.get("scritto") else None, float(d.get("gradi") or 0.0),
                         bool(d.get("ferma"))))
    rich.sort()
    # ---------------------------------------------------------------- VERSO
    verso = []
    for n, righe in sorted(corse.items()):
        p0 = righe[0][1]; tgt = righe[0][4]; d = 1 if tgt >= p0 else -1; x0 = p0 / PPG
        nuova = types.SimpleNamespace(pos_m=x0, x0=x0, d=d, vcmd=0.0, x_a_ancora=None)
        vecchio_t = nuovo_t = None; mm_max = 0.0
        for (t, p, pm, vc, tg) in righe:
            x_a = p / PPG
            if vecchio_t is None and vc * d > 0 and ((x0 - x_a) * d >= V.VERSO_AMT_G or (x0 - pm) * d >= 1.5):
                vecchio_t = t
            nuova.pos_m, nuova.vcmd = pm, vc
            if nuovo_t is None and V.CorsaVel.verso(nuova, x_a) is not None:
                nuovo_t = t
            mm_max = max(mm_max, (pm - x0) * d)
        a_n = next((x for x in att if x.get("n") == n), None)
        verso.append(dict(corsa=n, t_ms=righe[0][0], righe=len(righe), durata_s=round((righe[-1][0] - righe[0][0]) / 1000, 3),
                          esito_vero=None if a_n is None else a_n.get("esito"), motivo_vero=None if a_n is None else (a_n.get("motivo") or "")[:120],
                          stop_v1210_ms=None if vecchio_t is None else vecchio_t - righe[0][0], stop_v1211_ms=None if nuovo_t is None else nuovo_t - righe[0][0],
                          motore_max_g=round(mm_max, 2)))
    veri_verso = [v for v in verso if v["esito_vero"] == "STOP" and "VERSO" in (v["motivo_vero"] or "")]
    # ---------------------------------------------------------------- CORSE (punto 3) + BUCHI (punto 17)
    righe_corse = []
    for x in att:
        if x.get("n") is None:
            continue
        t0, t1 = int(x["t_ms"]), int(x["t_ms_fine"])
        lato, g = x.get("lato"), float(x.get("gradi") or 0.0)
        g_reg = abs(float(x.get("gradi_fatti") or 0.0)) if x.get("gradi_fatti") is not None and (float(x["gradi_fatti"]) * (1 if lato == "dx" else -1)) > 0 else 0.0
        esito, motivo = x.get("esito"), x.get("motivo") or ""
        vel = velocita_sterzata(g)
        # limiti della corsa nuova
        altro = next((t for (t, l, gg, fe) in rich if t > t0 and l in ("sx", "dx") and l != lato), None)
        ferma = next((t for (t, l, gg, fe) in rich if t > t0 and fe), None)
        verso_falso = esito == "STOP" and "VERSO" in motivo and next((v for v in verso if v["corsa"] == x["n"] and v["stop_v1211_ms"] is None), None) is not None
        stop_vero = None
        if esito in ("STOP", "STACCO", "ERRORE") and not verso_falso:
            stop_vero = t1
        if esito == "STOP_SERVIZIO" and "sensor_hub" not in motivo:
            stop_vero = t1
        b_in = [(tb, du) for (tb, du) in buchi if t0 - 50 <= tb <= t0 + 3000]
        buco_lungo = next((tb + int(HUB_VECCHIO_S * 1000) for (tb, du) in b_in if du / 1000.0 > HUB_VECCHIO_S), None)
        buchi_brevi = [(tb, du) for (tb, du) in b_in if 150 < du <= HUB_VECCHIO_S * 1000]
        lim = [t for t in (altro, ferma, stop_vero, buco_lungo) if t is not None]
        t_lim = min(lim) if lim else None
        tenuta = sum(du for _, du in buchi_brevi) / 1000.0
        t_arr = t_arrivo(g, vel) + tenuta
        t_fine_nuova = t0 + int(1000 * t_arr) if t_lim is None else min(t_lim, t0 + int(1000 * t_arr))
        g_new = gradi_in((t_fine_nuova - t0) / 1000.0 - tenuta, g, vel)
        # v1.2.10 rigiocata con la stessa cinematica: 20 gradi/s fino a t1 (registro) = controllo della cinematica
        g_old = gradi_in((t1 - t0) / 1000.0, g, 20.0)
        righe_corse.append(dict(corsa=x["n"], t_ms=t0, lato=lato, chiesti=g, fatti_registro=round(g_reg, 2), sim_v1210=round(g_old, 2),
                                vel_v1211=vel, sim_v1211=round(g_new, 2), arriva_v1211=g_new >= g - 0.5, esito_vero=esito,
                                limite_v1211=("altro_lato" if t_lim == altro else "bici_ferma" if t_lim == ferma else "stop_vero" if t_lim == stop_vero
                                              else "buco_hub_lungo" if t_lim == buco_lungo else None) if t_lim is not None and t_lim < t0 + int(1000 * t_arr) else None,
                                durata_v1210_s=round((t1 - t0) / 1000.0, 3), durata_v1211_s=round((t_fine_nuova - t0) / 1000.0, 3),
                                buchi_hub_in_corsa=[du for _, du in b_in], buchi_brevi_tenuti=len(buchi_brevi), stop_hub_vero="sensor_hub" in motivo))
    med = lambda k: round(st.median([r[k] for r in righe_corse]), 2) if righe_corse else None
    sint = dict(
        giro=a.nome, file=dict(sterzo=os.path.basename(f_st), loop=os.path.basename(f_loop), hub=os.path.basename(f_hub), asmile=os.path.basename(f_asm or "")),
        corse=len(righe_corse),
        verso=dict(stop_verso_veri=len(veri_verso), riprodotti_da_regola_v1210=sum(1 for v in veri_verso if v["stop_v1210_ms"] is not None),
                   spariscono_con_v1211=sum(1 for v in veri_verso if v["stop_v1211_ms"] is None),
                   restano_con_v1211=[dict(corsa=v["corsa"], ms=v["stop_v1211_ms"], motore_max_g=v["motore_max_g"], motivo=v["motivo_vero"]) for v in veri_verso if v["stop_v1211_ms"] is not None],
                   nuovi_stop_v1211_su_corse_senza_stop=sum(1 for v in verso if v["stop_v1211_ms"] is not None and not (v["esito_vero"] == "STOP")),
                   stop_v1210_su_corse_finite_bene=sum(1 for v in verso if v["stop_v1210_ms"] is not None and v["esito_vero"] != "STOP"),
                   stop_gioco_veri_che_restano=sum(1 for v in verso if v["esito_vero"] == "STOP" and "gioco" in (v["motivo_vero"] or ""))),
        corse_gradi=dict(mediana_chiesti=med("chiesti"), mediana_fatti_registro=med("fatti_registro"), mediana_sim_v1210=med("sim_v1210"),
                         mediana_sim_v1211=med("sim_v1211"), arrivano_v1211=sum(1 for r in righe_corse if r["arriva_v1211"]),
                         arrivano_registro=sum(1 for r in righe_corse if r["fatti_registro"] >= r["chiesti"] - 0.5),
                         mediana_vel_v1211=med("vel_v1211") if righe_corse else None,
                         limiti_v1211={k: sum(1 for r in righe_corse if r["limite_v1211"] == k) for k in ("altro_lato", "bici_ferma", "stop_vero", "buco_hub_lungo")},
                         scarto_cinematica_v1210_vs_registro_mediana=round(st.median([r["sim_v1210"] - r["fatti_registro"] for r in righe_corse]), 2) if righe_corse else None),
        buchi_hub=dict(buchi_totali=len(buchi), durate_ms=[du for _, du in buchi], brevi_150_500ms=sum(1 for _, du in buchi if 150 < du <= 500),
                       corse_con_buco=sum(1 for r in righe_corse if r["buchi_hub_in_corsa"]),
                       corse_tenute_buco_breve=sum(1 for r in righe_corse if r["buchi_brevi_tenuti"]),
                       stop_hub_veri=sum(1 for r in righe_corse if r["stop_hub_vero"]),
                       stop_hub_v1211=sum(1 for r in righe_corse if r["limite_v1211"] == "buco_hub_lungo")),
    )
    out = dict(sintesi=sint, verso=verso, corse=righe_corse,
               note=["Cinematica semplice (tempo morto 0,073 s, amax 60, vmax = velocita'): NON vede mano di Daniele, strada, 35 A.",
                     "Verso: i dati finiscono allo stop vero; 'sparisce' = la regola nuova non ferma nella finestra registrata (dopo, il motore "
                     "avrebbe continuato: non registrato).",
                     "Richieste di Asmile da asmile_comando_sterzo (registrate quando cambiano e 1 al secondo): il cambio di lato puo' essere visto "
                     "fino a ~1 s dopo (stima prudente: corse nuove piu' lunghe di quanto sarebbero)."])
    print(json.dumps(sint, indent=1, ensure_ascii=False))
    if a.json:
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        json.dump(out, open(a.json, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
