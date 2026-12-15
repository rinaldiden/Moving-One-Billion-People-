#!/usr/bin/env python3
"""modello_attuatore_sterzo_001.py — MODELLO DELL'ATTUATORE dello sterzo di #001 dalle 59 corse del giro 14/12 18:13 (v1.2.6).

D027 (Daniele 14/12): lo sterzo deve arrivare a quello che Asmile comanda; se il motore non ci arriva bene si impara il modello
dell'attuatore (corrente -> manubrio). D029 (15/12): le velocita' di azionamento (gradi/s, A) si ricavano dai log veri delle corse.

Ingresso (solo lettura, sul Mac):
  asmile-loggers/asmile-001/giro_20261214_1813_registri/sterzo_asmile_loop_*.csv  (400 Hz in corsa; i_motor letto a 40 Hz)
  asmile-loggers/asmile-001/giro_20261214_1813_registri/sterzo_*.jsonl            (sterzo_attuazione: esito di ogni corsa)
Uscita:
  training/virtuale/modello_attuatore_sterzo_001.json   (numeri)
  training/virtuale/modello_attuatore_sterzo_001_corse.csv (una riga per corsa: misure usate dal modello)

Unita': GRADI DI MANUBRIO (102,4 passi encoder per grado; l'encoder sta sull'uscita della 1:5 con 2,25 gradi encoder per grado
di manubrio). Correnti = A DI FASE (|i_motor| del VESC). Verso: d = +1 se la corsa va verso passi crescenti.

Uso:  /usr/bin/python3 training/virtuale/modello_attuatore_sterzo_001.py
"""
import csv
import glob
import json
import math
import os
import statistics as st

QUI = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(QUI, "..", ".."))
GIRO = os.path.join(ROOT, "asmile-loggers", "asmile-001", "giro_20261214_1813_registri")
PPG = 102.4                 # passi encoder per grado di manubrio
ENC_DEG = 2.25              # gradi encoder per grado di manubrio
V_MOTO = 1.5                # gradi manubrio/s: sopra = il manubrio si muove
D_MOTO = 0.3                # gradi manubrio: spostamento che conta come "partito"
T_FERMO = 0.25              # s: manubrio fermo per almeno questo tempo = stallo (trattenuto)


def carica():
    loop = sorted(glob.glob(os.path.join(GIRO, "sterzo_asmile_loop_*.csv")))[0]
    ev = sorted(glob.glob(os.path.join(GIRO, "sterzo_2*.jsonl")))[0]
    corse = {}
    for r in csv.DictReader(open(loop)):
        if r["stato"] != "corsa":
            continue
        corse.setdefault(int(r["corsa"]), []).append(r)
    att = {}
    for l in open(ev):
        d = json.loads(l)
        if d.get("cosa") == "sterzo_attuazione":
            att[d["n"]] = d
    return corse, att, loop, ev


def f(x, dflt=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return dflt


def analizza_corsa(n, rr, a):
    p0 = int(rr[0]["pos"]); tg = int(rr[0]["target"]); d = 1 if tg > p0 else -1
    t = [f(r["t"]) for r in rr]
    disp = [(int(r["pos"]) - p0) * d / PPG for r in rr]                     # gradi manubrio nel verso chiesto
    vel = [f(r["v_est"]) * d / ENC_DEG for r in rr]                        # gradi manubrio/s nel verso chiesto
    icmd = [abs(f(r["i_cmd"])) for r in rr]
    imot = [abs(f(r["i_motor"])) for r in rr]
    # campioni di telemetria vera: la riga in cui i_motor cambia (40 Hz)
    tel = [0] + [k for k in range(1, len(rr)) if rr[k]["i_motor"] != rr[k - 1]["i_motor"]]
    chiesti = (tg - p0) * d / PPG
    esito = a.get("esito") if a else None
    arrivata = esito in ("ARRIVATO", "SUPERATO")
    # comando: primo |i_cmd| >= 0,5 A ; corrente vera: primo |i_motor| >= 1 A
    k_cmd = next((k for k in range(len(rr)) if icmd[k] >= 0.5), None)
    k_cur = next((k for k in range(len(rr)) if imot[k] >= 1.0), None)
    # partenza: spostamento >= D_MOTO nel verso giusto con velocita' > V_MOTO, e da li' non torna indietro sotto meta'
    k_mov = None
    for k in range(len(rr)):
        if disp[k] >= D_MOTO and vel[k] >= V_MOTO:
            k_mov = k; break
    # corrente di stacco: corrente misurata al momento della partenza (massimo degli ultimi 50 ms per la lettura a 40 Hz)
    i_stacco = None
    if k_mov is not None:
        fin = [imot[k] for k in range(len(rr)) if t[k_mov] - 0.05 <= t[k] <= t[k_mov]]
        i_stacco = max(fin) if fin else imot[k_mov]
    # moto: campioni di telemetria con il manubrio che va nel verso giusto (v > V_MOTO)
    moto = [(imot[k], vel[k], disp[k]) for k in tel if vel[k] > V_MOTO and imot[k] > 0.3]
    # stallo: dopo la partenza (o dopo 0,3 s), manubrio fermo per >= T_FERMO con corrente che sale = qualcosa trattiene
    stallo = None
    k0 = k_mov if k_mov is not None else next((k for k in range(len(rr)) if t[k] >= 0.3), len(rr) - 1)
    ks = None
    for k in range(k0, len(rr)):
        if abs(vel[k]) < V_MOTO and chiesti - disp[k] > 1.0:
            ks = ks if ks is not None else k
            if t[k] - t[ks] >= T_FERMO and stallo is None:
                stallo = dict(t=t[ks], disp=disp[ks], i_inizio=imot[ks])
        else:
            if stallo is not None:
                break
            ks = None
    if stallo is not None:
        kk = [k for k in range(len(rr)) if t[k] >= stallo["t"]]
        stallo["i_max"] = max(imot[k] for k in kk)
        stallo["durata"] = t[-1] - stallo["t"]
        stallo["pendenza_A_s"] = (imot[kk[-1]] - imot[kk[0]]) / max(t[kk[-1]] - t[kk[0]], 0.05)
    # verso opposto al primo istante (lo "scatto" all'avvio): minimo spostamento nei primi 0,3 s e corrente in quel momento
    prime = [k for k in range(len(rr)) if t[k] <= 0.3]
    k_min = min(prime, key=lambda k: disp[k]) if prime else 0
    dur = t[-1]
    i_med = st.mean(imot[k] for k in tel) if tel else 0.0
    return dict(n=n, lato="dx" if (a and a.get("lato") == "dx") else ("sx" if a else None), d=d, gradi_chiesti=round(chiesti, 2),
                gradi_fatti=round(disp[-1], 2), gradi_max=round(max(disp), 2), durata_s=round(dur, 3), esito=esito,
                motivo=(a or {}).get("motivo", "")[:80], arrivata=arrivata,
                t_cmd=None if k_cmd is None else round(t[k_cmd], 3), t_corrente=None if k_cur is None else round(t[k_cur], 3),
                t_partenza=None if k_mov is None else round(t[k_mov], 3),
                tempo_morto_s=None if (k_mov is None or k_cmd is None) else round(t[k_mov] - t[k_cmd], 3),
                i_stacco=None if i_stacco is None else round(i_stacco, 2),
                i_cmd_partenza=None if k_mov is None else round(icmd[k_mov], 2),
                moto=moto, stallo=stallo, scatto_gradi=round(disp[k_min], 2), scatto_i=round(imot[k_min], 2),
                scatto_icmd=round(icmd[k_min], 2), i_medi=round(i_med, 2), i_max=round(max(imot), 2),
                v_max=round(max(vel), 1), dati=dict(t=t, disp=disp, vel=vel, icmd=icmd, imot=imot, tel=tel))


def fit_lineare(xy):
    """v = a + b I (minimi quadrati). -> (a, b, r2, n)"""
    n = len(xy)
    if n < 3:
        return None
    mx = sum(x for x, _ in xy) / n; my = sum(y for _, y in xy) / n
    sxx = sum((x - mx) ** 2 for x, _ in xy); sxy = sum((x - mx) * (y - my) for x, y in xy)
    if sxx <= 0:
        return None
    b = sxy / sxx; a = my - b * mx
    ss = sum((y - a - b * x) ** 2 for x, y in xy); tot = sum((y - my) ** 2 for _, y in xy)
    return a, b, 1 - ss / tot if tot > 0 else 0.0, n


def q(v, p):
    v = sorted(v)
    if not v:
        return None
    k = (len(v) - 1) * p
    lo = math.floor(k); hi = math.ceil(k)
    return v[lo] + (v[hi] - v[lo]) * (k - lo)


def r2(x, nd=2):
    return None if x is None else round(x, nd)


def modello(an):
    out = {}
    for gruppo, sel in (("tutte", lambda c: True), ("dx", lambda c: c["lato"] == "dx"), ("sx", lambda c: c["lato"] == "sx")):
        cc = [c for c in an if sel(c)]
        arr = [c for c in cc if c["arrivata"]]
        non = [c for c in cc if not c["arrivata"]]
        g = dict(n_corse=len(cc), n_arrivate=len(arr), n_non_arrivate=len(non))
        tm = [c["tempo_morto_s"] for c in cc if c["tempo_morto_s"] is not None]
        g["tempo_morto_s"] = dict(mediana=r2(q(tm, .5), 3), p25=r2(q(tm, .25), 3), p75=r2(q(tm, .75), 3), n=len(tm))
        tc = [c["t_corrente"] - c["t_cmd"] for c in cc if c["t_corrente"] is not None and c["t_cmd"] is not None]
        g["ritardo_comando_corrente_s"] = dict(mediana=r2(q(tc, .5), 3), n=len(tc))
        for nome, sub in (("arrivate", arr), ("non_arrivate", non)):
            ist = [c["i_stacco"] for c in sub if c["i_stacco"] is not None]
            g[f"i_stacco_{nome}"] = dict(mediana=r2(q(ist, .5)), p25=r2(q(ist, .25)), p75=r2(q(ist, .75)), n=len(ist))
            mm = [m for c in sub for m in c["moto"]]
            fl = fit_lineare([(i, v) for i, v, _ in mm])
            bins = []
            for lo, hi in ((0, 3), (3, 6), (6, 9), (9, 12), (12, 16), (16, 22), (22, 35)):
                vv = [v for i, v, _ in mm if lo <= i < hi]
                if len(vv) >= 5:
                    bins.append(dict(A=f"{lo}-{hi}", gradi_s_mediana=r2(q(vv, .5), 1), gradi_s_p75=r2(q(vv, .75), 1), n=len(vv)))
            g[f"velocita_vs_corrente_{nome}"] = dict(
                fit=None if fl is None else dict(gradi_s=f"{fl[0]:.2f} + {fl[1]:.3f} x A", a=round(fl[0], 3), b=round(fl[1], 4),
                                                   r2=round(fl[2], 3), n=fl[3],
                                                   A_a_velocita_zero=None if fl[1] <= 0 else round(-fl[0] / fl[1], 2)),
                per_fascia=bins)
            dur = [c["durata_s"] for c in sub]
            g[f"durata_s_{nome}"] = dict(mediana=r2(q(dur, .5)), n=len(dur))
            im = [c["i_medi"] for c in sub]
            g[f"A_medi_{nome}"] = r2(q(im, .5)) if im else None
        stl = [c["stallo"] for c in non if c["stallo"]]
        g["stallo_trattenuto"] = dict(
            n=len(stl), gradi_al_fermo_mediana=r2(q([s["disp"] for s in stl], .5)),
            A_al_fermo_mediana=r2(q([s["i_inizio"] for s in stl], .5)),
            A_max_mediana=r2(q([s["i_max"] for s in stl], .5)), A_max_max=r2(max([s["i_max"] for s in stl], default=None)),
            salita_A_s_mediana=r2(q([s["pendenza_A_s"] for s in stl], .5)),
            t_fermo_dall_inizio_mediana_s=r2(q([s["t"] for s in stl], .5)))
        out[gruppo] = g
    return out


def parametri_simulatore(an, mod):
    """numeri unici per il VESC finto e per l'ombra larga (prudenti: mediane, per lato)."""
    p = {}
    for lato in ("dx", "sx"):
        g = mod[lato]
        ist = g["i_stacco_arrivate"]["mediana"] or mod["tutte"]["i_stacco_arrivate"]["mediana"]
        fl = (g["velocita_vs_corrente_arrivate"]["fit"] or mod["tutte"]["velocita_vs_corrente_arrivate"]["fit"])
        # pendenza fisica: gradi/s per A oltre lo stacco; se il fit e' piatto (il controllo tiene la velocita' a 20 gradi/s) usa
        # il rapporto mediano velocita'/ (A - stacco) dei campioni in moto
        mm = [m for c in an if c["lato"] == lato and c["arrivata"] for m in c["moto"] if m[0] > ist + 0.5]
        kv = q([v / (i - ist) for i, v, _ in mm], .5) if mm else None
        # attrito in moto: corrente mediana mentre si muove a 15-25 gradi/s (il passo della corsa)
        irun = q([i for c in an if c["lato"] == lato and c["arrivata"] for i, v, _ in c["moto"] if 12 <= v <= 28], .5)
        # molla (manubrio che torna al centro in moto): A in piu' per grado di spostamento, dai campioni in moto
        fm = fit_lineare([(dd, i) for c in an if c["lato"] == lato and c["arrivata"] for i, v, dd in c["moto"] if v > 5])
        p[lato] = dict(i_stacco_A=ist, i_moto_A=r2(irun), kv_gradi_s_per_A=r2(kv, 3), fit_v_I=fl,
                       molla_A_per_grado=None if fm is None else round(max(fm[1], 0.0), 3))
    p["tempo_morto_s"] = mod["tutte"]["tempo_morto_s"]["mediana"]
    p["ritardo_comando_corrente_s"] = mod["tutte"]["ritardo_comando_corrente_s"]["mediana"]
    p["v_max_gradi_s"] = r2(q([c["v_max"] for c in an if c["arrivata"]], .9), 1)
    st_ = mod["tutte"]["stallo_trattenuto"]
    p["mano_A_tipica"] = st_["A_max_mediana"]
    return p


def rilascio(loop):
    """come si stacca oggi (v1.2.6): corrente all'ultimo ciclo della corsa (poi stop() dello script: SET_CURRENT 0, SET_DUTY 0,
    SET_CURRENT 0 x2 nello stesso ciclo), scatto del manubrio nel primo campione dopo, inversioni di coppia e salti di comando."""
    righe = list(csv.DictReader(open(loop)))
    idx = {}
    for i, r in enumerate(righe):
        if r["stato"] == "corsa":
            idx.setdefault(int(r["corsa"]), []).append(i)
    rel, inv, salti, scatti = [], 0, [], []
    n_inv = 0
    for n, ii in idx.items():
        ic = [f(righe[i]["i_cmd"]) for i in ii]
        rel.append(abs(ic[-1]))
        prev = 0; k_inv = 0
        for x in ic:
            sg = 1 if x > 1 else (-1 if x < -1 else 0)
            if sg and prev and sg != prev:
                k_inv += 1
            if sg:
                prev = sg
        inv += k_inv; n_inv += 1 if k_inv else 0
        for a, b in zip(ii, ii[1:]):
            dt = (int(righe[b]["t_ms"]) - int(righe[a]["t_ms"])) / 1000.0
            if dt > 0:
                salti.append(abs(f(righe[b]["i_cmd"]) - f(righe[a]["i_cmd"])) / max(dt, 0.0025))
        t_end = int(righe[ii[-1]]["t_ms"]); p_end = int(righe[ii[-1]]["pos"])
        dopo = [righe[j] for j in range(ii[-1] + 1, min(ii[-1] + 40, len(righe))) if righe[j]["stato"] == "riposo"
                and int(righe[j]["t_ms"]) - t_end <= 150 and righe[j]["pos"]]
        if dopo and abs(ic[-1]) > 5:
            scatti.append((abs(int(dopo[0]["pos"]) - p_end) / PPG, int(dopo[0]["t_ms"]) - t_end, abs(ic[-1])))
    return dict(come="ultimo SET_CURRENT della corsa -> stop() dello script nello stesso ciclo: SET_CURRENT 0, SET_DUTY 0 (frena), SET_CURRENT 0 x2",
                A_al_rilascio_mediana=r2(q(rel, .5)), A_al_rilascio_max=r2(max(rel)), corse_rilascio_oltre_5A=sum(x > 5 for x in rel),
                corse_rilascio_oltre_10A=sum(x > 10 for x in rel),
                scatto_manubrio_dopo_rilascio_oltre_5A=dict(n=len(scatti), gradi_mediana=r2(q([s[0] for s in scatti], .5)),
                                                            gradi_max=r2(max([s[0] for s in scatti], default=None)),
                                                            ms_mediana=r2(q([s[1] for s in scatti], .5), 0)),
                inversioni_coppia_oltre_1A=dict(totale=inv, corse=n_inv),
                pendenza_comando_A_s=dict(mediana=r2(q(salti, .5), 0), p99=r2(q(salti, .99), 0), max=r2(max(salti), 0)))


def main():
    corse, att, loop, ev = carica()
    an = [analizza_corsa(n, corse[n], att.get(n)) for n in sorted(corse)]
    mod = modello(an)
    par = parametri_simulatore(an, mod)
    sc = [c for c in an if c["scatto_gradi"] < -0.3]
    out = dict(
        _cosa="Modello dell'attuatore dello sterzo di #001 (D027, D029) dalle 59 corse del giro 14/12 18:13 (v1.2.6). Unita': gradi di "
              "MANUBRIO, A di FASE (|i_motor|). Generato da training/virtuale/modello_attuatore_sterzo_001.py.",
        fonte=dict(loop=os.path.relpath(loop, ROOT), eventi=os.path.relpath(ev, ROOT), n_corse=len(an)),
        definizioni=dict(
            tempo_morto="dal primo |i_cmd| >= 0,5 A al primo istante con spostamento >= 0,3 gradi nel verso chiesto e velocita' >= 1,5 gradi/s",
            i_stacco="massimo |i_motor| negli ultimi 50 ms prima della partenza (attrito di stacco + quello che Daniele/strada oppongono)",
            arrivate="esito ARRIVATO o SUPERATO (= nessuno ha trattenuto); non_arrivate = tutte le altre (corsa oltre 2 s, BLOCCATO, verso, ferma)",
            stallo="manubrio fermo (|v| < 1,5 gradi/s) per >= 0,25 s ancora a > 1 grado dal punto: qualcosa trattiene (Daniele o la strada)",
            velocita_vs_corrente="campioni a 40 Hz con il manubrio in moto nel verso giusto; ATTENZIONE: la corsa insegue 20 gradi/s, quindi la "
                                 "velocita' e' limitata dal controllo e non dalla corrente"),
        per_gruppo=mod, simulatore=par, rilascio_v1_2_6=rilascio(loop),
        scatto_avvio=dict(n_corse_con_scatto_oltre_0_3_gradi=len(sc),
                          gradi_mediana=r2(q([c["scatto_gradi"] for c in sc], .5)),
                          gradi_min=r2(min([c["scatto_gradi"] for c in sc], default=None)),
                          A_fase_mediana=r2(q([c["scatto_i"] for c in sc], .5)), A_cmd_mediana=r2(q([c["scatto_icmd"] for c in sc], .5))),
    )
    json.dump(out, open(os.path.join(QUI, "modello_attuatore_sterzo_001.json"), "w"), indent=1, ensure_ascii=False)
    campi = ["n", "lato", "gradi_chiesti", "gradi_fatti", "gradi_max", "durata_s", "esito", "arrivata", "t_cmd", "t_corrente",
             "t_partenza", "tempo_morto_s", "i_stacco", "i_cmd_partenza", "scatto_gradi", "scatto_i", "i_medi", "i_max", "v_max",
             "stallo_t", "stallo_gradi", "stallo_A", "stallo_A_max", "motivo"]
    with open(os.path.join(QUI, "modello_attuatore_sterzo_001_corse.csv"), "w", newline="") as fo:
        w = csv.writer(fo); w.writerow(campi)
        for c in an:
            s = c["stallo"] or {}
            w.writerow([c.get(k) for k in campi[:19]] + [r2(s.get("t")), r2(s.get("disp")), r2(s.get("i_inizio")), r2(s.get("i_max")), c["motivo"]])
    print(json.dumps(dict(simulatore=par, scatto=out["scatto_avvio"], rilascio=out["rilascio_v1_2_6"]), indent=1))
    for gk in ("tutte", "dx", "sx"):
        g = mod[gk]
        print(gk, {k: g[k] for k in ("n_corse", "n_arrivate", "tempo_morto_s", "i_stacco_arrivate", "i_stacco_non_arrivate", "stallo_trattenuto",
                                    "A_medi_arrivate", "A_medi_non_arrivate")})
        print("  v/I arrivate", g["velocita_vs_corrente_arrivate"])


if __name__ == "__main__":
    main()
