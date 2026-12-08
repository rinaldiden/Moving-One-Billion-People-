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
