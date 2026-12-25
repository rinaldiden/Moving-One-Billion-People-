"""D084.2 A: varianti della rete stereo di bordo con GLI STESSI PESI (fine4_v3d): solo il modo di calcolare cambia.
 L  = correlazione locale con Gather invece della MatMul HxWxW (72x128x128 = 4,7 MB in meno da scrivere/leggere)
 B  = le due camere insieme (batch 2) negli strati condivisi
 BL = B + L
Controllo: differenza massima di disparita' contro il modello di bordo sulle coppie vere (deve essere ~1e-4 px).
Uso: ~/.asmile_depth_venv/bin/python varianti.py"""
import os, sys, numpy as np, torch, onnxruntime as ort
sys.path.insert(0, "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/pi/autonomous/proposte/asmile_v1_2_7/prove/distanza_veloce")
from stereo_veloce import Fine4Veloce, Fine4VeloceB, carica, esporta

OUT = os.path.expanduser("~/.asmile_seg_models/pi/d084/")
BORDO = os.path.expanduser("~/.asmile_seg_models/pi/asmile_piccolino_stereo_fine4_v3d_veloce.onnx")
C = np.load("/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/pi/autonomous/proposte/asmile_v1_2_7/prove/distanza_veloce/coppie.npz")


def coppie():
    k = list(C.keys()); print("chiavi", k, [C[x].shape for x in k])
    return C


def sess(p):
    return ort.InferenceSession(p, providers=["CPUExecutionProvider"], disabled_optimizers=["ConvAddActivationFusion"])


if __name__ == "__main__":
    z = coppie()
    if "a" in z:
        A, B = z["a"].astype(np.float32), z["b"].astype(np.float32)
    else:
        A = z["R"][:, 152:440, 64:576].astype(np.float32); B = z["L"][:, 152:440, 64:576].astype(np.float32)
    s0 = sess(BORDO)
    ref = [s0.run(None, {"rif": A[i][None, None], "altra": B[i][None, None]})[0] for i in range(len(A))]
    for nome, cls, arg in [("M", Fine4Veloce, ("matmul", "matmul")), ("L", Fine4Veloce, ("matmul", "gather")),
                           ("B", Fine4VeloceB, ("matmul", "matmul")), ("BL", Fine4VeloceB, ("matmul", "gather"))]:
        p = OUT + f"stereo_v3d_{nome}.onnx"; esporta(carica(cls, *arg), p); s = sess(p)
        d = max(float(np.abs(s.run(None, {"rif": A[i][None, None], "altra": B[i][None, None]})[0] - ref[i]).max()) for i in range(len(A)))
        print(nome, "diff max px", d)
