#!/usr/bin/env python3
"""rigioca_stop_v1_2_11.py — (19/12 sera, lavoro STOP v1.2.11, solo Mac, CPU) lo STOP preso a ~10 m: «rallenta» dolce (0,30 m/s2) appena la
L1 ha la linea confermata entro 12 m, poi la frenata L1 di sempre (soglia 0,68 di Daniele invariata).

  regole <giro> --albero <dir> --tag <t>
        come esame_v1_2_11.py regole (stessa cache di visione, stesso sensor_hub, v del registro) ma registra anche la LINEA di stop
        che la L1 riceve (d, viste, ignora, da) a ogni passo -> _maestro_v1_2_11/rigiochi_stop/rigioco_<giro>_<tag>.json
  conti --base <tag> --nuova <tag>
        per giro: decisioni della regola L1 (rallenta / stop_linea), episodi L1 dentro e FUORI dalle finestre STOP note (falsi stop),
        rallenta nuovi di giorno; + simulazione a giro CHIUSO del fermo agli STOP (vedi ferma()) -> prove_v1_2_11/stop/stop_v1_2_11.{json,md}

Simulazione del fermo (ferma): bici in linea retta verso la linea, d_linea = d0 - x (odometro), regola L1 di base o nuova ogni 0,2 s;
il freno da' la decel chiesta dopo una latenza (1,2 s a freno aperto, 0,5 s con la pre-carica, 0,25 s con la pinza gia' in contatto) e una
rampa (servo 50 gradi/s -> ~3 m/s3). Tarata sui due STOP veri della notte (152 s e 309 s, registri di bordo): vedi 'taratura' nell'uscita.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_stop_v1_2_11.py regole n1912 --albero <dir> --tag stop < /dev/null
"""
import argparse, json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import esame_v1_2_11 as E                                     # noqa: E402  (giri, cache, sensori, registri: gli stessi dell'esame)

RIGS = os.path.join(E.CACHE, "rigiochi_stop")
OUT = os.path.join(QUI, "prove_v1_2_11", "stop")
# finestre STOP vere (secondi dal primo fotogramma della cache del giro; per la notte = video session_20261219_180454)
STOP_NOTI = {"n1912": [(140.0, 156.0, "STOP 152 s"), (295.0, 313.0, "STOP piazza 309 s")],
             "g1912": [(168.0, 186.0, "STOP 182 s")], "g1637": [(115.0, 130.0, "STOP 126 s")], "g1642": [(28.0, 48.0, "STOP 44 s")]}
# t0 dei tempi: notte = t_ms del primo fotogramma del video; giorno = primo t_ms della cache (come notte_stop.py / ESITO notte)
DT = 0.2


def regole(giro, albero, tag):
    G = E.GIRI[giro]; T = os.path.abspath(os.path.expanduser(albero))
    for p in (os.path.join(T, "pi", "steering"), os.path.join(T, "logger", "depth"), os.path.join(T, "training", "traiettoria"),
              os.path.join(T, "pi", "autonomous"), os.path.join(T, "training", "virtuale")):
        sys.path.insert(0, p)
    import asmile_v1_ombra as OM
    assert os.path.dirname(os.path.abspath(OM.__file__)) == os.path.join(T, "training", "virtuale"), OM.__file__
    from corridoio_due_letture import carica_calib
    z = np.load(G["npz"])
    TT, VV = z["t_ms"].astype(np.int64), z["v"].astype(np.float32)
    CL, ZZ = z["classi"], z["Z"]
    f, cx, cy = float(z["f"]), float(z["cx"]), float(z["cy"])
    righe = E.leggi_sensori(G["sens"], int(TT[0]) - 5000, int(TT[-1]) + 10)
    reg = E.RegFinto()
    mont = os.path.join(T, "config", "montaggio_camera_001.json")
    nuovo = lambda: OM.AsmileV1Ombra(reg, f, cx, cy, mont, calib=carica_calib("asmile-001", quando=G["quando"]))
    om = nuovo()
    if not om.attiva:
        raise SystemExit(f"Asmile v1 non partito: {reg.righe}")
    PRESA = {}
    RA = om.AN.RA
    fn = RA.decidi

    def decidi_e_tieni(st, fn=fn):
        PRESA["st"] = st
        return fn(st)
    RA.decidi = decidi_e_tieni
    keep = E.da_tenere(TT, VV)
    ser = []; j = 0; seq = 0; freno_da = None; a_chiesta = 0.0; t_ult = None; t0s = time.time()
    for n in range(len(TT)):
        if not keep[n]:
            continue
        tm = int(TT[n]); tt = tm / 1000.0
        if t_ult is not None and tt - t_ult > 1.0:
            om = nuovo()
            while j > 0 and righe[j - 1][0] > tm - 5000:
                j -= 1
            freno_da = None
        t_ult = tt
        while j < len(righe) and righe[j][0] <= tm:
            om.sensore(righe[j][1]); j += 1
        om.catena.a_freno_proprio = (min(a_chiesta, 1.6) if (freno_da is not None and tt - freno_da >= 1.1) else 0.0)
        seq += 1
        v = float(VV[n])
        PRESA.pop("st", None)
        dec = om.passo(seq, tm, v, CL[n], ZZ[n].astype(np.float32))
        if dec is None:
            continue
        if dec["azione"] in E.FRENI:
            freno_da = tt if freno_da is None else freno_da; a_chiesta = dec.get("decel") or 0.68
        else:
            freno_da = None
        L = (PRESA.get("st") or {}).get("linea_stop")
        ser.append(dict(t=round(tt, 3), v=round(v, 2), az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:160], dc=dec.get("decel"),
                        ls=None if not L else dict(d=L["d"], viste=L["viste"], ign=bool(L.get("ignora")), da=str(L.get("da"))[:40])))
    os.makedirs(RIGS, exist_ok=True)
    out = os.path.join(RIGS, f"rigioco_{giro}_{tag}.json")
    json.dump(dict(giro=giro, albero=T, tag=tag, t0=int(TT[0]), serie=ser), open(out, "w"), default=str)
    print(f"{giro} {tag}: {len(ser)} decisioni in {time.time() - t0s:.0f} s -> {out}", flush=True)


# ------------------------------------------------------------------------------------------------ simulazione del fermo a giro chiuso
def a_necessaria(v, d, tl):
    d_lib = d - v * tl
    return 9.9 if d_lib <= 0.05 else v * v / (2.0 * d_lib)


def regola_stop(v, d, nuova, p, frenando=False):
    """-> (azione, decel) della L1 con la linea confermata a d (stessa formula di regole_asmile.decidi)."""
    if v <= 0.3 or d <= 0.0:
        return "niente", 0.0
    a = a_necessaria(v, d - p["D_RES_STOP"], p["T_LAT_STOP"])
    if a >= p["A_INIZIO"]:
        return "stop_linea", min(a, p["A_PICCO"])
    if nuova and d <= p["STOP_RALL_D"] and a >= (p["STOP_RALL_A_TIENI"] if frenando else p["STOP_RALL_A_MIN"]):
        return "rallenta", p["STOP_RALL_A"]
    return "niente", 0.0


def ferma(v0, d0, d_conf, nuova, p, lat_aperto=1.2, lat_pre=0.5, lat_contatto=0.25, jerk=3.0, pre=False, dt=0.05, err=0.0):
    """Bici a v0 a d0 m dalla linea (d della L1), linea confermata (viste >= 2) da d_conf m in giu'. -> dict(residuo, t, prima_azione_d,
    prima_frenata_d, v_alla_frenata). residuo = d della L1 al fermo (negativo = muso oltre il punto della L1)."""
    x, v, t, a_att = 0.0, v0, 0.0, 0.0
    coda = []                                        # (t_effetto, a_comando)
    t_dec, az, a_cmd, contatto, prima, prima_f, v_f = -1.0, "niente", 0.0, False, None, None, None
    pre_on, tgt_prec = pre, 0.0
    while v > 0.3 and t < 30.0 and d0 - x > -3.0:            # sotto 0,3 m/s la L1 non decide piu' (v > 0,3): fermi
        d = d0 - x + err                              # err: la L1 vede la linea err m piu' lontana del vero
        if t - t_dec >= DT - 1e-9:
            t_dec = t
            az, a_cmd = regola_stop(v, d, nuova, p, frenando=az != "niente") if d <= d_conf else ("niente", 0.0)
            if az != "niente":
                prima = d if prima is None else prima
                if az == "stop_linea" and prima_f is None:
                    prima_f, v_f = d, v
                lat = lat_contatto if contatto else (lat_pre if pre_on else lat_aperto)
                coda.append((t + lat, a_cmd)); pre_on = True
            else:
                coda.append((t + (lat_contatto if contatto else lat_pre), 0.0))
        dovuti = [q for q in coda if q[0] <= t]
        if dovuti:
            tgt_ult = max(dovuti)[1]                 # l'ultimo comando arrivato al freno (in ordine di tempo d'effetto)
            coda = [q for q in coda if q[0] > t]
        tgt = tgt_ult if dovuti else tgt_prec
        tgt_prec = tgt
        a_att += max(-jerk * dt, min(jerk * dt, tgt - a_att))
        contatto = a_att > 0.05
        v = max(0.0, v - a_att * dt); x += v * dt; t += dt
    return dict(residuo=round(d0 - x, 2), t=round(t, 1), prima_azione_d=None if prima is None else round(prima, 1),
                prima_frenata_d=None if prima_f is None else round(prima_f, 1), v_alla_frenata_kmh=None if v_f is None else round(v_f * 3.6, 1))


def _P():
    sys.path.insert(0, os.path.expanduser("~/asmile_sicurezza_privata/albero_v1_2_11_modifiche/stop/training/virtuale"))
    import regole_asmile as RA
    return RA.P


def _episodi(S, t0, tipo):
    """episodi (gruppi di passi a < 0,6 s) con azione L1 del tipo (rallenta | stop_linea)."""
    eps, cur = [], None
    for s in S:
        if s["reg"] == "L1" and s["az"] == tipo and s["v"] >= 0.5:
            if cur and s["t"] - cur["t1"] <= 0.6:
                cur["t1"] = s["t"]; cur["n"] += 1
            else:
                cur = dict(t=round(s["t"] - t0, 1), t1=s["t"], n=1, v_kmh=round(s["v"] * 3.6, 1), mot=s["mot"][:90]); eps.append(cur)
    for e in eps:
        e.pop("t1")
    return eps


def conti(tb, tn):
    P = _P()
    out = dict(parametri={k: P[k] for k in ("A_INIZIO", "A_PICCO", "D_RES_STOP", "T_LAT_STOP", "STOP_RALL_D", "STOP_RALL_A", "STOP_RALL_A_MIN", "STOP_RALL_A_TIENI")},
               giri={})
    for giro in ("n1912", "g1912", "g1637", "g1642"):
        try:
            B = json.load(open(os.path.join(RIGS, f"rigioco_{giro}_{tb}.json"))); N = json.load(open(os.path.join(RIGS, f"rigioco_{giro}_{tn}.json")))
        except FileNotFoundError:
            continue
        t0 = E.T0_NOTTE / 1000.0 if giro == "n1912" else B["t0"] / 1000.0
        dentro = lambda tr: any(a <= tr <= b for a, b, _ in STOP_NOTI[giro])
        r = dict()
        for nome, X in (("base", B), ("nuova", N)):
            S = X["serie"]
            ral, sto = _episodi(S, t0, "rallenta"), _episodi(S, t0, "stop_linea")
            ls = [s for s in S if s["ls"] and s["ls"]["viste"] >= 2 and not s["ls"]["ign"] and s["v"] > 0.3]
            r[nome] = dict(n_rallenta_L1=sum(e["n"] for e in ral), n_stop_L1=sum(e["n"] for e in sto),
                           rallenta_L1=ral, stop_L1=sto,
                           falsi_rallenta=[e for e in ral if not dentro(e["t"])], falsi_stop=[e for e in sto if not dentro(e["t"])],
                           linea_confermata_fuori=sorted({round(s["t"] - t0) for s in ls if not dentro(s["t"] - t0)}))
        # cosa cambia fuori dalle regole L1 (stessa visione: le altre decisioni devono essere uguali)
        dB = {s["t"]: s["az"] for s in B["serie"]}; diff = [(round(s["t"] - t0, 1), dB.get(s["t"]), s["az"], s["reg"]) for s in N["serie"]
                                                            if dB.get(s["t"]) != s["az"]]
        r["decisioni_diverse"] = len(diff); r["diverse"] = diff[:40]
        r["diverse_fuori_stop"] = [q for q in diff if not dentro(q[0])]
        # per ogni STOP noto: prima linea confermata, primo rallenta, prima frenata (rigioco a giro aperto)
        st = []
        for a, b, nome in STOP_NOTI[giro]:
            W = [s for s in N["serie"] if a <= s["t"] - t0 <= b]
            c = next((s for s in W if s["ls"] and s["ls"]["viste"] >= 2 and not s["ls"]["ign"]), None)
            ra = next((s for s in W if s["reg"] == "L1" and s["az"] == "rallenta"), None)
            fr = next((s for s in W if s["reg"] == "L1" and s["az"] == "stop_linea"), None)
            q = lambda s: None if s is None else dict(t=round(s["t"] - t0, 1), kmh=round(s["v"] * 3.6, 1), d=s["ls"]["d"] if s["ls"] else None)
            st.append(dict(stop=nome, linea_confermata=q(c), primo_rallenta=q(ra), prima_frenata=q(fr)))
        r["stop_noti_rigioco"] = st
        out["giri"][giro] = r
    out["fermo_simulato"] = simula_stop(P)
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, "stop_v1_2_11.json"), "w"), indent=1, default=str)
    scrivi_md(out)


def simula_stop(P):
    """Taratura sui due STOP veri della notte (registri di bordo, v1.2.10) e fermo base / nuova per linea confermata da 12 / 10 / 8 / 6 m."""
    # STOP veri: v e d della L1 alla prima azione (registri), odometro dalla v del registro fino al fermo
    veri = {"152 s": dict(v0=3.03, d0=8.6, pre=False), "piazza 309 s": dict(v0=2.40, d0=5.6, pre=True)}
    # residuo vero (odometro dai registri di bordo): 152 s = 8,6 - 6,2 m percorsi; piazza = 5,6 - 4,2 m (ma Daniele: fermi SOPRA la linea)
    out = dict(veri={}, casi=[])
    for nome, c in veri.items():
        b = ferma(c["v0"], c["d0"], c["d0"], False, P, pre=c["pre"])
        out["veri"][nome] = dict(simulato_base=b)
    # err 1,6 m: piazza, odometro dei registri = fermi 1,57 m PRIMA del punto della L1 ma Daniele: fermi SOPRA la linea -> la L1 vedeva la
    # linea almeno ~1,6 m piu' lontana (distanza del bordo lontano scritta/riga). Residuo = distanza VERA dalla linea.
    for err in (0.0, 1.6):
        for nome, v0 in (("notte 152 s (11 km/h)", 3.05), ("piazza 309 s (8,6 km/h)", 2.40), ("giorno 16:42 (7,6 km/h)", 2.10),
                         ("giorno 16:37 (10 km/h)", 2.80), ("15 km/h", 4.17)):
            for dc in (12.0, 10.0, 8.0, 6.0):
                b = ferma(v0, 14.0, dc, False, P, err=err); n = ferma(v0, 14.0, dc, True, P, err=err)
                out["casi"].append(dict(caso=nome, errore_d=err, linea_confermata_da=dc, base=b, nuova=n, guadagno_m=round(n["residuo"] - b["residuo"], 2)))
    return out


def scrivi_md(o):
    L = [f"# STOP v1.2.11 — rallenta dolce prima della L1 (parametri {o['parametri']})", ""]
    for g, r in o["giri"].items():
        L.append(f"## {g}")
        for k in ("base", "nuova"):
            x = r[k]
            L.append(f"- {k}: L1 rallenta {x['n_rallenta_L1']} passi ({len(x['rallenta_L1'])} episodi, FUORI dagli STOP {len(x['falsi_rallenta'])}), "
                     f"L1 stop {x['n_stop_L1']} passi ({len(x['stop_L1'])} episodi, FUORI {len(x['falsi_stop'])}); linea confermata fuori dagli STOP "
                     f"(s): {x['linea_confermata_fuori'][:20]}")
            for e in x["falsi_rallenta"] + x["falsi_stop"]:
                L.append(f"  - FUORI t {e['t']} s {e['v_kmh']} km/h n {e['n']}: {e['mot']}")
        L.append(f"- decisioni diverse base/nuova: {r['decisioni_diverse']} (fuori dagli STOP: {len(r['diverse_fuori_stop'])})")
        for s in r["stop_noti_rigioco"]:
            L.append(f"- {s['stop']}: linea confermata {s['linea_confermata']}, primo rallenta {s['primo_rallenta']}, prima frenata L1 {s['prima_frenata']}")
        L.append("")
    F = o["fermo_simulato"]
    L.append("## Fermo simulato a giro chiuso (residuo = d della L1 al fermo; negativo = oltre)")
    for k, x in F["veri"].items():
        L.append(f"- taratura {k}: {x['simulato_base']}")
    L.append("| caso | errore d L1 | linea confermata da | base: 1a frenata d / km/h, residuo | nuova: 1a azione d, 1a frenata d / km/h, residuo | guadagno m |")
    L.append("|---|---|---|---|---|---|")
    for c in F["casi"]:
        b, n = c["base"], c["nuova"]
        L.append(f"| {c['caso']} | {c['errore_d']} | {c['linea_confermata_da']} | {b['prima_frenata_d']} / {b['v_alla_frenata_kmh']}, {b['residuo']} | "
                 f"{n['prima_azione_d']}, {n['prima_frenata_d']} / {n['v_alla_frenata_kmh']}, {n['residuo']} | {c['guadagno_m']} |")
    open(os.path.join(OUT, "stop_v1_2_11.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("regole"); a.add_argument("giro"); a.add_argument("--albero", required=True); a.add_argument("--tag", required=True)
    a = sp.add_parser("conti"); a.add_argument("--base", required=True); a.add_argument("--nuova", required=True)
    a = sp.add_parser("simula")
    x = ap.parse_args()
    if x.cmd == "regole":
        regole(x.giro, x.albero, x.tag)
    elif x.cmd == "conti":
        conti(x.base, x.nuova)
    else:
        print(json.dumps(simula_stop(_P()), indent=1))
