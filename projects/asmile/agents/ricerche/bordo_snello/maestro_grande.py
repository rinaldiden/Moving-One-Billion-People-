#!/usr/bin/env python3
"""maestro_grande.py — asmile-bordo-snello 09/12, STRADA 3 (prova minima): un maestro GRANDE allenato sulle maschere SAM 3, che poi
etichettera' con logit morbidi tutti i fotogrammi dei giri per lo studente piccolo (ricetta Depth Anything V2 / NAVER 2402.11305).
Maestro: DINOv2 ViT-B/14 (facebook/dinov2-base, Apache-2.0) CONGELATO + testa leggera allenabile:
  4 strati del ViT (3, 6, 9, 12) -> 1x1 a 256 ciascuno -> somma -> 3x3 -> logit a 1/14; poi su a 1/4 e rifinitura coi dettagli
  dell'immagine a 1/4 (piccola CNN sul grigio a piena risoluzione), come la r4 di Asmile.
Ingresso 1148x644 (multiplo di 14) dal ritaglio hr 1152x648; etichette SAM 3 a 1152x648 (bordi/hr_lab, 255 = ignora).
Prova minima (PIANO strada 3): N fotogrammi di train, P passi; misura IoU per macro su test FISSO e test VERO contro c1 sugli
stessi fotogrammi (c1 col suo ingresso 512x288). Criterio di uscita scritto prima: se il maestro non batte c1 di almeno +0,05
di media macro sul test fisso, la strada 3 cosi' si ferma.
Lavoro PESANTE (MPS): si rifiuta se il Mac ha un altro lavoro pesante. Uscite in ~/.asmile_seg_models/pi/bordo_snello/maestro/<tag>/.
Uso: maestro_grande.py --tag M1 [--n 1000] [--passi 2000] [--batch 4] [--solo-prova]"""
import argparse, json, os, random, subprocess, sys, time
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
import reti  # noqa: E402

PI = os.path.expanduser("~/.asmile_seg_models/pi")
IDX = os.path.join(PI, "bordi", "hr_lab", "indice.jsonl")
IDX_ALL = os.path.join(PI, "bordo_snello", "maestro", "lab_allineate", "indice.jsonl")   # etichette_allineate.py (correzioni di Daniele)
ALLINEATE = os.environ.get("ASMILE_MAESTRO_GREZZE") != "1"                                   # M1 (09/12) era con le grezze
C1 = os.path.join(PI, "runs", "ddrnet23slim_r4_512x288_c1_guaina", "migliore.pt")
OUT = os.path.join(PI, "bordo_snello", "maestro")
CL = json.load(open(os.path.join(MP, "classi_pi.json")))["classi"]
MACRO = sorted({c["macro"] for c in CL}); MID = np.array([MACRO.index(c["macro"]) for c in CL] + [-1] * 195)
NC, HI, WI = 61, 644, 1148


class Maestro(nn.Module):
    def __init__(self, nome="facebook/dinov2-base"):
        super().__init__()
        from transformers import AutoModel
        self.vit = AutoModel.from_pretrained(nome); self.vit.eval()
        for p in self.vit.parameters():
            p.requires_grad_(False)
        d = self.vit.config.hidden_size; self.strati = (3, 6, 9, 12)
        self.lat = nn.ModuleList([nn.Conv2d(d, 256, 1) for _ in self.strati])
        self.f = nn.Sequential(nn.Conv2d(256, 256, 3, 1, 1, bias=False), nn.BatchNorm2d(256), nn.ReLU(inplace=True), nn.Conv2d(256, NC, 1))
        self.stem = nn.Sequential(nn.Conv2d(1, 32, 3, 2, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True),
                                  nn.Conv2d(32, 32, 3, 2, 1, bias=False), nn.BatchNorm2d(32), nn.ReLU(inplace=True))
        self.rif = nn.Sequential(nn.Conv2d(32 + NC, 64, 3, 1, 1, bias=False), nn.BatchNorm2d(64), nn.ReLU(inplace=True), nn.Conv2d(64, NC, 1))
        self.register_buffer("m", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)); self.register_buffer("s", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

    def forward(self, g):                          # g: Nx1xHIxWI, 0..255
        x = (g.repeat(1, 3, 1, 1) / 255.0 - self.m) / self.s
        with torch.no_grad():
            hs = self.vit(pixel_values=x, output_hidden_states=True).hidden_states
        h, w = HI // 14, WI // 14
        z = sum(l(hs[k][:, 1:, :].transpose(1, 2).reshape(x.shape[0], -1, h, w)) for l, k in zip(self.lat, self.strati))
        o = self.f(z)
        st = self.stem(g / 255.0 - 0.5)
        o4 = F.interpolate(o, size=st.shape[-2:], mode="bilinear", align_corners=False)
        return o4 + self.rif(torch.cat([o4, st], 1))


def indice():
    return [json.loads(l) for l in open(IDX_ALL if ALLINEATE else IDX)]


def etichetta(r):
    lab = cv2.imread(r["lab_allineata"] if ALLINEATE else r["lab"], -1)
    return lab if lab.shape == (648, 1152) else cv2.resize(lab, (1152, 648), interpolation=cv2.INTER_NEAREST)


def leggi(r):
    hr = cv2.imread(r["hr"], 0); lab = etichetta(r)
    g = cv2.resize(hr, (WI, HI), interpolation=cv2.INTER_AREA)
    y = cv2.resize(lab, (WI, HI), interpolation=cv2.INTER_NEAREST)
    return g, y


@torch.no_grad()
def prova(net, c1, dev, insieme):
    rows = [r for r in indice() if r["insieme"] == insieme]
    I = {k: np.zeros(len(MACRO)) for k in ("maestro", "c1")}; U = {k: np.zeros(len(MACRO)) for k in ("maestro", "c1")}
    for r in rows:
        g, _ = leggi(r); lab = etichetta(r)
        gl = cv2.resize(lab, (512, 288), interpolation=cv2.INTER_NEAREST); v = gl != 255
        gm = torch.from_numpy(g.astype(np.float32))[None, None].to(dev)
        ym = F.interpolate(net(gm), size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
        x5 = torch.from_numpy(cv2.resize(cv2.imread(r["hr"], 0), (512, 288), interpolation=cv2.INTER_AREA).astype(np.float32))[None, None].to(dev)
        yc = F.interpolate(c1(x5), size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
        for k, y in (("maestro", ym), ("c1", yc)):
            pm, gt = MID[y[v]], MID[gl[v]]
            for m in range(len(MACRO)):
                I[k][m] += np.sum((pm == m) & (gt == m)); U[k][m] += np.sum((pm == m) | (gt == m))
    out = {}
    for k in I:
        iou = I[k] / np.maximum(U[k], 1); ok = U[k] > 0
        out[k] = dict(macro={MACRO[m]: round(float(iou[m]), 3) for m in range(len(MACRO)) if ok[m]}, media=round(float(iou[ok].mean()), 3))
    out["n"] = len(rows)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--n", type=int, default=1000)
    ap.add_argument("--passi", type=int, default=2000); ap.add_argument("--batch", type=int, default=4); ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--device", default="mps"); ap.add_argument("--solo-prova", action="store_true"); ap.add_argument("--seme", type=int, default=0)
    ap.add_argument("--sovra", action="store_true", help="campiona di piu' i fotogrammi con classi rare (come C1_SOVRA di bordi_train)")
    a = ap.parse_args()
    occ = subprocess.run(["pgrep", "-f", "[b]ordi_train.py|[e]tichetta_|[a]llena_snella.py|[s]eg_teacher|[m]aestro_auto|[f]usa_A.py"], capture_output=True, text=True).stdout.split()
    if occ and a.device == "mps" and not a.solo_prova:
        sys.exit(f"Mac occupato da un altro lavoro pesante ({occ}): non parto.")
    random.seed(a.seme); torch.manual_seed(a.seme)
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    od = os.path.join(OUT, a.tag); os.makedirs(od, exist_ok=True)
    net = Maestro().to(dev)
    c1 = reti.RETI["ddrnet23slim_r4"](61); c1.load_state_dict(torch.load(C1, map_location="cpu", weights_only=False)["modello"]); c1.to(dev).eval()
    if not a.solo_prova:
        if dev.type == "mps":
            import fcntl
            _lk = open(os.path.join(MP, "..", "..", "perception_pipeline", "coda_maestro", ".lock"), "w"); fcntl.flock(_lk, fcntl.LOCK_EX)
        tr = [r for r in indice() if r["insieme"] == "train"]
        random.Random(1).shuffle(tr); tr = tr[:a.n]
        pesi = [1.0] * len(tr)
        if a.sovra:   # stessi pesi di C1_SOVRA (bordi_train.py): persona 3, bambino 3, passeggino 2, linea di stop 6, strisce 3, ...
            RARE = {0: 3, 1: 3, 20: 2, 33: 6, 44: 3, 52: 1.5, 53: 2, 2: 2, 3: 1, 9: 2, 10: 2, 34: 2, 56: 2, 11: 3}
            for k, r in enumerate(tr):
                pres = set(np.unique(etichetta(r)[::4, ::4]).tolist())
                pesi[k] = 1.0 + sum(w for c, w in RARE.items() if c in pres)
            print(f"sovracampionamento: peso medio {np.mean(pesi):.2f}, max {max(pesi):.1f}", flush=True)
        par = [p for n, p in net.named_parameters() if not n.startswith("vit.")]
        opt = torch.optim.AdamW(par, lr=a.lr, weight_decay=1e-4)
        print(f"{a.tag}: train {len(tr)} fotogrammi SAM 3 1152, {sum(p.numel() for p in par) / 1e6:.2f} M parametri allenati, ViT congelato", flush=True)
        net.train(); net.vit.eval(); t0 = time.time(); tl = 0.0
        for it in range(a.passi):
            bt = random.choices(tr, weights=pesi, k=a.batch); G, Y = zip(*[leggi(r) for r in bt])
            g = torch.from_numpy(np.stack(G).astype(np.float32))[:, None].to(dev); y = torch.from_numpy(np.stack(Y).astype(np.int64)).to(dev)
            if random.random() < 0.5:
                g = torch.flip(g, [3]); y = torch.flip(y, [2])
            for gp in opt.param_groups:
                gp["lr"] = a.lr * (1 - it / a.passi) ** 0.9
            o = F.interpolate(net(g), size=y.shape[-2:], mode="bilinear", align_corners=False)
            loss = F.cross_entropy(o, y, ignore_index=255)
            opt.zero_grad(); loss.backward(); opt.step(); tl += float(loss)
            if (it + 1) % 50 == 0:
                print(f"passo {it + 1}/{a.passi} loss {tl / 50:.3f} {(time.time() - t0) / 60:.1f} min", flush=True); tl = 0.0
                if dev.type == "mps":
                    torch.mps.empty_cache()
        torch.save({k: v for k, v in net.state_dict().items() if not k.startswith("vit.")}, os.path.join(od, "testa.pt"))
    else:
        net.load_state_dict(torch.load(os.path.join(od, "testa.pt"), map_location="cpu"), strict=False)
    net.eval()
    res = dict(tag=a.tag, etichette="allineate alle correzioni di Daniele" if ALLINEATE else "SAM 3 grezze",
               fisso=prova(net, c1, dev, "fisso"), vero=prova(net, c1, dev, "vero"))
    json.dump(res, open(os.path.join(od, "prova.json"), "w"), indent=1)
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
