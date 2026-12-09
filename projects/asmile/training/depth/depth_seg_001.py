#!/usr/bin/env python3
"""
depth_seg_001.py — asmile #001: depth stereo RETTIFICATA + segmentazione SAM 3 con distanza per oggetto (2026-11-09).
SOLO #001 (2 OV9281 separate). Calib: logger/depth/calib_asmile-001.json. Nessun dato/calib del logger.

Convenzioni (da calib_001_20261109): order RL -> immagine "sinistra" della calib = file *_right (fisicamente SINISTRA),
"destra" = file *_left (fisicamente destra). Rettifica = stereo_common.Calib.rectify() (stessa del banco fisso).
Z = f_rect * B / d, f_rect=1312.49 px (P1), B=0.2 m, d0=0.

Sottocomandi
  run      segmenta (SAM 3) + SGBM rettificato; per ogni oggetto Z = mediana robusta della disparita' sulla maschera;
           scrive objects_*.csv + fuso_*.mp4 (maschere + etichetta "classe  X.X m" + lista a lato)
  banco    rifa il banco fisso (soste 1..15 m, sessione 093216) con la pipeline vera (SGBM rettificato)
  analizza test in movimento (oggetti statici: Z vs distanza percorsa dall'encoder ruota) + bordi
Uso: ~/.asmile_depth_venv/bin/python training/depth/depth_seg_001.py run --start 4500 --n 2700 ...
"""
import argparse, csv, json, os, pickle, subprocess, sys, time
from collections import defaultdict
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
sys.path.insert(0, os.path.join(ROOT, "training", "segmentation"))
from stereo_common import Calib  # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

W, H, B = 1280, 800, 0.2
CALIB = os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json")
LOGS = os.path.join(ROOT, "asmile-loggers", "asmile-001")
M_PER_COUNT = 2.1219e-5


def gray_frames(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-framerate", "15", "-i", path, "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(W * H)
        if len(buf) < W * H:
            p.kill(); return
        yield np.frombuffer(buf, np.uint8).reshape(H, W)


class Rect:
    def __init__(self, calib=CALIB):
        self.c = Calib.load(calib)
        self.r = self.c.rectify()
        self.f = self.r["focal_px"]
        self.cx, self.cy = self.r["P1"][0, 2], self.r["P1"][1, 2]
        self.sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=288, blockSize=7, P1=8 * 49, P2=32 * 49,
                                          disp12MaxDiff=1, uniquenessRatio=8, speckleWindowSize=150, speckleRange=2,
                                          preFilterCap=31, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)

    def __call__(self, Lraw, Rraw):
        L = cv2.remap(Lraw, self.r["m1x"], self.r["m1y"], cv2.INTER_LINEAR)
        R = cv2.remap(Rraw, self.r["m2x"], self.r["m2y"], cv2.INTER_LINEAR)
        return L, R

    def disparity(self, L, R):
        return self.sgbm.compute(L, R).astype(np.float32) / 16.0      # <=0 invalido

    def rect_pt(self, p):
        return cv2.undistortPoints(np.asarray(p, np.float64).reshape(-1, 1, 2), self.c.K1, self.c.d1,
                                   R=self.r["R1"], P=self.r["P1"]).reshape(-1, 2)

    def Z(self, d):
        return self.f * B / d


THIN_W = 25                             # larghezza media maschera (px) sotto cui l'oggetto e' 'sottile' (palo)
THIN_MIN_FRAC, THIN_MIN_W = 0.5, 10     # oggetti sottili: frazione min di pixel con disparita' valida, larghezza min (px)
EXTENDED = {"fence", "gate", "barrier", "bench", "railing"}      # oggetti estesi: conta il punto PIU' VICINO (Z basso)


def coherent_disp(v, kind):
    """Disparita' rappresentativa. kind: 'ext' = oggetto esteso (muro/recinzione): percentile 85 (punto piu' vicino);
    'thin' = sottile (palo): lo sfondo trapela nella maschera -> percentile 70; altrimenti MODA (picco dell'istogramma in
    scala log) + mediana dei pixel entro ±10% dal picco: scarta lo sfondo che la maschera si porta dietro (auto con sfondo)."""
    if kind == "ext":
        return float(np.percentile(v, 85)), v
    if kind == "thin":
        return float(np.percentile(v, 70)), v
    lv = np.log(v)
    if lv.max() - lv.min() < 0.05:
        return float(np.median(v)), v
    h, e = np.histogram(lv, bins=np.arange(lv.min(), lv.max() + 0.05, 0.05))
    if len(h) > 1:
        h = np.convolve(h, [1, 1, 1], "same")
    c = 0.5 * (e[h.argmax()] + e[min(h.argmax() + 1, len(e) - 1)])
    keep = v[np.abs(lv - c) < 0.10]
    return (float(np.median(keep)) if len(keep) >= 20 else float(np.median(v))), keep


# Vetrate: la stereo sul vetro misura i riflessi o l'interno. Daniele 26/11: "non misurare loro, misura appena a fianco
# il muro o lo spigolo dove sono inserite, quello piu' vicino". Classi con depth_affidabile=false in classi.json.
VETRO = {c["prompt"] for c in json.load(open(os.path.join(ROOT, "training", "segmentation", "classi.json")))["cose"]
         if c.get("depth_affidabile") is False}
CORNICE_PX = (4, 22)        # fascia attorno alla vetrata: da 4 px (bordo maschera impreciso) a 22 px fuori


def cornice_depth(rc, disp, mask, dmin=4.0, escludi=None):
    """Distanza di una vetrata dal muro/spigolo che la contiene: fasce a sinistra, destra e sopra la maschera (mai sotto:
    li' c'e' la strada, piu' vicina). Per ogni lato la disparita' coerente; vince il lato piu' vicino.
    escludi: maschera degli altri oggetti (auto, persone...) che coprono la cornice: non sono il muro."""
    ys, xs = np.nonzero(mask)
    x1, x2, y1, y2 = xs.min(), xs.max(), ys.min(), ys.max()
    a, b = CORNICE_PX
    anello = (cv2.dilate(mask, np.ones((2 * b + 1, 2 * b + 1), np.uint8)) > 0) & \
             ~(cv2.dilate(mask, np.ones((2 * a + 1, 2 * a + 1), np.uint8)) > 0)
    if escludi is not None:
        anello &= ~(escludi > 0)
    yy, xx = np.mgrid[:mask.shape[0], :mask.shape[1]]
    lati = {"sx": anello & (xx < x1 + a) & (yy <= y2), "dx": anello & (xx > x2 - a) & (yy <= y2),
            "sopra": anello & (yy < y1 + a)}
    def disp_di(m):
        v = disp[m]
        v = v[v > dmin]
        if len(v) < 30 or len(v) < 0.2 * m.sum():
            return None
        return coherent_disp(v, "mid") + (len(v), len(v) / m.sum())
    sopra = disp_di(lati["sopra"])
    best = None
    for nome, m in lati.items():
        r = disp_di(m)
        if r is None:
            continue
        d, keep, n, fr = r
        if nome != "sopra":
            # cornice vera = continua col muro sopra la vetrata vicino a quell'angolo; se il lato e' molto piu' vicino e'
            # qualcosa DAVANTI (spigolo del palazzo che sfioriamo, f3390 25/11), non dove la vetrata e' inserita
            xa = x1 if nome == "sx" else x2
            ang = disp_di(lati["sopra"] & (np.abs(xx - xa) < 60)) or sopra
            if ang is not None and d > 1.4 * ang[0]:
                continue
        if best is None or d > best[0]:
            q1, q3 = np.percentile(keep, [25, 75])
            best = (d, q1, q3, n, fr, nome)
    if best is None:
        return None
    d, q1, q3, n, fr, nome = best
    return rc.Z(d), rc.Z(q3), rc.Z(q1), int(n), fr


def mask_depth(rc, disp, mask, dmin=4.0, thin_frac=None, classe=None, width_px=None, altri=None):
    """Distanza di un oggetto dalla sua maschera (erosa 2 px). Ritorna (Z, Zp25, Zp75, n_valid, frac_valid).
    altri: maschera degli oggetti non-vetro del fotogramma (serve solo alle vetrate)."""
    if classe in VETRO:
        return cornice_depth(rc, disp, mask, dmin, escludi=altri)
    m = cv2.erode(mask, np.ones((5, 5), np.uint8)) > 0
    if m.sum() < 40:
        m = mask > 0
    v = disp[m]
    v = v[v > dmin]
    if len(v) < 30 or len(v) < 0.10 * m.sum():
        return None
    is_thin = (thin_frac is not None and thin_frac < 0.45) or (width_px is not None and width_px < THIN_W)
    kind = "ext" if classe in EXTENDED else "thin" if is_thin else "mid"
    if kind == "thin" and (len(v) / m.sum() < THIN_MIN_FRAC or (width_px is not None and width_px < THIN_MIN_W)):
        return None          # palo sottile: SGBM (blocco 7) non aggancia una barra <10 px -> disparita' = sfondo, meglio nessuna Z
    d, keep = coherent_disp(v, kind)
    q1, q3 = np.percentile(keep, [25, 75])
    return rc.Z(d), rc.Z(q3), rc.Z(q1), int(len(v)), len(v) / m.sum()


CAM_H = 0.828          # altezza camera #001, misurata col metro da Daniele 26/11
PITCH = np.radians(7.4)


def ground_vh(rc, disp):
    """Orizzonte del piano strada nel frame rettificato. Pendenza del piano NOTA dalla geometria (d_g = B (v-vh)/h_perp),
    si stima solo vh: per i pixel validi sotto riga 450, vh_i = v - d/a; la strada e' la moda."""
    a = B / (CAM_H * np.cos(PITCH))
    vs, us = np.nonzero(disp[450:, 200:1080] > 6)
    if len(vs) < 2000:
        return None
    d = disp[450:, 200:1080][vs, us]
    vh = (vs + 450) - d / a
    h, e = np.histogram(vh, bins=np.arange(-200, 700, 4))
    c = 0.5 * (e[h.argmax()] + e[h.argmax() + 1])
    return float(np.median(vh[np.abs(vh - c) < 12])), a


def obstacles(rc, disp, covered, corridor=4.5, zmin=2.0, zmax=15.0, hmin=0.12):
    """Strato 'ostacolo senza classe' (veto 1/3): pixel nel corridoio davanti con altezza sopra la strada >= hmin e
    non gia' coperti da maschere SAM. Altezza y = CAM_H (d - d_g)/d (d_g = disparita' della strada nella stessa riga).
    Ritorna lista (Z_m_p20, box, mask, h_med_m)."""
    g = ground_vh(rc, disp)
    if g is None:
        return []
    vh, a = g
    v = np.arange(H, dtype=np.float32)[:, None]
    dg = np.maximum(a * (v - vh), 0.1)
    valid = disp > 4
    Z = np.where(valid, rc.f * B / np.maximum(disp, 1e-3), 0)
    X = (np.arange(W, dtype=np.float32)[None, :] - rc.cx) * Z / rc.f
    y = CAM_H * (disp - dg) / np.maximum(disp, 1e-3)
    m = valid & (Z >= zmin) & (Z <= zmax) & (np.abs(X) <= corridor) & (y >= hmin + 2 * CAM_H / np.maximum(disp, 1.0)) & (y <= 3.0)
    m &= ~(covered > 0)
    m = m.astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for k in range(1, n):
        x0, y0, bw, bh, area = st[k]
        if area < 700:
            continue
        mk = (lab == k).astype(np.uint8)
        zz = Z[mk > 0]
        # coerenza: la nuvola deve stare in una fascia di Z stretta (un oggetto, non un pezzo di fondale)
        z20, z80 = np.percentile(zz, [20, 80])
        if z80 > 1.5 * z20 + 0.5:
            continue
        ys_, xs_ = np.nonzero(mk)
        base = ys_ >= np.percentile(ys_, 85)                       # la base deve poggiare a terra (no cornicioni/cavi)
        if float(np.median(y[ys_[base], xs_[base]])) > 0.5:
            continue
        out.append((float(z20), [int(x0), int(y0), int(x0 + bw), int(y0 + bh)], mk, float(np.median(y[mk > 0]))))
    return out


def enc_interp(t_lo, t_hi):
    """distanza cumulativa (m) dall'encoder ruota, interpolata a t_ms. Ritorna f(t_ms)."""
    T, Sc = [], []
    d = os.path.join(LOGS, "_sensors", "sensors")
    for f in sorted(os.listdir(d)):
        if f.startswith("sensors_20261109") and f.endswith(".csv"):
            for r in csv.DictReader(open(os.path.join(d, f))):
                t = float(r["t_ms"])
                if t_lo - 5000 <= t <= t_hi + 5000 and r["enc_wheel_cum"]:
                    T.append(t); Sc.append(float(r["enc_wheel_cum"]))
    o = np.argsort(T)
    t, s = np.array(T)[o], np.array(Sc)[o] * M_PER_COUNT
    return lambda x: np.interp(x, t, s)


def read_t(sess, cam):
    return [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(LOGS, sess, f"frames_{cam}.csv")))]


# ------------------------------------------------------------------ run
def label_img(img, x, y, big, small, col):
    (wb, hb), _ = cv2.getTextSize(big, cv2.FONT_HERSHEY_DUPLEX, 1.1, 2)
    (ws, hs), _ = cv2.getTextSize(small, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 1)
    tw, th = max(wb, ws) + 12, hb + hs + 18
    x = int(min(max(0, x), W - tw)); y = int(min(max(0, y), H - th))
    cv2.rectangle(img, (x, y), (x + tw, y + th), col, -1)
    cv2.rectangle(img, (x, y), (x + tw, y + th), (0, 0, 0), 1)
    cv2.putText(img, big, (x + 6, y + hb + 6), cv2.FONT_HERSHEY_DUPLEX, 1.1, (0, 0, 0), 2, cv2.LINE_AA)
    cv2.putText(img, small, (x + 6, y + th - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
    return (x, y, tw, th)


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1])); i = ix * iy
    return i / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i + 1e-9)


def zcol(Z, cls=None):
    if cls == "ostacolo":
        return (255, 0, 255)
    return (60, 60, 255) if Z < 4 else (0, 165, 255) if Z < 8 else (0, 220, 0)


def cmd_run(a):
    from seg_teacher_student import ThingsTeacher
    sess = a.session
    out = os.path.join(a.out)
    os.makedirs(out, exist_ok=True)
    rc = Rect()
    tL = read_t(sess, "right")                      # file right = fisicamente sinistra
    tag = a.tag
    teacher = ThingsTeacher(a.device)
    if teacher.kind == "sam3":
        teacher.pred.args.save = False
    vL = os.path.join(LOGS, f"{sess}_right.h264"); vR = os.path.join(LOGS, f"{sess}_left.h264")
    PW, S = 440, 0.8
    pw, ph = int(W * S), int(H * S)
    raw = os.path.join(out, f"fuso_{tag}_raw.mp4")
    vw = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), 15, (pw + PW, ph))
    fo = csv.writer(open(os.path.join(out, f"objects_{tag}.csv"), "w", newline=""))
    fo.writerow(["frame", "t_ms", "classe", "conf", "x1", "y1", "x2", "y2", "u_c", "v_c", "Z_m", "Z_p25", "Z_p75",
                 "n_valid", "frac_valid", "area_px"])
    enc = None
    cur, seen, total = [], defaultdict(int), defaultdict(float)
    t_sam = []
    end = a.start + a.n
    gl, gr = CS.zip_coppie(vL, vR), None   # 09/12 coppie per orario di scatto
    for i, (Lr, Rr) in enumerate(gl):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i < a.start:
            continue
        if i >= end:
            break
        L, R = rc(Lr, Rr)
        if (i - a.start) % a.step == 0:
            t0 = time.time()
            disp = rc.disparity(L, R)
            img3 = cv2.cvtColor(L, cv2.COLOR_GRAY2BGR)
            r = teacher(img3)
            t_sam.append(time.time() - t0)
            cur = []
            if r is not None and r.boxes is not None and len(r.boxes):
                order = np.argsort(-r.boxes.conf.cpu().numpy())
                keepk, kb = [], []
                for k in order:                                  # NMS tra classi: stesso oggetto con 2 nomi -> 1
                    bb = r.boxes.xyxy[k].tolist()
                    if all(iou(bb, o) < 0.7 for o in kb):
                        keepk.append(int(k)); kb.append(bb)
                names = __import__("seg_teacher_student").THINGS
                polys = r.masks.xy if r.masks is not None else []
                allb, allc, allf = r.boxes.xyxy.tolist(), r.boxes.cls.int().tolist(), r.boxes.conf.tolist()
                altri = np.zeros((H, W), np.uint8)       # oggetti non-vetro: non fanno da cornice alle vetrate
                for k in keepk:
                    if k < len(polys) and len(polys[k]) >= 3 and names[allc[k]] not in VETRO:
                        cv2.fillPoly(altri, [polys[k].astype(np.int32)], 1)
                for k in keepk:
                    b, c, cf = allb[k], allc[k], allf[k]
                    if k >= len(polys) or len(polys[k]) < 3:
                        continue
                    m = np.zeros((H, W), np.uint8)
                    cv2.fillPoly(m, [polys[k].astype(np.int32)], 1)
                    bw, bh = max(1, b[2] - b[0]), max(1, b[3] - b[1])
                    md = mask_depth(rc, disp, m, thin_frac=float(m.sum()) / (bw * bh), classe=names[c], width_px=float(m.sum()) / bh,
                                    altri=altri)
                    ys, xs = np.nonzero(m)
                    row = [i, tL[i], names[c], round(cf, 3), *[int(v) for v in b], int(xs.mean()), int(ys.mean())]
                    if md and md[0] <= a.zmax and cf >= 0.5 and md[3] >= 150:
                        row += [round(md[0], 2), round(md[1], 2), round(md[2], 2), md[3], round(md[4], 2)]
                        cur.append((names[c], cf, polys[k], md[0], b, m))
                    elif md:
                        row += [round(md[0], 2), round(md[1], 2), round(md[2], 2), md[3], round(md[4], 2)]
                    else:
                        row += [None, None, None, 0, 0]
                    row += [int(m.sum())]
                    fo.writerow(row)
                    seen[names[c]] += 1
            covered = np.zeros((H, W), np.uint8)
            for o in cur:
                covered |= cv2.dilate(o[5], np.ones((15, 15), np.uint8))
            for z, bx, mk, hh in obstacles(rc, disp, covered):       # strato "ostacolo senza classe" dalla disparita' densa
                ys, xs = np.nonzero(mk)
                fo.writerow([i, tL[i], "ostacolo", 1.0, *bx, int(xs.mean()), int(ys.mean()), round(z, 2), None, None,
                             int(len(xs)), 1.0, int(len(xs))])
                cnts, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                poly = max(cnts, key=cv2.contourArea).reshape(-1, 2).astype(np.float32)
                cur.append(("ostacolo", 1.0, poly, z, bx, mk))
                seen["ostacolo"] += 1
            if i % 150 == 0:
                print(f"frame {i}  {1000*np.mean(t_sam[-20:]):.0f} ms/passata  oggetti {len(cur)}", flush=True)
        img = cv2.cvtColor(L, cv2.COLOR_GRAY2BGR)
        ov = img.copy()
        for cls, cf, poly, Z, b, m in cur:
            ov[m > 0] = zcol(Z, cls)
        img = cv2.addWeighted(img, 0.6, ov, 0.4, 0)
        placed = []
        for cls, cf, poly, Z, b, m in sorted(cur, key=lambda o: -o[3]):     # i vicini sopra i lontani
            col = zcol(Z, cls)
            cv2.polylines(img, [poly.astype(np.int32)], True, col, 2)
            placed.append(label_img(img, b[0], b[1] - 44, f"{Z:.1f} m", (f"{cls} (senza classe)" if cls == "ostacolo" else f"{cls} {cf:.2f}"), col))
        cv2.putText(img, f"#001 depth stereo rettificata | f={i} t={tL[i]/1000:.1f}s", (10, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2)
        panel = np.zeros((ph, PW, 3), np.uint8)
        y = 24
        cv2.putText(panel, "OGGETTI (vicini prima)", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        for cls, cf, poly, Z, b, m in sorted(cur, key=lambda o: o[3])[:16]:
            y += 24
            cv2.rectangle(panel, (10, y - 14), (24, y), zcol(Z, cls), -1)
            cv2.putText(panel, f"{Z:5.1f} m  {cls}  ({cf:.2f})", (32, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55,
                        (230, 230, 230), 1)
        y = ph - 60 - 18 * min(len(seen), 8)
        cv2.putText(panel, "visti finora (rilevazioni)", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 160, 160), 1)
        for cls, n in sorted(seen.items(), key=lambda x: -x[1])[:8]:
            y += 18
            cv2.putText(panel, f"{cls}: {n}", (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (160, 160, 160), 1)
        cv2.putText(panel, "Z = mediana disparita' su maschera, calib 2026-11-09", (10, ph - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, (120, 120, 120), 1)
        vw.write(np.hstack([cv2.resize(img, (pw, ph)), panel]))
    vw.release()
    dst = os.path.join(out, f"fuso_{tag}.mp4")
    if subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p",
                       dst]).returncode == 0:
        os.remove(raw)
    json.dump(dict(sess=sess, start=a.start, n=a.n, step=a.step, teacher=teacher.kind,
                   ms_per_pass=round(1000 * float(np.median(t_sam)), 0), detections=dict(seen)),
              open(os.path.join(out, f"summary_{tag}.json"), "w"), indent=1)
    print("fatto", dst)


# ------------------------------------------------------------------ banco fisso
def cmd_banco(a):
    rc = Rect()
    M = pickle.load(open(a.meas, "rb"))
    sess = "session_20261109_093216"
    tL = read_t(sess, "right")
    want = {}
    for mi, m in enumerate(M):
        for t, ok in zip(m["t"], m["ok"]):
            if ok:
                want.setdefault(int(round(t * 15)), []).append(mi)
    gl = CS.zip_coppie(os.path.join(LOGS, f"{sess}_right.h264"), os.path.join(LOGS, f"{sess}_left.h264")); gr = None   # 09/12 coppie per orario di scatto
    res = defaultdict(list)
    last = max(want)
    for i, (Lr, Rr) in enumerate(gl):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i > last:
            break
        if i not in want:
            continue
        L, R = rc(Lr, Rr)
        disp = rc.disparity(L, R)
        for mi in want[i]:
            m = M[mi]
            k = list(m["t"]).index(next(t for t in m["t"] if int(round(t * 15)) == i))
            u = rc.rect_pt(m["b1"][k])[0]
            Z0 = m["Z"]
            hw = max(6, int(0.10 * rc.f / Z0))             # +-10 cm attorno al punto del tabellone
            x0, x1, y0, y1 = int(u[0]) - hw, int(u[0]) + hw, int(u[1]) - hw, int(u[1]) + hw
            v = disp[max(0, y0):y1, max(0, x0):x1]
            v = v[v > 4]
            if len(v) >= 20:
                res[mi].append((float(np.median(v)), len(v)))
    rows = []
    for mi, m in enumerate(M):
        if not res[mi]:
            rows.append(dict(Z_m=m["Z"], Z_sgbm_m=None)); continue
        d = np.array([r[0] for r in res[mi]])
        Z = rc.Z(float(np.median(d)))
        rows.append(dict(Z_m=m["Z"], role="verifica" if m["Z"] in (4, 6, 8, 12) else "fit", n_frames=len(d),
                         d_med_px=round(float(np.median(d)), 2), Z_sgbm_m=round(Z, 3),
                         err_pct=round(100 * (Z - m["Z"]) / m["Z"], 2)))
        print(rows[-1])
    json.dump(rows, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run"); r.add_argument("--session", default="session_20261109_094146")
    r.add_argument("--start", type=int, default=4500); r.add_argument("--n", type=int, default=2700)
    r.add_argument("--step", type=int, default=3); r.add_argument("--device", default="mps")
    r.add_argument("--tag", default="clip"); r.add_argument("--zmax", type=float, default=30.0); r.add_argument("--out", default=os.path.join(HERE, "out_20261109"))
    b = sp.add_parser("banco"); b.add_argument("--meas", required=True)
    b.add_argument("--out", default=os.path.join(HERE, "out_20261109", "banco_sgbm.json"))
    a = ap.parse_args()
    {"run": cmd_run, "banco": cmd_banco}[a.cmd](a)
