#!/usr/bin/env python3
"""banco_taglie_mac.py — asmile-bordo-snello 15/12: ms della STESSA rete (ddrnet23slim_r4, pesi casuali, int8 QDQ come
misura_ms_candidati.py) a ingressi diversi e in batch 2, sul Mac 1 thread; rapporto contro la 512x288 casuale dello stesso giro.
Serve a stimare il costo di camere laterali a risoluzione ridotta e del panorama. STIMA: i ms del Pi = rapporto x 93,9 ms
(seg in uso misurata sul Pi 14/12, 1 thread core 1)."""
import os, sys, json, time
import numpy as np, cv2, onnxruntime as ort
QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/ms_candidati/campo_visivo"); os.makedirs(OUT, exist_ok=True)
FOTO = os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy")
def esporta(h, w, b=1):
    import torch
    from reti import RETI, ConArgmax
    tag = f"ddrnet23slim_r4_{w}x{h}_b{b}"; fp = f"{OUT}/{tag}_fp32.onnx"; q8 = f"{OUT}/{tag}_int8.onnx"
    if os.path.exists(q8): return q8
    torch.manual_seed(0); m = ConArgmax(RETI["ddrnet23slim_r4"](61)).eval()
    with torch.no_grad():
        torch.onnx.export(m, torch.rand(b, 1, h, w) * 255, fp, input_names=["gray"], output_names=["classi"], opset_version=17, dynamo=False)
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat, CalibrationMethod
    X = [cv2.resize(x, (w, h)) for x in np.load(FOTO)[::12][:16]]
    class R(CalibrationDataReader):
        def __init__(s): s.it = iter([{"gray": np.repeat(x[None, None], b, 0).astype(np.float32)} for x in X])
        def get_next(s): return next(s.it, None)
    quantize_static(fp, q8, R(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                    weight_type=QuantType.QInt8, calibrate_method=CalibrationMethod.MinMax)
    return q8
def ms(p, b, h, w, n=40):
    so = ort.SessionOptions(); so.intra_op_num_threads = 1; so.log_severity_level = 3
    s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"]); x = (np.random.rand(b, 1, h, w) * 255).astype(np.float32)
    for _ in range(3): s.run(None, {"gray": x})
    t = []
    for _ in range(n):
        a = time.perf_counter(); s.run(None, {"gray": x}); t.append((time.perf_counter() - a) * 1000)
    return float(np.percentile(t, 50)), float(np.percentile(t, 99))
CASI = [(288, 512, 1), (288, 512, 2), (160, 256, 1), (160, 256, 2), (224, 384, 1), (288, 1024, 1), (288, 1536, 1), (200, 320, 1)]
R = {}
for h, w, b in CASI:
    R[f"{w}x{h}_b{b}"] = ms(esporta(h, w, b), b, h, w)
ref = R["512x288_b1"][0]
for k, (p50, p99) in R.items():
    R[k] = dict(mac_p50=round(p50, 2), mac_p99=round(p99, 2), rapporto=round(p50 / ref, 2), pi_stima_ms=round(93.9 * p50 / ref, 1))
    print(k, R[k])
json.dump(R, open(os.path.join(QUI, "banco_taglie_mac.json"), "w"), indent=1)
