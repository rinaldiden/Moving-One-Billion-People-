#!/usr/bin/env python3
"""train_stereo.py — il piccolino STEREO (Daniele 02/12: "sono due le cam a bordo e nei logger, da sempre: il piccolino deve
saperlo"). La distanza non si indovina da una camera (B4: 16-18% all'esame del metro): si MISURA confrontando le due.

Rete (gira accanto alla segmentazione in uso, che resta identica): estrattore leggero condiviso sulle due immagini rettificate
512x288 (riferimento = 'right' m1, altra = 'left' m2) fino a 1/4 (128x72, 32 canali) -> volume di correlazione su D_MAX
disparita' (a 1/4) -> aggregazione 2D col contesto dell'immagine di riferimento -> softmax sulle disparita' -> disparita'
sotto il pixel (soft-argmin). Esce la DISPARITA' in pixel dell'ingresso 512: e' uguale per ogni unita' (#001, logger), la
distanza la fa la calib dell'unita': z = f * B * sc / d (sc = 512/1152, ritaglio). Etichette: stereo esatta (calib tarata
col metro, epoca della sessione) di dataset_distanza_v2 + imgB (aggiungi_coppia.py). Prova = sessioni mai viste
(split_distanza.json) + esame del metro (training/depth/esame_metro.py).
Uso: ~/.asmile_depth_venv/bin/python train_stereo.py [--epoche 30] [--batch 8]
"""
import argparse, json, math, os, random, sys, time
import numpy as np, cv2, torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
from stereo_common import Calib   # noqa: E402

DS_DIR = os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza_v2")
RUNS = os.path.expanduser("~/.asmile_seg_models/pi/runs")
D_MAX = 48                 # disparita' a 1/4 (= 192 px a 512 = ~430 px pieni: fino a ~0,6 m)
SC = 512 / 1152


def cbr(i, o, s=1):
    return nn.Sequential(nn.Conv2d(i, o, 3, s, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))


class Blocco(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.a = cbr(c, c); self.b = nn.Sequential(nn.Conv2d(c, c, 3, 1, 1, bias=False), nn.BatchNorm2d(c))

    def forward(self, x):
        return F.relu(x + self.b(self.a(x)))


class PiccolinoStereo(nn.Module):
    def __init__(self, c=32, d_max=D_MAX):
        super().__init__()
        self.d_max = d_max
        self.feat = nn.Sequential(cbr(1, 16, 2), cbr(16, 32, 2), Blocco(32), Blocco(32), nn.Conv2d(32, c, 1))
        self.agg = nn.Sequential(cbr(d_max + c, 96), Blocco(96), Blocco(96), cbr(96, 64), nn.Conv2d(64, d_max, 3, 1, 1))

    def forward(self, a, b):
        """a, b: 1x1x288x512 float 0..255 (riferimento, altra) -> disparita' Nx1x72x128 in pixel dell'ingresso 512."""
        fa = self.feat(a / 255.0 - 0.5); fb = self.feat(b / 255.0 - 0.5)
        fa = F.normalize(fa, dim=1); fb = F.normalize(fb, dim=1)
        W = fa.shape[-1]
        corr = [(fa * fb).sum(1, keepdim=True)]
        for d in range(1, self.d_max):              # il punto x del riferimento sta in x - d nell'altra
            corr.append(F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)))
        v = torch.cat(corr + [fa], 1)
        p = torch.softmax(self.agg(v), 1)
        dd = torch.arange(self.d_max, dtype=p.dtype, device=p.device).view(1, -1, 1, 1)
        return (p * dd).sum(1, keepdim=True) * 4.0   # a 1/4 -> pixel dell'ingresso 512


class AsmileStereoLeggero(nn.Module):
    """versione LEGGERA (02/12, Daniele: "riduci il piu' possibile i ms"): correlazione a 1/8 su 24 disparita' (= 192 px a 512),
    aggregazione 48 canali, poi ritocco a 1/4 con le feature del riferimento (residuo sotto il pixel). Stima sul Pi ~30 ms
    contro ~180 della versione piena (Mac 3,8 contro 23,7 ms, 2 thread)."""
    def __init__(self, c=24, d_max=24):
        super().__init__()
        self.d_max = d_max
        self.f4 = nn.Sequential(cbr(1, 16, 2), cbr(16, 24, 2))
        self.f8 = nn.Sequential(cbr(24, 32, 2), Blocco(32), nn.Conv2d(32, c, 1))
        self.agg = nn.Sequential(cbr(d_max + c, 48), Blocco(48), nn.Conv2d(48, d_max, 3, 1, 1))
        self.rit = nn.Sequential(cbr(24 + 1, 24), Blocco(24), nn.Conv2d(24, 1, 3, 1, 1))

    def forward(self, a, b):
        a4 = self.f4(a / 255.0 - 0.5); b4 = self.f4(b / 255.0 - 0.5)
        fa = F.normalize(self.f8(a4), dim=1); fb = F.normalize(self.f8(b4), dim=1); W = fa.shape[-1]
        corr = [(fa * fb).sum(1, keepdim=True)] + [F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)) for d in range(1, self.d_max)]
        p = torch.softmax(self.agg(torch.cat(corr + [fa], 1)), 1)
        d8 = (p * torch.arange(self.d_max, dtype=p.dtype, device=p.device).view(1, -1, 1, 1)).sum(1, keepdim=True)
        d4 = F.interpolate(d8, scale_factor=2, mode="bilinear", align_corners=False) * 2
        return (d4 + self.rit(torch.cat([a4, d4 / 48.0], 1))) * 4.0    # pixel dell'ingresso 512


def maschera_ego(rows, quota=0.30):
    """02/12: la guaina del freno sta sempre davanti a destra (colonne ~218-229 di 256): SGBM le da' distanze a caso sotto i
    2 m. Pixel con etichetta < 2 m in piu' di 'quota' dei fotogrammi = pezzo di bici -> fuori da perdita e valutazione."""
    acc, n = None, 0
    for r in rows[::3]:
        z = cv2.imread(os.path.join(DS_DIR, "dist", r["file"]), -1)
        m = (z > 0) & (z < 2000)
        acc = m.astype(np.float32) if acc is None else acc + m; n += 1
    return (acc / max(n, 1)) > quota


EGO = None


class DS(Dataset):
    def __init__(self, rows, fB, aug, ego=None):
        self.rows, self.fB, self.aug, self.ego = rows, fB, aug, ego     # ego passato all'istanza (worker in spawn su macOS)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        a = cv2.imread(os.path.join(DS_DIR, "img", r["file"]), 0).astype(np.float32)
        b = cv2.imread(os.path.join(DS_DIR, "imgB", r["file"]), 0).astype(np.float32)
        z = cv2.imread(os.path.join(DS_DIR, "dist", r["file"]), -1).astype(np.float32) / 1000.0
        if self.ego is not None:
            z[self.ego] = 0
        d = np.where(z > 0, self.fB * SC / np.maximum(z, 1e-3), 0).astype(np.float32)   # disparita' a 512
        if self.aug:                     # luce: stessa per le due + un poco diversa (le camere non sono identiche)
            g, c = random.uniform(0.7, 1.4), random.uniform(0.7, 1.3); o = random.uniform(-25, 25)
            a = np.clip(((a / 255) ** g - 0.5) * c * 255 + 127.5 + o, 0, 255)
            b = np.clip(((b / 255) ** (g * random.uniform(0.95, 1.05)) - 0.5) * c * 255 + 127.5 + o + random.uniform(-6, 6), 0, 255)
        return torch.from_numpy(a)[None], torch.from_numpy(b)[None], torch.from_numpy(d)


@torch.no_grad()
def valuta(net, rows, fB, dev):
    net.eval(); fasce = {k: [] for k in ("0.5-2", "2-5", "5-10", "10-15")}; rel = []
    for a, b, d in DataLoader(DS(rows, fB, False, EGO), batch_size=8, num_workers=2):
        p = F.interpolate(net(a.to(dev), b.to(dev)), size=d.shape[-2:], mode="bilinear", align_corners=False)[:, 0].cpu().numpy()
        d = d.numpy()
        for pi, di in zip(p, d):
            m = di > 0
            if not m.any():
                continue
            zt = fB * SC / di[m]; zp = fB * SC / np.maximum(pi[m], 0.05)
            rel.append(float(np.median(np.abs(zp - zt) / zt)))
            for k, (lo, hi) in {"0.5-2": (0.5, 2), "2-5": (2, 5), "5-10": (5, 10), "10-15": (10, 15)}.items():
                s = (zt >= lo) & (zt < hi)
                if s.any():
                    fasce[k].append(float(np.median(np.abs(zp[s] - zt[s]) / zt[s])))
    return dict(errore_rel_mediano=round(float(np.median(rel)), 4) if rel else None,
                per_fascia={k: (round(float(np.median(v)), 4) if v else None) for k, v in fasce.items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epoche", type=int, default=30); ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--lr", type=float, default=1e-3); ap.add_argument("--tag", default="stereo_A"); ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--rete", default="piena", choices=["piena", "leggera"])
    ap.add_argument("--ego", action="store_true", help="esclude la guaina del freno (maschera dai dati)")
    a = ap.parse_args()
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)   # f*B uguale nelle epoche (solo R cambia)
    sp = json.load(open(os.path.join(HERE, "split_distanza.json")))
    rows = [json.loads(l) for l in open(os.path.join(DS_DIR, "indice.jsonl"))]
    rows = [r for r in rows if os.path.exists(os.path.join(DS_DIR, "imgB", r["file"]))]
    tr = [r for r in rows if r["sessione"] in sp["train"]]; va = [r for r in rows if r["sessione"] in sp["val"]]
    te = [r for r in rows if r["sessione"] in sp["prova"]]
    print(f"coppie: train {len(tr)} val {len(va)} prova {len(te)}; f*B {fB:.2f}", flush=True)
    global EGO
    if a.ego:
        EGO = maschera_ego(tr); np.save(os.path.expanduser("~/.asmile_seg_models/pi/maschera_ego_stereo_256x144.npy"), EGO)
        print(f"maschera guaina: {int(EGO.sum())} pixel su {EGO.size}", flush=True)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    net = (AsmileStereoLeggero() if a.rete == "leggera" else PiccolinoStereo()).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    dl = DataLoader(DS(tr, fB, True, EGO), batch_size=a.batch, shuffle=True, num_workers=a.workers, drop_last=True)
    tot = a.epoche * len(dl); it = 0; best = None; od = os.path.join(RUNS, f"piccolino_{a.tag}"); os.makedirs(od, exist_ok=True)
    t0 = time.time(); storia = []
    for ep in range(1, a.epoche + 1):
        net.train(); ls = []
        for xa, xb, d in dl:
            for g in opt.param_groups:
                g["lr"] = a.lr * 0.5 * (1 + math.cos(math.pi * it / tot))
            p = F.interpolate(net(xa.to(dev), xb.to(dev)), size=d.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
            d = d.to(dev); m = d > 0
            loss = F.smooth_l1_loss(p[m], d[m], beta=0.5) if m.any() else p.sum() * 0
            opt.zero_grad(); loss.backward(); opt.step(); ls.append(float(loss)); it += 1
        v = valuta(net, va, fB, dev)
        storia.append(dict(ep=ep, loss=round(float(np.mean(ls)), 4), val=v))
        print(f"ep {ep}/{a.epoche} loss {np.mean(ls):.4f} val {json.dumps(v)} {(time.time() - t0) / 60:.1f} min", flush=True)
        if best is None or (v["errore_rel_mediano"] or 9) < best:
            best = v["errore_rel_mediano"] or 9
            torch.save(dict(modello=net.state_dict(), ep=ep, fB=fB, rete=a.rete), os.path.join(od, "migliore.pt"))
    net.load_state_dict(torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False)["modello"])
    prova = valuta(net, te, fB, dev)
    json.dump(dict(storia=storia, prova=prova, n_train=len(tr), n_val=len(va), n_prova=len(te), d_max=D_MAX,
                   minuti=round((time.time() - t0) / 60, 1)), open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print("PROVA (sessioni mai viste):", json.dumps(prova), flush=True)
    # ONNX per il Pi e per l'esame del metro
    net = net.cpu().eval()
    out = os.path.expanduser(f"~/.asmile_seg_models/pi/asmile_piccolino_{a.tag}.onnx")
    torch.onnx.export(net, (torch.zeros(1, 1, 288, 512), torch.zeros(1, 1, 288, 512)), out, input_names=["rif", "altra"],
                      output_names=["disparita"], opset_version=17, dynamo=False)
    print("ONNX", out, flush=True)


if __name__ == "__main__":
    main()
