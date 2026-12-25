"""D084.2 A: reti stereo PIU' PICCOLE per la distillazione dalla rete di bordo (fine4_v3d) + etichette stereo piene.
Stessa forma di ingresso/uscita della rete di bordo (2x 1x1x288x512 float 0..255 -> disparita' 1x1x72x128 in pixel a 512), stesse
correlazioni veloci (MatMul a 1/8 e locale a 1/4: stereo_veloce.py), quindi depth.py di bordo non cambia.
Configurazioni (canali): c4 = feature a 1/4, c8 = feature a 1/8, ca = aggregazione, cr = ritocco 1/4, cl = ritocco locale,
blocchi = Blocco residui a 1/8 nelle feature / nell'aggregazione, rit = con/senza ritocco a 1/4 prima del locale."""
import sys, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/pi/autonomous/proposte/asmile_v1_2_7/prove/distanza_veloce")
sys.path.insert(0, "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/training/segmentation/modello_pi")
from train_stereo import cbr, Blocco                       # noqa: E402
from stereo_veloce import corr_globale, corr_locale_veloce  # noqa: E402

CONF = {
    # nome: c2, c4, c8, ca, cr, cl, blocchi_f8, blocchi_agg, rit
    "bordo_like": (16, 24, 32, 48, 24, 24, 1, 1, True),
    "S1": (16, 16, 32, 32, 16, 16, 0, 1, True),
    "S2": (12, 16, 24, 32, 16, 16, 0, 1, False),
    "S3": (8, 16, 24, 24, 0, 16, 0, 1, False),
    "S4": (8, 12, 24, 24, 0, 12, 0, 0, False),
    "S3r": (8, 16, 24, 24, 16, 16, 0, 1, True),        # S3 + ritocco a 1/4 (16 canali): la fascia vicina 0,5-2 m
}


class Studente(nn.Module):
    def __init__(self, nome="S1", d_max=24):
        super().__init__()
        c2, c4, c8, ca, cr, cl, bf, ba, rit = CONF[nome]; self.d_max = d_max; self.c4 = c4; self.rit_on = rit; self.per_onnx = False
        self.f2 = cbr(1, c2, 2); self.f4 = cbr(c2, c4, 2)
        self.f8 = nn.Sequential(cbr(c4, c8, 2), *[Blocco(c8) for _ in range(bf)], nn.Conv2d(c8, 24, 1))
        self.agg = nn.Sequential(cbr(d_max + 24, ca), *[Blocco(ca) for _ in range(ba)], nn.Conv2d(ca, d_max, 3, 1, 1))
        if rit:
            self.rit = nn.Sequential(cbr(c4 + 1, cr), nn.Conv2d(cr, 1, 3, 1, 1))
        self.p4 = nn.Conv2d(c4, c4, 1)
        self.r4 = nn.Sequential(cbr(7 + c4 + 1, cl), nn.Conv2d(cl, 1, 3, 1, 1))
        for m in [self.r4[-1]] + ([self.rit[-1]] if rit else []):
            nn.init.zeros_(m.weight); nn.init.zeros_(m.bias)

    def forward(self, a, b, tutte=False):
        a4 = self.f4(self.f2(a / 255.0 - 0.5)); b4 = self.f4(self.f2(b / 255.0 - 0.5))
        fa = F.normalize(self.f8(a4), dim=1); fb = F.normalize(self.f8(b4), dim=1)
        if not self.per_onnx:  # in allenamento e valutazione (batch > 1): correlazione semplice (gradienti puliti), stessa matematica della MatMul
            W = fa.shape[-1]
            corr = torch.cat([(fa * fb).sum(1, keepdim=True)] + [F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)) for d in range(1, self.d_max)], 1)
        else:
            corr = corr_globale(fa, fb, self.d_max, "matmul")
        p = torch.softmax(self.agg(torch.cat([corr, fa], 1)), 1)
        d8 = (p * torch.arange(self.d_max, dtype=p.dtype, device=p.device).view(1, -1, 1, 1)).sum(1, keepdim=True)
        d4 = F.interpolate(d8, scale_factor=2, mode="bilinear", align_corners=False) * 2
        if self.rit_on:
            d4 = d4 + self.rit(torch.cat([a4, d4 / 48.0], 1))
        q4a, q4b = F.normalize(self.p4(a4), dim=1), F.normalize(self.p4(b4), dim=1)
        if not self.per_onnx:
            from train_stereo import corr_locale
            cl = corr_locale(q4a, q4b, d4, 3)
        else:
            cl = corr_locale_veloce(q4a, q4b, d4, 3, "matmul")
        e4 = d4 + self.r4(torch.cat([cl, a4, d4 / 48.0], 1))
        return [d4 * 4.0, e4 * 4.0] if tutte else e4 * 4.0


def mac(net):
    tot = [0]
    def h(m, i, o):
        tot[0] += o.numel() * m.in_channels // m.groups * m.kernel_size[0] * m.kernel_size[1]
    hs = [m.register_forward_hook(h) for m in net.modules() if isinstance(m, nn.Conv2d)]
    with torch.no_grad():
        net(torch.zeros(1, 1, 288, 512), torch.zeros(1, 1, 288, 512))
    for x in hs:
        x.remove()
    return tot[0]


def esporta(net, out):
    net.per_onnx = True
    torch.onnx.export(net.eval(), (torch.zeros(1, 1, 288, 512), torch.zeros(1, 1, 288, 512)), out, input_names=["rif", "altra"],
                      output_names=["disparita"], opset_version=17, dynamo=False)


if __name__ == "__main__":
    import os, time, numpy as np, onnxruntime as ort
    D = os.path.expanduser("~/.asmile_seg_models/pi/d084/")
    for n in CONF:
        net = Studente(n).eval(); p = D + f"stereo_new_{n}_casuale.onnx"; esporta(net, p)
        so = ort.SessionOptions(); so.intra_op_num_threads = 2
        s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"], disabled_optimizers=["ConvAddActivationFusion"])
        x = {"rif": np.random.rand(1, 1, 288, 512).astype(np.float32) * 255, "altra": np.random.rand(1, 1, 288, 512).astype(np.float32) * 255}
        for _ in range(5): s.run(None, x)
        t = time.perf_counter(); [s.run(None, x) for _ in range(50)]
        print(n, "MAC %.0f M" % (mac(net) / 1e6), "Mac 2t %.2f ms" % ((time.perf_counter() - t) / 50 * 1000))
