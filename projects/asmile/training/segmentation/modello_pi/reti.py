#!/usr/bin/env python3
"""reti.py — DDRNet-23-slim e PIDNet-S per il modello di segmentazione del Pi (maestro, 01/12/2026).

Riscritte qui in PyTorch puro seguendo i codici originali, entrambi licenza MIT:
  DDRNet  https://github.com/ydhongHIT/DDRNet  (Hong et al. 2021) — DualResNet, planes=32, spp=128, head=64, [2,2,2,2]
  PIDNet  https://github.com/XuJiacong/PIDNet  (Xu et al. CVPR 2023) — PIDNet-S: m=2, n=3, planes=32, ppm=96, head=128
I nomi dei moduli DDRNet sono quelli del repo, cosi' i pesi ImageNet ufficiali (DDRNet23s_imagenet.pth, classificazione)
si caricano sul tronco con strict=False (testa di segmentazione nuova).

Ingresso: la camera OV9281 e' in BIANCO E NERO -> tensore 1 canale 0..255; dentro la rete viene replicato su 3 canali e
normalizzato come ImageNet (cosi' il primo strato pre-allenato resta valido). In ONNX (esporta.py) la testa fa anche
l'argmax: dal Pi esce direttamente la mappa classi (trucco: post-processing dentro il grafo).
Allungare le classi: allunga_testa(model, n_nuovo) copia i pesi delle classi vecchie (indice stabile, classi_pi.json).
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

BN_MOM = 0.1
MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)


class BasicBlock(nn.Module):
    expansion = 1

    def __init__(self, inplanes, planes, stride=1, downsample=None, no_relu=False):
        super().__init__()
        self.conv1 = nn.Conv2d(inplanes, planes, 3, stride, 1, bias=False)
        self.bn1 = nn.BatchNorm2d(planes, momentum=BN_MOM)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv2d(planes, planes, 3, 1, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(planes, momentum=BN_MOM)
        self.downsample = downsample
        self.no_relu = no_relu

    def forward(self, x):
        r = x
        o = self.relu(self.bn1(self.conv1(x)))
        o = self.bn2(self.conv2(o))
        if self.downsample is not None:
            r = self.downsample(x)
        o = o + r
        return o if self.no_relu else self.relu(o)


class Bottleneck(nn.Module):
    expansion = 2

    def __init__(self, inplanes, planes, stride=1, downsample=None, no_relu=True):
        super().__init__()
        self.conv1 = nn.Conv2d(inplanes, planes, 1, bias=False)
        self.bn1 = nn.BatchNorm2d(planes, momentum=BN_MOM)
        self.conv2 = nn.Conv2d(planes, planes, 3, stride, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(planes, momentum=BN_MOM)
        self.conv3 = nn.Conv2d(planes, planes * 2, 1, bias=False)
        self.bn3 = nn.BatchNorm2d(planes * 2, momentum=BN_MOM)
        self.relu = nn.ReLU(inplace=True)
        self.downsample = downsample
        self.no_relu = no_relu

    def forward(self, x):
        r = x
        o = self.relu(self.bn1(self.conv1(x)))
        o = self.relu(self.bn2(self.conv2(o)))
        o = self.bn3(self.conv3(o))
        if self.downsample is not None:
            r = self.downsample(x)
        o = o + r
        return o if self.no_relu else self.relu(o)


def _ddr_layer(block, inplanes, planes, blocks, stride=1):
    """make_layer del repo DDRNet: l'ultimo blocco BasicBlock ha no_relu=True."""
    ds = None
    if stride != 1 or inplanes != planes * block.expansion:
        ds = nn.Sequential(nn.Conv2d(inplanes, planes * block.expansion, 1, stride, bias=False),
                           nn.BatchNorm2d(planes * block.expansion, momentum=BN_MOM))
    layers = [block(inplanes, planes, stride, ds)]
    inplanes = planes * block.expansion
    for i in range(1, blocks):
        layers.append(block(inplanes, planes, 1, no_relu=(i == blocks - 1)))
    return nn.Sequential(*layers)


def up(x, ref):
    # dimensioni come interi Python: nell'export ONNX diventano costanti (niente Shape/Gather/Slice, grafo statico per Hailo)
    return F.interpolate(x, size=(int(ref.shape[-2]), int(ref.shape[-1])), mode="bilinear", align_corners=False)


class SegHead(nn.Module):
    def __init__(self, inplanes, interplanes, outplanes):
        super().__init__()
        self.bn1 = nn.BatchNorm2d(inplanes, momentum=BN_MOM)
        self.conv1 = nn.Conv2d(inplanes, interplanes, 3, 1, 1, bias=False)
        self.bn2 = nn.BatchNorm2d(interplanes, momentum=BN_MOM)
        self.relu = nn.ReLU(inplace=True)
        self.conv2 = nn.Conv2d(interplanes, outplanes, 1, bias=True)

    def forward(self, x):
        return self.conv2(self.relu(self.bn2(self.conv1(self.relu(self.bn1(x))))))


def _pool_branch(k, s, inp, br):
    return nn.Sequential(nn.AvgPool2d(k, s, k // 2), nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True),
                         nn.Conv2d(inp, br, 1, bias=False))


class DAPPM(nn.Module):
    def __init__(self, inp, br, out):
        super().__init__()
        self.scale1 = _pool_branch(5, 2, inp, br); self.scale2 = _pool_branch(9, 4, inp, br); self.scale3 = _pool_branch(17, 8, inp, br)
        self.scale4 = nn.Sequential(nn.AdaptiveAvgPool2d((1, 1)), nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, br, 1, bias=False))
        self.scale0 = nn.Sequential(nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, br, 1, bias=False))
        pr = lambda: nn.Sequential(nn.BatchNorm2d(br, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(br, br, 3, 1, 1, bias=False))
        self.process1, self.process2, self.process3, self.process4 = pr(), pr(), pr(), pr()
        self.compression = nn.Sequential(nn.BatchNorm2d(br * 5, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(br * 5, out, 1, bias=False))
        self.shortcut = nn.Sequential(nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, out, 1, bias=False))

    def forward(self, x):
        l0 = self.scale0(x)
        l1 = self.process1(up(self.scale1(x), x) + l0)
        l2 = self.process2(up(self.scale2(x), x) + l1)
        l3 = self.process3(up(self.scale3(x), x) + l2)
        l4 = self.process4(up(self.scale4(x), x) + l3)
        return self.compression(torch.cat([l0, l1, l2, l3, l4], 1)) + self.shortcut(x)


class GrayIn(nn.Module):
    """1 canale 0..255 -> 3 canali normalizzati ImageNet."""
    def __init__(self):
        super().__init__()
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1) * 255)
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1) * 255)

    def forward(self, x):
        if x.shape[1] == 1:                       # grigio: ripetuto sui 3 canali; pila (t, t-2, t-4): un fotogramma per canale
            x = x.repeat(1, 3, 1, 1)
        return (x - self.mean) / self.std


class DDRNet23Slim(nn.Module):
    nome = "ddrnet23slim"

    def __init__(self, num_classes, planes=32, spp_planes=128, head_planes=64):
        super().__init__()
        hp = planes * 2
        self.inp = GrayIn()
        self.conv1 = nn.Sequential(nn.Conv2d(3, planes, 3, 2, 1), nn.BatchNorm2d(planes, momentum=BN_MOM), nn.ReLU(inplace=True),
                                   nn.Conv2d(planes, planes, 3, 2, 1), nn.BatchNorm2d(planes, momentum=BN_MOM), nn.ReLU(inplace=True))
        self.relu = nn.ReLU(inplace=False)
        self.layer1 = _ddr_layer(BasicBlock, planes, planes, 2)
        self.layer2 = _ddr_layer(BasicBlock, planes, planes * 2, 2, 2)
        self.layer3 = _ddr_layer(BasicBlock, planes * 2, planes * 4, 2, 2)
        self.layer4 = _ddr_layer(BasicBlock, planes * 4, planes * 8, 2, 2)
        self.compression3 = nn.Sequential(nn.Conv2d(planes * 4, hp, 1, bias=False), nn.BatchNorm2d(hp, momentum=BN_MOM))
        self.compression4 = nn.Sequential(nn.Conv2d(planes * 8, hp, 1, bias=False), nn.BatchNorm2d(hp, momentum=BN_MOM))
        self.down3 = nn.Sequential(nn.Conv2d(hp, planes * 4, 3, 2, 1, bias=False), nn.BatchNorm2d(planes * 4, momentum=BN_MOM))
        self.down4 = nn.Sequential(nn.Conv2d(hp, planes * 4, 3, 2, 1, bias=False), nn.BatchNorm2d(planes * 4, momentum=BN_MOM), nn.ReLU(inplace=True),
                                   nn.Conv2d(planes * 4, planes * 8, 3, 2, 1, bias=False), nn.BatchNorm2d(planes * 8, momentum=BN_MOM))
        self.layer3_ = _ddr_layer(BasicBlock, planes * 2, hp, 2)
        self.layer4_ = _ddr_layer(BasicBlock, hp, hp, 2)
        self.layer5_ = _ddr_layer(Bottleneck, hp, hp, 1)
        self.layer5 = _ddr_layer(Bottleneck, planes * 8, planes * 8, 1, 2)
        self.spp = DAPPM(planes * 16, spp_planes, planes * 4)
        self.seghead_extra = SegHead(hp, head_planes, num_classes)
        self.final_layer = SegHead(planes * 4, head_planes, num_classes)

    def forward(self, x):
        x = self.inp(x)
        x = self.conv1(x)
        l1 = self.layer1(x)
        l2 = self.layer2(self.relu(l1))
        l3 = self.layer3(self.relu(l2))
        x_ = self.layer3_(self.relu(l2))
        x = l3 + self.down3(self.relu(x_))
        x_ = x_ + up(self.compression3(self.relu(l3)), x_)
        aux = x_
        l4 = self.layer4(self.relu(x))
        x_ = self.layer4_(self.relu(x_))
        x = l4 + self.down4(self.relu(x_))
        x_ = x_ + up(self.compression4(self.relu(l4)), x_)
        x_ = self.layer5_(self.relu(x_))
        x = up(self.spp(self.layer5(self.relu(x))), x_)
        out = self.final_layer(x + x_)
        if self.training:
            return [out, self.seghead_extra(aux)]
        return out

    def carica_imagenet(self, path):
        sd = torch.load(path, map_location="cpu", weights_only=False)
        own = self.state_dict()
        ok = {k: v for k, v in sd.items() if k in own and own[k].shape == v.shape}
        self.load_state_dict(ok, strict=False)
        return len(ok), len(own)


# ---------------------------------------------------------------------------------------------------------------- PIDNet
class PagFM(nn.Module):
    def __init__(self, inp, mid):
        super().__init__()
        self.f_x = nn.Sequential(nn.Conv2d(inp, mid, 1, bias=False), nn.BatchNorm2d(mid, momentum=BN_MOM))
        self.f_y = nn.Sequential(nn.Conv2d(inp, mid, 1, bias=False), nn.BatchNorm2d(mid, momentum=BN_MOM))

    def forward(self, x, y):
        yq = up(self.f_y(y), x)
        xk = self.f_x(x)
        s = torch.sigmoid(torch.sum(xk * yq, dim=1, keepdim=True))
        return (1 - s) * x + s * up(y, x)


class PAPPM(nn.Module):
    def __init__(self, inp, br, out):
        super().__init__()
        self.scale1 = _pool_branch(5, 2, inp, br); self.scale2 = _pool_branch(9, 4, inp, br); self.scale3 = _pool_branch(17, 8, inp, br)
        self.scale4 = nn.Sequential(nn.AdaptiveAvgPool2d((1, 1)), nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, br, 1, bias=False))
        self.scale0 = nn.Sequential(nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, br, 1, bias=False))
        self.scale_process = nn.Sequential(nn.BatchNorm2d(br * 4, momentum=BN_MOM), nn.ReLU(inplace=True),
                                           nn.Conv2d(br * 4, br * 4, 3, 1, 1, groups=4, bias=False))
        self.compression = nn.Sequential(nn.BatchNorm2d(br * 5, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(br * 5, out, 1, bias=False))
        self.shortcut = nn.Sequential(nn.BatchNorm2d(inp, momentum=BN_MOM), nn.ReLU(inplace=True), nn.Conv2d(inp, out, 1, bias=False))

    def forward(self, x):
        x0 = self.scale0(x)
        sl = [up(s(x), x) + x0 for s in (self.scale1, self.scale2, self.scale3, self.scale4)]
        so = self.scale_process(torch.cat(sl, 1))
        return self.compression(torch.cat([x0, so], 1)) + self.shortcut(x)


class LightBag(nn.Module):
    def __init__(self, inp, out):
        super().__init__()
        self.conv_p = nn.Sequential(nn.Conv2d(inp, out, 1, bias=False), nn.BatchNorm2d(out, momentum=BN_MOM))
        self.conv_i = nn.Sequential(nn.Conv2d(inp, out, 1, bias=False), nn.BatchNorm2d(out, momentum=BN_MOM))

    def forward(self, p, i, d):
        e = torch.sigmoid(d)
        return self.conv_p((1 - e) * i + p) + self.conv_i(i + e * p)


class PIDNetS(nn.Module):
    nome = "pidnet_s"

    def __init__(self, num_classes, m=2, n=3, planes=32, ppm_planes=96, head_planes=128):
        super().__init__()
        self.inp = GrayIn()
        self.conv1 = nn.Sequential(nn.Conv2d(3, planes, 3, 2, 1), nn.BatchNorm2d(planes, momentum=BN_MOM), nn.ReLU(inplace=True),
                                   nn.Conv2d(planes, planes, 3, 2, 1), nn.BatchNorm2d(planes, momentum=BN_MOM), nn.ReLU(inplace=True))
        self.relu = nn.ReLU(inplace=False)
        self.layer1 = _ddr_layer(BasicBlock, planes, planes, m)
        self.layer2 = _ddr_layer(BasicBlock, planes, planes * 2, m, 2)
        self.layer3 = _ddr_layer(BasicBlock, planes * 2, planes * 4, n, 2)
        self.layer4 = _ddr_layer(BasicBlock, planes * 4, planes * 8, n, 2)
        self.layer5 = _ddr_layer(Bottleneck, planes * 8, planes * 8, 2, 2)
        self.compression3 = nn.Sequential(nn.Conv2d(planes * 4, planes * 2, 1, bias=False), nn.BatchNorm2d(planes * 2, momentum=BN_MOM))
        self.compression4 = nn.Sequential(nn.Conv2d(planes * 8, planes * 2, 1, bias=False), nn.BatchNorm2d(planes * 2, momentum=BN_MOM))
        self.pag3 = PagFM(planes * 2, planes)
        self.pag4 = PagFM(planes * 2, planes)
        self.layer3_ = _ddr_layer(BasicBlock, planes * 2, planes * 2, m)
        self.layer4_ = _ddr_layer(BasicBlock, planes * 2, planes * 2, m)
        self.layer5_ = _ddr_layer(Bottleneck, planes * 2, planes * 2, 1)
        ds = nn.Sequential(nn.Conv2d(planes * 2, planes, 1, bias=False), nn.BatchNorm2d(planes, momentum=BN_MOM))
        self.layer3_d = BasicBlock(planes * 2, planes, 1, ds, no_relu=True)
        self.layer4_d = _ddr_layer(Bottleneck, planes, planes, 1)
        self.diff3 = nn.Sequential(nn.Conv2d(planes * 4, planes, 3, 1, 1, bias=False), nn.BatchNorm2d(planes, momentum=BN_MOM))
        self.diff4 = nn.Sequential(nn.Conv2d(planes * 8, planes * 2, 3, 1, 1, bias=False), nn.BatchNorm2d(planes * 2, momentum=BN_MOM))
        self.spp = PAPPM(planes * 16, ppm_planes, planes * 4)
        self.dfm = LightBag(planes * 4, planes * 4)
        self.layer5_d = _ddr_layer(Bottleneck, planes * 2, planes * 2, 1)
        self.seghead_p = SegHead(planes * 2, head_planes, num_classes)
        self.seghead_d = SegHead(planes * 2, planes, 1)
        self.final_layer = SegHead(planes * 4, head_planes, num_classes)

    def forward(self, x):
        x = self.inp(x)
        x = self.conv1(x)
        x = self.layer1(x)
        x = self.relu(self.layer2(self.relu(x)))
        x_ = self.layer3_(x)
        x_d = self.layer3_d(x)
        x = self.relu(self.layer3(x))
        x_ = self.pag3(x_, self.compression3(x))
        x_d = x_d + up(self.diff3(x), x_d)
        tp = x_
        x = self.relu(self.layer4(x))
        x_ = self.layer4_(self.relu(x_))
        x_d = self.layer4_d(self.relu(x_d))
        x_ = self.pag4(x_, self.compression4(x))
        x_d = x_d + up(self.diff4(x), x_d)
        td = x_d
        x_ = self.layer5_(self.relu(x_))
        x_d = self.layer5_d(self.relu(x_d))
        x = up(self.spp(self.layer5(x)), x_)
        out = self.final_layer(self.dfm(x_, x, x_d))
        if self.training:
            return [out, self.seghead_p(tp), self.seghead_d(td)]
        return out


class DDRNet23SlimR4(DDRNet23Slim):
    """DDRNet-23-slim + RIFINITURA a 1/4 (round3, Daniele 03/12: 'bordi definiti come il maestro, altrimenti mischia tutto').
    La DDRNet esce a 1/8 (64x36 per 512x288): ogni cella copre 8x8 pixel e i bordi vengono a macchie quando si ricampiona.
    Qui i logit 1/8 salgono a 1/4 e una testa piccola li corregge coi dettagli di layer1 (1/4, 32 canali, quasi l'immagine):
    delta = conv1x1([logit_su, conv3x3(layer1)]), uscita = logit_su + delta. L'ultima conv parte a ZERO: al primo passo la
    rete e' identica a quella di partenza (fine-tuning da round2 senza perdere niente). Costo ~0,14 GFLOP in piu' (~6%).
    Stessi operatori (Conv, Relu, Resize, Concat, Add): stesso export ONNX/int8 e stesso piano Hailo."""
    nome = "ddrnet23slim_r4"

    def __init__(self, num_classes, planes=32, spp_planes=128, head_planes=64, canali_rif=32):
        super().__init__(num_classes, planes, spp_planes, head_planes)
        self.rif_feat = nn.Sequential(nn.Conv2d(planes, canali_rif, 3, 1, 1, bias=False), nn.BatchNorm2d(canali_rif, momentum=BN_MOM),
                                      nn.ReLU(inplace=True))
        self.rif_out = nn.Conv2d(canali_rif + num_classes, num_classes, 1)
        nn.init.zeros_(self.rif_out.weight); nn.init.zeros_(self.rif_out.bias)

    def forward(self, x):
        x = self.inp(x)
        x = self.conv1(x)
        l1 = self.layer1(x)
        l2 = self.layer2(self.relu(l1))
        l3 = self.layer3(self.relu(l2))
        x_ = self.layer3_(self.relu(l2))
        x = l3 + self.down3(self.relu(x_))
        x_ = x_ + up(self.compression3(self.relu(l3)), x_)
        aux = x_
        l4 = self.layer4(self.relu(x))
        x_ = self.layer4_(self.relu(x_))
        x = l4 + self.down4(self.relu(x_))
        x_ = x_ + up(self.compression4(self.relu(l4)), x_)
        x_ = self.layer5_(self.relu(x_))
        x = up(self.spp(self.layer5(self.relu(x))), x_)
        out8 = self.final_layer(x + x_)
        o4 = up(out8, l1)
        out = o4 + self.rif_out(torch.cat([o4, self.rif_feat(self.relu(l1))], 1))
        if self.training:
            return [out, self.seghead_extra(aux)]
        return out


class DDRNet23SlimR2(DDRNet23SlimR4):
    """round4 (03/12, bordi): come r4 + una seconda rifinitura a 1/2 (256x144 per 512x288). La DDRNet non ha caratteristiche
    a 1/2 (conv1 scende subito a 1/4), quindi un ramo piccolo dall'immagine grigia: conv3x3 passo 2 (1->16) + conv3x3 (16->16),
    poi delta = conv1x1([logit_r4_su, feat_1/2]) con l'ultima conv a ZERO (parte identica a r4: si riparte dai pesi di r4).
    Costo ~0,3 GFLOP in piu'; stessi operatori (Conv, Relu, Resize, Concat, Add) -> stesso export ONNX/int8."""
    nome = "ddrnet23slim_r2"

    def __init__(self, num_classes, planes=32, spp_planes=128, head_planes=64, canali_rif=32, canali_r2=16):
        super().__init__(num_classes, planes, spp_planes, head_planes, canali_rif)
        self.r2_feat = nn.Sequential(nn.Conv2d(3, canali_r2, 3, 2, 1, bias=False), nn.BatchNorm2d(canali_r2, momentum=BN_MOM),
                                     nn.ReLU(inplace=True), nn.Conv2d(canali_r2, canali_r2, 3, 1, 1, bias=False),
                                     nn.BatchNorm2d(canali_r2, momentum=BN_MOM), nn.ReLU(inplace=True))
        self.r2_out = nn.Conv2d(canali_r2 + num_classes, num_classes, 1)
        nn.init.zeros_(self.r2_out.weight); nn.init.zeros_(self.r2_out.bias)

    def forward(self, x):
        xi = self.inp(x)
        x = self.conv1(xi)
        l1 = self.layer1(x)
        l2 = self.layer2(self.relu(l1))
        l3 = self.layer3(self.relu(l2))
        x_ = self.layer3_(self.relu(l2))
        x = l3 + self.down3(self.relu(x_))
        x_ = x_ + up(self.compression3(self.relu(l3)), x_)
        aux = x_
        l4 = self.layer4(self.relu(x))
        x_ = self.layer4_(self.relu(x_))
        x = l4 + self.down4(self.relu(x_))
        x_ = x_ + up(self.compression4(self.relu(l4)), x_)
        x_ = self.layer5_(self.relu(x_))
        x = up(self.spp(self.layer5(self.relu(x))), x_)
        out8 = self.final_layer(x + x_)
        o4 = up(out8, l1)
        o4 = o4 + self.rif_out(torch.cat([o4, self.rif_feat(self.relu(l1))], 1))
        f2 = self.r2_feat(xi)
        o2 = up(o4, f2)
        out = o2 + self.r2_out(torch.cat([o2, f2], 1))
        if self.training:
            return [out, self.seghead_extra(aux)]
        return out


class DDRNet23SlimR2B(DDRNet23SlimR2):
    """08/12 (Daniele: copia con testa piu' fine ai bordi, ~+10% di calcolo): la r2 ha la correzione a 1/2 fatta da UNA conv 1x1
    (vede solo il proprio pixel: sposta poco il bordo; prova r2a_k3 08/12 BF3 'tutte' 0,457 -> 0,472). Qui stesso ramo
    dall'immagine (1->16->16) ma la correzione e' una piccola rete con contesto, a strozzatura per stare nello stesso costo:
    conv1x1 (61+16 -> 16) + BN + ReLU, conv3x3 (16 -> 16) + BN + ReLU, conv1x1 (16 -> 61) con l'ultima a ZERO (parte identica
    a c1). MAC a 256x144: ~0,26 G come la r2 (0,05 + 0,08 + 0,04 + ramo 0,09). Stessi operatori (Conv, Relu, Resize, Concat,
    Add) -> stesso export ONNX/int8."""
    nome = "ddrnet23slim_r2b"

    def __init__(self, num_classes, planes=32, spp_planes=128, head_planes=64, canali_rif=32, canali_r2=16, mid=16):
        super().__init__(num_classes, planes, spp_planes, head_planes, canali_rif, canali_r2)
        self.r2_out = nn.Sequential(nn.Conv2d(canali_r2 + num_classes, mid, 1, bias=False), nn.BatchNorm2d(mid, momentum=BN_MOM), nn.ReLU(inplace=True),
                                    nn.Conv2d(mid, mid, 3, 1, 1, bias=False), nn.BatchNorm2d(mid, momentum=BN_MOM), nn.ReLU(inplace=True),
                                    nn.Conv2d(mid, num_classes, 1))
        nn.init.zeros_(self.r2_out[-1].weight); nn.init.zeros_(self.r2_out[-1].bias)


RETI = {"ddrnet23slim": DDRNet23Slim, "pidnet_s": PIDNetS, "ddrnet23slim_r4": DDRNet23SlimR4, "ddrnet23slim_r2": DDRNet23SlimR2,
        "ddrnet23slim_r2b": DDRNet23SlimR2B}


def teste(model):
    return [m for m in (getattr(model, "final_layer", None), getattr(model, "seghead_extra", None), getattr(model, "seghead_p", None)) if m is not None]


def allunga_testa(model, sd_vecchio, n_nuovo):
    """Fine-tuning dopo l'aggiunta di classi in coda: carica tutto il vecchio, e nelle teste copia le righe 0..n_vecchio-1."""
    own = model.state_dict()
    for k, v in sd_vecchio.items():
        if k not in own:
            continue
        if own[k].shape == v.shape:
            own[k] = v
        elif v.dim() >= 1 and own[k].shape[0] == n_nuovo and v.shape[1:] == own[k].shape[1:]:
            own[k][: v.shape[0]] = v
    model.load_state_dict(own)
    return model


class ConArgmax(nn.Module):
    """Per l'export: logit -> ricampionati alla risoluzione d'ingresso -> argmax (uint8). Niente post-processing in Python."""
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        y = self.net(x)
        y = F.interpolate(y, size=(int(x.shape[-2]), int(x.shape[-1])), mode="bilinear", align_corners=False)
        return torch.argmax(y, dim=1).to(torch.uint8)
