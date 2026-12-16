#!/usr/bin/env python3
"""confronto_giro_1612b.py — GIRO DEL 16/12 15:25 con Asmile v1.2.8 su #001 (copia di confronto_giro_1612a.py, giro 10:29). Zero sterzo dal registro (7680), t_wall-t_mono 1797430824.335. Passo in piu: corse (corse_verita.csv + frame_corsa_<n>.jpg), md (rapporto).
Daniele 14/12: «hai fatto bene in tante occasioni di frenate, ne hai perse altre», «hai perso dei muri e persone a frenare»; D027 sterzo.
Sessione session_20261216_152540 (registri asmile_/sterzo_20261216_102929, limiter_v3 attivo/speedlimiter/brake_elector_20261216_152255), stesso
boot (t_wall - t_mono = 1797430824.335), sensori in sensors_20261216_152303.csv, zero sterzo 7680 (epoca 14/12 15:37).
Niente segmentazione su questa sessione (Daniele 14/12): il maestro giudica guardando i fotogrammi (giudizi_maestro.json, a mano).
FRENO: la v1.2.8 arriva al limiter (av_vivo True); 'eseguita' = angolo >= 35 gradi; decel attesa per angolo misurata su questo giro (dec_attesa).
Passo 'perse': muri e persone nel corridoio VERO senza frenata (o tardi/poco) con la causa per comparto; dettaglio freno (latenza per richiesta),
sterzo D027 (chiesto -> ottenuto, encoder + giroscopio + corrente VESC), caso del muro 18:14:43 (encoder contro contagiri del VESC e giroscopio).
Solo Mac, Pi non toccato. Passi:
  tratti   tratti in moto dai sensori -> _maestro_giro_1612b/tratti_<pezzo>.json
  analisi  registri di bordo + sensori -> _maestro_giro_1612b/analisi.json + training/virtuale/confronto_giro_1612b.md (indice su git)
  pagina   video per fotogramma + dati per fotogramma -> asmile-loggers/_clip_casi_001/session_20261216_152540/ (http://localhost:8765/casi/...)
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/confronto_giro_1612b.py tratti|analisi|perse|pagina
"""
import bisect, csv, glob, json, math, os, re, subprocess, sys
import numpy as np

ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers")
B = os.path.join(LOGS, "_maestro_giro_1612b")
RG = os.path.join(LOGS, "asmile-001", "giro_20261216_1525_registri")
SESS = {"152540": dict(dir="session_20261216_152540", reg="152544", lim="152539")}
SENS = os.path.join(RG, "sensors_20261216_152303.csv")
QUANDO = "2026-12-16T15:25:00"
CENTRO, DEG_STEP, RAPP = 7680, 0.02197, 2.25           # epoca 14/12 15:37 (sterzo_calib del registro: centro 7680, sale verso DX)
M_COUNT = 2.1219e-05                                    # config/corridoio_001.json m_per_count_ruota
MUSO = 0.30
HW = 0.65
LIMITER_MORTO = (0.0, 0.0)                              # 18:13 v1.2.8: il limiter riceve Asmile (on-check: av_vivo True 100%) -> nessun tratto sordo
OUT_MD = os.path.join(ASM, "training", "virtuale", "confronto_giro_1612b.md")
CASI_DIR = os.path.join(LOGS, "_clip_casi_001", "session_20261216_152540")
V_STERZO_MIN = 1.0                                      # v1.2.8: niente sterzo sotto 1 m/s (correzione del rapporto sterzo_al_contrario)

GRUPPO = {"person": "persona", "child": "persona", "stroller": "persona", "wheelchair": "persona", "bicycle": "bici", "motorcycle": "bici",
          "car": "veicolo", "van": "veicolo", "truck": "veicolo", "bus": "veicolo", "tractor": "veicolo", "dog": "animale", "cat": "animale",
          "animal": "animale", "stop sign": "stop_cartello", "stop line": "stop_linea", "traffic cone": "ostacolo", "bollard": "ostacolo",
          "pole": "ostacolo", "barrier": "ostacolo", "trash can": "ostacolo", "bench": "ostacolo", "gate": "ostacolo", "chain": "ostacolo",
          "boom barrier": "ostacolo", "planter": "ostacolo", "glass door": "vetro", "shop window": "vetro", "glass storefront": "vetro",
          "railing": "muro", "fence": "muro", "metal grille": "muro", "door": "muro", "arch": "muro", "step": "gradino",
          "road marking": "segnaletica", "arrow road marking": "segnaletica", "traffic light": "semaforo", "traffic sign": "cartello"}
MOBILI = {"persona", "bici", "veicolo", "animale"}


def pezzi():
    """14/12: video intero della sessione (video_<lato>.h264 + frames_<lato>.csv): un solo pezzo; il maestro lavora solo nei tratti in moto"""
    return [dict(sess=s, nome=f"g1612b_{s}", moto="video", dir=os.path.join(LOGS, "asmile-001", S["dir"])) for s, S in SESS.items()]


def fcsv(p, lato):
    return os.path.join(p["dir"], f"frames_{lato}.csv")


def tms(path):
    return [int(r["t_ms"]) for r in csv.DictReader(open(path, errors="ignore")) if (r.get("t_ms") or "").strip().isdigit()]


# ------------------------------------------------------------------------------------------------ sensori
def sensori():
    cache = os.path.join(B, "sensori.npz")
    if os.path.exists(cache):
        z = np.load(cache)
        return {k: z[k] for k in z.files}
    cols = ("t_ms", "enc_wheel_cum", "enc_steer_raw", "imu_gz_dps", "imu_ay_g")
    D = {k: [] for k in cols}
    for r in csv.DictReader(open(SENS, errors="ignore")):
        try:
            v = [float(r[k]) for k in cols]
        except (ValueError, KeyError, TypeError):
            continue
        if v[0] < 1000:                         # 15:25: boot recente, t_ms ~160000-580000 (prima filtro a 1e6)
            continue
        for k, x in zip(cols, v):
            D[k].append(x)
    D = {k: np.array(v) for k, v in D.items()}
    t = D["t_ms"] / 1000.0
    s = D["enc_wheel_cum"] * M_COUNT
    k = 25
    ss = np.convolve(s, np.ones(k) / k, mode="same")
    v = np.gradient(ss, t)
    v[:k] = v[k]; v[-k:] = v[-k - 1]
    kd = 15
    vs = np.convolve(v, np.ones(kd) / kd, mode="same")
    dec = -np.gradient(vs, t)
    dec = np.convolve(dec, np.ones(kd) / kd, mode="same")
    deg = (D["enc_steer_raw"] - CENTRO) * DEG_STEP / RAPP
    deci = D["imu_ay_g"] * 9.81                     # 11/12: su #001 l'asse lungo e' ay (corr. 0,36 con la ruota; ax 0,05)
    deci = np.convolve(deci - np.median(deci), np.ones(20) / 20, mode="same")      # IMU 0,4 s, tolta la media (pendenza/montaggio)
    out = dict(t=t, s=s, v=np.clip(v, 0, None), dec=np.clip(dec, -4, 4), deci=deci, gz=D["imu_gz_dps"], deg=deg, raw=D["enc_steer_raw"])
    os.makedirs(B, exist_ok=True)
    np.savez(cache, **out)
    return out


def percorso_vero(D, ti, zmax=16.0, bias=0.2):
    """(z, x) del percorso VERO di Daniele dopo ti (ruota + giroscopio, gz negativo = destra), riferimento bici in ti."""
    i0 = int(np.searchsorted(D["t"], ti))
    s0 = D["s"][i0] if i0 < len(D["s"]) else D["s"][-1]
    j = int(np.searchsorted(D["s"], s0 + zmax + 2))
    j = min(max(j, i0 + 2), len(D["t"]) - 1, int(np.searchsorted(D["t"], ti + 12.0)))
    if j <= i0 + 1 or D["s"][j] - s0 < 1.0:                      # ferma o quasi: dritto
        return np.array([0.0, zmax]), np.array([0.0, 0.0])
    tt = D["t"][i0:j]; ds = np.diff(D["s"][i0:j], prepend=D["s"][i0])
    yaw = np.cumsum(np.radians(-(D["gz"][i0:j] - bias)) * np.diff(tt, prepend=tt[0]))   # + = destra (bias: deriva del giroscopio)
    z = np.cumsum(ds * np.cos(yaw)); x = np.cumsum(ds * np.sin(yaw))
    o = np.argsort(z)
    return z[o], x[o]



# ------------------------------------------------------------------------------------------------ passo 0: tratti in moto + velocita' al crash
def passo_tratti():
    """tratti in moto (ruota > 0,2 m/s, buchi < 8 s uniti, -2/+3 s) -> B/tratti_<pezzo>.json (t_ms veri)"""
    D = sensori(); t = D["t"]
    os.makedirs(B, exist_ok=True)
    mv = D["v"] > 0.2
    ep = episodi(t[::5], mv[::5], gap=8.0, dmin=0.0)
    ep = [(a - 2.0, b + 3.0) for a, b in ep if b - a >= 2.0]
    for p in pezzi():
        tR = np.array(tms(fcsv(p, "right"))) / 1000.0
        sec = [[round(float(max(a, tR[0])), 2), round(float(min(b, tR[-1])), 2)] for a, b in ep if b > tR[0] and a < tR[-1]]
        tr = [[int(a * 1000), int(b * 1000)] for a, b in sec]
        json.dump(dict(tratti=tr, tratti_s=sec, nota="t_ms veri del registro (frames_left.csv)"),
                  open(os.path.join(B, f"tratti_{p['nome']}.json"), "w"))
        print(p["nome"], len(tr), "tratti in moto,", round(sum(b - a for a, b in sec) / 60, 1), "min su", round((tR[-1] - tR[0]) / 60, 1),
              ":", [(ora(a), ora(b)) for a, b in sec])

# ------------------------------------------------------------------------------------------------ passo 1: stereo sugli oggetti del maestro
def passo_stereo():
    import cv2
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    f = R["focal_px"] / 2.0; nT = float(np.linalg.norm(cal.T)); Bm = nT / (1000.0 if nT > 10 else 1.0)
    cxh = R["P1"][0, 2] / 2.0
    sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=80, blockSize=5, P1=8 * 25, P2=24 * 25, disp12MaxDiff=2,
                                 uniquenessRatio=5, speckleWindowSize=100, speckleRange=1, preFilterCap=31, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    D = sensori()
    # s4m (la segmentazione di bordo) sugli stessi fotogrammi: dove il maestro vede uno stop, Asmile lo segmenta? (comparto 1 o 7)
    sys.path[:0] = [os.path.join(ASM, "pi", "autonomous")]
    from asmile.ingresso import Ingresso, CROP
    import onnxruntime as ort
    ing = Ingresso(R); cw, ch, y0c = CROP; x0c = (1280 - cw) // 2
    so = ort.SessionOptions(); so.intra_op_num_threads = 4
    seg = ort.InferenceSession(os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"), so, providers=["CPUExecutionProvider"])
    nin = seg.get_inputs()[0].name
    ID_STOP = {"stop_cartello": [11], "stop_linea": [33, 32]}
    for p in pezzi():
        sd = os.path.join(B, "seg", p["nome"]); out = os.path.join(B, f"maestro_{p['nome']}.jsonl")
        if not os.path.exists(os.path.join(sd, "summary_left.json")):
            print("maestro non ancora fatto:", p["nome"]); continue
        if os.path.exists(out):
            continue
        ogg = {}
        for r in csv.DictReader(open(os.path.join(sd, "objects_left.csv"))):
            ogg.setdefault(int(r["frame"]), []).append(r)
        stuff = {int(r["frame"]): r for r in csv.DictReader(open(os.path.join(sd, "stuff_left.csv")))}
        frames = sorted(stuff)
        tR = tms(fcsv(p, "right")); tL = tms(fcsv(p, "left"))
        vR = os.path.join(p["dir"], f"{p['moto']}_right.h264"); vL = os.path.join(p["dir"], f"{p['moto']}_left.h264")

        def gen(path):
            pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", path, "-fps_mode", "passthrough",
                                   "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
            while True:
                b = pr.stdout.read(1024000)
                if len(b) < 1024000:
                    pr.kill(); return
                yield np.frombuffer(b, np.uint8).reshape(800, 1280)
        gR, gL = gen(vR), gen(vL); jL, Lf = -1, None; fs = set(frames); righe = []
        for i, g in enumerate(gR):
            if i > frames[-1] or i >= len(tR):
                break
            t_i = tR[i]
            while jL < len(tL) - 1 and (jL < 0 or abs(tL[jL + 1] - t_i) <= abs(tL[jL] - t_i)):
                try:
                    Lf = next(gL); jL += 1
                except StopIteration:
                    break
            if i not in fs or Lf is None:
                continue
            r1 = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR); r2 = cv2.remap(Lf, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            h1 = cv2.resize(r1, (640, 400), interpolation=cv2.INTER_AREA); h2 = cv2.resize(r2, (640, 400), interpolation=cv2.INTER_AREA)
            disp = sgbm.compute(h1, h2).astype(np.float32) / 16.0
            zp, xp = percorso_vero(D, t_i / 1000.0)
            v = float(np.interp(t_i / 1000.0, D["t"], D["v"]))
            lst = []; cls4 = None
            for o in ogg.get(i, []):
                gr = GRUPPO.get(o["classe"]); conf = float(o["conf"] or 0)
                if gr is None or conf < 0.45:
                    continue
                bx = [float(o[k]) for k in ("x1", "y1", "x2", "y2")]
                pts = cv2.undistortPoints(np.array([[[bx[0], bx[1]]], [[bx[2], bx[3]]]], np.float32), cal.K1, cal.d1, R=R["R1"], P=R["P1"])[:, 0] / 2.0
                u0, u1 = sorted((int(max(0, pts[0, 0])), int(min(639, pts[1, 0])))); v0, v1 = sorted((int(max(0, pts[0, 1])), int(min(399, pts[1, 1]))))
                if u1 - u0 < 2 or v1 - v0 < 2:
                    continue
                hh = v1 - v0
                if gr in ("stop_linea", "segnaletica"):            # a terra: tutta la striscia
                    w_ = disp[v0:v1 + 1, u0:u1 + 1]
                else:
                    w_ = disp[v0 + hh // 4: v1 - hh // 8 + 1, u0 + (u1 - u0) // 4: u1 - (u1 - u0) // 4 + 1]
                w_ = w_[w_ > 1.0]
                if w_.size < 8:
                    lst.append(dict(c=gr, n=o["classe"], conf=round(conf, 2), box=[int(x) for x in bx], d=None)); continue
                Z = f * Bm / float(np.median(w_)); X0 = (u0 - cxh) * Z / f; X1 = (u1 - cxh) * Z / f
                if not (0.5 <= Z <= 30):
                    lst.append(dict(c=gr, n=o["classe"], conf=round(conf, 2), box=[int(x) for x in bx], d=None)); continue
                xc = float(np.interp(Z, zp, xp)) if len(zp) > 1 and Z <= zp[-1] else (float(xp[-1]) * Z / max(zp[-1], 1.0) if len(xp) and zp[-1] > 1 else 0.0)
                xr0, xr1 = X0 - xc, X1 - xc
                dentro = xr1 > -HW and xr0 < HW
                rec = dict(c=gr, n=o["classe"], conf=round(conf, 2), box=[int(x) for x in bx], d=round(Z - MUSO, 2),
                           xr0=round(xr0, 2), xr1=round(xr1, 2), dentro=bool(dentro), centro=bool(xr1 > -0.2 and xr0 < 0.2))
                if gr in ID_STOP:
                    if cls4 is None:
                        cls4 = seg.run(None, {nin: ing(g, "rif")[None, None].astype(np.float32)})[0][0].astype(np.uint8)
                    a0 = int(np.clip((u0 * 2 - x0c) * 512 / cw, 0, 511)); a1 = int(np.clip((u1 * 2 - x0c) * 512 / cw, 0, 511))
                    b0 = int(np.clip((v0 * 2 - y0c) * 288 / ch, 0, 287)); b1 = int(np.clip((v1 * 2 - y0c) * 288 / ch, 0, 287))
                    win = cls4[b0:b1 + 1, a0:a1 + 1]
                    rec["s4m_stop_frac"] = round(float(np.isin(win, ID_STOP[gr]).mean()), 3) if win.size else None
                    rec["s4m_classi"] = [int(x) for x in np.bincount(win.ravel(), minlength=61).argsort()[::-1][:3]] if win.size else []
                lst.append(rec)
            st = stuff[i]
            righe.append(dict(frame=i, t_ms=t_i, v=round(v, 2), linea_stop_m2f=int(st["linea_stop"]), pct_strada=float(st["pct_strada"]),
                              pct_strisce=float(st["pct_strisce"]), oggetti=lst))
        for gg in (gR, gL):
            gg.close()
        with open(out, "w") as fo:
            for r in righe:
                fo.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("stereo maestro:", p["nome"], len(righe), "fotogrammi", flush=True)


# ------------------------------------------------------------------------------------------------ registri di bordo
def jl(path, cose=None):
    out = []
    for l in open(path, errors="ignore"):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if cose is None or d.get("cosa") in cose:
            out.append(d)
    return out


def registri():
    R = dict(dec=[], fre=[], ste=[], scelte=[], att=[], lim=[])
    for s, S in SESS.items():
        a = jl(os.path.join(RG, f"asmile_20261216_{S['reg']}.jsonl"), {"asmile_v1", "asmile_comando_freno", "asmile_comando_sterzo"})
        R["dec"] += [d for d in a if d["cosa"] == "asmile_v1"]
        R["fre"] += [d for d in a if d["cosa"] == "asmile_comando_freno"]
        R["ste"] += [d for d in a if d["cosa"] == "asmile_comando_sterzo"]
        R["campioni"] = R.get("campioni", []) + jl(os.path.join(RG, f"asmile_20261216_{S['reg']}.jsonl"), {"campione", "stretto", "emergenza", "pronto", "frenata"})
        fl = os.path.join(RG, f"speedlimiter_20261216_{S['lim']}.jsonl")
        if os.path.exists(fl):
            R["lat_lim"] = R.get("lat_lim", []) + jl(fl, {"latenza_richiesta"})
        else:                                       # 15:25: registro speedlimiter non scaricato -> latenza_richiesta saltata
            R.setdefault("lat_lim", [])
            if not R.get("_avviso_lim"):
                print("SALTO: speedlimiter_*.jsonl non c'e' per questo giro: latenze decisione->letta->comando->morso non misurabili"); R["_avviso_lim"] = 1
        z = jl(os.path.join(RG, f"sterzo_20261216_{S['reg']}.jsonl"), {"sterzo_attuazione", "sterzo_scelta", "sterzo_episodio"})
        R["att"] += [d for d in z if d["cosa"] == "sterzo_attuazione"]
        R["scelte"] += [d for d in z if d["cosa"] == "sterzo_scelta"]
        for r in csv.DictReader(open(os.path.join(RG, f"attivo_20261216_{S['lim']}.csv"))):
            try:
                R["lim"].append((int(r["t_ms_reg"]) / 1000.0, float(r["angolo"] or 0), r["vince"], r["av_livello"], float(r["av_a_voluta"] or 0),
                                 r["av_regola"], float(r["v_enc"] or 0), float(r["dec"] or 0), r["av_vivo"] == "True", r["av_seq"],
                                 r["av_t_mono"], r["av_req"], r["av_applicato"] == "True"))
            except ValueError:
                continue
    for k in ("dec", "fre", "ste"):
        R[k].sort(key=lambda d: d["t_ms"])
    R["att"].sort(key=lambda d: d["t_ms"]); R["lim"].sort()
    return R


def tratti_moto():
    """14/12: i tratti in moto del passo 'tratti' (non tutto il video: la bici e' stata ferma dalle 14:26 alle 14:32)"""
    out = []
    for p in pezzi():
        for a, b in json.load(open(os.path.join(B, f"tratti_{p['nome']}.json")))["tratti_s"]:
            out.append((a, b, p["nome"]))
    return out


def in_moto(t, TR):
    return any(a <= t <= b for a, b, _ in TR)


def episodi(ts, ok, gap=0.6, dmin=0.25):
    ep, cur = [], None
    for t, o in zip(ts, ok):
        if o:
            if cur and t - cur[1] <= gap:
                cur[1] = t
            else:
                if cur and cur[1] - cur[0] >= dmin:
                    ep.append(tuple(cur))
                cur = [t, t]
    if cur and cur[1] - cur[0] >= dmin:
        ep.append(tuple(cur))
    return ep


def dec_attesa(ang):
    """decelerazione che il freno di Asmile da' da solo per angolo (misurata su questo giro, v > 1,5 m/s, mediana)."""
    # 18:13 v1.2.8 (freno che frena davvero): mediane misurate su questo giro a v > 1,2 m/s con l'angolo di 0,4 s prima
    # (<20: 0; 20-30: 0,36; 30-35: 0,91; 35-45: 1,25-1,29; >45: ~1,3)
    return 0.0 if ang < 20 else (0.36 if ang < 30 else (0.9 if ang < 35 else 1.3))


def maestro_righe():
    out = []
    for f in sorted(glob.glob(os.path.join(B, "maestro_g1412_*.jsonl"))):
        out += [json.loads(l) for l in open(f)]
    out.sort(key=lambda r: r["t_ms"])
    return out


def maestro_decide(r):
    """cosa avrebbe fatto la bici secondo il maestro (regole di Daniele in forma semplice, regole_asmile.P):
    stop: cartello/linea di stop entro 15 m davanti (nel corridoio vero +-1,5 m) -> stop_linea quando la decel per fermarsi alla linea
    arriva a 0,68; persona/bici/veicolo nel corridoio vero: frena_dolce se la decel per restare a 3 m (persone/veicoli) >= 0,68 o TTC <= 1,5 s;
    emergenza se dentro e al centro e la decel con latenza 1,2 s supera 1,6 m/s2."""
    v = max(r["v"], 0.0); best = ("niente", None, "")
    rank = {"niente": 0, "allerta": 1, "stop_linea": 3, "frena_dolce": 2, "emergenza": 4}
    for o in r["oggetti"]:
        d = o.get("d")
        if d is None or d <= 0.3:
            continue
        az = "niente"
        if o["c"] in ("stop_linea", "stop_cartello") and d <= 15 and o["xr1"] > -1.5 and o["xr0"] < 1.5 + (0.5 if o["c"] == "stop_cartello" else 0):
            a = v * v / (2 * max(d - 0.05, 0.2))
            az = "stop_linea" if a >= 0.68 else "allerta"
        elif o["c"] in MOBILI and o.get("dentro") and d <= 20:
            dr = 3.0
            a = v * v / (2 * max(d - dr, 0.2)) if d > dr else 9.9
            ttc = d / v if v > 0.3 else 99
            az = "frena_dolce" if (a >= 0.68 or ttc <= 1.5) else "allerta"
            if o.get("centro"):
                sl = d - v * 1.2
                ae = v * v / (2 * max(sl, 0.2)) if sl > 0 else 9.9
                if ae > 1.6 and v > 0.8:
                    az = "emergenza"
        if rank[az] > rank[best[0]]:
            best = (az, o, f"{o['n']} a {d:.1f} m")
    return best


def corridoio_k(D):
    """corridoio di BORDO rigiocato coi sensori del giro (pi/autonomous/corridoio.py, zero dell'epoca 14/12 15:37 = 7680): curvatura k
    (1/m, + = destra) per ogni campione del sensor_hub, + parametri (ds, L di decadimento)."""
    cache = os.path.join(B, "corridoio.npz")
    sys.path[:0] = [os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "pi", "steering")]
    import sterzo_calib as SC
    from corridoio import Corridoio
    cor = Corridoio("asmile-001", calib=SC.calib(QUANDO))
    if os.path.exists(cache):
        z = np.load(cache)
        return dict(k=z["k"], oriz=z["oriz"], ds=cor.par["ds_m"], L=cor.par["L_decadimento_m"])
    K_, O_ = [], []
    for tt, sr, v, gz in zip(D["t"], D["raw"], D["v"], D["gz"]):
        cor.update(tt, int(sr), v, gz); K_.append(cor.k); O_.append(cor.orizzonte)
    np.savez(cache, k=np.array(K_), oriz=np.array(O_))
    return dict(k=np.array(K_), oriz=np.array(O_), ds=cor.par["ds_m"], L=cor.par["L_decadimento_m"])


def verita_sterzo(D, KC, ti, z_da=1.5, z_a=4.5, bias=0.2):
    """di quanto sei passato a DESTRA (+) del corridoio di Asmile fra 1,5 e 4,5 m (percorso vero da ruota + giroscopio contro l'arco del
    corridoio in quell'istante). None se nei 12 s dopo hai percorso meno di 4,5 m (manovra a passo d'uomo)."""
    zv, xv = percorso_vero(D, ti, zmax=z_a + 1.0, bias=bias)
    if len(zv) < 3 or zv[-1] < z_a:
        return None
    i = min(int(np.searchsorted(D["t"], ti)), len(D["t"]) - 1)
    k = float(KC["k"][i]); ds = KC["ds"]
    n = int((z_a + 2) / ds) + 2; ss = (np.arange(n) + 0.5) * ds
    psi = np.cumsum(k * np.exp(-ss / KC["L"])) * ds
    za = np.cumsum(np.cos(psi)) * ds; xa = np.cumsum(np.sin(psi)) * ds
    zz = np.linspace(z_da, z_a, 7)
    return float(np.mean(np.interp(zz, zv, xv) - np.interp(zz, za, xa)))


def latenze(R, fren_asm, TR):
    """ritardo per richiesta: righe 'latenza_richiesta' del limiter (foto->decisione, decisione->letta, letta->comando, comando->morso) e,
    per ogni frenata di Asmile in moto, il ritardo foto->decisione scritto da Asmile (ritardo_s) e i ms della catena di bordo."""
    righe = []
    for d in R.get("lat_lim", []):
        righe.append({k: d.get(k) for k in ("t_mono", "seq", "livello", "regola", "foto_a_decisione_ms", "decisione_a_letta_ms", "letta_a_comando_ms",
                                            "comando_a_morso_ms", "morso")})
    cam = [d for d in R.get("campioni", []) if in_moto(d["t_ms"] / 1000.0, TR) and (d.get("v") or 0) >= 0.5]
    rit = np.array([d["ritardo_s"] for d in cam if d.get("ritardo_s") is not None]) * 1000.0
    tot = np.array([d["ms"]["totale"] for d in cam if (d.get("ms") or {}).get("totale") is not None])
    seg = np.array([d["ms"]["seg"] for d in cam if (d.get("ms") or {}).get("seg") is not None])
    dep = np.array([d["ms"]["depth"] for d in cam if (d.get("ms") or {}).get("depth") is not None])
    stati = {}
    for d in cam:
        k = (d.get("ms") or {}).get("stato")
        stati[k] = stati.get(k, 0) + 1
    q = lambda a: None if not len(a) else dict(p50=round(float(np.percentile(a, 50)), 1), p95=round(float(np.percentile(a, 95)), 1), max=round(float(a.max()), 1))
    ct = [d["t_ms"] / 1000.0 for d in R.get("campioni", [])]
    per = []
    for f in fren_asm:
        j = bisect.bisect_left(ct, f["t_prima"] - 0.05)
        d = R["campioni"][j] if j < len(ct) and abs(ct[j] - f["t_prima"]) < 0.5 else {}
        per.append(dict(t0=f["t0"], regola=f["regola"], seq=f["seq_asmile"][0], foto_a_decisione_ms=None if d.get("ritardo_s") is None else round(d["ritardo_s"] * 1000, 1),
                        catena_ms=(d.get("ms") or {}).get("totale"), decisione_a_letta_ms=None if not f["ricevuta"] else "vedi latenza_richiesta",
                        letta=f["ricevuta"]))
    return dict(righe_latenza_richiesta=righe, n_latenza_richiesta=len(righe), foto_a_decisione_ms=q(rit), catena_ms=q(tot), seg_ms=q(seg), depth_ms=q(dep),
                stati_catena=stati, n_campioni=len(cam), per_frenata=per)


def carico(TR):
    """carico del Pi nel giro (/data/logging/carico/carico_*.jsonl, 1 Hz): load, temperatura, frequenza, CPU % per servizio."""
    fs = sorted(glob.glob(os.path.join(RG, "carico_*.jsonl")))
    if not fs:
        return None
    a, b = TR[0][0] - 5, TR[-1][1] + 5
    L = [d for f in fs for d in jl(f) if a <= d.get("t", 0) <= b]
    if not L:
        return None
    out = dict(n=len(L), load1_max=max(d["load"][0] for d in L), load1_med=round(float(np.median([d["load"][0] for d in L])), 2),
               temp_max=max(d["temp_c"] for d in L), mhz_min=min(d["mhz"] for d in L), mhz_med=float(np.median([d["mhz"] for d in L])), serv={})
    nomi = sorted({k for d in L for k in d.get("serv", {})})
    for k in nomi:
        c = [d["serv"][k]["cpu"] for d in L if k in d.get("serv", {})]
        out["serv"][k] = dict(cpu_med=round(float(np.median(c)), 1), cpu_max=max(c), rss_mb=max(d["serv"][k]["rss_mb"] for d in L if k in d.get("serv", {})))
    return out


def on_check():
    fs = sorted(glob.glob(os.path.join(RG, "on_check_*.json")))
    return json.load(open(fs[-1])) if fs else None


# ------------------------------------------------------------------------------------------------ passo 2: analisi
def passo_analisi():
    D = sensori(); R = registri(); TR = tratti_moto(); M = maestro_righe()
    t = D["t"]
    tD = [d["t_ms"] / 1000.0 for d in R["dec"]]; tF = [d["t_ms"] / 1000.0 for d in R["fre"]]
    L = np.array([(x[0], x[1]) for x in R["lim"]]); Lt = L[:, 0]; La = L[:, 1]

    def angolo(ti):                                     # angolo VERO del freno (qui lo muove solo il limite di velocita' del limiter)
        j = int(np.searchsorted(Lt, ti)); j = min(max(j, 0), len(Lt) - 1)
        return float(La[j]) if abs(Lt[j] - ti) < 0.5 else 0.0

    def dec_a(ti):
        j = bisect.bisect_right(tD, ti) - 1
        return R["dec"][j] if j >= 0 and ti - tD[j] < 1.0 else None

    def fre_a(ti):
        j = bisect.bisect_right(tF, ti) - 1
        return R["fre"][j] if j >= 0 and ti - tF[j] < 1.0 else None

    def fai(ti):
        d = dec_a(ti); fq = fre_a(ti)
        return dict(azione=d["azione"] if d else "?", regola=d["regola"] if d else "?", motivo=(d["motivo"] if d else "")[:120],
                    freno=(fq or {}).get("livello"), a_voluta=(fq or {}).get("a_voluta"), angolo=round(angolo(ti), 1))

    mot = np.array([in_moto(x, TR) for x in t])
    # ---- frenate di ASMILE: richieste (livello) ed eseguite (vince=asmile)
    rich = episodi([d["t_ms"] / 1000.0 for d in R["fre"]], [bool(d.get("livello")) and in_moto(d["t_ms"] / 1000.0, TR) for d in R["fre"]], gap=0.8, dmin=0.0)
    fren_asm = []
    for a, b in rich:
        seg = [d for d in R["fre"] if a <= d["t_ms"] / 1000.0 <= b and d.get("livello")]
        if max((d.get("v") or 0) for d in seg) < 0.5:          # 14/12: "in movimento" = Asmile a >= 0,5 m/s (le P3/E1 da fermo no)
            continue
        regs = {}
        for d in seg:
            regs[d["regola"]] = regs.get(d["regola"], 0) + 1
        ang = max((x[1] for x in R["lim"] if a <= x[0] <= b + 0.5), default=0.0)
        i0, i1 = np.searchsorted(t, a), np.searchsorted(t, b + 1.0)
        wl = [x for x in R["lim"] if a <= x[0] <= b + 0.5]
        ricevuta = any(x[8] for x in wl)                    # il limiter ha visto la richiesta di Asmile viva almeno una volta
        morto = not ricevuta
        fren_asm.append(dict(t0=round(a, 2), t1=round(b, 2), durata=round(b - a, 2), regole=regs, regola=max(regs, key=regs.get),
                             livelli=sorted({d["livello"] for d in seg}), a_voluta_max=max((d.get("a_voluta") or 0) for d in seg),
                             v_asmile=round(max((d.get("v") or 0) for d in seg) * 3.6, 1),
                             motivo=seg[0]["motivo"][:120], v0=round(float(D["v"][i0]) * 3.6, 1), angolo_max=round(ang, 1),
                             dec_max=round(float(D["dec"][i0:i1].max()) if i1 > i0 else 0, 2), eseguita=(not morto) and ang >= 35,
                             limiter_morto=morto, ricevuta=ricevuta, seq_asmile=[seg[0].get("seq"), seg[-1].get("seq")],
                             seq_limiter=sorted({x[9] for x in wl}), av_t_mono_limiter=sorted({x[10] for x in wl})[:2],
                             v_obiettivo=min((d.get("v_obiettivo") if d.get("v_obiettivo") is not None else 99) for d in seg),
                             vince_limiter=sorted({x[2] for x in wl}), t_prima=seg[0]["t_ms"] / 1000.0))
    # ---- interventi di DANIELE sul freno
    ang_t = np.array([max(angolo(x), angolo(x - 0.3), angolo(x - 0.6)) for x in t[::5]]); tt5 = t[::5]   # il freno agisce con ~0,4 s di ritardo
    att = np.array([dec_attesa(a) for a in ang_t])
    v5 = D["v"][::5]; d5 = D["dec"][::5]; mot5 = mot[::5]; i5 = D["deci"][::5]
    ok = (d5 - att >= 0.6) & (i5 - att >= 0.3) & (v5 > 0.8) & mot5        # ruota E IMU d'accordo (la ruota ha dei salti: 'encoder non plausibile')
    fren_dan = []
    for a, b in episodi(tt5, ok, gap=1.0, dmin=0.3):
        i0, i1 = np.searchsorted(tt5, a), np.searchsorted(tt5, b) + 1
        dv = (v5[max(i0 - 2, 0)] - v5[min(i1, len(v5) - 1)])
        if dv / max(b - a + 0.2, 0.1) > 4.0:          # salto della ruota (piu' di 4 m/s2 di media: impossibile in bici)
            continue
        k = i0 + int(np.argmax(np.minimum(d5[i0:i1], i5[i0:i1] + 1.0)))
        f0 = fai(a); f_pre = fai(a - 1.0)
        fren_dan.append(dict(t0=round(a, 2), t1=round(b, 2), durata=round(b - a, 2), v0=round(float(v5[max(i0 - 2, 0)]) * 3.6, 1),
                             v1=round(float(v5[min(i1, len(v5) - 1)]) * 3.6, 1), dec_picco=round(float(d5[k]), 2),
                             angolo_asmile=round(float(ang_t[i0:i1].max()), 1), asmile=f0, asmile_prima=f_pre,
                             asmile_frenava=bool(f0["freno"]) or bool(f_pre["freno"]), limiter_morto=LIMITER_MORTO[0] <= a <= LIMITER_MORTO[1]))
    for f in fren_asm:
        dd = [g for g in fren_dan if f["t0"] - 1.0 <= g["t0"] <= f["t1"] + 2.0]
        f["daniele"] = [dict(t0=g["t0"], v0=g["v0"], v1=g["v1"], dec=g["dec_picco"]) for g in dd]
        i0, i1 = np.searchsorted(t, f["t0"]), np.searchsorted(t, f["t1"] + 2.0)
        f["v_dopo_2s"] = round(float(D["v"][min(i1, len(t) - 1)]) * 3.6, 1)
        vo = f["v_obiettivo"] if f["v_obiettivo"] < 50 else 0.0
        a_ = max(f["a_voluta_max"], 0.1); v0 = f["v_asmile"] / 3.6
        f["doveva"] = (f"frenare a {a_:.2f} m/s2 fino a {vo * 3.6:.0f} km/h: {max(v0 - vo, 0) / a_:.1f} s, {max(v0 * v0 - vo * vo, 0) / (2 * a_):.1f} m"
                       + (" (freno sopra 35 gradi)" if a_ >= 0.5 else ""))
    # ---- interventi di DANIELE sullo sterzo (dalle corse del servizio sterzo_asmile)
    ste_dan, corse = [], []
    KC = corridoio_k(D)
    sc_t = [c["t_ms"] / 1000.0 for c in R["scelte"]]
    for c in R["att"]:
        t0 = c["t_ms"] / 1000.0; t1 = c.get("t_ms_fine", c["t_ms"]) / 1000.0
        if not in_moto(t0, TR):
            continue
        i0 = int(np.searchsorted(t, t0)); i1 = int(np.searchsorted(t, max(t1, t0 + 0.05))); i2 = int(np.searchsorted(t, t1 + 2.0))
        fatti = float(D["deg"][min(i1, len(t) - 1)] - D["deg"][i0])
        dopo = float(D["deg"][min(i2, len(t) - 1)] - D["deg"][min(i1, len(t) - 1)])
        sg = 1 if c["lato"] == "dx" else -1
        passi = int(c.get("pos_fine", c["pos"]) - c["pos"])
        vera = c["i_mot_max"] >= 1.0 and abs(passi) >= 20
        js = bisect.bisect_right(sc_t, t0 + 0.01) - 1
        scelta = R["scelte"][js] if js >= 0 and t0 - sc_t[js] < 0.5 else {}
        v = float(np.interp(t0, D["t"], D["v"]))
        gz = float(np.mean(D["gz"][i0:max(i2, i0 + 1)]))
        off = verita_sterzo(D, KC, t0)
        ver = None if off is None else ("dx" if off > 0.10 else ("sx" if off < -0.10 else "dritto"))
        giudizio = ("non misurabile (meno di 4,5 m percorsi)" if ver is None else "giusto" if ver == c["lato"] else
                    "non serviva (sei andato dritto lungo il corridoio)" if ver == "dritto" else "lato sbagliato")
        tipo = None
        if c["esito"] == "BLOCCATO" or (c["esito"] == "STOP_SERVIZIO" and c["i_mot_max"] >= 10 and "corsa oltre" in c["motivo"]):
            tipo = "si_oppone (corsa di 2 s con corrente alta: il manubrio non arriva, lo tieni tu)"
        elif "VERSO SBAGLIATO" in c["motivo"]:
            m_ = re.search(r"encoder ([+-]\d+)", c["motivo"])
            if m_ and abs(int(m_.group(1))) * DEG_STEP / RAPP >= 1.0:
                tipo = "sterza lui dall'altra parte (encoder al contrario >= 1 grado)"
        elif abs(fatti) >= 2 and dopo * sg <= -0.5 * abs(fatti):
            tipo = "riporta il manubrio dopo la correzione"
        if not vera:
            m_ = re.search(r"encoder ([+-]\d+)", c["motivo"])
            causa = (f"non partita: nei primi {c.get('cicli', 0)} cicli l'encoder si e' mosso di {m_.group(1) if m_ else '?'} passi "
                     f"({abs(int(m_.group(1))) * DEG_STEP / RAPP if m_ else 0:.2f} gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO')"
                     if "VERSO SBAGLIATO" in c["motivo"] else f"motore fermo ({c['esito']})")
        elif v < V_STERZO_MIN:
            causa = "(e) passo d'uomo: sotto 1 m/s (la v1.2.8 non doveva sterzare)"
        elif ver in ("dx", "sx") and ver != c["lato"] and c["regola"] == "B3":
            causa = "(d) B3 sceglie il lato dal segno della curva, non dal passaggio libero"
        elif ver == "dritto" and c["regola"] == "S8":
            causa = "(d) S8 soglia: tu tieni il muro piu' vicino"
        elif ver in ("dx", "sx") and ver != c["lato"] and abs(float(KC["k"][i0])) >= 0.05:
            causa = "(c) corridoio curvo: prolunga la curva mentre tu raddrizzi"
        elif ver in ("dx", "sx") and ver != c["lato"]:
            causa = f"(d) regola {c['regola']}: lato sbagliato"
        elif ver == "dritto":
            causa = f"(d) regola {c['regola']}: correzione non necessaria"
        else:
            causa = "-"
        cc = dict(t0=round(t0, 2), t1=round(t1, 2), lato=c["lato"], regola=c["regola"], gradi_chiesti=c["gradi"], gradi_fatti=round(fatti, 1),
                  gradi_fatti_vesc=c.get("gradi_fatti"), passi=passi, vera=vera,
                  dopo_2s=round(dopo, 1), esito=c["esito"], motivo=c["motivo"][:70], i_mot_max=c["i_mot_max"], daniele=tipo,
                  v_kmh=round(v * 3.6, 1), manubrio_prima=round(float(D["deg"][i0]), 1), manubrio_fine=round(float(D["deg"][min(i1, len(t) - 1)]), 1),
                  manubrio_2s=round(float(D["deg"][min(i2, len(t) - 1)]), 1), gz=round(gz, 1), girava="dx" if gz < -3 else ("sx" if gz > 3 else "dritto"),
                  k_corridoio=round(float(KC["k"][i0]), 3), scarto_vero_m=None if off is None else round(off, 2), verita=ver, giudizio=giudizio,
                  causa=causa, perche=(scelta.get("motivo") or "")[:120], asmile=fai(t0))
        corse.append(cc)
        if tipo:
            ste_dan.append(cc)
    # ---- latenza per richiesta, carico del Pi, on-check
    LAT = latenze(R, fren_asm, TR)
    CAR = carico(TR)
    ONC = on_check()
    # ---- 14/12: STERZO DI ASMILE IN OMBRA (difetto "master OFF": nessuna corsa vera). Episodi delle scelte (sterzo_scelta, esito OMBRA)
    # in moto: lato, gradi, regola, motivo; e cosa ha fatto il manubrio di Daniele nei 1,5 s dopo (stesso verso / al contrario / fermo)
    sc = [c for c in R["scelte"] if c.get("esito") == "OMBRA" and c.get("lato") and in_moto(c["t_ms"] / 1000.0, TR)]
    ste_ombra = []
    for a, b in episodi([c["t_ms"] / 1000.0 for c in sc], [True] * len(sc), gap=1.0, dmin=0.0):
        cc = [c for c in sc if a <= c["t_ms"] / 1000.0 <= b]
        lati = {}
        for c in cc:
            lati[c["lato"]] = lati.get(c["lato"], 0) + 1
        lato = max(lati, key=lati.get); sg = 1 if lato == "dx" else -1
        i0 = int(np.searchsorted(t, a)); i1 = int(np.searchsorted(t, max(b, a) + 1.5))
        dd = float(D["deg"][min(i1, len(t) - 1)] - D["deg"][i0])
        dan = "stesso verso" if dd * sg >= 2 else ("al contrario" if dd * sg <= -2 else "manubrio quasi fermo")
        regs = {}
        for c in cc:
            regs[c["regola"]] = regs.get(c["regola"], 0) + 1
        ste_ombra.append(dict(t0=round(a, 2), t1=round(b, 2), lato=lato, lati=lati, gradi_max=round(max(c["gradi"] for c in cc), 1),
                              regola=max(regs, key=regs.get), regole=regs, motivo=cc[0]["motivo"][:140], v=round(max(c.get("v") or 0 for c in cc) * 3.6, 1),
                              daniele_deg_1s5=round(dd, 1), daniele=dan, n=len(cc)))
    # ---- zero dello sterzo: manubrio a ruota dritta (giroscopio ~0) per finestre di 5 s
    zero = []
    gzs = np.convolve(D["gz"], np.ones(50) / 50, mode="same")
    for w0 in np.arange(math.floor(t[0] / 5) * 5, t[-1], 5.0):
        m = (t >= w0) & (t < w0 + 5) & (D["v"] > 1.5) & (np.abs(gzs) < 2) & mot
        if m.sum() > 40:
            zero.append((round(float(w0), 1), round(float(np.median(D["deg"][m])), 1)))
    salti = [(zero[i][0], zero[i - 1][1], zero[i][1]) for i in range(1, len(zero)) if abs(zero[i][1] - zero[i - 1][1]) >= 5]
    # ---- maestro vs Asmile
    conf = []
    for r in M:
        ti = r["t_ms"] / 1000.0
        az, o, perche = maestro_decide(r)
        dd = [dec_a(ti + x) for x in (-1.0, -0.5, 0.0, 0.5, 1.0)]
        azs = {d["azione"] for d in dd if d}
        conf.append(dict(t=round(ti, 2), maestro=az, perche=perche, oggetto=o, asmile=sorted(azs), regole=sorted({d["regola"] for d in dd if d})))
    # stop
    stop_ep = episodi([c["t"] for c in conf], [c["maestro"] in ("stop_linea",) or (c["oggetto"] or {}).get("c") in ("stop_linea", "stop_cartello")
                                                and (c["oggetto"] or {}).get("d", 99) is not None and (c["oggetto"] or {}).get("d", 99) <= 15 for c in conf],
                      gap=2.5, dmin=0.0)
    stop = []
    for a, b in stop_ep:
        vista = [d for d in R["dec"] if a - 4 <= d["t_ms"] / 1000.0 <= b + 6 and (d["regola"] == "L1" or d["azione"] == "stop_linea")]
        cc = [c for c in conf if a <= c["t"] <= b]
        dmin_ = min(((c["oggetto"] or {}).get("d") or 99 for c in cc), default=None)
        i0, i1 = np.searchsorted(t, a), np.searchsorted(t, b + 4)
        vmin = float(D["v"][i0:i1].min()) * 3.6 if i1 > i0 else None
        dan = [f for f in fren_dan if a - 1 <= f["t0"] <= b + 4]
        stop.append(dict(t0=round(a, 2), t1=round(b, 2), cosa=sorted({(c["oggetto"] or {}).get("n", "") for c in cc}), d_min=dmin_,
                         asmile_l1=len(vista), vista=bool(vista), v_min_kmh=None if vmin is None else round(vmin, 1),
                         daniele_frena=bool(dan), asmile_frenata_eseguita=any(f["eseguita"] and a - 3 <= f["t0"] <= b + 3 for f in fren_asm)))
    # FERMATE di Daniele (ruota < 0,4 m/s dopo > 2 m/s nei 6 s prima): che cosa c'era (maestro) e cosa ha fatto Asmile
    fermate, last = [], -99
    for i in range(0, len(t), 10):
        if D["v"][i] < 0.4 and (mot[i] or any(abs(t[i] - b) < 3 for a, b, _ in TR)):
            j = int(np.searchsorted(t, t[i] - 6))
            if D["v"][j:i].max() > 2 and t[i] - last > 8:
                last = t[i]; tf = float(t[i])
                cc = [c for c in conf if tf - 8 <= c["t"] <= tf + 1]
                sto = [(c["oggetto"] or {}) for c in cc if (c["oggetto"] or {}).get("c") in ("stop_linea", "stop_cartello")]
                sto += [o for c_ in [r for r in M if tf - 8 <= r["t_ms"] / 1000.0 <= tf + 1] for o in c_["oggetti"]
                        if o["c"] in ("stop_linea", "stop_cartello") and (o.get("d") or 0) <= 15]
                m2f = any(r["linea_stop_m2f"] for r in M if tf - 8 <= r["t_ms"] / 1000.0 <= tf + 1)
                mob = sorted({c["perche"] for c in cc if c["maestro"] in ("frena_dolce", "emergenza")})
                l1 = [d for d in R["dec"] if tf - 8 <= d["t_ms"] / 1000.0 <= tf + 1 and d["regola"] == "L1"]
                fre = [f for f in fren_asm if tf - 8 <= f["t0"] <= tf + 1]
                dan = [f for f in fren_dan if tf - 8 <= f["t0"] <= tf + 1]
                fermate.append(dict(t=round(tf, 2), maestro_stop=bool(sto) or m2f, stop_cosa=sorted({o.get("n", "") for o in sto}) + (["linea (Mask2Former)"] if m2f else []),
                                    stop_d=min((o.get("d") or 99 for o in sto), default=None), maestro_mobili=mob, asmile_l1=bool(l1),
                                    asmile_regole=sorted({f["regola"] for f in fre}), asmile_eseguita=any(f["eseguita"] for f in fre),
                                    daniele_frena=bool(dan), limiter_morto=LIMITER_MORTO[0] <= tf <= LIMITER_MORTO[1], maestro_c_e=bool(cc)))
    # Asmile L1 senza stop del maestro (frenate inutili allo stop?)
    l1_ep = episodi([d["t_ms"] / 1000.0 for d in R["dec"]], [d["regola"] == "L1" and in_moto(d["t_ms"] / 1000.0, TR) for d in R["dec"]], gap=1.5, dmin=0.0)
    l1_falsi = [dict(t0=round(a, 2), t1=round(b, 2)) for a, b in l1_ep if M and not any(s["t0"] - 4 <= a <= s["t1"] + 6 for s in stop)
                and not any(f["maestro_stop"] and f["t"] - 8 <= a <= f["t"] + 1 for f in fermate)
                and any(abs(r["t_ms"] / 1000.0 - a) < 3 for r in M)]
    # emergenze mancate: maestro emergenza o Daniele forte (>= 1,5) senza emergenza di Asmile
    emerg = []
    for c in conf:
        if c["maestro"] == "emergenza" and "emergenza" not in c["asmile"]:
            emerg.append(dict(t=c["t"], fonte="maestro", perche=c["perche"], asmile=c["asmile"], regole=c["regole"]))
    for f in fren_dan:
        if f["dec_picco"] >= 1.5 and not any(abs(e["t"] - f["t0"]) < 2 for e in emerg):
            dd = [d for d in R["dec"] if f["t0"] - 1.5 <= d["t_ms"] / 1000.0 <= f["t0"] + 0.5]
            if not any(d["azione"] == "emergenza" for d in dd):
                emerg.append(dict(t=f["t0"], fonte="frenata forte di Daniele", perche=f"decel {f['dec_picco']} m/s2 da {f['v0']} km/h",
                                  asmile=sorted({d["azione"] for d in dd}), regole=sorted({d["regola"] for d in dd})))
    emerg.sort(key=lambda e: e["t"])
    # frenate di Asmile inutili: eseguite senza che il maestro veda motivo nei 2 s (se il maestro c'e') e senza Daniele che frena
    inutili = []
    for f in fren_asm:
        cc = [c for c in conf if f["t0"] - 2 <= c["t"] <= f["t1"] + 1]
        if not cc or not f["eseguita"]:
            continue
        mot_m = [c for c in cc if c["maestro"] != "niente"]
        dan = [g for g in fren_dan if f["t0"] - 2 <= g["t0"] <= f["t1"] + 2]
        if not mot_m and not dan:
            inutili.append(dict(f, maestro="niente nel corridoio vero"))
    # correzioni di sterzo a destra inutili: corse dx fatte (>= 2 gradi) senza oggetti del maestro a sinistra/centro nel corridoio a 1-8 m
    dx_inutili = []
    for c in corse:
        if c["lato"] != "dx" or abs(c["gradi_fatti"]) < 2 or c["regola"] == "S8":   # S8 = muro di lato: il muro e' sfondo, non oggetto SAM 3
            continue
        cc = [r for r in M if abs(r["t_ms"] / 1000.0 - c["t0"]) <= 1.0]
        if not cc:
            continue
        motivo_vero = any(o.get("d") and 0.5 <= o["d"] <= 8 and o.get("xr1") is not None and o["xr1"] > -HW - 0.3 and o["xr0"] < 0.0
                          for r in cc for o in r["oggetti"] if o["c"] not in ("segnaletica", "stop_linea", "cartello", "semaforo"))
        if not motivo_vero:
            dx_inutili.append(c)
    lim_tutto = dict(righe=len(R["lim"]), av_vivo_true=sum(1 for x in R["lim"] if x[8]), av_seq=sorted({x[9] for x in R["lim"]}),
                     av_t_mono=sorted({x[10] for x in R["lim"]}), vince=dict(__import__("collections").Counter(x[2] for x in R["lim"])),
                     angolo_max=max(x[1] for x in R["lim"]), seq_asmile=[R["fre"][0].get("seq"), R["fre"][-1].get("seq")] if R["fre"] else None)
    A = dict(sessioni=list(SESS), tratti_moto=TR, limiter_morto_s=LIMITER_MORTO, limiter=lim_tutto, latenze=LAT, carico=CAR, on_check=ONC,
             frenate_asmile=fren_asm, interventi_freno_daniele=fren_dan, interventi_sterzo_daniele=ste_dan, corse_sterzo=corse,
             zero_sterzo=zero, salti_zero_sterzo=salti, stop=stop, fermate=fermate, l1_senza_stop_maestro=l1_falsi, emergenze_mancate=emerg,
             frenate_inutili=inutili, sterzo_dx_inutili=dx_inutili, maestro_vs_asmile=conf, sterzo_ombra=ste_ombra,
             crash=None)
    json.dump(A, open(os.path.join(B, "analisi.json"), "w"), ensure_ascii=False, indent=0, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    n_es = sum(f["eseguita"] for f in fren_asm)
    print(f"frenate Asmile richieste {len(fren_asm)} (eseguite {n_es}, ricevute dal limiter {sum(f['ricevuta'] for f in fren_asm)})")
    print("limiter: righe", lim_tutto["righe"], "av_vivo", lim_tutto["av_vivo_true"], "vince", lim_tutto["vince"], "angolo max", lim_tutto["angolo_max"])
    print(f"corse sterzo {len(corse)}: vere {sum(c['vera'] for c in corse)}; giudizi", dict(__import__('collections').Counter(c['giudizio'] for c in corse if c['vera'])))
    print(f"interventi Daniele: freno {len(fren_dan)}, sterzo {len(ste_dan)} su {len(corse)} corse")
    print(f"stop maestro {len(stop)}: visti {sum(s['vista'] for s in stop)}; L1 senza stop del maestro {len(l1_falsi)}")
    print(f"fermate di Daniele {len(fermate)}: con stop del maestro {sum(f['maestro_stop'] for f in fermate)}, L1 di Asmile {sum(f['asmile_l1'] for f in fermate)}, "
          f"stop del maestro e L1 {sum(f['maestro_stop'] and f['asmile_l1'] for f in fermate)}")
    print(f"emergenze mancate {len(emerg)}; frenate inutili {len(inutili)}; corse dx inutili {len(dx_inutili)}")
    print("salti zero sterzo:", salti)
    print(f"sterzo in ombra: {len(ste_ombra)} episodi; Daniele stesso verso {sum(e['daniele'] == 'stesso verso' for e in ste_ombra)}, "
          f"al contrario {sum(e['daniele'] == 'al contrario' for e in ste_ombra)}")
    rr = {}
    for f in fren_asm:
        rr[f["regola"]] = rr.get(f["regola"], 0) + 1
    print("frenate in movimento per regola:", rr)
    return A


def scrivi_md(A):
    fa = A["frenate_asmile"]; fd = A["interventi_freno_daniele"]; co = A["corse_sterzo"]; LM = A["limiter"]; LAT = A["latenze"]
    CAR = A["carico"] or {}; ONC = A["on_check"] or {}
    vere = [c for c in co if c["vera"]]; nonp = [c for c in co if not c["vera"]]
    giu = {}
    for c in vere:
        giu[c["giudizio"]] = giu.get(c["giudizio"], 0) + 1
    cause = {}
    for c in vere:
        if c["giudizio"] != "giusto" and not c["giudizio"].startswith("non misurabile"):
            cause[c["causa"]] = cause.get(c["causa"], 0) + 1
    opp = [c for c in vere if c["daniele"] and c["daniele"].startswith("si_oppone")]
    rr = {}
    for f in fa:
        rr[f["regola"]] = rr.get(f["regola"], 0) + 1
    con_dan = [f for f in fa if f["daniele"]]
    fq = lambda q: "-" if not q else f"{q['p50']:.0f} ms (p95 {q['p95']:.0f}, max {q['max']:.0f})"
    P = A.get("perse") or []; SDT = A.get("sterzo_dettaglio") or []; EM = A.get("emergenze_mancate") or []; FDB = A.get("frenate_daniele_basse") or fd
    cnt = lambda it: ", ".join(f"{k} {v}" for k, v in sorted(__import__("collections").Counter(it).items(), key=lambda x: -x[1])) or "nessuno"
    cv = os.path.join(LOGS, "_maestro_giro_1612b", "corse_verita.csv")
    CV = [r for r in csv.DictReader(l for l in open(cv) if not l.startswith("#"))] if os.path.exists(cv) else []
    L = ["# Giro del 16/12 15:25 (Asmile v1.2.8 su #001): i numeri del giro", "",
         "Generato da `training/virtuale/confronto_giro_1612b.py md` (passi tratti, analisi, perse, corse; dati locali in asmile-loggers/_maestro_giro_1612b/, mai su git). "
         "Solo numeri dai registri e dai sensori: il giudizio a occhio del maestro (giudizi_maestro.json, dubbi) per questo giro **non c'e' ancora**. "
         "Niente segmentazione SAM 3 su questa sessione.",
         "Video completo: http://localhost:8765/casi/session_20261216_152540/rivedi.html - episodi: .../episodi.html", "",
         f"Sessione session_20261216_152540, registri giro_20261216_1525_registri. Zero sterzo {CENTRO} (riga sterzo_calib del registro, epoca 14/12 15:37). "
         f"Tratti in moto: " + ", ".join(f"{ora(x[0])}-{ora(x[1])}" for x in A["tratti_moto"]) + ".",
         "Saltato: latenze del limiter (speedlimiter_*.jsonl non scaricato per questo giro), caso del muro (solo 1612a), rigioco v1.2.8 sul Mac (non fatto), giudizi a occhio.", "",
         "## In breve", "",
         f"- **Freno**: {len(fa)} frenate chieste da Asmile in moto ({', '.join(f'{k} {v}' for k, v in sorted(rr.items(), key=lambda x: -x[1]))}); "
         f"ricevute dal limiter {sum(f['ricevuta'] for f in fa)}; servo >= 35 gradi in {sum(f['eseguita'] for f in fa)}. "
         f"Limiter: {LM['righe']} cicli, richiesta viva in {LM['av_vivo_true']}, chi comanda: {LM['vince']}, angolo max {LM['angolo_max']:.0f} gradi.",
         f"- **Tue frenate** (oltre il freno di Asmile, ruota e IMU d'accordo): {len(FDB)}: " + "; ".join(f"{ora(f['t0'])} {f['v0']}->{f['v1']} km/h ({f.get('dec', f.get('dec_picco'))} m/s2)" for f in FDB) + ".",
         f"- **Muri/persone nel corridoio vero** (passo perse): {len(P)}: {cnt(p['esito'] for p in P)}; comparto delle non prese: {cnt(p['comparto'] for p in P if p['esito'] != 'presa')}.",
         f"- **Emergenze mancate** (frenata forte tua senza emergenza di Asmile): {len(EM)}: " + "; ".join(f"{ora(e['t'])} {e['perche']} (Asmile {', '.join(e['asmile'])})" for e in EM) + ".",
         f"- **Sterzo**: {len(co)} corse in moto ({len(vere)} col motore mosso). Ottenuto contro chiesto: {cnt(d['giudizio'] for d in SDT)}. "
         f"Lato contro dove sei passato (script, deriva 0,2): {cnt(c['giudizio'] for c in vere)}. Tuoi interventi visti: {len(A['interventi_sterzo_daniele'])}.",
         (f"- **Tabella di verita' del lato** (corse_verita.csv, tutte le {len(CV)} corse del registro, deriva del giroscopio misurata da fermo): "
          + "; ".join(f"{g} {sum(r['giudizio'] == g for r in CV)} (n " + ", ".join(r['n'] for r in CV if r['giudizio'] == g) + ")" for g in ("lato coerente", "contrario", "dubbio")) + ".")
         if CV else "- Tabella di verita' del lato: lancia il passo `corse`.",
         "- **Attenzione deriva giroscopio**: da fermo il giroscopio legge circa +1,9 gradi/s (anche nel giro delle 10:29), lo script ne toglie 0,2. "
         "Il percorso vero tende quindi a piegare a sinistra di ~0,1 m a 4,5 m: i giudizi 'lato' dello script (pagine) vanno letti con questo margine; corse_verita.csv li da' con entrambe.",
         (f"- Carico del Pi nel giro: load max {A['carico_giro']['load1_max']} (mediana {A['carico_giro']['load1_med']}), temperatura max {A['carico_giro']['temp_max']} gradi, "
          f"frequenza min {A['carico_giro']['mhz_min']} MHz.") if A.get("carico_giro") else "- Carico del Pi: non trovato.",
         f"- On-check ({ONC.get('quando')}): ok={ONC.get('ok')}, promossa a buona={ONC.get('promossa_a_buona')}.",
         f"- Ritardo lato Asmile (in moto, {LAT['n_campioni']} campioni): foto->decisione {fq(LAT['foto_a_decisione_ms'])}, catena di bordo {fq(LAT['catena_ms'])}.", "",
         "## Muri e persone nel corridoio vero", "", "| ora | cosa | d inizio -> min | km/h | decel richiesta | esito | regole freno | angolo | decel misurata | causa | tu freni |",
         "|---|---|---|---|---|---|---|---|---|---|---|"] + [
         f"| {p['ora']} | {p['classe']} | {p['d_inizio']} -> {p['d_min']} | {p['v_kmh']} | {p['a_req_max']} | {p['esito']} | {', '.join(p['regole_freno'])} | {p['angolo_max']} | "
         f"{p['dec_misurata']} | {p['causa'][:90]} | {'si' if p['daniele_frena'] else 'no'} |" for p in P] + ["",
         "## Frenate chieste da Asmile in moto", "",
         "| ora | s | regola | motivo | Asmile km/h | seq Asmile | doveva fare il freno | limiter legge | freno fatto | tu | km/h 2 s dopo |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in fa:
        tu = "; ".join(f"{ora(g['t0'])} {g['v0']}->{g['v1']} km/h ({g['dec']} m/s2)" for g in f["daniele"]) or "-"
        L.append(f"| {ora(f['t0'])} | {f['durata']} | {f['regola']} | {f['motivo'][:70]} | {f['v_asmile']} | {f['seq_asmile'][0]}-{f['seq_asmile'][1]} | "
                 f"{f['doveva']} | {'viva' if f['ricevuta'] else 'scaduta, seq ' + ','.join(f['seq_limiter'])} | {f['angolo_max']:.0f} gradi ({', '.join(f['vince_limiter'])}) | {tu} | {f['v_dopo_2s']} |")
    L += ["", "## Tue frenate (decelerazione che il freno non spiega, ruota e IMU d'accordo)", "",
          "| ora | s | km/h | decel picco | angolo freno | Asmile in quel momento |", "|---|---|---|---|---|---|"]
    for f in fd:
        L.append(f"| {ora(f['t0'])} | {f['durata']} | {f['v0']} -> {f['v1']} | {f['dec_picco']} | {f['angolo_asmile']} | "
                 f"{f['asmile']['azione']} [{f['asmile']['regola']}] {f['asmile']['motivo'][:70]} |")
    L += ["", "## Corse di sterzo (tutte; 'vera' = il motore ha spinto e l'encoder si e' mosso)", "",
          f"Manubrio in gradi dal dritto (zero {CENTRO}, + = destra). Giroscopio: gz medio nella corsa e 2 s dopo (negativo = destra). "
          "Scarto vero: di quanto sei passato a destra (+) del corridoio di Asmile fra 1,5 e 4,5 m.", "",
          "| ora | lato | regola | perche' | km/h | vera | chiesti | VESC fatti | esito | A max | manubrio prima->fine->2 s | gira | scarto vero m | giudizio | tu | causa |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in co:
        L.append(f"| {ora(c['t0'])} | {c['lato']} | {c['regola']} | {c['perche'][:60]} | {c['v_kmh']} | {'si' if c['vera'] else 'no'} | {c['gradi_chiesti']} | "
                 f"{c['gradi_fatti_vesc']} | {c['esito']} | {c['i_mot_max']} | {c['manubrio_prima']:+.1f} -> {c['manubrio_fine']:+.1f} -> {c['manubrio_2s']:+.1f} | "
                 f"{c['girava']} ({c['gz']:+.0f}) | {c['scarto_vero_m'] if c['scarto_vero_m'] is not None else '-'} | {c['giudizio']} | "
                 f"{(c['daniele'] or '-').split(' (')[0]} | {c['causa']} |")
    L += ["", "## Ritardo per frenata (lato Asmile)", "", "| ora | regola | seq | foto->decisione ms | catena ms | letta dal limiter |", "|---|---|---|---|---|---|"]
    for p in LAT["per_frenata"]:
        L.append(f"| {ora(p['t0'])} | {p['regola']} | {p['seq']} | {p['foto_a_decisione_ms']} | {p['catena_ms']} | {'si' if p['letta'] else 'no (scartata)'} |")
    open(OUT_MD, "w").write("\n".join(L) + "\n")


# ------------------------------------------------------------------------------------------------ passo 3: video + dati per fotogramma + pagina
COL_AZ = {"niente": (0, 170, 0), "allerta": (0, 220, 255), "sterzo_correzione": (255, 200, 0), "rallenta": (0, 200, 255),
          "frena_dolce": (0, 130, 255), "stop_linea": (0, 130, 255), "emergenza": (0, 0, 255)}
COL_GR = {"persona": (60, 60, 255), "bici": (230, 60, 200), "veicolo": (255, 140, 30), "animale": (60, 200, 120), "stop_cartello": (255, 255, 255),
          "stop_linea": (255, 255, 255), "ostacolo": (0, 200, 255), "muro": (150, 150, 150), "vetro": (255, 255, 0), "gradino": (0, 120, 200),
          "segnaletica": (0, 255, 255), "semaforo": (0, 255, 0), "cartello": (200, 200, 200)}


def carica_loop():
    out = []
    for s, S in SESS.items():
        for r in csv.DictReader(open(os.path.join(RG, f"sterzo_asmile_loop_20261216_{S['reg']}.csv"))):
            try:
                out.append((int(r["t_ms"]) / 1000.0, float(r["i_motor"] or 0)))
            except ValueError:
                continue
    out.sort()
    return np.array(out)


def rendi_pezzo(p, D, R, A, ogg_m, solo_dati=False):
    import cv2
    sys.path[:0] = [os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "training", "virtuale")]
    from stereo_common import Calib
    from asmile.ingresso import Ingresso, CROP
    import resa_seg_v3 as RS
    tR = tms(fcsv(p, "right"))
    nome = p["nome"]; mp4 = os.path.join(CASI_DIR, f"video_{nome}.mp4")
    # ---- dati per fotogramma
    tD = [d["t_ms"] / 1000.0 for d in R["dec"]]; tF = [d["t_ms"] / 1000.0 for d in R["fre"]]; tS = [d["t_ms"] / 1000.0 for d in R["ste"]]
    Lt = np.array([x[0] for x in R["lim"]]); La = np.array([x[1] for x in R["lim"]]); Lv = [x[2] for x in R["lim"]]
    LP = carica_loop()
    stringhe, idx = [], {}

    def S_(x):
        x = x or ""
        if x not in idx:
            idx[x] = len(stringhe); stringhe.append(x)
        return idx[x]
    corse = A["corse_sterzo"]; fd = A.get("frenate_daniele_basse") or A["interventi_freno_daniele"]; sd_ = A["interventi_sterzo_daniele"]
    mt = [r["t_ms"] / 1000.0 for r in ogg_m]
    F = {k: [] for k in ("t", "v", "dec", "az", "reg", "mot", "fl", "av", "ang", "vince", "sl", "sg", "sreg", "deg", "corsa", "imot", "dan", "m_az", "m_perche", "m_eta")}
    for i, tm in enumerate(tR):
        ti = tm / 1000.0
        j = bisect.bisect_right(tD, ti) - 1; d = R["dec"][j] if j >= 0 and ti - tD[j] < 1 else None
        j = bisect.bisect_right(tF, ti) - 1; fq = R["fre"][j] if j >= 0 and ti - tF[j] < 1 else None
        j = bisect.bisect_right(tS, ti) - 1; sq = R["ste"][j] if j >= 0 and ti - tS[j] < 1 else None
        morto = LIMITER_MORTO[0] <= ti <= LIMITER_MORTO[1]
        k = int(np.searchsorted(Lt, ti)); k = min(max(k, 0), len(Lt) - 1); ok_l = (abs(Lt[k] - ti) < 0.5) and not morto
        c = next((c for c in corse if c["t0"] <= ti <= max(c["t1"], c["t0"] + 0.1)), None)
        q = int(np.searchsorted(LP[:, 0], ti)) if len(LP) else 0; q = min(q, len(LP) - 1)
        dan = []
        if any(f["t0"] <= ti <= f["t1"] for f in fd):
            dan.append("FRENA DANIELE")
        cs = next((c_ for c_ in sd_ if c_["t0"] <= ti <= c_["t1"] + 1.0), None)
        if cs:
            dan.append("STERZO DANIELE: " + cs["daniele"].split(" (")[0])
        jm = bisect.bisect_right(mt, ti) - 1
        if jm >= 0 and ti - mt[jm] <= 1.6:
            az_m, o_m, perche_m = maestro_decide(ogg_m[jm]); eta = round(ti - mt[jm], 1)
        else:
            az_m, perche_m, eta = "", "", -1
        F["t"].append(tm); F["v"].append(round(float(np.interp(ti, D["t"], D["v"])) * 3.6, 1)); F["dec"].append(round(float(np.interp(ti, D["t"], D["dec"])), 2))
        F["az"].append(S_(d["azione"] if d else "")); F["reg"].append(S_(d["regola"] if d else "")); F["mot"].append(S_((d["motivo"] if d else "")[:140]))
        F["fl"].append(S_((fq or {}).get("livello") or "")); F["av"].append((fq or {}).get("a_voluta") or 0)
        ok_l = abs(Lt[k] - ti) < 0.5
        F["ang"].append(round(float(La[k]), 1) if ok_l else 0); F["vince"].append(S_((Lv[k] if ok_l else "") + (" | freno di Asmile SORDO" if morto else "")))
        F["sl"].append(S_((sq or {}).get("lato") or "")); F["sg"].append((sq or {}).get("gradi") or 0); F["sreg"].append(S_((sq or {}).get("regola") or ""))
        F["deg"].append(round(float(np.interp(ti, D["t"], D["deg"])), 1))
        F["corsa"].append(S_(f"{c['lato']} {c['regola']} -> {c['esito']} ({c['motivo'][:40]}) {'VERA' if c['vera'] else 'non partita'}" if c else ""))
        F["imot"].append(round(float(LP[q, 1]), 1) if len(LP) and abs(LP[q, 0] - ti) < 0.15 else 0)
        F["dan"].append(S_(" | ".join(dan))); F["m_az"].append(S_(az_m)); F["m_perche"].append(S_(perche_m)); F["m_eta"].append(eta)
    json.dump(dict(pezzo=nome, n=len(tR), fps=15, ora0=ora(tR[0] / 1000.0), t0_s=tR[0] / 1000.0, stringhe=stringhe, **F),
              open(os.path.join(CASI_DIR, f"dati_{nome}.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    if solo_dati or (os.path.exists(mp4) and os.path.getsize(mp4) > 1000):
        return
    # ---- video (giro 18:13, come le 14:26: niente segmentazione): niente s4m ne' maestro. Sinistra = camera di Asmile
    # rettificata (ritaglio d'ingresso di bordo) con gli oggetti TENUTI da Asmile (registro di bordo); destra = cruscotto: velocita',
    # freno, decisione di Asmile v1.2.3, sterzo in ombra, Daniele, e la decisione della v1.2.4 rigiocata negli stessi istanti.
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); RR = cal.rectify()
    K = RR["P1"][:3, :3].astype(float)
    mont = json.load(open(os.path.join(ASM, "config", "montaggio_camera_001.json"))); HC = mont["altezza_m"]; PITCH = math.radians(mont["pitch_deg"])
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    PW, PH = 640, 400; sx, sy = PW / cw, (ch * PW / cw) / ch; oy = (PH - int(ch * PW / cw)) // 2

    def proj(X, Z, Y=0.0):
        zc = Z * math.cos(PITCH) + (HC - Y) * math.sin(PITCH); yc = (HC - Y) * math.cos(PITCH) - Z * math.sin(PITCH)
        if zc < 0.1:
            return None
        u, v = K[0, 0] * X / zc + K[0, 2], K[1, 1] * yc / zc + K[1, 2]
        return (u - x0) * sx, (v - y0) * sy + oy
    R4 = []
    f4 = os.path.join(B, "rigioco_asmile-v1.2.8.json")
    if os.path.exists(f4):
        R4 = json.load(open(f4))["serie"]
    t4 = [x["t"] for x in R4]
    so = A.get("sterzo_ombra", [])
    pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", os.path.join(p["dir"], "video_right.h264"),
                           "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    vw = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{2 * PW}x{PH}",
                           "-r", "15", "-i", "-", "-c:v", "libx264", "-crf", "24", "-preset", "veryfast", "-g", "15", "-pix_fmt", "yuv420p",
                           "-movflags", "+faststart", mp4 + ".tmp.mp4"], stdin=subprocess.PIPE)
    txt = lambda img, s_, p_, sc=0.5, c=(255, 255, 255): (cv2.putText(img, s_, p_, cv2.FONT_HERSHEY_SIMPLEX, sc, (0, 0, 0), 3, cv2.LINE_AA),
                                                          cv2.putText(img, s_, p_, cv2.FONT_HERSHEY_SIMPLEX, sc, c, 1, cv2.LINE_AA))
    for i, tm in enumerate(tR):
        b_ = pr.stdout.read(1024000)
        if len(b_) < 1024000:
            break
        g = np.frombuffer(b_, np.uint8).reshape(800, 1280); ti = tm / 1000.0
        rect = cv2.remap(g, RR["m1x"], RR["m1y"], cv2.INTER_LINEAR); hh_ = int(ch * PW / cw)
        left = np.zeros((PH, PW, 3), np.uint8)
        left[oy:oy + hh_] = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (PW, hh_), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        j = bisect.bisect_right(tD, ti) - 1; d = R["dec"][j] if j >= 0 and ti - tD[j] < 1 else None
        if d:
            for o in d.get("oggetti", []):
                if not o.get("tenuto") or o["d"] > 20:
                    continue
                a_, b2, tp = proj(o["xr0"], o["d"] + MUSO), proj(o["xr1"], o["d"] + MUSO), proj(o["xr0"], o["d"] + MUSO, 1.5)
                if not (a_ and b2 and tp):
                    continue
                dentro = o["xr1"] > -HW and o["xr0"] < HW; col = (0, 0, 255) if dentro else (255, 255, 255)
                x1_, x2_ = int(min(a_[0], b2[0])) - 3, int(max(a_[0], b2[0])) + 3
                cv2.rectangle(left, (x1_, int(tp[1])), (x2_, int(a_[1])), col, 2 if dentro else 1)
                txt(left, f"{o['classe'][:12]} {o['d']:.1f}", (x1_, max(int(tp[1]) - 4, 12)), 0.42, col)
            az = d["azione"]; cv2.rectangle(left, (0, 0), (PW, 6), COL_AZ.get(az, (200, 200, 200)), -1)
            txt(left, f"ASMILE v1.2.8: {az} [{d['regola']}]", (8, 24), 0.55, COL_AZ.get(az, (255, 255, 255)))
        txt(left, f"f {i}  {ora(ti)}.{int((ti % 1) * 10)}  camera di Asmile", (8, PH - 10), 0.45)
        right = np.full((PH, PW, 3), 24, np.uint8)
        k = int(np.searchsorted(Lt, ti)); k = min(max(k, 0), len(Lt) - 1); ang = float(La[k]) if abs(Lt[k] - ti) < 0.5 else 0.0
        jf = bisect.bisect_right(tF, ti) - 1; fq_ = R["fre"][jf] if jf >= 0 and ti - tF[jf] < 1 else None
        v_ = float(np.interp(ti, D["t"], D["v"])) * 3.6
        y = 30
        for s_, c in ((f"{ora(ti)}   bici {v_:4.1f} km/h   manubrio {float(np.interp(ti, D['t'], D['deg'])):+.1f} gradi", (255, 255, 255)),
                      ("servo freno: " + f"{ang:.0f} gradi" + ("  FRENA" if ang >= 35 else "") + f"  (comanda: {Lv[k] if abs(Lt[k] - ti) < 0.5 else '-'})"
                       + (f"  | Asmile chiede {fq_['livello']} {fq_.get('a_voluta') or 0:.2f} m/s2" if fq_ and fq_.get('livello') else ""),
                       (80, 80, 255) if ang >= 35 else (200, 200, 200)),
                      ("v1.2.8: " + ((d["azione"] + " [" + d["regola"] + "]") if d else "-"), COL_AZ.get(d["azione"] if d else "", (200, 200, 200))),
                      ("   " + ((d["motivo"] if d else "")[:62]), (170, 170, 170))):
            txt(right, s_, (10, y), 0.5, c); y += 26
        q = bisect.bisect_right(t4, ti) - 1
        if q >= 0 and ti - t4[q] < 1:
            x = R4[q]
            txt(right, f"rigioco v1.2.8: {x['az']} [{x['reg']}]", (10, y), 0.5, COL_AZ.get(x["az"], (200, 200, 200))); y += 26
            txt(right, "   " + x["mot"][:62], (10, y), 0.5, (170, 170, 170)); y += 26
        e = next((e for e in A["corse_sterzo"] if e["t0"] - 0.1 <= ti <= e["t1"] + 0.5), None)
        if e:
            txt(right, f"STERZO {e['lato']} {e['gradi_chiesti']:.1f} gradi [{e['regola']}] -> {e['esito']} {e['i_mot_max']:.0f} A" + ("" if e["vera"] else " (non partita)"),
                (10, y), 0.5, (255, 200, 0)); y += 26
            txt(right, f"   {e['giudizio'][:60]}", (10, y), 0.5, (255, 200, 0)); y += 26
        if any(f["t0"] <= ti <= f["t1"] for f in fd):
            txt(right, "FRENI TU (decel oltre il freno di Asmile)", (10, y), 0.6, (60, 60, 255)); y += 26
        vw.stdin.write(np.hstack([left, right]).tobytes())
    vw.stdin.close(); vw.wait(); pr.kill()
    os.replace(mp4 + ".tmp.mp4", mp4)


def casi_da_analisi(A):
    casi = []
    O_FRENO = ["si', ho frenato io: Asmile doveva frenare (persona/veicolo/ostacolo)", "si', ho frenato io: stop / incrocio",
               "si': Asmile frenava ma troppo poco o tardi", "si', ma rallentavo io (curva, arrivo): Asmile non c'entra",
               "no, non ho frenato (lettura sbagliata)", "frenata di prova"]
    O_STERZO = ["mi sono opposto: correzione sbagliata (non serviva)", "mi sono opposto: lato giusto ma troppa o troppo presto",
                "ho riportato io il manubrio dopo la correzione", "stavo gia' sterzando io (curva, manovra)",
                "non mi sono opposto: sterzo duro/bloccato da solo", "correzione giusta"]
    O_STOP = ["stop vero: Asmile doveva fermarsi e non l'ha fatto", "stop vero e Asmile si e' fermato bene", "non era uno stop (maestro sbaglia)"]
    O_EMERG = ["serviva l'emergenza", "bastava una frenata dolce", "nessun pericolo: niente da fare"]
    O_FA = ["frenata giusta", "frenata inutile (niente davanti)", "giusta ma troppo forte", "giusta ma troppo debole / tardi", "doveva sterzare, non frenare"]
    O_DX = ["correzione a destra inutile", "correzione giusta", "doveva andare a sinistra"]
    for n, f in enumerate(A["interventi_freno_daniele"]):
        casi.append(dict(n=1000 + n, tipo="freno_daniele", t=f["t0"], durata=f["durata"], titolo=f"Daniele frena? {f['v0']}->{f['v1']} km/h, decel {f['dec_picco']}",
                         asmile=f"{f['asmile']['azione']} [{f['asmile']['regola']}] freno {f['asmile']['freno'] or 'no'} angolo {f['angolo_asmile']}" +
                         (" (FRENO SORDO: richiesta non ricevuta)" if f["limiter_morto"] else ""), opzioni=O_FRENO))
    for n, c in enumerate(A["interventi_sterzo_daniele"]):
        casi.append(dict(n=2000 + n, tipo="sterzo_daniele", t=c["t0"], durata=round(c["t1"] - c["t0"], 2),
                         titolo=f"sterzo {c['lato']} {c['regola']} {c['gradi_chiesti']} gradi: {c['daniele']}",
                         asmile=f"fatti {c['gradi_fatti']} gradi, dopo 2 s {c['dopo_2s']}, {c['esito']} {c['i_mot_max']} A; {c['asmile']['motivo'][:80]}", opzioni=O_STERZO))
    for n, s_ in enumerate(A["stop"]):
        casi.append(dict(n=3000 + n, tipo="stop", t=s_["t0"], durata=round(s_["t1"] - s_["t0"], 2),
                         titolo=f"STOP del maestro ({', '.join(s_['cosa'])}, {s_['d_min']} m): " + ("visto da Asmile" if s_["vista"] else "NON visto da Asmile"),
                         asmile=f"L1 {s_['asmile_l1']} volte, frenata eseguita {s_['asmile_frenata_eseguita']}, v min {s_['v_min_kmh']} km/h, Daniele frena {s_['daniele_frena']}",
                         opzioni=O_STOP))
    O_FERM = ["STOP (linea o cartello): Asmile doveva fermarsi", "incrocio/precedenza senza stop", "persona o veicolo davanti",
              "mi sono fermato io per altro (arrivo, manovra, prova)"]
    for n, f in enumerate(A.get("fermate", [])):
        casi.append(dict(n=7000 + n, tipo="fermata", t=f["t"] - 5, durata=6.0,
                         titolo=f"FERMATA di Daniele: maestro {'STOP ' + ', '.join(f['stop_cosa']) if f['maestro_stop'] else 'nessuno stop'}" +
                         (f" ({f['stop_d']} m)" if f["stop_d"] else ""),
                         asmile=f"Asmile L1 {f['asmile_l1']}, frenate {', '.join(f['asmile_regole']) or 'nessuna'}, eseguita {f['asmile_eseguita']}" +
                         (", FRENO SORDO" if f["limiter_morto"] else "") + (f"; maestro: {'; '.join(f['maestro_mobili'])[:80]}" if f["maestro_mobili"] else ""),
                         opzioni=O_FERM))
    for n, e in enumerate(A["emergenze_mancate"]):
        casi.append(dict(n=4000 + n, tipo="emergenza_mancata", t=e["t"], durata=1.0, titolo=f"emergenza mancata? ({e['fonte']}: {e['perche']})",
                         asmile=f"Asmile: {', '.join(e['asmile'])} [{', '.join(e['regole'])}]", opzioni=O_EMERG))
    for n, f in enumerate(A["frenate_asmile"]):
        if not (f["eseguita"] or f["limiter_morto"]):
            continue
        casi.append(dict(n=5000 + n, tipo="frenata_asmile", t=f["t0"], durata=f["durata"],
                         titolo=f"frenata di Asmile [{f['regola']}] " + ("NON RICEVUTA dal limiter" if f["limiter_morto"] else f"eseguita, angolo {f['angolo_max']}"),
                         asmile=f"{f['motivo']} - a voluta {f['a_voluta_max']}, da {f['v0']} km/h, decel {f['dec_max']}", opzioni=O_FA))
    for n, c in enumerate(A["sterzo_dx_inutili"]):
        casi.append(dict(n=6000 + n, tipo="sterzo_dx", t=c["t0"], durata=round(c["t1"] - c["t0"], 2),
                         titolo=f"correzione a DESTRA {c['regola']} {c['gradi_fatti']} gradi: il maestro non vede niente a sinistra",
                         asmile=c["asmile"]["motivo"][:100], opzioni=O_DX))
    casi.sort(key=lambda c: c["t"])
    return casi


def passo_pagina():
    D = sensori(); R = registri()
    A = json.load(open(os.path.join(B, "analisi.json")))
    os.makedirs(CASI_DIR, exist_ok=True)
    solo = "--solo-dati" in sys.argv
    casi = casi_da_analisi(A); P = []
    for p in pezzi():
        f = os.path.join(B, f"maestro_{p['nome']}.jsonl")
        ogg_m = [json.loads(l) for l in open(f)] if os.path.exists(f) else []
        tR = tms(fcsv(p, "right"))
        filtro = os.environ.get("PEZZI")
        rendi_pezzo(p, D, R, A, ogg_m, solo_dati=solo or bool(filtro and p["nome"] not in filtro.split(",")))
        P.append(dict(nome=p["nome"], ora0=ora(tR[0] / 1000.0), ora1=ora(tR[-1] / 1000.0), t0=tR[0] / 1000.0, t1=tR[-1] / 1000.0, n=len(tR)))
        for c in casi:
            if tR[0] / 1000.0 - 0.5 <= c["t"] <= tR[-1] / 1000.0 + 0.5:
                c["pezzo"] = p["nome"]; c["frame"] = int(np.searchsorted(np.array(tR) / 1000.0, c["t"])); c["ora"] = ora(c["t"])
    casi = [c for c in casi if "pezzo" in c]
    json.dump(casi, open(os.path.join(CASI_DIR, "casi.json"), "w"), ensure_ascii=False, indent=0)
    json.dump(P, open(os.path.join(CASI_DIR, "pezzi.json"), "w"), ensure_ascii=False)
    src = os.path.join(ASM, "training", "virtuale", "confronto_giro_1112.html")
    h = open(src).read().replace("<title>Primo giro comandato</title>", "<title>Giro 16/12 15:25</title>").replace(
        "Primo giro comandato 11/12: maestro, Asmile e Daniele",
        "Giro 16/12 15:25 (Asmile v1.2.8): Asmile e Daniele</h1><a href='episodi.html' style='color:#ffb000'>&rarr; episodi</a><h1 style='display:none'>")
    open(os.path.join(CASI_DIR, "index.html"), "w").write(h)
    print("pagina:", len(casi), "casi,", len(P), "pezzi ->", CASI_DIR)


def ora(ts):
    """s del CLOCK_MONOTONIC -> ora vera (registro 14/12: t_wall - t_mono = 1797430824.335)"""
    import datetime
    return datetime.datetime.fromtimestamp(1797430824.335 + ts).strftime("%H:%M:%S")



# ------------------------------------------------------------------------------------------------ 18:13: frenate PERSE, freno, sterzo D027, muro
MURI = {"muri", "edifici", "porta", "vetrina", "facciata a vetri", "arco", "cancello", "ringhiera", "porta a vetri", "barriera", "alberi"}
FISSI = {"fioriera", "paletto", "palo", "bidone", "panchina", "ostacolo (non auto: forma)", "griglia"}
PERSONE = {"persona", "bici", "passeggino", "carrozzina (non auto: forma)", "persona (non auto: forma)", "bici (non auto: forma)", "animale"}
VEICOLI = {"veicolo", "auto"}
FRENI_AZ = ("frena_dolce", "emergenza", "stop_linea")
CAUSA_FILTRO = {"F1": "filtri (F1: basso, non ostacolo)", "F2": "filtri (F2: vetro piccolo)", "F3": "filtri (F3: troppo stretto per la distanza)",
                "F4": "filtri (F4: occlusione impossibile)", "F5": "filtri (F5: falso vicino)", "F6": "filtri (F6: guaina/manubrio)",
                "F7": "filtri (F7: muretto)", "F8": "filtri (F8: persona a terra)", "F10": "tracce (F10: traccia non matura)",
                "F11": "filtri (F11: viaggia con la camera)"}


def gruppo(c):
    return "muro" if c in MURI else "persona" if c in PERSONE else "veicolo" if c in VEICOLI else "fisso" if c in FISSI else None


def arco_asmile(KC, i, zz):
    """x del corridoio di Asmile (arco con la curvatura dell'encoder in i) alle profondita' zz"""
    k = float(KC["k"][i]); ds = KC["ds"]
    n = int((max(zz) + 2) / ds) + 2; ss = (np.arange(n) + 0.5) * ds
    psi = np.cumsum(k * np.exp(-ss / KC["L"])) * ds
    za = np.cumsum(np.cos(psi)) * ds; xa = np.cumsum(np.sin(psi)) * ds
    return np.interp(zz, za, xa)


def frenate_perse(D, R, TR, KC, A):
    """momenti in moto (ruota >= 0,8 m/s) in cui un MURO o una PERSONA (anche bici/animale) visto dalla camera di Asmile (anche scartato dai
    filtri) sta nel corridoio VERO (dove sei andato davvero, ruota + giroscopio, largo 1,30 m) entro lo spazio per fermarsi (decel per
    fermarsi 0,5 m prima, con 0,3 s di ritardo, >= 0,68 m/s2) per almeno 3 decisioni di fila (0,5 s), oppure tu freni (decel in piu' del freno
    di Asmile). Per ognuno: Asmile ha chiesto il freno? in tempo? abbastanza? Se no, il comparto che ha tenuto fuori l'oggetto."""
    t = D["t"]; dec = R["dec"]
    tF = [d["t_ms"] / 1000.0 for d in R["fre"]]
    righe = []
    for d in dec:
        ti = d["t_ms"] / 1000.0
        if not in_moto(ti, TR):
            continue
        i = min(int(np.searchsorted(t, ti)), len(t) - 1); v = float(D["v"][i])
        if v < 0.8:
            continue
        zv, xv = percorso_vero(D, ti, zmax=16.0)
        perc = float(D["s"][min(int(np.searchsorted(t, ti + 12)), len(t) - 1)] - D["s"][i])
        best = None
        for o in d.get("oggetti", []):
            g = gruppo(o["classe"])
            if g not in ("muro", "persona") or o["d"] is None or o["d"] > 12 or o["d"] < 0.2:
                continue
            z = o["d"] + MUSO
            xa = float(arco_asmile(KC, i, np.array([z]))[0])
            xs0, xs1 = o["xr0"] + xa, o["xr1"] + xa
            if z > perc + 1.5 and perc < 3:                          # ti sei fermato prima: il corridoio vero e' la tua direzione di allora
                xvz = float(np.interp(min(z, zv[-1]), zv, xv))
            else:
                xvz = float(np.interp(z, zv, xv))
            mz = 0.30 if g == "muro" else HW                      # un muro conta se taglia il CENTRO del percorso vero (+-0,30 m): i muri di lato dei vicoli no
            dentro_vero = xs1 > xvz - mz and xs0 < xvz + mz
            dentro_asm = o["xr1"] > -HW and o["xr0"] < HW
            if not dentro_vero:
                continue
            dl = o["d"] - v * 0.3 - 0.5
            a_req = v * v / (2 * max(dl, 0.1))
            if a_req < 0.5:
                continue
            k = (a_req, o, g, dentro_asm, xvz, xs0, xs1)
            if best is None or a_req > best[0]:
                best = k
        if best:
            j = bisect.bisect_right(tF, ti + 0.02) - 1
            fq = R["fre"][j] if j >= 0 and ti - tF[j] < 0.6 else {}
            righe.append(dict(t=ti, v=v, a_req=best[0], o=best[1], g=best[2], dentro_asm=best[3], xv=best[4], xs=(best[5], best[6]),
                              azione=d["azione"], regola=d["regola"], motivo=d["motivo"], livello=fq.get("livello"), a_voluta=fq.get("a_voluta"),
                              k=float(KC["k"][min(int(np.searchsorted(t, ti)), len(t) - 1)]), deg=float(np.interp(ti, t, D["deg"]))))
    # episodi: righe vicine (< 0,7 s) dello stesso gruppo
    ep = []
    for r in righe:
        if ep and r["t"] - ep[-1][-1]["t"] <= 0.7 and r["g"] == ep[-1][-1]["g"]:
            ep[-1].append(r)
        else:
            ep.append([r])
    L = np.array([(x[0], x[1]) for x in R["lim"]])
    fd = A.get("frenate_daniele_basse") or A["interventi_freno_daniele"]
    out = []
    for e in ep:
        forti = [r for r in e if r["a_req"] >= 0.68]
        if len(e) < 3 or len(forti) < 2:
            continue
        t0, t1 = e[0]["t"], e[-1]["t"]
        # Asmile: richieste di freno da 1 s prima a 0,5 s dopo l'episodio
        ch = [d for d in R["fre"] if t0 - 1.0 <= d["t_ms"] / 1000.0 <= t1 + 0.5 and d.get("livello")]
        t_req = forti[0]["t"]
        primo = ch[0]["t_ms"] / 1000.0 if ch else None
        a_max_req = max(r["a_req"] for r in e)
        ang = L[(L[:, 0] >= t0 - 0.5) & (L[:, 0] <= t1 + 1.0), 1]
        i0, i1 = np.searchsorted(D["t"], t0), np.searchsorted(D["t"], t1 + 1.5)
        dec_mis = float(D["dec"][i0:i1].max()) if i1 > i0 else 0.0
        dan = [f for f in fd if t0 - 1.0 <= f["t0"] <= t1 + 1.5]
        v_fine = float(D["v"][min(i1, len(D["t"]) - 1)])
        dmin = min(r["o"]["d"] for r in e)
        if not ch:
            esito = "PERSA"
        elif primo > t_req + 0.5 or (ch and max((d.get("a_voluta") or 0) for d in ch) + 0.05 < 0.8 * a_max_req and a_max_req >= 1.0):
            esito = "TARDI/POCO"
        else:
            esito = "presa"
        # comparto: guardo la riga piu' pericolosa
        r = max(e, key=lambda x: x["a_req"]); o = r["o"]
        if esito == "presa":
            causa = "-"
        elif o.get("perche"):
            causa = CAUSA_FILTRO.get(o["perche"], "filtri (" + o["perche"] + ")")
        elif not r["dentro_asm"]:
            causa = (f"corridoio/encoder (Asmile lo mette FUORI: suo corridoio curvo k {r['k']:+.2f}, manubrio {r['deg']:+.0f} gradi; "
                     f"tu ci andavi dentro)") if abs(r["k"]) >= 0.05 else "corridoio (Asmile lo mette sul bordo/fuori)"
        else:
            causa = f"regole ({r['regola']}: {r['motivo'][:70]})"
        out.append(dict(t0=round(t0, 2), t1=round(t1, 2), ora=ora(t0), gruppo=e[0]["g"], classe=o["classe"], d_min=round(dmin, 2),
                        d_inizio=round(e[0]["o"]["d"], 2), v_kmh=round(e[0]["v"] * 3.6, 1), a_req_max=round(a_max_req, 2),
                        asmile_chiede=bool(ch), primo_freno_s=None if primo is None else round(primo - t_req, 2),
                        a_voluta_max=max(((d.get("a_voluta") or 0) for d in ch), default=0), regole_freno=sorted({d["regola"] for d in ch}),
                        angolo_max=round(float(ang.max()), 1) if len(ang) else 0.0, dec_misurata=round(dec_mis, 2), v_fine_kmh=round(v_fine * 3.6, 1),
                        daniele_frena=bool(dan), esito=esito, causa=causa, comparto=causa.split(" (")[0],
                        regole_asmile=sorted({x["regola"] for x in e}), azioni_asmile=sorted({x["azione"] for x in e}),
                        tenuto=o.get("perche") is None, filtro=o.get("perche"), dentro_corridoio_asmile=r["dentro_asm"],
                        xr=(o["xr0"], o["xr1"]), xs=tuple(round(x, 2) for x in r["xs"]), x_vero=round(r["xv"], 2), k=round(r["k"], 3),
                        manubrio=round(r["deg"], 1), motivo=r["motivo"][:140], n=len(e)))
    return out


def frenate_daniele_basse(D, R, TR):
    """frenate tue anche sotto i 3 km/h e corte (decel ruota >= 0,7 E IMU >= 0,4 oltre il freno di Asmile, ruota da >= 0,5 m/s)"""
    t = D["t"]; L = np.array([(x[0], x[1]) for x in R["lim"]])
    ang = np.maximum.reduce([np.interp(t - s, L[:, 0], L[:, 1]) for s in (0.0, 0.3, 0.6)])
    att = np.array([dec_attesa(a) for a in ang])
    ok = (D["dec"] - att >= 0.7) & (D["deci"] - att >= 0.4) & (D["v"] > 0.5) & np.array([in_moto(x, TR) for x in t])
    out = []
    for a, b in episodi(t[::2], ok[::2], gap=0.5, dmin=0.15):
        i0, i1 = np.searchsorted(t, a), np.searchsorted(t, b)
        out.append(dict(t0=round(a, 2), t1=round(b, 2), v0=round(float(D["v"][max(i0 - 10, 0)]) * 3.6, 1), v1=round(float(D["v"][min(i1 + 10, len(t) - 1)]) * 3.6, 1),
                        dec=round(float(D["dec"][i0:i1 + 1].max()), 2), angolo=round(float(ang[i0:i1 + 1].max()), 1)))
    return out


def dettaglio_freno(D, R, fren_asm):
    """per ogni frenata chiesta in moto: angolo raggiunto, decel misurata, ritardo richiesta->servo (latenza_richiesta del limiter, per seq)"""
    lat = {d["seq"]: d for d in R.get("lat_lim", [])}
    out = []
    for f in fren_asm:
        a, b = f["seq_asmile"]
        ll = [lat[s] for s in range(int(a or 0), int(b or 0) + 1) if s in lat] if a and b else []
        l0 = ll[0] if ll else {}
        tot = None
        if l0:
            tot = sum((l0.get(k) or 0) for k in ("foto_a_decisione_ms", "decisione_a_letta_ms", "letta_a_comando_ms", "comando_a_morso_ms"))
        out.append(dict(t0=f["t0"], ora=ora(f["t0"]), regola=f["regola"], livelli=f["livelli"], v_kmh=f["v0"], a_voluta=f["a_voluta_max"],
                        angolo_max=f["angolo_max"], dec_max=f["dec_max"], v_dopo_2s=f.get("v_dopo_2s"), motivo=f["motivo"],
                        foto_a_decisione_ms=l0.get("foto_a_decisione_ms"), decisione_a_letta_ms=l0.get("decisione_a_letta_ms"),
                        letta_a_comando_ms=l0.get("letta_a_comando_ms"), comando_a_morso_ms=l0.get("comando_a_morso_ms"),
                        angolo_partenza=l0.get("angolo_partenza"), morso=l0.get("morso"), totale_ms=tot, daniele=bool(f.get("daniele"))))
    return out


def dettaglio_sterzo(D, R, corse):
    """D027: per ogni corsa VERA: chiesto (gradi di manubrio, metri), ottenuto (encoder, giroscopio), quando arriva, se va oltre, quanto tiene
    dopo, corrente del VESC; giudizio troppo / troppo poco / tenuto troppo / giusto."""
    LP = []
    for r in csv.DictReader(open(os.path.join(RG, f"sterzo_asmile_loop_20261216_152544.csv"))):
        try:
            LP.append((int(r["t_ms"]) / 1000.0, float(r["pos"]), float(r["i_motor"] or 0), float(r["target"] or 0) if r["target"] else np.nan,
                       r["stato"], float(r["v_est"] or 0) if r["v_est"] else 0.0, float(r["sp_deg"]) if r["sp_deg"] else np.nan))
        except ValueError:
            continue
    T = np.array([x[0] for x in LP]); P = np.array([x[1] for x in LP]); I = np.array([x[2] for x in LP])
    ST = [x[4] for x in LP]
    att = {round(c["t_ms"] / 1000.0, 2): c for c in R["att"]}
    out = []
    for c in corse:
        a = att.get(c["t0"]) or next((x for x in R["att"] if abs(x["t_ms"] / 1000.0 - c["t0"]) < 0.01), None)
        if not a:
            continue
        t0 = a["t_ms"] / 1000.0; t1 = a.get("t_ms_fine", a["t_ms"]) / 1000.0
        m = (T >= t0) & (T <= t1 + 0.05)
        if m.sum() < 3:
            continue
        p0 = P[m][0]; tg = a["target"]; sg = 1 if tg >= p0 else -1
        chiesto = (tg - p0) * DEG_STEP / RAPP
        pp = (P[m] - p0) * DEG_STEP / RAPP; tt = T[m] - t0; ii = I[m]
        fatto_max = float(pp.max() if sg > 0 else pp.min()); fatto_fine = float(pp[-1])
        arr = np.where(np.abs(pp - chiesto) <= max(0.5, 0.15 * abs(chiesto)))[0]
        t_arr = float(tt[arr[0]]) if len(arr) else None
        oltre = max(0.0, (fatto_max - chiesto) * sg)
        tenuto = (float(tt[-1]) - t_arr) if t_arr is not None else None
        stallo = float(np.sum((np.abs(ii) >= 8) & (np.abs(np.gradient(pp, tt)) < 2.0)) * np.median(np.diff(tt))) if len(tt) > 3 else 0.0
        i_max = float(np.abs(ii).max()); i_med = float(np.abs(ii).mean())
        mv = np.where(np.abs(pp) >= 0.3)[0]; t_moto = float(tt[mv[0]]) if len(mv) else None       # tempo morto: primo 0,3 gradi
        vel = None
        if t_arr is not None and t_moto is not None and t_arr > t_moto:
            vel = abs(chiesto) / (t_arr - t_moto)
        i0 = int(np.searchsorted(D["t"], t0)); i1 = int(np.searchsorted(D["t"], t1 + 0.3))
        gz = float(np.mean(D["gz"][i0:max(i1, i0 + 1)]) - 1.6)          # 1,6 gradi/s = deriva del giroscopio da fermo (18:13)
        v = float(np.interp(t0, D["t"], D["v"]))
        gz_atteso = -math.degrees(v * math.tan(math.radians((fatto_max + fatto_fine) / 2)) / 1.10) if v > 0.3 else 0.0
        if abs(fatto_max) < 0.5 * abs(chiesto):
            g = "troppo poco"
        elif oltre > max(1.0, 0.3 * abs(chiesto)):
            g = "troppo (va oltre)"
        elif tenuto is not None and tenuto > 0.6:
            g = "tenuto troppo (arrivato ma continua a spingere)"
        elif t_arr is None:
            g = "non arriva"
        else:
            g = "giusto"
        out.append(dict(t0=round(t0, 2), ora=ora(t0), lato=a["lato"], regola=a["regola"], metri=round(a.get("metri") or 0, 2),
                        gradi_chiesti_asmile=a["gradi"], chiesto=round(chiesto, 1), fatto_max=round(fatto_max, 1), fatto_fine=round(fatto_fine, 1),
                        oltre=round(oltre, 1), t_arrivo=None if t_arr is None else round(t_arr, 2), durata=round(t1 - t0, 2),
                        tenuto_dopo_arrivo=None if tenuto is None else round(tenuto, 2), stallo_s=round(stallo, 2), i_max=round(i_max, 1),
                        i_media=round(i_med, 1), t_primo_moto=None if t_moto is None else round(t_moto, 2),
                        vel_gradi_s=None if vel is None else round(vel, 1), esito=a["esito"], motivo=a["motivo"][:60], v_kmh=round(v * 3.6, 1), gz=round(gz, 1),
                        gz_atteso=round(gz_atteso, 1), giudizio=g, daniele=c.get("daniele"), verita=c.get("verita"), giudizio_lato=c.get("giudizio")))
    return out


def caso_muro(D, R):
    """18:14:43-49: encoder sterzo +26 gradi in 0,8 s. Confronto encoder (AS5047P) con il contagiri del motore (tach del VESC, stesso albero
    attraverso la cinghia) e il giroscopio: se tutti e tre si muovono, il manubrio/colonna ha girato davvero; se solo l'encoder, glitch."""
    LP = []
    for r in csv.DictReader(open(os.path.join(RG, "sterzo_asmile_loop_20261216_152544.csv"))):
        try:
            LP.append((int(r["t_ms"]) / 1000.0, float(r["pos"]), float(r["tach"])))
        except ValueError:
            continue
    LP = np.array(LP)
    idx = np.searchsorted(LP[:, 0], np.arange(LP[0, 0], LP[-1, 0], 1.0))
    dP = np.diff(LP[idx, 1]); dK = np.diff(LP[idx, 2]); m = np.abs(dP) > 100
    rapporto = float(np.polyfit(dK[m], dP[m], 1)[0]); corr = float(np.corrcoef(dP[m], dK[m])[0, 1])
    righe = []
    for tt in np.arange(15886.0, 15893.6, 0.25):
        j = min(int(np.searchsorted(LP[:, 0], tt)), len(LP) - 1); i = min(int(np.searchsorted(D["t"], tt)), len(D["t"]) - 1)
        righe.append(dict(t=round(float(tt), 2), ora=ora(tt) + f".{int(round((tt % 1) * 100)):02d}", v=round(float(D["v"][i]), 2),
                          enc_raw=int(D["raw"][i]), manubrio=round(float(D["deg"][i]), 1), tach=int(LP[j, 2]),
                          manubrio_da_tach=round((LP[j, 2] - 31) * rapporto * DEG_STEP / RAPP + (7841 - CENTRO) * DEG_STEP / RAPP, 1),
                          gz_meno_deriva=round(float(np.mean(D["gz"][max(i - 10, 0):i + 10])) - 1.6, 1)))
    return dict(rapporto_passi_per_tach=round(rapporto, 1), correlazione=round(corr, 3), righe=righe)


def passo_perse():
    D = sensori(); R = registri(); TR = tratti_moto(); KC = corridoio_k(D)
    A = json.load(open(os.path.join(B, "analisi.json")))
    A["frenate_daniele_basse"] = frenate_daniele_basse(D, R, TR)
    A["perse"] = frenate_perse(D, R, TR, KC, A)
    A["freno_dettaglio"] = dettaglio_freno(D, R, A["frenate_asmile"])
    A["sterzo_dettaglio"] = dettaglio_sterzo(D, R, A["corse_sterzo"])
    A["caso_muro"] = None
    print("SALTO: caso_muro (encoder contro tach al muro 18:14:43) e' solo del giro 1612a")
    el = jl(os.path.join(RG, "brake_elector_20261216_152255.jsonl"))
    A["passaggi_riserva"] = [dict(d, in_moto=in_moto(d["t"], TR)) for d in el if d.get("cosa") == "passaggio"]
    CAR = [d for d in jl(os.path.join(RG, "carico_20261216_152317.jsonl")) if TR[0][0] - 5 <= d["t"] <= TR[-1][1] + 5]
    bk = [d["serv"]["avoid_collision_backup"]["rss_mb"] for d in CAR if "avoid_collision_backup" in d.get("serv", {})]
    A["backup_memoria"] = dict(inizio=bk[0] if bk else None, fine=bk[-1] if bk else None, max=max(bk) if bk else None, n=len(bk))
    A["carico_giro"] = dict(load1_max=max(d["load"][0] for d in CAR), load1_med=round(float(np.median([d["load"][0] for d in CAR])), 2),
                            temp_max=max(d["temp_c"] for d in CAR), mhz_min=min(d["mhz"] for d in CAR),
                            serv={k: dict(cpu_med=round(float(np.median([d["serv"][k]["cpu"] for d in CAR if k in d["serv"]])), 1),
                                          cpu_max=max(d["serv"][k]["cpu"] for d in CAR if k in d["serv"]),
                                          rss_max=max(d["serv"][k]["rss_mb"] for d in CAR if k in d["serv"]))
                                  for k in sorted({k for d in CAR for k in d["serv"]})})
    json.dump(A, open(os.path.join(B, "analisi.json"), "w"), ensure_ascii=False, indent=0, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    import collections
    P = A["perse"]
    print("episodi muro/persona nel corridoio vero:", len(P), collections.Counter(p["esito"] for p in P))
    print("per comparto (perse+tardi):", collections.Counter(p["comparto"] for p in P if p["esito"] != "presa"))
    for p in P:
        print(p["ora"], p["t0"], p["gruppo"], p["classe"], "d", p["d_inizio"], "->", p["d_min"], "v", p["v_kmh"], "areq", p["a_req_max"], p["esito"],
              p["regole_freno"], "ang", p["angolo_max"], "dec", p["dec_misurata"], "| ", p["causa"][:90], "| Dan", p["daniele_frena"], p["regole_asmile"])
    print("Daniele (anche basse):", [(f["t0"], f["v0"], f["v1"], f["dec"], f["angolo"]) for f in A["frenate_daniele_basse"]])
    print("sterzo:", collections.Counter(s["giudizio"] for s in A["sterzo_dettaglio"]))
    print("passaggi:", A["passaggi_riserva"]); print("backup:", A["backup_memoria"]); print("carico:", {k: v for k, v in A["carico_giro"].items() if k != "serv"})

# ------------------------------------------------------------------------------------------------ 16/12 15:25: tabella di verita' per ogni corsa di sterzo
CRITERIO = [
    "# corse_verita.csv - giro 16/12 15:25 (Asmile v1.2.8, session_20261216_152540): una riga per ogni 'sterzo_attuazione' del registro sterzo_20261216_152544.jsonl",
    "# generato da training/virtuale/confronto_giro_1612b.py corse (solo Mac). Zero sterzo CENTRO dalla riga sterzo_calib del registro; ora = t_mono + (t_wall - t_mono) del registro.",
    "# lato/gradi/regola/esito/gradi_fatti_vesc = registro sterzo_attuazione; motivo = sterzo_scelta corrispondente (ultima scelta <= inizio corsa, entro 0,5 s, stesso lato e regola se c'e').",
    "# manubrio_* = encoder steer del sensor_hub in gradi dal dritto ((raw - CENTRO) * 0,02197 / 2,25; + = destra); gradi_fatti_encoder = manubrio a fine corsa - manubrio a inizio.",
    "# gz_corsa / gz_dopo2s = media del giroscopio (gradi/s) nella corsa e nei 2 s dopo, MENO la deriva misurata da fermo in questo giro (GZ0); negativo = destra. girata_gz: dx se gz medio corsa+2s < -3, sx se > +3, altrimenti dritto.",
    "# scarto_vero_m = funzione verita_sterzo dello script: di quanto la bici e' passata a DESTRA (+) del corridoio di Asmile fra 1,5 e 4,5 m (ruota + giroscopio contro l'arco del corridoio all'istante d'inizio).",
    "#   scarto_vero_m_script usa la deriva 0,2 gradi/s scritta nello script (come in 1612a); scarto_vero_m usa la deriva misurata GZ0 (vedi sotto). verita: dx > +0,10 m, sx < -0,10 m, altrimenti dritto; vuoto = meno di 4,5 m percorsi nei 12 s.",
    "# GIUDIZIO (sul lato, non sui gradi): 'lato coerente' = verita (deriva misurata) == lato chiesto e la stessa conclusione con la deriva 0,2; 'contrario' = verita == lato opposto e la stessa con la deriva 0,2;",
    "#   'dubbio' = sei passato entro 0,10 m dal corridoio (dritto), oppure non misurabile, oppure il verdetto cambia fra le due derive. gz_concorda e' solo un indizio (il giroscopio contiene anche la curva della strada).",
    "# NB: quando il motore ha girato davvero il manubrio (gradi_fatti_encoder nello stesso verso), 'lato coerente' puo' voler dire solo che Asmile ha portato la bici e tu non ti sei opposto; il segnale piu' pulito e' nelle corse con gradi_fatti_encoder ~0 o di segno opposto.",
]


def passo_corse():
    import cv2, datetime
    D = sensori(); KC = corridoio_k(D); TR = tratti_moto(); t = D["t"]
    reg = os.path.join(RG, "sterzo_20261216_152544.jsonl")
    cal = [d for d in jl(reg, {"sterzo_calib"})]
    centro = cal[-1]["centro"] if cal else None
    if centro is None:
        print("SALTO: niente riga sterzo_calib nel registro: zero sterzo non noto"); return
    if centro != CENTRO:
        print(f"ATTENZIONE: CENTRO dello script {CENTRO} diverso dal registro {centro}: uso il registro")
    deg = (D["raw"] - centro) * DEG_STEP / RAPP
    off = np.median([d["t_wall"] - d["t_mono"] for d in jl(reg) if "t_wall" in d and "t_mono" in d])
    ora_ = lambda ts: datetime.datetime.fromtimestamp(off + ts).strftime("%H:%M:%S.") + str(int(datetime.datetime.fromtimestamp(off + ts).microsecond / 1e5))
    ferma = D["v"] < 0.03
    GZ0 = float(np.median(D["gz"][ferma])) if ferma.sum() > 500 else 0.2
    gzc = D["gz"] - GZ0
    att = sorted(jl(reg, {"sterzo_attuazione"}), key=lambda d: d["t_ms"])
    sce = sorted(jl(reg, {"sterzo_scelta"}), key=lambda d: d["t_ms"])
    sc_t = [d["t_ms"] / 1000.0 for d in sce]
    out_dir = os.path.join(LOGS, "_maestro_giro_1612b"); os.makedirs(out_dir, exist_ok=True)
    righe = []
    for n, c in enumerate(att, 1):
        t0 = c["t_ms"] / 1000.0; t1 = c.get("t_ms_fine", c["t_ms"]) / 1000.0
        i0 = min(int(np.searchsorted(t, t0)), len(t) - 1); i1 = min(int(np.searchsorted(t, max(t1, t0 + 0.05))), len(t) - 1)
        i2 = min(int(np.searchsorted(t, t1 + 2.0)), len(t) - 1)
        js = bisect.bisect_right(sc_t, t0 + 0.01) - 1
        cand = [sce[j] for j in range(js, max(js - 40, -1), -1) if j >= 0 and t0 - sc_t[j] <= 0.5]
        sc = next((x for x in cand if x.get("lato") == c["lato"] and x.get("regola") == c["regola"]), cand[0] if cand else {})
        g_c = float(np.mean(gzc[i0:max(i1, i0 + 1)])); g_d = float(np.mean(gzc[i1:max(i2, i1 + 1)])); g_t = float(np.mean(gzc[i0:max(i2, i0 + 1)]))
        gir = "dx" if g_t < -3 else ("sx" if g_t > 3 else "dritto")
        o_s = verita_sterzo(D, KC, t0); o_m = verita_sterzo(D, KC, t0, bias=GZ0)
        cl = lambda o: None if o is None else ("dx" if o > 0.10 else ("sx" if o < -0.10 else "dritto"))
        v_s, v_m = cl(o_s), cl(o_m)
        opp = "sx" if c["lato"] == "dx" else "dx"
        if v_m is None:
            giu, perche = "dubbio", "non misurabile (meno di 4,5 m percorsi nei 12 s)"
        elif v_m == "dritto":
            giu, perche = "dubbio", f"sei passato entro 0,10 m dal corridoio di Asmile ({o_m:+.2f} m)"
        elif v_m != v_s:
            giu, perche = "dubbio", f"dipende dalla deriva del giroscopio ({o_m:+.2f} m con {GZ0:.2f}, {o_s:+.2f} m con 0,2)"
        elif v_m == c["lato"]:
            giu, perche = "lato coerente", f"sei passato {abs(o_m):.2f} m a {'destra' if o_m > 0 else 'sinistra'} del corridoio, dove chiedeva Asmile"
        else:
            giu, perche = "contrario", f"sei passato {abs(o_m):.2f} m a {'destra' if o_m > 0 else 'sinistra'} del corridoio, opposto a quanto chiesto"
        v = float(np.interp(t0, t, D["v"]))
        righe.append(dict(n=n, t_ms=c["t_ms"], ora=ora_(t0), lato=c["lato"], gradi=c["gradi"], regola=c["regola"],
                          motivo=(sc.get("motivo") or "").replace("\n", " "), scelta_esito=sc.get("esito", ""),
                          gradi_fatti_vesc=c.get("gradi_fatti"), gradi_fatti_encoder=round(float(deg[i1] - deg[i0]), 1),
                          durata_s=round(t1 - t0, 2), esito=c["esito"], motivo_esito=c.get("motivo", ""), i_mot_max=c.get("i_mot_max"),
                          v_kmh=round(v * 3.6, 1), in_moto=in_moto(t0, TR),
                          manubrio_inizio=round(float(deg[i0]), 1), manubrio_fine=round(float(deg[i1]), 1), manubrio_2s=round(float(deg[i2]), 1),
                          gz_corsa=round(g_c, 1), gz_dopo2s=round(g_d, 1), girata_gz=gir, gz_concorda="si" if gir == c["lato"] else ("no" if gir == opp else "-"),
                          scarto_vero_m_script=None if o_s is None else round(o_s, 2), scarto_vero_m=None if o_m is None else round(o_m, 2),
                          verita=v_m or "", giudizio=giu, perche_giudizio=perche))
    # ---- fotogramma della camera sinistra all'inizio di ogni corsa (indice da frames_left.csv)
    fl = [(int(r["frame"]), int(r["t_ms"])) for r in csv.DictReader(open(os.path.join(LOGS, "asmile-001", "session_20261216_152540", "frames_left.csv")))
          if (r.get("t_ms") or "").strip().isdigit()]
    ft = np.array([x[1] for x in fl])
    voglio = {}
    for r in righe:
        k = int(np.argmin(np.abs(ft - r["t_ms"]))); r["frame_left"] = fl[k][0]; r["frame_dt_ms"] = int(ft[k] - r["t_ms"])
        voglio.setdefault(fl[k][0], []).append(r)
    pr = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", os.path.join(LOGS, "asmile-001", "session_20261216_152540", "video_left.h264"),
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    ultimo = max(voglio); i = 0
    while i <= ultimo:
        b = pr.stdout.read(1024000)
        if len(b) < 1024000:
            break
        if i in voglio:
            g = cv2.cvtColor(np.frombuffer(b, np.uint8).reshape(800, 1280), cv2.COLOR_GRAY2BGR)
            for r in voglio[i]:
                img = g.copy()
                col = (0, 200, 255) if r["lato"] == "dx" else (255, 160, 0)
                frec = ("=> DESTRA" if r["lato"] == "dx" else "SINISTRA <=")
                for s_, y, sc_, cc in ((f"n {r['n']}  {frec}  {r['gradi']:.0f} gradi  [{r['regola']}]", 70, 2.0, col),
                                       (f"{r['ora']}  {r['v_kmh']} km/h  esito {r['esito']}", 120, 1.1, (255, 255, 255)),
                                       (f"verita: {r['verita'] or '-'} ({r['scarto_vero_m']} m)  -> {r['giudizio'].upper()}", 165, 1.1,
                                        (80, 255, 80) if r["giudizio"] == "lato coerente" else ((80, 80, 255) if r["giudizio"] == "contrario" else (0, 255, 255)))):
                    cv2.putText(img, s_, (20, y), cv2.FONT_HERSHEY_SIMPLEX, sc_, (0, 0, 0), 8, cv2.LINE_AA)
                    cv2.putText(img, s_, (20, y), cv2.FONT_HERSHEY_SIMPLEX, sc_, cc, 3, cv2.LINE_AA)
                cv2.putText(img, f"camera sinistra f{i} (dt {r['frame_dt_ms']} ms)", (20, 780), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
                cv2.imwrite(os.path.join(out_dir, f"frame_corsa_{r['n']}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        i += 1
    pr.kill()
    campi = list(righe[0].keys())
    with open(os.path.join(out_dir, "corse_verita.csv"), "w", newline="") as f:
        for l in CRITERIO + [f"# CENTRO (registro sterzo_calib) = {centro}; deriva giroscopio da fermo GZ0 = {GZ0:.2f} gradi/s (lo script usa 0,2); "
                             f"t_wall - t_mono = {off:.3f}; frame_corsa_<n>.jpg = camera sinistra all'inizio della corsa."]:
            f.write(l + "\n")
        w = csv.DictWriter(f, fieldnames=campi); w.writeheader()
        for r in righe:
            w.writerow(r)
    import collections
    print("corse:", len(righe), "GZ0", round(GZ0, 2), collections.Counter(r["giudizio"] for r in righe))
    for g in ("lato coerente", "contrario", "dubbio"):
        print(g, [r["n"] for r in righe if r["giudizio"] == g])
    for r in righe:
        print(r["n"], r["ora"], r["lato"], r["gradi"], r["regola"], r["v_kmh"], r["esito"], "enc", r["gradi_fatti_encoder"], "gz", r["gz_corsa"], r["gz_dopo2s"],
              "sc", r["scarto_vero_m_script"], r["scarto_vero_m"], r["giudizio"], "|", r["motivo"][:70])


if __name__ == "__main__":
    {"tratti": passo_tratti, "stereo": passo_stereo, "analisi": passo_analisi, "perse": passo_perse, "pagina": passo_pagina,
     "corse": passo_corse, "md": lambda: scrivi_md(json.load(open(os.path.join(B, "analisi.json"))))}[sys.argv[1]]()
