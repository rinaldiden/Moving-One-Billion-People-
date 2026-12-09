#!/usr/bin/env python3
"""fusa_A.py — asmile-bordo-snello 09/12: VISIONE FUSA, fase A (prova minima).
Rete sola con due uscite: la stereo IN USO (fine4_v3d, pesi CONGELATI: la distanza resta identica bit per bit, esame del metro
compreso) + il tronco della segmentazione c1 che invece di partire dall'immagine parte dalle feature 1/4 della stereo (24 canali)
+ la disparita' a 1/4 (adattatore 1x1 nuovo; tutto il resto del tronco parte dai pesi di c1).
Allenamento: coppie di dataset_distanza_v2 (sessioni 'train' di split_distanza.json), maestra = c1 sull'immagine di riferimento
(KL sui logit a 1/4 + CE sulla sua classe). Prova: i 215 fotogrammi del TEST VERO con la coppia (coppie_test_vero.py), IoU per
macro contro le etichette 512 di SAM 3, fused contro c1 sugli stessi fotogrammi. Mai Asmile in uso: copie in
~/.asmile_seg_models/pi/bordo_snello/fusa_runs/<tag>/. Lavoro PESANTE (MPS): parte solo se il Mac e' libero.
Uso: fusa_A.py --tag A1 [--passi 4000] [--batch 8] [--device mps] [--solo-prova]"""
import argparse, json, os, random, subprocess, sys, time
import numpy as np, cv2, torch, torch.nn as nn, torch.nn.functional as F

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP); sys.path.insert(0, QUI)
_argv = sys.argv; sys.argv = sys.argv[:1]
import reti  # noqa: E402
import train_stereo as TS  # noqa: E402
from fusa_ms import Fusa  # noqa: E402
sys.argv = _argv

PI = os.path.expanduser("~/.asmile_seg_models/pi")
DS = os.path.join(PI, "dataset_distanza_v2")
TV = os.path.join(PI, "bordo_snello", "fusa_dati", "test_vero")
C1 = os.path.join(PI, "runs", "ddrnet23slim_r4_512x288_c1_guaina", "migliore.pt")
ST = os.path.join(PI, "runs", "piccolino_stereo_fine4_v3d", "migliore.pt")
RUNS = os.path.join(PI, "bordo_snello", "fusa_runs")
CL = json.load(open(os.path.join(MP, "classi_pi.json")))["classi"]
MACRO = sorted({c["macro"] for c in CL}); MID = np.array([MACRO.index(c["macro"]) for c in CL])


class FusaSeg(Fusa):
    """Fusa con l'uscita della segmentazione in LOGIT a 1/4 (per allenare) oltre alla disparita'."""
    def logit(self, a, b):
        st = self.st
        with torch.no_grad():
            a2 = st.f4[0](a / 255.0 - 0.5); b2 = st.f4[0](b / 255.0 - 0.5); a4 = st.f4[1](a2); b4 = st.f4[1](b2)
            fa = F.normalize(st.f8(a4), dim=1); fb = F.normalize(st.f8(b4), dim=1); W = fa.shape[-1]
            corr = [(fa * fb).sum(1, keepdim=True)] + [F.pad((fa[..., d:] * fb[..., :W - d]).sum(1, keepdim=True), (d, 0)) for d in range(1, st.d_max)]
            p = torch.softmax(st.agg(torch.cat(corr + [fa], 1)), 1)
            d8 = (p * torch.arange(st.d_max, dtype=p.dtype, device=p.device).view(1, -1, 1, 1)).sum(1, keepdim=True)
            d4 = F.interpolate(d8, scale_factor=2, mode="bilinear", align_corners=False) * 2
            d4 = d4 + st.rit(torch.cat([a4, d4 / 48.0], 1))
            q4a, q4b = F.normalize(st.p4(a4), dim=1), F.normalize(st.p4(b4), dim=1)
            e4 = d4 + st.r4(torch.cat([TS.corr_locale(q4a, q4b, d4, 3), a4, d4 / 48.0], 1))
        return self.seg.forward_da4(a4.detach(), e4.detach())


def costruisci(dev):
    net = FusaSeg()
    st = torch.load(ST, map_location="cpu", weights_only=False); net.st.load_state_dict(st["modello"])
    c1 = torch.load(C1, map_location="cpu", weights_only=False)["modello"]
    own = net.seg.state_dict(); ok = {k: v for k, v in c1.items() if k in own and own[k].shape == v.shape and not k.startswith("conv1.")}
    net.seg.load_state_dict(ok, strict=False)
    for p in net.st.parameters():
        p.requires_grad_(False)
    net.st.eval()
    return net.to(dev), len(ok), len(own)


def righe_train():
    sp = json.load(open(os.path.join(MP, "split_distanza.json")))
    rows = [json.loads(l) for l in open(os.path.join(DS, "indice.jsonl"))]
    return [r for r in rows if r["sessione"] in sp["train"] and os.path.exists(os.path.join(DS, "imgB", r["file"]))]


def leggi(base, f):
    a = cv2.imread(os.path.join(base, "img", f), 0); b = cv2.imread(os.path.join(base, "imgB", f), 0)
    return torch.from_numpy(a.astype(np.float32))[None], torch.from_numpy(b.astype(np.float32))[None]


@torch.no_grad()
def prova(net, dev, c1):
    """IoU per macro sui 215 fotogrammi del test vero (etichette SAM 3 a 512): fusa contro c1 sullo stesso ingresso."""
    rows = [json.loads(l) for l in open(os.path.join(TV, "indice.jsonl"))]
    I = {k: np.zeros((2, len(MACRO))) for k in ("fusa", "c1")}; U = {k: np.zeros((2, len(MACRO))) for k in ("fusa", "c1")}
    for r in rows:
        lab = cv2.imread(r["lab"], -1)            # SAM 3 a 1152x648 (255 = ignora) -> nearest a 512x288
        a, b = leggi(TV, r["file"])
        a, b = a[None].to(dev), b[None].to(dev)
        yf = F.interpolate(net.logit(a, b), size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
        yc = F.interpolate(c1(a), size=(288, 512), mode="bilinear", align_corners=False).argmax(1)[0].cpu().numpy()
        g = cv2.resize(lab, (512, 288), interpolation=cv2.INTER_NEAREST)
        v = g != 255
        q = 0 if r["quando"] != "sera" else 1
        for k, y in (("fusa", yf), ("c1", yc)):
            pm, gm = MID[y[v]], MID[g[v]]
            for m in range(len(MACRO)):
                I[k][q, m] += np.sum((pm == m) & (gm == m)); U[k][q, m] += np.sum((pm == m) | (gm == m))
    out = {}
    for k in I:
        iou = I[k].sum(0) / np.maximum(U[k].sum(0), 1)
        out[k] = dict(macro={MACRO[m]: round(float(iou[m]), 3) for m in range(len(MACRO)) if U[k].sum(0)[m] > 0},
                      media=round(float(np.mean([iou[m] for m in range(len(MACRO)) if U[k].sum(0)[m] > 0])), 3))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--passi", type=int, default=4000)
    ap.add_argument("--batch", type=int, default=8); ap.add_argument("--device", default="mps"); ap.add_argument("--solo-prova", action="store_true")
    ap.add_argument("--lr", type=float, default=3e-4); ap.add_argument("--seme", type=int, default=0)
    a = ap.parse_args()
    occ = subprocess.run(["pgrep", "-f", "[b]ordi_train.py|[e]tichetta_|[a]llena_snella.py|[s]eg_teacher|[m]aestro_auto"], capture_output=True, text=True).stdout.split()
    if occ and a.device == "mps" and not a.solo_prova:
        sys.exit(f"Mac occupato da un altro lavoro pesante ({occ}): non parto.")
    torch.manual_seed(a.seme); random.seed(a.seme)
    dev = torch.device(a.device if (a.device != "mps" or torch.backends.mps.is_available()) else "cpu")
    od = os.path.join(RUNS, a.tag); os.makedirs(od, exist_ok=True)
    net, n_ok, n_tot = costruisci(dev)
    c1 = reti.RETI["ddrnet23slim_r4"](61); c1.load_state_dict(torch.load(C1, map_location="cpu", weights_only=False)["modello"]); c1.to(dev).eval()
    print(f"{a.tag}: tronco seg da c1 {n_ok}/{n_tot} tensori, stereo v3d congelata", flush=True)
    if not a.solo_prova:
        if dev.type == "mps":                      # lucchetto SAM 3 (mai insieme a MPS), come bordi_train
            import fcntl
            _lk = open(os.path.join(MP, "..", "..", "perception_pipeline", "coda_maestro", ".lock"), "w"); fcntl.flock(_lk, fcntl.LOCK_EX)
        rows = righe_train(); print(f"coppie train {len(rows)}", flush=True)
        nuovi = [p for n, p in net.seg.named_parameters() if n.startswith("conv1.")]
        vecchi = [p for n, p in net.seg.named_parameters() if not n.startswith("conv1.")]
        opt = torch.optim.AdamW([dict(params=vecchi, lr=a.lr), dict(params=nuovi, lr=a.lr * 10)], weight_decay=1e-4)
        net.seg.train(); t0 = time.time(); tl = 0.0
        for it in range(a.passi):
            bt = random.sample(rows, a.batch)
            A, B = zip(*[leggi(DS, r["file"]) for r in bt])
            A = torch.stack(A).to(dev); B = torch.stack(B).to(dev)
            if random.random() < 0.5:                # luce, uguale per le due camere
                g = random.uniform(0.7, 1.4); A = (A / 255).clamp(0, 1) ** g * 255; B = (B / 255).clamp(0, 1) ** g * 255
            with torch.no_grad():
                tl_ = c1(A)                          # 1/4, logit della maestra
            ys = net.logit(A, B)
            fr = 1 - it / a.passi
            for gp in opt.param_groups:
                gp["lr"] = gp.setdefault("lr0", gp["lr"]) * fr
            loss = F.kl_div(F.log_softmax(ys, 1), F.softmax(tl_, 1), reduction="batchmean") / (ys.shape[2] * ys.shape[3]) \
                + F.cross_entropy(ys, tl_.argmax(1))
            opt.zero_grad(); loss.backward(); opt.step(); tl += float(loss)
            if (it + 1) % 100 == 0:
                print(f"passo {it + 1}/{a.passi} loss {tl / 100:.3f} {(time.time() - t0) / 60:.1f} min", flush=True); tl = 0.0
                if dev.type == "mps":
                    torch.mps.empty_cache()
        torch.save(dict(modello=net.state_dict(), tag=a.tag, passi=a.passi), os.path.join(od, "migliore.pt"))
    else:
        p = os.path.join(od, "migliore.pt")
        if os.path.exists(p):
            net.load_state_dict(torch.load(p, map_location="cpu", weights_only=False)["modello"])
    net.eval()
    res = prova(net, dev, c1); res["tag"] = a.tag
    json.dump(res, open(os.path.join(od, "prova_test_vero.json"), "w"), indent=1)
    print(json.dumps(res), flush=True)


if __name__ == "__main__":
    main()
