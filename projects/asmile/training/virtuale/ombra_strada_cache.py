#!/usr/bin/env python3
"""ombra_strada_cache.py — v1.2.11 (D053, lavoro OMBRA_STRADA): la percezione che Asmile ha a bordo, rifatta sul Mac su CPU, per
rigiocare l'ombra dello sterzo dalla strada vista (pi/autonomous/asmile/ombra_strada.py).

Per una sessione di #001: solo la camera di RIFERIMENTO (destra, 'rif'), stessa rettifica+ritaglio di asmile/ingresso.py, stessa
segmentazione di bordo (modello del manifesto, int8, 1 thread) al RITMO di bordo (3 Hz, come config/asmile_001.json "segmentazione.hz").
Scrive <out>/<sessione>.npz: t_ms (orologio delle camere = sensor_hub), f (indice fotogramma destro), classi (N x 288 x 512 uint8).
Mai SAM 3. Una sessione alla volta, con nice (lo lancia chi chiama: nice -n 10 ... < /dev/null).

Uso: python ombra_strada_cache.py --albero ~/asmile_rilasci/_albero_v1_2_10 --sessione <cartella con frames_right.csv> \
        --video <video destro .h264> --out <cartella> [--hz 3]
"""
import argparse
import json
import os
import subprocess
import sys
import time

import numpy as np

W, H = 1280, 800


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--albero", required=True); ap.add_argument("--sessione", required=True); ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--hz", type=float, default=3.0); ap.add_argument("--nome", default=None)
    a = ap.parse_args()
    sys.path[:0] = [os.path.join(a.albero, "pi", "autonomous"), os.path.join(a.albero, "logger", "depth")]
    from asmile import ingresso, segmentazione
    from stereo_common import Calib
    M = json.load(open(os.path.join(a.albero, "config", "asmile_001.json")))
    cal = Calib.load(os.path.join(a.albero, M["calib"])); R = cal.rectify()
    ing = ingresso.Ingresso(R)
    seg = segmentazione.Segmentazione(os.path.join(a.albero, "modelli", M["pacchetti"]["segmentazione"]["modello"]), 1)
    righe = [l.split(",") for l in open(os.path.join(a.sessione, "frames_right.csv")).read().split("\n")[1:] if l.strip()]
    t_dx = [int(x[1]) for x in righe]
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", a.video, "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    T, F, C, ms = [], [], [], []
    t_ult = None; i = -1; t0 = time.time()
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        i += 1
        if i >= len(t_dx):
            break
        t = t_dx[i]
        if t_ult is not None and (t - t_ult) < 1000.0 / a.hz - 1:
            continue
        t_ult = t
        g = np.frombuffer(b, np.uint8).reshape(H, W)
        rif = ing(g, "rif")
        t1 = time.monotonic(); cls = seg.classi(rif); ms.append((time.monotonic() - t1) * 1000)
        T.append(t); F.append(i); C.append(np.asarray(cls, np.uint8))
        if len(T) % 200 == 0:
            print(f"{len(T)} fotogrammi ({i} letti), {time.time() - t0:.0f} s", flush=True)
    p.kill()
    nome = a.nome or os.path.basename(a.sessione.rstrip("/"))
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, nome + ".npz"), t_ms=np.array(T, np.int64), f=np.array(F, np.int32),
                        classi=np.stack(C) if C else np.zeros((0, 288, 512), np.uint8),
                        info=json.dumps(dict(sessione=nome, video=a.video, hz=a.hz, fotogrammi_letti=i + 1,
                                             righe_frames=len(t_dx), seg_ms_mediana_mac=float(np.median(ms)) if ms else None,
                                             modello=M["pacchetti"]["segmentazione"]["modello"])))
    print(json.dumps(dict(sessione=nome, fotogrammi=len(T), letti=i + 1, righe=len(t_dx), seg_ms=float(np.median(ms)) if ms else None,
                          s=round(time.time() - t0))), flush=True)


if __name__ == "__main__":
    main()
