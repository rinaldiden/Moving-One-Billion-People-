#!/usr/bin/env python3
"""train.py — allena il modello di segmentazione del Pi (DDRNet-23-slim o PIDNet-S) sul dataset corridoio, sul Mac (MPS).

Dati: ritagli 512x288 (dataset_corridoio/manifest.csv) + etichette SAM 3 (etichetta_sam3.py, indice classi_pi.json, 255 = ignora).
Risoluzione: --w/--h (default 512x288; domani forse 384x224 dopo la misura sul Pi): immagini e etichette vengono
ridimensionate al volo, nessun dato da rifare.
Divisione per SESSIONE, mai per fotogramma: split.json (in git) fissato alla prima esecuzione e poi riusato
(val ~10%, prova ~15% delle immagini #001; per i logger stessa regola). Frame senza strada visibile (<5% di
strada/marciapiede/segnaletica nelle etichette) esclusi: logger portato a mano, officina, muro davanti.
Perdita: cross-entropy pesata (radice della frequenza inversa, 0,3-10) + testa ausiliaria 0,4; PIDNet anche la testa dei
bordi (BCE sui bordi delle etichette). SGD 0,01 poly come gli autori. Augment: scala 0,75-1,5 + ritaglio, specchio,
luminosita'/contrasto/gamma forti, rumore, sfocatura da moto, rotazione +-5 gradi. Niente mosaic.
Metriche (metriche.py): IoU per classe su tutte le classi e sulle 12 macro di avoid, ritaglio intero e solo corridoio+margine.
Allungare le classi: rilancia classi_pi.py, poi train.py --da <pesi vecchi>.pt (copia le classi vecchie, fine-tuning).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/train.py --rete ddrnet23slim [--w 384 --h 224] [--epoche 80]
     internet: --solo-internet (pre-allenamento sulle immagini internet convertite) poi --da <pre>/migliore.pt [--mix-internet 0.1]
"""
import argparse, csv, json, math, os, random, sys, time
import numpy as np, cv2, torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
from reti import RETI, allunga_testa  # noqa: E402
import metriche  # noqa: E402

D = os.environ.get("ASMILE_SEG_DATI") or os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")   # round3: copia con lab corrette
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
NC = len(CL)
SPLIT = os.environ.get("ASMILE_SEG_SPLIT") or os.path.join(HERE, "split.json")
STRADA_IDS = [v["id"] for v in CL if v["macro"] in ("strada", "marciapiede_cordolo", "linee", "linea_stop", "strisce")]
RARE = {"stop line", "arrow road marking", "road marking", "strisce", "cordolo", "linee_stradali", "pothole", "step", "glass door",
        "shop window", "glass storefront", "gate", "chain", "barrier", "boom barrier", "traffic cone", "bicycle", "wheelchair", "stroller"}
PESI_IMAGENET = os.path.expanduser("~/.asmile_seg_models/pretrained_imagenet/DDRNet23s_imagenet.pth")


def carica_indice(min_strada, righe=0):
    idx = [json.loads(l) for l in open(os.path.join(D, "sam3_index.jsonl"))]
    if righe:                                   # indice CONGELATO: solo le prime N righe (confronti fra allenamenti mentre
        idx = idx[:righe]                       # etichetta_sam3 aggiunge fotogrammi nuovi in coda)
    if os.path.exists(os.path.join(D, "sam3_index_extra.jsonl")):      # fotogrammi stop in piu' (aggiungi_stop.py)
        idx += [json.loads(l) for l in open(os.path.join(D, "sam3_index_extra.jsonl"))]
    esc = os.path.join(HERE, "..", "dataset_corridoio", "esclusi.json")   # 04/12: sessioni tolte da Daniele (es. clip ferme di logger02)
    pref = tuple(json.load(open(esc))["sessioni_che_iniziano_con"]) if os.path.exists(esc) else ()
    seen, out = set(), []
    for r in idx:
        if pref and r.get("sessione", "").startswith(pref):
            continue
        if r["file"] in seen or not os.path.exists(os.path.join(D, "lab", r["file"].split(os.sep, 1)[1])):
            continue
        seen.add(r["file"])
        strada = sum(r["pixel"].get(str(i), 0) for i in STRADA_IDS) / (512 * 288)
        r["_strada"] = strada
        if strada >= min_strada:
            out.append(r)
    return idx, out


def fai_split(rows):
    """Sessioni intere: per unita', ordinate per nome, ogni ~7a sessione alla prova e la successiva alla val, finche'
    prova ~15% e val ~10% delle immagini. Deterministico; scritto in split.json e poi sempre riusato."""
    sp = {"prova": [], "val": [], "regola": "sessioni intere, mai fotogrammi; prova ~15%, val ~10% delle immagini per unita'"}
    for u in sorted({r["unita"] for r in rows}):
        cnt = {}
        for r in rows:
            if r["unita"] == u:
                cnt[r["sessione"]] = cnt.get(r["sessione"], 0) + 1
        tot = sum(cnt.values()); ses = sorted(cnt, key=lambda s: (-cnt[s], s))
        rng = random.Random(7); rng.shuffle(ses)
        p = v = 0
        for s in ses:
            if p < 0.15 * tot and cnt[s] <= 0.2 * tot:
                sp["prova"].append(s); p += cnt[s]
            elif v < 0.10 * tot and cnt[s] <= 0.15 * tot:
                sp["val"].append(s); v += cnt[s]
    json.dump(sp, open(SPLIT, "w"), indent=1)
    return sp


class DS(Dataset):
    def __init__(self, rows, w, h, aug):
        self.rows, self.w, self.h, self.aug = rows, w, h, aug
        self.pila = metriche.PILA                  # portato nei processi del DataLoader (macOS: spawn, il modulo riparte)

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        img = metriche.leggi_img(D, r, self.pila)
        lab = metriche.leggi_lab(D, r)
        if self.aug:
            img, lab = augment(img, lab)
        if img.shape[1] != self.w or img.shape[0] != self.h:
            img = cv2.resize(img, (self.w, self.h), interpolation=cv2.INTER_AREA)
            lab = cv2.resize(lab, (self.w, self.h), interpolation=cv2.INTER_NEAREST)
        x = torch.from_numpy(img.astype(np.float32))
        return (x.permute(2, 0, 1) if x.ndim == 3 else x[None]), torch.from_numpy(lab.astype(np.int64))


def augment(img, lab):
    h, w = img.shape[:2]                      # grigio o pila (t, t-2, t-4): stessa trasformazione a tutti i fotogrammi
    s = random.uniform(0.75, 1.5); a = random.uniform(-5, 5)
    M = cv2.getRotationMatrix2D((w / 2, h / 2), a, s)
    M[0, 2] += random.uniform(-0.1, 0.1) * w; M[1, 2] += random.uniform(-0.08, 0.08) * h
    img = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    lab = cv2.warpAffine(lab, M, (w, h), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
    if random.random() < 0.5:
        img, lab = img[:, ::-1].copy(), lab[:, ::-1].copy()
    f = img.astype(np.float32) / 255
    f = np.clip(f ** random.uniform(0.6, 1.6), 0, 1)
    f = np.clip((f - 0.5) * random.uniform(0.6, 1.4) + 0.5 + random.uniform(-0.25, 0.25), 0, 1)
    if random.random() < 0.3:
        k = random.choice([3, 5, 7, 9]); ker = np.zeros((k, k), np.float32)
        ker[k // 2, :] = 1 / k if random.random() < 0.5 else 0
        if ker.sum() == 0:
            ker[:, k // 2] = 1 / k
        f = cv2.filter2D(f, -1, ker)
    if random.random() < 0.5:
        f = f + np.random.normal(0, random.uniform(0.005, 0.03), f.shape).astype(np.float32)
    return (np.clip(f, 0, 1) * 255).astype(np.uint8), lab


def bordi(lab):
    """Mappa dei bordi (1 dove la classe cambia) per la testa D di PIDNet."""
    l = lab.clone(); l[l == 255] = NC
    e = torch.zeros_like(l, dtype=torch.float32)
    e[:, 1:, :] += (l[:, 1:, :] != l[:, :-1, :]).float(); e[:, :, 1:] += (l[:, :, 1:] != l[:, :, :-1]).float()
    e = (F.max_pool2d(e[:, None], 3, 1, 1)[:, 0] > 0).float()
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rete", default="ddrnet23slim", choices=list(RETI)); ap.add_argument("--w", type=int, default=512); ap.add_argument("--h", type=int, default=288)
    ap.add_argument("--epoche", type=int, default=80); ap.add_argument("--batch", type=int, default=16); ap.add_argument("--lr", type=float, default=0.01)
    ap.add_argument("--min-strada", type=float, default=0.05); ap.add_argument("--da", default=None, help="pesi vecchi per fine-tuning (classi allungate)")
    ap.add_argument("--no-imagenet", action="store_true"); ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--out", default=os.path.expanduser("~/.asmile_seg_models/pi/runs")); ap.add_argument("--tag", default="")
    ap.add_argument("--sovra", type=float, default=2.0, help="sovracampionamento immagini con classi rare (0 = no)")
    ap.add_argument("--peso-difficili", type=float, default=3.0,
                    help="peso in piu' per gli ESEMPI DIFFICILI (aggiungi_difficili.py: scatti di avoid, stop/frenate/sterzate di Daniele)")
    ap.add_argument("--sovra-stop", type=float, default=6.0, help="peso in piu' per le immagini con la linea di stop (priorita' Daniele)")
    ap.add_argument("--val-ogni", type=int, default=4); ap.add_argument("--solo-unita", default=None)
    ap.add_argument("--deboli", default=os.path.expanduser("~/.asmile_seg_models/pi/runs/ddrnet23slim_512x288_round1/risultati.json"),
                    help="risultati.json di un giro vecchio: le classi con IoU basso pesano di piu' (Daniele 01/12: 'allena il piccolo su quello che vede meno'); '' = no")
    ap.add_argument("--forza-deboli", type=float, default=2.0, help="peso classe x (1 + forza*(1-IoU)); immagini: + forza*somma(1-IoU) delle classi presenti")
    ap.add_argument("--no-adatta", action="store_true", help="non riaggiornare i pesi dalle IoU di val durante l'allenamento")
    ap.add_argument("--ohem", type=float, default=0.0, help="OHEM: frazione di pixel piu' difficili tenuti nella perdita (0 = no, es. 0.3)")
    ap.add_argument("--dice", type=float, default=0.0, help="peso della perdita Dice sulle classi critiche (pericolo, strada, linea di stop)")
    ap.add_argument("--curriculum", type=int, default=0, help="prime N epoche solo le classi critiche (le altre ignorate), poi tutte")
    ap.add_argument("--pila3", action="store_true", help="ingresso a 3 fotogrammi (t, t-2, t-4) da img_prec/ (vicini.py)")
    ap.add_argument("--dir-aumentato", default=os.path.expanduser("~/.asmile_seg_models/pi/aumentato"),
                    help="cartella del reale aumentato (v1: aumentato, v2: aumentato_v2)")
    ap.add_argument("--mix-aumentato", type=float, default=0.0,
                    help="frazione in piu' del train presa dal REALE AUMENTATO (training/virtuale/reale_aumentato.py): solo train, mai val/prova")
    ap.add_argument("--dir-internet", default=os.path.expanduser("~/.asmile_seg_models/pi/internet"),
                    help="immagini da internet portate nella nostra visuale (training/segmentation/internet/scarica_converti.py)")
    ap.add_argument("--mix-internet", type=float, default=0.0,
                    help="frazione in piu' del train presa dalle immagini INTERNET convertite: solo train, mai val/prova")
    ap.add_argument("--solo-internet", action="store_true",
                    help="PRE-ALLENAMENTO: il train sono SOLO le immagini internet (val e prova restano le nostre sessioni)")
    ap.add_argument("--manifest", default=os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv"),
                    help="manifest per gli esempi difficili (round3: quello vivo del checkout principale)")
    ap.add_argument("--peso-bordi", type=float, default=0.0,
                    help="round3 (Daniele 03/12, bordi definiti): pixel entro --banda-bordi px da un cambio di classe pesano 1+k nella perdita")
    ap.add_argument("--banda-bordi", type=int, default=3)
    ap.add_argument("--escludi", default="", help="sessioni fuori da TUTTO (virgola): es. il giro di prova di oggi")
    ap.add_argument("--sovra-classi", default="",
                    help="peso in piu' per le immagini che contengono queste classi, 'chiave=peso;...' (es. cose:person=4;cose:stop line=6)")
    ap.add_argument("--indice-righe", type=int, default=0,
                    help="usa solo le prime N righe di sam3_index.jsonl (0 = tutte): stesso dato per allenamenti da confrontare")
    a = ap.parse_args()
    torch.manual_seed(0); random.seed(0); np.random.seed(0)
    metriche.PILA = a.pila3
    idx, rows = carica_indice(a.min_strada, a.indice_righe)
    if a.solo_unita:
        rows = [r for r in rows if r["unita"] == a.solo_unita]
    escl = {s for s in a.escludi.split(",") if s}
    if escl:
        n0 = len(rows); rows = [r for r in rows if r["sessione"] not in escl]
        print(f"escluse {sorted(escl)}: {n0 - len(rows)} immagini tolte", flush=True)
    if os.path.exists(SPLIT):
        sp = json.load(open(SPLIT))
    else:   # dal manifest intero (tutte le immagini scelte), non solo da quelle gia' etichettate
        sp = fai_split(list(csv.DictReader(open(os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv")))))
    tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"]]
    va = [r for r in rows if r["sessione"] in sp["val"]]
    te = [r for r in rows if r["sessione"] in sp["prova"]]
    if a.mix_aumentato > 0:
        # i fotogrammi aumentati vivono in ~/.asmile_seg_models/pi/aumentato: collegati dentro il dataset (img/aumentato,
        # lab/aumentato) cosi' DS e leggi_lab li leggono come gli altri
        AUM = a.dir_aumentato; nome_ln = os.path.basename(AUM.rstrip("/"))
        for k in ("img", "lab"):
            ln = os.path.join(D, k, nome_ln)
            if not os.path.islink(ln):
                os.symlink(os.path.join(AUM, k), ln)
        aum = [json.loads(l) for l in open(os.path.join(AUM, "indice.jsonl"))]
        random.Random(1).shuffle(aum)
        aum = aum[:int(a.mix_aumentato * len(tr))]
        tr = tr + [dict(file=os.path.join("img", nome_ln, r["file"]), unita="aumentato", sessione="aumentato", pixel=r["pixel"], det=[])
                   for r in aum]
        print(f"reale aumentato nel train: {len(aum)}", flush=True)
    if a.mix_internet > 0 or a.solo_internet:
        # come il reale aumentato: collegate dentro il dataset (img/internet, lab/internet), indice in <dir>/indice.jsonl
        INT = a.dir_internet
        for k in ("img", "lab"):
            ln = os.path.join(D, k, "internet")
            if not os.path.islink(ln):
                os.symlink(os.path.join(INT, k), ln)
        inet = [json.loads(l) for l in open(os.path.join(INT, "indice.jsonl"))]
        random.Random(2).shuffle(inet)
        if not a.solo_internet:
            inet = inet[:int(a.mix_internet * len(tr))]
        inet = [dict(file=os.path.join("img", "internet", r["file"]), unita="internet", sessione="internet", pixel=r["pixel"], det=[])
                for r in inet]
        tr = inet if a.solo_internet else tr + inet
        print(f"internet nel train: {len(inet)}{' (SOLO internet: pre-allenamento)' if a.solo_internet else ''}", flush=True)
    nome = f"{a.rete}_{a.w}x{a.h}{('_' + a.tag) if a.tag else ''}"
    od = os.path.join(a.out, nome); os.makedirs(od, exist_ok=True)
    print(f"{nome}: etichettate {len(idx)}, con strada {len(rows)}; train {len(tr)} val {len(va)} prova {len(te)}", flush=True)
    # pesi delle classi dalla frequenza dei pixel nel train
    px = np.zeros(NC)
    for r in tr:
        for k, v in r["pixel"].items():
            px[int(k)] += v
    fr = px / px.sum(); med = np.median(fr[fr > 0])
    wcl = np.where(fr > 0, np.clip(np.sqrt(med / np.maximum(fr, 1e-12)), 0.3, 10.0), 1.0)
    # classi DEBOLI: quelle che il piccolo vede meno (IoU basso) pesano di piu', all'inizio dal giro vecchio, poi da val
    nomi_cl = [v["chiave"] for v in CL]
    def fattori(per_classe):
        return np.array([1.0 + a.forza_deboli * (1.0 - per_classe[n]) if per_classe.get(n) is not None else 1.0 for n in nomi_cl])
    fd = np.ones(NC)
    if a.deboli and os.path.exists(a.deboli):
        rv = json.load(open(a.deboli)); pc = {}
        for k in ("prova_asmile-001", "prova_logger02"):   # #001 prima (test grande); il logger solo dove #001 non ha la classe
            for n, v in rv.get(k, {}).get("per_classe", {}).items():
                if v is not None and n not in pc:
                    pc[n] = v
        fd = fattori(pc)
        print("classi deboli (fattore): " + ", ".join(f"{CL[i]['it']} {fd[i]:.1f}" for i in np.argsort(-fd)[:15]), flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    net = RETI[a.rete](NC)
    info = {}
    if a.da:
        sd = torch.load(a.da, map_location="cpu", weights_only=False); sd = sd.get("modello", sd)
        allunga_testa(net, sd, NC); info["init"] = f"fine-tuning da {a.da}"
    elif a.rete == "ddrnet23slim" and not a.no_imagenet:
        n, t = net.carica_imagenet(PESI_IMAGENET); info["init"] = f"ImageNet-1k ufficiale DDRNet ({n}/{t} tensori, tronco intero)"
    else:
        info["init"] = "da zero (pesi ImageNet di PIDNet-S non scaricabili: link Google Drive morto, 01/12)"
    print(info["init"], flush=True)
    net.to(dev)
    wt = torch.tensor(np.clip(wcl * fd, 0.3, 20.0), dtype=torch.float32, device=dev)
    opt = torch.optim.SGD(net.parameters(), lr=a.lr, momentum=0.9, weight_decay=5e-4, nesterov=False)
    # sovracampionamento delle immagini con classi rare e sottili (linea di stop, strisce, segnaletica, cordolo, buca, vetro):
    # peso = 1 + sovra * (numero di classi rare presenti), cosi' una linea di stop vista 8 volte pesa come 40
    rare = {v["id"] for v in CL if v["chiave"].split(":", 1)[1] in RARE}
    stop_id = [v["id"] for v in CL if v["chiave"] == "cose:stop line"][0]
    MAN = a.manifest
    extra_cl = {}
    for kv in (x for x in a.sovra_classi.split(";") if x):
        k, v = kv.rsplit("=", 1); extra_cl[[c["id"] for c in CL if c["chiave"] == k][0]] = float(v)
    if extra_cl:
        print("sovracampionamento per classe: " + ", ".join(f"{CL[i]['chiave']} +{v}" for i, v in extra_cl.items()), flush=True)
    difficili = {r["file"] for r in csv.DictReader(open(MAN)) if r["sorgente_corridoio"].startswith("difficile_")} if os.path.exists(MAN) else set()
    print(f"esempi difficili nel train: {sum(1 for r in tr if r['file'] in difficili)} (peso +{a.peso_difficili})", flush=True)
    def pesi_immagini(fd):
        return [1.0 + a.sovra * sum(1 for k in r["pixel"] if int(k) in rare) + (a.sovra_stop if str(stop_id) in r["pixel"] else 0)
                + (a.peso_difficili if r["file"] in difficili else 0) + sum(fd[int(k)] - 1.0 for k in r["pixel"])
                + sum(extra_cl.get(int(k), 0.0) for k in r["pixel"]) for r in tr]
    pesi_img = pesi_immagini(fd)
    smp = torch.utils.data.WeightedRandomSampler(pesi_img, num_samples=len(tr), replacement=True) if a.sovra > 0 else None
    dl = DataLoader(DS(tr, a.w, a.h, True), batch_size=a.batch, shuffle=smp is None, sampler=smp, num_workers=a.workers, drop_last=True,
                    persistent_workers=True)
    it_tot = a.epoche * len(dl); it = 0; best = (-1, -1); storia = []
    t0 = time.time()
    import cancello_sam3 as _CS                                 # classi critiche = pericolo (cose) + strada + linea di stop
    CRIT = sorted(set(_CS.PERICOLO_IDS) | {v["id"] for v in CL if v["chiave"] in ("sfondo:strada", "sfondo:marciapiede", "sfondo:cordolo", "cose:stop line")})
    crit_t = torch.tensor(CRIT, device=dev)
    for ep in range(1, a.epoche + 1):
        net.train(); tl = 0
        for x, y in dl:
            x, y = x.to(dev), y.to(dev)
            lr = a.lr * (1 - it / it_tot) ** 0.9
            for g in opt.param_groups:
                g["lr"] = lr
            outs = net(x)
            loss = 0
            for j, o in enumerate(outs[:2]):
                o = F.interpolate(o, size=y.shape[-2:], mode="bilinear", align_corners=False)
                yy = y
                if a.curriculum and ep <= a.curriculum:          # curriculum: prima solo le classi critiche
                    yy = torch.where(torch.isin(y, crit_t) , y, torch.full_like(y, 255))
                if a.ohem > 0 and j == 0:                         # OHEM: solo i pixel piu' difficili (almeno 1/8 dei validi)
                    lp = F.cross_entropy(o, yy, weight=wt, ignore_index=255, reduction="none")[yy != 255]
                    k = max(int(a.ohem * lp.numel()), lp.numel() // 8, 1)
                    loss = loss + (torch.topk(lp, min(k, lp.numel()))[0].mean() if lp.numel() else o.sum() * 0)
                elif a.peso_bordi > 0 and j == 0:                 # bordi: piu' peso ai pixel vicini a un cambio di classe
                    lp = F.cross_entropy(o, yy, weight=wt, ignore_index=255, reduction="none")
                    e = F.max_pool2d(bordi(yy)[:, None], 2 * a.banda_bordi - 1, 1, a.banda_bordi - 1)[:, 0]
                    pw = (1.0 + a.peso_bordi * e) * (yy != 255).float()
                    loss = loss + (lp * pw).sum() / pw.sum().clamp(min=1)
                else:
                    loss = loss + (1.0 if j == 0 else 0.4) * F.cross_entropy(o, yy, weight=wt, ignore_index=255)
                if a.dice > 0 and j == 0:                         # Dice sulle classi critiche (per classe presente nel batch)
                    pr = F.softmax(o, 1); val = (y != 255).float()[:, None]
                    oh = F.one_hot(torch.where(y == 255, torch.zeros_like(y), y), NC).permute(0, 3, 1, 2).float()
                    pc, gc = (pr * val)[:, crit_t], (oh * val)[:, crit_t]
                    inter, den = (pc * gc).sum((0, 2, 3)), (pc + gc).sum((0, 2, 3))
                    pres = gc.sum((0, 2, 3)) > 0
                    if pres.any():
                        loss = loss + a.dice * (1 - (2 * inter[pres] + 1) / (den[pres] + 1)).mean()
            if len(outs) == 3:
                e = bordi(y); o = F.interpolate(outs[2], size=y.shape[-2:], mode="bilinear", align_corners=False)[:, 0]
                valid = (y != 255).float()
                pw = torch.clamp((1 - e).sum() / e.sum().clamp(min=1), max=20)
                loss = loss + 1.0 * (F.binary_cross_entropy_with_logits(o, e, pos_weight=pw, reduction="none") * valid).mean()
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step()
            tl += float(loss.detach()); it += 1
        msg = f"ep {ep}/{a.epoche} loss {tl / len(dl):.3f} lr {lr:.4f} {(time.time() - t0) / 60:.1f} min"
        if va and (ep % a.val_ogni == 0 or ep == a.epoche):
            m = metriche.valuta(net, va, a.w, a.h, dev, D, CL)
            msg += f"  val mIoU {m['miou_presenti']:.3f} (macro {m['macro']['miou_presenti']:.3f})"
            storia.append(dict(ep=ep, loss=tl / len(dl), val_miou=m["miou_presenti"], val_macro=m["macro"]["miou_presenti"]))
            if not a.no_adatta:   # sposta il peso sulle classi che in val vede ancora meno (media con i fattori di prima)
                fd = 0.5 * fd + 0.5 * np.where([m["per_classe"].get(n) is not None for n in nomi_cl], fattori(m["per_classe"]), fd)
                wt.copy_(torch.tensor(np.clip(wcl * fd, 0.3, 20.0), dtype=torch.float32))
                if smp is not None:
                    smp.weights = torch.as_tensor(pesi_immagini(fd), dtype=torch.double)
                msg += "  deboli: " + ", ".join(CL[i]["it"] for i in np.argsort(-fd)[:5])
            if m["miou_presenti"] > best[0]:
                best = (m["miou_presenti"], ep)
                torch.save({"modello": net.state_dict(), "rete": a.rete, "w": a.w, "h": a.h, "nc": NC, "ep": ep}, os.path.join(od, "migliore.pt"))
        print(msg, flush=True)
    torch.save({"modello": net.state_dict(), "rete": a.rete, "w": a.w, "h": a.h, "nc": NC, "ep": a.epoche}, os.path.join(od, "ultimo.pt"))
    if not os.path.exists(os.path.join(od, "migliore.pt")):
        torch.save({"modello": net.state_dict(), "rete": a.rete, "w": a.w, "h": a.h, "nc": NC, "ep": a.epoche}, os.path.join(od, "migliore.pt"))
    sd = torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False); net.load_state_dict(sd["modello"])
    ris = dict(dati=D, escluse=sorted(escl), sovra_classi=a.sovra_classi, peso_bordi=a.peso_bordi, banda_bordi=a.banda_bordi, da=a.da, lr=a.lr, rete=a.rete, w=a.w, h=a.h, nc=NC, pila3=a.pila3, mix_aumentato=a.mix_aumentato, mix_internet=a.mix_internet, solo_internet=a.solo_internet, ohem=a.ohem, dice=a.dice, curriculum=a.curriculum, sovra=a.sovra, sovra_stop=a.sovra_stop, epoche=a.epoche, epoca_migliore=best[1], val_miou=best[0], init=info["init"], n_train=len(tr), n_val=len(va),
               n_prova=len(te), split=sp, storia=storia, minuti=round((time.time() - t0) / 60, 1),
               pesi_classi=[round(float(v), 3) for v in wcl], fattori_deboli_finali=[round(float(v), 3) for v in fd], forza_deboli=a.forza_deboli,
               esempi_train={int(i): dict(px=int(px[i]), immagini=sum(1 for r in tr if str(i) in r["pixel"])) for i in range(NC)})
    for u in sorted({r["unita"] for r in te}):
        ris[f"prova_{u}"] = metriche.valuta(net, [r for r in te if r["unita"] == u], a.w, a.h, dev, D, CL, corridoio=True)
    json.dump(ris, open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print(json.dumps({k: ris[k] for k in ("rete", "epoca_migliore", "val_miou", "minuti")}))
    for u in sorted({r["unita"] for r in te}):
        p = ris[f"prova_{u}"]
        print(f"PROVA {u}: mIoU {p['miou_presenti']:.3f}  corridoio {p['corridoio']['miou_presenti']:.3f}  macro {p['macro']['miou_presenti']:.3f}")


if __name__ == "__main__":
    main()
