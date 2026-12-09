#!/usr/bin/env python3
"""varianti_uscita.py — asmile-bordo-snello, 09/12. Strada "runtime" senza riallenare: stessa rete e STESSI PESI di Asmile in uso
(round4 c1), cambia solo come esce la mappa delle classi.

Oggi (esporta.py ConArgmax): logit 61 canali a 1/4 (128x72) -> bilineare a 512x288 (61 x 147 456 valori) -> argmax.
PP-MobileSeg (arXiv 2304.05152) indica il ricampionamento finale di TUTTE le classi come il pezzo piu' caro a bordo.
Varianti:
  A_inuso    come oggi
  B_q4       argmax a 1/4 (128x72) -> uint8 -> nearest a 512x288 (ripetizione 4x4)
  C_q2       bilineare a 256x144 -> argmax -> nearest x2
  D_q4_raw   argmax a 1/4, uscita 72x128 uint8 (l'ingrandimento lo fa chi legge, se serve)
Per ognuna: ONNX fp32 + int8 QDQ 'esclusi' (stessi nodi in float di quantizza.py), calibrato su 31 fotogrammi veri di prova
(NON quelli del modello in uso: per l'accordo si confronta anche A ricalibrato), latenza Mac a blocchi alterni 2 e 4 thread,
accordo pixel con l'ONNX IN USO sui 200 fotogrammi di prova.
Leggero: CPU, pochi minuti. Uscite in ~/.asmile_seg_models/pi/bordo_snello/varianti_uscita/ (mai accanto al modello in uso)."""
import json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi"))
sys.path.insert(0, MP)
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/varianti_uscita")
CK = os.path.expanduser("~/.asmile_seg_models/pi/runs/ddrnet23slim_r4_512x288_c1_guaina/migliore.pt")
IN_USO = os.path.expanduser("~/.asmile_seg_models/pi/runs/round4/int8_asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina/"
                            "asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_esclusi_int8.onnx")
IN_USO_FP32 = os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_fp32.onnx")
FOTO = os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy")


def rete():
    import torch
    from reti import RETI
    net = RETI["ddrnet23slim_r4"](61)
    sd = torch.load(CK, map_location="cpu", weights_only=False)
    sd = sd["modello"]
    mancanti = net.load_state_dict(sd, strict=False)
    assert not mancanti.missing_keys, mancanti.missing_keys[:5]
    return net.eval()


def wrapper(net, var):
    import torch, torch.nn as nn, torch.nn.functional as F

    class Wr(nn.Module):
        def __init__(self):
            super().__init__(); self.net = net

        def forward(self, x):
            y = self.net(x)                                         # 1x61x72x128
            H, W = int(x.shape[-2]), int(x.shape[-1])
            if var == "A_inuso":
                return torch.argmax(F.interpolate(y, size=(H, W), mode="bilinear", align_corners=False), 1).to(torch.uint8)
            if var == "C_q2":
                c = torch.argmax(F.interpolate(y, size=(H // 2, W // 2), mode="bilinear", align_corners=False), 1, keepdim=True)
                return F.interpolate(c.float(), size=(H, W), mode="nearest")[:, 0].to(torch.uint8)
            c = torch.argmax(y, 1, keepdim=True)
            if var == "D_q4_raw":
                return c[:, 0].to(torch.uint8)
            return F.interpolate(c.float(), size=(H, W), mode="nearest")[:, 0].to(torch.uint8)
    return Wr().eval()


def main():
    import torch, onnxruntime as ort
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat, CalibrationMethod
    from quantizza import sensibili
    os.makedirs(OUT, exist_ok=True)
    X = np.load(FOTO)
    net = rete()
    mods = {"IN_USO_c1_esclusi_int8": IN_USO, "IN_USO_fp32": IN_USO_FP32}
    for var in ["A_inuso", "B_q4", "C_q2", "D_q4_raw"]:
        fp32 = os.path.join(OUT, f"c1_{var}_fp32.onnx"); q8 = os.path.join(OUT, f"c1_{var}_esclusi_int8.onnx")
        with torch.no_grad():
            torch.onnx.export(wrapper(net, var), torch.from_numpy(X[0][None, None].astype(np.float32)), fp32,
                              input_names=["gray"], output_names=["classi"], opset_version=17, dynamo=False)

        class R(CalibrationDataReader):
            def __init__(self):
                self.it = iter([{"gray": x[None, None].astype(np.float32)} for x in X[1::6][:31]])

            def get_next(self):
                return next(self.it, None)
        quantize_static(fp32, q8, R(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                        weight_type=QuantType.QInt8, calibrate_method=CalibrationMethod.MinMax, nodes_to_exclude=sensibili(fp32),
                        extra_options={"CalibMaxIntermediateOutputs": 2})
        mods[f"{var}_fp32"] = fp32; mods[f"{var}_int8"] = q8
    res = dict(data=time.strftime("%Y-%m-%d %H:%M"), macchina="Mac M4 Pro CPU (altro allenamento MPS in corso)", latenza_ms={}, accordo={})
    # accordo con l'ONNX in uso (200 fotogrammi)
    s0 = ort.InferenceSession(IN_USO, providers=["CPUExecutionProvider"])
    ref = np.stack([s0.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
    for k, p in mods.items():
        s = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
        y = np.stack([s.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
        if y.shape[1:] != ref.shape[1:]:
            y = y.repeat(4, 1).repeat(4, 2)
        res["accordo"][k] = round(float((y == ref).mean()), 4)
    for thr in (2, 4):
        S = {}
        for k, p in mods.items():
            so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
            S[k] = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
        T = {k: [] for k in S}
        for k in S:
            for i in range(5):
                S[k].run(None, {"gray": X[i][None, None].astype(np.float32)})
        ks = list(S)
        for gi in range(8):
            for k in (ks if gi % 2 == 0 else ks[::-1]):
                for i in range(25):
                    inp = {"gray": X[i][None, None].astype(np.float32)}
                    t0 = time.perf_counter(); S[k].run(None, inp); T[k].append((time.perf_counter() - t0) * 1000)
        res["latenza_ms"][f"{thr}_thread"] = {k: dict(p50=round(float(np.percentile(t, 50)), 2), p95=round(float(np.percentile(t, 95)), 2))
                                               for k, t in T.items()}
    json.dump(res, open(os.path.join(QUI, "risultati_varianti_uscita_mac.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
