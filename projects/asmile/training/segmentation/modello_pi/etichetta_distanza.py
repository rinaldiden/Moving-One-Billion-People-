#!/usr/bin/env python3
"""etichetta_distanza.py — etichette di DISTANZA per la testa nuova del modello piccolino (avoid dentro il piccolino,
Daniele 01/12 notte). Solo fotogrammi di #001 (calib per unita', mai fallback: i logger restano senza etichetta e la loro
perdita di distanza e' mascherata).

Per ogni riga asmile-001 del manifest del dataset corridoio: stessi due video della sessione (file 'right' = riferimento,
cam0 = DESTRA, come costruisci.py e avoid_collision), rettifica con la calib VALIDATA, SGBM di avoid_collision
(percezione.py, mezza risoluzione, tessitura e bordo rettifica) + controllo sinistra-destra (|dL - dR| <= 1,5 px),
distanza z = f*B/d tenuta solo tra 0,5 e 15 m. Stesso ritaglio del fotogramma del dataset (colonna crop del manifest),
ridotto a 256x144 (meta' dell'ingresso 512x288) col valore piu' VICINO di ogni cella (mai allontanare un ostacolo).
Uscita: ~/.asmile_seg_models/pi/distanza_sgbm/<sessione>/f<frame>.png  uint16 = millimetri, 0 = niente dato.
CPU sola (niente MPS: il Mac ha gia' il maestro SAM 3). Riprende da dove era (salta i file gia' fatti).
Uso: ~/.asmile_depth_venv/bin/python etichetta_distanza.py [--max N]
"""
import argparse
import csv
import os
import subprocess
import sys
import time

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous")); sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
from avoid_collision.percezione import Percezione, carica_config   # noqa: E402
from stereo_common import Calib                                     # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

MAN = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "manifest.csv")
LOG = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/distanza_sgbm")
W, H = 1280, 800
WO, HO = 256, 144
Z_MIN, Z_MAX = 0.5, 15.0


def video(sess, lato):
    d = os.path.join(LOG, sess)
    c = [p for p in (d + f"_{lato}.h264", os.path.join(d, f"video_{lato}.h264")) if os.path.exists(p)]
    return max(c, key=os.path.getsize) if c else None


def fotogrammi(path):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while True:
            b = p.stdout.read(W * H)
            if len(b) < W * H:
                return
            yield np.frombuffer(b, np.uint8).reshape(H, W)
    finally:
        p.kill()


def mediana_celle(z, wo, ho, min_validi=0.25):
    """(v2, 02/12) riduce z (0 = niente) a wo x ho con la MEDIANA dei valori validi di ogni cella (almeno min_validi della
    cella con dato, se no 0). Il minimo spingeva B4 a stimare corto sulle superfici grandi (muro a 3,95 m dato a 2,96): il
    'piu' vicino' per la sicurezza si prende a bordo (5 percentile nel corridoio), non nelle etichette."""
    h, w = z.shape
    ys = (np.arange(ho + 1) * h / ho).astype(int); xs = (np.arange(wo + 1) * w / wo).astype(int)
    out = np.zeros((ho, wo), np.float32)
    for i in range(ho):
        for j in range(wo):
            c = z[ys[i]:max(ys[i + 1], ys[i] + 1), xs[j]:max(xs[j + 1], xs[j] + 1)]
            v = c[c > 0]
            if v.size >= min_validi * c.size:
                out[i, j] = np.median(v)
    return out


def minimo_celle(z, wo, ho):
    """riduce z (0 = niente) a wo x ho col minimo dei valori validi di ogni cella."""
    h, w = z.shape
    zz = np.where(z > 0, z, np.inf)
    ys = (np.arange(ho + 1) * h / ho).astype(int); xs = (np.arange(wo + 1) * w / wo).astype(int)
    out = np.full((ho, wo), np.inf, np.float32)
    for i in range(ho):
        riga = zz[ys[i]:max(ys[i + 1], ys[i] + 1)]
        out[i] = np.minimum.reduceat(riga.min(0), xs[:-1])
    out[~np.isfinite(out)] = 0
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max", type=int, default=None); a = ap.parse_args()
    cfg = carica_config("asmile-001")
    cal = Calib.load(os.path.join(ASM, cfg["camera"]["calib"])); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    per = Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=0.5, cy_full=R["P1"][1, 2])
    fh = per.fh
    s = per.sgbm
    righe = {}
    for r in csv.DictReader(open(MAN)):
        if r["unita"] == "asmile-001":
            righe.setdefault(r["sessione"], {})[int(r["frame"])] = r
    fatti = tot = 0; t0 = time.time()
    for sess, per_f in sorted(righe.items()):
        od = os.path.join(OUT, sess); os.makedirs(od, exist_ok=True)
        manca = {i: r for i, r in per_f.items() if not os.path.exists(os.path.join(od, f"f{i:06d}.png"))}
        tot += len(per_f)
        if not manca:
            continue
        vR, vL = video(sess, "right"), video(sess, "left")
        if not (vR and vL):
            print(f"{sess}: video mancanti ({vR}, {vL}), salto {len(manca)}", flush=True); continue
        ultimo = max(manca)
        for i, (gR, gL) in enumerate(CS.zip_coppie(vR, vL)):
            if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
                continue
            if i > ultimo:
                break
            if i not in manca:
                continue
            Lr = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            Lh = cv2.resize(Lr, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            Rh = cv2.resize(Rr, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            dL = per.disparita_ridotta(Lh, Rh); val = per.valida & (dL > 1.0)
            dR = -s.compute(cv2.flip(Rh, 1), cv2.flip(Lh, 1)).astype(np.float32)[:, ::-1] / 16.0   # disparita' della destra
            dR = -dR
            hh, ww = dL.shape
            xs = np.clip((np.arange(ww)[None, :] - np.round(dL)).astype(int), 0, ww - 1)
            lr = np.abs(dL - dR[np.arange(hh)[:, None], xs]) <= 1.5
            z = np.where(val & lr, fh * B / np.maximum(dL, 1e-3), 0.0).astype(np.float32)
            z[(z < Z_MIN) | (z > Z_MAX)] = 0
            x0, y0, cw, ch = [int(v) for v in manca[i]["crop"].split(",")]
            zc = z[y0 // 2:(y0 + ch) // 2, x0 // 2:(x0 + cw) // 2]
            zo = minimo_celle(zc, WO, HO)
            cv2.imwrite(os.path.join(od, f"f{i:06d}.png"), np.round(zo * 1000).astype(np.uint16))
            fatti += 1
            if fatti % 100 == 0:
                print(f"{fatti} fatti ({sess}) {(time.time() - t0) / fatti:.2f} s/fot, validi {float((zo > 0).mean()):.2f}", flush=True)
            if a.max and fatti >= a.max:
                return
    print(f"FINE: {fatti} nuovi, {tot} fotogrammi di #001 nel manifest, {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
