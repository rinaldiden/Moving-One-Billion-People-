#!/usr/bin/env python3
"""esporta.py — dal checkpoint migliore a ONNX (FP32) e ONNX INT8 statico (QDQ, per canale) per il Pi 5.

Grafo: ingresso 'gray' float32 1x1xHxW (0..255, camera OV9281 bianco e nero), uscita 'classi' uint8 1xHxW = id di
classi_pi.json (argmax e ricampionamento DENTRO il grafo: niente post-processing in Python sul Pi). Forma fissa.
INT8: onnxruntime.quantization.quantize_static, calibrazione su --n-calib ritagli VERI di sessioni di train (mai prova),
controllo: accordo pixel INT8 vs FP32 e mIoU sulla prova (onnxruntime CPU). Tempo CPU del Mac (2 thread) solo indicativo:
quello che conta e' la misura sul Pi (la fa /capo).
Uscite in ~/.asmile_seg_models/pi/: <nome>_fp32.onnx, <nome>_int8.onnx, <nome>_export.json
Piano B Hailo (sempre): <nome>_hailo_fp32_opset13.onnx (ingresso statico 1x3xHxW normalizzato, uscita logit) e
calib_hailo/ (~500 ritagli di train, NHWC uint8, README con risoluzione, normalizzazione, canali).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/esporta.py <run_dir>/migliore.pt
"""
import json, os, random, sys, time
import numpy as np, cv2, torch

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from reti import RETI, ConArgmax  # noqa: E402
import train as T  # noqa: E402
import metriche  # noqa: E402

OUTD = os.environ.get("ASMILE_ESPORTA_DIR") or os.path.expanduser("~/.asmile_seg_models/pi")   # 08/12: copie di prova -> bordi/onnx (mai accanto all'export in uso)


def leggi(r, w, h):
    img = cv2.imread(os.path.join(T.D, r["file"]), 0)
    if img.shape[1] != w or img.shape[0] != h:
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img.astype(np.float32)[None, None]


def miou_onnx(sess, rows, w, h, CL):
    nc = len(CL); cm = np.zeros((nc, nc), np.int64)
    for r in rows:
        y = metriche.leggi_lab(T.D, r)
        p = sess.run(None, {"gray": leggi(r, w, h)})[0][0]
        if p.shape != y.shape:
            p = cv2.resize(p, (y.shape[1], y.shape[0]), interpolation=cv2.INTER_NEAREST)
        m = y != 255
        cm += np.bincount(y[m].astype(np.int64) * nc + p[m].astype(np.int64), minlength=nc * nc).reshape(nc, nc)
    return metriche.iou_da_conf(cm, [v["chiave"] for v in CL])


def semplifica(path):
    """onnx-simplifier: piega le costanti (via Shape/Gather/Slice/Cast dal tracciamento) -> grafo statico."""
    import onnx, onnxsim
    m, ok = onnxsim.simplify(onnx.load(path))
    if ok:
        onnx.save(m, path)
    return ok


class PerHailo(torch.nn.Module):
    """Piano B Hailo (approvato 01/12): ingresso STATICO 1x3xHxW gia' normalizzato (la normalizzazione la fa il .alls
    dell'Hailo: normalization(mean, std) su 0..255), uscita = logit 1xNCxH/8xW/8 (argmax e ricampionamento sull'host).
    Nessun operatore dinamico: forma fissa, opset 13."""
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x3):
        n = self.net
        orig = n.inp
        n.inp = torch.nn.Identity()
        try:
            return n(x3)
        finally:
            n.inp = orig


def esporta_hailo(net, nome, w, h, tr, n=500):
    import onnx
    path = os.path.join(OUTD, nome + "_hailo_fp32_opset13.onnx")
    torch.onnx.export(PerHailo(net).eval(), torch.randn(1, 3, h, w), path, input_names=["input_3ch_norm"], output_names=["logit"],
                      opset_version=13, dynamo=False)
    semplifica(path)
    ops = sorted({nd.op_type for nd in onnx.load(path).graph.node})
    # set di calibrazione: ~500 ritagli di sessioni di TRAIN, vari per unita'/luce (stratificati per luminosita')
    cd = os.path.join(OUTD, "calib_hailo"); os.makedirs(cd, exist_ok=True)
    rows = sorted(tr, key=lambda r: (r["unita"], r["file"]))
    lum = []
    for r in rows:
        lum.append(float(cv2.imread(os.path.join(T.D, r["file"]), 0).mean()))
    order = np.argsort(lum); pick = [rows[i] for i in order[np.linspace(0, len(order) - 1, min(n, len(order))).astype(int)]]
    arr = np.stack([np.repeat(leggi(r, w, h)[0, 0][..., None], 3, -1).astype(np.uint8) for r in pick])
    np.save(os.path.join(cd, f"calib_{w}x{h}_nhwc_uint8.npy"), arr)
    with open(os.path.join(cd, f"calib_{w}x{h}_elenco.txt"), "w") as fo:
        fo.write("\n".join(r["file"] for r in pick) + "\n")
    open(os.path.join(cd, "README.md"), "w").write(f"""# Set di calibrazione Hailo — modello segmentazione Pi (maestro, {time.strftime('%Y-%m-%d')})
- File: `calib_{w}x{h}_nhwc_uint8.npy` = {len(pick)} ritagli, forma (N, {h}, {w}, 3), uint8 0..255, ordine NHWC.
- Origine: dataset corridoio (training/segmentation/dataset_corridoio/manifest.csv), SOLO sessioni di train (mai prova/val),
  stratificati per luminosita' (dal piu' scuro al piu' chiaro), unita': {sorted(set(r['unita'] for r in pick))}. Elenco: `calib_{w}x{h}_elenco.txt`.
- Risoluzione: {w}x{h} (larghezza x altezza), uguale all'ingresso del modello.
- Canali: camera OV9281 in BIANCO E NERO -> il grigio e' replicato identico su 3 canali (R=G=B), quindi l'ordine RGB/BGR non conta.
- Normalizzazione (da mettere nel .alls, NON nel file): mean = [123.675, 116.28, 103.53], std = [58.395, 57.12, 57.375]
  (ImageNet su scala 0..255), cioe' `normalization1 = normalization([123.675, 116.28, 103.53], [58.395, 57.12, 57.375])`.
- Modello: `{os.path.basename(path)}` — ingresso statico 1x3x{h}x{w} gia' normalizzato, uscita logit 1xNCx{h // 8}x{w // 8}
  (NC = classi di training/segmentation/modello_pi/classi_pi.json, indice stabile); argmax + ricampionamento sull'host.
- Operatori nel grafo: {', '.join(ops)}.
- Compilazione Hailo NON fatta (il Dataflow Compiler gira solo su Linux x86).
""")
    return dict(hailo_onnx=path, hailo_opset=13, hailo_operatori=ops, calib_hailo=cd, calib_n=len(pick))


def main():
    import onnxruntime as ort
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat
    from onnxruntime.quantization.shape_inference import quant_pre_process
    ck = sys.argv[1]; n_cal = int(sys.argv[2]) if len(sys.argv) > 2 else 101   # 03/12: 300 senza lotti = RAM a rischio (vedi quantizza.py)
    n_cal -= 1 - n_cal % 2                    # dispari: ORT 1.21 da errore se l ultimo lotto da 2 resta vuoto
    sd = torch.load(ck, map_location="cpu", weights_only=False)
    w, h, nc, rete = sd["w"], sd["h"], sd["nc"], sd["rete"]
    net = RETI[rete](nc); net.load_state_dict(sd["modello"]); net.eval()
    m = ConArgmax(net).eval()
    giro = os.path.basename(os.path.dirname(os.path.abspath(ck))).split(f"{w}x{h}_", 1)[-1]   # 01/12: round2, agg_20261202...
    nome = f"asmile_seg_{rete}_{w}x{h}_{nc}cl" + ("" if giro == "round1" else "_" + giro)      # round1 tiene il nome di prima
    os.makedirs(OUTD, exist_ok=True)
    fp32 = os.path.join(OUTD, nome + "_fp32.onnx")
    x = torch.rand(1, 1, h, w) * 255
    torch.onnx.export(m, x, fp32, input_names=["gray"], output_names=["classi"], opset_version=17, dynamo=False)
    semplifica(fp32)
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
                    weight_type=QuantType.QInt8, op_types_to_quantize=["Conv", "Add", "Mul", "AveragePool", "GlobalAveragePool", "Concat"],
                    extra_options={"CalibMaxIntermediateOutputs": 2})   # a lotti: RAM limitata (n_cal dispari)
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
    if not os.environ.get("ASMILE_NO_HAILO"):       # round4: i candidati non riscrivono calib_hailo/ (200 MB, disco stretto)
        rep.update(esporta_hailo(net, nome, w, h, tr))
    json.dump(rep, open(os.path.join(OUTD, nome + "_export.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in rep.items() if not k.startswith("per_classe")}, indent=1))


if __name__ == "__main__":
    main()
