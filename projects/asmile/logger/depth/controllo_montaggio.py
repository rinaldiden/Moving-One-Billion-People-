#!/usr/bin/env python3
"""
controllo_montaggio.py - CONTROLLO DEL MONTAGGIO dopo il primo giro di un logger nuovo (Daniele 08/12: "cosi' abbiamo il controllo quando montiamo e testiamo il logger3").

Da un giro (coppie A/B) calcola SENZA metro ne' marker posati:
  1. il dy IN CORSA sui punti naturali (pitch, roll, ty, tz dello scarto verticale; dy per zona su fotogrammi MAI usati nella stima);
  2. le TARGHE (rilevatore YOLO + raffinamento sub-pixel dei 4 angoli, vedi targhe.py): per ogni targa distinta altezza/larghezza in px nelle due camere e
     disparita' del centro e dei bordi; l'ALTEZZA 110 mm (IT/UE/CH) e' il riferimento, la larghezza solo se il rapporto identifica il tipo;
  3. dalle targhe: SCALA (baseline) e d0/yaw con incertezza (bootstrap sulle targhe), numero di targhe usate, e il confronto con la calibrazione IN USO.
Verdetto VERDE / ROSSO (ROSSO include "targhe insufficienti": non si certifica quello che non si misura).

SOGLIE PRE-REGISTRATE (08/12, prima delle prove):
  - targhe distinte (tracce) >= 8 per scala+d0 liberi; >= 3 per il solo d0 con baseline fissata;
  - d0: VERDE se |d0| <= max(0,5 px, 2 sigma) e sigma_d0 <= 0,6 px;
  - scala: VERDE se |B_targhe/B_in_uso - 1| <= max(3%, 2 sigma) e sigma <= 8%;
  - dy: VERDE se |pitch|,|roll| residui <= 0,10 gradi e dy robusto <= 1,0 px nelle zone con dati (altrimenti ROSSO "correggibile in corsa");
  - scartate: quadrate, inclinate > 10 gradi, sfocate (bordo > 2,6 px), piccole (h < 11 px o w < 45 px); |dy| fra A e B dopo la correzione > 3 px.
V2 (08/12, --metodo sam, default): maschera SAM 3 (prompt = riquadro YOLO) + quad sub-pixel + LARGHEZZA. d = (B/W_i) w + d0 su tutte le osservazioni (peso 1/n per traccia: la targa conta una volta,
  il rumore per fotogramma si media); tipo W_i = 520 (IT/UE) o 500 (CH) come variabile con miscela a due componenti sul rapporto w/h (forbice tutto-IT / tutto-CH = bias sistematico +-2% se meta' CH);
  solo targhe vicine (3-10 m) e frontali (rapporto 4,3-5,0), tracce con >= 3 osservazioni. SOGLIA PRE-REGISTRATA: baseline entro +-1% dalla calibrazione verde con >= 8 targhe distinte su un giro.
PRIVACY: nessuna immagine/ritaglio/OCR di targhe salvata; l'uscita contiene solo misure geometriche. Niente IP.

Uso (logger nuovo):  controllo_montaggio.py --unita logger03 --dir <cartella con clip_*_A_*.h264 e clip_*_B_*.h264> --baseline-mm 150 --out controllo_logger03.json
      (senza --calib: parte dalla lente tipica del modello + baseline di progetto, cioe' il nominale di un set nuovo)
Uso (verifica su un'unita' con calib verde):  controllo_montaggio.py --unita asmile-001 --sessione-dir <session_..> --calib calib_asmile-001.20261202.json --out ...
Python: ~/.asmile_depth_venv/bin/python (OpenCV 5.0; gate._undist compatibile 4.13).
"""
import argparse
import csv
import glob
import json
import os
import subprocess
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "calib_rock"))
from stereo_common import Calib  # noqa: E402
import targhe as T  # noqa: E402
import targhe_sam as TS  # noqa: E402
import targhe_3d as T3  # noqa: E402
import nuovo_online as NO  # noqa: E402
import nuovo_acquisisci as NA  # noqa: E402

W, H = 1280, 800
H_TARGA_MM = 110.0
SOGLIE = dict(n_scala=8, n_d0=3, d0_px=0.5, d0_sigma_max=0.6, scala=0.03, scala_sigma_max=0.08, rot_deg=0.10, dy_px=1.0)
TIPICO = os.path.join(HERE, "calib_rock", "calib_TIPICO_OV9281_NESSUNA_UNITA.json")


# ---------------------------------------------------------------------------------------------- sorgenti di coppie A (sx fisica) / B (dx fisica)
def _gray_stream(path):
    p = subprocess.Popen(["ffmpeg", "-v", "quiet", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    try:
        while True:
            b = p.stdout.read(W * H)
            if len(b) < W * H:
                break
            yield np.frombuffer(b, np.uint8).reshape(H, W)
    finally:
        p.kill()


def coppie_npy(d, stride):
    fs = sorted(glob.glob(os.path.join(d, "*_A.npy")))[::stride]
    for f in fs:
        fb = f.replace("_A.npy", "_B.npy")
        if os.path.exists(fb):
            yield int(os.path.basename(f)[:6]), np.load(f), np.load(fb)


def coppie_001(sd, stride, scambia=True):
    """#001: due file separati (left/right) con frames_*.csv; il file 'left' e' la camera fisicamente DESTRA (ordine RL): A = file right, B = file left.
    Coppie per sensor_ts piu' vicino (dt ~ 0 ms)."""
    base = sd
    nome = os.path.basename(base.rstrip("/"))
    fl, fr = base.rstrip("/") + "_left.h264", base.rstrip("/") + "_right.h264"
    tl = np.array([int(r["sensor_ts_ns"]) for r in csv.DictReader(open(os.path.join(base, "frames_left.csv")))]) / 1e6
    tr = np.array([int(r["sensor_ts_ns"]) for r in csv.DictReader(open(os.path.join(base, "frames_right.csv")))]) / 1e6
    fileA, fileB, tA, tB = (fr, fl, tr, tl) if scambia else (fl, fr, tl, tr)
    j = np.clip(np.searchsorted(tB, tA), 1, len(tB) - 1)
    near = np.where(np.abs(tB[j] - tA) < np.abs(tB[j - 1] - tA), j, j - 1)
    sa, sb = _gray_stream(fileA), _gray_stream(fileB)
    ib = -1
    gb = None
    for i, ga in enumerate(sa):
        if i >= len(near):
            break
        if i % stride:
            continue
        while ib < near[i]:
            gb = next(sb, None)
            ib += 1
            if gb is None:
                return
        if abs(tB[near[i]] - tA[i]) <= 8.0:
            yield i, ga, gb.copy()


def coppie_clip(d, stride):
    """Logger HW3: clip_*_A_*.h264 e clip_*_B_*.h264 con *_frames.csv (frame, t_us, t_a_us): coppie per t_a_us (<= 2 ms)."""
    cA = sorted(glob.glob(os.path.join(d, "clip_*_A_*.h264")))
    cB = sorted(glob.glob(os.path.join(d, "clip_*_B_*.h264")))
    def tempi(clips):
        R = []
        for h in clips:
            with open(h[:-5] + "_frames.csv") as f:
                R += [(int(r["frame"]), int(r["t_a_us"])) for r in csv.DictReader(f)]
        return R
    RA, RB = tempi(cA), tempi(cB)
    tB = np.array([r[1] for r in RB])
    near = [int(np.argmin(np.abs(tB - r[1]))) for r in RA]
    def flusso(clips):
        for h in clips:
            yield from _gray_stream(h)
    sa, sb = flusso(cA), flusso(cB)
    ib, gb = -1, None
    for i, ga in enumerate(sa):
        if i >= len(RA):
            break
        if i % stride or abs(tB[near[i]] - RA[i][1]) > 2000:
            continue
        while ib < near[i]:
            gb = next(sb, None)
            ib += 1
            if gb is None:
                return
        yield RA[i][0], ga, gb.copy()


# ---------------------------------------------------------------------------------------------- stima
def sift(img, nfeat=3000, border=14):
    s = cv2.SIFT_create(nfeatures=nfeat, contrastThreshold=0.015)
    m = np.zeros(img.shape, np.uint8)
    m[border:-border, border:-border] = 255
    k, d = s.detectAndCompute(img, m)
    return np.array([x.pt for x in k], np.float32).reshape(-1, 2), np.clip(np.round(d), 0, 255).astype(np.uint8)


def tracce(misure, gap=40, dist_px=70.0):
    """Targhe DISTINTE: fotogrammi consecutivi della stessa targa (centro vicino, altezza simile) = una traccia."""
    ms = sorted(misure, key=lambda m: m["frame"])
    tr = []
    for m in ms:
        for t in tr:
            u = t[-1]
            if m["frame"] - u["frame"] <= gap and np.hypot(m["cx_raw"] - u["cx_raw"], m["cy_raw"] - u["cy_raw"]) < dist_px and 0.75 < m["hA"] / u["hA"] < 1.33:
                t.append(m)
                break
        else:
            tr.append([m])
    return tr


def stima_targhe(tr_meas, B_uso_mm, f_rect, H_mm=H_TARGA_MM, boot=400, seed=1, B_fissa=False):
    """tr_meas: lista di tracce (liste di dict rettificati con h,d). Una targa = mediana delle sue misure. Modello d = s*h + c, s = B/H.
    Ritorna scala B (mm) e d0 con incertezza da bootstrap sulle targhe. B_fissa: d0 da d - (B_uso/H) h (mediana)."""
    pts = []
    for t in tr_meas:
        pts.append((float(np.median([m["hL"] for m in t])), float(np.median([m["d"] for m in t])), len(t)))
    P = np.array(pts)
    n = len(P)
    out = dict(n_targhe=n, n_fotogrammi=int(P[:, 2].sum()) if n else 0)
    if n == 0:
        return out
    h, d = P[:, 0], P[:, 1]
    s0 = B_uso_mm / 1000.0 / (H_mm / 1000.0)
    c_fisso = d - s0 * h
    out["d0_baseline_in_uso_px"] = float(np.median(c_fisso))
    rng = np.random.default_rng(seed)
    out["d0_baseline_in_uso_sigma_px"] = float(np.std([np.median(c_fisso[rng.integers(0, n, n)]) for _ in range(boot)])) if n >= 3 else None
    if n >= 3 and np.ptp(h) > 3.0:
        def fit(ix):
            A = np.c_[h[ix], np.ones(len(ix))]
            w = np.ones(len(ix))
            for _ in range(5):
                s, c = np.linalg.lstsq(A * w[:, None], d[ix] * w, rcond=None)[0]
                r = d[ix] - (s * h[ix] + c)
                sc = 1.4826 * np.median(np.abs(r)) + 0.3
                w = 1 / np.maximum(1, np.abs(r) / (2 * sc))
            return s, c
        s, c = fit(np.arange(n))
        bs = []
        for _ in range(boot):
            ix = rng.integers(0, n, n)
            if np.ptp(h[ix]) > 3.0:
                bs.append(fit(ix))
        bs = np.array(bs)
        out.update(B_targhe_mm=float(s * H_mm), B_sigma_mm=float(np.std(bs[:, 0]) * H_mm) if len(bs) > 20 else None, d0_libero_px=float(c),
                   d0_libero_sigma_px=float(np.std(bs[:, 1])) if len(bs) > 20 else None)
    out["altezza_h_px"] = [float(x) for x in h]
    out["disparita_px"] = [float(x) for x in d]
    return out



# ---------------------------------------------------------------------------------------------- stima dalla LARGHEZZA (v2)
W_IT, W_CH = 0.520, 0.500
SOGLIE_V2 = dict(vicine_m=(3.0, 10.0), rapporto=(4.3, 5.0), min_obs_traccia=3, n_targhe=8, scala_pre_registrata=0.01, d0_px=0.5)


def tracce_v2(obs, gap=45, dist_px=90.0):
    """Stessa targa su molti fotogrammi: osservazioni vicine nel tempo, nel centro e nella larghezza = una traccia."""
    tr = []
    for m in sorted(obs, key=lambda m: m["frame"]):
        for t in tr:
            u = t[-1]
            if m["frame"] - u["frame"] <= gap and np.hypot(m["cx_raw"] - u["cx_raw"], m["cy_raw"] - u["cy_raw"]) < dist_px and 0.7 < m["w"] / u["w"] < 1.4:
                t.append(m); break
        else:
            tr.append([m])
    return tr


def stima_larghezza(tr, B_uso_mm, f_rect, boot=300, seed=1, pesi_tipo=None):
    """d = (B / W_i) w + d0 su TUTTE le osservazioni di tutte le targhe; ogni targa pesa 1 (peso 1/n_i per osservazione) cosi' il rumore per fotogramma si media ma la targa conta una volta.
    Il tipo (W_i = 520 IT/UE o 500 CH) e' una VARIABILE: W_eff,i = 1/E[1/W_i] con probabilita' dal rapporto w/h medio della traccia (miscela a due componenti, EM sul rapporto con
    fattore di forma c libero); si riportano anche tutto-IT e tutto-CH (la forbice e' il +-2% di bias sistematico se meta' fossero CH)."""
    out = dict(n_targhe=len(tr), n_osservazioni=int(sum(len(t) for t in tr)))
    if not tr:
        return out
    r_t = np.array([np.mean([m["rapporto"] for m in t]) for t in tr])
    n_t = np.array([len(t) for t in tr])
    sr = np.array([max(0.04, np.std([m["rapporto"] for m in t]) / np.sqrt(len(t))) for t in tr]) if len(tr) else None
    # EM sul rapporto: mu_IT = c*4.7308, mu_CH = c*4.5455 ; sigma = sqrt(sr^2 + 0.05^2)
    sig = np.sqrt(sr ** 2 + 0.05 ** 2)
    best = None
    for c in np.arange(0.88, 1.011, 0.01):
        pi = 0.3
        for _ in range(60):
            lIT = (1 - pi) * np.exp(-0.5 * ((r_t - c * 520 / 110) / sig) ** 2) / sig
            lCH = pi * np.exp(-0.5 * ((r_t - c * 500 / 110) / sig) ** 2) / sig
            g = lCH / (lIT + lCH + 1e-12)
            pi = float(np.clip(g.mean(), 0.02, 0.98))
        ll = float(np.sum(np.log((1 - pi) * np.exp(-0.5 * ((r_t - c * 520 / 110) / sig) ** 2) / sig + pi * np.exp(-0.5 * ((r_t - c * 500 / 110) / sig) ** 2) / sig + 1e-12)))
        if best is None or ll > best[0]:
            best = (ll, c, pi, g.copy())
    _, c_hat, pi_hat, g = best
    out.update(rapporto_mediano=float(np.median(r_t)), pi_CH_stimato=pi_hat, c_forma=float(c_hat))
    def fit(ix, invW):
        xs, ys, ws = [], [], []
        for i in ix:
            for m in tr[i]:
                xs.append(m["w"] * invW[i]); ys.append(m["d"]); ws.append(1.0 / len(tr[i]))
        xs, ys, ws = np.array(xs), np.array(ys), np.array(ws)
        A = np.c_[xs, np.ones(len(xs))]
        w = ws.copy()
        for _ in range(6):
            s, c0 = np.linalg.lstsq(A * np.sqrt(w)[:, None], ys * np.sqrt(w), rcond=None)[0]
            r = ys - (s * xs + c0)
            sc = 1.4826 * np.median(np.abs(r)) + 0.15
            w = ws / np.maximum(1, np.abs(r) / (2 * sc))
        return s, c0
    variants = dict(tutto_IT=np.full(len(tr), 1 / W_IT), tutto_CH=np.full(len(tr), 1 / W_CH), miscela=(1 - g) / W_IT + g / W_CH)
    rng = np.random.default_rng(seed)
    allx = np.arange(len(tr))
    for nome, invW in variants.items():
        if len(tr) < 3:
            continue
        s, c0 = fit(allx, invW)
        bs = []
        for _ in range(boot):
            ix = rng.integers(0, len(tr), len(tr))
            try:
                bs.append(fit(ix, invW))
            except Exception:
                pass
        bs = np.array(bs)
        out[nome] = dict(B_mm=float(s * 1000), B_sigma_mm=float(np.std(bs[:, 0]) * 1000), d0_px=float(c0), d0_sigma_px=float(np.std(bs[:, 1])))
    return out



def esegui(a):
    # calibrazione in uso
    if a.calib:
        cal_uso = Calib.load(a.calib)
        d0_file = float(json.load(open(a.calib)).get("d0_px", 0.0))
        origine = os.path.basename(a.calib)
    else:
        cal_uso = NA.nominale_da(TIPICO, a.baseline_mm)
        d0_file = 0.0
        origine = f"NOMINALE: lente tipica OV9281 + R=I + baseline di progetto {a.baseline_mm:.0f} mm (nessuna calibrazione dell'unita')"
    B_uso = float(np.linalg.norm(cal_uso.T)) * 1000.0
    if a.npy:
        it = coppie_npy(a.npy, a.stride)
    elif a.sessione_dir:
        it = coppie_001(a.sessione_dir, a.stride, scambia=not a.no_scambio)
    else:
        it = coppie_clip(a.dir, a.stride)
    # primo passaggio: rettifica della calibrazione in uso per abbinare A/B (y_tol larga: il montaggio puo' essere lontano dal nominale)
    rt_uso = NO.Rett(cal_uso)
    nat, grezze = [], []
    n_coppie = 0
    for k, (fr, gA, gB) in enumerate(it):
        n_coppie += 1
        if k % a.passo_naturali == 0 and len(nat) < a.max_naturali:
            kA, dA = sift(gA); kB, dB = sift(gB)
            nat.append(dict(frame=fr, kA=kA, dA=dA, kB=kB, dB=dB))
        if a.metodo == "3d":
            bx = [b for b in T.rileva(gA, a.conf) if (b[3] - b[1]) >= 12 and (b[2] - b[0]) >= 40]
            for m in T3.misura_coppia_3d(gA, gB, rt_uso, bx):
                m["frame"] = fr
                m["w"] = float(0.5 * (np.linalg.norm(m["A"][1] - m["A"][0]) + np.linalg.norm(m["A"][2] - m["A"][3])))
                grezze.append(m)
        elif a.metodo == "sam":
            bx = [b for b in T.rileva(gA, a.conf) if (b[3] - b[1]) >= 12 and (b[2] - b[0]) >= 40]
            for m in TS.misura_coppia_sam(gA, gB, rt_uso, bx):
                m["frame"] = fr
                grezze.append(m)
        else:
            for m in T.misura_coppia(gA, gB, rt_uso, conf=a.conf, y_tol=a.y_tol):
                m["frame"] = fr
                grezze.append(m)
        if a.max_coppie and n_coppie >= a.max_coppie:
            break
    out = dict(unita=a.unita, calibrazione_in_uso=origine, B_in_uso_mm=B_uso, coppie_elaborate=n_coppie, soglie=SOGLIE,
               rilevatore=dict(modello=T.MODELLO_HF[0], licenza="MIT (tag HF); inferenza con ultralytics AGPL-3.0, uso locale, pesi non redistribuiti"),
               privacy="solo misure geometriche; nessuna immagine/ritaglio/OCR salvati")
    # dy in corsa sui punti naturali (segmenti = due coppie)
    segs = []
    for i in range(0, len(nat) - 1, 2):
        x, y = nat[i], nat[i + 1]
        segs.append(dict(ds=0.0, ds_true=0.0, kp=[x["kA"], x["kB"], y["kA"], y["kB"]], de=[x["dA"], x["dB"], y["dA"], y["dB"]]))
    cand = cal_uso
    out["dy"] = dict(segmenti=len(segs))
    if len(segs) >= 4:
        tr_s, te_s = segs[0::2], segs[1::2]
        rs = [NO.rett_seg(rt_uso, s, catene=False) for s in tr_s]
        ep = NO.stima_epipolare(cal_uso, rt_uso, rs, tr_s, NO.LIBERI if a.nuovo else ["wx", "wz", "ty", "tz"])
        if ep:
            th, nn = ep
            cand = NO.cand_da_theta(cal_uso, th)
            v0, v1 = NO.verifica_zone(cal_uso, te_s, 0.7), NO.verifica_zone(cand, te_s, 0.7)
            z = lambda v: [None if len(x) < 40 else round(NO.robusto_dy(x), 2) for x in v["dy"]]
            out["dy"].update(pitch_residuo_gradi=float(np.degrees(th["wx"])), roll_residuo_gradi=float(np.degrees(th["wz"])), ty=float(th["ty"]), tz=float(th["tz"]),
                             dy_zone_in_uso_tenuti_fuori=z(v0), dy_zone_dopo_tenuti_fuori=z(v1), punti=int(nn),
                             theta={k: float(v) for k, v in th.items() if v})
    # --- v3 (3D): angoli A/B -> lunghezze 3D dei lati; B e d0 da larghezza e altezza 110 mm; tipo dal rapporto 3D; targhe anche di traverso
    if a.metodo == "3d":
        rt = rt_uso
        lo, hi = SOGLIE_V2["vicine_m"]
        obs = []
        for m in grezze:
            dm = float((m["A"][:, 0] - m["B"][:, 0]).mean())
            Zc = rt.f * B_uso / 1000.0 / dm
            wt, wb, hl, hr, P = T3.lati3d(m, rt.f, rt.cx, rt.cy, B_uso / 1000.0, 0.0)
            yaw = float(np.degrees(np.arctan2(abs(P[1, 2] - P[0, 2]), abs(P[1, 0] - P[0, 0]) + 1e-9)))
            ratio = 0.5 * (wt + wb) / (0.5 * (hl + hr))
            m["Zc"], m["yaw_deg"], m["ratio3d"] = Zc, yaw, float(ratio)
            if not (lo <= Zc <= hi) or yaw > 60.0 or not (3.9 <= ratio <= 5.4):
                continue
            obs.append(m)
        trc2 = [t for t in tracce_v2(obs) if len(t) >= SOGLIE_V2["min_obs_traccia"]]
        out["targhe"] = dict(osservazioni_grezze=len(grezze), osservazioni_vicine_e_rapporto3d_ok=len(obs), targhe_distinte=len(trc2), imbuto=dict(T.STATS),
                             osservazioni_per_targa=[len(t) for t in trc2], distanza_mediana_m=[round(float(np.median([m["Zc"] for m in t])), 1) for t in trc2],
                             imbardata_mediana_gradi=[round(float(np.median([m["yaw_deg"] for m in t])), 0) for t in trc2])
        est = T3.stima_3d(trc2, B_uso, rt.f, rt.cx, rt.cy)
        out["stima"] = est
        out["targhe"]["distinte"] = len(trc2)
        n = est.get("n_targhe", 0)
        motivi, verde = [], True
        d = out["dy"]
        if "pitch_residuo_gradi" in d:
            if max(abs(d["pitch_residuo_gradi"]), abs(d["roll_residuo_gradi"])) > SOGLIE["rot_deg"]:
                verde = False
                motivi.append(f"montaggio: rotazione residua pitch {d['pitch_residuo_gradi']:+.2f} / roll {d['roll_residuo_gradi']:+.2f} gradi (> {SOGLIE['rot_deg']}): correggibile in corsa")
            zs = [x for x in d["dy_zone_dopo_tenuti_fuori"] if x is not None]
            if zs and max(zs) > SOGLIE["dy_px"]:
                verde = False
                motivi.append(f"dy dopo la correzione fino a {max(zs):.2f} px sui fotogrammi mai usati (> {SOGLIE['dy_px']})")
        else:
            verde = False
            motivi.append("dy: troppo pochi punti naturali per la stima")
        if n < SOGLIE_V2["n_targhe"] or "varianti" not in est:
            verde = False
            motivi.append(f"targhe distinte vicine con rapporto 3D di targa {n} < {SOGLIE_V2['n_targhe']}: scala e d0 NON valutabili")
            out["scala"] = dict(nota="non valutabile") if "varianti" not in est else dict(valore_indicativo=est["varianti"]["tipo_dal_rapporto"])
        else:
            m_ = est["varianti"]["tipo_dal_rapporto"]
            rel, sg = m_["B_mm"] / B_uso - 1, (m_["B_sigma_mm"] or 0) / B_uso
            out["scala"] = dict(B_mm=m_["B_mm"], sigma_pct=100 * sg, scarto_dalla_calib_in_uso_pct=100 * rel, forbice_IT_CH_pct=[est["varianti"]["tutto_IT"]["scarto_da_B_in_uso_pct"], est["varianti"]["tutto_CH"]["scarto_da_B_in_uso_pct"]],
                                d0_px=m_["d0_px"], d0_sigma_px=m_["d0_sigma_px"])
            if abs(rel) > max(SOGLIE_V2["scala_pre_registrata"], 2 * sg):
                verde = False
                motivi.append(f"scala: baseline dalle targhe 3D {m_['B_mm']:.1f} mm ({100*rel:+.1f}% +- {100*sg:.1f}%) contro {B_uso:.1f} mm in uso (limite +-{100*SOGLIE_V2['scala_pre_registrata']:.0f}%)")
            if abs(m_["d0_px"]) > max(SOGLIE_V2["d0_px"], 2 * (m_["d0_sigma_px"] or 0)):
                verde = False
                motivi.append(f"d0/yaw: {m_['d0_px']:+.2f} +- {m_['d0_sigma_px']} px (limite {SOGLIE_V2['d0_px']})")
        out["verdetto"] = "VERDE" if verde else "ROSSO"
        out["motivi"] = motivi
        return out, cand
    # --- v2 (SAM 3 + larghezza): osservazioni filtrate (vicine 3-10 m, rapporto 4,3-5,0), tracce, regressione d = (B/W) w + d0 con il tipo come variabile
    if a.metodo == "sam":
        rt = rt_uso
        lo, hi = SOGLIE_V2["vicine_m"]
        obs = []
        for m in grezze:
            Zw = rt.f * 0.51 / m["w"]
            if not (lo <= Zw <= hi) or not (SOGLIE_V2["rapporto"][0] <= m["rapporto"] <= SOGLIE_V2["rapporto"][1]) or not (1.5 < m["d"] < 200):
                continue
            obs.append(m)
        trc2 = [t for t in tracce_v2(obs) if len(t) >= SOGLIE_V2["min_obs_traccia"]]
        out["targhe"] = dict(osservazioni_grezze=len(grezze), osservazioni_vicine_e_frontali=len(obs), targhe_distinte=len(trc2), imbuto=dict(T.STATS),
                             osservazioni_per_targa=[len(t) for t in trc2], intervallo_larghezza_px=[[round(min(m["w"] for m in t), 1), round(max(m["w"] for m in t), 1)] for t in trc2])
        est = stima_larghezza(trc2, B_uso, rt.f)
        out["stima"] = est
        # NUMERI per targa (nessun dato di targa): osservazioni (frame, w, h, d) e baseline per targa col d0 della calibrazione in uso (0) e, se la larghezza varia >= 40%, dalla pendenza interna
        pt = []
        for t in trc2:
            w_ = np.array([m["w"] for m in t]); d_ = np.array([m["d"] for m in t]); r_ = np.array([m["rapporto"] for m in t])
            e = dict(n_osservazioni=len(t), larghezza_px=[float(w_.min()), float(w_.max())], rapporto_mediano=float(np.median(r_)),
                     B_IT_mm_d0_zero=float(1000 * W_IT * np.median(d_ / w_)), B_CH_mm_d0_zero=float(1000 * W_CH * np.median(d_ / w_)))
            if w_.max() / w_.min() > 1.4 and len(t) >= 6:
                s_, c_ = np.polyfit(w_, d_, 1)
                e.update(B_IT_mm_pendenza_interna=float(1000 * W_IT * s_), B_CH_mm_pendenza_interna=float(1000 * W_CH * s_), d0_px_interno=float(c_))
            pt.append(e)
        out["targhe"]["per_targa"] = pt
        out["targhe"]["distinte"] = len(trc2)
        n = est.get("n_targhe", 0)
        if "miscela" in est:
            for k in ("tutto_IT", "tutto_CH", "miscela"):
                est[k]["scarto_da_B_in_uso_pct"] = 100 * (est[k]["B_mm"] / B_uso - 1)
            out["scala"] = dict(B_miscela_mm=est["miscela"]["B_mm"], sigma_pct=100 * est["miscela"]["B_sigma_mm"] / B_uso, scarto_dalla_calib_in_uso_pct=est["miscela"]["scarto_da_B_in_uso_pct"],
                                forbice_tipo_pct=[est["tutto_IT"]["scarto_da_B_in_uso_pct"], est["tutto_CH"]["scarto_da_B_in_uso_pct"]], pi_CH=est["pi_CH_stimato"])
        else:
            out["scala"] = dict(nota=f"targhe distinte {n} < 3: non valutabile")
        motivi, verde = [], True
        d = out["dy"]
        if "pitch_residuo_gradi" in d:
            if max(abs(d["pitch_residuo_gradi"]), abs(d["roll_residuo_gradi"])) > SOGLIE["rot_deg"]:
                verde = False
                motivi.append(f"montaggio: rotazione residua pitch {d['pitch_residuo_gradi']:+.2f} / roll {d['roll_residuo_gradi']:+.2f} gradi (> {SOGLIE['rot_deg']}): correggibile in corsa")
            zs = [x for x in d["dy_zone_dopo_tenuti_fuori"] if x is not None]
            if zs and max(zs) > SOGLIE["dy_px"]:
                verde = False
                motivi.append(f"dy dopo la correzione fino a {max(zs):.2f} px sui fotogrammi mai usati (> {SOGLIE['dy_px']})")
        else:
            verde = False
            motivi.append("dy: troppo pochi punti naturali per la stima")
        if n < SOGLIE_V2["n_targhe"] or "miscela" not in est:
            verde = False
            motivi.append(f"targhe distinte vicine e frontali {n} < {SOGLIE_V2['n_targhe']}: scala e d0 NON valutabili")
        else:
            m_ = est["miscela"]
            rel, sg = m_["B_mm"] / B_uso - 1, m_["B_sigma_mm"] / B_uso
            if abs(rel) > max(SOGLIE_V2["scala_pre_registrata"], 2 * sg):
                verde = False
                motivi.append(f"scala: baseline dalle larghezze {m_['B_mm']:.1f} mm ({100*rel:+.1f}% +- {100*sg:.1f}%) contro {B_uso:.1f} mm in uso (limite +-{100*SOGLIE_V2['scala_pre_registrata']:.0f}%; forbice IT/CH {out['scala']['forbice_tipo_pct'][1]:+.1f}..{out['scala']['forbice_tipo_pct'][0]:+.1f}%)")
            if abs(m_["d0_px"]) > max(SOGLIE_V2["d0_px"], 2 * m_["d0_sigma_px"]):
                verde = False
                motivi.append(f"d0/yaw: {m_['d0_px']:+.2f} +- {m_['d0_sigma_px']:.2f} px (limite {SOGLIE_V2['d0_px']})")
        out["verdetto"] = "VERDE" if verde else "ROSSO"
        out["motivi"] = motivi
        return out, cand
    # targhe: altezza e disparita' sono GIA' misurate nelle immagini rettificate della calibrazione in uso; il dy corretto dal passo naturale sposta la B di una costante
    # verticale/inclinazione che non tocca la disparita' orizzontale: si tengono le misure con altezza coerente A/B.
    buone = []
    for m in grezze:
        if not (0.85 < m["hA"] / m["hB"] < 1.18) or not (1.5 < m["d_ncc"] < 200) or abs(m["dy_bordi"]) > 3.0:
            continue
        buone.append(dict(hL=m["hA"], hR=m["hB"], d=m["d_ncc"], frame=m["frame"], hA=m["hA"], cx_raw=m["cx_raw"], cy_raw=m["cy_raw"], rapporto=m["rapporto_box"], ncc=m["ncc"]))
    rt = rt_uso
    trc = tracce(buone)
    out["targhe"] = dict(rilevate_coppie=len(grezze), dopo_filtri=len(buone), distinte=len(trc), tipi=None, nota_tipo="il riquadro YOLO puo' tagliare la targa in larghezza: il tipo (IT 4,73 / CH 4,55) non e' identificabile dal riquadro; si usa SOLO l'altezza 110 mm")
    est = stima_targhe(trc, B_uso, rt.f)
    out["stima"] = est
    out["targhe"]["imbuto"] = dict(T.STATS)
    if est.get("n_targhe"):
        Bi = [1000 * H_TARGA_MM / 1000 * d / h for h, d in zip(est["altezza_h_px"], est["disparita_px"])]
        out["targhe"]["B_per_targa_mm"] = [round(float(x), 1) for x in Bi]
        out["targhe"]["B_per_targa_su_B_in_uso_mediana"] = float(np.median(Bi) / B_uso)
    # verdetto
    motivi, verde = [], True
    n = est.get("n_targhe", 0)
    # dy
    d = out["dy"]
    if "pitch_residuo_gradi" in d:
        if max(abs(d["pitch_residuo_gradi"]), abs(d["roll_residuo_gradi"])) > SOGLIE["rot_deg"]:
            verde = False
            motivi.append(f"montaggio: rotazione residua pitch {d['pitch_residuo_gradi']:+.2f} / roll {d['roll_residuo_gradi']:+.2f} gradi (> {SOGLIE['rot_deg']}): correggibile in corsa (la calib in uso va aggiornata)")
        zs = [x for x in d["dy_zone_dopo_tenuti_fuori"] if x is not None]
        if zs and max(zs) > SOGLIE["dy_px"]:
            verde = False
            motivi.append(f"dy dopo la correzione fino a {max(zs):.2f} px sui fotogrammi mai usati (> {SOGLIE['dy_px']})")
    else:
        verde = False
        motivi.append("dy: troppo pochi punti naturali per la stima")
    # d0
    if n >= SOGLIE["n_d0"]:
        d0 = est["d0_baseline_in_uso_px"] + d0_file * 0.0
        sg = est.get("d0_baseline_in_uso_sigma_px")
        if sg is None or sg > SOGLIE["d0_sigma_max"] or abs(d0) > max(SOGLIE["d0_px"], 2 * sg):
            verde = False
            motivi.append(f"d0/yaw: {d0:+.2f} +- {sg if sg is None else round(sg, 2)} px con baseline in uso (limite {SOGLIE['d0_px']} px, sigma <= {SOGLIE['d0_sigma_max']})")
    else:
        verde = False
        motivi.append(f"targhe insufficienti per il d0 ({n} < {SOGLIE['n_d0']}): NON VALUTABILE")
    if n >= SOGLIE["n_scala"] and "B_targhe_mm" in est and est.get("B_sigma_mm"):
        rel = est["B_targhe_mm"] / B_uso - 1
        sg = est["B_sigma_mm"] / B_uso
        out["scala"] = dict(B_targhe_mm=est["B_targhe_mm"], sigma_pct=100 * sg, scarto_dalla_calib_in_uso_pct=100 * rel)
        if sg > SOGLIE["scala_sigma_max"] or abs(rel) > max(SOGLIE["scala"], 2 * sg):
            verde = False
            motivi.append(f"scala: baseline dalle targhe {est['B_targhe_mm']:.1f} mm ({100*rel:+.1f}% +- {100*sg:.1f}%) contro {B_uso:.1f} mm in uso")
    else:
        out["scala"] = dict(nota=f"targhe {n} < {SOGLIE['n_scala']}: scala NON valutabile dalle targhe (si usa la baseline in uso)")
    out["verdetto"] = "VERDE" if verde else "ROSSO"
    out["motivi"] = motivi
    return out, cand


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--unita", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dir", help="cartella logger HW3 con clip_*_A_*.h264 / clip_*_B_*.h264 e *_frames.csv")
    g.add_argument("--sessione-dir", help="sessione #001 (cartella session_..., con session_..._left/right.h264 accanto)")
    g.add_argument("--npy", help="cartella con NNNNNN_A.npy / NNNNNN_B.npy gia' estratti")
    ap.add_argument("--calib", default=None, help="calibrazione IN USO (default: nominale di un set nuovo)")
    ap.add_argument("--baseline-mm", type=float, default=200.0, help="baseline di progetto del case (200 v6, 150 v7+) se manca --calib")
    ap.add_argument("--stride", type=int, default=3)
    ap.add_argument("--passo-naturali", type=int, default=12, help="una coppia naturale (SIFT) ogni N coppie elaborate")
    ap.add_argument("--max-naturali", type=int, default=140)
    ap.add_argument("--max-coppie", type=int, default=0)
    ap.add_argument("--conf", type=float, default=0.3)
    ap.add_argument("--y-tol", type=float, default=150.0)
    ap.add_argument("--metodo", choices=["3d", "sam", "linee"], default="sam", help="3d = SAM 3 + quad prospettico + larghezza/altezza 3D (anche targhe di traverso); sam = maschera SAM 3 + quad + LARGHEZZA (v2); linee = v1 (altezza, bordi sup/inf)")
    ap.add_argument("--nuovo", action="store_true", help="set nuovo: centro ottico/focale/k1k2 liberi nel dy (altrimenti solo pitch/roll/ty/tz)")
    ap.add_argument("--no-scambio", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cv2.setNumThreads(2)
    out, cand = esegui(a)
    json.dump(out, open(a.out, "w"), indent=1, default=float)
    print(json.dumps({k: out[k] for k in ("unita", "calibrazione_in_uso", "coppie_elaborate", "targhe", "scala", "verdetto", "motivi")}, indent=1, default=float))


if __name__ == "__main__":
    main()
