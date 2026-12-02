#!/usr/bin/env python3
"""esporta_distanza.py — ONNX del modello piccolino CON la testa distanza (notte 01/12, avoid dentro il piccolino).
Grafo: ingresso 'gray' float32 1x1x288x512 (0..255, come il modello in uso), DUE uscite:
  'classi'   uint8 1x288x512   (identiche al modello in uso: in fase A la base e' congelata)
  'distanza' float32 1x36x64   metri a 1/8 (z = 1/q, 0,5-15 m): chi la usa campiona solo il corridoio
INT8 statico come esporta.py (QDQ, per canale) calibrato su fotogrammi del dataset distanza; si confronta:
classi INT8 nuovo == classi INT8 del modello in uso (stesso grafo di base), distanza INT8 vs FP32 vs SGBM sulla prova.
Se la distanza INT8 perde troppo (errore mediano > 2x FP32) la testa resta in float: --testa-float.
Uso: ~/.asmile_depth_venv/bin/python esporta_distanza.py <runs/ddrnet23slim_512x288_distanza_A/migliore.pt> [--testa-float]
"""
import json, os, sys, time, random
import numpy as np, cv2, torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from reti import RETI   # noqa: E402
import train_distanza as TD   # noqa: E402

OUTD = os.path.expanduser("~/.asmile_seg_models/pi")


class DueUscite(nn.Module):
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        seg, q = self.net(x)
        seg = F.interpolate(seg, size=(int(x.shape[-2]), int(x.shape[-1])), mode="bilinear", align_corners=False)
        return torch.argmax(seg, dim=1).to(torch.uint8), (1.0 / q)[:, 0]


def main():
    import onnxruntime as ort
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat
    from onnxruntime.quantization.shape_inference import quant_pre_process
    ck = sys.argv[1]; testa_float = "--testa-float" in sys.argv
    sd = torch.load(ck, map_location="cpu", weights_only=False)
    base = RETI["ddrnet23slim"](TD.NC); net = TD.DDRNetDistanza(base); net.load_state_dict(sd["modello"]); net.eval()
    m = DueUscite(net).eval()
    nome = "asmile_seg_ddrnet23slim_512x288_61cl_" + os.path.basename(os.path.dirname(os.path.abspath(ck))).split("512x288_", 1)[-1]
    fp32 = os.path.join(OUTD, nome + "_fp32.onnx")
    torch.onnx.export(m, torch.rand(1, 1, 288, 512) * 255, fp32, input_names=["gray"], output_names=["classi", "distanza"],
                      opset_version=17, dynamo=False)
    sp = json.load(open(os.path.join(HERE, "split_distanza.json")))
    righe = [json.loads(l) for l in open(os.path.join(TD.DS_DIST, "indice.jsonl"))]
    tr = [r for r in righe if r["sessione"] in sp["train"]]; te = [r for r in righe if r["sessione"] in sp["prova"]]
    random.Random(3).shuffle(tr)
    leggi = lambda r: cv2.imread(os.path.join(TD.DS_DIST, "img", r["file"]), 0).astype(np.float32)[None, None]
    gt = lambda r: cv2.imread(os.path.join(TD.DS_DIST, "dist", r["file"]), -1).astype(np.float32) / 1000.0

    class Rd(CalibrationDataReader):
        def __init__(self):
            self.it = iter([{"gray": leggi(r)} for r in tr[:300]])

        def get_next(self):
            return next(self.it, None)
    pre = os.path.join(OUTD, nome + "_pre.onnx"); quant_pre_process(fp32, pre, skip_symbolic_shape=True)
    int8 = os.path.join(OUTD, nome + "_int8.onnx")
    kw = {}
    if testa_float:
        import onnx
        g = onnx.load(pre).graph
        kw["nodes_to_exclude"] = [n.name for n in g.node if "testa_dist" in n.name]
    quantize_static(pre, int8, Rd(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                    weight_type=QuantType.QInt8, op_types_to_quantize=["Conv", "Add", "Mul", "AveragePool", "GlobalAveragePool", "Concat"], **kw)
    os.remove(pre)
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    s32 = ort.InferenceSession(fp32, so, providers=["CPUExecutionProvider"]); s8 = ort.InferenceSession(int8, so, providers=["CPUExecutionProvider"])
    uso = os.path.join(OUTD, "asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx")
    su = ort.InferenceSession(uso, so, providers=["CPUExecutionProvider"]) if os.path.exists(uso) else None
    acc_uso, e32, e8 = [], [], []
    pe = os.path.join(OUTD, "maschera_ego_256x144.npy")
    ego = np.load(pe) if os.path.exists(pe) else None          # sagoma fissa della bici: esclusa come in allenamento
    for r in te[::max(1, len(te) // 150)]:              # sparsi su tutte le sessioni di prova (non solo la prima, in garage)
        x = leggi(r); z = gt(r); mk = (z > 0) if ego is None else ((z > 0) & ~ego)
        c8, d8 = s8.run(None, {"gray": x}); c32, d32 = s32.run(None, {"gray": x})
        if su is not None:
            acc_uso.append(float((c8[0] == su.run(None, {"gray": x})[0][0]).mean()))
        if mk.sum() < 50:
            continue
        for d, lst in ((d32, e32), (d8, e8)):
            dz = cv2.resize(d[0], (z.shape[1], z.shape[0]), interpolation=cv2.INTER_LINEAR)
            lst.append(float(np.median(np.abs(dz[mk] - z[mk]) / z[mk])))

    def tempo(s):
        x = leggi(te[0])
        for _ in range(5):
            s.run(None, {"gray": x})
        t = []
        for _ in range(30):
            t0 = time.time(); s.run(None, {"gray": x}); t.append((time.time() - t0) * 1000)
        return round(float(np.percentile(t, 50)), 1)
    # regressione 02/12: la segmentazione INT8 (quella che va sul Pi) contro le ETICHETTE del test fisso, accanto al round2 INT8
    import esporta as E, train as T
    _, rs = T.carica_indice(0.05); sps = json.load(open(T.SPLIT))
    te_seg = [r for r in rs if r["sessione"] in sps["prova"] and r["unita"] == "asmile-001"]
    m8 = E.miou_onnx(s8, te_seg, 512, 288, T.CL); mu = E.miou_onnx(su, te_seg, 512, 288, T.CL) if su is not None else None
    seg_int8 = dict(miou_nuovo_int8=round(m8["miou_presenti"], 4), miou_round2_int8=round(mu["miou_presenti"], 4) if mu else None,
                    n_prova=len(te_seg))
    rep = dict(checkpoint=ck, fp32=fp32, int8=int8, testa_float=testa_float, segmentazione_int8_vs_etichette=seg_int8,
               classi_int8_uguali_al_modello_in_uso=round(float(np.mean(acc_uso)), 5) if acc_uso else None,
               errore_rel_mediano_distanza_fp32=round(float(np.median(e32)), 4), errore_rel_mediano_distanza_int8=round(float(np.median(e8)), 4),
               ms_mac_2thread_int8_nuovo=tempo(s8), ms_mac_2thread_int8_in_uso=tempo(su) if su else None,
               nota="tempi del Mac, non del Pi: la misura vera e' prova_pi.sh sul Pi 5")
    json.dump(rep, open(os.path.join(OUTD, nome + "_export.json"), "w"), indent=1)
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
