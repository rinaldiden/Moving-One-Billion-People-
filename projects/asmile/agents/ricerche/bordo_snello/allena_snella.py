#!/usr/bin/env python3
"""allena_snella.py — asmile-bordo-snello, 09/12. Prova CORTA di una rete PIU' PICCOLA di c1 con la ricetta che ha funzionato
(bordi_train.py: perdita a 1152x648 sulle maschere SAM 3 piene + kd da c1 lontano dai bordi), SENZA toccare reti.py ne'
bordi_train.py: aggiunge le reti snelle a reti.RETI in questo processo e poi chiama bordi_train.main().

Reti snelle (stessa uscita di c1: logit 61 classi a 1/4, quindi stessa kd e stesse misure):
  snella_mnv4s   MobileNetV4-conv-small (timm, Apache-2.0, pesi ImageNet) + testa FPN leggera + rifinitura 1/4
                 0,91 GMAC contro 2,70 di c1 (-66%); Mac fp32 2 thread 17,2 ms contro 20,6.
  snella_p24     DDRNet-23-slim r4 a 24 canali (1,57 GMAC, -42%), pesi comuni da c1 dove le forme coincidono (pochi): quasi da zero.
NON PARTE DA SOLO: e' un allenamento MPS (lavoro pesante). Si lancia SOLO quando `pgrep -f "bordi_train|etichetta"` e' vuoto
(un lavoro pesante alla volta sul Mac). Uscite nella cartella delle copie di bordi_train (mai Asmile in uso).
Uso: allena_snella.py --rete snella_mnv4s --tag s1_mnv4s_corta --passi 3000 [altri argomenti di bordi_train.py]"""
import os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi"))
sys.path.insert(0, MP); sys.path.insert(0, QUI)

import torch, torch.nn as nn, torch.nn.functional as F  # noqa: E402
import reti  # noqa: E402


class SnellaFPN(nn.Module):
    nome = "snella_mnv4s"
    dorsale = "mobilenetv4_conv_small.e2400_r224_in1k"

    def __init__(self, num_classes, C=96):
        super().__init__()
        import timm
        self.inp = reti.GrayIn()
        pre = os.environ.get("ASMILE_SNELLA_IMAGENET", "1") == "1"      # 0 quando si ricarica un checkpoint gia' allenato
        self.b = timm.create_model(self.dorsale, features_only=True, pretrained=pre)
        red = self.b.feature_info.reduction(); ch = self.b.feature_info.channels(); idx = {r: i for i, r in enumerate(red)}
        self.i4, self.i8, self.i16, self.i32 = idx[4], idx[8], idx[16], idx[32]
        cbr = lambda i, o, k=1: nn.Sequential(nn.Conv2d(i, o, k, 1, k // 2, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))
        self.l32, self.l16, self.l8 = cbr(ch[self.i32], C), cbr(ch[self.i16], C), cbr(ch[self.i8], C)
        self.f = cbr(C, C, 3)
        self.cls = nn.Conv2d(C, num_classes, 1)
        self.aux = nn.Conv2d(C, num_classes, 1)                         # testa ausiliaria a 1/16 (come seghead_extra di c1)
        self.rif_feat = cbr(ch[self.i4], 32, 3)
        self.rif_out = nn.Conv2d(32 + num_classes, num_classes, 1)
        nn.init.zeros_(self.rif_out.weight); nn.init.zeros_(self.rif_out.bias)
        self.final_layer = self.cls; self.seghead_extra = self.aux     # nomi che usano teste()/quantizza.sensibili

    def forward(self, x):
        f = self.b(self.inp(x))
        up = lambda a, r: F.interpolate(a, size=r.shape[-2:], mode="bilinear", align_corners=False)
        p16 = self.l16(f[self.i16]) + up(self.l32(f[self.i32]), f[self.i16])
        p = self.l8(f[self.i8]) + up(p16, f[self.i8])
        o4 = up(self.cls(self.f(p)), f[self.i4])
        out = o4 + self.rif_out(torch.cat([o4, self.rif_feat(f[self.i4])], 1))
        if self.training:
            return [out, self.aux(p16)]
        return out


class SnellaP24(reti.DDRNet23SlimR4):
    nome = "snella_p24"

    def __init__(self, num_classes):
        super().__init__(num_classes, planes=24, spp_planes=96, head_planes=48)


reti.RETI.update({"snella_mnv4s": SnellaFPN, "snella_p24": SnellaP24})

if __name__ == "__main__":
    import subprocess
    occ = subprocess.run(["pgrep", "-f", "bordi_train.py|etichetta_|sam3"], capture_output=True, text=True).stdout.split()
    occ = [p for p in occ if p != str(os.getpid())]
    if occ and os.environ.get("ASMILE_SNELLA_FORZA") != "1":
        sys.exit(f"Mac occupato da un altro lavoro pesante (pid {occ}): non parto (un lavoro pesante alla volta).")
    # bordi_train carica il punto di partenza con strict=False e pretende che manchino solo i tensori r2_*: per una rete NUOVA
    # gli do come --da un checkpoint di partenza della rete stessa (ImageNet nella dorsale, testa nuova). La maestra della kd
    # resta c1 (bordi_train la carica a parte).
    if "--da" not in sys.argv and "--rete" in sys.argv:
        rete = sys.argv[sys.argv.index("--rete") + 1]
        if rete in ("snella_mnv4s", "snella_p24"):
            init = os.path.expanduser(f"~/.asmile_seg_models/pi/bordo_snello/init_{rete}.pt")
            if not os.path.exists(init):
                os.makedirs(os.path.dirname(init), exist_ok=True)
                torch.save({"modello": reti.RETI[rete](61).state_dict(), "rete": rete, "nc": 61}, init)
            sys.argv += ["--da", init]
    import bordi_train
    bordi_train.main()
