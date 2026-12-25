"""D084: la distanza fine4_v3d_veloce in int8 statico (QDQ, pesi per canale, solo Conv quantizzate: correlazione/MatMul e
coda restano fp32), calibrata su 20 coppie vere (coppie.npz della v1.2.7, prime 20), confrontata sulle altre 20:
errore della disparita' (px a 1/4 e relativo sulla distanza) contro la rete in uso. Scrive l'int8 in --out."""
import argparse, os, time
import numpy as np, onnxruntime as ort
from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantFormat, QuantType
from onnxruntime.quantization.shape_inference import quant_pre_process

ap = argparse.ArgumentParser(); ap.add_argument("modello"); ap.add_argument("coppie"); ap.add_argument("--out", required=True); a = ap.parse_args()
C = np.load(a.coppie); A, B = C["a"].astype(np.float32), C["b"].astype(np.float32)


class R(CalibrationDataReader):
    def __init__(self): self.i = iter(range(20))
    def get_next(self):
        k = next(self.i, None)
        return None if k is None else {"rif": A[k][None, None], "altra": B[k][None, None]}


pre = a.out.replace(".onnx", "_pre.onnx")
quant_pre_process(a.modello, pre, skip_symbolic_shape=True)
quantize_static(pre, a.out, R(), quant_format=QuantFormat.QDQ, per_channel=True, op_types_to_quantize=["Conv"],
                activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8)
os.remove(pre)


def S(p, th=1):
    so = ort.SessionOptions(); so.intra_op_num_threads = th
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"], disabled_optimizers=["ConvAddActivationFusion"])


s0, s1 = S(a.modello), S(a.out)
e_px, e_rel = [], []
for k in range(20, 40):
    x = {"rif": A[k][None, None], "altra": B[k][None, None]}
    d0 = s0.run(None, x)[0][0, 0]; d1 = s1.run(None, x)[0][0, 0]
    m = d0 > 0.3                                   # disparita' a 1/4 > 0,3 px = entro ~30 m
    e_px.append(np.abs(d1 - d0)[m]); e_rel.append((np.abs(d1 - d0) / np.maximum(d0, 0.05))[m])
e_px, e_rel = np.concatenate(e_px), np.concatenate(e_rel)
print("disparita' int8 - fp32 (px a 1/4): p50 %.4f p90 %.4f p99 %.4f; distanza relativa p50 %.2f%% p90 %.2f%% p99 %.2f%%" %
      tuple(list(np.percentile(e_px, [50, 90, 99])) + list(np.percentile(e_rel, [50, 90, 99]) * 100)))
x = {"rif": A[0][None, None], "altra": B[0][None, None]}
for nome, s in (("fp32", s0), ("int8", s1)):
    for _ in range(5): s.run(None, x)
    t = []
    for _ in range(40):
        t0 = time.perf_counter(); s.run(None, x); t.append((time.perf_counter() - t0) * 1000)
    print(nome, "Mac 1 thread p50 %.2f ms" % np.median(t))
