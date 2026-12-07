#!/usr/bin/env python3
"""regole_da_daniele.py — dalle GUIDE di Daniele le REGOLE per Asmile, coi SUOI numeri (Daniele 05/12: "il maestro dalle mie guide
avrebbe dovuto gia' estrarre come guido, come e in base a cosa freno. Tutte queste sono regole da passare ad Asmile").

Fonti (gia' prodotte dal maestro, qui solo lette):
  - asmile-loggers/_maestro_video/<sessione>.jsonl (maestro_video.py): frenate di Daniele col PERCHE' (stop, veicolo, persona_bici,
    stretto, curva, nessuna), fotogrammi a 5 Hz con oggetti a distanza STEREO, dentro/fuori dal corridoio vero 1,30 m, vc, TTC,
    avvistamenti SAM 3 (linea di stop / cartello stop, distanza stereo dalla camera)
  - sensori (encoder ruota, IMU) della sessione: profilo di velocita' e decelerazione, metri percorsi, imbardata
  - frenate di prova (decisioni_daniele.jsonl uso 'solo_freno_come') ESCLUSE dal perche' (flag 'prova' del maestro); valore anomalo
    (v0 > 40 km/h o picco > 5 m/s2) escluso
  - sessioni TENUTE DA PARTE per il rigioco (03/12: 114254, 171330, 173452): MAI usate per i numeri
Uscite: training/freno/regole_da_daniele.json (+ .md leggibile). Non tocca pi/ ne' config/ (proposta da firmare).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/freno/regole_da_daniele.py
"""
import glob, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "traiettoria"))
import prove_corridoio as PC        # noqa: E402

MV = os.path.join(ASM, "asmile-loggers", "_maestro_video")
SENS = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors")
OUT_JSON = os.path.join(HERE, "regole_da_daniele.json")
OUT_MD = os.path.join(HERE, "regole_da_daniele.md")
POLICY = os.path.join(ASM, "config", "policy_001.json")
SOGLIE = os.path.join(ASM, "config", "soglie_attuazione_001.json")
TENUTE = {"session_20261203_114254", "session_20261203_171330", "session_20261203_173452"}
MUSO = PC.MUSO; ZG = PC.ZG
V_FERMO = 0.5             # m/s (1,8 km/h): sotto = fermato
V0_MAX, PICCO_MAX = 40.0, 5.0
FASCE_KMH = [(0, 8), (8, 12), (12, 16), (16, 40)]
MOBILI = {"veicolo": ("veicolo",), "persona_bici": ("persona", "bici", "animale")}
D_MIN = 1.5               # come maestro_video.D_MIN_CAUSA: piu' vicino la stereo vede pezzi della bici


def pct(a, q):
    a = [x for x in a if x is not None and np.isfinite(x)]
    return round(float(np.percentile(a, q)), 2) if a else None


def riass(a):
    a = [x for x in a if x is not None and np.isfinite(x)]
    return dict(n=len(a), p10=pct(a, 10), p50=pct(a, 50), p90=pct(a, 90)) if a else dict(n=0)


# ------------------------------------------------------------------------------------------------ sensori
_cache = {}


def sensori(nomi):
    if nomi in _cache:
        return _cache[nomi]
    parti = [PC.carica(os.path.join(SENS, f)) for f in nomi.split("+") if os.path.exists(os.path.join(SENS, f))]
    if not parti:
        _cache[nomi] = None; return None
    D = dict(f=nomi)
    for k in ("t", "cum", "gz", "st"):
        D[k] = np.concatenate([p[k] for p in parti])
    o = np.argsort(D["t"], kind="stable")
    for k in ("t", "cum", "gz", "st"):
        D[k] = D[k][o]
    D["s"] = np.abs(np.concatenate([[0], np.cumsum(np.abs(np.diff(D["cum"])))])) * PC.MPC
    D["cal"] = parti[0]["cal"]                         # epoca sterzo del giro (dal 07/12 PC.prepara la vuole: stesso avvio = stessa epoca)
    D = PC.prepara(D)
    D["vl"] = PC.vel(D["t"], D["s"], 0.5)              # velocita' liscia (0,5 s) per i profili
    _cache[nomi] = D
    return D


def a_in(D, t):
    i = int(np.searchsorted(D["t"], t)); return min(max(i, 0), len(D["t"]) - 1)


def profilo(D, t0, dur):
    """profilo della frenata [t0, t0+dur] dai sensori: v0, v1, decel media/picco, dove sta il picco, terzi, spazio, fermata."""
    i0, i1 = a_in(D, t0), a_in(D, t0 + dur)
    if i1 - i0 < 5:
        return None
    t, v = D["t"][i0:i1 + 1], D["vl"][i0:i1 + 1]
    # decel = -dv/dt su 0,3 s
    j = np.searchsorted(t, t - 0.3).clip(0, len(t) - 1)
    a = np.where(t - t[j] > 0.1, -(v - v[j]) / np.maximum(t - t[j], 1e-6), 0.0)
    v0, v1 = float(D["vl"][i0]), float(D["vl"][i1])
    terzi = []
    for k in range(3):
        ta, tb = t0 + dur * k / 3, t0 + dur * (k + 1) / 3
        va, vb = float(D["vl"][a_in(D, ta)]), float(D["vl"][a_in(D, tb)])
        terzi.append(round((va - vb) / max(tb - ta, 1e-3), 3))
    kp = int(np.argmax(a))
    # fermata: primo istante dopo t0 (entro dur + 3 s) sotto V_FERMO
    w = np.where((D["t"] >= t0) & (D["t"] <= t0 + dur + 3.0) & (D["vl"] < V_FERMO))[0]
    tf = float(D["t"][w[0]]) if len(w) else None
    return dict(v0=v0, v1=v1, dec_media=(v0 - v1) / dur, dec_picco=float(a.max()), picco_frazione=round(float((t[kp] - t0) / dur), 2),
                terzi=terzi, spazio=float(D["s"][i1] - D["s"][i0]), t_fermo=tf, s0=float(D["s"][i0]),
                s_fermo=float(D["s"][a_in(D, tf)]) if tf else None)


# ------------------------------------------------------------------------------------------------ cause: distanze
def fot_in(fot, tf, a, b):
    i, j = np.searchsorted(tf, a), np.searchsorted(tf, b, side="right")
    return fot[i:j]


def oggetto_mobile(fot, tf, t0, classi):
    """oggetto della causa all'inizio della frenata: il piu' vicino DENTRO il corridoio vero, delle classi giuste, d >= D_MIN,
    nei fotogrammi da t0-0,4 a t0+0,2 (se niente, da t0-1,5 a t0+0,5)."""
    for a, b in ((t0 - 0.4, t0 + 0.2), (t0 - 1.5, t0 + 0.5)):
        cand = [(f, o) for f in fot_in(fot, tf, a, b) for o in f.get("oggetti", [])
                if o.get("zona") == "dentro" and o["classe"] in classi and o.get("d") is not None and o["d"] >= D_MIN and o["d"] <= 25]
        if cand:
            f, o = min(cand, key=lambda x: x[1]["d"])
            vc = o.get("vc")
            ttc = o.get("ttc") or (o["d"] / f["v"] if f["v"] > 0.3 else None)
            return dict(d=o["d"], ttc=ttc, vc=vc, v=f["v"], v_propria=(f["v"] - vc) if vc is not None else None, traccia=o.get("traccia"),
                        classe=o["classe"])
    return None


def residuo_mobile(fot, tf, t, classi, traccia):
    """distanza dall'oggetto (stessa traccia se c'e', se no stessa classe dentro) all'istante t (fine frenata o fermata)."""
    cand = [o for f in fot_in(fot, tf, t - 0.5, t + 0.5) for o in f.get("oggetti", [])
            if o.get("zona") == "dentro" and o["classe"] in classi and o.get("d") is not None and o["d"] >= 0.5]
    st = [o for o in cand if traccia is not None and o.get("traccia") == traccia]
    c = st or cand
    return float(np.median([o["d"] for o in c])) if c else None


def linea_stop(fot, tf, D, t0, t_fine):
    """posizione della LINEA DI STOP sull'odometro (m) dagli avvistamenti SAM 3 (linea, scritta STOP = linea per Daniele 05/12,
    cartello) a distanza stereo: s_linea = s(t_visto) + d_camera - muso. Avvistamenti da t0-8 s a t_fine+2 s, d 1,5..15 m.
    Mediana; la linea vince sul cartello. -> (s_linea, n_avvistamenti, tipo)"""
    cand = []
    for f in fot_in(fot, tf, t0 - 8.0, t_fine + 2.0):
        for q in f.get("sam3", []) or []:
            if q.get("classe") != "stop" or q.get("d") is None:
                continue
            dm = q["d"] - MUSO
            if not (D_MIN <= dm <= 15.0):
                continue
            s = float(D["s"][a_in(D, f["t_ms"] / 1000.0)]) + dm
            cand.append((q.get("nome") or "", s, dm))
    if not cand:
        return None, 0, None
    lin = [c for c in cand if "line" in c[0]]
    use = lin or cand
    return float(np.median([c[1] for c in use])), len(use), "linea" if lin else "cartello"


def larghezza_varco(f, z0=0.5, z1=3.0):
    """larghezza libera attorno al percorso VERO fra z0 e z1 m dal muso, dagli oggetti a distanza stereo (anche 'sfondo' = pareti):
    spazio fra il bordo piu' vicino a sinistra e quello a destra; oggetto sopra il percorso = chiude dalla parte dove ce n'e' di piu'."""
    xv = np.array([np.nan if q is None else q for q in f["x_vero"]]); ok = np.isfinite(xv)
    if ok.sum() < 2:
        return None
    sx, dx = -2.0, 2.0
    for o in f.get("oggetti", []):
        d = o.get("d")
        if d is None or not (z0 <= d <= z1) or o.get("xs0") is None:
            continue
        z = d + MUSO
        if z > ZG[ok][-1]:
            continue
        xc = float(np.interp(z, ZG[ok], xv[ok])); a, b = o["xs0"] - xc, o["xs1"] - xc
        if b < 0:
            sx = max(sx, b)
        elif a > 0:
            dx = min(dx, a)
        elif -a > b:
            sx = max(sx, b)
        else:
            dx = min(dx, a)
    return dx - sx


# ------------------------------------------------------------------------------------------------ raccolta
def carica_sessioni():
    out = []
    for p in sorted(glob.glob(os.path.join(MV, "*.jsonl"))):
        L = [json.loads(l) for l in open(p)]
        testa = L[0]
        fot = sorted([x for x in L if x["tipo"] == "fotogramma"], key=lambda x: x["t_ms"])
        ev = [x for x in L if x["tipo"] == "frenata"]
        out.append((testa, fot, ev))
    return out


def analizza(sessioni, escludi=TENUTE):
    fr, curve, varchi, scarti = [], [], [], dict(prova=0, anomale=0, tenute=0, senza_sensori=0)
    for testa, fot, ev in sessioni:
        sess = testa["sessione"]
        if sess in escludi:
            scarti["tenute"] += sum(1 for e in ev if not e.get("prova")); continue
        D = sensori(testa["sensori"])
        if D is None:
            scarti["senza_sensori"] += len(ev); continue
        tf = np.array([f["t_ms"] / 1000.0 for f in fot])
        for e in ev:
            if e.get("prova"):
                scarti["prova"] += 1; continue
            if e["v0_kmh"] > V0_MAX or e["dec_picco"] > PICCO_MAX:
                scarti["anomale"] += 1; continue
            t0 = e["t_ms"] / 1000.0; pr = profilo(D, t0, e["durata_s"])
            if pr is None:
                continue
            r = dict(sessione=sess, t_video_s=e["t_video_s"], causa=e["causa"], causa_da=e["causa_da"], classe=e["classe_regola"],
                     v0_kmh=round(pr["v0"] * 3.6, 1), v1_kmh=round(pr["v1"] * 3.6, 1), durata_s=e["durata_s"],
                     dec_media=round(pr["dec_media"], 3), dec_picco=round(pr["dec_picco"], 3), picco_frazione=pr["picco_frazione"],
                     terzi=pr["terzi"], spazio_m=round(pr["spazio"], 2), fermo=pr["t_fermo"] is not None)
            t_fine = pr["t_fermo"] or (t0 + e["durata_s"])
            if pr["s_fermo"] is not None and pr["s_fermo"] - pr["s0"] > 0.3:
                # fino a fermo: la decel 'costante' che ferma in quello spazio = quella che Daniele si e' dato all'inizio (niente linea serve)
                r["spazio_a_fermo_m"] = round(pr["s_fermo"] - pr["s0"], 2)
                r["a_fermo_inizio"] = round(pr["v0"] ** 2 / (2 * r["spazio_a_fermo_m"]), 3)
            if e["causa"] in MOBILI:
                o = oggetto_mobile(fot, tf, t0, MOBILI[e["causa"]])
                if o:
                    r.update(d_inizio=o["d"], ttc_inizio=round(o["ttc"], 2) if o["ttc"] else None, vc=o["vc"],
                             v_propria=round(o["v_propria"], 2) if o["v_propria"] is not None else None, oggetto=o["classe"])
                    dr = residuo_mobile(fot, tf, t_fine, MOBILI[e["causa"]], o["traccia"])
                    r["d_residua"] = round(dr, 2) if dr is not None else None
                    # decel che sarebbe servita all'inizio per fermarsi alla distanza residua (oggetto fermo) / dietro chi si muove
                    if r.get("d_residua") is not None and o["d"] - r["d_residua"] > 0.3:
                        r["a_necessaria_inizio"] = round(pr["v0"] ** 2 / (2 * (o["d"] - r["d_residua"])), 3)
            elif e["causa"] == "stop":
                sl, n, tipo = linea_stop(fot, tf, D, t0, t_fine)
                if sl is not None:
                    d0 = sl - pr["s0"]
                    dres = sl - (pr["s_fermo"] if pr["s_fermo"] is not None else pr["s0"] + pr["spazio"])
                    if -4.0 <= dres <= 15.0 and d0 > 0:
                        r.update(d_inizio=round(d0, 2), d_residua=round(dres, 2), ttc_inizio=round(d0 / max(pr["v0"], 0.3), 2),
                                 linea_da=f"{tipo} SAM3 x{n}")
                        if d0 - dres > 0.3:
                            r["a_necessaria_inizio"] = round(pr["v0"] ** 2 / (2 * (d0 - dres)), 3)
                    else:
                        r["linea_scartata"] = f"residuo {dres:.1f} m fuori -4..15"
            elif e["causa"] == "stretto":
                ws = [larghezza_varco(f) for f in fot_in(fot, tf, t0, t_fine + 1.5)]
                ws = [w for w in ws if w is not None]
                if ws:
                    r["varco_min_m"] = round(min(ws), 2)
            elif e["causa"] == "curva":
                # quanto prima della curva: metri dall'inizio frenata a dove la direzione e' cambiata di 15 gradi
                i0 = a_in(D, t0); psi0 = D["psi"][i0]
                w = np.where((D["t"] > t0) & (D["t"] < t0 + 15) & (np.abs(np.degrees(D["psi"] - psi0)) >= 15.0))[0]
                if len(w):
                    r["m_prima_curva"] = round(float(D["s"][w[0]] - D["s"][i0]), 2)
                    r["v_in_curva_kmh"] = round(float(D["vl"][w[0]]) * 3.6, 1)
                f0 = fot_in(fot, tf, t0 - 0.2, t0 + 0.2)
                if f0:
                    r["angolo_8m_deg"] = e.get("fonti", {}).get("angolo_percorso_8m_deg")
            fr.append(r)
        # CURVE (tutti i fotogrammi in moto): accelerazione laterale = v * imbardata
        for f in fot:
            v = f["v"]; yaw = f.get("imbardata_dps")
            if v is None or yaw is None or v < 1.5:
                continue
            k = abs(math.radians(yaw)) / v
            curve.append((v, k, v * abs(math.radians(yaw))))
        # VARCHI (tutti i fotogrammi in moto): larghezza libera 0,5-3 m davanti e velocita'
        for f in fot:
            if f["v"] is None or f["v"] < 0.5:
                continue
            w = larghezza_varco(f)
            if w is not None and w < 3.9:
                varchi.append((w, f["v"]))
    return fr, curve, varchi, scarti


# ------------------------------------------------------------------------------------------------ regole
def tabella_cause(fr):
    T = {}
    for c in ["stop", "veicolo", "persona_bici", "stretto", "curva", "nessuna"]:
        R = [r for r in fr if r["causa"] == c]
        tc = dict(n=len(R), fino_a_fermo=sum(r["fermo"] for r in R),
                  v0_kmh=riass([r["v0_kmh"] for r in R]), dec_media=riass([r["dec_media"] for r in R]),
                  dec_picco=riass([r["dec_picco"] for r in R]), picco_frazione=riass([r["picco_frazione"] for r in R]),
                  dec_terzi_p50=[pct([r["terzi"][k] for r in R], 50) for k in range(3)],
                  spazio_m=riass([r["spazio_m"] for r in R]))
        for k in ("d_inizio", "ttc_inizio", "d_residua", "a_necessaria_inizio", "v_propria", "varco_min_m", "m_prima_curva", "v_in_curva_kmh"):
            if any(k in r for r in R):
                tc[k] = riass([r.get(k) for r in R])
        tc["per_fascia"] = {}
        for a, b in FASCE_KMH:
            Rf = [r for r in R if a <= r["v0_kmh"] < b]
            if not Rf:
                continue
            x = dict(n=len(Rf), dec_media_p50=pct([r["dec_media"] for r in Rf], 50), dec_picco_p50=pct([r["dec_picco"] for r in Rf], 50))
            for k in ("d_inizio", "ttc_inizio", "d_residua", "a_necessaria_inizio"):
                vals = [r.get(k) for r in Rf if r.get(k) is not None]
                if vals:
                    x[k + "_p50"] = pct(vals, 50); x[k + "_n"] = len(vals)
            tc["per_fascia"][f"{a}-{b} km/h"] = x
        tc["pochi_casi"] = len(R) < 10
        T[c] = tc
    return T


def fit_lineare(x, y):
    x, y = np.array(x, float), np.array(y, float)
    if len(x) < 3:
        return None
    A = np.vstack([x, np.ones_like(x)]).T
    (m, q), *_ = np.linalg.lstsq(A, y, rcond=None)
    return round(float(m), 3), round(float(q), 3)


def varchi_traiettoria(escludi=TENUTE):
    """(larghezza varco m, v m/s) da training/traiettoria/traiettoria_001_*.csv (traiettoria_vera.py: varco = minimo lungo il
    percorso di ostacolo sx + ostacolo dx, piede a terra), sessioni tenute da parte escluse."""
    import csv
    out = []
    for f in sorted(glob.glob(os.path.join(ASM, "training", "traiettoria", "traiettoria_001_*.csv"))):
        if any(s.replace("session_", "") in f for s in escludi):
            continue
        for r in csv.DictReader(open(f)):
            try:
                w, v = float(r["varco_m"]), float(r["v_ms"])
            except (ValueError, TypeError):
                continue
            if v > 0.5:
                out.append((w, v))
    return out


def regole(fr, curve, varchi, T, P, S):
    lat = P["previsione"]  # noqa: F841
    Rg = {}
    # STOP: comincia quando v^2 / (2 (d - D_res)) >= A_inizio; poi decel = quella necessaria, picco <= p90 di Daniele
    st = [r for r in fr if r["causa"] == "stop" and r.get("a_necessaria_inizio") is not None]
    stf = [r for r in st if r["fermo"]]
    dres = [r["d_residua"] for r in stf] or [r["d_residua"] for r in st]
    af = [r["a_fermo_inizio"] for r in fr if r["causa"] == "stop" and r.get("a_fermo_inizio") is not None]
    Rg["stop"] = dict(
        formula="inizia a frenare quando a_nec = v^2 / (2*(d_linea - D_residua - v*t_latenza)) >= A_inizio; poi a_voluta = a_nec "
                "(limitata fra A_inizio e A_picco_max); fermo davanti alla linea a D_residua; t_latenza = attuatore di Asmile (non di Daniele)",
        D_residua_m=pct(dres, 50), D_residua_p10_p90=[pct(dres, 10), pct(dres, 90)], n_residua=len(dres),
        A_inizio_ms2=pct(af, 50), A_inizio_p10_p90=[pct(af, 10), pct(af, 90)], n_A_inizio=len(af),
        A_inizio_fonte="frenate 'stop' FINO A FERMO: v0^2 / (2 * spazio fino a fermo) (non serve vedere la linea)",
        A_inizio_con_linea_ms2=pct([r["a_necessaria_inizio"] for r in st], 50),
        n=len(st), n_fino_a_fermo=len(stf), n_linea_vista=len(st),
        A_picco_max_ms2=pct([r["dec_picco"] for r in fr if r["causa"] == "stop"], 90),
        d_inizio_fit_m_per_kmh=fit_lineare([r["v0_kmh"] for r in st], [r["d_inizio"] for r in st]),
        spazio_a_fermo_fit_m_per_kmh=fit_lineare([r["v0_kmh"] for r in fr if r["causa"] == "stop" and r.get("spazio_a_fermo_m")],
                                                 [r["spazio_a_fermo_m"] for r in fr if r["causa"] == "stop" and r.get("spazio_a_fermo_m")]),
        dec_media_fit_per_kmh=fit_lineare([r["v0_kmh"] for r in fr if r["causa"] == "stop"], [r["dec_media"] for r in fr if r["causa"] == "stop"]),
        t_latenza_s=S["profili_frenata"]["frenata"]["t_latenza_s"],
        nota="d_linea = distanza dal muso alla linea di stop (o scritta STOP a terra) vista dalla stereo; la linea dagli avvistamenti SAM 3 "
             "riportati sull'odometro (mediana)")
    # CHI PRECEDE / PERSONA: comincia quando d <= max(d_min, v * TTC_inizio) o a_nec >= A_inizio; si ferma a D_residua
    for c in ("veicolo", "persona_bici"):
        R = [r for r in fr if r["causa"] == c and r.get("d_inizio") is not None]
        Rm = [r for r in R if r.get("v_propria") is not None and r["v_propria"] > 1.0]
        Rfe = [r for r in R if r not in Rm]
        Rg[c] = dict(n=len(R), n_in_moto_davanti=len(Rm), n_fermo_o_contro=len(Rfe),
                     TTC_inizio_s=pct([r["ttc_inizio"] for r in R], 50),
                     TTC_inizio_p10_p90=[pct([r["ttc_inizio"] for r in R], 10), pct([r["ttc_inizio"] for r in R], 90)],
                     d_inizio_m=pct([r["d_inizio"] for r in R], 50), d_inizio_p10_p90=[pct([r["d_inizio"] for r in R], 10), pct([r["d_inizio"] for r in R], 90)],
                     A_inizio_ms2=pct([r.get("a_necessaria_inizio") for r in R], 50),
                     D_residua_m=pct([r.get("d_residua") for r in R if r["fermo"]], 50) or pct([r.get("d_residua") for r in R], 50),
                     D_residua_n=len([1 for r in R if r.get("d_residua") is not None]),
                     dec_media_ms2=pct([r["dec_media"] for r in fr if r["causa"] == c], 50),
                     dec_picco_p90_ms2=pct([r["dec_picco"] for r in fr if r["causa"] == c], 90),
                     formula="inizia a frenare quando TTC = d / v_chiusura <= TTC_inizio (o a_nec per fermarsi a D_residua >= A_inizio); "
                             "a_voluta = a_nec, picco <= dec_picco_p90",
                     pochi_casi=len(R) < 10)
    # PASSAGGI STRETTI: v per larghezza (tutti i fotogrammi in moto, non solo le frenate)
    bins = [(0.0, 1.1), (1.1, 1.3), (1.3, 1.6), (1.6, 2.0), (2.0, 3.0), (3.0, 9.0)]
    tab, tab_st = [], []
    vt = varchi_traiettoria()
    for a, b in bins:
        vv = [v for w, v in vt if a <= w < b]
        if vv:
            tab.append(dict(larghezza_m=[a, b], n_fotogrammi=len(vv), v_p25_ms=pct(vv, 25), v_p50_ms=pct(vv, 50), v_p75_ms=pct(vv, 75)))
        vv = [v for w, v in varchi if a <= w < b]
        if vv:
            tab_st.append(dict(larghezza_m=[a, b], n_fotogrammi=len(vv), v_p50_ms=pct(vv, 50)))
    Rg["stretto"] = dict(tabella=tab, v_max_per_larghezza_proposta=[[round((t["larghezza_m"][0] + t["larghezza_m"][1]) / 2, 2), t["v_p50_ms"]]
                                                                   for t in tab],
                         formula="v_max(larghezza) = mediana della velocita' di Daniele con quel varco (traiettoria_001_*.csv, varco = sx + dx col piede a terra)",
                         tabella_stereo_maestro=tab_st,
                         frenate=riass([r.get("varco_min_m") for r in fr if r["causa"] == "stretto"]),
                         dec_media_ms2=pct([r["dec_media"] for r in fr if r["causa"] == "stretto"], 50),
                         nota="due misure del varco: traiettoria_vera (usata) e oggetti stereo del maestro attorno al percorso vero 0,5-3 m "
                              "(tabella_stereo_maestro, NON monotona = rumorosa, non usata). Varchi < 1,10 m con Daniele a 2,7 m/s = misura sbagliata "
                              "(la bici non ci passa): i numeri dei varchi stretti sono NON VERIFICATI a occhio")
    # CURVE: accelerazione laterale che tiene
    ks = [(0.03, 0.06), (0.06, 0.1), (0.1, 0.15), (0.15, 0.25), (0.25, 0.4), (0.4, 0.8)]
    tabc = []
    for a, b in ks:
        vv = [(v, al) for v, k, al in curve if a <= k < b]
        if len(vv) >= 5:
            tabc.append(dict(curvatura_1_m=[a, b], raggio_m=[round(1 / b, 1), round(1 / a, 1)], n_fotogrammi=len(vv),
                             v_p50_ms=pct([x[0] for x in vv], 50), v_p90_ms=pct([x[0] for x in vv], 90),
                             a_lat_p50=pct([x[1] for x in vv], 50), a_lat_p90=pct([x[1] for x in vv], 90)))
    alat = [al for v, k, al in curve if k >= 0.06]
    a90 = pct(alat, 90); a50 = pct(alat, 50)
    Rg["curva"] = dict(tabella=tabc, a_lat_p50_ms2=a50, a_lat_p90_ms2=a90, a_lat_p99_ms2=pct(alat, 99), n_fotogrammi=len(alat),
                       formula="v_max(k) = sqrt(A_lat / k), A_lat = p90 dell'accelerazione laterale di Daniele in curva (k >= 0,06 1/m, raggio <= 17 m)",
                       v_max_esempi_ms={f"raggio {r} m": round(math.sqrt(a90 * r), 2) for r in (3, 5, 8, 12, 20)} if a90 else None,
                       frenate=dict(n=T["curva"]["n"], m_prima_curva=T["curva"].get("m_prima_curva"), v_in_curva_kmh=T["curva"].get("v_in_curva_kmh"),
                                    dec_media=T["curva"]["dec_media"]))
    Rg["nessuna"] = dict(n=T["nessuna"]["n"], dec_media=T["nessuna"]["dec_media"], dec_picco=T["nessuna"]["dec_picco"],
                         regola="nessuna regola deve frenare per queste (rallentamenti senza causa visibile): servono solo per il COME (decel)")
    # COME frena in generale (profilo): picco dove? terzi
    allf = [r for r in fr]
    Rg["profilo"] = dict(n=len(allf), picco_frazione_p50=pct([r["picco_frazione"] for r in allf], 50),
                         dec_terzi_p50=[pct([r["terzi"][k] for r in allf], 50) for k in range(3)],
                         fino_a_fermo=dict(n=sum(r["fermo"] for r in allf), dec_terzi_p50=[pct([r["terzi"][k] for r in allf if r["fermo"]], 50) for k in range(3)],
                                           picco_frazione_p50=pct([r["picco_frazione"] for r in allf if r["fermo"]], 50)))
    return Rg


def confronto(Rg, P, S):
    pf, pe = S["profili_frenata"]["frenata"], S["profili_frenata"]["emergenza"]
    M, C, Sg = P["moto_relativo"], P["corridoio"], P["segnaletica"]
    righe = []

    def add(par, oggi, dan, fonte, n, giudizio):
        righe.append(dict(parametro=par, oggi=oggi, daniele=dan, fonte=fonte, n=n, giudizio=giudizio))
    s = Rg["stop"]
    add("segnaletica.stop_davanti_m (dove ci si ferma dalla linea)", Sg["stop_davanti_m"], s["D_residua_m"], "frenate 'stop' fino a fermo, linea SAM 3 + odometro", s["n_residua"],
        "POCHI CASI e in disaccordo: sui giri tenuti da parte (linea vista da Asmile a 5 Hz, n 4) Daniele si ferma 1-2 m OLTRE la linea "
        "(p50 -1,7 m): NON VERIFICATO, decide Daniele")
    add("regola stop: frena se d_linea <= spazio profilo 'frenata' (variante --linea)",
        f"v*{pf['t_latenza_s']} + v^2/(2*{pf['decel_ms2']}) + {pf['cuscinetto_m']}",
        f"v*{pf['t_latenza_s']} + v^2/(2*{s['A_inizio_ms2']}) + {s['D_residua_m']}", "frenate 'stop' fino a fermo", s["n_A_inizio"], "")
    add("decel per fermarsi allo stop (a_voluta)", f"max({pf['decel_ms2']}, nec) <= {pf['decel_picco_max_ms2']}",
        f"nec, fra {s['A_inizio_ms2']} e {s['A_picco_max_ms2']}", "frenate 'stop'", s["n"], "")
    for c in ("veicolo", "persona_bici"):
        r = Rg[c]
        add(f"moto_relativo.distanza_ferma_mobili_m + margine ({c})", M["distanza_ferma_mobili_m"] + M["margine_ferma_m"], r["D_residua_m"],
            f"frenate '{c}', distanza stereo a fine frenata", r["D_residua_n"],
            "RESTA 3 m: firmato da Daniele 04/12 ('teniamo min 3 metri'); lui nelle guide si ferma piu' vicino (pochi casi)")
        add(f"inizio frenata {c}: TTC (rischio.ttc_pieno_s)", P["rischio"]["ttc_pieno_s"], r["TTC_inizio_s"], f"frenate '{c}'", r["n"], "")
        add(f"decel tipica {c} (profilo frenata decel_ms2)", pf["decel_ms2"], r["dec_media_ms2"], f"frenate '{c}'", r["n"], "")
    add("moto_relativo.dec_dolce_ms2 / dec_emergenza_ms2 (decel di chi precede)", [M["dec_dolce_ms2"], M["dec_emergenza_ms2"]],
        "non misurabile qui (decel del leader non nelle guide)", "-", 0, "resta")
    add("corridoio.varco_v_max_ms (varco 1,10-1,30)", C["varco_v_max_ms"],
        next((t["v_p50_ms"] for t in Rg["stretto"]["tabella"] if t["larghezza_m"] == [1.1, 1.3]), None), "fotogrammi in moto",
        next((t["n_fotogrammi"] for t in Rg["stretto"]["tabella"] if t["larghezza_m"] == [1.1, 1.3]), 0), "")
    add("corridoio.v_max_per_larghezza", C["v_max_per_larghezza"], Rg["stretto"]["v_max_per_larghezza_proposta"], "fotogrammi in moto",
        sum(t["n_fotogrammi"] for t in Rg["stretto"]["tabella"]), "")
    add("curva: a_lat massima (oggi nessuna regola)", None, Rg["curva"]["a_lat_p90_ms2"], "fotogrammi in moto con k >= 0,06", Rg["curva"]["n_fotogrammi"], "nuova")
    add("profili_frenata.frenata.decel_ms2 (dolce)", pf["decel_ms2"], pct([], 50) or None, "-", 0, "vedi decel per causa")
    add("profili_frenata.emergenza.decel_ms2", pe["decel_ms2"], None, "-", 0, "non toccato: emergenza = fisica del freno (30/11)")
    # giudizio automatico
    for r in righe:
        if r["giudizio"] or not isinstance(r["oggi"], (int, float)) or not isinstance(r["daniele"], (int, float)):
            continue
        d = r["daniele"] - r["oggi"]
        r["giudizio"] = "uguale" if abs(d) <= 0.1 * max(abs(r["oggi"]), 0.1) else ("Daniele piu' alto" if d > 0 else "Daniele piu' basso")
    return [r for r in righe if r["daniele"] is not None]


def parametri_proposti(Rg, P, S):
    """i numeri da passare alla policy (formato di policy_001.json), per il rigioco e la firma."""
    s = Rg["stop"]
    return dict(
        stop=dict(D_residua_m=s["D_residua_m"], A_inizio_ms2=s["A_inizio_ms2"], A_picco_max_ms2=s["A_picco_max_ms2"],
                  t_latenza_s=s["t_latenza_s"], v_min_ms=1.0, fermo_s=P["segnaletica"]["stop_fermo_s"], ignora_s=P["segnaletica"]["stop_ignora_s"]),
        mobili=dict(veicolo=dict(TTC_inizio_s=Rg["veicolo"]["TTC_inizio_s"], D_residua_m=Rg["veicolo"]["D_residua_m"],
                                 A_inizio_ms2=Rg["veicolo"]["A_inizio_ms2"]),
                    persona_bici=dict(TTC_inizio_s=Rg["persona_bici"]["TTC_inizio_s"], D_residua_m=Rg["persona_bici"]["D_residua_m"],
                                      A_inizio_ms2=Rg["persona_bici"]["A_inizio_ms2"])),
        corridoio=dict(v_max_per_larghezza=Rg["stretto"]["v_max_per_larghezza_proposta"]),
        curva=dict(a_lat_max_ms2=Rg["curva"]["a_lat_p90_ms2"]))


PERCHE_MANCAVA = (
    "Il maestro produceva tutto il necessario ma nessuno lo trasformava in regole: (1) manovre_001.csv dava COME frena (v0, decel, "
    "spazio) senza il PERCHE' e senza distanze; (2) maestro_video.py dava il perche' di ogni frenata e le distanze stereo a 5 Hz, ma "
    "i suoi jsonl li leggevano solo i rigiochi e i video (per contare frenate prese/in piu'), mai per ricavare soglie; (3) maestro_video "
    "non era nemmeno nella catena automatica (maestro_auto.py): girava solo a mano; (4) i numeri della policy (profili_frenata, "
    "dec_dolce, varco_v_max, stop_davanti) sono stati presi una volta a mano da sottoinsiemi diversi (giro 30/11, manovre senza causa, "
    "traiettoria p25) e mai riaggiornati; (5) la regola dello stop non esisteva (solo 'ombra') e la proposta del 05/12 aveva numeri "
    "inventati. Ora regole_da_daniele.py fa il passaggio maestro -> regole a ogni giro nuovo (maestro_auto, dopo maestro_video), "
    "scrive solo file sul Mac, e il rigioco misura la differenza sui giri tenuti da parte.")


def scrivi_md(J):
    L = [f"# Regole da Daniele — come guida e frena Daniele, coi SUOI numeri ({J['data']})", "",
         J["_cosa"], "", f"Frenate usate: **{J['frenate_usate']}** (scartate: {J['scarti']}). Sessioni: {', '.join(J['sessioni_usate'])}.",
         f"Tenute da parte (rigioco, mai nei numeri): {', '.join(sorted(TENUTE))}.", "",
         "## Per causa", "", "| causa | n (a fermo) | v0 km/h p50 | inizio: d (m) p50 [p10-p90] | inizio: TTC s p50 | a_nec inizio m/s² p50 | decel media p50 [p10-p90] | picco p50 / p90 | distanza residua m p50 (n) |",
         "|---|---|---|---|---|---|---|---|---|"]
    for c, t in J["per_causa"].items():
        g = lambda k, q="p50": (t.get(k) or {}).get(q)
        L.append(f"| {c}{' (POCHI CASI)' if t['pochi_casi'] else ''} | {t['n']} ({t['fino_a_fermo']}) | {g('v0_kmh')} | {g('d_inizio')} [{g('d_inizio','p10')}-{g('d_inizio','p90')}] (n {g('d_inizio','n')}) | "
                 f"{g('ttc_inizio')} | {g('a_necessaria_inizio')} | {g('dec_media')} [{g('dec_media','p10')}-{g('dec_media','p90')}] | {g('dec_picco')} / {g('dec_picco','p90')} | "
                 f"{g('d_residua')} ({g('d_residua','n')}) |")
    L += ["", "Decel per terzi della frenata (p50, m/s²) e dove sta il picco (frazione della durata):", ""]
    for c, t in J["per_causa"].items():
        L.append(f"- {c}: terzi {t['dec_terzi_p50']}, picco a {t['picco_frazione'].get('p50')} della frenata")
    L += ["", "Per fascia di velocita':", ""]
    for c, t in J["per_causa"].items():
        for fa, x in t["per_fascia"].items():
            L.append(f"- {c} {fa}: " + ", ".join(f"{k} {v}" for k, v in x.items()))
    R = J["regole"]
    L += ["", "## Formule", "",
          f"- **STOP**: {R['stop']['formula']}. D_residua = {R['stop']['D_residua_m']} m (p10-p90 {R['stop']['D_residua_p10_p90']}, n {R['stop']['n_residua']}); "
          f"A_inizio = {R['stop']['A_inizio_ms2']} m/s² (p10-p90 {R['stop']['A_inizio_p10_p90']}, n {R['stop']['n_A_inizio']} stop fino a fermo; con la linea vista {R['stop']['A_inizio_con_linea_ms2']}, n {R['stop']['n_linea_vista']}); A_picco_max = {R['stop']['A_picco_max_ms2']}; "
          f"d_inizio ≈ {R['stop']['d_inizio_fit_m_per_kmh']} (m per km/h, costante); dec media ≈ {R['stop']['dec_media_fit_per_kmh']} (per km/h, costante)."]
    for c in ("veicolo", "persona_bici"):
        r = R[c]
        L.append(f"- **{c}**{' (POCHI CASI)' if r['pochi_casi'] else ''}: {r['formula']}. TTC_inizio {r['TTC_inizio_s']} s (p10-p90 {r['TTC_inizio_p10_p90']}), "
                 f"d_inizio {r['d_inizio_m']} m, A_inizio {r['A_inizio_ms2']}, D_residua {r['D_residua_m']} m (n {r['D_residua_n']}), n {r['n']} "
                 f"({r['n_in_moto_davanti']} con chi precede in moto).")
    L.append(f"- **stretto**: {R['stretto']['formula']}:")
    for t in R["stretto"]["tabella"]:
        L.append(f"  - {t['larghezza_m'][0]}-{t['larghezza_m'][1]} m: v p25/p50/p75 = {t['v_p25_ms']}/{t['v_p50_ms']}/{t['v_p75_ms']} m/s (n {t['n_fotogrammi']})")
    L.append(f"  - {R['stretto']['nota']}")
    L.append(f"- **curva**: {R['curva']['formula']}: A_lat p50 {R['curva']['a_lat_p50_ms2']}, p90 {R['curva']['a_lat_p90_ms2']}, p99 {R['curva']['a_lat_p99_ms2']} m/s² "
             f"(n {R['curva']['n_fotogrammi']} fotogrammi) -> v_max {R['curva']['v_max_esempi_ms']}")
    for t in R["curva"]["tabella"]:
        L.append(f"  - k {t['curvatura_1_m']} (raggio {t['raggio_m']} m): v p50/p90 {t['v_p50_ms']}/{t['v_p90_ms']} m/s, a_lat p50/p90 {t['a_lat_p50']}/{t['a_lat_p90']} (n {t['n_fotogrammi']})")
    L.append(f"- **nessuna causa**: {R['nessuna']['regola']} (n {R['nessuna']['n']}).")
    L += ["", "## Policy di oggi -> valore di Daniele", "", "| parametro | oggi | Daniele | fonte | n | giudizio |", "|---|---|---|---|---|---|"]
    for r in J["confronto_policy"]:
        L.append(f"| {r['parametro']} | {r['oggi']} | {r['daniele']} | {r['fonte']} | {r['n']} | {r['giudizio']} |")
    if J.get("rigioco"):
        L += ["", "## Rigioco (sessioni tenute da parte)", "", J["rigioco"].get("riassunto_md", "")]
    L += ["", "## Perche' questo passaggio mancava", "", PERCHE_MANCAVA]
    L += ["", "Stato: PROPOSTA da firmare da Daniele. pi/ e config/ NON toccati."]
    open(OUT_MD, "w").write("\n".join(L) + "\n")


def main():
    t0 = time.time()
    P = json.load(open(POLICY)); S = json.load(open(SOGLIE))
    ses = carica_sessioni()
    fr, curve, varchi, scarti = analizza(ses)
    T = tabella_cause(fr)
    Rg = regole(fr, curve, varchi, T, P, S)
    vecchio = json.load(open(OUT_JSON)) if os.path.exists(OUT_JSON) else {}
    J = dict(_cosa="Regole per Asmile ricavate dalle guide di Daniele (maestro_video: perche' + distanze stereo; sensori: profilo). "
                   "Prodotto da training/freno/regole_da_daniele.py, aggiornato da maestro_auto.py a ogni giro nuovo. PROPOSTA: pi/ e config/ non toccati.",
             data=time.strftime("%Y-%m-%d %H:%M"), stato="PROPOSTA da firmare (Daniele)",
             sessioni_usate=sorted({t["sessione"] for t, _, _ in ses} - TENUTE), tenute_da_parte=sorted(TENUTE),
             frenate_usate=len(fr), scarti=scarti, per_causa=T, regole=Rg, confronto_policy=confronto(Rg, P, S),
             parametri_proposti=parametri_proposti(Rg, P, S), perche_mancava=PERCHE_MANCAVA, frenate=fr, minuti_mac=round((time.time() - t0) / 60, 2))
    if vecchio.get("rigioco"):
        J["rigioco"] = vecchio["rigioco"]
    json.dump(J, open(OUT_JSON, "w"), indent=1, ensure_ascii=False)
    scrivi_md(J)
    print(json.dumps(dict(frenate=len(fr), scarti=scarti, stop=Rg["stop"], veicolo=Rg["veicolo"], persona_bici=Rg["persona_bici"],
                          curva={k: Rg["curva"][k] for k in ("a_lat_p50_ms2", "a_lat_p90_ms2", "v_max_esempi_ms")},
                          stretto=Rg["stretto"]["tabella"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
