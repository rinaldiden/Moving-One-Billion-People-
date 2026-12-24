#!/usr/bin/env python3
"""frenate_giro_2412.py — il maestro sul giro del 24/12 17:26 (#001, Asmile v1.2.18: battiti letti ogni 30 ms, D079; freno di Asmile
ATTIVO, sterzo di Asmile attivo). Daniele 24/12, appena rientrato: «passa col maestro il video». Sessione session_20261224_172619.

Stesso metodo di frenate_giro_2312s.py (che si importa e si riusa: stereo del maestro SGBM 1152x648 col controllo sinistra-destra,
percorso vero SOLO da percorso_vero.py con ruota + giroscopio, velocita' SOLO da velocita_ruota.py, corridoio 1,30 m, spazio di frenata
dal profilo dolce di config/soglie_attuazione_001.json). Qui cambia: file del giro, hub con l'orologio finto all'avvio (sensors_20261030_*:
il Pi e' ripartito alle 17:13 con la data del 30/10, la colonna wall si corregge da sola alle 17:13:27), finestra presa dai fotogrammi.
In piu' (novita' della 1.2.18 da misurare):
  `salute`  battiti (asmile_battito_*, asmile_conferme_cadenza), sterzo non disponibile e perche', comandi allo sterzo scritti/non scritti,
            hub_* e IMU/INA vuote nel hub, frenate di emergenza e suoni -> _maestro_giro_2412/salute.json
  `sterzo`  ogni corsa di Asmile: lato chiesto, encoder (AMT22, sale verso DX), giri del VESC (tach: sale = SX), giroscopio; zero
            dell'epoca 24/12 (centro 10475) controllato nei tratti dritti; segno di encoder/motore/giroscopio -> sterzo.json
  `freni`   frenate di Asmile in moto e interventi di Daniele dai registri -> freni.json
  `pagina`  decisioni del maestro (casi_dubbi/decisioni_maestro.jsonl) + al massimo 5 dubbi con video -> http://localhost:8765/casi/<sessione>/
Uso:  ~/.asmile_depth_venv/bin/python training/virtuale/frenate_giro_2412.py stereo|analizza|salute|sterzo|freni|pagina|tutto
Uscite locali (mai su git): asmile-loggers/_maestro_giro_2412/ e asmile-loggers/_clip_casi_001/<sessione>/
"""
import bisect, collections, csv, datetime, glob, html, json, math, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import frenate_giro_2312s as B                 # noqa: E402  metodo del 23/12 (stereo, percorso, corridoio, clip)
from velocita_ruota import velocita_ruota, metri_ruota   # noqa: E402  UNICA fonte della velocita'
import percorso_vero as PV                     # noqa: E402  UNICA funzione del percorso vero
import tempi_video                             # noqa: E402

ASM, LOGS = B.ASM, B.LOGS
SESS = "session_20261224_172619"
OUT = os.path.join(ASM, "asmile-loggers", "_maestro_giro_2412")
CASI = B.CASI
os.makedirs(OUT, exist_ok=True)
BO = os.path.join(LOGS, "_asmile_bordo")
LIMD = os.path.join(LOGS, "_sensors", "limiter_v3")


def _uno(pat):
    l = sorted(glob.glob(pat))
    return os.path.basename(l[-1]) if l else None


BORDO = _uno(os.path.join(BO, "asmile_20261224_1726*.jsonl"))
STERZO = _uno(os.path.join(BO, "sterzo_20261224_1726*.jsonl"))
SESSIONI = {SESS: dict(bordo=BORDO, lim="attivo_20261224_172617.csv", av="avoid_collision_20261224_172617.jsonl", base=10000)}
# hub di questa accensione (Pi ripartito 17:13 con l'orologio finto del 30/10: il nome del file ha la data finta, D memoria 30/10)
SENS = os.path.join(LOGS, "_sensors", "sensors", "sensors_20261030_180021_8a3e5c02.csv")
CENTRO, SALE = 10475, "DX"                       # epoca 24/12 13:15 (config/epoche_sterzo_001.json)
EPOCA = [e for e in json.load(open(os.path.join(ASM, "config", "epoche_sterzo_001.json")))["epoche"] if e.get("centro") == CENTRO][-1]
P2D = 360.0 / 16384                              # passi AMT22 -> gradi (1:1 col manubrio)


def deg(raw):
    return (np.asarray(raw, float) - CENTRO) * P2D   # + = DX (l'AMT22 sale verso DX)


def _wall_meno_mono():
    """wall - t_ms/1000 dalle righe del hub DOPO la correzione dell'orologio (data del 24/12)."""
    x = []
    with open(SENS, errors="ignore") as fh:
        rd = csv.reader(fh); h = next(rd); it, iw = h.index("t_ms"), h.index("wall")
        for r in rd:
            try:
                if r[iw].startswith("2026-12-24"):
                    w = datetime.datetime.fromisoformat(r[iw]).timestamp()
                    x.append(w - int(r[it]) / 1000.0)
            except (ValueError, IndexError):
                pass
            if len(x) > 20000:
                break
    return float(np.median(x))


WALL_MENO_MONO = _wall_meno_mono()
TR = tempi_video.tempi(os.path.join(LOGS, SESS, "frames_right.csv"))
T0V, T1V = TR[0] / 1000.0, TR[-1] / 1000.0


def ora(t_s):
    w = WALL_MENO_MONO + t_s
    return time.strftime("%H:%M:%S", time.localtime(w)) + f".{int((w % 1) * 10)}"


def tv(t_s):
    """secondi dall'inizio del video"""
    return round(t_s - T0V, 1)


# ------------------------------------------------------------------------------------------------ sensori (hub)
_SENS = {}


def _f(x):
    try:
        return float(x)
    except (ValueError, TypeError):
        return np.nan


def sensori():
    if _SENS:
        return _SENS
    a, b = (T0V - 20) * 1000, (T1V + 20) * 1000
    cols = ("t_ms", "enc_wheel_cum", "imu_gz_dps", "imu_ax_g", "brake_out_deg", "brake_target_deg", "enc_steer_raw", "servo_ma",
            "i2c_eta_ms", "ina_eta_ms", "vesc_tach", "vesc_rpm", "vesc_i_motor", "steer_out_a", "lim_source", "gps_sats", "gps_hdop", "enc_t_ms")
    R = {k: [] for k in cols}
    with open(SENS, errors="ignore") as fh:
        rd = csv.reader(fh); h = next(rd); I = {k: h.index(k) for k in cols}
        for x in rd:
            try:
                t = int(x[I["t_ms"]]); c = int(float(x[I["enc_wheel_cum"]]))
            except (ValueError, IndexError):
                continue
            if not a <= t <= b:
                continue
            R["t_ms"].append(t); R["enc_wheel_cum"].append(c)
            for k in cols[2:]:
                R[k].append(x[I[k]] if k == "lim_source" else _f(x[I[k]]))
    o = np.argsort(R["t_ms"], kind="stable")
    T = np.array(R["t_ms"])[o]; C = np.array(R["enc_wheel_cum"])[o]
    A = {k: np.array(R[k])[o] for k in cols[2:]}
    v = np.array([np.nan if q is None else q for q in velocita_ruota(list(T), list(C))])
    t = T / 1000.0
    s = np.array([metri_ruota(q) for q in C])
    G = A["imu_gz_dps"].astype(float); gv = np.isfinite(G)
    Gi = np.interp(t, t[gv], G[gv]) if gv.sum() > 10 else np.zeros_like(t)   # IMU vuota: si interpola (contata in `salute`)
    bias, nf = PV.bias_giro(t, v, Gi)
    yaw = PV.imbardata_dps(Gi, v, bias=bias)
    vv = np.nan_to_num(v, nan=0.0); dec = np.zeros_like(vv); k = 7
    dec[k:-k] = -(vv[2 * k:] - vv[:-2 * k]) / np.maximum(t[2 * k:] - t[:-2 * k], 1e-3)
    _SENS.update(t=t, v=v, s=s, gz=Gi, gz_vuoto=~gv, yaw=yaw, bias=bias, nf=nf, servo=A["brake_out_deg"], servo_t=A["brake_target_deg"],
                 steer=A["enc_steer_raw"], dec=dec, imu_ax=A["imu_ax_g"], servo_ma=A["servo_ma"], i2c_eta=A["i2c_eta_ms"],
                 ina_eta=A["ina_eta_ms"], tach=A["vesc_tach"], rpm=A["vesc_rpm"], imot=A["vesc_i_motor"], steer_a=A["steer_out_a"],
                 lim_src=A["lim_source"], sats=A["gps_sats"], hdop=A["gps_hdop"], enc_t=A["enc_t_ms"])
    return _SENS


# il metodo del 23/12 legge i moduli globali al momento della chiamata: si puntano sui file di questo giro
B.SENS, B.SESSIONI, B.OUT, B.WALL_MENO_MONO = SENS, SESSIONI, OUT, WALL_MENO_MONO
B.sensori, B.ora = sensori, ora
ix = B.ix


# ------------------------------------------------------------------------------------------------ registri di bordo
def righe(path):
    for l in open(path, errors="ignore"):
        try:
            yield json.loads(l)
        except ValueError:
            continue


def tmono(d):
    return d.get("t_mono") if d.get("t_mono") is not None else d.get("t_ms_reg", 0) / 1000.0


def in_sess(t):
    return T0V - 5 <= t <= T1V + 5


def gruppi(ts, gap):
    out = []
    for t in sorted(ts):
        if out and t - out[-1][-1] <= gap:
            out[-1].append(t)
        else:
            out.append([t])
    return out


def salute():
    D = sensori()
    os.makedirs(OUT, exist_ok=True)
    cnt = collections.Counter(); batt_manc, cad, bf_ko, st_disp, cmd_st, conf_st, hubev, sensm, secon, emer, err, bip = ([] for _ in range(12))
    for d in righe(os.path.join(BO, BORDO)):
        c = d.get("cosa") or ""; t = tmono(d); cnt[c] += 1
        if "mancante" in c:
            batt_manc.append(dict(t=t, cosa=c, **{k: d.get(k) for k in ("chi", "eta_ms", "motivo", "attuatore")}))
        elif c == "asmile_conferme_cadenza":
            cad.append(d)
        elif c == "asmile_battito_freno" and d.get("battito") != "ok":
            bf_ko.append(dict(t=t, ko=d.get("ko"), motivi=d.get("motivi")))
        elif c == "asmile_v1_sterzo":
            st_disp.append((t, d.get("disponibile"), d.get("motivo")))
        elif c == "asmile_comando_sterzo":
            cmd_st.append((t, d.get("scritto"), d.get("azione"), d.get("regola"), d.get("lato"), (d.get("motivo") or "")[:160]))
        elif c == "asmile_conferma_sterzo":
            conf_st.append((t, d.get("disponibile"), d.get("stato"), d.get("motivo"), d.get("eta_ms")))
        elif c.startswith("hub_"):
            hubev.append(dict(t=t, cosa=c, motivo=d.get("motivo")))
        elif c in ("asmile_sensori_mancanti", "asmile_sensori_tornati"):
            sensm.append(dict(t=t, cosa=c, motivo=d.get("motivo")))
        elif c == "asmile_avviso_secondario":
            secon.append((t, tuple(d.get("mancano") or [])))
        elif c == "emergenza":
            emer.append(d)
        elif c == "errore":
            err.append(dict(t=t, motivo=d.get("motivo")))
        if any(k in c for k in ("bip", "suono", "buzzer", "cicalino")):
            bip.append(dict(t=t, cosa=c, motivo=d.get("motivo")))
    sterzo_ev = collections.Counter(); st_hub = []
    for d in righe(os.path.join(BO, STERZO)):
        c = d.get("cosa") or ""; sterzo_ev[c] += 1
        if c.startswith("hub_") or "errore" in c:
            st_hub.append(dict(t=tmono(d), cosa=c, motivo=d.get("motivo")))
    lim_ev = collections.Counter()
    for f in (SESSIONI[SESS]["av"],):
        p = os.path.join(LIMD, f)
        if os.path.exists(p):
            for d in righe(p):
                lim_ev[d.get("cosa") or d.get("evento") or "?"] += 1
    # sterzo non disponibile: intervalli
    nd = []; cur = None
    for t, ok, mot in st_disp:
        if ok is False and cur is None:
            cur = [t, None, mot]
        elif ok and cur is not None:
            cur[1] = t; nd.append(cur); cur = None
    if cur is not None:
        cur[1] = T1V; nd.append(cur)
    mot_nd = collections.Counter(); dur_mot = collections.defaultdict(float); nd_moto = []
    for a, b, m in nd:
        key = (m or "?").split(":")[-1].strip()[:60] if m else "?"
        mot_nd[key] += 1; dur_mot[key] += b - a
        i0, i1 = ix(D["t"], a), ix(D["t"], b)
        vmax = float(np.nanmax(D["v"][i0:i1 + 1])) if i1 >= i0 else float("nan")
        if np.isfinite(vmax) and vmax >= 0.8:
            nd_moto.append(dict(t=round(a, 2), tv=tv(a), ora=ora(a), durata_s=round(b - a, 2), v_max_kmh=round(vmax * 3.6, 1), motivo=m))
    # hub nel tratto del video
    i0, i1 = ix(D["t"], T0V), ix(D["t"], T1V)
    tt = D["t"][i0:i1]

    def buchi(maschera):
        m = maschera[i0:i1]; out = []; st = None
        for k, x in enumerate(m):
            if x and st is None:
                st = k
            elif not x and st is not None:
                out.append((tt[st], tt[k - 1])); st = None
        if st is not None:
            out.append((tt[st], tt[-1]))
        return out
    imu_b = buchi(~np.isfinite(D["imu_ax"])); ina_b = buchi(~np.isfinite(D["servo_ma"]))
    dt = np.diff(tt)
    hub = dict(righe=int(i1 - i0), periodo_ms_p50=round(float(np.median(dt)) * 1000, 1), buco_righe_max_ms=round(float(dt.max()) * 1000, 1),
               imu_vuota_righe=int((~np.isfinite(D["imu_ax"][i0:i1])).sum()), imu_buchi=len(imu_b),
               imu_buco_max_s=round(max((b - a for a, b in imu_b), default=0.0), 2),
               imu_buchi_lunghi=[dict(tv=tv(a), ora=ora(a), s=round(b - a, 2)) for a, b in imu_b if b - a >= 0.2][:20],
               ina_vuota_righe=int((~np.isfinite(D["servo_ma"][i0:i1])).sum()), ina_buchi=len(ina_b),
               ina_buco_max_s=round(max((b - a for a, b in ina_b), default=0.0), 2),
               i2c_eta_ms_max=float(np.nanmax(D["i2c_eta"][i0:i1])) if np.isfinite(D["i2c_eta"][i0:i1]).any() else None,
               i2c_eta_ms_p99=float(np.nanpercentile(D["i2c_eta"][i0:i1], 99)) if np.isfinite(D["i2c_eta"][i0:i1]).any() else None,
               ina_eta_ms_max=float(np.nanmax(D["ina_eta"][i0:i1])) if np.isfinite(D["ina_eta"][i0:i1]).any() else None,
               tach_presente=round(float(np.isfinite(D["tach"][i0:i1]).mean()), 3),
               encoder_sterzo_presente=round(float(np.isfinite(D["steer"][i0:i1]).mean()), 3))
    # emergenze in episodi
    eg = []
    for g in gruppi([tmono(d) for d in emer], 1.0):
        ds = [d for d in emer if g[0] <= tmono(d) <= g[-1]]
        o = (ds[0].get("oggetti") or [{}])[0]
        j0, j1 = ix(D["t"], g[0]), ix(D["t"], g[-1] + 2.0)
        sv = D["servo"][j0:j1]
        eg.append(dict(t=round(g[0], 2), tv=tv(g[0]), ora=ora(g[0]), n=len(ds), v_kmh=round(float(np.nan_to_num(D["v"][j0])) * 3.6, 1),
                       d=ds[0].get("d"), motivo=ds[0].get("motivo"), oggetto=f"{o.get('classe')} {o.get('d')} m [{o.get('xr0')},{o.get('xr1')}] {o.get('moto')}",
                       servo_max=round(float(np.nanmax(sv)), 1) if np.isfinite(sv).any() else None,
                       dec_max=round(float(np.nanmax(D["dec"][j0:j1])), 2),
                       suono=[b_ for b_ in bip if g[0] - 0.5 <= b_["t"] <= g[-1] + 2.0][:3]))
    cad_s = dict(n=len(cad), letture=[d.get("letture") for d in cad],
                 ogni_ms_p50=[d.get("ogni_ms_p50") for d in cad], ogni_ms_p95_max=max((d.get("ogni_ms_p95") or 0 for d in cad), default=None),
                 ogni_ms_max=max((d.get("ogni_ms_max") or 0 for d in cad), default=None),
                 eta_freno_ms_max=max((d.get("eta_freno_ms_max") or 0 for d in cad), default=None),
                 eta_sterzo_ms_max=max((d.get("eta_sterzo_ms_max") or 0 for d in cad), default=None),
                 sopra_160=[dict(tv=tv(tmono(d)), freno=d.get("eta_freno_ms_max"), sterzo=d.get("eta_sterzo_ms_max")) for d in cad
                            if (d.get("eta_freno_ms_max") or 0) > 160 or (d.get("eta_sterzo_ms_max") or 0) > 160])
    cs = collections.Counter((s_, a_) for _, s_, a_, *_ in cmd_st)
    non_scritti = collections.Counter(m.split("|")[-1].strip()[:80] for _, s_, _, _, _, m in cmd_st if not s_)
    out = dict(sessione=SESS, bordo=BORDO, sterzo=STERZO, video=dict(t0=T0V, t1=T1V, durata_s=round(T1V - T0V, 1), ora0=ora(T0V), ora1=ora(T1V)),
               conteggi_bordo=dict(cnt.most_common()), battito_mancante=dict(n=len(batt_manc), righe=batt_manc[:30]),
               conferme_cadenza=cad_s, battito_freno_ko=dict(n=len(bf_ko), motivi=dict(collections.Counter(str(x["motivi"]) for x in bf_ko)),
                                                             primi=[dict(tv=tv(x["t"]), **x) for x in bf_ko[:5]]),
               sterzo_non_disponibile=dict(volte=len(nd), secondi=round(sum(b - a for a, b, _ in nd), 1), per_motivo={k: dict(volte=mot_nd[k], s=round(dur_mot[k], 1)) for k in mot_nd},
                                           in_moto=nd_moto),
               conferma_sterzo_stati=dict(collections.Counter(str(x[2]) for x in conf_st)),
               comandi_sterzo=dict(scritti=sum(1 for x in cmd_st if x[1]), non_scritti=sum(1 for x in cmd_st if not x[1]),
                                   per_azione={f"{'scritto' if k[0] else 'NON scritto'} {k[1]}": n for k, n in cs.most_common()},
                                   motivi_non_scritti=dict(non_scritti.most_common(12))),
               hub_eventi=hubev + st_hub, sensori_mancanti=sensm, avviso_secondario=dict(n=len(secon), mancano=dict(collections.Counter(",".join(secon_[1]) for secon_ in secon))),
               hub=hub, emergenze=eg, errori=err[:30], suoni_bordo=bip[:40], eventi_sterzo=dict(sterzo_ev.most_common()), eventi_avoid=dict(lim_ev.most_common()))
    json.dump(out, open(os.path.join(OUT, "salute.json"), "w"), indent=1, ensure_ascii=False, default=str)
    print(json.dumps({k: out[k] for k in ("video", "battito_mancante", "conferme_cadenza", "battito_freno_ko", "sterzo_non_disponibile", "comandi_sterzo",
                                          "hub", "avviso_secondario")}, ensure_ascii=False, default=str)[:6000])
    print("emergenze", len(eg)); [print("  ", e) for e in eg]
    print("hub_eventi", out["hub_eventi"][:10]); print("errori", err[:10]); print("eventi sterzo", out["eventi_sterzo"])


# ------------------------------------------------------------------------------------------------ sterzo
def sterzo():
    D = sensori(); t = D["t"]; raw = D["steer"]; ok = np.isfinite(raw)
    att, sce, errs = [], [], []
    for d in righe(os.path.join(BO, STERZO)):
        c = d.get("cosa")
        if c == "sterzo_attuazione":
            att.append(d)
        elif c == "sterzo_scelta":
            sce.append(d)
        elif c and ("errore" in c or c == "sterzo_calib"):
            errs.append(d)
    # 1) fattore posizione del servizio -> AMT22 del hub (il servizio lavora in passi "1:5", centro virtuale 8192)
    P, Rw = [], []
    for d in att:
        i = ix(t, d["t_ms"] / 1000.0)
        if ok[i] and abs(t[i] - d["t_ms"] / 1000.0) < 0.05:
            P.append(d["pos"]); Rw.append(raw[i])
    fit = np.polyfit(Rw, P, 1).tolist() if len(P) >= 5 else None
    # 2) zero: tratti dritti (ruota >= 2 m/s, |imbardata| < 1,5 gradi/s per >= 1 s)
    vv = np.nan_to_num(D["v"]); yw = D["yaw"]
    m = (vv >= 2.0) & (np.abs(yw) < 3.0) & ok
    dr = []; st = None
    for k in range(len(t)):
        if m[k] and st is None:
            st = k
        elif not m[k] and st is not None:
            if t[k - 1] - t[st] >= 0.8:
                dr.append((st, k))
            st = None
    ang_dr = np.concatenate([deg(raw[a:b]) for a, b in dr]) if dr else np.array([])
    pesi = [t[b - 1] - t[a] for a, b in dr]
    # 3) segno: angolo (+DX) contro curvatura (imbardata/v, + = destra) in moto
    mm = (vv >= 1.5) & ok
    curv = yw[mm] / np.maximum(vv[mm], 0.1); ang = deg(raw[mm])
    corr_ang_curv = float(np.corrcoef(ang, curv)[0, 1]) if mm.sum() > 100 else None
    # zero dalla retta angolo = a + b * curvatura (in moto, curve dolci |k| < 0,15 1/m): a = angolo di manubrio a curvatura nulla
    mk = np.abs(curv) < 0.15
    zero_retta = np.polyfit(curv[mk], ang[mk], 1).tolist() if mk.sum() > 100 else None
    # tach: sale = manubrio verso SX -> derivata opposta a quella dell'encoder (+DX)
    tk = D["tach"]; mt = np.isfinite(tk) & ok
    corr_tach = None
    if mt.sum() > 200:
        ti = t[mt]; dE = np.diff(deg(raw[mt])); dT = np.diff(tk[mt]); dd = np.diff(ti)
        q = (dd < 0.05) & ((np.abs(dE) > 0.05) | (np.abs(dT) > 0))
        corr_tach = float(np.corrcoef(dE[q], dT[q])[0, 1]) if q.sum() > 50 else None
    # 4) ogni corsa di Asmile
    corse = []
    for d in att:
        ta, tb = d["t_ms"] / 1000.0, d["t_ms_fine"] / 1000.0
        i0, i1 = ix(t, ta), ix(t, max(tb, ta + 0.1))
        e0, e1 = deg(raw[i0]) if ok[i0] else np.nan, deg(raw[i1]) if ok[i1] else np.nan
        seg = deg(raw[i0:i1 + 1]); seg = seg[np.isfinite(seg)]
        vers = 1 if d.get("lato") == "dx" else -1
        mov = (e1 - e0)
        estremo = float((seg.max() - e0) if vers > 0 else (e0 - seg.min())) if len(seg) else np.nan
        contro = float((e0 - seg.min()) if vers > 0 else (seg.max() - e0)) if len(seg) else np.nan
        ta_ = tk[i0:i1 + 1]; ta_ = ta_[np.isfinite(ta_)]
        dtach = float(ta_[-1] - ta_[0]) if len(ta_) >= 2 else None
        j1 = ix(t, tb + 1.5)
        y0 = float(np.nanmean(yw[ix(t, ta - 0.3):i0 + 1])); y1 = float(np.nanmean(yw[i1:j1 + 1]))
        v0 = float(np.nan_to_num(D["v"][i0]))
        sc = next((s for s in sce if abs(s.get("t_ms", 0) - d["t_ms"]) < 60), {})
        # contro la mano: corrente del motore >= 15 A mentre il manubrio NON va nel verso chiesto (< 2 gradi/s), in secondi
        ii = np.arange(i0, i1 + 1); Im = np.abs(np.nan_to_num(D["imot"][ii])); aa = deg(raw[ii])
        vel = np.gradient(aa, t[ii]) * vers if len(ii) > 2 else np.zeros(len(ii))
        dtt = np.diff(np.concatenate([t[ii], [t[ii][-1] + 0.02]])) if len(ii) else np.array([])
        s15 = float((dtt * (Im >= 15)).sum()); contro_mano = float((dtt * ((Im >= 15) & (vel < 2.0))).sum())
        corse.append(dict(n=d.get("n"), t=round(ta, 2), tv=tv(ta), ora=ora(ta), lato=d.get("lato"), gradi=d.get("gradi"), regola=d.get("regola"),
                          tipo=d.get("tipo"), esito=d.get("esito"), motivo=(d.get("motivo") or "")[:120], durata_s=round(tb - ta, 2),
                          gradi_fatti_servizio=d.get("gradi_fatti"), i_mot_max=d.get("i_mot_max"), ritardo_ms=d.get("ritardo_ms"),
                          v_kmh=round(v0 * 3.6, 1), ang0=round(float(e0), 1), ang1=round(float(e1), 1),
                          mosso_verso_chiesto=round(float(mov * vers), 1), max_nel_verso=round(estremo, 1), max_contro=round(contro, 1),
                          dtach=dtach, tach_coerente=(None if dtach is None or abs(dtach) < 2 else bool(np.sign(-dtach) == np.sign(mov) or abs(mov) < 0.5)),
                          yaw_prima=round(y0, 1), yaw_dopo=round(y1, 1), s_sopra_15A=round(s15, 2), s_contro_mano=round(contro_mano, 2),
                          arrivato=d.get("arrivato"), perche=(sc.get("motivo") or "")[:200], limitato_da=sc.get("limitato_da")))
    esiti = collections.Counter(c["esito"] for c in corse)
    giuste = [c for c in corse if c["mosso_verso_chiesto"] >= 1.0]
    contrarie = [c for c in corse if c["mosso_verso_chiesto"] <= -1.0]
    out = dict(epoca=dict(centro=CENTRO, sale_verso=SALE, dx=EPOCA.get("dx_max"), sx=EPOCA.get("sx_max")),
               calib_servizio=[{k: e.get(k) for k in ("cosa", "centro", "lo", "hi", "epoca", "sale_verso", "segno_vesc", "script", "motivo", "esito")} for e in errs],
               fit_pos_servizio_da_amt22=fit,
               dritto=dict(tratti=len(dr), secondi=round(sum(pesi), 1), ang_mediano_deg=round(float(np.median(ang_dr)), 2) if len(ang_dr) else None,
                           p10=round(float(np.percentile(ang_dr, 10)), 2) if len(ang_dr) else None, p90=round(float(np.percentile(ang_dr, 90)), 2) if len(ang_dr) else None,
                           passi_dal_centro=round(float(np.median(ang_dr)) / P2D) if len(ang_dr) else None),
               zero_da_curvatura=dict(retta_gradi_per_1_m_e_zero=zero_retta, campioni=int(mk.sum()),
                                      nota="angolo (gradi, +DX) = pendenza x curvatura + zero; zero = errore del centro 10475 in gradi"),
               segno=dict(corr_angolo_curvatura=corr_ang_curv, atteso="positivo (AMT22 +DX, imbardata + destra)",
                          corr_dencoder_dtach=corr_tach, atteso_tach="negativo (tach sale = SX, encoder sale = DX)"),
               corse=dict(n=len(corse), esiti=dict(esiti), mosse_verso_chiesto=len(giuste), mosse_contro=len(contrarie), elenco=corse))
    json.dump(out, open(os.path.join(OUT, "sterzo.json"), "w"), indent=1, ensure_ascii=False, default=str)
    print(json.dumps({k: v for k, v in out.items() if k != "corse"}, ensure_ascii=False, default=str))
    print("corse", len(corse), dict(esiti), "verso giusto", len(giuste), "contro", len(contrarie))
    for c in corse:
        print(f"  {c['tv']:6.1f}s {c['ora']} {c['lato']} {c['gradi']}° {c['regola']} {c['esito']:14s} v={c['v_kmh']} ang {c['ang0']}->{c['ang1']} "
              f"verso={c['mosso_verso_chiesto']} contro={c['max_contro']} 15A={c['s_sopra_15A']}s manoContro={c['s_contro_mano']}s tach={c['dtach']} coer={c['tach_coerente']} I={c['i_mot_max']} yaw {c['yaw_prima']}->{c['yaw_dopo']} | {c['motivo'][:60]}")


# ------------------------------------------------------------------------------------------------ frenate dai registri
FRENI_AZ = B.FRENI_AZ


def freni():
    D = sensori(); Bd = B.bordo(SESS)
    fr = [x for x in Bd["v1"] if x.get("azione") in FRENI_AZ and in_sess(x["t_ms"] / 1000.0)]
    eps = []
    for g in gruppi([x["t_ms"] / 1000.0 for x in fr], 1.0):
        xs = [x for x in fr if g[0] <= x["t_ms"] / 1000.0 <= g[-1]]
        i0, i1 = ix(D["t"], g[0]), ix(D["t"], g[-1] + 1.5)
        v0 = float(np.nan_to_num(D["v"][i0]))
        if v0 < 0.8 and float(np.nanmax(np.nan_to_num(D["v"][i0:i1 + 1]))) < 0.8:
            continue                                  # bici ferma: niente episodio in moto
        sv = D["servo"][i0:i1]; dec = D["dec"][i0:i1]; tt = D["t"][i0:i1]
        smax = float(np.nanmax(sv)) if np.isfinite(sv).any() else None
        t_morso = next((float(tt[k]) for k in range(len(tt)) if np.isfinite(sv[k]) and sv[k] >= B.MORSO_DEG), None)
        dan = [float(dec[k]) for k in range(len(tt)) if dec[k] >= 0.8 and (not np.isfinite(sv[k]) or sv[k] < 33)]
        regs = collections.Counter(f"{x['azione']} {x['regola']}" for x in xs)
        o = next((oo for x in xs for oo in x.get("oggetti", []) if oo.get("tenuto")), {})
        eps.append(dict(t=round(g[0], 2), tv=tv(g[0]), ora=ora(g[0]), durata_s=round(g[-1] - g[0], 2), n=len(xs), v_kmh=round(v0 * 3.6, 1),
                        regole=dict(regs.most_common(4)), motivo=xs[0]["motivo"][:160], oggetto=f"{o.get('classe')} {o.get('d')} m [{o.get('xr0')},{o.get('xr1')}]",
                        servo_max=round(smax, 1) if smax is not None else None, morso=t_morso is not None,
                        dec_max=round(float(np.nanmax(dec)), 2) if len(dec) else None, daniele_dec=round(max(dan), 2) if dan else None,
                        v_fine_kmh=round(float(np.nan_to_num(D["v"][i1])) * 3.6, 1)))
    # interventi di Daniele senza richiesta di Asmile: decel >= 1,0 m/s2 col servo sotto 33 gradi, in moto
    fr_t = [x["t_ms"] / 1000.0 for x in fr]
    i0, i1 = ix(D["t"], T0V), ix(D["t"], T1V)
    cand = [D["t"][k] for k in range(i0, i1) if D["dec"][k] >= 1.0 and np.nan_to_num(D["v"][k]) >= 1.0 and (not np.isfinite(D["servo"][k]) or D["servo"][k] < 33)]
    dani = []
    for g in gruppi(cand, 0.6):
        if g[-1] - g[0] < 0.2:
            continue
        j0, j1 = ix(D["t"], g[0]), ix(D["t"], g[-1])
        k = bisect.bisect_left(fr_t, g[0] - 1.5)
        asm = any(g[0] - 1.5 <= fr_t[q] <= g[-1] for q in range(k, min(k + 50, len(fr_t))))
        dani.append(dict(t=round(g[0], 2), tv=tv(g[0]), ora=ora(g[0]), durata_s=round(g[-1] - g[0], 2), v_kmh=round(float(np.nan_to_num(D["v"][j0])) * 3.6, 1),
                         dec_max=round(float(np.nanmax(D["dec"][j0:j1 + 1])), 2), v_fine_kmh=round(float(np.nan_to_num(D["v"][j1])) * 3.6, 1), asmile_chiedeva=asm))
    out = dict(frenate_asmile_in_moto=eps, daniele=dani)
    json.dump(out, open(os.path.join(OUT, "freni.json"), "w"), indent=1, ensure_ascii=False)
    print("frenate di Asmile in moto", len(eps), "morso", sum(e["morso"] for e in eps))
    for e in eps:
        print(f"  {e['tv']:6.1f}s {e['ora']} {e['v_kmh']:4.1f}->{e['v_fine_kmh']:4.1f} km/h {e['regole']} servo {e['servo_max']} dec {e['dec_max']} dan {e['daniele_dec']} | {e['oggetto']} | {e['motivo'][:70]}")
    print("Daniele (decel senza servo)", len(dani))
    for e in dani:
        print(f"  {e['tv']:6.1f}s {e['ora']} {e['v_kmh']}->{e['v_fine_kmh']} dec {e['dec_max']} asmile_chiedeva={e['asmile_chiedeva']}")


# ------------------------------------------------------------------------------------------------ maestro: decisioni e dubbi
# Parole di Daniele dopo il giro (24/12 sera, dal coordinatore, testuali). Nessun vocale in bici per questo giro (vocali.jsonl vuoto).
DANIELE_DISSE = ("«in una curva a sx lo sterzo mi ha corretto male verso dx. il freno mi ha perso qualche frenata che doveva fare. sullo sterzo in "
                 "tante occasioni mi ha tenuto troppo, in alcune perfetto. dobbiamo migliorare un pò, c'è stata anche una impuntata perchè non ha "
                 "frenato. siamo vicini!»")
# Episodi della stereo riguardati a occhio sui fotogrammi (t di video). "persa" = ostacolo vero sul percorso vero, Asmile non ha frenato.
VISTO = {
    411.3: ("persa", "fondo della via contro il muro, la strada gira a sinistra: 13 km/h, Asmile solo «rallenta»/«libero» (vedi dubbio 2)"),
    414.7: ("persa", "stesso muro di fondo, 3,9 m sul bordo destro, poi fermata con impuntata (vedi dubbio 2)"),
    415.5: ("persa", "stesso muro di fondo (vedi dubbio 2)"),
    525.9: ("persa", "muro/portone davanti dopo la correzione a destra in curva a sinistra; Asmile «libero», tu ti fermi a 2,0 m/s² (vedi dubbio 3)"),
    481.1: ("dubbio", "auto parcheggiata al buio a 7,7 -> 4,9 m (vedi dubbio 1)"),
    462.3: ("dubbio", "bordo della strada / cordolo con ghiaia davanti a 6-7 km/h, al buio (vedi dubbio 5)"),
    366.9: ("falso", "riquadro sul pave' a terra: stereo di notte"),
    384.1: ("di lato", "portone in fondo mentre la via gira a destra: tu giri, Asmile frena dolce e sterza a destra come te (D020)"),
    396.3: ("di lato", "muro in fondo in curva: tu giri a sinistra e il muro esce (D020)"),
    521.3: ("di lato", "spigolo del muro a sinistra mentre giri a destra (D020)"),
    608.9: ("di lato", "edificio coi portici in fondo, tu giri a destra (D020)"),
    612.5: ("di lato", "pilastri a lato della via (D020)"),
    441.3: ("vero", "auto ferme a destra in curva: Asmile frena a 443,5 s (B3, 41 gradi)"),
}
# t (s di video) dell'impuntata e della curva a sx corretta a dx
T_IMPUNTATA, T_CURVA_SX = 415.8, 527.0


def _caso_id(t):
    return f"2412_{int(round(t * 10)):05d}"


def decisioni(A, St, Fr):
    """decisioni del maestro (D065): solo quello che regole + verita' coprono. Si aggiunge al registro, l'ultima riga per caso vince."""
    out = []; quando = time.strftime("%Y-%m-%dT%H:%M:%S")
    base = dict(quando=quando, chi="maestro (D065)", unita="asmile-001", sessione=SESS)
    for e in A["episodi"]:
        tv_ = round(e["t_sess"], 1); vis = VISTO.get(tv_)
        dan = e["daniele"]["t"] is not None and e["daniele"]["dec_max"] >= 1.0
        if vis and vis[0] == "dubbio":
            continue
        if vis and vis[0] == "persa":
            d = dict(decisione="frenare", motivo="ostacolo_vero_in_traiettoria_vera", fiducia="alta",
                     spiegazione=f"frenata PERSA: {vis[1]}", uso="maestro_perche+freno_come")
        elif e["classe"] == "OK":
            d = dict(decisione="frenare_ok", motivo="frenata_giusta_morde", fiducia="alta", spiegazione=e["perche"], uso="maestro_perche+freno_come")
        elif e["kind"] == "rotta" or (vis and vis[0] == "di lato"):
            d = dict(decisione="non_frenare", motivo="ostacolo_vero_fuori_traiettoria_vera", fiducia="alta" if vis else "media",
                     spiegazione=(vis[1] if vis else "ostacolo dove andava la bici in quell'istante, ma tu giri e non ci arrivi (D020)"),
                     uso="maestro_perche+freno_negativo")
        elif vis and vis[0] == "falso":
            d = dict(decisione="non_frenare", motivo="ostacolo_che_non_c_era", fiducia="alta", spiegazione=vis[1], uso="maestro_perche+freno_negativo")
        elif not dan and e["v_dmin"] >= 0.8:
            d = dict(decisione="non_frenare", motivo="ostacolo_che_non_c_era", fiducia="media",
                     spiegazione="la stereo del maestro (di notte) vede qualcosa sul percorso vero, ma tu ci passi sopra senza frenare: non c'era",
                     uso="maestro_perche+freno_negativo")
        else:
            continue                                   # Daniele frena e non l'ho guardato: resta NON VERIFICATO nel rapporto
        out.append(dict(base, caso_id=_caso_id(e["t0"] - T0V), t_video_s=[tv_, round(e["t1"] - T0V, 1)], tipo=f"stereo_{e['kind']}",
                        prove=[f"stereo maestro: ostacolo da {e['d0']} a {e['dmin']} m, fascia [{e['e0']:+.2f},{e['e1']:+.2f}] m, {e['v0'] * 3.6:.1f} km/h, spazio di frenata {e['sf0']} m",
                               f"Asmile: {e['classe']} {e['perche'][:120]}", f"Daniele: decel {e['daniele']['dec_max']} m/s2"], **d))
    # sterzo: la corsa ferma per VERSO SBAGLIATO = la tua mano (49 corse su 55 nel verso chiesto, segni coerenti)
    for c in St["corse"]["elenco"]:
        if c["esito"] == "STOP" and "VERSO" in c["motivo"]:
            out.append(dict(base, caso_id=_caso_id(c["t"] - T0V), t_video_s=[c["tv"], round(c["tv"] + c["durata_s"], 1)], tipo="sterzo_verso_sbagliato",
                            decisione="mano_di_daniele", motivo="daniele_raddrizza_contro_asmile", fiducia="alta", uso="sterzo_come",
                            spiegazione="Asmile chiedeva SX in curva a sinistra (B2, ringhiera a destra) e il manubrio e' andato a DX con 27 A di motore verso SX: "
                                        "solo la tua mano puo' farlo. Il controllo del servizio ha fermato il motore subito: giusto. Non e' un segno invertito.",
                            prove=[f"corse nel verso chiesto {St['corse']['mosse_verso_chiesto']}/{St['corse']['n']}", f"correlazione angolo-curvatura {St['segno']['corr_angolo_curvatura']:.2f}",
                                   f"tach contro encoder {St['segno']['corr_dencoder_dtach']:.2f} (atteso negativo)", f"giroscopio {c['yaw_prima']} -> {c['yaw_dopo']} gradi/s"]))
    return out


DUBBI = [
    dict(t=481.1, titolo="1 — Auto parcheggiata al buio: Asmile prima ti sposta a destra (3 s), frena solo dopo 1,8 s; tu ti fermi",
         classe="dubbio: fermarsi o passare a destra?",
         asmile=["17:34:23,5-24,7 vede il <b>veicolo</b> a 8,2 m al centro: «passaggio a dx: sposta 0,80 m» (B4) e sterza a DX 12° per <b>3,0 s</b> (corrente fino a 28,9 A, 0,9 s contro la tua mano)",
                 "frenata chiesta solo a 17:34:26,5 (O1 «veicolo 3,6 m fermo al centro: decel 1,60»), servo 43,9° (morde)"],
         maestro=["stereo del maestro: ostacolo nel percorso vero da 7,9 a 0,9 m, 10 km/h, spazio di frenata 7,9 m: la frenata parte 1,8 s dopo",
                  "la bici si ferma a 17:34:27-28 vicino all'auto; non so se volevi fermarti (strada chiusa) o passare: per questo lo chiedo"],
         daniele=["ti fermi tu (1,2 m/s² oltre al freno di Asmile)", "hai detto: «sullo sterzo in tante occasioni mi ha tenuto troppo»"],
         domanda="Qui Asmile doveva:", opzioni=["fermarsi: l'auto chiudeva la strada", "passare a destra senza frenare", "frenare presto e passare piano a destra", "non so"]),
    dict(t=414.9, titolo="2 — Fondo della via contro il muro a 13 km/h: Asmile solo «rallenta», poi l'IMPUNTATA (17:33:18-21)",
         classe="frenata PERSA (decisa dal maestro); il dubbio e' la regola",
         asmile=["17:33:14,9-19,1 muri a 7,2-7,8 m «davanti in curva»: <b>rallenta</b> (B3, D020: «frena se resta nel corridoio curvo e si avvicina») alternato a «libero»; "
                 "il freno resta alla precarica 20-28° (sotto il morso di 35°)",
                 "17:33:19,4 il limiter vede l'impuntata (IMU) e molla: <b>anti_impuntata</b>, tetto 14° per 22 cicli"],
         maestro=["13,0 km/h, spazio di frenata 11 m: il muro di fondo era dentro lo spazio da 17:33:15; la via gira a sinistra solo all'ultimo",
                  "ruota da 13 a 0 km/h in 1,9 s, decelerazione 3,46 m/s² col servo a 0: <b>e' la tua frenata</b>, tardi, con la ruota che si pianta",
                  "regola D020 qui sbaglia: la decisione «resta e si avvicina» salta a ogni fotogramma (rallenta/libero/rallenta) e non diventa mai frenata"],
         daniele=["frenata tua a 3,46 m/s² a 17:33:19,9 col servo a 0", "hai detto: «c'è stata anche una impuntata perchè non ha frenato» e «il freno mi ha perso qualche frenata»"],
         domanda="Regola da qui in poi: in una via che finisce contro un muro e gira all'ultimo, sopra 10 km/h Asmile:",
         opzioni=["frena fino a passo d'uomo prima della curva", "rallenta a 8 m e frena forte a 4 m", "giusto rallentare: la frenata la faccio io", "non so"]),
    dict(t=527.0, titolo="3 — Curva a SINISTRA: Asmile ti corregge a DESTRA verso il portone, poi «libero» col muro davanti (17:35:10,7)",
         classe="la correzione sbagliata che hai sentito tu: segni giusti, regola sbagliata",
         asmile=["17:35:10,7 <b>S8</b> «centro fra i muri (sx 0,03 dx 1,38): sposta 0,40 m»: 12,9° a DESTRA, arrivato (12,5° fatti, 18 A, 1,25 s)",
                 "subito dopo B4 «muri 4,5 m al centro, passaggio a dx» e poi «libero»: nessuna frenata col portone davanti; la frenata SG arriva a bici gia' ferma"],
         maestro=["eri in curva a sinistra: giroscopio -12,7°/s, manubrio -8,4° (SX); dopo la correzione manubrio +4,3° (DX) e giroscopio a 0: la curva si e' chiusa",
                  "NON e' un segno invertito: encoder verso DX (+12,7°), giri del VESC -16 (= DX), giroscopio verso destra; zero dell'epoca rispettato (dritto +0,7°, retta +1,7°)",
                  "e' la regola S8: il muro INTERNO della curva a 3 cm dal bordo bici la fa spingere fuori, verso il muro di fronte, e il muro di fronte non lo frena"],
         daniele=["ti fermi tu davanti al portone (2,0 m/s²)", "hai detto: «in una curva a sx lo sterzo mi ha corretto male verso dx»"],
         domanda="In curva, col muro interno vicino, Asmile deve:", opzioni=["non spingere fuori: seguire la mia curva e frenare dolce se serve",
                                                                            "spingere fuori solo se davanti e' libero", "giusto spingere fuori, ma meno", "non so"]),
    dict(t=559.8, titolo="4 — Ti tiene troppo: Asmile spinge a SX per 1,8 s a 25 A, il manubrio non si muove (17:35:43,5)",
         classe="sterzo contro la tua mano",
         asmile=["B3 «muri 5,8 m davanti in curva: rallenta dolce e sterza piano sx (passaggio)», 5,5° a SX, «sterzo ridotto: meta' del libero»",
                 "<b>1,77 s</b> di corsa, corrente fino a 25 A, 0,8 s sopra 15 A col manubrio fermo (fatti 0,2° su 5,5): poi rilascia per tempo scaduto",
                 "nello stesso momento frena (B3/SG/V1 fino a 47,9°)"],
         maestro=["giro intero: 55 corse, 61 s; 15,7 s sopra 15 A, <b>6,4 s contro la tua mano</b> (corrente >= 15 A e manubrio che non va dove chiede)",
                  "23 corse su 55 finiscono «non arrivato entro il tempo massimo»: il motore spinge fino al tempo massimo invece di accorgersi della mano",
                  "perfette (arrivate, niente contrasto): 15 su 55, quasi tutte B4/S8 piccole (3-8°) a 5-12 A"],
         daniele=["tieni il manubrio e ti fermi davanti al muro (2,0 m/s² oltre al freno)", "hai detto: «in tante occasioni mi ha tenuto troppo, in alcune perfetto»"],
         domanda="Quando Asmile sente la tua mano contro (motore >= 15 A e manubrio fermo):",
         opzioni=["molla subito (0,3 s)", "molla dopo 0,5 s", "spinge ma con meno forza", "non so"]),
    dict(t=462.3, titolo="5 — Bordo della strada / cordolo al buio a 6-7 km/h: Asmile «libero», tu freni (17:34:02-06)",
         classe="dubbio: era un ostacolo da frenare?",
         asmile=["B3 «muri 9-11 m davanti ma si sta curvando»: allerta; poi «libero». Nessuna frenata (servo 0)",
                 "la stereo vede qualcosa a 1-1,5 m (scartato dai filtri F10)"],
         maestro=["strada larga al buio con un bordo (cordolo con ghiaia e ringhiera dietro) davanti; tu freni 2,0-2,2 m/s² due volte (17:34:02,3 e 17:34:08,2) e giri",
                  "dal video non riesco a dire quanto e' alto il bordo: e' un ostacolo (frenare) o un cordolo basso dove stavi solo girando?"],
         daniele=["frenate tue a 2,03 e 2,08 m/s² col servo a 0"],
         domanda="Quel bordo:", opzioni=["ostacolo: Asmile doveva frenare", "stavo solo girando: niente frenata", "non so"]),
]

CSS2 = B.CSS + ".spieg{background:#1a2030;border-radius:6px;padding:8px 12px;margin:10px 0}"


def _scheda(ep, video):
    n = ep["n"]
    opz = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in ep["opzioni"])
    li = lambda xs: "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"
    return (f"<section id=e{n}><h3>{html.escape(ep['titolo'])}</h3>"
            + (f"<video src={video} poster={video[:-4]}.jpg controls preload=none playsinline></video>" if video else "<p class=k>video non generato</p>")
            + f"<p class=k>video da -4 s a +2,5 s ({ep['t'] - 4:.1f}-{ep['t'] + 2.5:.1f} s del video del giro). <span style='color:#ffdc00'>GIALLO</span> = corridoio curvo di Asmile in quell'istante (curvatura dal giroscopio); "
            f"<span style='color:#3f3'>VERDE</span> = dove sei andato davvero (ruota + giroscopio); <span style='color:#f55'>ROSSO</span> = ostacolo visto dal maestro (due camere).</p>"
            f"<p class=cl>{html.escape(ep['classe'])}</p>"
            f"<div class=tre><div class=col><h4>ASMILE ha visto / deciso / fatto</h4>{li(ep['asmile'])}</div>"
            f"<div class=col><h4>MAESTRO</h4>{li(ep['maestro'])}</div><div class=col><h4>TU (Daniele)</h4>{li(ep['daniele'])}</div></div>"
            f"<div class=voto><b>{html.escape(ep['domanda'])}</b><br>{opz}<br>"
            f"<textarea id=n{n} placeholder='nota (si salva da sola)'></textarea><span id=s{n} class=k></span></div></section>")


def pagina():
    A = json.load(open(os.path.join(OUT, "analisi.json")))[SESS]
    St = json.load(open(os.path.join(OUT, "sterzo.json"))); Sa = json.load(open(os.path.join(OUT, "salute.json")))
    Fr = json.load(open(os.path.join(OUT, "freni.json")))
    # 1) decisioni del maestro (si aggiungono soltanto)
    dec = decisioni(A, St, Fr)
    reg = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_maestro.jsonl")
    gia = set()
    if os.path.exists(reg):
        for l in open(reg):
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if d.get("sessione") == SESS:
                gia.add((d.get("caso_id"), d.get("decisione")))
    nuove = [d for d in dec if (d["caso_id"], d["decisione"]) not in gia]
    with open(reg, "a") as fh:
        for d in nuove:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")
    json.dump(dec, open(os.path.join(OUT, "decisioni_maestro_2412.json"), "w"), indent=1, ensure_ascii=False)
    print("decisioni del maestro", len(dec), "nuove nel registro", len(nuove), collections.Counter(d["decisione"] for d in dec))
    # 2) pagina coi dubbi
    dest = os.path.join(CASI, SESS); os.makedirs(dest, exist_ok=True)
    eps = []
    boxes = {round(e["t_sess"], 1): {round(c["t"] * 5) / 5.0: (c["box"], c["d"]) for c in e["campioni"]} for e in A["episodi"]}
    for k, d in enumerate(DUBBI):
        e = dict(d); e["n"] = SESSIONI[SESS]["base"] + k; e["tt"] = T0V + d["t"]
        e["box"] = boxes.get(round(d["t"], 1)); eps.append(e)
    B.clip_episodi(SESS, [(f"fr_{e['n']}.mp4", e["tt"] - 4.0, e["tt"] + 2.5, e["box"]) for e in eps], dest)
    sn, cad, hub = Sa["sterzo_non_disponibile"], Sa["conferme_cadenza"], Sa["hub"]
    testa = (f"<div class=spieg><b>Hai detto:</b> {html.escape(DANIELE_DISSE)}<br><br><b>Cosa ha trovato il maestro (dettagli nel rapporto):</b><ul>"
             f"<li><b>Battiti (novità della 1.2.18):</b> letti ogni 30 ms (mediana 30,0 ms, peggiore 123 ms); età massima freno {cad['eta_freno_ms_max']} ms, sterzo {cad['eta_sterzo_ms_max']} ms, mai oltre 160. "
             f"«Freno mancante» 1 volta sola, all'OFF finale (17:37:16: il limiter si ferma col master). Sterzo non disponibile solo all'avvio col master OFF ({sn['secondi']} s), <b>0 volte in moto</b>. Comandi allo sterzo: {Sa['comandi_sterzo']['scritti']} scritti, {Sa['comandi_sterzo']['non_scritti']} persi.</li>"
             f"<li><b>Sensori:</b> IMU vuota {hub['imu_vuota_righe']} righe su {hub['righe']} (buco massimo {int(hub['imu_buco_max_s'] * 1000)} ms, anche nei blocchi del bus I2C delle 17:34:32 e 17:35:03); INA mai vuota. Il limiter ha sempre avuto l'IMU buona (tetto 50°, mai il tetto 40°).</li>"
             f"<li><b>Curva a sinistra corretta a destra:</b> dubbio 3 (527 s). <b>Frenate perse e impuntata:</b> dubbio 2 (fondo della via, 415 s) e il muro del dubbio 3. <b>Ti tiene troppo:</b> dubbio 4. Segni e zero dello sterzo: giusti.</li>"
             f"<li>Emergenze vere: 2 (persona a 0,5-0,6 m, a bici ferma o a passo d'uomo). Le 146 righe «emergenza» del registro sono lo stato vecchio di bordo: non comandano il freno (al limiter arrivano solo quelle 2).</li></ul></div>")
    corpo = [f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Giro 24/12 17:26</title><style>{CSS2}</style>",
             "<h1>Giro del 24/12 alle 17:26 — Asmile v1.2.18, freno e sterzo attivi</h1>", testa,
             f"<p><b id=cont></b> — {len(eps)} dubbi, la risposta si salva da sola.</p>"]
    for e in eps:
        v = f"fr_{e['n']}.mp4"
        corpo.append(_scheda(e, v if os.path.exists(os.path.join(dest, v)) else None))
    open(os.path.join(dest, "index.html"), "w").write("\n".join(corpo) + B.JS.replace("frenate_2312s", "giro_2412"))
    json.dump([dict(n=e["n"], t=e["tt"], t_video=e["t"], titolo=e["titolo"], classe=e["classe"]) for e in eps], open(os.path.join(dest, "casi.json"), "w"),
              ensure_ascii=False, indent=0)
    print(len(eps), "dubbi ->", f"http://localhost:8765/casi/{SESS}/")


# ------------------------------------------------------------------------------------------------ fotogramma per fotogramma
FINESTRE = {10000: 481.1, 10001: 414.9, 10002: 527.0, 10003: 559.8, 10004: 462.3}
L_PASSO = 1.10          # passo della bici (m) per la curvatura dal manubrio, solo indicativo


def fotogrammi(ns=(10001, 10002, 10003)):
    """per ogni fotogramma deciso da Asmile (asmile_v1, ~5 Hz) nella finestra -4/+2,5 s: cosa ha visto, deciso, chiesto, cosa e' successo."""
    D = sensori(); t = D["t"]
    v1, cf, cs = {}, {}, {}
    for d in righe(os.path.join(BO, BORDO)):
        c = d.get("cosa")
        if c == "asmile_v1":
            v1[d["seq"]] = d
        elif c == "asmile_comando_freno":
            cf[d["seq"]] = d
        elif c == "asmile_comando_sterzo":
            cs[d["seq"]] = d
    att = [d for d in righe(os.path.join(BO, STERZO)) if d.get("cosa") == "sterzo_attuazione"]
    L = B.limiter(SESS); Lt = [x["t"] for x in L]
    out = {}
    for n in ns:
        tc = T0V + FINESTRE[n]; a, b = tc - 4.0, tc + 2.5
        rows = []
        for seq in sorted(v1):
            d = v1[seq]; tf = d["t_ms"] / 1000.0; tr = d["t_mono"]
            if not a <= tf <= b:
                continue
            i, j = ix(t, tf), ix(t, tr); j3 = ix(t, tr + 0.3)
            ten = [f"{o['classe']} {o['d']} [{o['xr0']:+.2f},{o['xr1']:+.2f}]" for o in d.get("oggetti", []) if o.get("tenuto")]
            sca = [f"{o['classe']} {o['d']} {o.get('perche')}" for o in d.get("oggetti", []) if not o.get("tenuto")]
            f = cf.get(seq, {}); s = cs.get(seq, {})
            sv = D["servo"][j:j3 + 1]; smax = float(np.nanmax(sv)) if np.isfinite(sv).any() else float("nan")
            li = min(max(bisect.bisect_left(Lt, tr + 0.1), 0), len(L) - 1); lr = L[li]
            ang = float(deg(D["steer"][j])); vv = float(np.nan_to_num(D["v"][j]))
            yaw = float(D["yaw"][j]); kv = math.radians(yaw) / vv if vv > 0.5 else float("nan")
            k_st = math.tan(math.radians(ang)) / L_PASSO
            corsa = next((c for c in att if c["t_ms"] / 1000.0 <= tr <= c["t_ms_fine"] / 1000.0 + 0.05), None)
            dec = float(D["dec"][j]); sj = D["servo"][j]
            dan = []
            if dec >= 0.8 and (not np.isfinite(sj) or sj < 33):
                dan.append(f"frena {dec:.2f} m/s²")
            im = float(np.nan_to_num(D["imot"][j]))
            if corsa and abs(im) >= 15:
                vel = (float(deg(D["steer"][min(j + 5, len(t) - 1)])) - float(deg(D["steer"][max(j - 5, 0)]))) / max(t[min(j + 5, len(t) - 1)] - t[max(j - 5, 0)], 1e-3)
                if vel * (1 if corsa["lato"] == "dx" else -1) < 2.0:
                    dan.append(f"tiene il manubrio contro ({im:+.0f} A, {vel:+.0f}°/s)")
            import re
            km = re.search(r"k ([+-]?\d+\.\d+)", d.get("motivo") or "")
            rows.append(dict(tv=tv(tf), ora=ora(tf), dec_s=round(tr - tf, 2), v=round(vv * 3.6, 1), ten="; ".join(ten[:4]) or "-", sca="; ".join(sca[:3]) or "-",
                             cor=(f"k_manubrio {k_st:+.3f} (R {abs(1 / k_st):.0f} m {'dx' if k_st > 0 else 'sx'})" if abs(k_st) > 0.01 else "k_manubrio ~0 (dritto)")
                                 + (f"; k_vera {kv:+.3f}" if np.isfinite(kv) else "") + (f"; k nel motivo {km.group(1)}" if km else ""),
                             reg=f"{d['azione']} {d['regola']}", mot=(d.get("motivo") or "")[:150],
                             lim=(f"{f.get('livello') or '-'}" + (f" v_ob {f['v_obiettivo'] * 3.6:.1f} km/h a {f.get('a_voluta')}" if f.get('v_obiettivo') is not None else "")) if f else "(stessa del fotogramma prima)",
                             servo=f"{smax:.0f}° ({lr['vince']}, {lr['av'] or '-'})",
                             st=(f"{s.get('lato')} {s.get('gradi')}° {s.get('regola')}" if s.get("lato") else f"niente ({s.get('regola', '-')})")
                                + (f"; corsa {corsa['lato']} {corsa['gradi']}° {corsa['regola']} in atto" if corsa else ""),
                             vesc=f"{im:+.1f} A, {float(np.nan_to_num(D['rpm'][j])):+.0f} erpm",
                             enc=f"{ang:+.1f}°", yaw=f"{yaw:+.1f}°/s", dan="; ".join(dan) or "-"))
        out[n] = rows
    return out


def tabella_md(rows):
    h = ("| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) "
         "| sterzo chiesto | VESC | manubrio | giroscopio | Daniele |\n|" + "---|" * 15)
    righe_ = [h]
    for r in rows:
        righe_.append("| " + " | ".join(str(r[k]).replace("|", "/") for k in ("tv", "ora", "v", "ten", "sca", "cor", "reg", "mot", "lim", "servo", "st", "vesc", "enc", "yaw", "dan")) + " |")
    return "\n".join(righe_)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "tutto"
    print("video", ora(T0V), "->", ora(T1V), f"({T1V - T0V:.0f} s)", "bordo", BORDO, "sterzo", STERZO, flush=True)
    if cmd in ("salute", "tutto"):
        salute()
    if cmd in ("sterzo", "tutto"):
        sterzo()
    if cmd in ("freni", "tutto"):
        freni()
    if cmd in ("stereo", "tutto"):
        B.stereo()
    if cmd in ("analizza", "tutto"):
        B.analizza()
    if cmd in ("pagina", "tutto"):
        pagina()
    if cmd == "fotogrammi":
        T = fotogrammi(tuple(int(x) for x in sys.argv[2:]) or (10001, 10002, 10003))
        json.dump(T, open(os.path.join(OUT, "fotogrammi.json"), "w"), indent=1, ensure_ascii=False)
        for n, rows in T.items():
            open(os.path.join(OUT, f"fotogrammi_{n}.md"), "w").write(tabella_md(rows) + "\n")
            print(n, len(rows), "fotogrammi")
