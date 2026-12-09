#!/usr/bin/env python3
"""fusa_ms.py — asmile-bordo-snello 09/12. VISIONE FUSA (Daniele): quanto costa una rete sola segmentazione + stereo rispetto
alle due reti separate di oggi? Pesi CASUALI (contano forma e operatori), fp32 su entrambe (l'int8 a pesi casuali della
stereo non ha senso), Mac CPU, 1 e 2 thread, blocchi alterni.
  SEPARATE: c1 (ddrnet23slim_r4, coda come in uso) sull'immagine di riferimento + stereo AsmileStereoFine (fine4) sulle due.
  FUSA:     la stereo fine4 com'e' (estrattore leggero sulle due immagini) + il tronco della segmentazione che parte dalle
            feature 1/4 della stereo (24 canali -> 1x1 -> 32) invece che dal suo conv1 (2 conv su 3 canali) e riceve anche la
            disparita' a 1/4 come canale in piu'. Un solo grafo, due ingressi, due uscite.
Stima a tavolino: ~-3,5% di MAC (si risparmia il conv1 della segmentazione, 0,12 GMAC su 3,4).
Uso: fusa_ms.py"""
import json, os, sys, time
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
sys.argv = sys.argv[:1]
import reti  # noqa: E402
import train_stereo as TS  # noqa: E402
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/fusa"); os.makedirs(OUT, exist_ok=True)


class SegDaStereo(reti.DDRNet23SlimR4):
    def __init__(self):
        super().__init__(61)
        self.conv1 = nn.Sequential(nn.Conv2d(24 + 1, 32, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True))

    def forward_da4(self, a4, d4):
        x = self.conv1(torch.cat([a4, d4 / 48.0], 1))
        l1 = self.layer1(x); l2 = self.layer2(self.relu(l1)); l3 = self.layer3(self.relu(l2))
        x_ = self.layer3_(self.relu(l2)); x = l3 + self.down3(self.relu(x_)); x_ = x_ + reti.up(self.compression3(self.relu(l3)), x_)
        l4 = self.layer4(self.relu(x)); x_ = self.layer4_(self.relu(x_)); x = l4 + self.down4(self.relu(x_))
        x_ = x_ + reti.up(self.compression4(self.relu(l4)), x_); x_ = self.layer5_(self.relu(x_))
        x = reti.up(self.spp(self.layer5(self.relu(x))), x_)
        o4 = reti.up(self.final_layer(x + x_), l1)
        return o4 + self.rif_out(torch.cat([o4, self.rif_feat(self.relu(l1))], 1))


class Fusa(nn.Module):
    def __init__(self):
        super().__init__(); self.st = TS.AsmileStereoFine(); self.seg = SegDaStereo()

    def forward(self, a, b):
        st = self.st
        a2 = st.f4[0](a / 255.0 - 0.5); b2 = st.f4[0](b / 255.0 - 0.5); a4 = st.f4[1](a2); b4 = st.f4[1](b2)
        fa = F.normalize(st.f8(a4), dim=1); fb = F.normalize(st.f8(b4), dim=1); W = fa.shape[-1]
        corr = [(fa * fb).sum(1, keepdim=True)] + [F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)) for d in range(1, st.d_max)]
        p = torch.softmax(st.agg(torch.cat(corr + [fa], 1)), 1)
        d8 = (p * torch.arange(st.d_max, dtype=p.dtype).view(1, -1, 1, 1)).sum(1, keepdim=True)
        d4 = F.interpolate(d8, scale_factor=2, mode="bilinear", align_corners=False) * 2
        d4 = d4 + st.rit(torch.cat([a4, d4 / 48.0], 1))
        q4a, q4b = F.normalize(st.p4(a4), dim=1), F.normalize(st.p4(b4), dim=1)
        e4 = d4 + st.r4(torch.cat([TS.corr_locale(q4a, q4b, d4, 3), a4, d4 / 48.0], 1))
        d2 = F.interpolate(e4, scale_factor=2, mode="bilinear", align_corners=False) * 2
        q2a, q2b = F.normalize(st.p2(a2), dim=1), F.normalize(st.p2(b2), dim=1)
        e2 = d2 + st.r2(torch.cat([TS.corr_locale(q2a, q2b, d2, 2), a2, d2 / 96.0], 1))
        y = self.seg.forward_da4(a4, e4)
        cl = torch.argmax(F.interpolate(y, size=(288, 512), mode="bilinear", align_corners=False), 1).to(torch.uint8)
        return cl, e2 * 2.0


def esporta(m, nome, ingressi, nomi_in, nomi_out):
    p = os.path.join(OUT, nome + ".onnx")
    with torch.no_grad():
        torch.onnx.export(m.eval(), ingressi, p, input_names=nomi_in, output_names=nomi_out, opset_version=17, dynamo=False)
    return p


def main():
    import onnxruntime as ort
    torch.manual_seed(0)
    a = torch.rand(1, 1, 288, 512) * 255; b = torch.rand(1, 1, 288, 512) * 255
    p_seg = esporta(reti.ConArgmax(reti.RETI["ddrnet23slim_r4"](61)), "seg_c1_fp32", (a,), ["gray"], ["classi"])
    p_st = esporta(TS.AsmileStereoFine(), "stereo_fine4_fp32", (a, b), ["rif", "altra"], ["disparita"])
    p_fu = esporta(Fusa(), "fusa_fp32", (a, b), ["rif", "altra"], ["classi", "disparita"])
    X = np.load(os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy")).astype(np.float32)
    res = {}
    for thr in (1, 2):
        def S(p):
            so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
            so.add_session_config_entry("session.intra_op.allow_spinning", "0")
            return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
        sg, st, fu = S(p_seg), S(p_st), S(p_fu)
        T = {"seg": [], "stereo": [], "separate_somma": [], "fusa": []}
        for g in range(8):
            for i in range(25):
                x0, x1 = X[i][None, None], X[i + 1][None, None]
                t0 = time.perf_counter(); sg.run(None, {"gray": x0}); t1 = time.perf_counter(); st.run(None, {"rif": x0, "altra": x1}); t2 = time.perf_counter()
                fu.run(None, {"rif": x0, "altra": x1}); t3 = time.perf_counter()
                T["seg"].append((t1 - t0) * 1e3); T["stereo"].append((t2 - t1) * 1e3); T["separate_somma"].append((t2 - t0) * 1e3); T["fusa"].append((t3 - t2) * 1e3)
        res[f"{thr}t"] = {k: dict(zip(("p50", "p95", "p99"), [round(float(v), 2) for v in np.percentile(t, [50, 95, 99])])) for k, t in T.items()}
        print(thr, json.dumps(res[f"{thr}t"]), flush=True)
    json.dump(res, open(os.path.join(QUI, "risultati_fusa_ms_mac.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
