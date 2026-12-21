#!/usr/bin/env python3
"""maestro_ombra_d065.py — D065 (Daniele 21/12 sera): «se non ho frenato confronta con Asmile ma se non ho frenato c'era un motivo».

Per ogni caso aperto 'ombra_freno' / 'asmile_frena_daniele_no' di un giro: la guida di Daniele e' la verita' (D042), quindi
il caso vale NON FRENARE; il maestro cerca il PERCHE' con le prove (niente reti pesanti, niente SAM 3, solo dati gia' fatti):
  - registro di bordo di Asmile DELLA SESSIONE (riga 'sessione' = la sessione del caso; spiega_casi_ombra.py prendeva il
    primo file che copriva i t_ms, cioe' il 30/10, e diceva "non trovo la frenata" su 118 casi su 130);
  - sensori di #001: velocita' SOLO dall'encoder ruota (training/virtuale/velocita_ruota.py), giroscopio, sterzo in gradi
    con l'epoca giusta (pi/steering/sterzo_calib.py, config/epoche_sterzo_001.json), freno comandato (brake_out_deg);
  - percorso VERO (ruota + giroscopio) contro la posizione dell'oggetto (xs0/xs1 assoluti dell'ombra del Mac
    asmile-loggers/asmile-001/_ombra_freno/<sessione>.jsonl, stesso codice di percezione del Pi);
  - segmentazione del maestro (asmile-loggers/_seg_auto/<sessione>/objects_left.csv, stuff_left.csv) attorno al caso.
Scrive le misure e il motivo PROPOSTO per caso in un JSON (default nello scratch: niente video/immagini su git); la
decisione si registra con --registra (decisioni_maestro.jsonl + status 'deciso_maestro' in coda) dopo che il maestro ha
guardato i fotogrammi chiave. I casi dubbi (--dubbi id,id) restano 'open' con il perche' del dubbio.
Uso: python3 maestro_ombra_d065.py misura --sessioni session_20261221_113424,... --out misure.json
     python3 maestro_ombra_d065.py registra --misure misure.json --decisioni decisioni.json
"""
import argparse, bisect, collections, csv, glob, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
QDIR = os.path.join(HERE, "queue")
REG_MAESTRO = os.path.join(HERE, "decisioni_maestro.jsonl")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
SEG = os.path.join(ASM, "asmile-loggers", "_seg_auto")
sys.path.insert(0, os.path.join(ASM, "training", "virtuale")); sys.path.insert(0, os.path.join(ASM, "pi", "steering"))
from velocita_ruota import velocita_ruota      # noqa: E402  UNICA fonte della velocita'
import sterzo_calib as SC                      # noqa: E402

FRENI = ("frenata", "emergenza")
HW_BICI, HW_CORR, MUSO = 0.55, 0.65, 0.30     # m: mezza bici 110 cm, mezzo corridoio 130 cm (D 04/12), muso davanti alla camera
# uso nel registro: i "non frenare" sono NEGATIVI del freno (Asmile frena e non deve), i "frenare" vengono da regole di Daniele
USO = {"non_frenare": "maestro_perche+freno_negativo", "rallentare_non_emergenza": "maestro_perche+freno_negativo_emergenza",
       "frenare": "maestro_perche+freno_come", "frenare_ok": "maestro_perche+freno_come"}
GZ_SEGNO = -1                                  # config/corridoio_001.json: gz negativo = imbardata a destra


def registro_sessione(sess):
    """file del registro di bordo la cui riga 'sessione' e' questa sessione."""
    for f in sorted(glob.glob(os.path.join(LOGS, "_asmile_bordo", "asmile_*.jsonl"))):
        with open(f, errors="ignore") as fh:
            for i, l in enumerate(fh):
                if i > 50:
                    break
                if f'"sessione":"{sess}"' in l.replace(" ", ""):
                    return f
    return None


def leggi_registro(f):
    out = []
    for l in open(f, errors="ignore"):
        if '"frenata"' not in l and '"emergenza"' not in l:
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") in FRENI and r.get("t_ms") is not None:
            out.append(r)
    out.sort(key=lambda r: r["t_ms"])
    return out


def leggi_sensori(fname, t_lo, t_hi):
    f = os.path.join(LOGS, "_sensors", "sensors", fname)
    T, C, GZ, ST, BR = [], [], [], [], []
    with open(f) as fh:
        rd = csv.reader(fh); h = next(rd); ix = {k: h.index(k) for k in ("t_ms", "enc_wheel_cum", "imu_gz_dps", "enc_steer_raw", "brake_out_deg")}
        for x in rd:
            try:
                t = int(x[ix["t_ms"]])
            except (ValueError, IndexError):
                continue
            if t < t_lo or t > t_hi:
                continue
            try:
                c = int(float(x[ix["enc_wheel_cum"]])); g = float(x[ix["imu_gz_dps"]])
            except ValueError:
                continue
            s = x[ix["enc_steer_raw"]]; b = x[ix["brake_out_deg"]]
            T.append(t); C.append(c); GZ.append(g); ST.append(int(float(s)) if s else None); BR.append(float(b) if b else None)
    v = velocita_ruota(T, C)
    return dict(t=np.array(T, float) / 1000, v=np.array([np.nan if a is None else a for a in v]), gz=np.array(GZ),
                st=ST, br=BR)


def prepara_sensori(S, cal):
    t, v = S["t"], S["v"]
    fermo = np.nan_to_num(v, nan=1) < 0.05
    bias = float(np.median(S["gz"][fermo])) if fermo.sum() > 100 else 0.0
    S["yaw"] = GZ_SEGNO * (S["gz"] - bias)                 # gradi/s, + = destra
    S["bias"] = bias
    w = 25; vf = np.nan_to_num(v, nan=0.0); S["vs"] = np.convolve(vf, np.ones(w) / w, mode="same")
    S["acc"] = np.gradient(S["vs"], t)
    S["sterzo"] = np.array([np.nan if s is None else SC.gradi(s, cal) for s in S["st"]])
    return S


def finestra(S, a, b):
    i, j = np.searchsorted(S["t"], a), np.searchsorted(S["t"], b)
    return slice(i, max(j, i + 1))


def percorso_vero(S, t_s, zmax=14.0, tmax=8.0):
    """(z, x) del percorso vero da t_s (x + destra), integrando ruota e imbardata."""
    i = int(np.searchsorted(S["t"], t_s)); z = x = psi = 0.0; zs, xs, ts = [0.0], [0.0], [S["t"][min(i, len(S["t"]) - 1)]]
    fermo = 0.0
    for j in range(i, len(S["t"]) - 1):
        dt = S["t"][j + 1] - S["t"][j]
        if dt <= 0 or dt > 0.5:
            continue
        # 21/12 22:13 (Daniele, 11:34 a 596 s): se la bici si FERMA (0,5 s sotto 1 km/h) il percorso vero finisce li': la svolta
        # fatta dopo, da fermo davanti al muro, non e' "la curva che fa uscire il muro" (prima si integrava fino a 8 s)
        fermo = fermo + dt if float(S["vs"][j]) < 0.28 else 0.0
        if fermo >= 0.5 and z > 0.2:
            break
        ds = max(float(S["vs"][j]), 0.0) * dt; psi += math.radians(float(S["yaw"][j])) * dt
        z += ds * math.cos(psi); x += ds * math.sin(psi); zs.append(z); xs.append(x); ts.append(S["t"][j + 1])
        if z >= zmax or S["t"][j + 1] - t_s > tmax:
            break
    return np.array(zs), np.array(xs), np.array(ts)


def leggi_ombra(sess):
    f = os.path.join(LOGS, "_ombra_freno", sess + ".jsonl"); out = []
    if not os.path.exists(f):
        return out
    for l in open(f):
        r = json.loads(l)
        if not r.get("meta"):
            out.append(r)
    return out


def leggi_seg(sess):
    d = os.path.join(SEG, sess); ob, st = collections.defaultdict(list), {}
    if not os.path.isdir(d):
        return None
    for r in csv.DictReader(open(os.path.join(d, "objects_left.csv"))):
        ob[int(r["t_ms"])].append(r)
    for r in csv.DictReader(open(os.path.join(d, "stuff_left.csv"))):
        st[int(r["t_ms"])] = r
    return dict(ob=ob, st=st, ts=sorted(st))


def seg_vicino(SG, t_ms, box=None):
    """segmentazione del maestro al fotogramma segmentato piu' vicino (entro 1,2 s): classi delle cose dentro il box del blob."""
    if not SG or not SG["ts"]:
        return None
    i = bisect.bisect_left(SG["ts"], t_ms); cand = [SG["ts"][k] for k in (i - 1, i) if 0 <= k < len(SG["ts"])]
    t = min(cand, key=lambda x: abs(x - t_ms))
    if abs(t - t_ms) > 1200:
        return None
    st = SG["st"][t]; cose = []
    for o in SG["ob"].get(t, []):
        x1, y1, x2, y2 = (float(o[k]) for k in ("x1", "y1", "x2", "y2"))
        if box:
            ix = max(0, min(x2, box[2]) - max(x1, box[0])) * max(0, min(y2, box[3]) - max(y1, box[1]))
            if ix <= 0.05 * max(1.0, (x2 - x1) * (y2 - y1)):
                continue
        cose.append(o["classe"])
    top = sorted(((k[4:], float(v)) for k, v in st.items() if k.startswith("pct_") and v not in ("", None)), key=lambda x: -x[1])[:4]
    return dict(dt_ms=t - t_ms, cose=dict(collections.Counter(cose)), stuff=top, linea_stop=st.get("linea_stop"))


def oggetto_trigger(rows):
    """oggetto per cui Asmile frena: la prima riga con un motivo vero (non 'tengo ...'), l'oggetto 'dentro' piu' vicino."""
    vere = [r for r in rows if not str(r.get("motivo", "")).startswith("tengo")] or rows
    for r in vere:
        den = [o for o in (r.get("oggetti") or []) if o.get("zona") == "dentro" and o.get("d") is not None]
        if den:
            return r, min(den, key=lambda o: o["d"])
    for r in vere:                             # nessun 'dentro' (es. D048 "fuori dalla sagoma"): l'oggetto piu' vicino al percorso
        tutti = [o for o in (r.get("oggetti") or []) if o.get("d") is not None and o.get("xr0") is not None and o["d"] > 0]
        if tutti:
            return r, min(tutti, key=lambda o: (min(abs(o["xr0"]), abs(o["xr1"])) if o["xr0"] * o["xr1"] > 0 else 0.0, o["d"]))
    return (vere[0], None) if vere else (None, None)


def blob_vicino(OM, t_s, o):
    """blob dell'ombra del Mac (xs0/xs1 assoluti, box) che e' lo stesso oggetto del registro: vicino in tempo (<=0,4 s),
    in distanza (<=0,8 m) e di lato (centro xr entro 0,4 m)."""
    best, xc = None, 0.5 * (o["xr0"] + o["xr1"])
    for r in OM:
        if abs(r["ts"] - t_s) > 0.4:
            continue
        for b in r.get("blob") or []:
            ex = abs(0.5 * (b["xr0"] + b["xr1"]) - xc)
            if abs(b["d"] - o["d"]) > 0.8 or ex > 0.4:
                continue
            e = abs(b["d"] - o["d"]) + ex + abs(r["ts"] - t_s)
            if best is None or e < best[0]:
                best = (e, r, b)
    return best


def misura_caso(c, ctx):
    S, REGR, OM, SG, t_first = ctx["S"], ctx["reg"], ctx["om"], ctx["seg"], ctx["t_first"]
    tv0, tv1 = c["contesto"]["t_video_s"]
    t0, t1 = tv0 + t_first / 1000, tv1 + t_first / 1000           # s, clock di bordo (BOOTTIME)
    rows = [r for r in REGR if t0 - 0.3 <= r["t_ms"] / 1000 <= t1 + 0.3]
    prima = [r for r in REGR if t0 - 2.5 <= r["t_ms"] / 1000 < t0 - 0.3]     # da dove viene un "tengo (frenata)"
    m = dict(id=c["id"], sessione=c["session"], t_video=[tv0, tv1], t_ms=[int(t0 * 1000), int(t1 * 1000)], n_righe=len(rows))
    if rows:
        mot = collections.Counter(r.get("motivo") for r in rows)
        m["motivi_asmile"] = mot.most_common(3); m["emergenza"] = sum(r["cosa"] == "emergenza" for r in rows)
        m["comanda"] = any(r.get("comanda") for r in rows)
        dentro = [o for r in rows for o in (r.get("oggetti") or []) if o.get("zona") == "dentro" and o.get("d") is not None]
        m["dentro_classi"] = dict(collections.Counter(o["classe"] for o in dentro))
        m["dentro_fonti"] = dict(collections.Counter(o.get("fonte") for o in dentro))
        m["dentro_moto"] = dict(collections.Counter(o.get("moto") for o in dentro))
        if dentro:
            m["d_min"] = min(o["d"] for o in dentro); m["h_med"] = float(np.median([o.get("h") or 0 for o in dentro]))
    r0, o0 = oggetto_trigger(rows)
    if rows and all(str(r.get("motivo", "")).startswith("tengo") for r in rows) and prima:
        r0, o0 = oggetto_trigger(prima); m["trigger_da_prima"] = True
    if r0:
        m["motivo_trigger"] = r0.get("motivo"); m["livello_trigger"] = r0.get("cosa")
    ts = r0["t_ms"] / 1000 if r0 else t0
    w = finestra(S, t0 - 1.0, t1 + 3.0); w0 = finestra(S, t0, t1)
    if S["t"][w].size == 0:
        m["sensori"] = None; return m
    vs, acc = S["vs"], S["acc"]
    m["v0_kmh"] = round(float(vs[w0][0]) * 3.6, 1); m["vmin_kmh"] = round(float(np.nanmin(vs[w])) * 3.6, 1)
    m["vmax_kmh"] = round(float(np.nanmax(vs[w])) * 3.6, 1)
    m["dec_max"] = round(float(max(0.0, -np.nanmin(acc[w]))), 2)
    m["dv_kmh"] = round((float(vs[finestra(S, t1 + 2.5, t1 + 3.0)][0]) - float(vs[w0][0])) * 3.6, 1)
    yaw = S["yaw"]; wy = finestra(S, t0, t1 + 3.0)
    m["yaw_med_dps"] = round(float(np.mean(yaw[wy])), 1); m["yaw_tot_deg"] = round(float(np.sum(yaw[wy][:-1] * np.diff(S["t"][wy]))), 1)
    st = S["sterzo"][wy]; st = st[~np.isnan(st)]
    if st.size:
        m["sterzo_deg"] = [round(float(st.min()), 1), round(float(st.max()), 1)]
    br = [b for b in S["br"][w0] if b is not None]
    m["freno_out_deg_max"] = max(br) if br else None
    # Daniele frena DOPO, con il freno di Asmile rilasciato o in sola precarica (<= 21 gradi, la precarica e' 19,5-20): Asmile aveva anticipato, non e' un "non frenare"
    wd = finestra(S, t1, t1 + 3.0); bd = [b if b is not None else 0.0 for b in S["br"][wd]]
    dd = [S["t"][wd][k] - t1 for k in range(len(bd)) if acc[wd][k] < -0.8 and bd[k] <= 21.0 and vs[wd][k] > 0.5]
    m["daniele_frena_dopo_s"] = round(float(dd[0]), 1) if dd else None
    m["freno_asmile_dopo_deg_max"] = max(bd) if bd else None
    m["fermo_s"] = round(float(np.sum((vs[finestra(S, t0, t1 + 3)] < 0.3)) * np.median(np.diff(S["t"][w]))), 1)
    if o0 is not None:
        m["trigger"] = {k: o0.get(k) for k in ("classe", "d", "xr0", "xr1", "h", "fonte", "moto")}
        z, x, tt = percorso_vero(S, ts)
        bv = blob_vicino(OM, ts, o0) if o0.get("xr0") is not None else None
        Z = o0["d"] + MUSO
        if bv:
            _, rr, b = bv; X0, X1 = b["xs0"], b["xs1"]; m["blob"] = dict(d=b["d"], xs0=X0, xs1=X1, h=b.get("h"), fonte=b.get("fonte"),
                                                                           box=b.get("box"), k=rr.get("k"), cieco=rr.get("cieco"), stale=rr.get("stale"))
        else:
            k = None
            near = [r for r in OM if abs(r["ts"] - ts) <= 0.4]
            if near:
                k = min(near, key=lambda r: abs(r["ts"] - ts)).get("k")
            xp = 0.5 * (k or 0.0) * Z * Z; X0, X1 = o0["xr0"] + xp, o0["xr1"] + xp
        m["X_obj"] = [round(X0, 2), round(X1, 2)]
        if z[-1] >= Z - 0.2:
            j = int(np.argmin(np.abs(z - Z))); xt = float(x[j])
            gap = 0.0 if X0 <= xt <= X1 else min(abs(X0 - xt), abs(X1 - xt))
            m["raggiunto"] = True; m["x_vero_a_Z"] = round(xt, 2); m["gap_centro_m"] = round(gap, 2)
            m["margine_bordo_bici_m"] = round(gap - HW_BICI, 2); m["t_arrivo_s"] = round(float(tt[j] - ts), 1)
        else:
            m["raggiunto"] = False; m["z_percorso"] = round(float(z[-1]), 2)
        m["seg"] = seg_vicino(SG, int(ts * 1000), (m.get("blob") or {}).get("box"))
    else:
        m["seg"] = seg_vicino(SG, int(ts * 1000))
    om = [r for r in OM if t0 - 0.2 <= r["ts"] <= t1 + 0.2]
    if om:
        m["cieco_frac"] = round(sum(bool(r.get("cieco")) for r in om) / len(om), 2)
        m["stale_frac"] = round(sum(bool(r.get("stale")) for r in om) / len(om), 2)
    return m


def proponi(m):
    """motivo normalizzato proposto + fiducia, dalle misure. Il maestro guarda i fotogrammi prima di registrare."""
    v0 = (m.get("v0_kmh") or 0) / 3.6
    tr = m.get("trigger") or {}; d = tr.get("d"); h = tr.get("h") or 0
    if not m.get("n_righe"):
        return "registro_senza_frenata", 0.3
    if d is not None and d < 1.0 and v0 > 1.0:
        return "guaina_manubrio_davanti_camera", 0.6
    if m.get("raggiunto") and m.get("gap_centro_m") is not None:
        g = m["gap_centro_m"]
        if (g == 0.0 or g < HW_BICI - 0.2) and (d or 0) > 6.0:
            return "geometria_incerta_lontano", 0.3
        if g == 0.0 or g < HW_BICI - 0.2:
            return ("ostacolo_basso_ci_passa_sopra" if h and h < 0.25 else "ostacolo_non_c_era_ci_passa_attraverso"), 0.75
        if g >= HW_CORR:
            return "ostacolo_vero_fuori_traiettoria_vera", 0.8
        return "passaggio_stretto_daniele_passa", 0.6
    if v0 < 1.4:
        return "bici_quasi_ferma", 0.6
    if m.get("dv_kmh", 0) <= -3 or (0.3 <= m.get("dec_max", 0) < 0.8):
        return "daniele_rallenta_bastava", 0.55
    if tr.get("classe") in ("persona", "veicolo", "bici") and tr.get("moto") not in ("fermo", None):
        return "persona_veicolo_in_moto", 0.5
    if abs(m.get("yaw_med_dps", 0)) >= 8:
        return "curva_ostacolo_esce_dal_corridoio", 0.5
    return "da_guardare", 0.2


def cmd_misura(a):
    out = []
    for sess in a.sessioni.split(","):
        casi = []
        for f in glob.glob(os.path.join(QDIR, "*.json")):
            c = json.load(open(f))
            if (c.get("session") == sess and c.get("stage") == "ombra_freno" and c.get("status") == "open"
                    and (c.get("contesto") or {}).get("tipo") == "asmile_frena_daniele_no"):
                casi.append(c)
        if not casi:
            continue
        meta = json.loads(open(os.path.join(LOGS, "_ombra_freno", sess + ".jsonl")).readline())
        fl = os.path.join(LOGS, sess, "frames_left.csv")
        with open(fl) as fh:
            next(fh); t_first = int(fh.readline().split(",")[1])
        tmin = min(c["contesto"]["t_video_s"][0] for c in casi) * 1000 + t_first - 20000
        tmax = max(c["contesto"]["t_video_s"][1] for c in casi) * 1000 + t_first + 20000
        cal = SC.calib(quando=time.strftime("%Y-%m-%dT%H:%M:%S", time.strptime(sess[8:23], "%Y%m%d_%H%M%S")))
        S = prepara_sensori(leggi_sensori(meta["file_sensori"], tmin, tmax), cal)
        rf = registro_sessione(sess)
        ctx = dict(S=S, reg=leggi_registro(rf) if rf else [], om=leggi_ombra(sess), seg=leggi_seg(sess), t_first=t_first)
        print(sess, "campioni sensori", len(S["t"]), file=sys.stderr)
        print(sess, len(casi), "casi; registro", os.path.basename(rf or "-"), len(ctx["reg"]), "righe freno; bias gz", round(S["bias"], 2),
              "; epoca sterzo centro", cal.get("encoder_center_raw"), file=sys.stderr)
        for c in sorted(casi, key=lambda c: c["contesto"]["t_video_s"][0]):
            m = misura_caso(c, ctx); m["fonti"] = dict(registro=os.path.relpath(rf, ASM) if rf else None,
                                                       sensori="asmile-loggers/asmile-001/_sensors/sensors/" + meta["file_sensori"],
                                                       ombra=f"asmile-loggers/asmile-001/_ombra_freno/{sess}.jsonl",
                                                       seg=f"asmile-loggers/_seg_auto/{sess}/objects_left.csv",
                                                       clip=c["contesto"].get("clip"))
            m["proposta"], m["fiducia"] = proponi(m)
            out.append(m)
    json.dump(out, open(a.out, "w"), indent=1, default=float)
    print(collections.Counter(m["proposta"] for m in out))


def cmd_registra(a):
    """decisioni.json: {id: {motivo, prove, fiducia, gruppo, nota}} ; dubbi: {id: perche}. Aggiunge soltanto al registro."""
    misure = {m["id"]: m for m in json.load(open(a.misure))}
    dec = json.load(open(a.decisioni)); quando = time.strftime("%Y-%m-%dT%H:%M:%S")
    n = 0
    with open(REG_MAESTRO, "a") as fo:
        for cid, d in dec.get("decisi", {}).items():
            f = os.path.join(QDIR, cid + ".json"); c = json.load(open(f))
            if c.get("status") != "open" or c.get("stage") != "ombra_freno" or c["contesto"].get("tipo") != "asmile_frena_daniele_no":
                continue
            m = misure.get(cid, {})
            riga = dict(quando=quando, chi="maestro (D065)", unita="asmile-001", sessione=c["session"], caso_id=cid,
                        t_video_s=c["contesto"]["t_video_s"], tipo="asmile_frena_daniele_no", decisione=d.get("decisione", "non_frenare"),
                        motivo=d["motivo"], spiegazione=d.get("spiegazione"), gruppo=d.get("gruppo"), prove=d.get("prove"), fiducia=d.get("fiducia"),
                        misure={k: m.get(k) for k in ("motivi_asmile", "trigger", "X_obj", "x_vero_a_Z", "gap_centro_m", "margine_bordo_bici_m",
                                                      "v0_kmh", "vmin_kmh", "dec_max", "dv_kmh", "yaw_med_dps", "sterzo_deg", "seg")},
                        fonti=m.get("fonti"), uso=USO.get(d.get("decisione", "non_frenare"), "maestro_perche+freno_negativo"),
                        regola="D064" if d.get("decisione") == "frenare" else "D065", file_decisioni=os.path.basename(a.decisioni))
            fo.write(json.dumps(riga, ensure_ascii=False, default=float) + "\n")
            c["status"] = "deciso_maestro"
            c["resolution"] = dict(chi="maestro (D065)", decisione=d.get("decisione", "non_frenare"), motivo=d["motivo"], quando=quando,
                                   registro="training/perception_pipeline/casi_dubbi/decisioni_maestro.jsonl")
            json.dump(c, open(f, "w"), indent=1, ensure_ascii=False); n += 1
    for cid, perche in dec.get("dubbi", {}).items():
        f = os.path.join(QDIR, cid + ".json"); c = json.load(open(f))
        ci = [x for x in c.get("candidate_interpretations", []) if not str(x.get("reading", "")).startswith("MAESTRO (D065")]
        # la pagina mostra la prima riga che inizia con MAESTRO: il dubbio va in testa (la riga vecchia veniva dal registro sbagliato)
        c["candidate_interpretations"] = [dict(reading="MAESTRO (D065, DUBBIO VERO): " + perche, confidence=0.2, proposta=None,
                                               azione=None)] + ci
        json.dump(c, open(f, "w"), indent=1, ensure_ascii=False)
    print("registrati", n, "dubbi", len(dec.get("dubbi", {})))


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sp = p.add_subparsers(dest="cmd", required=True)
    x = sp.add_parser("misura"); x.add_argument("--sessioni", required=True); x.add_argument("--out", required=True)
    y = sp.add_parser("registra"); y.add_argument("--misure", required=True); y.add_argument("--decisioni", required=True)
    a = p.parse_args()
    cmd_misura(a) if a.cmd == "misura" else cmd_registra(a)
