#!/usr/bin/env python3
"""fusa_A2.py — asmile-bordo-snello 10/12: VISIONE FUSA, prova A2 (solo QUALITA', ms quasi uguali).
c1 INTERA (col suo conv1 sull'immagine, pesi in uso) + la disparita' della stereo di bordo (fine4_v3d, CONGELATA: distanza
identica) come informazione in piu': conv 1x1 (disparita' a 1/4 -> 32 canali) che parte da ZERO e si somma all'uscita di conv1.
All'inizio la rete e' identica a c1; impara a usare la distanza solo se serve.
Dati: 1 198 coppie dei giri 02/12 (coppie_pseudo.py) con le etichette del maestro M3 (CE, 255 = incerto) + kd da c1 (0,5).
CONTROLLO (--senza-disparita): stessa identica ricetta ma la disparita' messa a zero -> separa l'effetto dei DATI da quello della
DISTANZA. Prova: 215 fotogrammi del test vero con la coppia, IoU per macro contro SAM 3 corretto (lab_allineate), contro c1.
Lavoro pesante (MPS). Uso: fusa_A2.py --tag A2 [--senza-disparita] [--passi 4000]"""
import argparse, json, os, random, subprocess, sys, time
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
_argv = sys.argv; sys.argv = sys.argv[:1]
import fusa_A as FA  # noqa: E402
sys.argv = _argv
reti, TS = FA.reti, FA.TS
TR = os.path.join(FA.PI, "bordo_snello", "fusa_dati", "train_0212")
ALL = os.path.join(FA.PI, "bordo_snello", "maestro", "lab_allineate", "indice.jsonl")


class C1ConDisparita(nn.Module):
    def __init__(self):
        super().__init__()
        self.c1 = reti.RETI["ddrnet23slim_r4"](61)
        self.c1.load_state_dict(torch.load(FA.C1, map_location="cpu", weights_only=False)["modello"])
        self.st = TS.AsmileStereoFine(); self.st.load_state_dict(torch.load(FA.ST, map_location="cpu", weights_only=False)["modello"])
        for p in self.st.parameters():
            p.requires_grad_(False)
        self.ad = nn.Sequential(nn.Conv2d(1, 32, 3, 1, 1), nn.ReLU(inplace=True), nn.Conv2d(32, 32, 1))
        nn.init.zeros_(self.ad[2].weight); nn.init.zeros_(self.ad[2].bias)
        self.zero_disp = False

    def disparita(self, a, b):
        with torch.no_grad():
            self.st.eval()
            d = self.st(a, b)                        # 1/2 (144x256), pixel dell'ingresso 512
        return F.interpolate(d, size=(72, 128), mode="bilinear", align_corners=False) / 48.0

    def forward(self, a, b):
        c = self.c1
        x = c.conv1(c.inp(a))
        d = self.disparita(a, b)
        if self.zero_disp:
            d = torch.zeros_like(d)
        x = x + self.ad(d)
        l1 = c.layer1(x); l2 = c.layer2(c.relu(l1)); l3 = c.layer3(c.relu(l2))
        x_ = c.layer3_(c.relu(l2)); x = l3 + c.down3(c.relu(x_)); x_ = x_ + reti.up(c.compression3(c.relu(l3)), x_)
        l4 = c.layer4(c.relu(x)); x_ = c.layer4_(c.relu(x_)); x = l4 + c.down4(c.relu(x_))
        x_ = x_ + reti.up(c.compression4(c.relu(l4)), x_); x_ = c.layer5_(c.relu(x_))
        x = reti.up(c.spp(c.layer5(c.relu(x))), x_)
        o4 = reti.up(c.final_layer(x + x_), l1)
        return o4 + c.rif_out(torch.cat([o4, c.rif_feat(c.relu(l1))], 1))


@torch.no_grad()
def prova(net, dev, c1):
    al = {}
    for l in open(ALL):
        r = json.loads(l)
        if r["insieme"] == "vero":
            al[r["file"].split("asmile-001/", 1)[-1]] = r["lab_allineata"]
    rows = [json.loads(l) for l in open(os.path.join(FA.TV, "indice.jsonl"))]
    M = len(FA.MACRO); I = {k: np.zeros(M) for k in ("fusa", "c1")}; U = {k: np.zeros(M) for k in ("fusa", "c1")}
    for r in rows:
        lab = cv2.imread(al.get(r["file"], r["lab"]), -1)
        g = cv2.resize(lab, (512, 288), interpolation=cv2.INTER_NEAREST); v = g != 255
        a, b = FA.leggi(FA.TV, r["file"]); a, b = a[None].to(dev), b[None].to(dev)
        for k, y in (("fusa", net(a, b)), ("c1", c1(a))):
            y = F.interpolate(y, size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
            pm, gm = FA.MID[y[v]], FA.MID[g[v]]
            for m in range(M):
                I[k][m] += np.sum((pm == m) & (gm == m)); U[k][m] += np.sum((pm == m) | (gm == m))
    out = {}
    for k in I:
        iou = I[k] / np.maximum(U[k], 1); ok = U[k] > 0
        out[k] = dict(macro={FA.MACRO[m]: round(float(iou[m]), 3) for m in range(M) if ok[m]}, media=round(float(iou[ok].mean()), 3))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--passi", type=int, default=4000)
    ap.add_argument("--batch", type=int, default=8); ap.add_argument("--lr", type=float, default=1e-3); ap.add_argument("--senza-disparita", action="store_true")
    ap.add_argument("--device", default="mps"); ap.add_argument("--seme", type=int, default=0)
    a = ap.parse_args()
    occ = subprocess.run(["pgrep", "-f", "[b]ordi_train.py|[e]tichetta_sam3|[a]llena_snella.py|[m]aestro_grande.py|[e]tichetta_maestro.py"], capture_output=True, text=True).stdout.split()
    if occ and a.device == "mps":
        sys.exit(f"Mac occupato ({occ}): non parto.")
    random.seed(a.seme); torch.manual_seed(a.seme)
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    od = os.path.join(FA.RUNS, a.tag); os.makedirs(od, exist_ok=True)
    net = C1ConDisparita().to(dev); net.zero_disp = a.senza_disparita
    c1 = reti.RETI["ddrnet23slim_r4"](61); c1.load_state_dict(torch.load(FA.C1, map_location="cpu", weights_only=False)["modello"]); c1.to(dev).eval()
    if dev.type == "mps":
        import fcntl
        _lk = open(os.path.join(FA.MP, "..", "..", "perception_pipeline", "coda_maestro", ".lock"), "w"); fcntl.flock(_lk, fcntl.LOCK_EX)
    rows = [json.loads(l) for l in open(os.path.join(TR, "indice.jsonl"))]
    par = [p for n, p in net.named_parameters() if not n.startswith("st.")]
    opt = torch.optim.AdamW([dict(params=[p for n, p in net.named_parameters() if n.startswith("c1.")], lr=a.lr * 0.1),
                             dict(params=list(net.ad.parameters()), lr=a.lr)], weight_decay=1e-4)
    print(f"{a.tag}: {len(rows)} coppie, disparita' {'ZERO (controllo)' if a.senza_disparita else 'si'}", flush=True)
    net.train(); net.st.eval(); t0 = time.time(); tl = 0.0
    for it in range(a.passi):
        bt = random.sample(rows, a.batch)
        A, B = zip(*[FA.leggi(TR, r["file"]) for r in bt])
        Y = [cv2.imread(r["lab"], -1) for r in bt]
        A = torch.stack(A).to(dev); B = torch.stack(B).to(dev); Y = torch.from_numpy(np.stack(Y).astype(np.int64)).to(dev)
        if random.random() < 0.5:
            g = random.uniform(0.7, 1.4); A = (A / 255).clamp(0, 1) ** g * 255; B = (B / 255).clamp(0, 1) ** g * 255
        for gp in opt.param_groups:
            gp["lr"] = gp.setdefault("lr0", gp["lr"]) * (1 - it / a.passi)
        o = net(A, B)
        with torch.no_grad():
            t = c1(A)
        loss = F.cross_entropy(F.interpolate(o, size=Y.shape[-2:], mode="bilinear", align_corners=False), Y, ignore_index=255) \
            + 0.5 * F.kl_div(F.log_softmax(o, 1), F.softmax(t, 1), reduction="batchmean") / (o.shape[2] * o.shape[3])
        opt.zero_grad(); loss.backward(); opt.step(); tl += float(loss)
        if (it + 1) % 200 == 0:
            print(f"passo {it + 1}/{a.passi} loss {tl / 200:.3f} {(time.time() - t0) / 60:.1f} min", flush=True); tl = 0.0
            if dev.type == "mps":
                torch.mps.empty_cache()
    torch.save({k: v for k, v in net.state_dict().items() if not k.startswith("st.")}, os.path.join(od, "migliore.pt"))
    net.eval()
    res = dict(tag=a.tag, senza_disparita=a.senza_disparita, prova_test_vero=prova(net, dev, c1))
    json.dump(res, open(os.path.join(od, "prova_test_vero.json"), "w"), indent=1)
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
