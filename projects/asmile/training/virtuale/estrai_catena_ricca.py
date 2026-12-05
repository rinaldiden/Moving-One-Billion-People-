#!/usr/bin/env python3
"""estrai_catena_ricca.py — la CATENA DI BORDO di rigioca_corridoio_v5.py (segmentazione di Asmile round4 c1 INT8 -> stereo SGBM
delle due camere, calib dell'epoca) fatta girare UNA volta per giro, salvando i dati GREZZI per fotogramma (5 Hz, in moto):
  classi 288x512 (uint8, id delle 61 classi), Z 36x64 (distanza stereo per cella, m, float16) e Zlr 36x64 (stessa distanza ma coi
  pixel che non passano il controllo destra-sinistra tolti, variante --lr). Cosi' oggetti, filtri, tracce, regole e corridoi nuovi
  (asmile_nuovo.py) si rigiocano in secondi senza rifare la parte pesante. NIENTE e' cambiato nella catena: funzioni importate da
  rigioca_corridoio_v5.py e da pi/ (sola lettura).
Uscita: ~/.asmile_seg_models/pi/runs/tempo_v5/ricca_<sessione>.npz (fuori da git).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/estrai_catena_ricca.py [--sessioni a,b,c]
"""
import argparse, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402  (mette in sys.path pi/autonomous, logger/depth, ...)

SESSIONI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]


def estrai(sess):
    import cv2, onnxruntime as ort
    import maestro_video as M
    from stereo_common import Calib
    from avoid_collision.percezione import Percezione, carica_config
    from piccolino.oggetti import CROP, W_IN, H_IN
    testa, fot, *_ = V5.leggi(sess)
    sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
    cal = Calib.load(os.path.join(V5.ASM, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]; nT = float(np.linalg.norm(cal.T)); B = nT / (1000.0 if nT > 10 else 1.0)
    per = Percezione(carica_config(), f, cx, B, fattore=0.5, cy_full=cy); dmin = per.c["disp_min_px"]
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    seg = ort.InferenceSession(V5.SEG_INT8, so, providers=["CPUExecutionProvider"]); nin = seg.get_inputs()[0].name
    tR = M.leggi_tms(os.path.join(sd, "frames_right.csv")); tL = M.leggi_tms(os.path.join(sd, "frames_left.csv"))
    voglio = {r["frame"]: n for n, r in enumerate(fot)}
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    N = len(fot); CL = np.zeros((N, H_IN, W_IN), np.uint8); Z = np.full((N, 36, 64), np.nan, np.float16); ZL = Z.copy()
    gR = M.gray_frames(sd + "_right.h264"); gL = M.gray_frames(sd + "_left.h264"); jL, Lf = -1, None
    for i, g in enumerate(gR):
        if i > max(voglio):
            break
        while jL < len(tL) - 1 and (jL < 0 or abs(tL[jL + 1] - tR[i]) <= abs(tL[jL] - tR[i])):
            Lf = next(gL); jL += 1
        if i not in voglio:
            continue
        n = voglio[i]
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR); rectR = cv2.remap(Lf, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
        CL[n] = seg.run(None, {nin: img[None, None].astype(np.float32)})[0][0].astype(np.uint8)
        Lh = cv2.resize(rect, (640, 400), interpolation=cv2.INTER_AREA); Rh = cv2.resize(rectR, (640, 400), interpolation=cv2.INTER_AREA)
        disp = per.disparita_ridotta(Lh, Rh); val = per.valida.copy()
        Z[n] = M.distanza_celle(disp, val, per.fh, B, x0 // 2, y0 // 2, cw // 2, ch // 2, dmin)
        ZL[n] = M.distanza_celle(disp, val & V5.controllo_lr(per, Lh, Rh, disp), per.fh, B, x0 // 2, y0 // 2, cw // 2, ch // 2, dmin)
    gR.close(); gL.close()
    out = os.path.join(V5.RUN, f"ricca_{sess}.npz")
    np.savez_compressed(out, classi=CL, Z=Z, Zlr=ZL, t_ms=np.array([r["t_ms"] for r in fot]), v=np.array([r["v"] for r in fot]),
                        f=f, cx=cx, cy=cy, B=B)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessioni", default=",".join(SESSIONI)); a = ap.parse_args()
    for s in a.sessioni.split(","):
        t0 = time.time(); o = estrai(s); print(f"{s}: {o} in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
