#!/usr/bin/env python3
"""train_distanza.py — avoid DENTRO il modello piccolino (Daniele 01/12 notte): testa di DISTANZA sulla stessa rete del Pi.

Fase A (questa, notte 01/12): parte dal modello in uso (round2) e CONGELA tutto: si allena solo la testa nuova, quindi la
segmentazione resta identica bit per bit (gate "una variabile alla volta" di asmile-capo-critico; scelta del ricercatore:
stop-gradient come linea di base). Testa = SegHead(128, 64, 1) sulla stessa feature fusa a 1/8 (x + x_) che usa la
segmentazione: costa una conv 3x3 + una 1x1 a 64x36 (stima +3-6 ms sul Pi, da misurare).
Uscita = profondita' INVERSA q = 1/z (1/m), z = 1/q, limitata a 0,5-15 m (sigmoide scalata). Perdita berHu su q, solo
sui pixel con etichetta (SGBM di #001 controllato sinistra-destra, etichetta_distanza.py, 256x144 col minimo per cella).
Solo fotogrammi di #001 (calib per unita'). Divisione per sessione = split.json del modello (stesse sessioni di prova).
Metriche sulla PROVA (mai viste): AbsRel e errore mediano per fascia 0,5-2 / 2-5 / 5-10 / 10-15 m, e la metrica che
serve per frenare: nella zona corridoio davanti (1,30 m, 1,5-8 m) la distanza minima predetta contro quella della stereo,
con il conto dei casi PERICOLOSI (ostacolo sotto 5 m dato piu' lontano di 0,5 m + 10%).
Uso: ~/.asmile_depth_venv/bin/python train_distanza.py [--epoche 12] [--batch 16]
"""
import argparse, json, math, os, random, sys, time
import numpy as np, cv2, torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from reti import RETI, SegHead, up  # noqa: E402

D = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
DIST = os.path.expanduser("~/.asmile_seg_models/pi/distanza_sgbm")
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
NC = len(CL)
Z_MIN, Z_MAX = 0.5, 15.0
Q_MIN, Q_MAX = 1.0 / Z_MAX, 1.0 / Z_MIN
# zona corridoio nel ritaglio 512x288 (stessa geometria di pi/autonomous/seg_ombra): calib VALIDATA #001
H_CAM, PITCH_DEG, Y0, CW = 0.828, 7.4, 152, 1152


class DDRNetDistanza(nn.Module):
    """DDRNet-23-slim + testa distanza. forward -> (logit seg 1/8, q 1/8). In fase A la rete di base e' congelata."""
    def __init__(self, base):
        super().__init__()
        self.base = base
        self.testa_dist = SegHead(128, 64, 1)

    def feature(self, x):
        b = self.base
        x = b.inp(x); x = b.conv1(x)
        l1 = b.layer1(x); l2 = b.layer2(b.relu(l1)); l3 = b.layer3(b.relu(l2))
        x_ = b.layer3_(b.relu(l2)); x = l3 + b.down3(b.relu(x_)); x_ = x_ + up(b.compression3(b.relu(l3)), x_)
        l4 = b.layer4(b.relu(x)); x_ = b.layer4_(b.relu(x_)); x = l4 + b.down4(b.relu(x_))
        x_ = x_ + up(b.compression4(b.relu(l4)), x_); x_ = b.layer5_(b.relu(x_))
        x = up(b.spp(b.layer5(b.relu(x))), x_)
        return x + x_

    def forward(self, x):
        f = self.feature(x)
        seg = self.base.final_layer(f)
        q = Q_MIN + (Q_MAX - Q_MIN) * torch.sigmoid(self.testa_dist(f))
        return seg, q


class DS(Dataset):
    def __init__(self, rows, aug):
        self.rows, self.aug = rows, aug

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        img = cv2.imread(os.path.join(D, r["file"]), 0)
        z = cv2.imread(r["_dist"], -1).astype(np.float32) / 1000.0
        if self.aug:                                            # solo luce: la geometria e' la distanza
            f = img.astype(np.float32) / 255
            f = np.clip(f ** random.uniform(0.7, 1.4), 0, 1)
            f = np.clip((f - 0.5) * random.uniform(0.7, 1.3) + 0.5 + random.uniform(-0.2, 0.2), 0, 1)
            img = (f * 255).astype(np.uint8)
        return torch.from_numpy(img.astype(np.float32))[None], torch.from_numpy(z)


def berhu(pred, gt, m):
    d = (pred - gt).abs()[m]
    if d.numel() == 0:
        return pred.sum() * 0
    c = (0.2 * d.max()).clamp(min=1e-4).detach()
    return torch.where(d <= c, d, (d * d + c * c) / (2 * c)).mean()


def zona_corridoio(f, cx, cy, wo=256, ho=144):
    """maschera corridoio 1,30 m tra 1,5 e 8 m sul piano strada, alla risoluzione dell'etichetta (ritaglio centrato)."""
    x0 = (1280 - CW) // 2; sc = wo / CW; m = np.zeros((ho, wo), bool); pitch = math.radians(PITCH_DEG)
    for r in range(ho):
        v = Y0 + (r + 0.5) / sc; ang = math.atan2(v - cy, f) + pitch
        if ang <= 1e-3:
            continue
        z = H_CAM / math.tan(ang)
        if 1.5 <= z <= 8.0:
            du = f * 0.65 / z; a = int(max(0, (cx - du - x0) * sc)); b = int(min(wo, (cx + du - x0) * sc) + 1); m[r, a:b] = True
    return m


@torch.no_grad()
def valuta(net, rows, dev, zona):
    net.eval(); ar, fasce, corr = [], {k: [] for k in ("0.5-2", "2-5", "5-10", "10-15")}, []
    pericolosi = 0
    dl = DataLoader(DS(rows, False), batch_size=8, num_workers=2)
    for x, z in dl:
        _, q = net(x.to(dev))
        zp = (1.0 / F.interpolate(q, size=z.shape[-2:], mode="bilinear", align_corners=False)[:, 0]).cpu().numpy()
        z = z.numpy()
        for zi, pi in zip(z, zp):
            m = zi > 0
            if not m.any():
                continue
            e = np.abs(pi[m] - zi[m]) / zi[m]; ar.append(float(e.mean()))
            for k, (lo, hi) in {"0.5-2": (0.5, 2), "2-5": (2, 5), "5-10": (5, 10), "10-15": (10, 15)}.items():
                s = m & (zi >= lo) & (zi < hi)
                if s.any():
                    fasce[k].append(float(np.median(np.abs(pi[s] - zi[s]))))
            mc = m & zona
            if mc.sum() >= 20:
                zs = float(np.percentile(zi[mc], 5)); zm = float(np.percentile(pi[mc], 5))   # "il piu' vicino" robusto
                corr.append((zs, zm))
                if zs < 5.0 and zm > zs + 0.5 + 0.1 * zs:
                    pericolosi += 1
    c = np.array(corr) if corr else np.zeros((0, 2))
    return dict(absrel=round(float(np.mean(ar)), 4) if ar else None,
                errore_mediano_m={k: (round(float(np.median(v)), 3) if v else None) for k, v in fasce.items()},
                corridoio=dict(n=len(c), errore_mediano_m=round(float(np.median(np.abs(c[:, 1] - c[:, 0]))), 3) if len(c) else None,
                               pericolosi=pericolosi, pericolosi_frazione=round(pericolosi / max(1, len(c)), 4)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epoche", type=int, default=12); ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=0.01); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--da", default=None, help="pesi del modello in uso (default ~/.asmile_seg_models/pi/IN_USO/migliore.pt)")
    ap.add_argument("--tag", default="distanza_A")
    a = ap.parse_args()
    torch.manual_seed(0); random.seed(0); np.random.seed(0)
    da = a.da or os.path.join(open(os.path.expanduser("~/.asmile_seg_models/pi/IN_USO")).read().strip(), "migliore.pt")
    sp = json.load(open(os.path.join(HERE, "split.json")))
    idx = [json.loads(l) for l in open(os.path.join(D, "sam3_index.jsonl"))]
    rows, seen = [], set()
    for r in idx:
        if r["unita"] != "asmile-001" or r["file"] in seen:
            continue
        seen.add(r["file"])
        p = os.path.join(DIST, r["sessione"], os.path.basename(r["file"]))
        if os.path.exists(p) and os.path.exists(os.path.join(D, r["file"])):
            r["_dist"] = p; rows.append(r)
    tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"]]
    va = [r for r in rows if r["sessione"] in sp["val"]]; te = [r for r in rows if r["sessione"] in sp["prova"]]
    print(f"fotogrammi #001 con distanza: {len(rows)}; train {len(tr)} val {len(va)} prova {len(te)}", flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    base = RETI["ddrnet23slim"](NC)
    sd = torch.load(da, map_location="cpu", weights_only=False); base.load_state_dict(sd.get("modello", sd))
    net = DDRNetDistanza(base).to(dev)
    for p in net.base.parameters():
        p.requires_grad = False
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    Rr = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")).rectify()
    zona = zona_corridoio(Rr["focal_px"], Rr["P1"][0, 2], Rr["P1"][1, 2])
    opt = torch.optim.SGD(net.testa_dist.parameters(), lr=a.lr, momentum=0.9, weight_decay=5e-4)
    dl = DataLoader(DS(tr, True), batch_size=a.batch, shuffle=True, num_workers=a.workers, drop_last=True, persistent_workers=True)
    od = os.path.join(os.path.expanduser("~/.asmile_seg_models/pi/runs"), f"ddrnet23slim_512x288_{a.tag}"); os.makedirs(od, exist_ok=True)
    it_tot, it, best, storia, t0 = a.epoche * len(dl), 0, None, [], time.time()
    for ep in range(1, a.epoche + 1):
        net.train(); net.base.eval(); tl = 0                   # BN della base congelate (statistiche del modello in uso)
        for x, z in dl:
            x, z = x.to(dev), z.to(dev)
            for g in opt.param_groups:
                g["lr"] = a.lr * (1 - it / it_tot) ** 0.9
            with torch.no_grad():
                f = net.feature(x)
            q = Q_MIN + (Q_MAX - Q_MIN) * torch.sigmoid(net.testa_dist(f))
            q = F.interpolate(q, size=z.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
            m = z > 0
            loss = berhu(q, torch.where(m, 1.0 / z.clamp(min=Z_MIN), torch.zeros_like(z)), m)
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); tl += float(loss.detach()); it += 1
        v = valuta(net, va, dev, zona) if va else {}
        storia.append(dict(ep=ep, loss=tl / len(dl), **v))
        print(f"ep {ep}/{a.epoche} loss {tl / len(dl):.4f} val {json.dumps(v)} {(time.time() - t0) / 60:.1f} min", flush=True)
        if v and (best is None or v["absrel"] < best[0]):
            best = (v["absrel"], ep)
            torch.save({"modello": net.state_dict(), "da": da, "ep": ep, "fase": "A stop-gradient"}, os.path.join(od, "migliore.pt"))
    sd = torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False); net.load_state_dict(sd["modello"])
    prova = valuta(net, te, dev, zona)
    ris = dict(fase="A: base congelata (seg identica al modello in uso), solo testa distanza", da=da, epoca_migliore=best[1] if best else None,
               n_train=len(tr), n_val=len(va), n_prova=len(te), storia=storia, prova_asmile001=prova, minuti=round((time.time() - t0) / 60, 1))
    json.dump(ris, open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print("PROVA #001:", json.dumps(prova), flush=True)


if __name__ == "__main__":
    main()
