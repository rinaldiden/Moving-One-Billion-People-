#!/usr/bin/env python3
"""misura_ms_candidati.py — asmile-bordo-snello, 09/12. Quanto costano (ms) le reti candidate a 512x288, PRIMA di allenarle.

Per ogni candidata: pesi CASUALI (contano solo forma e operatori), ingresso grigio 1x1x288x512 0..255 come Asmile (GrayIn),
61 classi, uscita argmax uint8 a 512x288 (ConArgmax, come esporta.py). Export ONNX fp32 opset 17 + int8 statico QDQ
(per canale, U8S8, MinMax, come quantizza.py 'base') calibrato su 16 fotogrammi VERI (prova_pi/fotogrammi_200.npy).
Latenza: onnxruntime CPU, N thread, blocchi alterni (stesso carico per tutti), p50/p95. Parametri e MAC delle Conv dal grafo.
In piu' misura i file VERI: Asmile in uso (round4 c1 esclusi int8) e la copia r2 f1s1.

ATTENZIONE: e' il Mac (M4 Pro), non il Pi. Serve per l'ORDINE e il RAPPORTO fra reti; i ms del Pi 5 si stimano col rapporto
misurato sul Pi il 01/12 (round2 int8, 2 thread: 90,5 ms) e vanno VERIFICATI sul Pi (prova_pi_multi.sh). Mac carico da un
altro allenamento (MPS): i numeri assoluti sono rumorosi, i rapporti a blocchi alterni no.
Pesante? No: solo CPU, pochi minuti, niente MPS.
Uso: misura_ms_candidati.py [--thread 2,4] [--solo nome1,nome2] [--out risultati_ms_mac.json]"""
import argparse, json, os, sys, time
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi"))
sys.path.insert(0, MP)
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/ms_candidati")
FOTO = os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy")
VERI = {
    "IN_USO_c1_esclusi_int8": os.path.expanduser("~/.asmile_seg_models/pi/runs/round4/int8_asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina/"
                                                 "asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_esclusi_int8.onnx"),
    "c1_fp32": os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_fp32.onnx"),
    "round2_int8_(misurato_Pi_90.5ms)": os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx"),
    "r2_f1s1_int8": os.path.expanduser("~/.asmile_seg_models/pi/bordi/onnx/asmile_seg_ddrnet23slim_r2_512x288_61cl_f1s1_r2_hrpieno_int8.onnx"),
}
NC, H, W = 61, 288, 512


def costruisci(nome):
    import torch, torch.nn as nn, torch.nn.functional as F
    from reti import RETI, GrayIn

    class FPNLite(nn.Module):
        """Dorsale timm (1/4..1/32) + testa leggera stile PP-LiteSeg/FPN: laterali 1x1 a C canali, discesa con somma,
        3x3, classi a 1/8, poi rifinitura a 1/4 come la r4 di Asmile (logit su + delta coi dettagli 1/4)."""
        def __init__(self, dorsale, C=96, h=None, w=None):
            super().__init__()
            import timm
            self.inp = GrayIn()
            self.b = timm.create_model(dorsale, features_only=True, pretrained=False)
            red = self.b.feature_info.reduction(); ch = self.b.feature_info.channels()
            idx = {r: i for i, r in enumerate(red)}
            self.i4, self.i8, self.i16, self.i32 = idx[4], idx[8], idx[16], idx[32]
            self.l32 = nn.Sequential(nn.Conv2d(ch[self.i32], C, 1, bias=False), nn.BatchNorm2d(C), nn.ReLU())
            self.l16 = nn.Sequential(nn.Conv2d(ch[self.i16], C, 1, bias=False), nn.BatchNorm2d(C), nn.ReLU())
            self.l8 = nn.Sequential(nn.Conv2d(ch[self.i8], C, 1, bias=False), nn.BatchNorm2d(C), nn.ReLU())
            self.f = nn.Sequential(nn.Conv2d(C, C, 3, 1, 1, bias=False), nn.BatchNorm2d(C), nn.ReLU())
            self.cls = nn.Conv2d(C, NC, 1)
            self.r4 = nn.Sequential(nn.Conv2d(ch[self.i4], 32, 3, 1, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU())
            self.rout = nn.Conv2d(32 + NC, NC, 1)

        def forward(self, x):
            f = self.b(self.inp(x))
            up = lambda a, r: F.interpolate(a, size=r.shape[-2:], mode="bilinear", align_corners=False)
            p = self.l32(f[self.i32]); p = self.l16(f[self.i16]) + up(p, f[self.i16]); p = self.l8(f[self.i8]) + up(p, f[self.i8])
            o8 = self.cls(self.f(p)); o4 = up(o8, f[self.i4])
            return o4 + self.rout(torch.cat([o4, self.r4(f[self.i4])], 1))

    class LRASPP(nn.Module):
        def __init__(self):
            super().__init__()
            from torchvision.models.segmentation import lraspp_mobilenet_v3_large
            self.inp = GrayIn(); self.m = lraspp_mobilenet_v3_large(weights=None, weights_backbone=None, num_classes=NC)

        def forward(self, x):
            return self.m(self.inp(x))["out"]

    class SegFormer(nn.Module):
        def __init__(self, var="b0"):
            super().__init__()
            from transformers import SegformerConfig, SegformerForSemanticSegmentation
            cfg = SegformerConfig(num_labels=NC) if var == "b0" else SegformerConfig(num_labels=NC, hidden_sizes=[64, 128, 320, 512],
                                                                                     decoder_hidden_size=256, depths=[2, 2, 2, 2])
            self.inp = GrayIn(); self.m = SegformerForSemanticSegmentation(cfg)

        def forward(self, x):
            return self.m(pixel_values=self.inp(x)).logits

    if nome in RETI:
        return RETI[nome](NC)
    if nome == "ddrnet23slim_r4_p24":            # stessa rete piu' stretta (24 canali): quanto si risparmia?
        return RETI["ddrnet23slim_r4"](NC, planes=24, spp_planes=96, head_planes=48)
    if nome == "ddrnet23slim_r4_p40":            # piu' larga (40 canali): quanto costa una rete "piu' grande" della stessa famiglia?
        return RETI["ddrnet23slim_r4"](NC, planes=40, spp_planes=160, head_planes=80)
    if nome == "lraspp_mnv3l":
        return LRASPP()
    if nome == "segformer_b0":
        return SegFormer("b0")
    if nome.startswith("fpn_"):
        net = FPNLite(nome[4:])
        return net
    raise SystemExit("rete sconosciuta: " + nome)


CANDIDATE = ["ddrnet23slim_r4", "ddrnet23slim_r4_p24", "ddrnet23slim_r4_p40", "pidnet_s", "lraspp_mnv3l", "segformer_b0",
             "fpn_mobileone_s0", "fpn_repvit_m0_9", "fpn_efficientvit_b0", "fpn_efficientvit_b1", "fpn_fastvit_t8",
             "fpn_mobilenetv4_conv_small", "fpn_regnetx_004", "fpn_resnet18"]


def esporta(nome, h=H, w=W):
    import torch
    from reti import ConArgmax
    os.makedirs(OUT, exist_ok=True)
    tag = nome if (h, w) == (H, W) else f"{nome}_{w}x{h}"
    fp32 = os.path.join(OUT, tag + "_fp32.onnx"); q8 = os.path.join(OUT, tag + "_int8.onnx")
    if os.path.exists(fp32) and os.path.exists(q8):
        return fp32, q8
    torch.manual_seed(0)
    net = costruisci(nome).eval()
    if nome.startswith("fpn_mobileone") or nome.startswith("fpn_repvit") or nome.startswith("fpn_fastvit"):
        from timm.utils import reparameterize_model     # rami RepVGG/MobileOne fusi: e' la rete che girerebbe a bordo
        net = reparameterize_model(net)
    m = ConArgmax(net).eval()
    with torch.no_grad():
        torch.onnx.export(m, torch.rand(1, 1, h, w) * 255, fp32, input_names=["gray"], output_names=["classi"], opset_version=17, dynamo=False)
    from onnxruntime.quantization import quantize_static, CalibrationDataReader, QuantType, QuantFormat, CalibrationMethod
    X = np.load(FOTO)[::12][:16]
    if (h, w) != (H, W):
        X = X[:, H - h:, :w] if w == W else X                 # ritaglio del corridoio: si toglie il cielo (righe in alto)

    class R(CalibrationDataReader):
        def __init__(self):
            self.it = iter([{"gray": x[None, None].astype(np.float32)} for x in X])

        def get_next(self):
            return next(self.it, None)
    quantize_static(fp32, q8, R(), quant_format=QuantFormat.QDQ, per_channel=True, activation_type=QuantType.QUInt8,
                    weight_type=QuantType.QInt8, calibrate_method=CalibrationMethod.MinMax)
    return fp32, q8


def mac_param(path):
    import onnx
    from onnx import shape_inference, numpy_helper
    m = shape_inference.infer_shapes(onnx.load(path)); g = m.graph
    init = {i.name: numpy_helper.to_array(i) for i in g.initializer}
    shp = {v.name: [d.dim_value for d in v.type.tensor_type.shape.dim] for v in list(g.value_info) + list(g.output) + list(g.input)}
    mac = 0
    for n in g.node:
        if n.op_type in ("Conv",) and n.input[1] in init:
            wt = init[n.input[1]]; o = shp.get(n.output[0])
            if o and len(o) == 4:
                mac += int(np.prod(o)) * int(np.prod(wt.shape[1:]))
        if n.op_type in ("MatMul", "Gemm") and len(n.input) > 1 and n.input[1] in init:
            wt = init[n.input[1]]; o = shp.get(n.output[0])
            if o:
                mac += int(np.prod(o)) * int(wt.shape[0])
    return dict(param_M=round(sum(v.size for v in init.values()) / 1e6, 2), gmac=round(mac / 1e9, 3), nodi=len(g.node),
                operatori=sorted({n.op_type for n in g.node} - {"QuantizeLinear", "DequantizeLinear"}))


def tempi(mods, thr, giri=6, n=25):
    import onnxruntime as ort
    X = np.load(FOTO)
    S = {}
    for k, p in mods.items():
        so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
        S[k] = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    nomi_in = {k: s.get_inputs()[0] for k, s in S.items()}
    def ingresso(k, i):
        h, w = nomi_in[k].shape[2], nomi_in[k].shape[3]
        x = X[i % 200]
        if (h, w) != (H, W):
            x = x[H - h:, :w]
        return {nomi_in[k].name: x[None, None].astype(np.float32)}
    T = {k: [] for k in S}
    for k in S:
        for i in range(5):
            S[k].run(None, ingresso(k, i))
    ks = list(S)
    for gi in range(giri):
        for k in (ks if gi % 2 == 0 else ks[::-1]):
            for i in range(n):
                inp = ingresso(k, i)
                t0 = time.perf_counter(); S[k].run(None, inp); T[k].append((time.perf_counter() - t0) * 1000)
    return {k: dict(p50=round(float(np.percentile(t, 50)), 2), p95=round(float(np.percentile(t, 95)), 2)) for k, t in T.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--thread", default="2,4"); ap.add_argument("--solo", default="")
    ap.add_argument("--crop", default="512x224,512x192", help="ritagli del corridoio (senza cielo) per la rete in uso")
    ap.add_argument("--out", default=os.path.join(QUI, "risultati_ms_mac.json"))
    a = ap.parse_args()
    cand = [c for c in (a.solo.split(",") if a.solo else CANDIDATE) if c]
    mods, strut, err = {}, {}, {}
    for k, p in VERI.items():
        if os.path.exists(p):
            mods[k] = p
    for c in cand:
        try:
            t0 = time.time(); fp32, q8 = esporta(c)
            strut[c] = mac_param(fp32); mods[c + "_int8"] = q8; mods[c + "_fp32"] = fp32
            print(f"[export] {c}: {strut[c]['param_M']} M par, {strut[c]['gmac']} GMAC, {time.time() - t0:.0f} s", flush=True)
        except Exception as e:
            err[c] = repr(e)[:300]; print(f"[export] {c} ERRORE {err[c]}", flush=True)
    for cr in [x for x in a.crop.split(",") if x]:
        w, h = map(int, cr.split("x"))
        try:
            fp32, q8 = esporta("ddrnet23slim_r4", h, w); k = f"ddrnet23slim_r4_{cr}"
            strut[k] = mac_param(fp32); mods[k + "_int8"] = q8
        except Exception as e:
            err["crop_" + cr] = repr(e)[:300]
    res = dict(data=time.strftime("%Y-%m-%d %H:%M"), macchina="Mac M4 Pro CPU (carico da un altro allenamento MPS)",
               struttura=strut, errori=err, latenza_ms={})
    for thr in [int(t) for t in a.thread.split(",")]:
        res["latenza_ms"][f"{thr}_thread"] = tempi(mods, thr)
        print(json.dumps(res["latenza_ms"][f"{thr}_thread"], indent=0), flush=True)
    json.dump(res, open(a.out, "w"), indent=1)
    print("scritto", a.out)


if __name__ == "__main__":
    main()
