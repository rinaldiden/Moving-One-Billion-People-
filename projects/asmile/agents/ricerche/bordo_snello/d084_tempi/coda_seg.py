"""D084: la coda della segmentazione (Resize dei 61 logit a 288x512 + ArgMax) pesa ~20% della rete (profilo Mac 1 thread).
Varianti SENZA riallenare, stessi pesi: le classi escono a 144x256 (Resize a meta') o a 72x128 (niente Resize, ArgMax sui logit
nativi a 1/4); a bordo si riportano a 288x512 con cv2.resize NEAREST (~0,1-0,3 ms). Scrive i modelli in --out.
Uso: python coda_seg.py <modello_in_uso.onnx> --out <cartella>"""
import argparse, os
import numpy as np, onnx
from onnx import numpy_helper

ap = argparse.ArgumentParser(); ap.add_argument("modello"); ap.add_argument("--out", required=True); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
base = os.path.splitext(os.path.basename(a.modello))[0]
for nome, hw in (("coda144", (144, 256)), ("coda72", None)):
    m = onnx.load(a.modello); g = m.graph
    if hw is not None:
        for i in g.initializer:
            if i.name == "sn_sz_nhwc":
                i.CopyFrom(numpy_helper.from_array(np.array([1, hw[0], hw[1], 61], np.int64), "sn_sz_nhwc"))
        oh, ow = hw
    else:
        rs = [n for n in g.node if n.op_type == "Resize" and n.output[0] == "sn_r"][0]
        for n in g.node:
            n.input[:] = ["sn_lt" if x == "sn_r" else x for x in n.input]
        g.node.remove(rs)
        oh, ow = 72, 128
    o = g.output[0]; d = o.type.tensor_type.shape.dim; d[1].dim_value = oh; d[2].dim_value = ow
    onnx.checker.check_model(m)
    p = os.path.join(a.out, f"{base}_{nome}.onnx"); onnx.save(m, p); print(p)
