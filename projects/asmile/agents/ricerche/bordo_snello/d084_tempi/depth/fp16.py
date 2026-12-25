"""D084.2 A: stessa rete in fp16 (il Cortex-A76 del Pi 5 ha l'aritmetica fp16 'asimdhp': 8 numeri per istruzione invece di 4,
e meta' memoria per ogni strato). Ingressi/uscita restano fp32. onnxruntime CPU mette da solo i Cast dove manca il kernel fp16.
Uso: PYTHONPATH=<scratch>/pylib ~/.asmile_depth_venv/bin/python fp16.py"""
import os, onnx, numpy as np, onnxruntime as ort
from onnxconverter_common import float16
D = os.path.expanduser("~/.asmile_seg_models/pi/d084/")
C = np.load("/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/pi/autonomous/proposte/asmile_v1_2_7/prove/distanza_veloce/coppie.npz")
for n in ("M", "L", "BL"):
    m = float16.convert_float_to_float16(onnx.load(D + f"stereo_v3d_{n}.onnx"), keep_io_types=True)
    p = D + f"stereo_v3d_{n}_fp16.onnx"; onnx.save(m, p)
    s0 = ort.InferenceSession(D + f"stereo_v3d_{n}.onnx", providers=["CPUExecutionProvider"])
    s1 = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
    e = []
    for i in range(len(C["a"])):
        x = {"rif": C["a"][i][None, None].astype(np.float32), "altra": C["b"][i][None, None].astype(np.float32)}
        a, b = s0.run(None, x)[0], s1.run(None, x)[0]; e.append(np.abs(a - b).ravel())
    e = np.concatenate(e); print(n, "fp16 diff px p50 %.4f p99 %.4f max %.3f" % tuple(np.percentile(e, [50, 99, 100])))
