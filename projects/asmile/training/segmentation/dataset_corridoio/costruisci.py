#!/usr/bin/env python3
"""costruisci.py — DATASET del modello di segmentazione per il Pi 5 (maestro, 01/12/2026).

Un solo modello nostro (DDRNet-23-slim, sfidante PIDNet-S) che vede il CORRIDOIO della bici in prospettiva.
Questo script fa il passo 1: campiona 2 immagini al secondo dai video BUONI gia' sul Mac e salva il ritaglio.

#001 (2 OV9281 separate, calib_asmile-001.json, video_right.h264 = camera SINISTRA fisica rettificata con m1x/m1y come
  seg_sam3_001.py e video_giro_avoid.py):
  - sessione abbinata al suo sensors_*.csv del sensor_hub per OROLOGIO (t_ms di boot + wall) — niente sensori = scartata;
  - corridoio VERO: pi/autonomous/corridoio.py (Corridoio + VelRuota) rigiocato sul sensor_hub fino all'istante del
    fotogramma (sterzo + ruota + giroscopio), largo 1,30 m (Daniele 30/11) + MARGINE 0,50 m per parte per cio' che sta per
    entrare; il poligono e' salvato in corridoi.jsonl (coordinate del ritaglio);
  - scarto: bici ferma (ruota < 0,8 m/s), fotogrammi scuri o bruciati, sessioni rotte (<60 fotogrammi, senza sensori).
  - ritaglio PROSPETTICO (non vista dall'alto): 1152x648 (16:9) da y0=152 (5,6 gradi sopra l'orizzonte, cosi' una
    persona di 1,8 m a 20 m sta dentro), x che segue il centro del corridoio a 10 m; poi ridimensionato a --w x --h.
logger02 (2 OV9281 su ESP32-P4, A = sinistra, 1280x720, NESSUN sensore di sterzo/ruota):
  - solo camera A, raddrizzata con K_left/dist_left di calib_logger02 (solo la lente, non la stereo);
  - corridoio DRITTO dichiarato nel manifest (sorgente 'dritto_logger_senza_sterzo'), moto dal video (differenza fra
    fotogrammi a 0,5 s), stesso angolo verticale del ritaglio di #001 (522x928), appoggiato al bordo basso.
Le calibrazioni NON si mescolano: ogni unita' usa la sua (feedback_calib_per_unit).

Uscite: immagini PNG grigie in asmile-loggers/_dataset_corridoio/img/<unita>/<sessione>/f<frame>.png (locale, fuori git),
        stesso ritaglio a risoluzione nativa in hr/ (JPEG, per SAM 3),
        corridoi.jsonl accanto, e training/segmentation/dataset_corridoio/manifest.csv (in git).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/dataset_corridoio/costruisci.py [--solo-inventario] [--w 512 --h 288]
     --solo-nuove (01/12, aggiornamenti dai giri nuovi): aggiunge in coda SOLO le sessioni che non sono gia' nel manifest, senza
     riscrivere niente (i video vecchi vanno su TeraBox e spariscono dal Mac: rifare da zero perderebbe le loro righe e gli extra_stop)
"""
import argparse, csv, datetime, glob, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "logger", "depth")); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from stereo_common import Calib  # noqa: E402
from corridoio import Corridoio, VelRuota  # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)

LOGS = os.path.join(ASM, "asmile-loggers")
OUT = os.path.join(LOGS, "_dataset_corridoio")
MANIFEST = os.path.join(HERE, "manifest.csv")
ESTRATTI = os.path.join(LOGS, "_terabox", "estratto_20261125")
INVENTARIO = os.path.join(HERE, "inventario_sessioni.csv")

MOTO_VIDEO_MIN = 3.0          # differenza media (0-255) fra fotogrammi a ~0,5 s, 160x100: sotto = camera ferma
HZ = 2.0                       # 2 immagini al secondo (piano del 01/12)
V_MIN = 0.8                    # m/s: sotto = bici ferma o a spinta
LUM_MIN, LUM_MAX = 40, 215     # media del ritaglio: sotto = buio, sopra = bruciato
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pi", "autonomous"))
from montaggio import montaggio   # noqa: E402  (02/12: era 0,828 / 7,4, pitch sbagliato)
H_CAM, _p, _ = montaggio("asmile-001"); PITCH = math.radians(_p)
HW_CORR, MARGINE = 0.65, 0.50  # 1,30 m (Daniele 30/11) + margine per cio' che entra
CROP_001 = (1152, 648, 152)    # w, h, y0 sul rettificato 1280x800
Z_CENTRO = 10.0
CALIB_001 = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
CALIB_L02 = os.path.join(ASM, "logger", "depth", "calib_logger02.CANDIDATO_v8_20261127.json")
sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
from registro_calib import calib_per_sessione, sessione_di_calibrazione   # noqa: E402


def calib_di(unita, sess, riserva):
    """Daniele 05/12: la calibrazione valida quando la sessione e' stata girata (registro con le date). La riserva serve
    solo per le sessioni senza data vera (#001 con l'orologio finto del 30/10, prima di ogni calibrazione registrata)."""
    p, _ = calib_per_sessione(unita, sess)
    return p or riserva


def salva_hr(fn, crop):
    """Ritaglio alla risoluzione NATIVA (per SAM 3: le linee sottili lontane non si perdono). img/ -> hr/, JPEG 95."""
    hr = fn.replace(os.sep + "img" + os.sep, os.sep + "hr" + os.sep)[:-4] + ".jpg"
    os.makedirs(os.path.dirname(hr), exist_ok=True); cv2.imwrite(hr, crop, [cv2.IMWRITE_JPEG_QUALITY, 95])


def gray_frames(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(w * h)
            if len(b) < w * h:
                return
            yield np.frombuffer(b, np.uint8).reshape(h, w)
    finally:
        p.kill()


# ----------------------------------------------------------------------------------------------------------- #001
def sensori_001():
    """Indice dei sensors_*.csv: (path, t_ms[], wall_epoch[]) campionati 1 riga su 50 per l'abbinamento."""
    idx = []
    files = sorted(glob.glob(os.path.join(LOGS, "asmile-001", "_sensors", "sensors", "sensors_*.csv")))
    nomi = {os.path.basename(f) for f in files}
    for f in sorted(glob.glob(os.path.join(ESTRATTI, "asmile-001", "_sensors", "sensors", "sensors_*.csv"))):
        if os.path.basename(f) not in nomi:
            files.append(f)
    for f in files:
        ts, ws = [], []
        with open(f) as fh:
            rd = csv.reader(fh); hdr = next(rd)
            for i, r in enumerate(rd):
                if i % 50:
                    continue
                try:
                    ts.append(int(r[0])); ws.append(datetime.datetime.fromisoformat(r[1]).timestamp())
                except (ValueError, IndexError):
                    pass
        if ts:
            idx.append((f, np.array(ts), np.array(ws)))
    return idx


def video_001(d):
    """Video destro (camera sinistra fisica) della sessione: <dir>_right.h264 o <dir>/video_right.h264, il piu' grande."""
    c = [p for p in (d + "_right.h264", os.path.join(d, "video_right.h264")) if os.path.exists(p)]
    return max(c, key=os.path.getsize) if c else None


def inventario_001(sidx):
    rows = []
    dirs = sorted(glob.glob(os.path.join(LOGS, "asmile-001", "session_*")))
    dirs += sorted(glob.glob(os.path.join(ESTRATTI, "asmile-001", "session_*")))   # riscaricati da TeraBox (25/11)
    for d in dirs:
        if not os.path.isdir(d) or d.endswith("_"):
            continue
        s = os.path.basename(d); r = dict(unita="asmile-001", sessione=s, dir=os.path.relpath(d, ASM), video="", n_frame=0, wall_inizio="", t0_ms="", sensori="", esito="")
        v = video_001(d); fr = os.path.join(d, "frames_right.csv")
        if not v or not os.path.exists(fr):
            r["esito"] = "scartata: niente video o frames_right.csv"; rows.append(r); continue
        t = leggi_tms(fr)
        r["video"] = os.path.relpath(v, ASM); r["n_frame"] = len(t)
        if len(t) < 60:
            r["esito"] = "scartata: rotta (<60 fotogrammi)"; rows.append(r); continue
        md = json.load(open(os.path.join(d, "metadata.json"))) if os.path.exists(os.path.join(d, "metadata.json")) else {}
        offs = [(md.get(k) or {}).get("wall_minus_boottime_s") for k in ("clock_map_start", "clock_map_end")]
        offs = [o for o in offs if o is not None]
        # nome della sessione = ora vera locale solo se non e' l'orologio finto del 30/10 18:00 (fake-hwclock)
        nome_t = None
        try:
            nt = datetime.datetime.strptime("_".join(s.split("_")[1:3]), "%Y%m%d_%H%M%S")
            if nt.strftime("%Y%m%d") != "20261030":
                nome_t = nt.timestamp()
        except ValueError:
            pass
        best = None
        for f, ts, ws in sidx:
            # i sensori devono coprire almeno i primi 200 fotogrammi
            if not (ts[0] - 2000 <= t[0] and ts[-1] >= t[min(len(t) - 1, 200)]):
                continue
            k = int(np.clip(np.searchsorted(ts, t[0]), 0, len(ts) - 1))
            off_s = ws[k] - ts[k] / 1000              # wall - boottime del sensor_hub a quell'istante (stesso boot = stesso offset al ms)
            if any(abs(off_s - o) < 0.05 for o in offs) or (not offs and nome_t is not None and abs(ws[k] - (ts[k] - t[0]) / 1000 - nome_t) < 180):
                best = f
                r["wall_inizio"] = datetime.datetime.fromtimestamp(t[0] / 1000 + off_s).isoformat(timespec="seconds")
        if best is None:
            r["esito"] = "scartata: nessun sensors_*.csv del sensor_hub abbinato per orologio (stesso boot)"; rows.append(r); continue
        r["t0_ms"] = t[0]
        r["sensori"] = os.path.relpath(best, ASM); r["esito"] = "ok"; rows.append(r)
    # doppioni (stessa partenza, nomi con suffisso): tengo quella con piu' fotogrammi
    ok = {}
    for r in rows:
        if r["esito"] == "ok":
            k = r["t0_ms"]
            if k in ok and ok[k]["n_frame"] >= r["n_frame"]:
                r["esito"] = f"scartata: doppione di {ok[k]['sessione']}"; continue
            if k in ok:
                ok[k]["esito"] = f"scartata: doppione di {r['sessione']}"
            ok[k] = r
    return rows


def leggi_tms(fr):
    """t_ms dei fotogrammi; si ferma alla prima riga rotta (file copiato a meta')."""
    t = []
    for x in csv.DictReader(open(fr)):
        try:
            t.append(int(x["t_ms"]))
        except (TypeError, ValueError):
            break
    return t


SIDX = []


def leggi_sensori(path):
    """Il file abbinato piu' quelli che lo CONTINUANO nello stesso boot (il sensor_hub ruota il file ogni ora)."""
    files = [path]
    for f, ts, ws in sorted(SIDX, key=lambda x: x[1][0]):
        last = [x for x in SIDX if x[0] == files[-1]][0][1][-1]
        if f not in files and 0 < ts[0] - last < 2000:
            files.append(f)
    out = []
    for p in files:
        out += _leggi_uno(p)
    return out


def _leggi_uno(path):
    out = []
    with open(path) as fh:
        for x in csv.DictReader(fh):
            try:
                out.append((int(x["t_ms"]) / 1000, int(float(x["enc_steer_raw"])), int(float(x["enc_wheel_cum"])), float(x["imu_gz_dps"])))
            except (ValueError, TypeError):
                pass
    return out


def campiona_001(r, W, H, fo_man, fo_cor, n_tot):
    d = os.path.join(ASM, r["dir"])
    c001 = calib_di("asmile-001", r["sessione"], CALIB_001)
    cal = Calib.load(c001); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    cw, ch, y0 = CROP_001; sc = W / cw
    cal_s = SC.calib_file(os.path.join(ASM, r["sensori"]))   # epoca sterzo del file sensori (non gli zeri di oggi)
    cor = Corridoio("asmile-001", calib=cal_s); vr = VelRuota(cor.par["m_per_count_ruota"])
    sens = leggi_sensori(os.path.join(ASM, r["sensori"])); si = 0; v = 0.0
    t = leggi_tms(os.path.join(d, "frames_right.csv"))
    od = os.path.join(OUT, "img", "asmile-001", r["sessione"]); os.makedirs(od, exist_ok=True)
    t_next, n, hist = -1e18, 0, []
    u = lambda X, Z: cx + f * X / Z
    vv = lambda Z: cy + f * math.tan(math.atan2(H_CAM, Z) - PITCH)
    for i, g in enumerate(gray_frames(os.path.join(ASM, r["video"]), 1280, 800)):
        if i >= len(t):
            break
        ti = t[i] / 1000
        small = cv2.resize(g, (160, 100), interpolation=cv2.INTER_AREA).astype(np.int16)
        hist.append((ti, small)); hist = [x for x in hist if x[0] >= ti - 0.6]
        while si < len(sens) and sens[si][0] <= ti:
            tt, st, cum, gz = sens[si]; v = vr.update(tt, cum); cor.update(tt, st, v, gz); si += 1
        if si == 0 or ti - sens[min(si, len(sens)) - 1][0] > 0.5:   # sensori assenti a quell'istante
            continue
        if ti < t_next:
            continue
        if v < V_MIN:
            continue
        # la ruota gira anche sul cavalletto (garage, muro a 30 cm): serve anche il moto VISTO dalla camera
        if hist[0][0] > ti - 0.4 or float(np.abs(small - hist[0][1]).mean()) < MOTO_VIDEO_MIN:
            continue
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        xc = float(cor.x_percorso(np.array([Z_CENTRO]))[0])
        x0 = int(np.clip(round(u(xc, Z_CENTRO) - cw / 2), 0, 1280 - cw))
        crop = rect[y0:y0 + ch, x0:x0 + cw]
        lum = float(crop.mean())
        if not (LUM_MIN <= lum <= LUM_MAX):
            continue
        t_next = ti + 1.0 / HZ
        img = cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA)
        fn = os.path.join(od, f"f{i:06d}.png"); cv2.imwrite(fn, img); salva_hr(fn, crop)
        zs = np.linspace(cor.muso + 0.05, max(cor.muso + 1, min(20.0, cor.orizzonte if cor.orizzonte else 20.0)), 30)
        zs = np.linspace(1.0, 20.0, 30)
        xp = cor.x_percorso(zs)
        def pts(hw):
            sx = [((u(x - hw, z) - x0) * sc, (vv(z) - y0) * sc) for x, z in zip(xp, zs)]
            dx = [((u(x + hw, z) - x0) * sc, (vv(z) - y0) * sc) for x, z in zip(xp, zs)]
            return [[round(a, 1), round(b, 1)] for a, b in sx + dx[::-1]]
        rel = os.path.relpath(fn, OUT)
        fo_cor.write(json.dumps(dict(file=rel, corridoio=pts(HW_CORR), corridoio_margine=pts(HW_CORR + MARGINE))) + "\n")
        fo_man.writerow(dict(unita="asmile-001", sessione=r["sessione"], frame=i, t_ms=t[i], file=rel,
                             sorgente_corridoio="vero: corridoio.py rigiocato su " + os.path.basename(r["sensori"]) + " (sterzo+ruota+giroscopio)",
                             v_ms=round(v, 2), k_1m=round(float(cor.k), 5), crop=f"{x0},{y0},{cw},{ch}", luminosita=round(lum, 1),
                             calib=os.path.basename(c001)))
        n += 1
    return n


# ----------------------------------------------------------------------------------------------------------- logger02
def clip_logger02():
    out = []
    for p in sorted(glob.glob(os.path.join(LOGS, "logger02*", "**", "*_A_*.h264"), recursive=True)):
        fr = p[:-5] + "_frames.csv"
        if sessione_di_calibrazione("logger02", p):
            continue                                    # Daniele 05/12: il tabellone e' calibrazione, non un giro
        if os.path.exists(fr) and os.path.getsize(p) > 2_000_000:
            out.append((p, fr))
    return out


def campiona_logger02(p, fr, W, H, fo_man, fo_cor):
    cl02 = calib_di("logger02", p, CALIB_L02)
    c = json.load(open(cl02)); K = np.array(c["K_left"]); dd = np.array(c["dist_left"])
    mx, my = cv2.initUndistortRectifyMap(K, dd, None, K, (1280, 720), cv2.CV_32FC1)
    f = K[0, 0]; cx = K[0, 2]; cy = K[1, 2]
    ang = CROP_001[1] / 1379.89                         # stesso angolo verticale del ritaglio di #001
    ch = int(round(ang * f / 2)) * 2; cw = int(round(ch * 16 / 9 / 2)) * 2; y0 = 720 - ch; x0 = int(round(cx - cw / 2))
    x0 = int(np.clip(x0, 0, 1280 - cw)); sc = W / cw
    rows = list(csv.DictReader(open(fr)))
    ses = os.path.relpath(p, LOGS).replace(os.sep, "__")[:-5]
    sess = "__".join(ses.split("__")[:-1]) + "__" + "_".join(os.path.basename(p).split("_")[:3])   # cartella + clip_<data>_<ora>
    od = os.path.join(OUT, "img", "logger02", ses); os.makedirs(od, exist_ok=True)
    t_next, prev, n = -1e18, None, 0
    hist = []
    for i, g in enumerate(gray_frames(p, 1280, 720)):
        if i >= len(rows):
            break
        ti = int(rows[i]["t_us"]) / 1e6
        small = cv2.resize(g, (160, 90), interpolation=cv2.INTER_AREA).astype(np.int16)
        hist.append((ti, small)); hist = [h for h in hist if h[0] >= ti - 0.6]
        if ti < t_next or hist[0][0] > ti - 0.4:
            continue
        moto = float(np.abs(small - hist[0][1]).mean())
        if moto < MOTO_VIDEO_MIN + 1.0:
            continue
        und = cv2.remap(g, mx, my, cv2.INTER_LINEAR); crop = und[y0:y0 + ch, x0:x0 + cw]; lum = float(crop.mean())
        if not (LUM_MIN <= lum <= LUM_MAX):
            continue
        t_next = ti + 1.0 / HZ
        fn = os.path.join(od, f"f{i:06d}.png"); cv2.imwrite(fn, cv2.resize(crop, (W, H), interpolation=cv2.INTER_AREA)); salva_hr(fn, crop)
        zs = np.linspace(1.0, 20.0, 30); hc = c.get("cam_height_m", 0.825)
        def pts(hw):
            sx = [((cx - f * hw / z - x0) * sc, (cy + f * hc / z - y0) * sc) for z in zs]
            dx = [((cx + f * hw / z - x0) * sc, (cy + f * hc / z - y0) * sc) for z in zs]
            return [[round(a, 1), round(b, 1)] for a, b in sx + dx[::-1]]
        rel = os.path.relpath(fn, OUT)
        fo_cor.write(json.dumps(dict(file=rel, corridoio=pts(HW_CORR), corridoio_margine=pts(HW_CORR + MARGINE))) + "\n")
        fo_man.writerow(dict(unita="logger02", sessione=sess, frame=i, t_ms=int(int(rows[i]["t_us"]) / 1000), file=rel,
                             sorgente_corridoio="dritto_logger_senza_sterzo (nessun encoder; pitch ignoto = 0; moto dal video)",
                             v_ms="", k_1m=0, crop=f"{x0},{y0},{cw},{ch}", luminosita=round(lum, 1), calib=os.path.basename(cl02)))
        n += 1
    return n


CAMPI = ["unita", "sessione", "frame", "t_ms", "file", "sorgente_corridoio", "v_ms", "k_1m", "crop", "luminosita", "calib"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--w", type=int, default=512); ap.add_argument("--h", type=int, default=288)
    ap.add_argument("--solo-inventario", action="store_true"); ap.add_argument("--no-logger", action="store_true")
    ap.add_argument("--solo-nuove", action="store_true", help="solo sessioni non ancora nel manifest, in coda, senza riscrivere")
    a = ap.parse_args()
    t0 = time.time(); sidx = sensori_001(); SIDX.extend(sidx); print(f"indice sensori: {len(sidx)} file in {time.time() - t0:.0f} s", flush=True)
    inv = inventario_001(sidx)
    gia = set()
    if a.solo_nuove and os.path.exists(MANIFEST):
        gia = {r["sessione"] for r in csv.DictReader(open(MANIFEST))}
        vecchie = {r["sessione"]: r for r in csv.DictReader(open(INVENTARIO))} if os.path.exists(INVENTARIO) else {}
        vecchie.update({r["sessione"]: r for r in inv}); inv_tutto = list(vecchie.values())   # inventario: vecchie + nuove
    with open(INVENTARIO, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(inv[0].keys()), extrasaction="ignore"); w.writeheader()
        w.writerows(inv_tutto if a.solo_nuove and os.path.exists(MANIFEST) else inv)
    for r in inv:
        print(r["sessione"], r["n_frame"], r["wall_inizio"], os.path.basename(r["sensori"]), r["esito"])
    if a.solo_inventario:
        return
    os.makedirs(OUT, exist_ok=True)
    modo = "a" if gia else "w"
    with open(MANIFEST, modo, newline="") as fm, open(os.path.join(OUT, "corridoi.jsonl"), modo) as fc:
        wm = csv.DictWriter(fm, fieldnames=CAMPI)
        if not gia:
            wm.writeheader()
        n001 = 0
        for r in inv:
            if r["esito"] != "ok" or r["sessione"] in gia:
                continue
            n = campiona_001(r, a.w, a.h, wm, fc, n001); n001 += n; fm.flush(); fc.flush()
            print(f"#001 {r['sessione']}: {n} immagini (tot {n001})", flush=True)
        nl = 0
        if not a.no_logger:
            for p, fr in clip_logger02():
                ses = os.path.relpath(p, LOGS).replace(os.sep, "__")[:-5]
                if gia and "__".join(ses.split("__")[:-1]) + "__" + "_".join(os.path.basename(p).split("_")[:3]) in gia:
                    continue
                n = campiona_logger02(p, fr, a.w, a.h, wm, fc); nl += n; fm.flush()
                print(f"logger02 {os.path.relpath(p, LOGS)}: {n} (tot {nl})", flush=True)
    print(f"FATTO: #001 {n001} immagini, logger02 {nl}, in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
