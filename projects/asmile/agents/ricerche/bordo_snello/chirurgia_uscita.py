#!/usr/bin/env python3
"""chirurgia_uscita.py — asmile-bordo-snello, 09/12. Prende l'ONNX int8 IN USO (v1.1: c1_guaina_int8, stessa quantizzazione,
stessi pesi, bit per bit) e cambia SOLO la coda: oggi Resize bilineare dei 61 logit a 512x288 -> ArgMax.
  q2: Resize bilineare a 256x144 -> ArgMax (uint8) -> Resize nearest x2 a 512x288   (stessa uscita 1x288x512 uint8)
  q4: ArgMax a 1/4 (128x72) -> Resize nearest x4 a 512x288
Uscita: ~/.asmile_seg_models/pi/bordo_snello/chirurgia/<nome>_q2.onnx (mai accanto al modello in uso).
Uso: chirurgia_uscita.py [modello_int8.onnx]"""
import os, sys
import numpy as np, onnx
from onnx import helper, numpy_helper, TensorProto

IN = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia")


def opera(var):
    m = onnx.load(IN); g = m.graph
    nodi = list(g.node)
    rs = [n for n in nodi if n.op_type == "Resize" and n.output[0] == "/Resize_output_0"][0]
    am = [n for n in nodi if n.op_type == "ArgMax" and n.input[0] == "/Resize_output_0"][0]
    ca = [n for n in nodi if n.op_type == "Cast" and n.output[0] == "classi"][0]
    logit = rs.input[0]
    for n in (rs, am, ca):
        g.node.remove(n)
    H, W = 288, 512
    new = []
    if var == "q2":
        g.initializer.append(numpy_helper.from_array(np.array([1, 61, H // 2, W // 2], np.int64), "sn_sz_mezza"))
        new.append(helper.make_node("Resize", [logit, "", "", "sn_sz_mezza"], ["sn_logit_mezza"], mode="linear",
                                    coordinate_transformation_mode="half_pixel"))
        src = "sn_logit_mezza"
    else:
        src = logit
    new.append(helper.make_node("ArgMax", [src], ["sn_am"], axis=1, keepdims=1))
    new.append(helper.make_node("Cast", ["sn_am"], ["sn_am_u8"], to=TensorProto.UINT8))
    g.initializer.append(numpy_helper.from_array(np.array([1, 1, H, W], np.int64), "sn_sz_piena"))
    new.append(helper.make_node("Resize", ["sn_am_u8", "", "", "sn_sz_piena"], ["sn_piena"], mode="nearest",
                                coordinate_transformation_mode="asymmetric", nearest_mode="floor"))
    g.initializer.append(numpy_helper.from_array(np.array([1], np.int64), "sn_ax1"))
    new.append(helper.make_node("Squeeze", ["sn_piena", "sn_ax1"], ["classi"]))
    g.node.extend(new)
    onnx.checker.check_model(m)
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, os.path.basename(IN)[:-5] + f"_{var}.onnx")
    onnx.save(m, p)
    return p


if __name__ == "__main__":
    import onnxruntime as ort
    X = np.load(os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy"))
    s0 = ort.InferenceSession(IN, providers=["CPUExecutionProvider"])
    ref = np.stack([s0.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
    for v in ("q2", "q4"):
        p = opera(v)
        s = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
        y = np.stack([s.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X])
        assert y.shape == ref.shape and y.dtype == ref.dtype, (y.shape, y.dtype)
        print(p, "accordo con l'in uso", round(float((y == ref).mean()), 4))
