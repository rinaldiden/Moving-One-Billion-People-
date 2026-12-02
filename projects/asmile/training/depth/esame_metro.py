#!/usr/bin/env python3
"""esame_metro.py — l'ESAME FISSO DEL METRO (Daniele 02/12: "alla fine gli dai le immagini di calibrazione dei punti e se ti da'
le misure esatte sappiamo che la depth del piccolino e' a posto"). Per ogni punto di logger/depth/esame_metro_001_20261202/
punti.json: distanza del piccolino (testa B4, una camera) e della stereo (calib in uso) contro il metro di Daniele.
Nessun fotogramma dell'esame e' in un dataset di allenamento.
Uso: ~/.asmile_depth_venv/bin/python training/depth/esame_metro.py [--modello ..._int8.onnx] [--esame cartella]
"""
import argparse, json, math, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "logger", "depth")); sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous"))
from stereo_common import Calib                                   # noqa: E402
from avoid_collision.percezione import Percezione, carica_config  # noqa: E402

CROP = (1152, 648, 152); W_IN, H_IN = 512, 288


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modello", default=os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx"))
    ap.add_argument("--esame", default=os.path.join(ROOT, "logger", "depth", "esame_metro_001_20261202"))
    ap.add_argument("--calib", default=os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json"))
    a = ap.parse_args()
    import onnxruntime as ort
    s = ort.InferenceSession(a.modello, providers=["CPUExecutionProvider"]); nin = s.get_inputs()[0].name
    cal = Calib.load(a.calib); R = cal.rectify(); n = float(np.linalg.norm(cal.T)); B = n / (1000.0 if n > 10 else 1.0)
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    per = Percezione(carica_config(), f, cx, B, fattore=1.0, cy_full=cy)
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
    P = json.load(open(os.path.join(a.esame, "punti.json")))["punti"]
    cache, righe, err_b4, err_st = {}, [], [], []
    for p in P:
        k = p["immagine"]
        if k not in cache:
            g1 = cv2.imread(os.path.join(a.esame, f"{k}_cam1.png"), 0); g0 = cv2.imread(os.path.join(a.esame, f"{k}_cam0.png"), 0)
            L = cv2.remap(g1, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(g0, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            img = cv2.resize(L[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
            if len(s.get_inputs()) == 2:            # piccolino STEREO: le due camere -> disparita' a 512 -> z con la calib
                imgB = cv2.resize(Rr[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
                dsp = s.run(None, {s.get_inputs()[0].name: img[None, None].astype(np.float32), s.get_inputs()[1].name: imgB[None, None].astype(np.float32)})[0][0, 0]
                dsp = cv2.resize(dsp, (W_IN, H_IN), interpolation=cv2.INTER_LINEAR)
                dist = f * B * sc / np.maximum(dsp, 0.05)
            else:
                usc = s.run(None, {nin: img[None, None].astype(np.float32)})
                dist = cv2.resize(usc[1][0], (W_IN, H_IN), interpolation=cv2.INTER_LINEAR)
            cache[k] = (dist, per.disparita_ridotta(L, Rr))
        dist, disp = cache[k]
        u0, v0, u1, v1 = p["finestra"]
        a0, b0 = int((u0 - x0) * sc), int((v0 - y0) * sc); a1, b1 = max(a0 + 1, int((u1 - x0) * sc)), max(b0 + 1, int((v1 - y0) * sc))
        zb = float(np.median(dist[b0:b1, a0:a1]))
        w = disp[v0:v1, u0:u1]; w = w[w > 1]
        zs = per.fh * B / float(np.median(w)) if w.size else float("nan")
        uc = 0.5 * (u0 + u1)
        if p["tipo"] == "retta":
            zb, zs = math.hypot(zb, (uc - cx) * zb / f), math.hypot(zs, (uc - cx) * zs / f)
        m = p["metro_m"]; eb, es = 100 * (zb / m - 1), 100 * (zs / m - 1)
        err_b4.append(eb); err_st.append(es)
        righe.append(f"| {p['nome']} | {m:.2f} | **{zb:.2f}** ({eb:+.1f}%) | {zs:.2f} ({es:+.1f}%) |")
    print(f"## Esame del metro — {os.path.basename(a.modello)}\n")
    print("| punto | metro | piccolino (B4) | stereo |\n|---|---|---|---|"); print("\n".join(righe))
    rms = lambda e: math.sqrt(sum(x * x for x in e) / len(e))
    print(f"\nerrore medio (rms): piccolino **{rms(err_b4):.1f}%**, stereo {rms(err_st):.1f}%")


if __name__ == "__main__":
    main()
