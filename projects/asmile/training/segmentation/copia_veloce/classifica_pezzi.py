#!/usr/bin/env python3
"""classifica_pezzi.py — CLASSIFICATORE DEL TIPO sui pezzi trovati dalla segmentazione (strada 2 di "al top", 05/12).

Diagnosi sul test vero (Asmile in uso c1, confusione dei pixel veri entro 15 m): la linea di stop e' VISTA come segno a terra
nel 100% dei casi ma chiamata 'strisce'/'segnaletica orizzontale'; il cartello stop e' visto come cartello nel 60-72% ma
chiamato 'cartello stradale'. Quindi la rete trova il PEZZO, sbaglia il TIPO. Qui un classificatore piccolo guarda ogni pezzo:
  - ritaglio del fotogramma a risoluzione NATIVA (hr/, 1152x648) attorno al pezzo (la rete lavora a 512x288: la scritta e
    l'ottagono dello stop e lo spessore della linea li vede molto meglio a 2,25x);
  - forma del pezzo sul PIANO STRADA (altezza camera e pitch di #001): distanza, lunghezza e spessore in metri, verso
    (di traverso / lungo la strada), area; quote delle classi messe dalla rete.
Famiglie:  terra    pezzi di {32,33,40,44,54} -> linea_stop / strisce / linee / freccia / niente
           cartelli pezzi di {11,12}          -> stop / altro_cartello / niente
Etichetta di allenamento = classe vera (SAM 3) maggioritaria sui pixel del pezzo, solo fotogrammi di TRAIN (dati_round4,
sessioni non di prova/val e non del test vero). Il pezzo viene poi rietichettato nella maschera (post per test_vero.valuta).
La rete di segmentazione NON cambia: Asmile resta com'e', il classificatore e' un passo in piu' (misurato in ms).
Uso: classifica_pezzi.py estrai <ck.pt>      (pezzi del train dalla rete data, in ~/.asmile_seg_models/pi/copia_veloce/pezzi/)
     classifica_pezzi.py allena terra|cartelli [--epoche 30]
     classifica_pezzi.py misura <ck.pt> [--soglia-terra 0.5 --soglia-cartelli 0.5]    (test vero con il classificatore)
"""
import argparse, json, math, os, sys, time
import numpy as np, cv2, torch
import torch.nn as nn, torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_vero as TV  # noqa: E402
sys.path.insert(0, os.path.join(TV.ASM, "logger", "depth"))
import segnaletica_post as SP  # noqa: E402

OUT = os.path.join(TV.PI, "copia_veloce", "pezzi")
FAM = {"terra": dict(ids=(32, 33, 40, 44, 54), tipi=("niente", "linea_stop", "strisce", "linee", "freccia"),
                     gt={33: 1, 44: 2, 32: 3, 54: 3, 40: 4}, patch=(32, 96), min_px=15),
       "cartelli": dict(ids=(11, 12), tipi=("niente", "stop", "altro_cartello"), gt={11: 1, 12: 2}, patch=(48, 48), min_px=12)}
NF = 14


def pezzi(pred, fam, img_hr, img_lo=None):
    """componenti della famiglia nella maschera predetta -> lista (maschera bool, patch float32, feats float32)."""
    F_ = FAM[fam]; G = SP._bordi_z(); z = G["z_riga"]; f = G["f512"]
    M = np.isin(pred, F_["ids"]).astype(np.uint8)
    n, cc, st, _ = cv2.connectedComponentsWithStats(M, connectivity=8)
    out = []
    H, W = pred.shape; k = img_hr.shape[1] / W
    ph, pw = F_["patch"]
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < F_["min_px"]:
            continue
        m = cc[y:y + h, x:x + w] == i
        # ritaglio hr allargato attorno al pezzo, stesso rapporto della patch
        cx, cy = x + w / 2, y + h / 2
        if fam == "terra":
            bw = max(w * 1.3, 24); bh = max(h * 1.6, bw * ph / pw)
            bw = max(bw, bh * pw / ph)
        else:
            bw = bh = max(w, h) * 1.5 + 6
        x0, y0 = int(round((cx - bw / 2) * k)), int(round((cy - bh / 2) * k))
        x1, y1 = int(round((cx + bw / 2) * k)), int(round((cy + bh / 2) * k))
        pad = cv2.copyMakeBorder(img_hr, 200, 200, 200, 200, cv2.BORDER_REFLECT)
        cr = pad[y0 + 200:y1 + 200, x0 + 200:x1 + 200]
        if cr.size == 0:
            continue
        p = cv2.resize(cr, (pw, ph), interpolation=cv2.INTER_AREA).astype(np.float32)
        p = (p - p.mean()) / (p.std() + 8.0)
        ys, xs = np.nonzero(m); ys = ys + y; xs = xs + x
        cls = pred[ys, xs]
        # quote delle classi della rete: TOLTE (zeri). Sul train la rete in uso ha memorizzato 33/11 (ci e' stata allenata) e il
        # classificatore imparava "quota 33 alta = linea di stop", che sul test non c'e' mai (prima prova 05/12: 0,09 entro 15 m)
        q = [0.0] * 7
        if fam == "terra":
            zz = z[ys]; ok = np.isfinite(zz) & (zz < 60)
            if ok.sum() < 5:
                continue
            Z = zz[ok]; X = (xs[ok] - W / 2) * Z / f
            P = np.stack([X, Z], 1); P = P - P.mean(0)
            ev, evec = np.linalg.eigh(np.cov(P.T) + 1e-6 * np.eye(2))
            lun, spes = 4 * math.sqrt(max(ev[1], 0)), 4 * math.sqrt(max(ev[0], 0))
            trav = abs(evec[0, 1])                                   # |componente X dell'asse principale|: 1 = di traverso
            feats = [float(np.median(Z)), float(Z.min()), float(Z.max() - Z.min()), lun, spes, trav,
                     math.log1p(a), h / max(w, 1)] + q[:5] + [float(X.mean())]
        else:
            d = f * 0.6 / max(w, 1)
            feats = [math.log(d), w, h, h / max(w, 1), math.log1p(a), a / max(1, w * h), y / H, (cx - W / 2) / W] + q[5:] + [0, 0, 0, 0]
        out.append((cc == i, p, np.array(feats[:NF], np.float32)))
    return out


def etichetta_pezzo(mask, lab, fam):
    g = lab[mask]; g = g[g != 255]
    if len(g) < max(3, 0.3 * mask.sum()):
        return -1                                                     # quasi tutto 'ignora': fuori dall'allenamento
    gt = FAM[fam]["gt"]; v = np.zeros(len(FAM[fam]["tipi"]))
    for c, t in gt.items():
        v[t] += (g == c).sum()
    return int(v.argmax()) if v.max() >= 0.3 * len(g) else 0


def estrai(ck, suff=""):
    os.makedirs(OUT, exist_ok=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    net = TV.carica(ck, dev)
    import json as J
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(TV.PI, "dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(TV.MP, "split_round3.json"))
    import train as T
    sp = J.load(open(os.environ["ASMILE_SEG_SPLIT"])); D4 = os.environ["ASMILE_SEG_DATI"]
    _, rr = T.carica_indice(0.05)
    esc = {"session_20261203_114254", "session_20261202_154400", "session_20261203_171330", "session_20261203_173452"}
    rows = []
    for r in rr:
        if r["unita"] != "asmile-001" or r["sessione"] in sp["prova"] or r["sessione"] in esc:
            continue
        rows.append(dict(file=r["file"], img=os.path.join(D4, r["file"]), lab=os.path.join(D4, "lab", r["file"].split(os.sep, 1)[1]),
                         sessione=r["sessione"], val=r["sessione"] in sp["val"]))
    # + i giri nuovi del 02/12 (etichette round5, mai nel train di c1: pezzi "onesti", la rete non li ha memorizzati)
    for l in open(os.path.join(TV.PI, "scartati_round5_20261205", "sam3_index_round5.jsonl")):
        r = J.loads(l)
        if r["sessione"] in ("session_20261202_144304", "session_20261202_154213"):
            lab = os.path.join(TV.PI, "scartati_round5_20261205", "dataset_lab", r["file"].split(os.sep, 2)[2])
            if os.path.exists(lab):
                rows.append(dict(file=r["file"], img=os.path.join(TV.DS, r["file"]), lab=lab, sessione=r["sessione"], val=False))
    print("fotogrammi", len(rows), flush=True)
    D = {f: dict(p=[], x=[], y=[], s=[], v=[]) for f in FAM}
    t0 = time.time()
    for n, (r, pr) in enumerate(TV.predici(net, rows, dev), 1):
        hr = cv2.imread(TV.hr_di(r), 0); lab = cv2.imread(r["lab"], 0)
        if hr is None or lab is None:
            continue
        for fam in FAM:
            for m, p, x in pezzi(pr, fam, hr):
                y = etichetta_pezzo(m, lab, fam)
                if y < 0:
                    continue
                d = D[fam]; d["p"].append(p); d["x"].append(x); d["y"].append(y); d["s"].append(r["sessione"]); d["v"].append(r["val"])
        if n % 500 == 0:
            print(n, {f: len(D[f]["y"]) for f in FAM}, f"{(time.time() - t0) / 60:.1f} min", flush=True)
    for fam, d in D.items():
        np.savez_compressed(os.path.join(OUT, f"pezzi_{fam}{suff}.npz"), p=np.stack(d["p"]), x=np.stack(d["x"]), y=np.array(d["y"]),
                            s=np.array(d["s"]), v=np.array(d["v"]))
        print(fam, len(d["y"]), "per tipo", np.bincount(d["y"], minlength=len(FAM[fam]["tipi"])).tolist())


class Rete(nn.Module):
    def __init__(self, nt):
        super().__init__()
        c = lambda i, o: nn.Sequential(nn.Conv2d(i, o, 3, padding=1, bias=False), nn.BatchNorm2d(o), nn.ReLU(inplace=True))
        self.cnn = nn.Sequential(c(1, 16), nn.MaxPool2d(2), c(16, 32), nn.MaxPool2d(2), c(32, 48), nn.MaxPool2d(2), c(48, 64),
                                 nn.AdaptiveAvgPool2d(1), nn.Flatten())
        self.mlp = nn.Sequential(nn.Linear(NF, 32), nn.ReLU(inplace=True))
        self.out = nn.Sequential(nn.Dropout(0.2), nn.Linear(64 + 32, nt))
        self.register_buffer("mu", torch.zeros(NF)); self.register_buffer("sd", torch.ones(NF))

    def forward(self, p, x):
        return self.out(torch.cat([self.cnn(p), self.mlp((x - self.mu) / self.sd)], 1))


def stop_coco(feats_stop, rng):
    """cartelli stop di COCO (scarica_stop_coco.py, gia' in grigio e col look OV9281) come patch in piu' per il tipo 'stop';
    le misure del pezzo (distanza, forma) prese a caso da quelle dei cartelli stop veri."""
    d = os.path.join(TV.PI, "copia_veloce", "internet_coco_stop", "ritagli"); P = []
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith("_m.png"):
            continue
        g = cv2.imread(os.path.join(d, f), 0); m = cv2.imread(os.path.join(d, f[:-4] + "_m.png"), 0)
        if g is None or m is None or (m > 127).sum() < 20:
            continue
        ys, xs = np.nonzero(m > 127); cx, cy = xs.mean(), ys.mean(); b = max(np.ptp(xs), np.ptp(ys)) * 1.5 + 4
        for _ in range(4):                                             # 4 versioni: scala, spostamento, rimpicciolita (lontano)
            bb = b * rng.uniform(0.9, 1.2); ox, oy = rng.normal(0, 0.06 * b, 2)
            pad = cv2.copyMakeBorder(g, 300, 300, 300, 300, cv2.BORDER_REFLECT)
            x0, y0 = int(cx + ox - bb / 2) + 300, int(cy + oy - bb / 2) + 300
            cr = pad[max(0, y0):y0 + int(bb), max(0, x0):x0 + int(bb)]
            if min(cr.shape) < 4:
                continue
            small = int(rng.uniform(10, 48))                           # risoluzione vera del cartello lontano
            cr = cv2.resize(cv2.resize(cr, (small, small), interpolation=cv2.INTER_AREA), (48, 48), interpolation=cv2.INTER_LINEAR)
            p = cr.astype(np.float32); P.append((p - p.mean()) / (p.std() + 8.0))
    X = feats_stop[rng.integers(0, len(feats_stop), len(P))]
    return np.stack(P), X


def allena(fam, epoche=30, seme=0, coco=False, extra=()):
    torch.manual_seed(seme); np.random.seed(seme)
    d = np.load(os.path.join(OUT, f"pezzi_{fam}.npz"))
    d2 = os.path.join(OUT, f"pezzi_{fam}_copia.npz")
    if os.path.exists(d2):
        # pezzi trovati dalla COPIA c2_stop_neg sugli stessi fotogrammi: la copia ne inventa (lampioni, semafori, persone,
        # altri cartelli) come sul test, mentre la rete in uso sul suo train li trova puliti -> negativi veri in piu' (05/12)
        e = np.load(d2); d = {k: np.concatenate([d[k], e[k]]) for k in ("p", "x", "y", "s", "v")}
        print("pezzi in piu' dalla copia:", len(e["y"]), "per tipo", np.bincount(e["y"], minlength=len(FAM[fam]["tipi"])).tolist())
    for ex in extra:
        # 06/12: pezzi di giri NUOVI con etichette SAM 3 controllate a occhio (pezzi_145249.py); mai il giro di prova 151327
        e = np.load(os.path.join(OUT, f"pezzi_{fam}_{ex}.npz")); d = {k: np.concatenate([d[k], e[k]]) for k in ("p", "x", "y", "s", "v")}
        print(f"pezzi in piu' da {ex}:", len(e["y"]), "per tipo", np.bincount(e["y"], minlength=len(FAM[fam]["tipi"])).tolist())
    P, X, Y, V = torch.from_numpy(d["p"])[:, None], torch.from_numpy(d["x"]), torch.from_numpy(d["y"]).long(), torch.from_numpy(d["v"])
    if coco and fam == "cartelli":
        pc, xc = stop_coco(d["x"][d["y"] == 1], np.random.default_rng(seme))
        P = torch.cat([P, torch.from_numpy(pc)[:, None]]); X = torch.cat([X, torch.from_numpy(xc)])
        Y = torch.cat([Y, torch.ones(len(pc), dtype=torch.long)]); V = torch.cat([V, torch.zeros(len(pc), dtype=torch.bool)])
        print("stop da COCO in piu':", len(pc))
    nt = len(FAM[fam]["tipi"])
    tr, va = ~V, V
    net = Rete(nt); net.mu.copy_(X[tr].mean(0)); net.sd.copy_(X[tr].std(0) + 1e-3)
    cnt = torch.bincount(Y[tr], minlength=nt).float()
    w = (cnt.sum() / (nt * cnt.clamp(min=1))).clamp(max=20.0)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    idx = torch.nonzero(tr).squeeze(1)
    # campionamento bilanciato per epoca
    pw = w[Y[idx]]; n_ep = min(len(idx), 20000)
    for ep in range(epoche):
        net.train()
        sel = idx[torch.multinomial(pw, n_ep, replacement=True)]
        for b in range(0, n_ep, 256):
            j = sel[b:b + 256]
            p = P[j]
            if torch.rand(1) < 0.5:
                p = torch.flip(p, [3]) if fam == "cartelli" else p          # lo STOP specchiato non e' uno stop: niente flip sui cartelli
            p = p * (0.7 + 0.6 * torch.rand(len(j), 1, 1, 1)) + 0.15 * torch.randn_like(p)
            loss = F.cross_entropy(net(p, X[j]), Y[j], label_smoothing=0.05)
            opt.zero_grad(); loss.backward(); opt.step()
        for g in opt.param_groups:
            g["lr"] = 2e-3 * 0.5 * (1 + math.cos(math.pi * (ep + 1) / epoche))
    net.eval()
    res = {}
    if va.any():
        with torch.no_grad():
            pr = net(P[va], X[va]).argmax(1)
        cm = np.zeros((nt, nt), int)
        for a_, b_ in zip(Y[va].tolist(), pr.tolist()):
            cm[a_, b_] += 1
        res = dict(confusione_val=cm.tolist(), tipi=FAM[fam]["tipi"])
        print(fam, "val (sessioni val di round3) righe=vero colonne=predetto", FAM[fam]["tipi"]); print(cm)
    torch.save(dict(modello=net.state_dict(), fam=fam, nt=nt, nf=NF, coco=coco, extra=list(extra), **res),
               os.path.join(OUT, f"classificatore_{fam}{'_coco' if coco else ''}{''.join('_' + x for x in extra)}.pt"))
    return net


VARIANTE = {"terra": "", "cartelli": ""}       # "_coco" = classificatore dei cartelli con gli stop di COCO in piu'


def carica_cls(fam):
    ck = torch.load(os.path.join(OUT, f"classificatore_{fam}{VARIANTE[fam]}.pt"), map_location="cpu", weights_only=False)
    net = Rete(ck["nt"]); net.load_state_dict(ck["modello"]); return net.eval()


def fai_post(soglie, famiglie=("terra", "cartelli")):
    """post(r, pred) per test_vero.valuta: rietichetta i pezzi col tipo del classificatore.
    terra:    tipo linea_stop con p >= soglia -> 33; un pezzo che la rete chiamava 33 e il classificatore no -> 32.
    cartelli: tipo stop con p >= soglia -> 11; altrimenti un pezzo 11 della rete -> 12."""
    cls = {f: carica_cls(f) for f in famiglie}
    torch.set_num_threads(4)

    def post(r, pred):
        hr = cv2.imread(TV.hr_di(r), 0)
        if hr is None:
            return pred
        out = pred.copy()
        for fam, net in cls.items():
            ps = pezzi(pred, fam, hr)
            if not ps:
                continue
            with torch.no_grad():
                pr = F.softmax(net(torch.from_numpy(np.stack([p for _, p, _ in ps]))[:, None], torch.from_numpy(np.stack([x for _, _, x in ps]))), 1).numpy()
            for (m, _, _), q in zip(ps, pr):
                if fam == "terra":
                    if q[1] >= soglie["terra"]:
                        out[m] = 33
                    elif (pred[m] == 33).any():
                        out[m & (pred == 33)] = 32
                else:
                    if q[1] >= soglie["cartelli"]:
                        out[m] = 11
                    else:
                        out[m & (pred == 11)] = 12
        return out
    return post


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cosa"); ap.add_argument("arg", nargs="?")
    ap.add_argument("--epoche", type=int, default=30); ap.add_argument("--soglia-terra", type=float, default=0.5)
    ap.add_argument("--soglia-cartelli", type=float, default=0.5); ap.add_argument("--out"); ap.add_argument("--coco", action="store_true")
    ap.add_argument("--extra", default="", help="giri in piu' (pezzi_<fam>_<giro>.npz), es. 145249"); ap.add_argument("--variante", default="",
                    help="suffisso del classificatore da misurare per entrambe le famiglie, es. _145249")
    a = ap.parse_args()
    if a.cosa == "estrai":
        estrai(a.arg, "_copia" if "copia_veloce" in a.arg else "")
    elif a.cosa == "allena":
        allena(a.arg, a.epoche, coco=a.coco, extra=tuple(x for x in a.extra.split(",") if x))
    elif a.cosa == "misura":
        if a.coco:
            VARIANTE["cartelli"] = "_coco"
        if a.variante:
            VARIANTE["cartelli"] = VARIANTE["terra"] = a.variante
        dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
        res = TV.valuta(TV.carica(a.arg, dev), dev, post=fai_post({"terra": a.soglia_terra, "cartelli": a.soglia_cartelli}))
        TV.stampa(res)
        if a.out:
            json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
