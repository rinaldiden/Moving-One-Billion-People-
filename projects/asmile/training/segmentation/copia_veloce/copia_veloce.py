#!/usr/bin/env python3
"""copia_veloce.py — COPIA VELOCE di Asmile (Daniele 05/12: "non alleni asmile direttamente. alleni una copia di asmile, o della
parte che interessa la visione, e lo fai veloce senza toccare asmile").

La copia = round4 c1 in uso (stessa rete ddrnet23slim_r4, stesso ingresso 512x288 mono, 61 classi) con TUTTO il corpo
CONGELATO (pesi e statistiche BN); si allena solo la TESTA (final_layer = SegHead 1/8 + rifinitura 1/4 rif_feat/rif_out,
~0,1 M parametri) in pochi minuti. Il corpo gira senza gradienti; la testa di Asmile originale fa da "maestra" (distillazione)
sui pixel che NON sono delle classi che mancano, cosi' le altre classi non scappano. Il checkpoint in uso non si tocca mai:
si scrive solo in ~/.asmile_seg_models/pi/copia_veloce/runs/<tag>/ (migliore.pt, risultati.json nel formato di train.py per
confronta.py, test_vero.json). Niente export, niente Pi.

FONTI (si sommano):
  nostri      replay del train di round4 (stesse sessioni di c1, split_round3, giro 03/12 11:42 escluso) + i giri NUOVI 02/12
              14:43 e 15:42 (etichette SAM 3 del round5, mai nel train in uso). Sempre presenti (base della copia).
  inet_terra  ~/.asmile_seg_models/pi/internet (Mapillary/sidewalk/COCO gia' in grigio e nella nostra visuale) solo le foto con
              persona / linea di stop / strisce; nell'etichetta restano persona + classi a terra, il resto 255.
  inet_stop   COCO col cartello stop nella nostra visuale (scarica_stop_coco.py): cartello + classi a terra.
  incolla     copia-incolla nei NOSTRI fotogrammi: cartelli stop (ritagli nostri; + COCO con 'ritagli_coco') su un palo a lato strada, persone
              (ritagli nostri) coi piedi sul piano strada, linee di stop dipinte di traverso sulla strada; scala dalla
              distanza sul piano strada (altezza camera e pitch di montaggio di #001), luminosita' adattata al punto.
              --incolla neg: meta' dei cartelli incollati sono ALTRI cartelli (classe 12, ritagli nostri) = esempi negativi.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/copia_veloce/copia_veloce.py --tag a_nostri \
        [--fonti inet_terra,inet_stop,incolla] [--passi 900] [--batch 12] [--lr 0.002]
"""
import argparse, json, math, os, random, sys, time
import numpy as np, cv2, torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MP = os.path.join(HERE, "..", "modello_pi")
PI = os.path.expanduser("~/.asmile_seg_models/pi")
os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4"))
os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(MP, "split_round3.json"))
sys.path.insert(0, MP); sys.path.insert(0, HERE)
import metriche                      # noqa: E402
from reti import RETI, up            # noqa: E402
import test_vero as TV               # noqa: E402

D4 = os.environ["ASMILE_SEG_DATI"]
C1 = os.path.join(PI, "runs", "ddrnet23slim_r4_512x288_c1_guaina", "migliore.pt")
DS = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
CL = json.load(open(os.path.join(MP, "classi_pi.json")))["classi"]; NC = len(CL)
ID = {c["chiave"]: c["id"] for c in CL}
BERSAGLIO = sorted({i for v in TV.GRUPPI_BASE.values() for i in v})
TERRA = [ID[k] for k in ("cose:road marking", "cose:stop line", "cose:arrow road marking", "sfondo:strada", "sfondo:strisce",
                         "sfondo:marciapiede", "sfondo:cordolo", "sfondo:tombino", "sfondo:linee_stradali")]
NUOVI = ("session_20261202_144304", "session_20261202_154213")
ESCLUSE = {"session_20261203_114254", "session_20261202_154400", "session_20261203_171330", "session_20261203_173452"}
W, H = 512, 288
PALO = ID["sfondo:palo_cartello"] if "sfondo:palo_cartello" in ID else [c["id"] for c in CL if c["it"] == "palo_cartello"][0]


# --------------------------------------------------------------------------------------------------------------- dati
def righe_nostre():
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
    import train as T
    _, rows = T.carica_indice(0.05)
    out = [dict(img=os.path.join(D4, r["file"]), lab=os.path.join(D4, "lab", r["file"].split(os.sep, 1)[1]), r4=r, tipo="nostri")
           for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in ESCLUSE]
    for l in open(os.path.join(PI, "scartati_round5_20261205", "sam3_index_round5.jsonl")):
        r = json.loads(l)
        if r["sessione"] in NUOVI:
            lab = os.path.join(PI, "scartati_round5_20261205", "dataset_lab", r["file"].split(os.sep, 2)[2])
            if os.path.exists(lab):
                out.append(dict(img=os.path.join(DS, r["file"]), lab=lab, tipo="nostri", pixel=r["pixel"]))
    for o in out:
        o.setdefault("pixel", o.get("r4", {}).get("pixel", {}))
        o.pop("r4", None)
    return out


def righe_internet(dir_, tieni, serve, tipo):
    out = []
    for l in open(os.path.join(dir_, "indice.jsonl")):
        r = json.loads(l)
        if not any(r["pixel"].get(str(i), 0) >= 30 for i in serve):
            continue
        out.append(dict(img=os.path.join(dir_, "img", r["file"]), lab=os.path.join(dir_, "lab", r["file"]), tipo=tipo,
                        tieni=sorted(tieni), pixel=r["pixel"]))
    return out


class Banca:
    """ritagli (grigio, maschera) per il copia-incolla."""
    def __init__(self, nostri, con_coco):
        self.stop, self.pers, self.neg = [], [], []      # neg = altri cartelli (classe 12): esempi "non e' uno stop"
        rng = random.Random(3)
        cand = [r for r in nostri if r["pixel"].get("11", 0) >= 40 or r["pixel"].get("0", 0) >= 300 or r["pixel"].get("12", 0) >= 60]
        rng.shuffle(cand)
        for r in cand[:1500]:
            img = cv2.imread(r["img"], 0); lab = cv2.imread(r["lab"], 0)
            if img is None or lab is None:
                continue
            for cid, lista, amin in ((11, self.stop, 40), (0, self.pers, 300), (12, self.neg, 60)):
                if cid in (0, 12) and len(lista) >= 400:
                    continue
                n, cc, st, _ = cv2.connectedComponentsWithStats((lab == cid).astype(np.uint8))
                for i in range(1, n):
                    x, y, w, h, a = st[i]
                    if a < amin or x == 0 or y == 0 or x + w >= W or y + h >= H:      # toccano il bordo = tagliati
                        continue
                    if cid == 0 and h < 1.5 * w:                                      # persone in piedi
                        continue
                    lista.append((img[y:y + h, x:x + w].copy(), (cc[y:y + h, x:x + w] == i).astype(np.uint8)))
        if con_coco:
            d = os.path.join(PI, "copia_veloce", "internet_coco_stop", "ritagli")
            if os.path.isdir(d):
                for f in sorted(os.listdir(d)):
                    if f.endswith("_m.png"):
                        continue
                    g = cv2.imread(os.path.join(d, f), 0); m = cv2.imread(os.path.join(d, f[:-4] + "_m.png"), 0)
                    if g is not None and m is not None:
                        self.stop.append((g, (m > 127).astype(np.uint8)))
        print(f"banca ritagli: cartelli stop {len(self.stop)}, persone {len(self.pers)}, altri cartelli {len(self.neg)}", flush=True)


def _riga_da_z(z):
    G = TV.geometria(); zr = G["z_riga"]
    ok = np.nonzero(np.isfinite(zr) & (zr <= z))[0]
    return int(ok.min()) if len(ok) else None


def _incolla(img, lab, g, m, cx, cy_basso, h_px, cid, rng):
    """incolla il ritaglio g/m alto h_px coi piedi (o il fondo) a (cx, cy_basso)."""
    s = h_px / g.shape[0]; w_px = max(3, int(round(g.shape[1] * s))); h_px = max(3, int(round(h_px)))
    g2 = cv2.resize(g, (w_px, h_px), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR).astype(np.float32)
    m2 = cv2.resize(m.astype(np.float32), (w_px, h_px), interpolation=cv2.INTER_LINEAR)
    x0 = int(cx - w_px / 2); y0 = int(cy_basso - h_px)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + w_px), min(H, y0 + h_px)
    if xb - xa < 3 or yb - ya < 3:
        return False
    gs, ms = g2[ya - y0:yb - y0, xa - x0:xb - x0], m2[ya - y0:yb - y0, xa - x0:xb - x0]
    bg = img[ya:yb, xa:xb].astype(np.float32)
    # luminosita' del punto: media del ritaglio portata verso quella dello sfondo (sera/giorno), contrasto a caso
    gm = gs[ms > 0.5].mean() if (ms > 0.5).any() else gs.mean()
    tgt = 0.5 * gm + 0.5 * bg.mean()
    gs = (gs - gm) * rng.uniform(0.7, 1.2) + tgt
    gs = cv2.GaussianBlur(gs, (0, 0), 0.6) + rng.normal(0, 2.0, gs.shape)
    a = cv2.GaussianBlur(ms, (3, 3), 0) if min(ms.shape) >= 3 else ms
    img[ya:yb, xa:xb] = np.clip(a * gs + (1 - a) * bg, 0, 255).astype(np.uint8)
    lab[ya:yb, xa:xb][ms > 0.5] = cid
    return True


def copia_incolla(img, lab, banca, rng, cosa):
    G = TV.geometria(); f = G["f"] * G["sc"]
    terra = np.isin(lab, (ID["sfondo:strada"], ID["sfondo:marciapiede"], ID["sfondo:strisce"]))
    if terra.sum() < 2000:
        return img, lab
    img = img.copy(); lab = lab.copy()
    if "stop" in cosa and banca.stop and rng.random() < 0.6:
        neg = "neg" in cosa and banca.neg and rng.random() < 0.5         # meta' delle volte un ALTRO cartello (classe 12)
        g, m = (banca.neg if neg else banca.stop)[rng.integers(len(banca.neg if neg else banca.stop))]
        zmin = max(3.0, f * 0.6 / (1.4 * g.shape[1]))                 # mai ingrandire il ritaglio oltre 1,4x (sfocato)
        z = rng.uniform(zmin, max(zmin + 1, 25)); r = _riga_da_z(z)
        if r is not None and r < H:
            lato = 1 if rng.random() < 0.8 else -1                       # in Italia a destra, ogni tanto a sinistra
            xoff = f * rng.uniform(2.0, 4.0) / z
            cx = W / 2 + lato * xoff
            w_px = f * 0.6 / z; h_px = w_px * g.shape[0] / g.shape[1]
            alto = f * rng.uniform(1.6, 2.2) / z                         # bordo basso del cartello a ~2 m dal suolo
            pw = max(1, int(round(f * 0.06 / z)))                        # palo
            if 0 <= cx < W:
                x0 = int(cx - pw / 2); y_top = int(r - alto)
                pal = img[max(0, y_top):r, max(0, x0):min(W, x0 + pw)]
                if pal.size:
                    img[max(0, y_top):r, max(0, x0):min(W, x0 + pw)] = np.clip(pal.astype(np.float32) * rng.uniform(0.5, 0.8), 0, 255).astype(np.uint8)
                    lab[max(0, y_top):r, max(0, x0):min(W, x0 + pw)] = PALO
                _incolla(img, lab, g, m, cx, r - alto, h_px, 12 if neg else 11, rng)
    if "persona" in cosa and banca.pers and rng.random() < 0.6:
        for _ in range(rng.integers(1, 3)):
            g, m = banca.pers[rng.integers(len(banca.pers))]
            hv = rng.uniform(1.5, 1.85); zmin = max(2.5, f * hv / (1.2 * g.shape[0]))
            z = rng.uniform(zmin, max(zmin + 1, 25)); r = _riga_da_z(z)
            if r is None or r >= H:
                continue
            xs = np.nonzero(terra[r])[0]
            if len(xs) == 0:
                continue
            _incolla(img, lab, g, m, float(xs[rng.integers(len(xs))]), r, f * hv / z, 0, rng)
    if "linea" in cosa and rng.random() < 0.5:
        z = rng.uniform(3, 18); r0 = _riga_da_z(z + 0.5); r1 = _riga_da_z(z)
        strada = lab == ID["sfondo:strada"]
        if r0 is not None and r1 is not None and r1 >= r0:
            r1 = max(r1, r0 + 1)
            larg = f * rng.uniform(2.5, 4.0) / z; cx = W / 2 + rng.normal(0, f * 0.8 / z)
            band = np.zeros_like(strada); band[r0:r1 + 1, int(max(0, cx - larg / 2)):int(min(W, cx + larg / 2))] = True
            band &= strada
            if band.sum() >= 15:
                v = img.astype(np.float32); dlt = rng.uniform(40, 110)
                v[band] = v[band] + dlt
                img = np.clip(cv2.GaussianBlur(v, (3, 3), 0) * band + img * (~band), 0, 255).astype(np.uint8)
                lab[band] = ID["cose:stop line"]
    return img, lab


class DSCopia(Dataset):
    def __init__(self, rows, banca, incolla, seme=0):
        self.rows, self.banca, self.incolla, self.seme = rows, banca, incolla, seme

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        import train as T
        r = self.rows[i]
        img = cv2.imread(r["img"], 0); lab = cv2.imread(r["lab"], 0)
        if img.shape != (H, W):
            img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA); lab = cv2.resize(lab, (W, H), interpolation=cv2.INTER_NEAREST)
        if "tieni" in r:
            k = np.full(256, 255, np.uint8); k[r["tieni"]] = r["tieni"]; lab = k[lab]
        if self.incolla and r["tipo"] == "nostri":
            rng = np.random.default_rng((self.seme * 1000003 + i * 7919 + int(time.time() * 1000)) % 2**32)
            img, lab = copia_incolla(img, lab, self.banca, rng, self.incolla)
        img, lab = T.augment(img, lab)
        return torch.from_numpy(img.astype(np.float32))[None], torch.from_numpy(lab.astype(np.int64))


# --------------------------------------------------------------------------------------------------------------- rete
def corpo(net, x):
    """caratteristiche congelate: (x + x_ a 1/8, relu(l1) a 1/4) — stessa strada di DDRNet23SlimR4.forward."""
    x = net.inp(x); x = net.conv1(x); l1 = net.layer1(x)
    l2 = net.layer2(net.relu(l1)); l3 = net.layer3(net.relu(l2)); x_ = net.layer3_(net.relu(l2))
    x = l3 + net.down3(net.relu(x_)); x_ = x_ + up(net.compression3(net.relu(l3)), x_)
    l4 = net.layer4(net.relu(x)); x_ = net.layer4_(net.relu(x_))
    x = l4 + net.down4(net.relu(x_)); x_ = x_ + up(net.compression4(net.relu(l4)), x_)
    x_ = net.layer5_(net.relu(x_)); x = up(net.spp(net.layer5(net.relu(x))), x_)
    return x + x_, net.relu(l1)


def testa(net, f8, l1):
    o4 = up(net.final_layer(f8), l1)
    return o4 + net.rif_out(torch.cat([o4, net.rif_feat(l1)], 1))


def carica_c1():
    ck = torch.load(C1, map_location="cpu", weights_only=False)
    net = RETI[ck["rete"]](NC); net.load_state_dict(ck["modello"]); return net, ck


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--fonti", default="")
    ap.add_argument("--passi", type=int, default=900); ap.add_argument("--batch", type=int, default=12)
    ap.add_argument("--lr", type=float, default=0.002); ap.add_argument("--peso-bersaglio", type=float, default=3.0)
    ap.add_argument("--kd", type=float, default=1.0, help="distillazione dalla testa di Asmile sui pixel non bersaglio")
    ap.add_argument("--mix-internet", type=float, default=0.3, help="frazione di internet nei campioni (se c'e' una fonte internet)")
    ap.add_argument("--incolla", default="stop,persona,linea"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seme", type=int, default=0); ap.add_argument("--no-fisso", action="store_true")
    ap.add_argument("--device", default="mps"); ap.add_argument("--no-test", action="store_true", help="prova del codice: niente misure")
    a = ap.parse_args()
    fonti = {s for s in a.fonti.split(",") if s}
    torch.manual_seed(a.seme); random.seed(a.seme); np.random.seed(a.seme)
    od = os.path.join(PI, "copia_veloce", "runs", a.tag); os.makedirs(od, exist_ok=True)
    dev = torch.device(a.device if a.device != "mps" or torch.backends.mps.is_available() else "cpu")
    t0 = time.time()
    nostri = righe_nostre()
    inet = []
    if "inet_terra" in fonti:
        inet += righe_internet(os.path.join(PI, "internet"), list(TV.GRUPPI["persona"]) + TERRA,
                               list(TV.GRUPPI["persona"]) + [ID["cose:stop line"], ID["sfondo:strisce"]], "internet")
    if "inet_stop" in fonti:
        inet += righe_internet(os.path.join(PI, "copia_veloce", "internet_coco_stop"), [11] + TERRA, [11], "internet")
    banca = Banca(nostri, "ritagli_coco" in fonti) if "incolla" in fonti else None
    rows = nostri + inet
    # pesi di campionamento: immagini con una classe bersaglio x4; internet = mix_internet del totale
    w = np.array([4.0 if any(r["pixel"].get(str(i), 0) >= 30 for i in BERSAGLIO) else 1.0 for r in rows])
    if inet:
        isn = np.array([r["tipo"] == "internet" for r in rows])
        w[isn] *= a.mix_internet * w[~isn].sum() / max(1e-9, (1 - a.mix_internet) * w[isn].sum())
    n_camp = a.passi * a.batch
    dl = DataLoader(DSCopia(rows, banca, a.incolla.split(",") if "incolla" in fonti else None, a.seme), batch_size=a.batch,
                    sampler=WeightedRandomSampler(torch.as_tensor(w, dtype=torch.double), n_camp, replacement=True,
                                                  generator=torch.Generator().manual_seed(a.seme)),
                    num_workers=a.workers, persistent_workers=False, drop_last=True)
    print(f"{a.tag}: nostri {len(nostri)} (nuovi {sum(1 for r in nostri if 'scartati' in r['lab'])}), internet {len(inet)}, "
          f"fonti {sorted(fonti)}, {a.passi} passi x {a.batch}", flush=True)
    net, ck = carica_c1(); net.to(dev).eval()
    for p in net.parameters():
        p.requires_grad_(False)
    maestra = {k: v.clone() for k, v in net.state_dict().items()}     # la testa di Asmile per la distillazione
    allena = list(net.final_layer.parameters()) + list(net.rif_feat.parameters()) + list(net.rif_out.parameters())
    for p in allena:
        p.requires_grad_(True)
    import copy
    tm = copy.deepcopy(net).eval()
    tm.load_state_dict(maestra)
    print(f"parametri allenati {sum(p.numel() for p in allena)} su {sum(p.numel() for p in net.parameters())}", flush=True)
    opt = torch.optim.AdamW(allena, lr=a.lr, weight_decay=1e-4)
    wcl = torch.ones(NC, device=dev); wcl[BERSAGLIO] = a.peso_bersaglio
    bers = torch.zeros(NC, dtype=torch.bool, device=dev); bers[BERSAGLIO] = True
    it = 0; tl = 0.0
    for x, y in dl:
        x, y = x.to(dev), y.to(dev)
        lr = a.lr * 0.5 * (1 + math.cos(math.pi * it / a.passi)); [g.__setitem__("lr", lr) for g in opt.param_groups]
        with torch.no_grad():
            f8, l1 = corpo(net, x)
            to = testa(tm, f8, l1)
        o = testa(net, f8, l1)
        o = F.interpolate(o, size=y.shape[-2:], mode="bilinear", align_corners=False)
        loss = F.cross_entropy(o, y, weight=wcl, ignore_index=255)
        if a.kd > 0:
            to = F.interpolate(to, size=y.shape[-2:], mode="bilinear", align_corners=False)
            yy = torch.where(y == 255, torch.zeros_like(y), y)
            msk = (~bers[yy] | (y == 255)) & ~bers[to.argmax(1)]
            kl = (F.softmax(to, 1) * (F.log_softmax(to, 1) - F.log_softmax(o, 1))).sum(1)
            loss = loss + a.kd * (kl * msk).sum() / msk.sum().clamp(min=1)
        opt.zero_grad(set_to_none=True); loss.backward(); opt.step()
        tl += float(loss.detach()); it += 1
        if it % 100 == 0:
            print(f"passo {it}/{a.passi} loss {tl / 100:.3f} {(time.time() - t0) / 60:.1f} min", flush=True); tl = 0.0
    min_all = round((time.time() - t0) / 60, 2)
    net.cpu()
    torch.save({"modello": net.state_dict(), "rete": ck["rete"], "w": W, "h": H, "nc": NC, "ep": 0, "copia_veloce": vars(a)},
               os.path.join(od, "migliore.pt"))
    net.to(dev)
    if a.no_test:
        return
    t1 = time.time()
    tv = TV.valuta(net, dev); TV.stampa(tv)
    json.dump(tv, open(os.path.join(od, "test_vero.json"), "w"), indent=1)
    ris = dict(rete=ck["rete"], copia_veloce=vars(a), minuti_allenamento=min_all, n_nostri=len(nostri), n_internet=len(inet))
    if not a.no_fisso:   # test fisso di round4 (prova pulita, dati_round4), stesso formato di train.py -> confronta.py
        import train as T
        _, rr = T.carica_indice(0.05)
        sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
        te = [r for r in rr if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
        ris["prova_asmile-001"] = metriche.valuta(net, te, W, H, dev, D4, CL, corridoio=True)
        p = ris["prova_asmile-001"]
        print("FISSO macro " + " ".join(f"{k} {v:.3f}" for k, v in p["macro"]["per_classe"].items() if v is not None)
              + f"  media {p['macro']['miou_presenti']:.3f}", flush=True)
    ris["minuti_misure"] = round((time.time() - t1) / 60, 2)
    json.dump(ris, open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print(f"FATTO {a.tag}: allenamento {min_all} min, misure {ris['minuti_misure']} min", flush=True)


if __name__ == "__main__":
    main()
