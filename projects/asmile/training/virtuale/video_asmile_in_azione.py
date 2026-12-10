#!/usr/bin/env python3
"""Video 'Asmile in azione' del giro 10/12 17:34 su #001: camera di riferimento (fisicamente la SINISTRA = file _right),
segmentazione s4m rifatta sul Mac sullo stesso ingresso di bordo, corridoio 1,30 m (Corridoio di bordo rigiocato coi sensori),
oggetti tenuti dal registro, decisione di Asmile dal registro, velocita' e decelerazione di Daniele dal limiter."""
import csv, json, math, os, subprocess, sys, datetime, bisect
import numpy as np, cv2

ASM = "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile"
sys.path[:0] = [f"{ASM}/pi/autonomous", f"{ASM}/logger/depth", f"{ASM}/training/virtuale"]
from stereo_common import Calib
from corridoio import Corridoio
from asmile.ingresso import Ingresso, CROP
import resa_seg_v3 as RS
import onnxruntime as ort

SD = f"{ASM}/asmile-loggers/asmile-001/session_20261210_173437"
RG = SD + "_registri"
OUT = os.environ.get("OUT", SD + "/asmile_in_azione.mp4")
MAXF = int(os.environ.get("MAXF", "0")); SKIP = int(os.environ.get("SKIP", "0"))

# ---------------- registro di bordo
rows = []
for l in open(f"{RG}/asmile_20261210_173438.jsonl"):
    try: rows.append(json.loads(l))
    except Exception: pass
OFF = rows[0]["t_wall"] - rows[0]["t_ms_reg"] / 1000.0
def ora(t_ms, dec=1):
    s = datetime.datetime.fromtimestamp(OFF + t_ms / 1000.0).strftime("%H:%M:%S.%f")
    return s[:9 + dec] if dec else s[:8]
DEC = sorted([d for d in rows if d["cosa"] == "asmile_v1"], key=lambda d: d["t_ms"])
FREL = sorted([d for d in rows if d["cosa"] == "asmile_comando_freno"], key=lambda d: d["t_ms"]); tF = [d["t_ms"] for d in FREL]
tD = [d["t_ms"] for d in DEC]

# ---------------- limiter (velocita' encoder, decel) 50 Hz
L = {k: [] for k in ("t", "v_enc", "dec", "dec_imu")}
for r in csv.DictReader(open(f"{RG}/attivo_20261210_173436.csv")):
    try: vals = [float(r[k]) for k in L]
    except Exception: continue
    for k, v in zip(L, vals): L[k].append(v)
L = {k: np.array(v) for k, v in L.items()}
Lt = L["t"] * 1000.0
k = 15  # 0,3 s
decs = np.convolve(L["dec"], np.ones(k) / k, mode="same")
FRENA_D = 0.7
dan = (decs >= FRENA_D) & (L["v_enc"] > 0.3)

# ---------------- sensori per il corridoio (sterzo, gz)
S = {k: [] for k in ("t_ms", "enc_steer_raw", "imu_gz_dps")}
for r in csv.DictReader(open(f"{RG}/sensors_20261030_180022_33bd22cb.csv")):
    try:
        t = float(r["t_ms"])
        if t < 2660000 or t > 2960000: continue
        vals = [t, float(r["enc_steer_raw"]), float(r["imu_gz_dps"])]
    except Exception: continue
    for k, v in zip(S, vals): S[k].append(v)
S = {k: np.array(v) for k, v in S.items()}
cor = Corridoio("asmile-001")
cor_ok = True

# ---------------- camera / geometria
cal = Calib.load(f"{ASM}/logger/depth/calib_asmile-001.json"); R = cal.rectify()
K = R["P1"][:3, :3].astype(float)
mont = json.load(open(f"{ASM}/config/montaggio_camera_001.json")); HC = mont["altezza_m"]; PITCH = math.radians(mont["pitch_deg"])
ing = Ingresso(R)
cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
OW, OH, PH = 1280, 720, 300
sx, sy = OW / cw, OH / ch
def disp(u, v): return (u - x0) * sx, (v - y0) * sy
def proj(X, Z, Y=0.0):  # Y = altezza dal suolo
    zc = Z * math.cos(PITCH) + (HC - Y) * math.sin(PITCH); yc = (HC - Y) * math.cos(PITCH) - Z * math.sin(PITCH)
    if zc < 0.1: return None
    return disp(K[0, 0] * X / zc + K[0, 2], K[1, 1] * yc / zc + K[1, 2])

so = ort.SessionOptions(); so.intra_op_num_threads = 4
seg = ort.InferenceSession(os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"), so, providers=["CPUExecutionProvider"])
nin = seg.get_inputs()[0].name
LUT = np.zeros((256, 3), np.uint8); HAS = np.zeros(256, bool)
for n, (nome, ids) in enumerate(RS.FAMIGLIE_ID):
    LUT[ids] = RS.COL_FAM[nome]; HAS[ids] = True
STRADA = np.zeros(256, bool); STRADA[RS.ID_STRADA] = True

COL = {"niente": (0, 170, 0), "allerta": (0, 220, 255), "sterzo_correzione": (0, 220, 255), "rallenta": (0, 220, 255),
       "frena_dolce": (0, 130, 255), "stop_linea": (0, 130, 255), "emergenza": (0, 0, 255)}
NOMI = {"niente": "NIENTE: strada libera", "allerta": "ALLERTA", "sterzo_correzione": "CORREZIONE STERZO", "rallenta": "RALLENTA",
        "frena_dolce": "FRENATA", "stop_linea": "STOP ALLA LINEA", "emergenza": "EMERGENZA"}
H_OGG = {"persona": 1.7, "veicolo": 1.5, "muri": 1.8, "bici": 1.2, "animale": 0.6}
MOMENTI = [("MOMENTO 1: AUTO DAVANTI", "Asmile: frenata a 7,7 m, EMERGENZA a 3,0 m", "17:37:07", "17:37:10"),
           ("MOMENTO 2: MURO IN CURVA", "Asmile: EMERGENZA a 2,0 m", "17:37:26", "17:37:28")]

def _txt(img, s, p, sc=0.7, c=(255, 255, 255), th=2, fondo=True):
    if fondo:
        (w, h), b = cv2.getTextSize(s, cv2.FONT_HERSHEY_SIMPLEX, sc, th)
        x, y = p; sub = img[max(y - h - 4, 0):y + b + 2, max(x - 4, 0):x + w + 4]
        sub[:] = (sub * 0.35).astype(np.uint8)
    cv2.putText(img, s, p, cv2.FONT_HERSHEY_SIMPLEX, sc, c, th, cv2.LINE_AA)
txt = _txt

def main():
    fr = [r for r in csv.DictReader(open(f"{SD}/moto_45_324_frames_right.csv"))]
    tms = [int(r["t_ms"]) for r in fr]
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", f"{SD}/moto_45_324_right.h264",
                          "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    vw = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{OW}x{OH + PH}", "-r", "15", "-i", "-", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    js = 0; hist = []
    for i, t in enumerate(tms):
        b = p.stdout.read(1024000)
        if len(b) < 1024000: break
        if MAXF and i >= MAXF: break
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        # corridoio aggiornato coi sensori fino a t
        while js < len(S["t_ms"]) and S["t_ms"][js] <= t:
            vv = float(np.interp(S["t_ms"][js], Lt, L["v_enc"]))
            try: cor.update(S["t_ms"][js] / 1000.0, cor.centro, vv, S["imu_gz_dps"][js]); cor.orizzonte = 15.0  # zeri sterzo da rifare (04/12): curva solo dal giroscopio
            except Exception: pass
            js += 1
        if i < SKIP:
            continue
        rif = ing(g, "rif"); cls = seg.run(None, {nin: rif[None, None].astype(np.float32)})[0][0].astype(np.uint8)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        c2 = cv2.resize(cls, (OW, OH), interpolation=cv2.INTER_NEAREST)
        over = base.copy(); m = HAS[c2]; over[m] = LUT[c2][m]
        cv2.addWeighted(over, 0.4, base, 0.6, 0, dst=base)
        st = STRADA[c2].astype(np.uint8); cs, _ = cv2.findContours(st, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(base, cs, -1, (60, 200, 60), 2)
        # corridoio 1,30 m
        try:
            pol = cor.poligono_immagine(K, PITCH, HC)
            if len(pol):
                pts = np.array([disp(u, v) for u, v in pol], np.int32)
                ov = base.copy(); cv2.fillPoly(ov, [pts], (0, 140, 255)); cv2.addWeighted(ov, 0.18, base, 0.82, 0, dst=base)
                cv2.polylines(base, [pts], True, (0, 140, 255), 2, cv2.LINE_AA)
        except Exception:
            pass
        # decisione di bordo valida in t (l'ultima con t_ms <= t)
        j = bisect.bisect_right(tD, t) - 1
        d = DEC[j] if j >= 0 and t - DEC[j]["t_ms"] < 1000 else None
        if d:
            for o in d.get("oggetti", []):
                if not o.get("tenuto") or o["d"] > 20: continue
                a = proj(o["xr0"], o["d"]); bq = proj(o["xr1"], o["d"]); tp = proj(o["xr0"], o["d"], H_OGG.get(o["classe"], 1.0))
                if not (a and bq and tp): continue
                dentro = o["xr1"] > -0.65 and o["xr0"] < 0.65
                col = (0, 0, 255) if dentro else (255, 255, 255)
                x1, x2 = int(min(a[0], bq[0])) - 4, int(max(a[0], bq[0])) + 4; yb, yt = int(a[1]), int(tp[1])
                cv2.rectangle(base, (x1, yt), (x2, yb), col, 3 if dentro else 1)
                txt(base, f"{o['classe']} {o['d']:.1f} m", (x1, max(yt - 8, 20)), 0.65, col, 2)
        # velocita' e decel Daniele
        v = float(np.interp(t, Lt, L["v_enc"])); dd = float(np.interp(t, Lt, decs))
        fd = bool(dan[min(np.searchsorted(Lt, t), len(dan) - 1)])
        az = d["azione"] if d else "niente"; colz = COL.get(az, (200, 200, 200))
        jf = bisect.bisect_right(tF, t) - 1; fq = FREL[jf] if jf >= 0 else None
        a_req = (fq or {}).get("a_voluta") or (d["decel"] if d else 0) or 0
        hist.append((t, a_req, dd, colz)); hist[:] = [h for h in hist if t - h[0] <= 10000]
        # banda del momento
        hh = ora(t, 0)
        for tit, sub, a0, a1 in MOMENTI:
            if a0 <= hh <= a1 or (a0 > hh and (datetime.datetime.strptime(a0, "%H:%M:%S") - datetime.datetime.strptime(hh, "%H:%M:%S")).seconds <= 2):
                cv2.rectangle(base, (0, 0), (OW, 70), (0, 0, 120), -1)
                txt(base, tit, (20, 32), 1.0, (255, 255, 255), 2); txt(base, sub, (20, 60), 0.7, (200, 230, 255), 2)
        txt(base, ora(t), (OW - 190, OH - 18), 0.8)
        txt(base, "camera sinistra (riferimento) - segmentazione s4m - corridoio 1,30 m", (14, OH - 18), 0.55, (220, 220, 220), 1)
        # pannello
        P = np.full((PH, OW, 3), 25, np.uint8); pt = lambda *a, **k: _txt(*a, fondo=False, **k)
        cv2.rectangle(P, (0, 0), (OW, 8), colz, -1)
        pt(P, "ASMILE A BORDO:", (16, 48), 0.8, (220, 220, 220), 2)
        pt(P, NOMI.get(az, az.upper()) + (f"  [{d['regola']}]" if d and d["regola"] != "-" else ""), (250, 52), 1.4, colz, 3)
        mot = (d["motivo"] if d else "")
        pt(P, mot[:95], (16, 95), 0.75, (255, 255, 255), 2)
        if fq and fq.get("livello"):
            pt(P, f"richiesta al freno: {fq['livello']}  decel {a_req:.1f} m/s2", (16, 135), 0.75, colz, 2)
        else:
            pt(P, "richiesta al freno: nessuna", (16, 135), 0.75, (160, 160, 160), 2)
        pt(P, "(freno NON collegato in questo giro: richieste solo registrate)", (16, 162), 0.5, (150, 150, 150), 1)
        # sterzo ombra
        pt(P, "sterzo (ombra):", (16, 205), 0.7, (220, 220, 220), 2)
        if d and d.get("sterzo_lato"):
            sgn = -1 if d["sterzo_lato"] == "sx" else 1; L_ = int(40 + 200 * min(d["sterzo_m"], 0.6))
            cx_ = 470; cv2.arrowedLine(P, (cx_, 198), (cx_ + sgn * L_, 198), (255, 200, 0), 6, tipLength=0.3)
            pt(P, f"{d['sterzo_lato']} {d['sterzo_m']:.2f} m", (740, 205), 0.7, (255, 200, 0), 2)
        else:
            pt(P, "dritto", (230, 205), 0.7, (160, 160, 160), 2)
        # Daniele
        pt(P, f"{v * 3.6:4.1f} km/h", (16, 270), 1.2, (255, 255, 255), 3)
        pt(P, f"decel Daniele {dd:+.1f} m/s2", (230, 268), 0.75, (255, 255, 255), 2)
        if fd:
            cv2.rectangle(P, (530, 238), (780, 282), (0, 0, 200), -1); pt(P, "DANIELE FRENA", (545, 270), 0.9, (255, 255, 255), 2)
        # striscia 10 s
        gx0, gy0, gw, gh = 820, 120, 440, 170
        cv2.rectangle(P, (gx0, gy0), (gx0 + gw, gy0 + gh), (60, 60, 60), 1)
        pt(P, "ultimi 10 s: richiesta Asmile (colore) / decel Daniele (bianco)", (gx0 - 10, gy0 - 10), 0.42, (200, 200, 200), 1)
        ys = lambda a: int(gy0 + gh - min(max(a, 0), 3.0) / 3.0 * gh)
        for a_ in (1, 2):
            cv2.line(P, (gx0, ys(a_)), (gx0 + gw, ys(a_)), (50, 50, 50), 1); cv2.putText(P, f"{a_}", (gx0 + gw + 4, ys(a_) + 4), 0, 0.4, (150, 150, 150), 1)
        prev = None
        for h in hist:
            x = int(gx0 + gw - (t - h[0]) / 10000 * gw)
            cv2.line(P, (x, gy0 + gh), (x, ys(h[1])), h[3], 1)
            if prev: cv2.line(P, prev, (x, ys(h[2])), (255, 255, 255), 2)
            prev = (x, ys(h[2]))
        vw.stdin.write(np.vstack([base, P]).tobytes())
        if i % 300 == 0: print(i, ora(t), flush=True)
    vw.stdin.close(); vw.wait(); p.kill()
    print("FATTO", OUT, flush=True)

if __name__ == "__main__":
    main()
