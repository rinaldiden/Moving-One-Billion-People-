#!/usr/bin/env python3
"""bordi_tempo.py — stessi ms? Latenza ONNX (Mac CPU, onnxruntime, N thread) di piu' modelli A BLOCCHI ALTERNATI (stesso
carico della macchina per tutti), + parametri e MAC delle Conv dal grafo FP32 (stessa architettura = stessi numeri).
Uso: bordi_tempo.py --int8 a.onnx,b.onnx --fp32 a_fp32.onnx,b_fp32.onnx [--thread 4] [--giri 6] [--n 50]"""
import argparse, json, time
import numpy as np


def mac_param(path):
    import onnx
    from onnx import shape_inference, numpy_helper
    m = shape_inference.infer_shapes(onnx.load(path))
    g = m.graph
    init = {i.name: numpy_helper.to_array(i) for i in g.initializer}
    shp = {}
    for v in list(g.value_info) + list(g.output) + list(g.input):
        d = [x.dim_value for x in v.type.tensor_type.shape.dim]
        shp[v.name] = d
    mac = 0
    for n in g.node:
        if n.op_type == "Conv" and n.input[1] in init:
            w = init[n.input[1]]; o = shp.get(n.output[0])
            if o and len(o) == 4:
                mac += int(np.prod(o)) * int(np.prod(w.shape[1:]))
    par = int(sum(v.size for v in init.values()))
    return dict(param=par, mac_conv=mac, nodi=len(g.node), operatori=sorted({n.op_type for n in g.node}))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--int8", default=""); ap.add_argument("--fp32", default="")
    ap.add_argument("--thread", type=int, default=4); ap.add_argument("--giri", type=int, default=6); ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    import onnxruntime as ort
    res = {}
    for p in [x for x in a.fp32.split(",") if x]:
        res.setdefault("struttura", {})[p] = mac_param(p)
    mods = [x for x in a.int8.split(",") if x]
    so = ort.SessionOptions(); so.intra_op_num_threads = a.thread; so.inter_op_num_threads = 1
    S = {p: ort.InferenceSession(p, so, providers=["CPUExecutionProvider"]) for p in mods}
    rng = np.random.RandomState(0)
    x = (rng.rand(1, 1, 288, 512) * 255).astype(np.float32)
    T = {p: [] for p in mods}
    for p in mods:
        for _ in range(10):
            S[p].run(None, {"gray": x})
    for gi in range(a.giri):
        for p in (mods if gi % 2 == 0 else mods[::-1]):
            for _ in range(a.n):
                t0 = time.perf_counter(); S[p].run(None, {"gray": x}); T[p].append((time.perf_counter() - t0) * 1000)
    res["latenza_ms"] = {p: dict(p50=round(float(np.percentile(t, 50)), 2), p95=round(float(np.percentile(t, 95)), 2),
                                 media=round(float(np.mean(t)), 2), n=len(t)) for p, t in T.items()}
    res["thread"] = a.thread
    print(json.dumps(res, indent=1))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
