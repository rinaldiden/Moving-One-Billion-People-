#!/usr/bin/env python3
"""video_linea_tesla.py — le linee "come la retrocamera Tesla" sul video di #001, ricalcolate a OGNI fotogramma (15 fps).
Daniele 05/12. Sulla camera di riferimento m1 (*_right.h264) rettificata con la calib della SUA epoca, proiezione sul piano strada
con altezza camera 0,828 m (metro) e pitch del montaggio (config/montaggio_camera_001*.json), come corridoio.py poligono_immagine:
  VERDE   = linea Tesla pura: corridoio 1,30 m sull'ARCO della curvatura di sterzo di ADESSO (tabella encoder -> curvatura misurata)
  ARANCIO = la variante migliore misurata (risultati_linea_tesla.json, scelta con --variante), fascia piena trasparente
  AZZURRO = il percorso VERO poi fatto (ruota + giroscopio): centro e bordi 1,30 m
  GRIGIO  = il corridoio di oggi (pi/autonomous/corridoio.py) sottile
Tratti scelti in automatico: i 2 x --durata s con piu' curva (verita') nella sessione.
Uscita: asmile-loggers/_corridoio_realtime/<sessione>.mp4 (resta sul Mac, mai su git).
Decodifica h264 = CPU (nice); farla solo quando l'MPS e' libero (regola Mac).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/video_linea_tesla.py --sessione session_20261203_171330
"""
import argparse, csv, json, math, os, subprocess, sys
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "training", "perception_pipeline")):
    sys.path.insert(0, p)
import prove_corridoio as PC                                                    # noqa: E402
from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, carica_calib, tabella_misurata   # noqa: E402
from corridoio import Corridoio                                                 # noqa: E402
from stereo_common import Calib                                                 # noqa: E402
from montaggio import epoca_sessione                                            # noqa: E402

OUTD = os.path.join(ASM, "asmile-loggers", "_corridoio_realtime")
INV = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
VERDE, ARANCIO, AZZURRO, GRIGIO = (60, 220, 60), (0, 150, 255), (255, 200, 60), (170, 170, 170)


def proietta(Z, X, K, pitch, h):
    zc = Z * math.cos(pitch) + h * math.sin(pitch); yc = h * math.cos(pitch) - Z * math.sin(pitch)
    ok = (zc > 0.1) & (yc > 0) & np.isfinite(X)
    return np.stack([K[0, 0] * X / zc + K[0, 2], K[1, 1] * yc / zc + K[1, 2]], 1)[ok]


def bordi_img(Zs, xc, K, pitch, h, hw=0.65):
    return proietta(Zs, xc - hw, K, pitch, h), proietta(Zs, xc + hw, K, pitch, h)


def tratti(D, t_lo, t_hi, durata, n=2):
    """finestre di 'durata' s con piu' curva vera (|imbardata| media con ruota > 1 m/s) dentro [t_lo, t_hi]."""
    t = D["t"]; m = (t >= t_lo) & (t <= t_hi)
    sc = np.where(m & (D["v"] > 1.0), np.abs(D["yaw"]), 0.0); c = np.concatenate([[0], np.cumsum(sc)])
    out = []
    for _ in range(n):
        best = None
        for a in np.arange(t_lo, t_hi - durata, 1.0):
            if any(not (a + durata <= x or a >= y) for x, y in out):
                continue
            i0, i1 = np.searchsorted(t, a), np.searchsorted(t, a + durata); s = c[i1] - c[i0]
            if best is None or s > best[0]:
                best = (s, a)
        if best:
            out.append((best[1], best[1] + durata))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione", required=True); ap.add_argument("--durata", type=float, default=35.0)
    ap.add_argument("--inizio-s", type=float, default=None, help="tratto unico forzato: secondi dall'inizio del video (prova veloce)")
    ap.add_argument("--uscita", default=None); ap.add_argument("--png", default=None, help="salva anche il fotogramma centrale")
    ap.add_argument("--variante", default=None, help="nome in risultati_linea_tesla.json (default: la migliore a 10 m sulla prova)")
    a = ap.parse_args()
    inv = {r["sessione"]: r for r in csv.DictReader(open(INV))}; r = inv[a.sessione]
    sd = os.path.join(ASM, r["dir"]); vid = os.path.join(ASM, r["video"])
    ep = epoca_sessione(sd)
    if not ep:
        raise SystemExit("epoca camere non trovata: non disegno con una calib a caso")
    cal = Calib.load(ep["calib"]); R = cal.rectify(); K = R["P1"][:3, :3].copy()
    mont = json.load(open(ep["montaggio"])); pitch = math.radians(mont["pitch_deg"]); h = 0.828
    D = PC.prepara(PC.carica(os.path.join(ASM, r["sensori"])))
    RIS = json.load(open(os.path.join(HERE, "risultati_linea_tesla.json")))
    if a.variante is None:
        cand = {k: v["prova_165633"]["lat_10m_cm"][0] for k, v in RIS["risultati"].items() if k.startswith("T")}
        a.variante = min(cand, key=cand.get)
    par_best = dict(PARAMETRI, **{k: (float("inf") if v == "inf" else v) for k, v in RIS["varianti"][a.variante].items()})
    tab, cs = tabella_misurata(); par_best.update(tabella_passi_k=tab, centro_scostamento_passi=cs)
    par_tesla = dict(PARAMETRI, fonte="sterzo", finestra_s=0.02, clotoide=False, L_decadimento_m=float("inf"), tabella_passi_k=tab, centro_scostamento_passi=cs)
    cal_st = carica_calib()
    tR = []
    for x in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))):
        try:
            tR.append(int(x["t_ms"]))
        except (TypeError, ValueError):
            break
    tR = np.array(tR) / 1000.0
    win = [(tR[0] + a.inizio_s, tR[0] + a.inizio_s + a.durata)] if a.inizio_s is not None else \
        tratti(D, max(tR[0], D["t"][0]) + 5, min(tR[-1], D["t"][-1]) - 15, a.durata)
    print(f"{a.sessione}: variante {a.variante}, tratti {[(round(x - tR[0]), round(y - tR[0])) for x, y in win]} s dall'inizio video", flush=True)
    os.makedirs(OUTD, exist_ok=True); out = a.uscita or os.path.join(OUTD, f"{a.sessione}.mp4")
    W, H = 1280, 800
    enc = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "15",
                            "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    dec = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-threads", "2", "-f", "h264", "-i", vid, "-fps_mode", "passthrough",
                            "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    cb, ct, ca = CorridoioDueLetture(cal_st, params=par_best), CorridoioDueLetture(cal_st, params=par_tesla), Corridoio("asmile-001", calib=cal_st)
    j = 0; n = 0; Zs = np.geomspace(1.0, 15.0, 48); scritti = 0
    try:
        while True:
            b = dec.stdout.read(W * H)
            if len(b) < W * H or n >= len(tR):
                break
            tf = tR[n]; n += 1
            # sensori fino all'istante del fotogramma (causale)
            while j < len(D["t"]) and D["t"][j] <= tf:
                cb.update(D["t"][j], D["st"][j], D["cum"][j], D["gz"][j]); ct.update(D["t"][j], D["st"][j], D["cum"][j], D["gz"][j])
                ca.update(D["t"][j], D["st"][j], D["v"][j], D["gz"][j]); j += 1
            if not any(x <= tf <= y for x, y in win):
                if tf > win[-1][1]:
                    break
                continue
            g = np.frombuffer(b, np.uint8).reshape(H, W)
            img = cv2.cvtColor(cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR), cv2.COLOR_GRAY2BGR)
            ov = img.copy()
            # vero
            i = max(j - 1, 0); xv = np.interp(Zs, PC.ZG, PC.vero(D, i), right=np.nan)
            # migliore (fascia piena)
            l, rr = bordi_img(Zs, cb.x_percorso(Zs), K, pitch, h)
            if len(l) > 1 and len(rr) > 1:
                cv2.fillPoly(ov, [np.concatenate([l, rr[::-1]]).astype(np.int32)], ARANCIO)
            img = cv2.addWeighted(ov, 0.28, img, 0.72, 0)
            # oggi (grigio sottile)
            xa = ca.x_percorso(Zs)
            for e in bordi_img(Zs, xa, K, pitch, h):
                if len(e) > 1: cv2.polylines(img, [e.astype(np.int32)], False, GRIGIO, 1, cv2.LINE_AA)
            # Tesla pura (verde)
            for e in bordi_img(Zs, ct.x_percorso(Zs), K, pitch, h):
                if len(e) > 1: cv2.polylines(img, [e.astype(np.int32)], False, VERDE, 3, cv2.LINE_AA)
            for zt in (2.5, 5.0, 10.0):                          # tacche di distanza come le linee trasversali della retrocamera
                xt = float(ct.x_percorso(np.array([zt]))[0])
                pq = proietta(np.array([zt, zt]), np.array([xt - 0.65, xt + 0.65]), K, pitch, h)
                if len(pq) == 2: cv2.line(img, tuple(pq[0].astype(int)), tuple(pq[1].astype(int)), VERDE, 1, cv2.LINE_AA)
            # vero (azzurro)
            c_ = proietta(Zs, xv, K, pitch, h)
            if len(c_) > 1: cv2.polylines(img, [c_.astype(np.int32)], False, AZZURRO, 2, cv2.LINE_AA)
            for e in bordi_img(Zs, xv, K, pitch, h):
                if len(e) > 1: cv2.polylines(img, [e.astype(np.int32)], False, AZZURRO, 1, cv2.LINE_AA)
            s = ct.stato(); kk = s["k0"]
            raggio = f"{1 / abs(kk):.1f} m {'dx' if kk > 0 else 'sx'}" if abs(kk) > 0.005 else "dritto"
            txt = [f"{a.sessione}  t {tf - tR[0]:.1f} s   v {s['v'] * 3.6:.1f} km/h   sterzo {s['angolo_sterzo_deg']:+.1f} gradi colonna   raggio {raggio}",
                   "VERDE linea Tesla (solo sterzo, arco)   ARANCIO " + a.variante[:38] + "   AZZURRO percorso vero   GRIGIO oggi"]
            cv2.rectangle(img, (0, 0), (W, 60), (0, 0, 0), -1)
            for q, tx in enumerate(txt):
                cv2.putText(img, tx, (12, 24 + 24 * q), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
            enc.stdin.write(img.tobytes()); scritti += 1
            if a.png and scritti == int(a.durata * 7.5):
                cv2.imwrite(a.png, img)
    finally:
        dec.kill(); enc.stdin.close(); enc.wait()
    print(f"FATTO {out}: {scritti} fotogrammi", flush=True)


if __name__ == "__main__":
    main()
