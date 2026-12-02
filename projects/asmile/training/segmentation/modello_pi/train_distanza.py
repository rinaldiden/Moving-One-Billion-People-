#!/usr/bin/env python3
"""train_distanza.py — avoid DENTRO il modello piccolino (Daniele 01/12 notte): testa di DISTANZA sulla stessa rete del Pi.

Fase A (questa, notte 01/12): parte dal modello in uso (round2) e CONGELA tutto: si allena solo la testa nuova, quindi la
segmentazione resta identica bit per bit (gate "una variabile alla volta" di asmile-capo-critico; scelta del ricercatore:
stop-gradient come linea di base). Testa = SegHead(128, 64, 1) sulla stessa feature fusa a 1/8 (x + x_) che usa la
segmentazione: costa una conv 3x3 + una 1x1 a 64x36 (stima +3-6 ms sul Pi, da misurare).
Uscita = profondita' INVERSA q = 1/z (1/m), z = 1/q, limitata a 0,5-15 m (sigmoide scalata). Perdita berHu su q, solo
sui pixel con etichetta (SGBM di #001 controllato sinistra-destra, etichetta_distanza.py, 256x144 col minimo per cella).
Solo fotogrammi di #001 (calib per unita'): dataset estrai_distanza.py, divisione per sessione split_distanza.json
(prova = giorno 01/12 mai visto + sessioni di prova della segmentazione).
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
DS_DIST = os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza")   # estrai_distanza.py
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
NC = len(CL)
Z_MIN, Z_MAX = 0.5, 15.0
EGO_Z = 1.5            # regressione 02/12: nella sagoma della bici si esclude solo cio' che sta sotto 1,5 m (il pezzo di bici)
MACRO = json.load(open(os.path.join(HERE, "macro_avoid.json")))
PERICOLO_IDS = sorted({c for k in ("ostacolo", "veicolo", "persona", "bici", "animale") for c in MACRO["mappa"][k]})
Q_MIN, Q_MAX = 1.0 / Z_MAX, 1.0 / Z_MIN
# zona corridoio nel ritaglio 512x288 (stessa geometria di pi/autonomous/seg_ombra): calib VALIDATA #001
Y0, CW = 152, 1152
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pi", "autonomous"))
from montaggio import montaggio   # noqa: E402  (02/12: era 0,828 / 7,4 scritti qui, pitch sbagliato)
H_CAM, PITCH_DEG, _ = montaggio("asmile-001")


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
        img = cv2.imread(r["_img"], 0)
        z = cv2.imread(r["_dist"], -1).astype(np.float32) / 1000.0
        if self.aug:                                            # solo luce: la geometria e' la distanza
            f = img.astype(np.float32) / 255
            f = np.clip(f ** random.uniform(0.7, 1.4), 0, 1)
            f = np.clip((f - 0.5) * random.uniform(0.7, 1.3) + 0.5 + random.uniform(-0.2, 0.2), 0, 1)
            img = (f * 255).astype(np.uint8)
        return torch.from_numpy(img.astype(np.float32))[None], torch.from_numpy(z)


def maschera_ego(rows, soglia=0.25, n=1500):
    """01/12 notte: un pezzo della bici (manubrio/fanale) entra a destra nell'inquadratura e la stereo lo vede sempre a
    meno di 2 m. Non e' un ostacolo: i pixel sotto i 2 m in piu' di `soglia` dei fotogrammi di train sono esclusi da
    perdita e metriche."""
    rr = random.Random(1).sample(rows, min(n, len(rows))); acc = None
    for r in rr:
        z = cv2.imread(r["_dist"], -1).astype(np.float32) / 1000.0
        v = (z > 0) & (z < 2.0)
        acc = v.astype(np.float32) if acc is None else acc + v
    m = cv2.dilate(((acc / len(rr)) > soglia).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    return m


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
def valuta(net, rows, dev, zona, ego=None):
    net.eval(); ar, fasce, corr = [], {k: [] for k in ("0.5-2", "2-5", "5-10", "10-15")}, []
    pericolosi = 0; ost = []; ost_peric = 0
    pid = torch.tensor(PERICOLO_IDS)
    dl = DataLoader(DS(rows, False), batch_size=8, num_workers=2)
    for x, z in dl:
        sg, q = net(x.to(dev))
        zp = (1.0 / F.interpolate(q, size=z.shape[-2:], mode="bilinear", align_corners=False)[:, 0]).cpu().numpy()
        cls = F.interpolate(sg.argmax(1, keepdim=True).float(), size=z.shape[-2:], mode="nearest")[:, 0].long().cpu()
        cls = torch.isin(cls, pid).numpy()
        z = z.numpy()
        for zi, pi, ci in zip(z, zp, cls):
            m = (zi > 0) if ego is None else ((zi > 0) & ~(ego & (zi < EGO_Z)))
            if not m.any():
                continue
            e = np.abs(pi[m] - zi[m]) / zi[m]; ar.append(float(e.mean()))
            for k, (lo, hi) in {"0.5-2": (0.5, 2), "2-5": (2, 5), "5-10": (5, 10), "10-15": (10, 15)}.items():
                s = m & (zi >= lo) & (zi < hi)
                if s.any():
                    fasce[k].append(float(np.median(np.abs(pi[s] - zi[s]))))
            mo = m & zona & ci                                  # pixel di ostacolo/veicolo/persona/bici/animale nel corridoio
            if mo.sum() >= 20:
                zt = float(np.percentile(zi[mo], 5)); zq = float(np.percentile(pi[mo], 5)); ost.append((zt, zq))
                if zt < 5.0 and zq > zt + 0.5 + 0.1 * zt:
                    ost_peric += 1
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
                               pericolosi=pericolosi, pericolosi_frazione=round(pericolosi / max(1, len(c)), 4)),
                ostacoli_nel_corridoio=dict(n=len(ost), errore_mediano_m=round(float(np.median([abs(b - a) for a, b in ost])), 3) if ost else None,
                                            pericolosi=ost_peric, pericolosi_frazione=round(ost_peric / max(1, len(ost)), 4),
                                            regola="ostacolo vero (5 perc. SGBM sui pixel ostacolo/veicolo/persona/bici/animale) < 5 m dato piu' lontano di 0,5 m + 10%"))


def TD_feature(base, x):
    """feature 1/8 (x + x_) di una DDRNet23Slim qualsiasi (stessa strada di DDRNetDistanza.feature)."""
    return DDRNetDistanza.feature(type("_", (), {"base": base})(), x)


class SoloSeg(nn.Module):
    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        return self.net(x)[0]


def valuta_seg(net, dev):
    """IoU sul test fisso della segmentazione (stesse righe e metriche di train.py) e confronto col modello in uso."""
    import train as T, metriche
    _, righe = T.carica_indice(0.05); sp = json.load(open(T.SPLIT))
    te = [r for r in righe if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
    m = metriche.valuta(SoloSeg(net).eval(), te, 512, 288, dev, T.D, T.CL, corridoio=True)
    uso = json.load(open(os.path.join(open(os.path.expanduser("~/.asmile_seg_models/pi/IN_USO")).read().strip(), "risultati.json")))["prova_asmile-001"]
    contano = ("persona", "linea_stop", "ostacolo", "strada", "veicolo", "marciapiede_cordolo")
    cfr = {k: (uso["macro"]["per_classe"].get(k), m["macro"]["per_classe"].get(k)) for k in uso["macro"]["per_classe"]}
    peggio = [k for k in contano if cfr.get(k, (None, None))[0] is not None and cfr[k][1] is not None and cfr[k][1] < cfr[k][0] - 0.03]
    if m["macro"]["miou_presenti"] < uso["macro"]["miou_presenti"] - 0.02:
        peggio.append("media macro")
    return dict(media_macro=[uso["macro"]["miou_presenti"], m["macro"]["miou_presenti"]], macro=cfr, peggio=peggio,
                verdetto="PEGGIO" if peggio else "UGUALE/MEGLIO")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epoche", type=int, default=12); ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--lr", type=float, default=0.01); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--da", default=None, help="pesi del modello in uso (default ~/.asmile_seg_models/pi/IN_USO/migliore.pt)")
    ap.add_argument("--tag", default="distanza_A")
    ap.add_argument("--dati", default=None, help="(v2 02/12) cartella del dataset distanza (default dataset_distanza)")
    ap.add_argument("--fase", default="A", choices=["A", "B"],
                    help="A = base congelata (seg identica); B = base sbloccata a lr bassa, seg tenuta uguale al modello in uso per "
                         "distillazione (KL verso le classi del round2 congelato, niente etichette nuove) + controllo sul test fisso")
    ap.add_argument("--lr-base", type=float, default=0.001); ap.add_argument("--peso-seg", type=float, default=1.0)
    ap.add_argument("--perdita", default="berhu_q", choices=["berhu_q", "log"], help="log = L1 su log z (errore relativo uniforme)")
    ap.add_argument("--solo-valuta", default=None, help="checkpoint da valutare sulla prova (niente allenamento)")
    ap.add_argument("--ego", action="store_true", help="esclude la sagoma fissa della bici (manubrio/fanale) da perdita e metriche")
    ap.add_argument("--da-testa", default=None, help="(fase B) checkpoint della fase A per partire con la testa gia' allenata")
    a = ap.parse_args()
    torch.manual_seed(0); random.seed(0); np.random.seed(0)
    da = a.da or os.path.join(open(os.path.expanduser("~/.asmile_seg_models/pi/IN_USO")).read().strip(), "migliore.pt")
    global DS_DIST
    if a.dati:
        DS_DIST = os.path.expanduser(a.dati)
    sp = json.load(open(os.path.join(HERE, "split_distanza.json")))
    rows = []
    for l in open(os.path.join(DS_DIST, "indice.jsonl")):
        r = json.loads(l); r["_img"] = os.path.join(DS_DIST, "img", r["file"]); r["_dist"] = os.path.join(DS_DIST, "dist", r["file"])
        if os.path.exists(r["_img"]) and os.path.exists(r["_dist"]):
            rows.append(r)
    tr = [r for r in rows if r["sessione"] in sp["train"]]
    va = [r for r in rows if r["sessione"] in sp["val"]]; te = [r for r in rows if r["sessione"] in sp["prova"]]
    print(f"fotogrammi #001 con distanza: {len(rows)}; train {len(tr)} val {len(va)} prova {len(te)}", flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    base = RETI["ddrnet23slim"](NC)
    sd = torch.load(da, map_location="cpu", weights_only=False); base.load_state_dict(sd.get("modello", sd))
    net = DDRNetDistanza(base).to(dev)
    if a.da_testa:
        net.load_state_dict(torch.load(a.da_testa, map_location="cpu", weights_only=False)["modello"])
    maestro = None
    if a.fase == "A":
        for p in net.base.parameters():
            p.requires_grad = False
    else:
        import copy
        maestro = copy.deepcopy(net.base).eval()
        for p in maestro.parameters():
            p.requires_grad = False
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    Rr = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")).rectify()
    zona = zona_corridoio(Rr["focal_px"], Rr["P1"][0, 2], Rr["P1"][1, 2])
    ego = maschera_ego(tr) if a.ego else None
    if ego is not None:
        print(f"maschera bici (ego): {int(ego.sum())} pixel su {ego.size} esclusi", flush=True)
        np.save(os.path.join(os.path.expanduser("~/.asmile_seg_models/pi"), "maschera_ego_256x144.npy"), ego)
    ego_t = None if ego is None else torch.from_numpy(ego).to(dev)
    if a.solo_valuta:
        net.load_state_dict(torch.load(a.solo_valuta, map_location="cpu", weights_only=False)["modello"])
        prova = valuta(net, te, dev, zona, ego)
        print("PROVA #001:", json.dumps(prova), flush=True)
        if a.fase == "B":
            seg = valuta_seg(net, dev)
            print("SEGMENTAZIONE (test fisso):", seg["verdetto"], json.dumps(seg["media_macro"]), seg["peggio"], json.dumps(seg["macro"]), flush=True)
        return
    gruppi = [{"params": net.testa_dist.parameters(), "lr0": a.lr}]
    if a.fase == "B":
        gruppi.append({"params": net.base.parameters(), "lr0": a.lr_base})
    opt = torch.optim.SGD([dict(g, lr=g["lr0"]) for g in gruppi], lr=a.lr, momentum=0.9, weight_decay=5e-4)
    dl = DataLoader(DS(tr, True), batch_size=a.batch, shuffle=True, num_workers=a.workers, drop_last=True, persistent_workers=True)
    od = os.path.join(os.path.expanduser("~/.asmile_seg_models/pi/runs"), f"ddrnet23slim_512x288_{a.tag}"); os.makedirs(od, exist_ok=True)
    it_tot, it, best, storia, t0 = a.epoche * len(dl), 0, None, [], time.time()
    for ep in range(1, a.epoche + 1):
        net.train(); net.base.eval(); tl = 0                   # BN della base congelate (statistiche del modello in uso)
        for x, z in dl:
            x, z = x.to(dev), z.to(dev)
            for g in opt.param_groups:
                g["lr"] = g["lr0"] * (1 - it / it_tot) ** 0.9
            if a.fase == "A":
                with torch.no_grad():
                    f = net.feature(x)
            else:
                f = net.feature(x)
            q = Q_MIN + (Q_MAX - Q_MIN) * torch.sigmoid(net.testa_dist(f))
            q = F.interpolate(q, size=z.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
            m = z > 0
            if ego_t is not None:                               # solo il pezzo di bici (< 1,5 m) dentro la sagoma
                m = m & ~(ego_t & (z < EGO_Z))
            if a.perdita == "log":
                loss = (torch.log(q[m]) + torch.log(z[m].clamp(min=Z_MIN))).abs().mean() if m.any() else q.sum() * 0
            else:
                loss = berhu(q, torch.where(m, 1.0 / z.clamp(min=Z_MIN), torch.zeros_like(z)), m)
            if maestro is not None:                              # la segmentazione resta quella del modello in uso
                with torch.no_grad():
                    t_seg = maestro.final_layer(TD_feature(maestro, x))
                s_seg = net.base.final_layer(f)
                # KL sui logaritmi (log_target): stabile anche con probabilita' del maestro a zero (B2 01/12: NaN dalla 1a epoca)
                kl = F.kl_div(F.log_softmax(s_seg.float(), 1), F.log_softmax(t_seg.float(), 1), reduction="none", log_target=True)
                loss = loss + a.peso_seg * kl.sum(1).mean()
            if not torch.isfinite(loss):
                print("perdita non finita: salto il passo", flush=True); opt.zero_grad(set_to_none=True); it += 1; continue
            opt.zero_grad(set_to_none=True); loss.backward()
            torch.nn.utils.clip_grad_norm_([p for g in opt.param_groups for p in g["params"]], 5.0)
            opt.step(); tl += float(loss.detach()); it += 1
        v = valuta(net, va, dev, zona, ego) if va else {}
        storia.append(dict(ep=ep, loss=tl / len(dl), **v))
        print(f"ep {ep}/{a.epoche} loss {tl / len(dl):.4f} val {json.dumps(v)} {(time.time() - t0) / 60:.1f} min", flush=True)
        if v and (best is None or v["absrel"] < best[0]):
            best = (v["absrel"], ep)
            torch.save({"modello": net.state_dict(), "da": da, "ep": ep, "fase": a.fase}, os.path.join(od, "migliore.pt"))
    sd = torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False); net.load_state_dict(sd["modello"])
    prova = valuta(net, te, dev, zona, ego)
    seg = None
    if a.fase == "B":                                            # gate: la segmentazione sul test fisso non deve peggiorare
        seg = valuta_seg(net, dev)
    ris = dict(fase=("A: base congelata (seg identica al modello in uso), solo testa distanza" if a.fase == "A" else
                     f"B: base sbloccata lr {a.lr_base}, seg distillata dal modello in uso (peso {a.peso_seg}), perdita {a.perdita}"),
               segmentazione_prova_001=seg, da=da, epoca_migliore=best[1] if best else None,
               n_train=len(tr), n_val=len(va), n_prova=len(te), storia=storia, prova_asmile001=prova, minuti=round((time.time() - t0) / 60, 1))
    json.dump(ris, open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print("PROVA #001:", json.dumps(prova), flush=True)
    if seg:
        print("SEGMENTAZIONE (test fisso):", seg["verdetto"], json.dumps(seg["media_macro"]), seg["peggio"], flush=True)


if __name__ == "__main__":
    main()
