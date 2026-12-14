#!/usr/bin/env python3
"""confronto_giro_1412b.py — GIRO DELLE 16:38 DEL 14/12 con Asmile v1.2.5 su #001 (copia di confronto_giro_1412.py, che resta per le 14:26).
Daniele 14/12: «il freno non lo prende in mano nessuno», «lo sterzo interviene male».
Differenze dalle 14:26: sessione session_20261214_163805 (registri asmile_/sterzo_20261214_163806, limiter attivo_20261214_163804), stesso boot
(stesso orologio: t_wall - t_mono = 1797252596.396), sensori del boot in sensors_20261214_155012.csv, zero sterzo 7680 (epoca 14/12 15:37).
Niente segmentazione del maestro (Daniele: «tralasciala»): passo 'stereo' saltato, il confronto col maestro resta vuoto.
FRENO: il limiter ha letto av_vivo=False per tutto il giro (av_seq fermo a 2615 = l'ultima richiesta delle 14:35:32): una frenata di Asmile e'
'ricevuta' solo se nella sua finestra il limiter ha av_vivo=True; 'eseguita' = ricevuta e angolo >= 35 gradi.
STERZO: corse VERE (sterzo_attuazione col motore che spinge: i_mot_max >= 1 A e encoder mosso >= 20 passi); lato giusto dal percorso vero
(ruota + giroscopio) contro il corridoio di Asmile (corridoio.py rigiocato coi sensori, zero 7680), come agents/rapporti/sterzo_al_contrario_20261214.md.
In piu': latenza per richiesta (righe latenza_richiesta del limiter + ritardo foto->decisione di Asmile), carico del Pi (carico_*.jsonl), on-check.

Solo Mac, Pi non toccato. Passi:
  tratti   tratti in moto dai sensori -> _maestro_giro_1412b/tratti_<pezzo>.json
  analisi  registri di bordo + sensori -> _maestro_giro_1412b/analisi.json + training/virtuale/confronto_giro_1412b.md (indice su git)
  pagina   video per fotogramma + dati per fotogramma -> asmile-loggers/_clip_casi_001/session_20261214_163805/ (http://localhost:8765/casi/...)
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/confronto_giro_1412b.py tratti|analisi|pagina
"""
import bisect, csv, glob, json, math, os, re, subprocess, sys
import numpy as np

ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers")
B = os.path.join(LOGS, "_maestro_giro_1412b")
RG = os.path.join(LOGS, "asmile-001", "giro_20261214_1638_registri")
SESS = {"163805": dict(dir="session_20261214_163805", reg="163806", lim="163804")}
SENS = os.path.join(RG, "sensors_20261214_155012.csv")
QUANDO = "2026-12-14T16:38:00"
CENTRO, DEG_STEP, RAPP = 7680, 0.02197, 2.25           # epoca 14/12 15:37 (sterzo_calib del registro: centro 7680, sale verso DX)
M_COUNT = 2.1219e-05                                    # config/corridoio_001.json m_per_count_ruota
MUSO = 0.30
HW = 0.65
LIMITER_MORTO = (10088.0, 10356.0)                      # s: tutto il giro (limiter 16:38:04-16:42:31) il limiter NON riceve Asmile (av_vivo False, av_seq 2615)
OUT_MD = os.path.join(ASM, "training", "virtuale", "confronto_giro_1412b.md")
CASI_DIR = os.path.join(LOGS, "_clip_casi_001", "session_20261214_163805")
V_STERZO_MIN = 1.0                                      # v1.2.5: niente sterzo sotto 1 m/s (correzione del rapporto sterzo_al_contrario)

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
    return [dict(sess=s, nome=f"g1412b_{s}", moto="video", dir=os.path.join(LOGS, "asmile-001", S["dir"])) for s, S in SESS.items()]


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
        if v[0] < 1_000_000:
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


def percorso_vero(D, ti, zmax=16.0):
    """(z, x) del percorso VERO di Daniele dopo ti (ruota + giroscopio, gz negativo = destra), riferimento bici in ti."""
    i0 = int(np.searchsorted(D["t"], ti))
    s0 = D["s"][i0] if i0 < len(D["s"]) else D["s"][-1]
    j = int(np.searchsorted(D["s"], s0 + zmax + 2))
    j = min(max(j, i0 + 2), len(D["t"]) - 1, int(np.searchsorted(D["t"], ti + 12.0)))
    if j <= i0 + 1 or D["s"][j] - s0 < 1.0:                      # ferma o quasi: dritto
        return np.array([0.0, zmax]), np.array([0.0, 0.0])
    tt = D["t"][i0:j]; ds = np.diff(D["s"][i0:j], prepend=D["s"][i0])
    yaw = np.cumsum(np.radians(-(D["gz"][i0:j] - 0.2)) * np.diff(tt, prepend=tt[0]))   # + = destra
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
        a = jl(os.path.join(RG, f"asmile_20261214_{S['reg']}.jsonl"), {"asmile_v1", "asmile_comando_freno", "asmile_comando_sterzo"})
        R["dec"] += [d for d in a if d["cosa"] == "asmile_v1"]
        R["fre"] += [d for d in a if d["cosa"] == "asmile_comando_freno"]
        R["ste"] += [d for d in a if d["cosa"] == "asmile_comando_sterzo"]
        R["campioni"] = R.get("campioni", []) + jl(os.path.join(RG, f"asmile_20261214_{S['reg']}.jsonl"), {"campione", "stretto", "emergenza", "pronto", "frenata"})
        R["lat_lim"] = R.get("lat_lim", []) + jl(os.path.join(RG, f"speed_limiter_v3_20261214_{S['lim']}.jsonl"), {"latenza_richiesta"})
        z = jl(os.path.join(RG, f"sterzo_20261214_{S['reg']}.jsonl"), {"sterzo_attuazione", "sterzo_scelta", "sterzo_episodio"})
        R["att"] += [d for d in z if d["cosa"] == "sterzo_attuazione"]
        R["scelte"] += [d for d in z if d["cosa"] == "sterzo_scelta"]
        for r in csv.DictReader(open(os.path.join(RG, f"attivo_20261214_{S['lim']}.csv"))):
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
    return 0.0 if ang < 35 else (0.5 if ang < 45 else 1.15)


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


def verita_sterzo(D, KC, ti, z_da=1.5, z_a=4.5):
    """di quanto sei passato a DESTRA (+) del corridoio di Asmile fra 1,5 e 4,5 m (percorso vero da ruota + giroscopio contro l'arco del
    corridoio in quell'istante). None se nei 12 s dopo hai percorso meno di 4,5 m (manovra a passo d'uomo)."""
    zv, xv = percorso_vero(D, ti, zmax=z_a + 1.0)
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
    ang_t = np.array([angolo(x) for x in t[::5]]); tt5 = t[::5]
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
            causa = "(e) passo d'uomo: sotto 1 m/s (la v1.2.5 non doveva sterzare)"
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
    scrivi_md(A)
    json.dump(A, open(os.path.join(B, "analisi.json"), "w"), ensure_ascii=False, indent=0, default=lambda x: x.item() if hasattr(x, "item") else str(x))
    n_es = sum(f["eseguita"] for f in fren_asm)
    print(f"frenate Asmile richieste {len(fren_asm)} (eseguite {n_es}, ricevute dal limiter {sum(f['ricevuta'] for f in fren_asm)})")
    print("limiter:", {k: v for k, v in lim_tutto.items()})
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
    L = ["# Giro delle 16:38 del 14/12 (Asmile v1.2.5 su #001) - cosa dice il maestro a Daniele", "",
         "Generato da `training/virtuale/confronto_giro_1412b.py analisi` (dati locali in asmile-loggers/_maestro_giro_1412b/, mai su git). "
         "Niente segmentazione SAM 3 (Daniele: tralasciarla): registri di bordo, sensori, VESC e video.",
         "Episodi coi video: http://localhost:8765/casi/session_20261214_163805/episodi.html", "",
         "## In parole semplici", "",
         "**1. Freno: hai ragione, il freno non l'ha preso in mano nessuno.**",
         f"Asmile ha chiesto di frenare {len(fa)} volte in moto ({', '.join(f'{k} {v}' for k, v in sorted(rr.items(), key=lambda x: -x[1]))}). "
         f"Il limiter non ne ha ricevuta **nessuna**: per tutto il giro ({LM['righe']} cicli) ha letto la richiesta come scaduta (av_vivo=False), "
         f"sempre la stessa: numero {', '.join(LM['av_seq'])}, quella delle 14:35:32 del giro di prima. Asmile intanto scriveva le sue, numerate da "
         f"{LM['seq_asmile'][0]} a {LM['seq_asmile'][1]}.",
         "Perche': nella v1.2.5 il limiter ha un filtro nuovo sulle richieste (freno_arbitro/stato_controllo.py, QosRichieste.filtra, righe 95-109). "
         "Il filtro tiene il numero piu' alto visto e scarta come 'fuori ordine' ogni richiesta con numero piu' basso; al suo posto rimette la vecchia. "
         "Il file delle richieste (/run/asmile/avoid_collision.json) era rimasto in memoria dalle 14:35 col numero 2615. Il limiter l'ha letto appena "
         "partito, 4 s prima della prima richiesta di Asmile (16:38:08); in piu' nel primo secondo comandava il backup (arbitro: sorgente 2 dalle 16:38:04,4 alle 16:38:05,5) e il suo stato del filtro passa al limiter. "
         "Asmile, ripartito, conta da 1, e 1..1505 e' sempre meno di 2615: tutte scartate. La richiesta vecchia era scaduta, quindi niente frenata. "
         f"Il freno si e' mosso solo per il limite di velocita' del limiter (massimo {LM['angolo_max']:.0f} gradi; la pinza morde da 35).",
         f"Le frenate le hai fatte tu: {len(fd)} tue frenate viste dai sensori; {len(con_dan)} frenate chieste da Asmile hanno una tua frenata entro 2 s. Tabella sotto.",
         "Da correggere (proposta, niente toccato sul Pi): il filtro deve ripartire quando riparte Asmile (numero piu' basso ma t_mono piu' nuovo = sessione nuova), "
         "e all'ON il file vecchio va tolto.", "",
         "**2. Sterzo: interviene male, e si vede perche'.**",
         f"Asmile ha chiesto {len(co)} corse. Il motore si e' mosso davvero in {len(vere)}; le altre {len(nonp)} si sono fermate in pochi millisecondi "
         "con 'VERSO SBAGLIATO': l'encoder si muove di 10-40 passi (0,1-0,4 gradi) dall'altra parte, per la mano o una vibrazione, e il servizio molla subito.",
         f"Delle {len(vere)} corse vere, confrontate con dove sei passato davvero (ruota + giroscopio contro il corridoio di Asmile, zero 7680): "
         + ", ".join(f"{k} {v}" for k, v in sorted(giu.items(), key=lambda x: -x[1])) + ".",
         "Cause delle corse non giuste: " + ("; ".join(f"{k}: {v}" for k, v in sorted(cause.items(), key=lambda x: -x[1])) or "nessuna") + ".",
         f"In {len(opp)} corse il motore ha spinto per 2 s con corrente alta senza arrivare: il manubrio lo tenevi tu (o attrito). Il servizio ha mollato da solo dopo 2 s.",
         "Tabella corsa per corsa sotto.", "",
         "**3. Ritardo, carico, on-check.**",
         f"- Ritardo per richiesta: righe `latenza_richiesta` del limiter = {LAT['n_latenza_richiesta']}. Il limiter le scrive solo quando riceve una richiesta viva, "
         "quindi oggi nessuna: decisione->letta, letta->comando e comando->morso **non misurabili**. "
         f"Lato Asmile (in moto, {LAT['n_campioni']} campioni): foto->decisione {fq(LAT['foto_a_decisione_ms'])}, "
         f"catena di bordo {fq(LAT['catena_ms'])} (segmentazione {fq(LAT['seg_ms'])}, distanza {fq(LAT['depth_ms'])}).",
         (f"- Carico del Pi nel giro: load fino a {CAR.get('load1_max')} (mediana {CAR.get('load1_med')}), temperatura max {CAR.get('temp_max')} gradi, "
          f"frequenza min {CAR.get('mhz_min')} MHz. CPU per servizio (mediana/max %): "
          + ", ".join(f"{k} {v['cpu_med']:.0f}/{v['cpu_max']:.0f}" for k, v in sorted((CAR.get('serv') or {}).items(), key=lambda x: -x[1]['cpu_med'])) + ".")
         if CAR else "- Carico del Pi: registro non trovato.",
         f"- On-check ({ONC.get('quando')}, {ONC.get('secondi')} s): ok={ONC.get('ok')}, promossa a buona={ONC.get('promossa_a_buona')}. "
         "Ha promosso perche' guarda solo che i processi siano vivi e fermi (master, limiter, arbitro armato, sorgente master, servizi attivi, sterzo legge ON, file aperti piatti). "
         "Non guarda se il limiter **riceve** le richieste di Asmile (av_vivo, av_seq che sale): il freno sordo per lui era 'tutto a posto'. "
         "Proposta: on-check con 'almeno una richiesta viva letta dal limiter e av_seq uguale al seq di Asmile' nei 100 s.", "",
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
          "Manubrio in gradi dal dritto (zero 7680, + = destra). Giroscopio: gz medio nella corsa e 2 s dopo (negativo = destra). "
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
        for r in csv.DictReader(open(os.path.join(RG, f"sterzo_asmile_loop_20261214_{S['reg']}.csv"))):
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
    corse = A["corse_sterzo"]; fd = A["interventi_freno_daniele"]; sd_ = A["interventi_sterzo_daniele"]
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
    # ---- video (giro 16:38, come le 14:26: niente segmentazione): niente s4m ne' maestro. Sinistra = camera di Asmile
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
    f4 = os.path.join(B, "rigioco_asmile-v1.2.5.json")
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
            txt(left, f"ASMILE v1.2.5: {az} [{d['regola']}]", (8, 24), 0.55, COL_AZ.get(az, (255, 255, 255)))
        txt(left, f"f {i}  {ora(ti)}.{int((ti % 1) * 10)}  camera di Asmile", (8, PH - 10), 0.45)
        right = np.full((PH, PW, 3), 24, np.uint8)
        k = int(np.searchsorted(Lt, ti)); k = min(max(k, 0), len(Lt) - 1); ang = float(La[k]) if abs(Lt[k] - ti) < 0.5 else 0.0
        v_ = float(np.interp(ti, D["t"], D["v"])) * 3.6
        y = 30
        for s_, c in ((f"{ora(ti)}   bici {v_:4.1f} km/h   manubrio {float(np.interp(ti, D['t'], D['deg'])):+.1f} gradi", (255, 255, 255)),
                      ("freno: " + f"{ang:.0f} gradi" + ("  FRENA" if ang >= 35 else "") + "  (richieste di Asmile NON ricevute)",
                       (80, 80, 255) if ang >= 35 else (200, 200, 200)),
                      ("v1.2.5: " + ((d["azione"] + " [" + d["regola"] + "]") if d else "-"), COL_AZ.get(d["azione"] if d else "", (200, 200, 200))),
                      ("   " + ((d["motivo"] if d else "")[:62]), (170, 170, 170))):
            txt(right, s_, (10, y), 0.5, c); y += 26
        q = bisect.bisect_right(t4, ti) - 1
        if q >= 0 and ti - t4[q] < 1:
            x = R4[q]
            txt(right, f"rigioco v1.2.5: {x['az']} [{x['reg']}]", (10, y), 0.5, COL_AZ.get(x["az"], (200, 200, 200))); y += 26
            txt(right, "   " + x["mot"][:62], (10, y), 0.5, (170, 170, 170)); y += 26
        e = next((e for e in A["corse_sterzo"] if e["t0"] - 0.1 <= ti <= e["t1"] + 0.5), None)
        if e:
            txt(right, f"STERZO {e['lato']} {e['gradi_chiesti']:.1f} gradi [{e['regola']}] -> {e['esito']} {e['i_mot_max']:.0f} A" + ("" if e["vera"] else " (non partita)"),
                (10, y), 0.5, (255, 200, 0)); y += 26
            txt(right, f"   {e['giudizio'][:60]}", (10, y), 0.5, (255, 200, 0)); y += 26
        if any(f["t0"] <= ti <= f["t1"] for f in fd):
            txt(right, "FRENA DANIELE", (10, y), 0.6, (60, 60, 255)); y += 26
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
    h = open(src).read().replace("<title>Primo giro comandato</title>", "<title>Giro 14/12 16:38</title>").replace(
        "Primo giro comandato 11/12: maestro, Asmile e Daniele",
        "Giro 14/12 16:38 (Asmile v1.2.5): Asmile e Daniele</h1><a href='episodi.html' style='color:#ffb000'>&rarr; episodi</a><h1 style='display:none'>")
    open(os.path.join(CASI_DIR, "index.html"), "w").write(h)
    print("pagina:", len(casi), "casi,", len(P), "pezzi ->", CASI_DIR)


def ora(ts):
    """s del CLOCK_MONOTONIC -> ora vera (registro 14/12: t_wall - t_mono = 1797252596.396)"""
    import datetime
    return datetime.datetime.fromtimestamp(1797252596.396 + ts).strftime("%H:%M:%S")


if __name__ == "__main__":
    {"tratti": passo_tratti, "stereo": passo_stereo, "analisi": passo_analisi, "pagina": passo_pagina}[sys.argv[1]]()
