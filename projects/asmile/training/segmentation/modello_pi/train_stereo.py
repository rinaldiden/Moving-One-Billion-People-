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


def corr_locale(fa, fb, d, r):
    """correlazione LOCALE (03/12): fb spostata della disparita' stimata d (pixel di questa scala) e confrontata con fa su
    -r..+r pixel attorno: il confronto fine sotto il pixel che la correlazione a 1/8 non vede."""
    N, C, H, W = fa.shape
    xs = torch.arange(W, dtype=fa.dtype, device=fa.device).view(1, 1, W).expand(N, H, W)
    ys = torch.arange(H, dtype=fa.dtype, device=fa.device).view(1, H, 1).expand(N, H, W)
    gy = 2 * ys / max(H - 1, 1) - 1; out = []
    for o in range(-r, r + 1):
        gx = 2 * (xs - d[:, 0] + o) / max(W - 1, 1) - 1
        w = F.grid_sample(fb, torch.stack([gx, gy], -1), mode="bilinear", padding_mode="border", align_corners=True)
        out.append((fa * w).sum(1, keepdim=True))
    return torch.cat(out, 1)


class AsmileStereoFine(AsmileStereoLeggero):
    """(03/12, Daniele: "tra 1 e 2% max") = la leggera + due ritocchi a correlazione locale: a 1/4 (+-3 px) e a 1/2 (+-2 px),
    con le feature delle due camere. Esce a 1/2 (144x256). Parte dai pesi della leggera (gli strati nuovi partono da zero)."""
    def __init__(self, mezza=True):
        super().__init__()
        self.mezza = mezza                      # False = solo il ritocco a 1/4 (piu' veloce), esce a 1/4
        self.p4 = nn.Conv2d(24, 24, 1); self.p2 = nn.Conv2d(16, 16, 1)
        self.r4 = nn.Sequential(cbr(7 + 24 + 1, 24), nn.Conv2d(24, 1, 3, 1, 1))     # snelli: ogni ms conta (Daniele 02/12)
        self.r2 = nn.Sequential(cbr(5 + 16 + 1, 12), nn.Conv2d(12, 1, 3, 1, 1))
        for m in (self.r4[-1], self.r2[-1]):
            nn.init.zeros_(m.weight); nn.init.zeros_(m.bias)

    def forward(self, a, b, tutte=False):
        a2 = self.f4[0](a / 255.0 - 0.5); b2 = self.f4[0](b / 255.0 - 0.5)
        a4 = self.f4[1](a2); b4 = self.f4[1](b2)
        fa = F.normalize(self.f8(a4), dim=1); fb = F.normalize(self.f8(b4), dim=1); W = fa.shape[-1]
        corr = [(fa * fb).sum(1, keepdim=True)] + [F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)) for d in range(1, self.d_max)]
        p = torch.softmax(self.agg(torch.cat(corr + [fa], 1)), 1)
        d8 = (p * torch.arange(self.d_max, dtype=p.dtype, device=p.device).view(1, -1, 1, 1)).sum(1, keepdim=True)
        d4 = F.interpolate(d8, scale_factor=2, mode="bilinear", align_corners=False) * 2
        d4 = d4 + self.rit(torch.cat([a4, d4 / 48.0], 1))                       # = uscita della leggera (a 1/4)
        q4a, q4b = F.normalize(self.p4(a4), dim=1), F.normalize(self.p4(b4), dim=1)
        e4 = d4 + self.r4(torch.cat([corr_locale(q4a, q4b, d4, 3), a4, d4 / 48.0], 1))
        if not self.mezza:
            return [d4 * 4.0, e4 * 4.0] if tutte else e4 * 4.0
        d2 = F.interpolate(e4, scale_factor=2, mode="bilinear", align_corners=False) * 2
        q2a, q2b = F.normalize(self.p2(a2), dim=1), F.normalize(self.p2(b2), dim=1)
        e2 = d2 + self.r2(torch.cat([corr_locale(q2a, q2b, d2, 2), a2, d2 / 96.0], 1))
        if tutte:
            return [d4 * 4.0, e4 * 4.0, e2 * 2.0]
        return e2 * 2.0                                                         # pixel dell'ingresso 512


def maschera_ego(rows, quota=0.5, dist="dist"):
    """02/12: la guaina del freno sta sempre davanti a destra (colonne ~216-255 di 256): SGBM le da' distanze a caso sotto i
    2 m. Pixel che, quando hanno un'etichetta, sono < 2 m in piu' di 'quota' dei fotogrammi = pezzo di bici -> fuori da
    perdita e valutazione (02/12: ~5700 pixel su 36864)."""
    acc, val = None, None
    for r in rows[::3]:
        z = cv2.imread(os.path.join(DS_DIR, dist, r["file"]), -1)
        m = ((z > 0) & (z < 2000)).astype(np.float32); v = (z > 0).astype(np.float32)
        acc = m if acc is None else acc + m; val = v if val is None else val + v
    return (acc / np.maximum(val, 1)) > quota


EGO = None
DIST = "dist"          # cartella delle etichette (03/12: dist_piena = stereo a risoluzione piena, 512x288)


class DS(Dataset):
    def __init__(self, rows, fB, aug, ego=None, dist="dist"):
        self.rows, self.fB, self.aug, self.ego, self.dist = rows, fB, aug, ego, dist   # passati all'istanza (worker in spawn su macOS)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        a = cv2.imread(os.path.join(DS_DIR, "img", r["file"]), 0).astype(np.float32)
        b = cv2.imread(os.path.join(DS_DIR, "imgB", r["file"]), 0).astype(np.float32)
        z = cv2.imread(os.path.join(DS_DIR, self.dist, r["file"]), -1).astype(np.float32) / 1000.0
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
    for a, b, d in DataLoader(DS(rows, fB, False, EGO, DIST), batch_size=8, num_workers=2):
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
    ap.add_argument("--rete", default="piena", choices=["piena", "leggera", "fine", "fine4"])
    ap.add_argument("--dist", default="dist", help="cartella etichette (dist_piena = stereo a risoluzione piena)")
    ap.add_argument("--perdita", default="disp", choices=["disp", "rel"], help="rel = errore relativo (log disparita'), pesa uguale vicino e lontano")
    ap.add_argument("--ego", action="store_true", help="esclude la guaina del freno (maschera dai dati)")
    ap.add_argument("--da", default=None, help="riparte dai pesi di un allenamento precedente (migliore.pt)")
    a = ap.parse_args()
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    n = float(np.linalg.norm(cal.T)); fB = R["focal_px"] * n / (1000.0 if n > 10 else 1.0)   # f*B uguale nelle epoche (solo R cambia)
    sp = json.load(open(os.path.join(HERE, "split_distanza.json")))
    rows = [json.loads(l) for l in open(os.path.join(DS_DIR, "indice.jsonl"))]
    global DIST
    DIST = a.dist
    rows = [r for r in rows if os.path.exists(os.path.join(DS_DIR, "imgB", r["file"])) and os.path.exists(os.path.join(DS_DIR, a.dist, r["file"]))]
    tr = [r for r in rows if r["sessione"] in sp["train"]]; va = [r for r in rows if r["sessione"] in sp["val"]]
    te = [r for r in rows if r["sessione"] in sp["prova"]]
    print(f"coppie: train {len(tr)} val {len(va)} prova {len(te)}; f*B {fB:.2f}", flush=True)
    global EGO
    if a.ego:
        EGO = maschera_ego(tr, dist=a.dist); np.save(os.path.expanduser(f"~/.asmile_seg_models/pi/maschera_ego_stereo_{EGO.shape[1]}x{EGO.shape[0]}.npy"), EGO)
        print(f"maschera guaina: {int(EGO.sum())} pixel su {EGO.size}", flush=True)
    dev = "mps" if torch.backends.mps.is_available() else "cpu"
    net = {"leggera": AsmileStereoLeggero, "fine": AsmileStereoFine, "fine4": lambda: AsmileStereoFine(mezza=False), "piena": PiccolinoStereo}[a.rete]().to(dev)
    if a.da:
        mk = net.load_state_dict(torch.load(a.da, map_location="cpu", weights_only=False)["modello"], strict=not a.rete.startswith("fine"))
        print("riparto da", a.da, "| strati nuovi:", len(mk.missing_keys) if a.rete.startswith("fine") else 0, flush=True)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=1e-4)
    dl = DataLoader(DS(tr, fB, True, EGO, DIST), batch_size=a.batch, shuffle=True, num_workers=a.workers, drop_last=True)
    tot = a.epoche * len(dl); it = 0; best = None; od = os.path.join(RUNS, f"piccolino_{a.tag}"); os.makedirs(od, exist_ok=True)
    t0 = time.time(); storia = []
    for ep in range(1, a.epoche + 1):
        net.train(); ls = []
        for xa, xb, d in dl:
            for g in opt.param_groups:
                g["lr"] = a.lr * 0.5 * (1 + math.cos(math.pi * it / tot))
            uscite = net(xa.to(dev), xb.to(dev), tutte=True) if a.rete.startswith("fine") else [net(xa.to(dev), xb.to(dev))]
            pesi = [0.3, 0.6, 1.0][-len(uscite):]
            d = d.to(dev); m = d > 0; loss = 0
            for w_, u in zip(pesi, uscite):
                p = F.interpolate(u, size=d.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
                if not m.any():
                    loss = loss + p.sum() * 0
                elif a.perdita == "rel":      # |log p - log d| = errore relativo della distanza
                    loss = loss + w_ * F.smooth_l1_loss(torch.log(p[m].clamp(min=0.3)), torch.log(d[m]), beta=0.02) * 20
                else:
                    loss = loss + w_ * F.smooth_l1_loss(p[m], d[m], beta=0.5)
            opt.zero_grad(); loss.backward(); opt.step(); ls.append(float(loss)); it += 1
        v = valuta(net, va, fB, dev)
        storia.append(dict(ep=ep, loss=round(float(np.mean(ls)), 4), val=v))
        print(f"ep {ep}/{a.epoche} loss {np.mean(ls):.4f} val {json.dumps(v)} {(time.time() - t0) / 60:.1f} min", flush=True)
        if best is None or (v["errore_rel_mediano"] or 9) < best:
            best = v["errore_rel_mediano"] or 9
            torch.save(dict(modello=net.state_dict(), ep=ep, fB=fB, rete=a.rete), os.path.join(od, "migliore.pt"))
    net.load_state_dict(torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False)["modello"])
    prova = valuta(net, te, fB, dev)
    json.dump(dict(storia=storia, prova=prova, n_train=len(tr), n_val=len(va), n_prova=len(te), d_max=D_MAX, rete=a.rete, dist=a.dist, perdita=a.perdita,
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
