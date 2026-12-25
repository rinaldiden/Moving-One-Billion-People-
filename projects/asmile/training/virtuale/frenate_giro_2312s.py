#!/usr/bin/env python3
"""frenate_giro_2312s.py — il maestro sulle FRENATE del giro della sera 23/12 (#001, Asmile v1.2.14, sterzo di Asmile in OMBRA per
l'AMT22 slittato, freno di Asmile ATTIVO). Daniele 23/12: «non ha proprio frenato bene. guarda il video. ha mancato paletti, muri e
altro. verifica». Sessioni session_20261223_190629 e session_20261223_191153.

Passo 1 `stereo`: per ogni fotogramma a 5 Hz in moto (ruota >= 0,5 m/s) la stereo DEL MAESTRO (SGBM 3WAY a 1152x648 col controllo
sinistra-destra, indipendente dalla rete stereo di bordo; piano strada RANSAC sul fotogramma, montaggio misurato se il piano non
regge) -> punti sopra la strada (0,12-2,0 m; 0,03 x Z oltre 4 m) -> il PRIMO ostacolo nel corridoio di 1,30 m:
  - VERO   = lungo il percorso vero (training/virtuale/percorso_vero.py: ruota + giroscopio), allungato 1,5 m dritto se si ferma;
  - ROTTA  = dove la bici stava andando in quell'istante (curvatura costante = imbardata / velocita' della ruota).
  Per ognuno: distanza dalla punta del muso (0,30 m davanti alla camera), punti, fascia laterale, altezza, riquadro sull'immagine.
Passo 2 `analizza`: momenti in cui un ostacolo e' nel corridoio entro lo spazio di FRENATA (profilo dolce di
config/soglie_attuazione_001.json: v*1,2 + v^2/2,2 + 1,0) per >= 2 campioni (0,4 s) e si avvicina; per ognuno cosa ha fatto Asmile
(registro di bordo: asmile_v1 = la decisione che comanda il freno, oggetti visti/scartati, policy), il limiter (attivo_*.csv: fonte di
velocita', livello, angolo, chi vince), il servo vero (sensor_hub brake_out_deg), la decelerazione della ruota, Daniele (decel che il
servo non spiega: servo sotto 33 gradi). Classe della mancata (a-f) senza indovinare: dato che manca = NON VERIFICATO.
Passo 3 `pagina`: clip -4/+2,5 s col corridoio di Asmile (GIALLO, dal suo registro: oggetti tenuti) e il percorso vero (VERDE), tre
colonne Asmile / maestro / Daniele, risposta che si salva da sola (pagina_risposte.py) -> http://localhost:8765/casi/<sessione>/

Uso:  ~/.asmile_depth_venv/bin/python training/virtuale/frenate_giro_2312s.py stereo|analizza|pagina|tutto
Uscite locali (mai su git): asmile-loggers/_maestro_giro_2312s/ e asmile-loggers/_clip_casi_001/<sessione>/
"""
import bisect, csv, html, json, math, os, subprocess, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
sys.path[:0] = [QUI, os.path.join(ASM, "training", "perception_pipeline"), os.path.join(ASM, "training", "perception_pipeline", "stop")]
from velocita_ruota import velocita_ruota      # noqa: E402  UNICA fonte della velocita'
import percorso_vero as PV                     # noqa: E402  UNICA funzione del percorso vero
import tempi_video                             # noqa: E402

LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.join(ASM, "asmile-loggers", "_maestro_giro_2312s")
CASI = os.path.join(ASM, "asmile-loggers", "_clip_casi_001")
SENS = os.path.join(LOGS, "_sensors", "sensors", "sensors_20261223_184916.csv")
SESSIONI = {
    "session_20261223_190629": dict(bordo="asmile_20261223_190629.jsonl", lim="attivo_20261223_190628.csv", av="avoid_collision_20261223_190628.jsonl", base=9800),
    "session_20261223_191153": dict(bordo="asmile_20261223_191154.jsonl", lim="attivo_20261223_191152.csv", av="avoid_collision_20261223_191152.jsonl", base=9900),
}
WALL_MENO_MONO = 1798027946.0877755            # sensors_20261223_184916.json clocks_start
CALIB = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
CW, CH, Y0 = 1152, 648, 152; X0 = (1280 - CW) // 2; SC = 512 / CW
HW_COR, HW_BICI, CENTRO, MUSO = 0.65, 0.55, 0.45, 0.30
SOGLIE = json.load(open(os.path.join(ASM, "config", "soglie_attuazione_001.json")))["profili_frenata"]
MORSO_DEG = 35.0          # le pastiglie mordono da ~35 gradi (D076.6)
HZ = 5.0
NMIN = 40                 # pixel (griglia 512x288) per dire "ostacolo" in una fascia di 0,3 m


def spazio(v, prof="frenata"):
    p = SOGLIE[prof]
    return v * p["t_latenza_s"] + v * v / (2 * p["decel_ms2"]) + p["cuscinetto_m"]


def ora(t_s):
    w = WALL_MENO_MONO + t_s
    return time.strftime("%H:%M:%S", time.localtime(w)) + f".{int((w % 1) * 10)}"


# ------------------------------------------------------------------------------------------------ sensori
_SENS = {}


def sensori():
    if _SENS:
        return _SENS
    T, C, G, BO, BT, ST = [], [], [], [], [], []
    with open(SENS, errors="ignore") as fh:
        rd = csv.reader(fh); h = next(rd)
        it, ic, ig, ib, ibt, ist = (h.index(k) for k in ("t_ms", "enc_wheel_cum", "imu_gz_dps", "brake_out_deg", "brake_target_deg", "enc_steer_raw"))
        for x in rd:
            try:
                t = int(x[it])
            except (ValueError, IndexError):
                continue
            if not 21230000 <= t <= 21760000:
                continue
            try:
                c = int(float(x[ic])); g = float(x[ig])
            except (ValueError, IndexError):
                continue
            T.append(t); C.append(c); G.append(g)
            f = lambda k: float(x[k]) if x[k] not in ("", None) else np.nan
            BO.append(f(ib)); BT.append(f(ibt)); ST.append(f(ist))
    o = np.argsort(T, kind="stable")
    T = np.array(T)[o]; C = np.array(C)[o]; G = np.array(G)[o]
    v = np.array([np.nan if a is None else a for a in velocita_ruota(list(T), list(C))])
    t = T / 1000.0
    s = PV.metri_ruota(C) if hasattr(PV, "metri_ruota") else C * 2.1219e-05
    from velocita_ruota import metri_ruota
    s = np.array([metri_ruota(c) for c in C])
    bias, nf = PV.bias_giro(t, v, G)
    yaw = PV.imbardata_dps(G, v, bias=bias)
    # decelerazione dalla ruota: velocita' su 0,5 s, derivata centrata su 0,3 s
    vv = np.nan_to_num(v, nan=0.0)
    dec = np.zeros_like(vv)
    k = 7
    dec[k:-k] = -(vv[2 * k:] - vv[:-2 * k]) / np.maximum(t[2 * k:] - t[:-2 * k], 1e-3)
    _SENS.update(t=t, v=v, s=s, gz=G, yaw=yaw, bias=bias, nf=nf, servo=np.array(BO)[o], servo_t=np.array(BT)[o], steer=np.array(ST)[o], dec=dec)
    return _SENS


def ix(arr, t):
    return int(min(max(np.searchsorted(arr, t), 0), len(arr) - 1))


def percorso(t0, smax=16.0):
    D = sensori(); i0 = ix(D["t"], t0 - 0.05); i1 = ix(D["t"], t0 + 14.0)
    P = PV.percorso_vero(D["t"][i0:i1], D["v"][i0:i1], D["yaw"][i0:i1], t0, smax=smax, tmax=13.0, s=D["s"][i0:i1])
    z, x = P.avanti()
    if P.fermata and len(z) >= 2:                       # allungo dritto di 1,5 m oltre la fermata (cosa aveva davanti quando si e' fermato)
        ps = P.psi[-1]; ex = np.linspace(0.1, 1.5, 15)
        z = np.concatenate([z, z[-1] + ex * math.cos(ps)]); x = np.concatenate([x, x[-1] + ex * math.sin(ps)])
    return z, x, P


def rotta(t0, smax=16.0):
    """dove andava la bici in quell'istante: curvatura costante = imbardata (rad/s) / velocita' ruota (+ = destra)."""
    D = sensori(); i = ix(D["t"], t0)
    j0, j1 = ix(D["t"], t0 - 0.2), ix(D["t"], t0 + 0.02)
    v = float(np.nanmean(D["v"][j0:j1 + 1])); w = math.radians(float(np.nanmean(D["yaw"][j0:j1 + 1])))
    k = w / v if v > 0.3 else 0.0
    ss = np.arange(0, smax, 0.1); psi = k * ss
    return np.cumsum(np.cos(psi)) * 0.1, np.cumsum(np.sin(psi)) * 0.1, k


def proietta_su(z, x, Zg, Xg):
    """per ogni punto (Zg, Xg): (s lungo il percorso, scarto laterale + destra) dal punto piu' vicino del percorso (ricampionato 0,1 m)."""
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(z), np.diff(x)))])
    if s_[-1] < 0.5:
        return None, None, 0.0
    ss = np.arange(0.0, s_[-1], 0.1); zs = np.interp(ss, s_, z); xs = np.interp(ss, s_, x)
    tz, tx = np.gradient(zs), np.gradient(xs); n = np.hypot(tz, tx) + 1e-9; tz, tx = tz / n, tx / n
    best_d = np.full(len(Zg), 1e9); best_s = np.zeros(len(Zg)); best_e = np.zeros(len(Zg))
    for a in range(0, len(ss), 20):                    # a blocchi: niente matrici enormi
        b = min(a + 20, len(ss))
        dz = Zg[None, :] - zs[a:b, None]; dx = Xg[None, :] - xs[a:b, None]
        d2 = dz * dz + dx * dx; j = np.argmin(d2, 0); dmin = d2[j, np.arange(len(Zg))]
        m = dmin < best_d
        if m.any():
            jj = j[m] + a
            best_d[m] = dmin[m]; best_s[m] = ss[jj]
            best_e[m] = (-tx[jj] * (Zg[m] - zs[jj]) + tz[jj] * (Xg[m] - xs[jj]))   # normale destra
    # punti oltre la fine o prima dell'inizio: solo se la proiezione e' davvero laterale
    return best_s, best_e, float(s_[-1])


def primo_ostacolo(Zg, Xg, Hg, U_, V_, z, x):
    s, e, L = proietta_su(z, x, Zg, Xg)
    if s is None:
        return None
    dentro = (np.abs(e) <= HW_COR) & (s >= MUSO) & (s <= L - 0.05)
    if dentro.sum() < NMIN:
        return dict(d=None, L=round(L, 2))
    sd = s[dentro]; ed = e[dentro]; hd = Hg[dentro]; ud = U_[dentro]; vd = V_[dentro]
    bins = np.floor((sd - MUSO) / 0.3).astype(int)
    cnt = np.bincount(bins)
    ok = np.nonzero(cnt >= NMIN)[0]
    if not len(ok):
        return dict(d=None, L=round(L, 2))
    b = int(ok[0]); m = (bins >= b) & (bins <= b + 1)
    eb = ed[m]; cen = int((np.abs(eb) <= CENTRO).sum())
    return dict(d=round(float(np.percentile(sd[m], 10)) - MUSO, 2), n=int(m.sum()), e0=round(float(np.percentile(eb, 5)), 2),
                e1=round(float(np.percentile(eb, 95)), 2), centro=cen, h=round(float(np.percentile(hd[m], 95)), 2),
                box=[int(np.percentile(ud[m], 2)), int(np.percentile(vd[m], 2)), int(np.percentile(ud[m], 98)), int(np.percentile(vd[m], 98))],
                L=round(L, 2))


# ------------------------------------------------------------------------------------------------ stereo del maestro
def piano(X, Y, Z, h0, pitch0):
    """piano strada n.X = h (n unitario verso il basso) con RANSAC sui punti bassi 1,5-10 m; fallback montaggio."""
    m = (Y > 0.25) & (Z > 1.5) & (Z < 10.0)
    P = np.stack([X[m], Y[m], Z[m]], 1)
    if len(P) > 300:
        rng = np.random.default_rng(0); best = (0, None)
        for _ in range(120):
            q = P[rng.choice(len(P), 3, replace=False)]
            n = np.cross(q[1] - q[0], q[2] - q[0]); nn = np.linalg.norm(n)
            if nn < 1e-6:
                continue
            n = n / nn
            if n[1] < 0:
                n = -n
            if n[1] < math.cos(math.radians(12)):
                continue
            h = float(n @ q[0])
            if not 0.6 <= h <= 1.05:
                continue
            inl = int((np.abs(P @ n - h) < 0.04).sum())
            if inl > best[0]:
                best = (inl, (n, h))
        if best[1] is not None and best[0] > 0.25 * len(P) and best[0] > 400:
            n, h = best[1]; I = np.abs(P @ n - h) < 0.04
            A = P[I]; c = A.mean(0); _, _, vt = np.linalg.svd(A - c); n = vt[2]
            n = n if n[1] > 0 else -n
            return n, float(n @ c), "ransac"
    n = np.array([0.0, math.cos(pitch0), math.sin(pitch0)])
    return n, h0, "montaggio"


def stereo():
    import cv2
    cv2.setNumThreads(4)
    import stop_maestro as S
    sys.path.insert(0, os.path.join(ASM, "training", "segmentation", "visione_passi12_20261222"))
    U = S.Unita("asmile-001", CALIB); R = U.R
    f, cx, cy, fB = U.f, U.cx, U.cy, U.fB
    D = sensori()
    os.makedirs(OUT, exist_ok=True)
    vv, uu = np.mgrid[0:288, 0:512].astype(np.float64)

    def sgbm(a, b, nd=256, bs=7):
        p = dict(minDisparity=0, numDisparities=nd, blockSize=bs, P1=8 * bs * bs, P2=32 * bs * bs, disp12MaxDiff=1, uniquenessRatio=10,
                 speckleWindowSize=100, speckleRange=2, preFilterCap=63, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        sg = cv2.StereoSGBM_create(**p)
        dl = sg.compute(a, b).astype(np.float32) / 16.0
        dr = np.fliplr(sg.compute(np.fliplr(b).copy(), np.fliplr(a).copy()).astype(np.float32) / 16.0)
        h, w = dl.shape; xs = np.arange(w)[None, :].repeat(h, 0); xr = np.round(xs - dl).astype(np.int32)
        dra = np.take_along_axis(dr, np.clip(xr, 0, w - 1), axis=1)
        ok = (dl > 0) & (xr >= 0) & (np.abs(dl - dra) <= 1.5) & (dl < nd - 12)   # 23/12: al tetto della disparita' SGBM inventa un muro fisso a ~1,4 m
        d = np.where(ok, dl, 0).astype(np.float32)
        v = (d > 0).astype(np.float32)
        s_ = cv2.resize(d * v, (512, 288), interpolation=cv2.INTER_AREA); n = cv2.resize(v, (512, 288), interpolation=cv2.INTER_AREA)
        return np.where(n >= 0.5, s_ / np.maximum(n, 1e-6) * SC, 0).astype(np.float32)

    for sess in SESSIONI:
        sd = os.path.join(LOGS, sess)
        tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
        fin = []                                       # finestre in moto
        for t in tR:
            i = ix(D["t"], t / 1000.0); v = D["v"][i]
            if np.isfinite(v) and v >= 0.5:
                fin.append(t / 1000.0)
        fout = open(os.path.join(OUT, f"stereo_{sess}.jsonl"), "w"); n = 0; t_ini = time.time()
        tset = set(round(x, 3) for x in fin)
        for t, g, h in S.coppie_001(sd, hz=HZ):
            if round(t, 3) not in tset:
                continue
            rif = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]
            alt = cv2.remap(h, R["m2x"], R["m2y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]
            dsp = sgbm(rif, alt)
            ok = dsp > 0.6
            Z = np.where(ok, fB / np.maximum(dsp, 1e-3), np.nan); X = (uu - cx) * Z / f; Y = (vv - cy) * Z / f
            okf = ok & (Z < 16.0)
            Xf, Yf, Zf, Uf, Vf = X[okf], Y[okf], Z[okf], uu[okf], vv[okf]
            nrm, hc, tipo = piano(Xf, Yf, Zf, U.h0, U.pitch0)
            fwd = np.array([0.0, 0.0, 1.0]) - nrm[2] * nrm; fwd /= np.linalg.norm(fwd)
            rgt = np.cross(nrm, fwd)                    # n (giu') x avanti = destra
            P3 = np.stack([Xf, Yf, Zf], 1)
            Hg = hc - P3 @ nrm; Zg = P3 @ fwd; Xg = P3 @ rgt
            alto = (Hg >= np.maximum(0.12, 0.03 * Zg)) & (Hg <= 2.0) & (Zg > 0.3)
            rec = dict(t=round(t, 3), v=round(float(D["v"][ix(D["t"], t)]), 2), piano=tipo, h=round(hc, 3),
                       pitch=round(math.degrees(math.asin(max(-1, min(1, nrm[2])))), 2), valid=round(float(okf.mean()), 3))
            za, xa = Zg[alto], Xg[alto]; ha = Hg[alto]; ua, va = Uf[alto], Vf[alto]
            z, x, P = percorso(t)
            rec["vero"] = primo_ostacolo(za, xa, ha, ua, va, z, x)
            rec["fine"] = P.fine
            zr, xr, k = rotta(t)
            rec["rotta"] = primo_ostacolo(za, xa, ha, ua, va, zr, xr); rec["k"] = round(k, 4)
            fout.write(json.dumps(rec) + "\n"); n += 1
            if n % 100 == 0:
                print(sess, n, f"{time.time() - t_ini:.0f} s", flush=True)
        fout.close()
        print(sess, "fotogrammi", n, f"{time.time() - t_ini:.0f} s")


# ------------------------------------------------------------------------------------------------ registri di bordo
def bordo(sess):
    B = os.path.join(LOGS, "_asmile_bordo", SESSIONI[sess]["bordo"])
    v1, st, pol, cmd, alt = [], [], [], [], []
    for l in open(B):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        c = d.get("cosa")
        if c == "asmile_v1":
            v1.append(d)
        elif c in ("campione", "stretto", "emergenza", "pronto", "frenata"):
            st.append(d)
        elif c == "policy":
            pol.append(d)
        elif c == "asmile_comando_freno":
            cmd.append(d)
        elif c in ("asmile_avviso_velocita", "asmile_fonte_v", "asmile_ombra", "errore", "asmile_v1_sterzo"):
            alt.append(d)
    return dict(v1=v1, st=st, pol=pol, cmd=cmd, alt=alt, tv1=[d["t_ms"] / 1000.0 for d in v1])


def limiter(sess):
    f = os.path.join(LOGS, "_sensors", "limiter_v3", SESSIONI[sess]["lim"])
    R = []
    for r in csv.DictReader(open(f)):
        try:
            R.append(dict(t=float(r["t"]), v=float(r["v"] or 0), venc=float(r["v_enc"] or 0), fonte=r["fonte"], livello=r["livello"],
                          ang=float(r["angolo"] or 0), tgt=float(r["target"] or 0), vince=r["vince"], av=r["av_livello"], reg=r["av_regola"],
                          avt=float(r["av_target"]) if r["av_target"] else None, fase=r["av_fase"], tetto=float(r["tetto"] or 0),
                          seq=r["av_seq"], av_t_ms=r["av_t_ms"], dec=float(r["dec"] or 0)))
        except (ValueError, KeyError):
            pass
    return R


FRENI_AZ = ("rallenta", "frena_dolce", "stop_linea", "emergenza")


def finestra(lista, tkey, a, b):
    return [x for x in lista if a <= x[tkey] <= b]


def descrivi_asmile(Bd, t, d_m):
    """oggetti di bordo vicini alla distanza del maestro nella decisione piu' vicina a t (asmile_v1)."""
    i = bisect.bisect_left(Bd["tv1"], t)
    cand = [Bd["v1"][j] for j in (i - 1, i) if 0 <= j < len(Bd["v1"]) and abs(Bd["tv1"][j] - t) <= 0.35]
    if not cand:
        return None
    d1 = min(cand, key=lambda x: abs(x["t_ms"] / 1000.0 - t))
    out = []
    for o in d1.get("oggetti", []):
        if o.get("d") is None:
            continue
        tol = max(0.8, 0.3 * d_m)
        if abs(o["d"] - d_m) <= tol and o["xr1"] >= -1.5 and o["xr0"] <= 1.5:
            out.append(o)
    return dict(dec=d1, ogg=out)


# ------------------------------------------------------------------------------------------------ analisi
def analizza():
    D = sensori()
    tutto = {}
    for sess, cfg in SESSIONI.items():
        S = [json.loads(l) for l in open(os.path.join(OUT, f"stereo_{sess}.jsonl"))]
        Bd = bordo(sess); L = limiter(sess); Lt = [x["t"] for x in L]
        t_sess0 = tempi_video.tempi(os.path.join(LOGS, sess, "frames_right.csv"))[0] / 1000.0
        # 1) campioni "pericolo": ostacolo nel corridoio VERO entro lo spazio di frenata
        per = []
        for r in S:
            v = r["v"]
            for kind in ("vero", "rotta"):
                o = r.get(kind) or {}
                if o.get("d") is None:
                    continue
                sf, se = spazio(v), spazio(v, "emergenza")
                if v >= 0.8 and o["d"] <= sf:
                    per.append(dict(t=r["t"], v=v, kind=kind, sf=round(sf, 2), se=round(se, 2), **o))
        # 2) episodi: VERO con >= 2 campioni entro 0,45 s che si avvicinano; frontali (punti al centro) o di lato
        eps = []
        for kind in ("vero", "rotta"):
            pk = sorted([p for p in per if p["kind"] == kind], key=lambda p: p["t"])
            grp = []
            for p in pk:
                if grp and p["t"] - grp[-1]["t"] <= 0.45:
                    grp.append(p)
                else:
                    if len(grp) >= 2:
                        eps.append((kind, grp))
                    grp = [p]
            if len(grp) >= 2:
                eps.append((kind, grp))
        # rotta: solo se NON coperto da un episodio vero (cose che hai scansato sterzando) ed entro lo spazio d'EMERGENZA
        vero_t = [(g[0]["t"] - 0.5, g[-1]["t"] + 0.5) for k, g in eps if k == "vero"]
        E = []
        for kind, g in eps:
            if kind == "rotta":
                if any(a <= g[0]["t"] <= b or a <= g[-1]["t"] <= b for a, b in vero_t):
                    continue
                if not any(p["d"] <= p["se"] for p in g):
                    continue
            dmin = min(p["d"] for p in g); pmin = min(g, key=lambda p: p["d"])
            avvic = g[0]["d"] - dmin
            strada = float(np.mean([p["v"] for p in g])) * (g[-1]["t"] - g[0]["t"])
            if strada >= 1.0 and avvic < 0.3 * strada:
                continue                                # resta alla stessa distanza mentre la bici avanza: viaggia con noi (o stereo finta)
            frontale = max(p["centro"] for p in g) >= NMIN
            E.append(dict(kind=kind, t0=g[0]["t"], t1=g[-1]["t"], n=len(g), d0=g[0]["d"], dmin=dmin, t_dmin=pmin["t"], v0=g[0]["v"],
                          v_dmin=pmin["v"], sf0=g[0]["sf"], se0=g[0]["se"], avvicina=round(avvic, 2), frontale=frontale,
                          e0=min(p["e0"] for p in g), e1=max(p["e1"] for p in g), h=max(p["h"] for p in g), box=pmin["box"],
                          campioni=[dict(t=p["t"], d=p["d"], v=p["v"], e0=p["e0"], e1=p["e1"], centro=p["centro"], n=p["n"], box=p["box"]) for p in g]))
        # 3) per ogni episodio: Asmile / limiter / servo / ruota / Daniele
        for e in E:
            a, b = e["t0"] - 1.0, e["t1"] + 1.0
            dv1 = [x for x in Bd["v1"] if a <= x["t_ms"] / 1000.0 <= b]
            fr = [x for x in dv1 if x["azione"] in FRENI_AZ]
            prima_freno = min((x["t_ms"] / 1000.0 for x in fr), default=None)
            viste = []
            for p in e["campioni"]:
                da = descrivi_asmile(Bd, p["t"], p["d"])
                if da is None:
                    viste.append(dict(t=p["t"], d_m=p["d"], reg=None)); continue
                dec = da["dec"]
                viste.append(dict(t=p["t"], d_m=p["d"], az=dec["azione"], reg=dec["regola"], mot=dec["motivo"][:160], v=dec["v"],
                                  fonte_v=dec.get("fonte_v"),
                                  ogg=[dict(c=o["classe"], d=o["d"], xr0=o["xr0"], xr1=o["xr1"], ten=o.get("tenuto"), perche=o.get("perche")) for o in da["ogg"]]))
            lw = [x for x in L if a <= x["t"] <= b + 1.0]
            ang_max = max((x["ang"] for x in lw), default=None)
            vince = {}
            for x in lw:
                vince[x["vince"]] = vince.get(x["vince"], 0) + 1
            fonti = {}
            for x in lw:
                fonti[x["fonte"]] = fonti.get(x["fonte"], 0) + 1
            av_req = [x for x in lw if x["av"] in ("frenata", "emergenza")]
            av_ok = [x for x in av_req if x["vince"] == "asmile"]
            cieco = [x for x in lw if x["livello"] == "cieco"]
            i0, i1 = ix(D["t"], a), ix(D["t"], b + 1.0)
            servo = D["servo"][i0:i1]; decw = D["dec"][i0:i1]; tt = D["t"][i0:i1]
            servo_max = float(np.nanmax(servo)) if np.isfinite(servo).any() else None
            t_morso = next((float(tt[k]) for k in range(len(tt)) if np.isfinite(servo[k]) and servo[k] >= MORSO_DEG), None)
            dec_max = float(np.nanmax(decw)) if len(decw) else None
            # Daniele: decel >= 0,8 m/s2 con il servo sotto 33 gradi (il freno di Asmile non morde): e' la tua leva
            dan = [(float(tt[k]), float(decw[k])) for k in range(len(tt)) if decw[k] >= 0.8 and (not np.isfinite(servo[k]) or servo[k] < 33)]
            dan_t = dan[0][0] if dan else None
            dan_max = max((x[1] for x in dan), default=0.0)
            # velocita' al primo campione e alla fine
            e.update(asmile=dict(prima_freno=prima_freno, freni=[dict(t=round(x["t_ms"] / 1000.0, 2), az=x["azione"], reg=x["regola"], mot=x["motivo"][:140], decel=x.get("decel")) for x in fr][:12],
                                 decisioni=[dict(t=round(x["t_ms"] / 1000.0, 2), az=x["azione"], reg=x["regola"], mot=x["motivo"][:120]) for x in dv1],
                                 viste=viste),
                     limiter=dict(ang_max=ang_max, vince=vince, fonti=fonti, richieste=len(av_req), eseguite=len(av_ok), cieco=len(cieco),
                                  prima_richiesta=min((x["t"] for x in av_req), default=None),
                                  tgt_max=max((x["tgt"] for x in lw), default=None), av_tgt_max=max((x["avt"] or 0 for x in av_req), default=None),
                                  v_lim_min=min((x["v"] for x in lw), default=None), v_enc_max=max((x["venc"] for x in lw), default=None)),
                     servo=dict(max=servo_max, t_morso=t_morso), ruota=dict(dec_max=round(dec_max, 2) if dec_max is not None else None),
                     daniele=dict(t=dan_t, dec_max=round(dan_max, 2)))
            e["classe"], e["perche"] = classifica(e)
            e["t_sess"] = round(e["t0"] - t_sess0, 1); e["ora"] = ora(e["t0"])
        tutto[sess] = dict(t0=t_sess0, episodi=E, n_campioni=len(S),
                           piano_ransac=round(sum(1 for r in S if r["piano"] == "ransac") / max(1, len(S)), 2))
    json.dump(tutto, open(os.path.join(OUT, "analisi.json"), "w"), indent=1, ensure_ascii=False)
    for sess, x in tutto.items():
        print(sess, "campioni", x["n_campioni"], "piano ransac", x["piano_ransac"], "episodi", len(x["episodi"]))
        for e in x["episodi"]:
            print(f"  {e['t_sess']:6.1f}s {e['ora']} {e['kind']:5s} {'FRONT' if e['frontale'] else 'lato '} d0={e['d0']:.1f} dmin={e['dmin']:.1f} v={e['v0']*3.6:.1f} "
                  f"sf={e['sf0']:.1f} n={e['n']} e=[{e['e0']:+.2f},{e['e1']:+.2f}] h={e['h']:.2f} | asmile freno {e['asmile']['prima_freno']} "
                  f"lim ang {e['limiter']['ang_max']} servo {e['servo']['max']} dec {e['ruota']['dec_max']} dan {e['daniele']} -> {e['classe']} {e['perche'][:90]}")


def classifica(e):
    """classe della mancata, solo dai dati. OK = Asmile ha chiesto in tempo e il freno ha morso."""
    A, L, Sv = e["asmile"], e["limiter"], e["servo"]
    viste = [x for x in A["viste"] if x.get("reg") is not None]
    if not viste:
        return "f", "NON VERIFICATO: nessuna decisione di bordo vicina a questi fotogrammi (registro mancante)"
    tenuti = [o for x in viste for o in x["ogg"] if o.get("ten")]
    visti = [o for x in viste for o in x["ogg"]]
    t_pericolo = e["t0"]
    if A["prima_freno"] is not None:
        tardi = A["prima_freno"] - t_pericolo
        if L["richieste"] == 0:
            return "e", f"Asmile ha deciso di frenare ({A['freni'][0]['reg']}) ma al limiter non e' arrivata nessuna richiesta"
        if L["cieco"] > 0 and L["eseguite"] == 0:
            return "e", f"limiter CIECO (nessuna fonte di velocita' valida) per {L['cieco']} cicli: richiesta di Asmile non eseguita"
        azs = {x["az"] for x in A["freni"]}
        if (Sv["max"] is None or Sv["max"] < MORSO_DEG) and azs <= {"rallenta"}:
            return "d", (f"la regola chiede solo RALLENTA ({', '.join(sorted({x['reg'] for x in A['freni']}))}): servo a "
                         f"{Sv['max'] if Sv['max'] is not None else 'NON VERIFICATO'} gradi, sotto il morso (35)")
        if Sv["max"] is None or Sv["max"] < MORSO_DEG:
            return "e", (f"frenata chiesta ({', '.join(sorted({x['reg'] for x in A['freni'] if x['az'] != 'rallenta'}))}), richiesta arrivata ({L['richieste']} cicli, eseguita in {L['eseguite']}) ma il servo e' arrivato a "
                         f"{Sv['max'] if Sv['max'] is not None else 'NON VERIFICATO'} gradi: sotto il morso (35)")
        if tardi > 0.6:
            return "d", f"frenata chiesta {tardi:.1f} s dopo che l'ostacolo era nello spazio di frenata ({A['freni'][0]['reg']})"
        return "OK", f"chiesta in tempo ({A['freni'][0]['reg']}), servo {Sv['max']:.0f} gradi"
    if not visti:
        return "a", "nessun oggetto di bordo a quella distanza nel corridoio: non visto"
    if not tenuti:
        pp = {}
        for o in visti:
            pp[o.get("perche")] = pp.get(o.get("perche"), 0) + 1
        return "c", "visto ma scartato dai filtri: " + ", ".join(f"{k} x{v}" for k, v in pp.items())
    regs = {}
    for x in viste:
        regs[(x["az"], x["reg"])] = regs.get((x["az"], x["reg"]), 0) + 1
    return "d", "visto e tenuto, nessuna frenata: " + ", ".join(f"{a} {r} x{n}" for (a, r), n in sorted(regs.items(), key=lambda z: -z[1]))


# ------------------------------------------------------------------------------------------------ pagina episodi
def _geo():
    import cv2
    import stop_maestro as S
    U = S.Unita("asmile-001", CALIB); R = U.R
    K = R["P1"][:3, :3].astype(float); HC, PI_ = U.h0, U.pitch0
    PW = 640; sc = PW / CW

    def proj(X, Z):
        zc = Z * math.cos(PI_) + HC * math.sin(PI_); yc = HC * math.cos(PI_) - Z * math.sin(PI_)
        if zc < 0.3:
            return None
        return int((K[0, 0] * X / zc + K[0, 2] - X0) * sc), int((K[1, 1] * yc / zc + K[1, 2] - Y0) * sc)
    return S, R, proj, sc


def _poli(proj, z, x, smin, smax, hw=HW_COR):
    z = np.asarray(z, float); x = np.asarray(x, float)
    if len(z) < 3:
        return None
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(z), np.diff(x)))])
    if s_[-1] < smin + 0.3:
        return None
    ss = np.linspace(smin, min(smax, s_[-1]), 40); zs, xs = np.interp(ss, s_, z), np.interp(ss, s_, x)
    dz, dx = np.gradient(zs), np.gradient(xs); nn = np.hypot(dz, dx) + 1e-9; nz, nx = -dx / nn, dz / nn
    a = [proj(xx - hw * nx_, zz - hw * nz_) for xx, zz, nx_, nz_ in zip(xs, zs, nx, nz)]
    b = [proj(xx + hw * nx_, zz + hw * nz_) for xx, zz, nx_, nz_ in zip(xs, zs, nx, nz)]
    pts = [q for q in a if q] + [q for q in b[::-1] if q]
    return np.array(pts, np.int32) if len(pts) >= 4 else None


def clip_episodi(sess, finestre, dest):
    """una passata sul video right (camera di Asmile) di sess: per ogni finestra (nome, ta, tb, box_per_t) un mp4 640x360 con
    GIALLO = corridoio di Asmile (curvatura dal giroscopio, come a bordo dopo encoder_saltato), VERDE = percorso vero, ROSSO = ostacolo del maestro."""
    import cv2
    S, R, proj, sc = _geo(); D = sensori(); Bd = bordo(sess); L = limiter(sess); Lt = [x["t"] for x in L]
    sd = os.path.join(LOGS, sess); tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
    fatte = {}
    todo = [f for f in finestre if not os.path.exists(os.path.join(dest, f[0]))]
    if not todo:
        return
    w = {}
    for i, g in S.decodifica(sd + "_right.h264"):
        if i >= len(tR):
            break
        t = tR[i] / 1000.0
        att = [f for f in todo if f[1] <= t <= f[2]]
        if not att and all(t > f[2] for f in todo):
            break
        if not att:
            continue
        img = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]
        img = cv2.cvtColor(cv2.resize(img, (640, 360), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        zr, xr, k = rotta(t); z, x, P = percorso(t)
        pa = _poli(proj, zr, xr, MUSO, 12.0); pv = _poli(proj, z, x, MUSO, 12.0)
        if pa is not None:
            ov = img.copy(); cv2.fillPoly(ov, [pa], (0, 220, 255)); cv2.addWeighted(ov, 0.22, img, 0.78, 0, dst=img)
            cv2.polylines(img, [pa], True, (0, 220, 255), 1, cv2.LINE_AA)
        if pv is not None:
            cv2.polylines(img, [pv], True, (60, 255, 60), 2, cv2.LINE_AA)
        j = ix(D["t"], t); li = min(max(bisect.bisect_left(Lt, t), 0), len(L) - 1) if L else None
        kv = bisect.bisect_right(Bd["tv1"], t) - 1; dv = Bd["v1"][kv] if kv >= 0 else {}
        lr = L[li] if li is not None else {}
        righe = [f"{ora(t)}  ruota {D['v'][j] * 3.6:4.1f} km/h  servo {D['servo'][j]:4.1f} gradi  decel {D['dec'][j]:+.1f} m/s2",
                 f"limiter: {lr.get('fonte')} {lr.get('livello')} vince={lr.get('vince')} angolo {lr.get('ang', 0):.0f}",
                 f"Asmile: {dv.get('azione', '-')} [{dv.get('regola', '-')}] {str(dv.get('motivo', ''))[:70]}"]
        for k_, s_ in enumerate(righe):
            y = 14 + 15 * k_
            cv2.putText(img, s_, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (0, 0, 0), 3, cv2.LINE_AA)
            cv2.putText(img, s_, (6, y), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (255, 255, 255), 1, cv2.LINE_AA)
        base = img
        for f in att:
            img = base.copy()
            bx = f[3].get(round(t * 5) / 5.0) if f[3] else None
            if bx:
                b = [int(v * 640 / 512) for v in bx[0]]
                cv2.rectangle(img, (b[0], b[1]), (b[2], b[3]), (0, 0, 255), 2)
                cv2.putText(img, f"maestro {bx[1]:.1f} m", (b[0], max(52, b[1] - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 255), 1, cv2.LINE_AA)
            if f[0] not in w:
                w[f[0]] = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "640x360", "-r", "15", "-i", "-",
                                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                                            os.path.join(dest, f[0])], stdin=subprocess.PIPE)
            w[f[0]].stdin.write(img.tobytes())
            if abs(t - (f[1] + 4.0)) < 0.04 and not os.path.exists(os.path.join(dest, f[0][:-4] + ".jpg")):
                cv2.imwrite(os.path.join(dest, f[0][:-4] + ".jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 80])
    for p in w.values():
        p.stdin.close(); p.wait()


CSS = """body{font:15px system-ui;margin:16px;background:#111;color:#eee;max-width:1300px}h2{margin-top:30px;color:#9cf}section{border-top:2px solid #444;padding:10px 0 18px}
video{width:100%;max-width:960px;display:block;margin:6px 0}.k{font-size:12px;color:#aaa}.g{color:#ffd27a}
.tre{display:flex;gap:10px;flex-wrap:wrap}.col{flex:1 1 300px;background:#1b1b1b;border-radius:6px;padding:6px 10px}
.col h4{margin:6px 0 2px;color:#7fd}ul{margin:2px 0;padding-left:18px}li{margin:2px 0}.cl{font-weight:bold;color:#f88}
.voto{background:#202a20;border-radius:6px;padding:8px 10px;margin-top:8px}.voto label{display:inline-block;margin:3px 12px 3px 0}
textarea{width:100%;max-width:900px;height:44px;margin-top:6px;background:#111;color:#eee;border:1px solid #555}.fatto{outline:2px solid #3a3}
@media (max-width:600px){body{margin:8px}.col{flex:1 1 100%}}"""
JS = """<script>
const BASE = location.pathname.replace(/[^/]*$/, '');
function val(nome){ const x = document.querySelector('input[name='+nome+']:checked'); return x ? x.value : null; }
async function salva(n){
  const motivo = val('r'+n), nota = document.getElementById('n'+n).value;
  if(!motivo && !nota) return;
  const body = {frenata: n, motivo: motivo, nota: JSON.stringify({nota: nota, pagina: 'frenate_2312s'})};
  const r = await fetch(BASE + 'risposta', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  document.getElementById('s'+n).textContent = r.ok ? 'salvato ✓' : 'NON salvato';
  if(r.ok) document.getElementById('e'+n).classList.add('fatto'); conta();
}
const _tm = {};
document.addEventListener('change', ev => { const m = /^r(\\d+)$/.exec(ev.target.name || ''); if (m) salva(+m[1]); });
document.addEventListener('input', ev => { const m = /^n(\\d+)$/.exec(ev.target.id || ''); if (!m) return;
  clearTimeout(_tm[m[1]]); document.getElementById('s'+m[1]).textContent = '...'; _tm[m[1]] = setTimeout(() => salva(+m[1]), 1200); });
function conta(){ document.getElementById('cont').textContent = document.querySelectorAll('section.fatto').length + ' risposte su ' + document.querySelectorAll('section').length; }
(async () => {
  try { const R = await (await fetch(BASE + 'risposte')).json();
    for (const [k0, x] of Object.entries(R)) { const n = +k0; const sec = document.getElementById('e'+n); if(!sec) continue;
      sec.classList.add('fatto'); document.getElementById('s'+n).textContent = 'già salvato ✓';
      for (const i of sec.querySelectorAll('input[name=r'+n+']')) if (i.value === x.motivo) i.checked = true;
      try { const k = JSON.parse(x.nota||'{}'); if(k.nota) document.getElementById('n'+n).value = k.nota; } catch(e){} }
  } catch(e) {}
  conta(); })();
</script>"""


def scheda(ep, video):
    n = ep["n"]
    opz = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in ep["opzioni"])
    li = lambda xs: "<ul>" + "".join(f"<li>{x}</li>" for x in xs) + "</ul>"
    return (f"<section id=e{n}><h3>{html.escape(ep['titolo'])}</h3>"
            + (f"<video src={video} poster={video[:-4]}.jpg controls preload=none playsinline></video>" if video else "<p class=k>video non generato</p>")
            + f"<p class=k>video da -4 s a +2,5 s. <span style='color:#ffdc00'>GIALLO</span> = corridoio di Asmile (curvatura dal giroscopio, come a bordo: l'encoder sterzo era saltato); "
            f"<span style='color:#3f3'>VERDE</span> = dove sei andato davvero; <span style='color:#f55'>ROSSO</span> = ostacolo visto dal maestro (due camere).</p>"
            f"<p class=cl>{html.escape(ep['classe'])}</p>"
            f"<div class=tre><div class=col><h4>ASMILE ha visto / deciso / fatto</h4>{li(ep['asmile'])}</div>"
            f"<div class=col><h4>MAESTRO</h4>{li(ep['maestro'])}</div><div class=col><h4>TU (Daniele)</h4>{li(ep['daniele'])}</div></div>"
            f"<div class=voto><b>{html.escape(ep['domanda'])}</b><br>{opz}<br>"
            f"<textarea id=n{n} placeholder='nota (si salva da sola)'></textarea><span id=s{n} class=k></span></div></section>")


def pagina(episodi_per_sess, testa):
    for sess, eps in episodi_per_sess.items():
        dest = os.path.join(CASI, sess); os.makedirs(dest, exist_ok=True)
        fin = [(f"fr_{e['n']}.mp4", e["t"] - 4.0, e["t"] + 2.5, e.get("box")) for e in eps]
        clip_episodi(sess, fin, dest)
        altra = [s for s in episodi_per_sess if s != sess]
        corpo = [f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Frenate giro 23/12 sera</title><style>{CSS}</style>",
                 f"<h1>Frenate di Asmile v1.2.14 — giro del 23/12 sera, {sess[-6:-4]}:{sess[-4:-2]}</h1>",
                 testa.get(sess, ""),
                 "".join(f"<p><a href='/casi/{a}/'>&rarr; l'altro pezzo del giro ({a[-6:-4]}:{a[-4:-2]})</a></p>" for a in altra),
                 "<p><b id=cont></b> — la risposta si salva da sola.</p>"]
        sez = None
        for e in eps:
            if e.get("sezione") != sez:
                sez = e.get("sezione"); corpo.append(f"<h2>{html.escape(sez)}</h2>")
            v = f"fr_{e['n']}.mp4"
            corpo.append(scheda(e, v if os.path.exists(os.path.join(dest, v)) else None))
        open(os.path.join(dest, "index.html"), "w").write("\n".join(corpo) + JS)
        json.dump([dict(n=e["n"], t=e["t"], titolo=e["titolo"], classe=e["classe"]) for e in eps], open(os.path.join(dest, "casi.json"), "w"),
                  ensure_ascii=False, indent=0)
        print(sess, len(eps), "episodi ->", f"http://localhost:8765/casi/{sess}/")


TESTA = {}
S1, S2 = "session_20261223_190629", "session_20261223_191153"
# i 3 episodi che Daniele ha chiesto di guardare per primi (coordinatore 23/12 sera): testi dai registri, riletti a mano
PRIORITA = [
    dict(sess=S2, t=21569.0, sezione="0. I tre che hai chiesto tu", titolo="1 — Ripartenza dopo il supermercato: frenata per niente (19:11:55)",
         classe="FRENATA SBAGLIATA: ridondanza «visione persa» del limiter prima che Asmile fosse partito",
         asmile=["Asmile non aveva ancora deciso niente: prima decisione a 19:11:56,5 (camere/modello in avvio, 2,4 s dopo l'avvio della sessione)",
                 "limiter: av_req = <b>visione_persa</b> (Asmile muto con la bici sopra 1,5 m/s) da 19:11:55,0, vince=asmile, servo da 0 a <b>45,7°</b> in 1,8 s",
                 "nessun ostacolo: le decisioni appena arrivano dicono «libero» (paletti a 1,7-2,7 m a sinistra, fuori dal corridoio)",
                 "causa nel codice NON VERIFICATA: con il controllo.py che gira sul Pi (md5 eefe8544) la visione persa vale solo se Asmile ha gia' comandato in questa accensione; nel registro av_vivo e' falso in ogni riga prima di 19:11:56,5"],
         maestro=["bici da 5,5 a 6,5 km/h, nessun ostacolo nel corridoio vero (fotogrammi a 1,3 e 2,7 s: strada in pavé, paletti a sinistra oltre il marciapiede)",
                  "decelerazione della ruota fino a 2,0 m/s²: ferma a 19:11:57,4 (6,5 -> 0 km/h)"],
         daniele=["stavi ripartendo; la frenata e' tutta del servo (45°)", "poi riparti da 19:11:57,7"],
         domanda="Questa frenata:", opzioni=["sbagliata: niente davanti", "giusta", "non so"]),
    dict(sess=S1, t=21342.7, sezione="0. I tre che hai chiesto tu", titolo="2 — STOP: frenata partita a 11,7 m e fermi ~3,7 m prima della linea (19:08:08)",
         classe="(e) catena del freno: dosaggio sbagliato, il limiter va a 49° per una decel chiesta di 0,6-1,2",
         asmile=["19:08:08,7 STOP L1 a <b>11,7 m</b> (punto di fermata D072) a 12,6 km/h dalla ruota, decel chiesta <b>0,62</b> m/s² (poi 0,7-1,2 man mano)",
                 "limiter con velocita' da <b>GPS_IMU</b> (l'encoder per lui era «non plausibile» da 19:07:42: «encoder in disaccordo con GPS»): legge 9-11 km/h invece di 12,5",
                 "il controllo della frenata dosata sale fino a <b>49°</b> (fase chiude -> tiene) perche' non vede la decelerazione che vuole; la ruota misura <b>2,3 m/s²</b> = 2-3,7 volte quella chiesta",
                 "19:08:11,7 Asmile scrive «STOP a 3,7 m: arriviamo piano»: la bici e' gia' quasi ferma; ferma a 19:08:12,4"],
         maestro=["fotogramma 98,7 s: scritta STOP a ~10 m; fotogramma 102,4 s: bici ferma con la linea ancora ~3 m davanti (lettura a occhio, la distanza di bordo dice 3,7 m)",
                  "con 0,62 m/s² da 12,6 km/h servono 9,9 m: partire a 11,7 m era giusto; ha fermato presto perche' il freno ha morso 3 volte piu' forte"],
         daniele=["nessuna tua frenata (decel tutta col servo sopra 40°)"],
         domanda="Allo stop:", opzioni=["troppo presto: doveva arrivare alla linea", "andava bene", "non so"]),
    dict(sess=S1, t=21347.7, sezione="0. I tre che hai chiesto tu", titolo="3 — Subito dopo: seconda frenata alla stessa linea (19:08:13)",
         classe="(d) regola: la fermata a 3,7 m non conta come fermata fatta (D075.8 vale solo entro 2 m)",
         asmile=["19:08:12,4-13,0 ferma ~0,6 s a 3,7 m dalla linea; tu riparti",
                 "19:08:13,7 STOP L1 «a 2,8 m» rallenta, 19:08:14,1 stop_linea a 2,2 m, poi «decel 9,90» (limitata a 1,6) fino a 0,3 m",
                 "servo da 0 a <b>50°</b> (19:08:15,8): seconda fermata a 19:08:16,4 sulla linea",
                 "19:08:17,5 «strisce subito dopo la linea dello stop (D069)»: solo allerta"],
         maestro=["e' la STESSA linea della fermata di prima (stessa scritta, 3,7 m piu' avanti con la ruota)", "poi a 19:08:21-24 O1 «muri al centro a 6-7 m» in curva: rallenta e frena fino a 41° (vedi gli episodi del maestro piu' sotto)"],
         daniele=["ripartito dopo la prima fermata; frenato dal servo una seconda volta"],
         domanda="La seconda frenata:", opzioni=["sbagliata: mi ero gia' fermato", "giusta: la prima fermata era troppo lontana", "non so"]),
]
# Frenate CHIESTE da Asmile in moto che non hanno morso (registri: asmile_v1 + attivo_*.csv + sensor_hub brake_out_deg), riguardate a occhio
# sui fotogrammi. t = primo fotogramma della richiesta (s di sessione); cosa = lettura del maestro sul video.
REG = [
    (S1, 18.8, "muro di pietra davanti, in curva a 3 km/h (Asmile lo legge «persona 0,6 m»)", "B3V/SG frena fino a fermi", "limiter CIECO: velocita' NESSUNA (encoder giudicato «non plausibile» dall'avvio), servo 0°"),
    (S1, 32.5, "muro di pietra davanti in curva a 3-5 km/h (letto «persona 1,1-1,7 m» e poi «muri 2,0 m davanti in curva, niente passaggio»)", "SG, B3V, B3 frena fino a fermi", "limiter CIECO fino a 36,0 s: servo 0°"),
    (S1, 41.1, "spigolo del muro all'ingresso del vicolo, 10 km/h", "B3 «muri 2,0 m davanti in curva, niente passaggio: frena fino a fermi»", "servo max 25,7°: la richiesta salta (frena -> rallenta O2 -> allerta) prima del morso"),
    (S1, 59.3, "varco stretto 0,23-0,38 m a 4 m, 8 km/h", "V1 frena_dolce, poi solo rallenta", "servo max 32,5°, velocita' del limiter da GPS_IMU (1,4 contro 2,3 m/s della ruota)"),
    (S1, 65.1, "passaggio con muretto/panca a sinistra, letto «persona 1,7 m sulle strisce»", "X1 frena_dolce (fermi prima delle strisce)", "servo max 29,8°"),
    (S1, 114.4, "muro davanti a 2,9 m dopo lo stop, 6 km/h", "O1 frena_dolce «muri 2,9 m al centro»", "servo max 33,9°, limiter su GPS_IMU"),
    (S1, 125.8, "paracarro/spigolo di pietra all'angolo, 10-11 km/h (letto «persona 3,1 -> 0,6 m»)", "SG, poi EMERGENZA E1 «collisione con persona 1,7 m: dolce non basta», poi B3",
     "servo max 34,7°; mentre frenavi tu l'anti-impuntata lo porta a 17,5° e lo tiene li' (ripresa_attesa): l'emergenza non morde mai; tu a 2,0 m/s²"),
    (S2, 7.3, "bici davanti a 6,7 m + varco 0,80 m fra paletto e marciapiede, 7 km/h", "SG, poi V1 frena_dolce", "servo max 33,9°: richiesta tolta a 8,25 s («libero»), poi precarica"),
    (S2, 42.3, "auto ferma al centro a 6,6-8 m, 10 km/h", "O1 rallenta -> frena_dolce", "servo max 29,9°"),
    (S2, 93.1, "bici davanti a 9,7 m (e una persona a sinistra), 9 km/h", "SG frena_dolce", "servo max 34,5°; hai frenato tu (1,1 m/s²)"),
    (S2, 108.5, "muro dritto davanti a 1,8 m (varco 0,84 m), 6 km/h", "O3 frena_dolce, poi V1", "servo max 34,4°: a 109,1 s la decisione passa ad «allerta B3/S8» e il freno torna alla precarica; hai frenato tu (1,8 m/s² col servo a 25°)"),
]
# Lettura a occhio dei momenti trovati dalla stereo del maestro (SGBM): di notte molti sono falsi (luci, pave'): si dice quali.
VISTO = {
    (S1, 17.7): ("vero", "muro di pietra davanti in curva (stesso momento della frenata a 18,8 s)"),
    (S1, 42.1): ("dubbio", "spigolo del muro a sinistra all'ingresso del vicolo, in curva (D020)"),
    (S1, 46.7): ("falso", "a terra sul pave' (alto 0,30 m): stereo"),
    (S1, 47.7): ("dubbio", "muro/spigolo del vicolo in curva"),
    (S1, 49.1): ("dubbio", "spigolo del muro a sinistra in curva"),
    (S1, 51.1): ("vero", "muro davanti in curva a 3,4 m: Asmile ha frenato (B3)"),
    (S1, 55.5): ("falso", "riquadro enorme su muro illuminato: stereo"),
    (S1, 101.3): ("vero", "linea di STOP: frenata giusta (episodio 2)"),
    (S1, 123.7): ("vero", "paracarro/spigolo all'angolo (stesso momento dell'emergenza a 126,3 s)"),
    (S1, 56.3): ("di lato", "muro con paletti dove andava la bici: hai girato a destra (D020)"),
    (S1, 108.3): ("falso", "stereo"),
    (S2, 0.2): ("falso", "muro coi paletti a sinistra mentre riparti: nel corridoio non c'e' niente"),
    (S2, 5.5): ("dubbio", "paletti a sinistra a ~1,5 m: ci passi a destra"),
    (S2, 49.7): ("falso", "riquadro enorme a 0,8 m a 14 km/h: stereo"),
    (S2, 56.7): ("di lato", "gradino basso a sinistra (F1): non e' un ostacolo"),
    (S2, 58.9): ("vero", "due paletti all'imbocco: Asmile ha frenato (O2), 41°"),
    (S2, 69.3): ("di lato", "muro a destra a 3 km/h in curva"),
    (S2, 74.9): ("falso", "edificio lontano: stereo"),
    (S2, 92.5): ("vero", "bici davanti (SG): stesso momento della frenata a 93,1 s"),
    (S2, 93.7): ("vero", "persona a sinistra + bici davanti"),
    (S2, 105.1): ("dubbio", "qualcosa di basso a destra al buio: NON VERIFICATO"),
    (S2, 25.1): ("di lato", "porta/vetrina a destra mentre giri (D020)"),
    (S2, 38.1): ("falso", "riquadro enorme: stereo"),
    (S2, 39.3): ("falso", "pave': stereo"),
    (S2, 79.5): ("di lato", "muro illuminato a destra, tu giri a sinistra (D020)"),
}
OPZ_M = ["Asmile doveva frenare (e non l'ha fatto bene)", "bastava rallentare / la frenata andava bene", "non serviva: l'ostacolo era fuori dalla mia strada",
         "il maestro ha visto male (niente ostacolo)", "non so"]
NOMI_CL = {"a": "(a) non visto", "b": "(b) visto, distanza sbagliata", "c": "(c) visto ma scartato dai filtri / fuori corridoio",
           "d": "(d) regola che non frena (o frena tardi)", "e": "(e) frenata chiesta ma non eseguita / non morde (catena freno)", "f": "(f) altro / NON VERIFICATO",
           "OK": "OK: chiesta in tempo e il freno ha morso"}


def episodi_pagina():
    A = json.load(open(os.path.join(OUT, "analisi.json")))
    out = {S1: [], S2: []}
    for p in PRIORITA:
        e = dict(p); e["n"] = SESSIONI[p["sess"]]["base"] + len(out[p["sess"]]); e["box"] = None
        out[p["sess"]].append(e)
    D = sensori()
    for sess, ts, cosa, regola, perche in REG:
        t0 = A[sess]["t0"] + ts; i0, i1 = ix(D["t"], t0), ix(D["t"], t0 + 2.5)
        dmx = float(np.nanmax(D["dec"][i0:i1])); vv = float(D["v"][i0]) * 3.6
        sv = D["servo"][i0:i1]; dan = [D["dec"][k] for k in range(i0, i1) if D["dec"][k] >= 0.8 and (not np.isfinite(D["servo"][k]) or D["servo"][k] < 33)]
        n = SESSIONI[sess]["base"] + len(out[sess])
        out[sess].append(dict(n=n, sess=sess, t=t0, box=None, sezione="1. Frenate CHIESTE da Asmile che non hanno morso (dai registri)",
                              titolo=f"{ora(t0)} ({ts} s) — {cosa}", classe="(e) frenata chiesta ma non eseguita / non morde (catena freno)",
                              asmile=[f"regola: <b>{html.escape(regola)}</b>", f"freno: {html.escape(perche)}", f"servo vero max {np.nanmax(sv):.1f}° nei 2,5 s"],
                              maestro=[f"cosa c'era (fotogrammi): {html.escape(cosa)}", f"ruota {vv:.1f} km/h, decel max {dmx:.2f} m/s²",
                                       "la pinza morde da ~35°: sotto non frena davvero (D020 punto 3: la frenata giusta deve mordere ed essere tenuta)"],
                              daniele=[f"freno tuo: fino a {max(dan):.2f} m/s²" if dan else "nessuna tua frenata vista"],
                              domanda="Qui:", opzioni=OPZ_M))
    ordine = {"e": 0, "d": 1, "c": 2, "a": 3, "b": 4, "f": 5, "OK": 6}
    for sess, x in A.items():
        for e in sorted(x["episodi"], key=lambda e: (ordine.get(e["classe"], 9), e["t0"])):
            vis_m = VISTO.get((sess, round(e["t_sess"], 1)))
            e["visto"] = vis_m
            if vis_m is None or vis_m[0] not in ("vero", "dubbio"):
                continue
            Aa, L, Sv = e["asmile"], e["limiter"], e["servo"]
            vis = []
            for v in Aa["viste"][:6]:
                og = "; ".join(f"{o['c']} {o['d']} m [{o['xr0']:+.2f},{o['xr1']:+.2f}] {'tenuto' if o['ten'] else 'scartato ' + str(o['perche'])}" for o in v.get("ogg", [])[:3])
                vis.append(f"{ora(v['t'])} maestro {v['d_m']} m -> Asmile {v.get('az')} [{v.get('reg')}] {html.escape(str(v.get('mot', ''))[:90])}"
                           + (f" | oggetti: {html.escape(og)}" if og else " | <b>nessun oggetto a quella distanza</b>"))
            fr = "; ".join(f"{ora(f['t'])} {f['az']} {f['reg']}" for f in Aa["freni"][:4]) or "<b>nessuna frenata chiesta</b>"
            asm = vis + [f"frenate chieste: {fr}",
                         f"limiter: fonti {L['fonti']}, richieste {L['richieste']} cicli (eseguite {L['eseguite']}), cieco {L['cieco']}, angolo max {L['ang_max']}",
                         f"servo vero (sensor_hub): max {Sv['max']}°" + (f", morso (>=35°) a {ora(Sv['t_morso'])}" if Sv["t_morso"] else " — <b>mai al morso</b>")]
            mae = [f"ostacolo nel corridoio {'VERO' if e['kind'] == 'vero' else 'della ROTTA (dove andavi)'} {'davanti' if e['frontale'] else 'sul bordo'} "
                   f"da {e['d0']} m a {e['dmin']} m dal muso, fascia laterale [{e['e0']:+.2f}, {e['e1']:+.2f}] m, alto {e['h']} m",
                   f"velocita' ruota {e['v0'] * 3.6:.1f} km/h, spazio di frenata {e['sf0']} m, d'emergenza {e['se0']} m",
                   f"decel della ruota max {e['ruota']['dec_max']} m/s²", f"a occhio: <b>{e['visto'][0]}</b> — {html.escape(e['visto'][1])}", f"classe: {NOMI_CL.get(e['classe'], e['classe'])} — {html.escape(e['perche'])}"]
            dan = [f"freno tuo (decel che il servo non spiega): da {ora(e['daniele']['t'])}, fino a {e['daniele']['dec_max']} m/s²" if e["daniele"]["t"] else "nessuna tua frenata vista"]
            box = {round(c["t"] * 5) / 5.0: (c["box"], c["d"]) for c in e["campioni"]}
            n = SESSIONI[sess]["base"] + len(out[sess])
            out[sess].append(dict(n=n, sess=sess, t=e["t0"], box=box, sezione="2. Momenti trovati dalla stereo del maestro (solo quelli veri o dubbi a occhio)",
                                  titolo=f"{e['ora']} ({e['t_sess']} s) — {('ostacolo davanti' if e['frontale'] else 'ostacolo sul bordo')} a {e['d0']} -> {e['dmin']} m, {e['v0'] * 3.6:.0f} km/h",
                                  classe=NOMI_CL.get(e["classe"], e["classe"]), asmile=asm, maestro=mae, daniele=dan,
                                  domanda="Qui:", opzioni=OPZ_M))
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "tutto"
    if cmd in ("stereo", "tutto"):
        stereo()
    if cmd in ("analizza", "tutto"):
        analizza()
    if cmd in ("pagina", "tutto"):
        pagina(episodi_pagina(), TESTA)
