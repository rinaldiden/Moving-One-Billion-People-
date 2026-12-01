#!/usr/bin/env python3
"""esporta.py — dal checkpoint migliore a ONNX (FP32) e ONNX INT8 statico (QDQ, per canale) per il Pi 5.

Grafo: ingresso 'gray' float32 1x1xHxW (0..255, camera OV9281 bianco e nero), uscita 'classi' uint8 1xHxW = id di
classi_pi.json (argmax e ricampionamento DENTRO il grafo: niente post-processing in Python sul Pi). Forma fissa.
INT8: onnxruntime.quantization.quantize_static, calibrazione su --n-calib ritagli VERI di sessioni di train (mai prova),
controllo: accordo pixel INT8 vs FP32 e mIoU sulla prova (onnxruntime CPU). Tempo CPU del Mac (2 thread) solo indicativo:
quello che conta e' la misura sul Pi (la fa /capo).
Uscite in ~/.asmile_seg_models/pi/: <nome>_fp32.onnx, <nome>_int8.onnx, <nome>_export.json
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/esporta.py <run_dir>/migliore.pt
"""
import json, os, random, sys, time
import numpy as np, cv2, torch

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from reti import RETI, ConArgmax  # noqa: E402
import train as T  # noqa: E402
import metriche  # noqa: E402

OUTD = os.path.expanduser("~/.asmile_seg_models/pi")


def leggi(r, w, h):
    img = cv2.imread(os.path.join(T.D, r["file"]), 0)
    if img.shape[1] != w or img.shape[0] != h:
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img.astype(np.float32)[None, None]


def miou_onnx(sess, rows, w, h, CL):
    nc = len(CL); cm = np.zeros((nc, nc), np.int64)
    for r in rows:
        y = cv2.imread(os.path.join(T.D, "lab", r["file"].split(os.sep, 1)[1]), 0)
        p = sess.run(None, {"gray": leggi(r, w, h)})[0][0]
        if p.shape != y.shape:
            p = cv2.resize(p, (y.shape[1], y.shape[0]), interpolation=cv2.INTER_NEAREST)
        m = y != 255
        cm += np.bincount(y[m].astype(np.int64) * nc + p[m].astype(np.int64), minlength=nc * nc).reshape(nc, nc)
    return metriche.iou_da_conf(cm, [v["chiave"] for v in CL])


def main():
    import onnxruntime as ort
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat
    from onnxruntime.quantization.shape_inference import quant_pre_process
    ck = sys.argv[1]; n_cal = int(sys.argv[2]) if len(sys.argv) > 2 else 300
    sd = torch.load(ck, map_location="cpu", weights_only=False)
    w, h, nc, rete = sd["w"], sd["h"], sd["nc"], sd["rete"]
    net = RETI[rete](nc); net.load_state_dict(sd["modello"]); net.eval()
    m = ConArgmax(net).eval()
    nome = f"asmile_seg_{rete}_{w}x{h}_{nc}cl"
    os.makedirs(OUTD, exist_ok=True)
    fp32 = os.path.join(OUTD, nome + "_fp32.onnx")
    x = torch.rand(1, 1, h, w) * 255
    torch.onnx.export(m, x, fp32, input_names=["gray"], output_names=["classi"], opset_version=17, dynamo=False)
    CL = T.CL
    _, rows = T.carica_indice(0.05)
    sp = json.load(open(T.SPLIT))
    tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"]]
    te = [r for r in rows if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
    random.Random(3).shuffle(tr)
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    s32 = ort.InferenceSession(fp32, so, providers=["CPUExecutionProvider"])
    # coerenza torch vs onnx
    with torch.no_grad():
        pt = m(torch.from_numpy(leggi(te[0], w, h))).numpy()
    on = s32.run(None, {"gray": leggi(te[0], w, h)})[0]
    acc_t = float((pt == on).mean())

    class R(CalibrationDataReader):
        def __init__(self):
            self.it = iter([{"gray": leggi(r, w, h)} for r in tr[:n_cal]])

        def get_next(self):
            return next(self.it, None)
    pre = os.path.join(OUTD, nome + "_pre.onnx")
    quant_pre_process(fp32, pre, skip_symbolic_shape=True)
    int8 = os.path.join(OUTD, nome + "_int8.onnx")
    # argmax/resize finali e l'ingresso grigio restano in float (sono poche operazioni)
    quantize_static(pre, int8, R(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                    weight_type=QuantType.QInt8, op_types_to_quantize=["Conv", "Add", "Mul", "AveragePool", "GlobalAveragePool", "Concat"])
    os.remove(pre)
    s8 = ort.InferenceSession(int8, so, providers=["CPUExecutionProvider"])
    agree = []
    for r in te[:100]:
        xi = leggi(r, w, h)
        agree.append(float((s32.run(None, {"gray": xi})[0] == s8.run(None, {"gray": xi})[0]).mean()))

    def tempo(s):
        xi = leggi(te[0], w, h)
        for _ in range(5):
            s.run(None, {"gray": xi})
        t = []
        for _ in range(30):
            t0 = time.time(); s.run(None, {"gray": xi}); t.append((time.time() - t0) * 1000)
        return dict(p50=round(float(np.percentile(t, 50)), 1), p95=round(float(np.percentile(t, 95)), 1))
    r32 = miou_onnx(s32, te, w, h, CL); r8 = miou_onnx(s8, te, w, h, CL)
    rep = dict(checkpoint=ck, rete=rete, w=w, h=h, nc=nc, fp32=fp32, int8=int8, opset=17,
               ingresso="gray float32 1x1x%dx%d, 0..255" % (h, w), uscita="classi uint8 1x%dx%d (id classi_pi.json)" % (h, w),
               accordo_torch_onnx=round(acc_t, 5), accordo_int8_fp32_pixel=round(float(np.mean(agree)), 4),
               miou_prova_001_fp32=round(r32["miou_presenti"], 4), miou_prova_001_int8=round(r8["miou_presenti"], 4),
               per_classe_fp32=r32["per_classe"], per_classe_int8=r8["per_classe"],
               mb_fp32=round(os.path.getsize(fp32) / 1e6, 1), mb_int8=round(os.path.getsize(int8) / 1e6, 1),
               ms_mac_cpu_2thread_fp32=tempo(s32), ms_mac_cpu_2thread_int8=tempo(s8), n_calib=n_cal,
               nota="tempi del Mac M4 Pro, NON del Pi: la misura vera e' sul Pi 5 (taskset 2 core, 3 min a regime caldo)")
    json.dump(rep, open(os.path.join(OUTD, nome + "_export.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if not k.startswith("per_classe")}, indent=1))


if __name__ == "__main__":
    main()
