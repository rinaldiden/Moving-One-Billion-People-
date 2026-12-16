#!/usr/bin/env python3
"""attuatori_giro_1612a.py — FRENO e STERZO del giro 16/12 10:29 (Asmile v1.2.7 su #001) + proposta sterzo D037 rigiocata.
Solo Mac, Pi non toccato. Legge analisi.json (confronto_giro_1612a.py), i registri del giro e i rigiochi delle regole
(rigioco_asmile-v1.2.7_corretta_non_firmata_20261216.json e rigioco_1412c_... con la serie 'margini').
FRENO: ogni frenata chiesta in moto -> angolo di partenza (pre-carica 24?), angolo max, tempo al morso (>= 30 e >= 35 gradi), decel misurata
(ruota e IMU), latenza (righe latenza_richiesta del limiter); ERRORE nel ciclo / Traceback nei registri del limiter.
STERZO (D027/D029/D037): ogni corsa: chiesto vs fatto, A, durata, chi ha smesso; ombra per encoder 'saltato'.
PROPOSTA D037 (tieni il margine): la richiesta resta finche' il margine dal bordo bici torna >= minimo + ISTERESI (o 3 s), gradi proporzionali
al margine mancante (cinematica di asmile/sterzo.py, 3-8 gradi), rigiocata con un modello cinematico sugli episodi di margine basso dei
due giri (16/12 10:29 e 14/12 18:13): quante volte il margine sarebbe stato tenuto, contro quante volte lo ha tenuto lo sterzo vero.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/attuatori_giro_1612a.py
"""
import bisect, csv, glob, json, math, os, sys
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import confronto_giro_1612a as CG          # noqa: E402

ASM = CG.ASM
B = CG.B
RG = CG.RG
RG14 = os.path.join(ASM, "asmile-loggers", "asmile-001", "giro_20261214_1813_registri")
PKG = "asmile-v1.2.7_corretta_non_firmata_20261216"
R_MAN, PASSO, L_MIN, T_MAN = 0.55, 1.15, 2.5, 1.5          # asmile/sterzo.py
M_BASE, M_PER_MS, HW, MEZZO = 0.30, 0.05, 0.65, 0.55     # regole_asmile S8
ISTERESI, T_MAX, G_MIN, G_MAX, T_SALITA = 0.15, 3.0, 3.0, 8.0, 0.30


def jl(p):
    out = []
    for l in open(p, errors="ignore"):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def k_da_gradi(g):
    return math.tan(math.radians(R_MAN * abs(g))) / PASSO


def gradi_per(m, v):
    L = max(L_MIN, v * T_MAN)
    return math.degrees(math.atan(2.0 * m / (L * L) * PASSO)) / R_MAN


def spostamento(g, v, t):
    """spostamento laterale (m) tenendo g gradi di manubrio per t s a v m/s (arco a curvatura costante, senza raddrizzare)"""
    s = v * max(t, 0.0)
    return 0.5 * k_da_gradi(g) * s * s


# ------------------------------------------------------------------------------------------------ freno
def freno(A, R, D):
    L = R["lim"]; Lt = np.array([x[0] for x in L]); La = np.array([x[1] for x in L]); Lv = [x[2] for x in L]
    lat = jl(os.path.join(RG, "speedlimiter_20261216_102927.jsonl"))
    lat = [d for d in lat if d.get("cosa") == "latenza_richiesta"]
    out = []
    for f in A["frenate_asmile"]:
        a, b = f["t0"], f["t1"]
        i0 = int(np.searchsorted(Lt, a - 0.05)); i1 = int(np.searchsorted(Lt, b + 2.0))
        ang = La[i0:i1]; tt = Lt[i0:i1]
        a0 = float(La[max(i0 - 1, 0)])
        t30 = next((float(t - a) for t, x in zip(tt, ang) if x >= 30), None)
        t35 = next((float(t - a) for t, x in zip(tt, ang) if x >= 35), None)
        j0, j1 = np.searchsorted(D["t"], a), np.searchsorted(D["t"], b + 2.0)
        ll = [d for d in lat if a - 0.4 <= d["t_mono"] <= b + 0.6 and (d.get("v") or 0) >= 0.3]
        out.append(dict(t0=a, ora=CG.ora(a), regola=f["regola"], livelli=f["livelli"], durata_richiesta=f["durata"], v0=f["v0"],
                        a_voluta=f["a_voluta_max"], angolo_partenza=round(a0, 1), precarica=a0 >= 20, angolo_max=round(float(ang.max()) if len(ang) else 0, 1),
                        t_morso30=None if t30 is None else round(t30, 2), t_morso35=None if t35 is None else round(t35, 2),
                        dec_ruota=round(float(D["dec"][j0:j1].max()), 2) if j1 > j0 else None,
                        dec_imu=round(float(D["deci"][j0:j1].max()), 2) if j1 > j0 else None,
                        foto_a_decisione_ms=[d.get("foto_a_decisione_ms") for d in ll][:3], decisione_a_letta_ms=[d.get("decisione_a_letta_ms") for d in ll][:3],
                        comando_a_morso_ms=[d.get("comando_a_morso_ms") for d in ll][:3], morso_limiter=[d.get("morso") for d in ll][:3],
                        vince=sorted(set(Lv[i0:i1]))))
    err = {}
    for p in glob.glob(os.path.join(RG, "*")):
        if p.endswith(("SHA256SUMS.txt", ".h264")):
            continue
        t = open(p, errors="ignore").read()
        err[os.path.basename(p)] = dict(errore_nel_ciclo=t.count("ERRORE nel ciclo"), traceback=t.count("Traceback"))
    pc = sum(1 for x in L if x[2] == "precarica")
    return dict(frenate=out, errori_registri=err, righe_precarica=pc, righe_limiter=len(L))


# ------------------------------------------------------------------------------------------------ sterzo
CHI = {"FINE_RICHIESTA": "Asmile smette di chiedere (0,3 s senza richiesta): rilascio", "SUPERATO": "arrivato (oltre il target): molla",
       "ARRIVATO": "arrivato al target", "STOP": "fermato dal servizio (VERSO SBAGLIATO: primo scatto del motore al contrario)",
       "FERMO": "manubrio fermo 0,5 s: Daniele tiene", "STOP_SERVIZIO": "bici ferma o piano"}


def sterzo(R, D, TR):
    att = [c for c in R["att"] if CG.in_moto(c["t_ms"] / 1000.0, TR)]
    out = []
    for c in att:
        t0 = c["t_ms"] / 1000.0; t1 = c["t_ms_fine"] / 1000.0
        i0 = int(np.searchsorted(D["t"], t0)); i1 = int(np.searchsorted(D["t"], t1))
        sg = 1 if c["lato"] == "dx" else -1
        fatto = float((D["deg"][min(i1, len(D["t"]) - 1)] - D["deg"][i0]) * sg)
        out.append(dict(t0=round(t0, 2), ora=CG.ora(t0), lato=c["lato"], regola=c["regola"], chiesti=c["gradi"], fatti_vesc=c.get("gradi_fatti"),
                        fatti_encoder=round(fatto, 1), A_max=c["i_mot_max"], durata=round(t1 - t0, 2), esito=c["esito"], chi_smette=CHI.get(c["esito"], c["esito"]),
                        v_kmh=round(float(D["v"][i0]) * 3.6, 1), metri=round(c.get("metri") or 0, 2),
                        spostamento_stimato_m=round(spostamento(max(fatto, 0), float(D["v"][i0]), t1 - t0), 3)))
    sc = jl(os.path.join(RG, "sterzo_20261216_102929.jsonl"))
    sc = [d for d in sc if d.get("cosa") == "sterzo_scelta"]
    ombra = [d for d in sc if "saltato" in str(d.get("perche_no"))]
    t_om = min((d["t_ms"] / 1000.0 for d in ombra), default=None)
    moto_tot = sum(b - a for a, b, _ in TR)
    moto_ombra = sum(max(0.0, b - max(a, t_om)) for a, b, _ in TR) if t_om else 0.0
    return dict(corse=out, n_scelte=len(sc), n_ombra_encoder=len(ombra), ombra_da=t_om, ombra_da_ora=CG.ora(t_om) if t_om else None,
                moto_s=round(moto_tot, 1), moto_in_ombra_s=round(moto_ombra, 1))


# ------------------------------------------------------------------------------------------------ proposta D037 rigiocata
def episodi_margine(serie, corse, ombra_da=None):
    """episodi di margine basso dal bordo bici (S8: |k| <= 0,15, v >= 1 m/s) nel rigioco; per ognuno: v1.2.7 vera (corse partite
    dentro l'episodio) e proposta D037 (modello cinematico)."""
    eps, cur = [], None
    for x in serie:
        m = x.get("margini") or [None, None]
        v = x["v"]
        mmin = M_BASE + M_PER_MS * v
        mbs = [None if q is None else q + HW - MEZZO for q in m]
        basso = [(l, mb) for l, mb in (("sx", mbs[0]), ("dx", mbs[1])) if mb is not None and 0 <= mb < mmin]
        ok = bool(basso) and v >= 1.0 and abs(x.get("k", 0.0)) <= 0.15
        if ok:
            l, mb = min(basso, key=lambda q: q[1])
            if cur and x["t"] - cur["t1"] <= 0.6 and cur["lato"] == l:
                cur["t1"] = x["t"]; cur["mb_min"] = min(cur["mb_min"], mb); cur["deficit"] = max(cur["deficit"], mmin - mb); cur["v"] = max(cur["v"], v)
            else:
                if cur:
                    eps.append(cur)
                cur = dict(t0=x["t"], t1=x["t"], lato=l, mb_min=mb, deficit=mmin - mb, v=v, mmin=mmin)
    if cur:
        eps.append(cur)
    out = []
    for e in eps:
        # VERO: le corse partite dall'inizio dell'episodio a 0,5 s dopo, dal lato opposto al muro
        via = "dx" if e["lato"] == "sx" else "sx"
        cc = [c for c in corse if e["t0"] - 0.3 <= c["t0"] <= e["t1"] + 0.5 and c["lato"] == via]
        y_vero = sum(c["spostamento_stimato_m"] for c in cc)
        in_ombra = ombra_da is not None and e["t0"] >= ombra_da
        serve = e["deficit"]
        tenuto_vero = y_vero >= serve
        # PROPOSTA: gradi proporzionali al margine mancante (+ isteresi), tenuti fino al recupero o T_MAX
        m_obj = serve + ISTERESI
        g = min(max(gradi_per(m_obj, e["v"]), G_MIN), G_MAX)
        kk = k_da_gradi(g)
        t_serve = math.sqrt(2 * m_obj / max(kk * e["v"] ** 2, 1e-6)) + T_SALITA
        t_disp = min(max(4.0 / max(e["v"], 0.5), 0.8), T_MAX)                        # il muro di S8 e' a 1,5-4 m davanti
        y_prop = spostamento(g, e["v"], max(min(t_serve, t_disp) - T_SALITA, 0.0))
        out.append(dict(t0=e["t0"], t1=e["t1"], ora=CG.ora(e["t0"]), lato_muro=e["lato"], v_kmh=round(e["v"] * 3.6, 1), margine_min=round(e["mb_min"], 2),
                        minimo=round(e["mmin"], 2), mancano_m=round(serve, 2), corse_vere=len(cc), spostamento_vero_m=round(y_vero, 3),
                        sterzo_in_ombra=in_ombra, tenuto_v127=tenuto_vero, gradi_proposta=round(g, 1), t_serve_s=round(t_serve, 2), t_disp_s=round(t_disp, 2),
                        spostamento_proposta_m=round(y_prop, 3), tenuto_proposta=y_prop >= serve))
    return out


def corse_1412c(D14):
    """corse vere del 14/12 18:13 (sterzo_20261214_181315.jsonl) col loro spostamento stimato (gradi fatti dal VESC)"""
    out = []
    for c in jl(os.path.join(RG14, "sterzo_20261214_181315.jsonl")):
        if c.get("cosa") != "sterzo_attuazione":
            continue
        t0 = c["t_ms"] / 1000.0; t1 = c.get("t_ms_fine", c["t_ms"]) / 1000.0
        v = float(np.interp(t0, D14["t"], D14["v"]))
        i0 = int(np.searchsorted(D14["t"], t0)); i1 = int(np.searchsorted(D14["t"], t1))
        sg = 1 if c["lato"] == "dx" else -1
        fatto = float((D14["deg"][min(i1, len(D14["t"]) - 1)] - D14["deg"][i0]) * sg)
        out.append(dict(t0=t0, lato=c["lato"], spostamento_stimato_m=spostamento(max(fatto, 0), v, t1 - t0)))
    return out


def sensori_1412c():
    """sensori del 14/12 18:13 (cache del maestro 1412c)"""
    z = np.load(os.path.join(ASM, "asmile-loggers", "_maestro_giro_1412c", "sensori.npz"))
    return {k: z[k] for k in z.files}


def riassunto(ep):
    n = len(ep)
    return dict(episodi=n, tenuti_v127=sum(e["tenuto_v127"] for e in ep), tenuti_proposta=sum(e["tenuto_proposta"] for e in ep),
                in_ombra=sum(e["sterzo_in_ombra"] for e in ep), senza_corsa=sum(e["corse_vere"] == 0 for e in ep),
                mancano_med_m=round(float(np.median([e["mancano_m"] for e in ep])), 2) if ep else None,
                gradi_proposta_med=round(float(np.median([e["gradi_proposta"] for e in ep])), 1) if ep else None,
                t_serve_med_s=round(float(np.median([e["t_serve_s"] for e in ep])), 2) if ep else None)


def main():
    A = json.load(open(os.path.join(B, "analisi.json")))
    D = CG.sensori(); R = CG.registri(); TR = CG.tratti_moto()
    F = freno(A, R, D)
    S = sterzo(R, D, TR)
    f16 = os.path.join(B, f"rigioco_{PKG}.json")         # 16/12: rigioco delle regole fermato (troppo lungo): proposta da rigiocare dopo
    E16 = episodi_margine(json.load(open(f16))["serie"], S["corse"], S["ombra_da"]) if os.path.exists(f16) else []
    f14 = os.path.join(B, f"rigioco_1412c_{PKG}.json")
    E14 = episodi_margine(json.load(open(f14))["serie"], corse_1412c(sensori_1412c())) if os.path.exists(f14) else []
    out = dict(freno=F, sterzo=S, proposta=dict(parametri=dict(isteresi_m=ISTERESI, t_max_s=T_MAX, gradi=[G_MIN, G_MAX], t_salita_s=T_SALITA,
                                                                 nota="modello cinematico: arco a curvatura costante, manubrio arrivato al comando dopo t_salita"),
                                                giro_1612=dict(riassunto=riassunto(E16), episodi=E16),
                                                giro_1412c=dict(riassunto=riassunto(E14), episodi=E14)))
    json.dump(out, open(os.path.join(B, "attuatori.json"), "w"), ensure_ascii=False, indent=0, default=float)
    fr = [f for f in F["frenate"]]
    print("FRENO:", len(fr), "frenate in moto; morso>=30:", sum(f["t_morso30"] is not None for f in fr), ">=35:", sum(f["t_morso35"] is not None for f in fr),
          "partite da pre-carica:", sum(f["precarica"] for f in fr), "| errori:", {k: v for k, v in F["errori_registri"].items() if v["errore_nel_ciclo"] or v["traceback"]})
    print("STERZO:", len(S["corse"]), "corse in moto; ombra encoder dalle", S["ombra_da_ora"], f"({S['moto_in_ombra_s']} s su {S['moto_s']} s in moto)")
    print("PROPOSTA 16/12:", riassunto(E16)); print("PROPOSTA 14/12:", riassunto(E14))


if __name__ == "__main__":
    main()
