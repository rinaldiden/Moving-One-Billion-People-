#!/usr/bin/env python3
"""studente_d071.py — D071 Fase 2.1 (22/12): COPIA di rete_intera_20261221/studente_ri.py (non toccato) con DUE aggiunte:
  campo 'peso' nelle righe di --giro (moltiplica il peso di campionamento; default 1);
  --peso-cordolo k  peso della classe cordolo (46) nella CE moltiplicato per k (scaletta: «peso cordolo alto»).
Il percorso del file (piano_visione_20261222/) cambia la radice: QUI/HERE si calcolano come nella copia originale (stessa profondita').
Testo di studente_ri.py:
studente_ri.py — 21/12 notte, 2o tentativo della RETE INTERA (via del capo nel mandato di Daniele «deve uscire nettamente
migliore»). COPIA di agents/ricerche/bordo_snello/studente_morbido.py (non toccato: lo usano altri agenti) con due aggiunte:
  --kd-uso w        distillazione dalla rete IN USO (--da, congelata) su tutti i pixel etichettati FUORI dalla fascia del cordolo
                    (etichetta 46 allargata di 4 px): persone, veicoli e il resto restano come oggi; peso x3 dove la rete in uso
                    vede persona/bici/veicolo/palo (--kd-uso-forte).
  --kd-maestro-via  classi (es. 45,46) dove la KD del VECCHIO maestro M3 si spegne: dove M3 o l'etichetta dicono cordolo/marciapiede
                    il cordolo lo insegnano solo le etichette nuove (maestro + fascia stereo).
Testo originale:
studente_morbido.py — asmile-bordo-snello 10/12 (Daniele: "riporta tutto al maestro, tenendo i ms del Pi"): copia di
bordi_train.py (modello_pi, non toccato) con la DISTILLAZIONE MORBIDA dal maestro M3 (morbide_maestro.py):
  --morbide DIR     cartella delle etichette morbide (npz: 4 classi + probabilita' uint8 a 256x144), stessa trasformazione dell'augment
  --kd-accordo      (10/12, dopo s4m_s0: strisce/marciapiede persi) sui fotogrammi SAM 3 la KD solo dove M3 e SAM 3 concordano
  --kd-maestro w    peso della KL(maestro_T || studente_T) * T^2 su TUTTI i pixel validi (anche ai bordi), --kd-T temperatura
  controllo FUGA DI DATI (fuga.py) per nome e per indice su tutto il train prima di partire: bloccante.
Testo originale di bordi_train.py:
bordi_train.py — COPIA di Asmile (round4 c1) allenata per i BORDI (Daniele 06/12: "bordi netti dei segmenti, senza perdere ms
e senza aumentare i calcoli nel Raspi"). Stessa rete ddrnet23slim_r4, stesso ingresso 512x288, stessi parametri: cambia SOLO
come si allena. Si parte sempre da c1 (migliore.pt in uso, mai toccato); si scrive in ~/.asmile_seg_models/pi/bordi/runs/<tag>/.

Dati: train di round4 (dati_round4, split_round3, giro 03/12 11:42 escluso, stesse sessioni di c1). Per i fotogrammi che hanno
l'etichetta SAM 3 a 1152x648 (bordi_etichetta_hr.py, 1 su 4 del train) si puo' usare il bordo vero a risoluzione piena.
Ricetta comune (anche il CONTROLLO k0): SGD momento 0,9, lr poly da --lr, --passi x --batch, augment di train.py (stessa
trasformazione all'etichetta 1152x648), CE pesata come c1 (pesi di frequenza) + testa ausiliaria 0,4, campionamento come c1
(classi rare, linea di stop, sovra_classi di c1), fotogrammi con etichetta hr x2.
Varianti (una alla volta):
  --riempi k        le maschere SAM 3 non si toccano: fessure di 'ignora' larghe fino a 2k px fra due classi -> classe
                    valida piu' vicina (bordo a meta' fessura). Senza, il pixel di bordo non e' MAI nella perdita.
  --soft            etichetta MORBIDA ai bordi: frazione di ogni classe nel blocco 2,25x2,25 della 1152x648 (area-averaging),
                    CE con bersaglio morbido (le 3 classi piu' presenti), 'ignora' toglie peso in proporzione
  --banda-ignora k  pixel entro k px (a 512) da un cambio di classe = ignora (bordo incerto)
  --peso-bordi p    (c1: 2,0, banda 3) peso 1+p ai pixel vicini a un bordo
  --lovasz w        Lovasz-softmax (classi presenti nel lotto) in piu'
  --kd w            distillazione da c1 (congelata) LONTANO dai bordi (oltre --kd-banda px): tiene fermo l'interno, lascia
                    imparare il bordo (protegge il cancello)
  --maestro-hr w    distillazione ai BORDI dalla stessa c1 con ingresso 1152x648 (solo Mac), probabilita' ridotte a 512 per area
08/12 (Daniele: VIA alla copia con una testa piu' fine ai bordi, ~+10% di calcolo sul Pi):
  --rete ddrnet23slim_r2   rete con la seconda rifinitura a 1/2 (reti.py: ramo dall'immagine 1->16->16 + conv1x1, ultima a ZERO):
                    si caricano i pesi di c1 (r4) e al primo passo la rete e' IDENTICA a c1
  --lr-nuova m      lr x m per i pezzi nuovi (r2_feat, r2_out), che partono da zero
  --loss-hr w       perdita sui BORDI a 1152x648: per i fotogrammi con l'etichetta SAM 3 piena (fessure chiuse, classi allineate
                    al 512 in uso), fino a 4000 punti entro 4 px da un cambio di classe + 1000 a caso; i logit a 512x288 si leggono
                    nei punti 1152 con grid_sample bilineare (= stesso ricampionamento dell'uscita). logger02 (932x524) portato a 1152x648.
  --extra f.jsonl   fotogrammi in piu' (correzioni di Daniele sui video, bordi_extra_0812.py) con la loro radice, peso --peso-extra
Uso: PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 nice -n 10 ~/.asmile_depth_venv/bin/python bordi_train.py --tag k0_controllo [--soft] ...
"""
import argparse, json, math, os, random, sys, time
import numpy as np, cv2, torch
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader, WeightedRandomSampler

QUI = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "agents", "ricerche", "bordo_snello"))
HERE = os.path.normpath(os.path.join(QUI, "..", "..", "..", "training", "segmentation", "modello_pi"))
sys.path.insert(0, QUI)
import fuga  # noqa: E402
PI = os.path.expanduser("~/.asmile_seg_models/pi")
os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4"))
os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(HERE, "split_round3.json"))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "copia_veloce"))
import train as T            # noqa: E402
import metriche              # noqa: E402
import bordi_misura as BM    # noqa: E402
from reti import RETI        # noqa: E402

D4 = os.environ["ASMILE_SEG_DATI"]
C1 = os.path.join(PI, "runs", "ddrnet23slim_r4_512x288_c1_guaina", "migliore.pt")
CL = T.CL; NC = T.NC
W, H, WH, HH = 512, 288, 1152, 648
SC = WH / W
C1_SOVRA = "cose:person=3;cose:child=3;cose:stroller=2;cose:stop line=6;sfondo:strisce=3;sfondo:tombino=1.5;cose:pothole=2;cose:bicycle=2;cose:motorcycle=1;cose:dog=2;cose:cat=2;cose:bird=2;cose:animal=2"


def mappa_hr():
    out = {}
    if os.path.exists(BM.IDX):
        for l in open(BM.IDX):
            r = json.loads(l)
            if r["insieme"] == "train":
                out[r["file"]] = r["lab"]
    return out


def morbida(lab_hr, k=3):
    """etichetta 1152x648 -> (indici k classi piu' presenti, frazioni) a 512x288 per area; 255 = classe NC."""
    l = lab_hr.copy(); l[l == 255] = NC
    cls = np.unique(l)
    fr = np.stack([cv2.resize((l == c).astype(np.float32), (W, H), interpolation=cv2.INTER_AREA) for c in cls])   # (n, H, W)
    if len(cls) < k:
        fr = np.concatenate([fr, np.zeros((k - len(cls), H, W), np.float32)]); cls = np.concatenate([cls, [cls[0]] * (k - len(cls))])
    o = np.argsort(-fr, 0)[:k]
    idx = cls[o].astype(np.uint8); val = np.take_along_axis(fr, o, 0).astype(np.float16)
    return idx, val


NPT_B, NPT_R = 4000, 1000      # punti per la perdita a 1152x648: vicino ai bordi + a caso


def punti_hr(lh):
    """punti (x, y normalizzati -1..1 come grid_sample align_corners=False) e classi vere sull'etichetta 1152x648 (255 = niente)."""
    v = lh != 255
    b = BM.cambio_classe(np.where(v, lh, 255)) & v
    b = (cv2.dilate(b.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0) & v
    yb, xb = np.nonzero(b); yv, xv = np.nonzero(v)
    pts = np.full((NPT_B + NPT_R, 2), 0, np.float32); tg = np.full(NPT_B + NPT_R, -1, np.int64)
    k = 0
    for ys, xs, n in ((yb, xb, NPT_B), (yv, xv, NPT_R)):
        if len(ys):
            sel = np.random.randint(0, len(ys), min(n, len(ys)))
            m = len(sel)
            pts[k:k + m, 0] = (xs[sel] + 0.5) / WH * 2 - 1; pts[k:k + m, 1] = (ys[sel] + 0.5) / HH * 2 - 1
            tg[k:k + m] = lh[ys[sel], xs[sel]]; k += m
        k = NPT_B if n == NPT_B else k
    return pts, tg


class BDS(Dataset):
    def __init__(self, rows, hrmap, soft, hr_img, riempi=0, loss_hr=False, morbide=""):
        self.rows, self.hrmap, self.soft, self.hr_img, self.riempi, self.loss_hr = rows, hrmap, soft, hr_img, riempi, loss_hr
        self.morbide = morbide

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        r = self.rows[i]
        RD = r.get("_root", D4)
        img = cv2.imread(os.path.join(RD, r["file"]), 0)
        lab = metriche.leggi_lab(RD, r)
        hp = self.hrmap.get(r["file"]) if (self.soft or self.hr_img or self.loss_hr) else None
        lh = None
        if hp:
            lh = cv2.imread(hp, 0)
            if lh is not None and lh.shape != (HH, WH):          # logger02: ritaglio 932x524 (stesso 16:9) -> 1152x648
                lh = cv2.resize(lh, (WH, HH), interpolation=cv2.INTER_NEAREST)
            lh = BM.allinea(lh, lab) if lh is not None else None
            if lh is not None and self.riempi:
                lh = BM.riempi(lh, BM.RIM)[0]
        if self.riempi:                                  # fessure fra maschere SAM 3 (<= riempi px a 512) -> classe vicina
            lab = BM.riempi(lab, self.riempi)[0]
        gi = None
        if self.hr_img:
            gi = cv2.imread(os.path.join(RD, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", 0)
        # augment di train.py, stessa trasformazione a 512 e a 1152
        s = random.uniform(0.75, 1.5); a = random.uniform(-5, 5)
        M = cv2.getRotationMatrix2D((W / 2, H / 2), a, s)
        M[0, 2] += random.uniform(-0.1, 0.1) * W; M[1, 2] += random.uniform(-0.08, 0.08) * H
        Mh = M.copy(); Mh[:, 2] *= SC
        img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        lab = cv2.warpAffine(lab, M, (W, H), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
        mi = ml = None
        if self.morbide:                                 # etichette morbide del maestro a 256x144: stessa trasformazione
            pz = os.path.join(self.morbide, r["file"].split(os.sep, 1)[1][:-4] + ".npz")
            if os.path.exists(pz):
                z = np.load(pz); Ms = M.copy(); Ms[:, 2] *= 0.5
                mi = np.stack([cv2.warpAffine(c, Ms, (W // 2, H // 2), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=255) for c in z["i"]])
                ml = np.stack([cv2.warpAffine(c.astype(np.float32) / 255.0, Ms, (W // 2, H // 2), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0) for c in z["p"]])
        if lh is not None:
            lh = cv2.warpAffine(lh, Mh, (WH, HH), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=255)
        if gi is not None:
            gi = cv2.warpAffine(gi, Mh, (WH, HH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if random.random() < 0.5:
            img, lab = img[:, ::-1].copy(), lab[:, ::-1].copy()
            if mi is not None:
                mi, ml = mi[:, :, ::-1].copy(), ml[:, :, ::-1].copy()
            lh = lh[:, ::-1].copy() if lh is not None else None
            gi = gi[:, ::-1].copy() if gi is not None else None
        # fotometria (solo immagine; per l'ingresso hr del maestro la stessa curva)
        g1 = random.uniform(0.6, 1.6); c1 = random.uniform(0.6, 1.4); b1 = random.uniform(-0.25, 0.25)
        def foto(x):
            f = x.astype(np.float32) / 255
            f = np.clip(np.clip(f ** g1, 0, 1) - 0.5, -1, 1) * c1 + 0.5 + b1
            return np.clip(f, 0, 1)
        f = foto(img)
        if random.random() < 0.3:                       # sfocatura da moto come train.py
            k = random.choice([3, 5, 7, 9]); ker = np.zeros((k, k), np.float32)
            if random.random() < 0.5:
                ker[k // 2, :] = 1 / k
            else:
                ker[:, k // 2] = 1 / k
            f = cv2.filter2D(f, -1, ker)
        if random.random() < 0.5:
            f = f + np.random.normal(0, random.uniform(0.005, 0.03), f.shape).astype(np.float32)
        img = (np.clip(f, 0, 1) * 255).astype(np.uint8)
        out = dict(x=torch.from_numpy(img.astype(np.float32))[None], y=torch.from_numpy(lab.astype(np.int64)),
                   ha=torch.tensor(lh is not None))
        if self.soft:
            if lh is not None:
                si, sv = morbida(lh)
            else:
                si = np.zeros((3, H, W), np.uint8); sv = np.zeros((3, H, W), np.float16)
            out["si"] = torch.from_numpy(si.astype(np.int64)); out["sv"] = torch.from_numpy(sv.astype(np.float32))
        if self.morbide:
            if mi is None:
                mi = np.full((4, H // 2, W // 2), 255, np.uint8); ml = np.zeros((4, H // 2, W // 2), np.float32)
            out["mi"] = torch.from_numpy(mi.astype(np.int64)); out["ml"] = torch.from_numpy(ml.astype(np.float32))
            out["es"] = torch.tensor(bool(r.get("_extra")))
        if self.loss_hr:
            if lh is not None:
                pts, tg = punti_hr(lh)
            else:
                pts = np.zeros((NPT_B + NPT_R, 2), np.float32); tg = np.full(NPT_B + NPT_R, -1, np.int64)
            out["pts"] = torch.from_numpy(pts); out["ptg"] = torch.from_numpy(tg)
        if self.hr_img:
            out["xh"] = torch.from_numpy(((foto(gi) * 255) if gi is not None else np.zeros((HH, WH), np.float32)).astype(np.float32))[None]
        return out


def bordi_lab(y, k):
    """pixel entro k px da un cambio di classe (255 compreso)."""
    e = T.bordi(y)
    return F.max_pool2d(e[:, None], 2 * k - 1, 1, k - 1)[:, 0] > 0 if k > 1 else e > 0


class Gemella(torch.nn.Module):
    """P2 (RCIL, Zhang 2022): conv vecchia + BN vecchia congelate, conv nuova uguale (stesso kernel/stride/padding) + BN nuova con
    gamma 0 (uscita identica al primo passo); a fine corsa fondi() somma i due rami in una conv senza bias + BN 'identita' + bias'
    (gamma 1, media 0, varianza 1 - eps), cosi' i nomi e il grafo restano quelli della rete in uso."""
    def __init__(self, conv, bn):
        super().__init__()
        self.vecchia = torch.nn.Sequential(conv, bn)
        self.conv = torch.nn.Conv2d(conv.in_channels, conv.out_channels, conv.kernel_size, conv.stride, conv.padding, bias=False)
        torch.nn.init.kaiming_normal_(self.conv.weight); self.conv.weight.data *= 0.1
        self.bn = torch.nn.BatchNorm2d(conv.out_channels, momentum=bn.momentum)
        torch.nn.init.zeros_(self.bn.weight); torch.nn.init.zeros_(self.bn.bias)

    def forward(self, x):
        return self.vecchia(x) + self.bn(self.conv(x))

    @torch.no_grad()
    def fondi(self):
        Wt = 0; bt = 0
        for c, b in ((self.vecchia[0], self.vecchia[1]), (self.conv, self.bn)):
            s = b.weight / torch.sqrt(b.running_var + b.eps)
            Wt = Wt + c.weight * s[:, None, None, None]; bt = bt + b.bias - b.running_mean * s
        c_ = torch.nn.Conv2d(self.conv.in_channels, self.conv.out_channels, self.conv.kernel_size, self.conv.stride, self.conv.padding, bias=False)
        c_.weight.copy_(Wt)
        b_ = torch.nn.BatchNorm2d(self.conv.out_channels, momentum=self.bn.momentum)
        b_.weight.fill_(1.0); b_.bias.copy_(bt); b_.running_mean.zero_(); b_.running_var.fill_(1.0 - b_.eps); b_.eval()
        return c_, b_


def lovasz(prob, y, nc):
    """Lovasz-softmax piatto (Berman 2018) sulle classi presenti nel lotto; prob (B,C,H,W), y (B,H,W) con 255."""
    p = prob.permute(0, 2, 3, 1).reshape(-1, nc); l = y.reshape(-1)
    v = l != 255; p, l = p[v], l[v]
    tot = 0.0; n = 0
    for c in torch.unique(l).tolist():
        fg = (l == c).float(); err = (fg - p[:, c]).abs()
        es, perm = torch.sort(err, descending=True); fs = fg[perm]
        g = fs.sum(); inter = g - fs.cumsum(0); union = g + (1 - fs).cumsum(0)
        jac = 1 - inter / union
        jac = torch.cat([jac[:1], jac[1:] - jac[:-1]])
        tot = tot + torch.dot(es, jac); n += 1
    return tot / max(n, 1)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True)
    ap.add_argument("--passi", type=int, default=1500); ap.add_argument("--batch", type=int, default=12); ap.add_argument("--lr", type=float, default=0.002)
    ap.add_argument("--riempi", type=int, default=0, help="fessure di 'ignora' fra maschere SAM 3 fino a N px (a 512) -> classe valida piu' vicina (1152: 6 px)")
    ap.add_argument("--soft", action="store_true"); ap.add_argument("--banda-ignora", type=int, default=0)
    ap.add_argument("--peso-bordi", type=float, default=2.0); ap.add_argument("--banda-bordi", type=int, default=3)
    ap.add_argument("--lovasz", type=float, default=0.0); ap.add_argument("--kd", type=float, default=0.0); ap.add_argument("--kd-banda", type=int, default=4)
    ap.add_argument("--solo-testa", default="", choices=["", "rif", "testa"], help="corpo congelato: allena solo la rifinitura (rif) o anche la testa 1/8 (testa)")
    ap.add_argument("--da", default="", help="partenza (default c1 in uso); es. una copia gia' allenata")
    ap.add_argument("--solo-hr", action="store_true", help="allena solo sui fotogrammi con l'etichetta SAM 3 a 1152x648")
    ap.add_argument("--maestro-hr", type=float, default=0.0); ap.add_argument("--seme", type=int, default=0)
    ap.add_argument("--rete", default="", help="es. ddrnet23slim_r2: rete diversa da c1, pesi comuni da c1 (08/12)")
    ap.add_argument("--lr-nuova", type=float, default=1.0); ap.add_argument("--loss-hr", type=float, default=0.0)
    ap.add_argument("--extra", default=""); ap.add_argument("--peso-extra", type=float, default=6.0)
    ap.add_argument("--giro", default="", help="14/12: fotogrammi mirati (stop del giro 11/12, stop_giro1112.py) in piu', come --extra")
    ap.add_argument("--quota-giro", type=float, default=0.15, help="quota dei campioni presa dai fotogrammi di --giro")
    ap.add_argument("--peso-stop", type=float, default=0.0, help="peso IN PIU' ai fotogrammi con >= 50 px di linea di stop (SAM 3 o M3)")
    ap.add_argument("--kd-accordo", action="store_true", help="sui fotogrammi SAM 3 la KD del maestro solo dove argmax maestro = SAM 3")
    ap.add_argument("--morbide", default=""); ap.add_argument("--kd-maestro", type=float, default=0.0); ap.add_argument("--kd-T", type=float, default=2.0)
    ap.add_argument("--kd-uso", type=float, default=0.0); ap.add_argument("--kd-uso-forte", type=float, default=3.0)
    ap.add_argument("--kd-maestro-via", default="", help="classi (id) dove la KD del maestro M3 si spegne, es. 45,46")
    # P1/P2 (21/12 notte, agents/ricerche/segmenti_nuovi_senza_rifare/RAPPORTO.md)
    ap.add_argument("--sblocca", default="", help="P1: solo questi moduli si allenano (es. layer5,layer5_,spp,final_layer,rif_feat,rif_out,seghead_extra); il resto congelato, BN comprese")
    ap.add_argument("--pod", type=float, default=0.0, help="P1: distillazione di FEATURE stile POD (PLOP) dalla rete in uso su layer5, layer5_, spp")
    ap.add_argument("--dettaglio", type=float, default=0.0, help="P1: testa di dettaglio STDC (solo allenamento) sui bordi della fascia cordolo")
    ap.add_argument("--gemelle", default="", help="P2: conv gemelle allenabili in parallelo (RCIL) nei Bottleneck di questi moduli, ri-fuse a fine corsa")
    ap.add_argument("--peso-cordolo", type=float, default=1.0, help="D071: peso CE della classe 46 x k")
    ap.add_argument("--workers", type=int, default=5); ap.add_argument("--device", default="mps"); ap.add_argument("--no-test", action="store_true")
    a = ap.parse_args()
    torch.manual_seed(a.seme); random.seed(a.seme); np.random.seed(a.seme)
    od = os.path.join(PI, "bordi", "runs", a.tag); os.makedirs(od, exist_ok=True)
    dev = torch.device(a.device if a.device != "mps" or torch.backends.mps.is_available() else "cpu")
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
    _, rows = T.carica_indice(0.05)
    esc = set(sp.get("escluse", [])) | {"session_20261203_114254"}
    tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in esc]
    hrmap = mappa_hr()
    n_extra = 0
    if a.extra:                                       # correzioni di Daniele (08/12): fotogrammi con radice propria
        for l in open(a.extra):
            r = json.loads(l)
            if os.path.exists(os.path.join(r["_root"], "lab", r["file"].split(os.sep, 1)[1])):
                r["_extra"] = True; tr.append(r); n_extra += 1
                if r.get("lab_hr"):
                    hrmap[r["file"]] = r["lab_hr"]
    n_giro = 0
    if a.giro:                                        # 14/12 stop mirati: stessa forma di --extra, quota fissa nel campionamento
        for l in open(a.giro):
            r = json.loads(l)
            r["_extra"] = True; r["_giro"] = True; tr.append(r); n_giro += 1
            hrmap[r["file"]] = r["lab_hr"]
    fuga.controlla([r["sessione"] for r in tr], a.tag); fuga.controlla_file([r["file"] for r in tr], a.tag)
    print(f"fuga di dati: PULITO ({len(tr)} fotogrammi, {len({r['sessione'] for r in tr})} sessioni)", flush=True)
    if a.morbide:
        nm = sum(os.path.exists(os.path.join(a.morbide, r["file"].split(os.sep, 1)[1][:-4] + ".npz")) for r in tr)
        print(f"etichette morbide del maestro: {nm}/{len(tr)} fotogrammi", flush=True)
    if a.solo_hr:                                     # distillazione pura: solo i fotogrammi con l'etichetta SAM 3 a 1152x648
        tr = [r for r in tr if r["file"] in hrmap]
    # campionamento come c1 (rare, linea di stop, sovra_classi di c1) + fotogrammi con etichetta hr x2 (uguale per tutte le varianti)
    rare = {v["id"] for v in CL if v["chiave"].split(":", 1)[1] in T.RARE}
    stop_id = [v["id"] for v in CL if v["chiave"] == "cose:stop line"][0]
    extra = {}
    for kv in C1_SOVRA.split(";"):
        k, v = kv.rsplit("=", 1); extra[[c["id"] for c in CL if c["chiave"] == k][0]] = float(v)
    w = np.array([(1.0 + 2.0 * sum(1 for k in r["pixel"] if int(k) in rare) + (6.0 if str(stop_id) in r["pixel"] else 0)
                   + sum(extra.get(int(k), 0.0) for k in r["pixel"])) * (2.0 if r["file"] in hrmap else 1.0)
                  * (a.peso_extra if r.get("_extra") else 1.0)
                  + (a.peso_stop if r["pixel"].get(str(stop_id), 0) >= 50 else 0.0) for r in tr])
    w = w * np.array([float(r.get("peso", 1.0)) for r in tr])           # D071: fotogrammi con l'etichetta fine pesati di piu'   # Daniele 10/12: stop a terra
    if n_giro:
        mg = np.array([bool(r.get("_giro")) for r in tr])
        w[mg] = w[mg] / w[mg].sum() * w[~mg].sum() * a.quota_giro / (1 - a.quota_giro)
        print(f"fotogrammi mirati (--giro): {n_giro}, quota campionata {w[mg].sum() / w.sum():.3f}", flush=True)
    px = np.zeros(NC)
    for r in tr:
        for k, v in r["pixel"].items():
            px[int(k)] += v
    fr = px / px.sum(); med = np.median(fr[fr > 0])
    wcl = np.where(fr > 0, np.clip(np.sqrt(med / np.maximum(fr, 1e-12)), 0.3, 10.0), 1.0)
    if a.peso_cordolo != 1.0:                         # D071: peso cordolo alto
        print(f"peso classe cordolo: {wcl[46]:.2f} x {a.peso_cordolo}", flush=True); wcl[46] *= a.peso_cordolo
    wt = torch.tensor(wcl, dtype=torch.float32, device=dev)
    n_hr = sum(1 for r in tr if r["file"] in hrmap)
    ns = sum(1 for r in tr if r["pixel"].get(str(stop_id), 0) >= 50)
    print(f"fotogrammi con linea di stop (>= 50 px): {ns} su {len(tr)}; quota campionata {w[[r['pixel'].get(str(stop_id), 0) >= 50 for r in tr]].sum() / w.sum():.3f}", flush=True)
    print(f"{a.tag}: train {len(tr)} (con etichetta 1152x648: {n_hr}, extra {n_extra}), {a.passi} passi x {a.batch}, varianti "
          + json.dumps({k: v for k, v in vars(a).items() if k in ("rete", "lr_nuova", "loss_hr", "extra", "peso_extra", "seme", "passi", "da", "solo_hr", "solo_testa", "riempi", "soft", "banda_ignora", "peso_bordi", "banda_bordi", "lovasz", "kd", "kd_banda", "maestro_hr", "lr", "morbide", "kd_maestro", "kd_T", "peso_stop", "kd_accordo")}), flush=True)
    if dev.type == "mps":     # MPS e SAM 3 mai insieme (Mac: panic): tengo il lucchetto di SAM 3 per tutto l'allenamento
        import fcntl
        ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
        _lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
        print("aspetto il lucchetto SAM 3 (coda_maestro/.lock)...", flush=True); fcntl.flock(_lk, fcntl.LOCK_EX)
    ck = torch.load(a.da or C1, map_location="cpu", weights_only=False)
    rete = a.rete or ck["rete"]
    net = RETI[rete](NC)
    mancanti, inattesi = net.load_state_dict(ck["modello"], strict=False)
    assert not inattesi and all(k.startswith("r2_") for k in mancanti), (mancanti, inattesi)
    if mancanti:
        print(f"rete {rete}: pesi da {ck['rete']}, nuovi (da zero, ultima conv a 0 = uscita identica): {len(mancanti)} tensori", flush=True)
    net.to(dev).train()
    ck = torch.load(C1, map_location="cpu", weights_only=False)      # la maestra della kd resta c1 (rete r4)
    tm = None
    if a.kd > 0 or a.maestro_hr > 0:
        tm = RETI[ck["rete"]](NC); tm.load_state_dict(ck["modello"]); tm.to(dev).eval()
        for p in tm.parameters():
            p.requires_grad_(False)
    tu = None
    gem = []
    if a.gemelle:                                     # P2: gemelle RCIL (vecchio ramo congelato + nuovo a gamma 0 = uscita identica)
        for nm in a.gemelle.split(","):
            for blk in getattr(net, nm):
                for i in (1, 2, 3):
                    g_ = Gemella(getattr(blk, f"conv{i}"), getattr(blk, f"bn{i}")).to(dev)
                    setattr(blk, f"conv{i}", g_); setattr(blk, f"bn{i}", torch.nn.Identity()); gem.append((blk, i, g_))
        print(f"P2: {len(gem)} conv gemelle in {a.gemelle}", flush=True)
    if a.sblocca:                                     # P1: solo i moduli sbloccati si allenano; gli altri congelati (BN in eval)
        sb = set(a.sblocca.split(","))
        for n_, m_ in net.named_children():
            for p_ in m_.parameters():
                p_.requires_grad_(n_ in sb)
            if n_ not in sb:
                m_.eval()
        if gem:                                       # dentro le gemelle il ramo vecchio resta congelato
            for _, _, g_ in gem:
                for p_ in g_.vecchia.parameters():
                    p_.requires_grad_(False)
                g_.vecchia.eval()
        print(f"P1: sbloccati {sorted(sb)}: {sum(p_.numel() for p_ in net.parameters() if p_.requires_grad)} parametri", flush=True)
    feat_s, feat_t = {}, {}
    if a.pod > 0:
        for nm in ("layer5", "layer5_", "spp"):
            getattr(net, nm).register_forward_hook(lambda m, i, o, nm=nm: feat_s.__setitem__(nm, o))
    det = None
    if a.dettaglio > 0:
        det = torch.nn.Conv2d(32, 1, 1).to(dev); opt_det = torch.optim.Adam(det.parameters(), 1e-3)
        net.rif_feat.register_forward_hook(lambda m, i, o: feat_s.__setitem__("rif", o))
    if a.kd_uso > 0 or a.pod > 0:                                  # la rete IN USO (partenza) congelata: protegge tutto fuori dal cordolo
        cu = torch.load(a.da, map_location="cpu", weights_only=False)
        tu = RETI[cu["rete"]](NC); tu.load_state_dict(cu["modello"]); tu.to(dev).eval()
        if a.pod > 0:
            for nm in ("layer5", "layer5_", "spp"):
                getattr(tu, nm).register_forward_hook(lambda m, i, o, nm=nm: feat_t.__setitem__(nm, o))
        for p_ in tu.parameters():
            p_.requires_grad_(False)
    FORTI = torch.tensor([0, 1, 2, 3, 4, 5, 6, 7, 8, 15, 16, 38, 57, 58, 59], device=dev)
    VIA = torch.tensor([int(x) for x in a.kd_maestro_via.split(",") if x.strip()] or [-1], device=dev)
    dl = DataLoader(BDS(tr, hrmap, a.soft, a.maestro_hr > 0, a.riempi, a.loss_hr > 0, a.morbide), batch_size=a.batch,
                    sampler=WeightedRandomSampler(torch.as_tensor(w, dtype=torch.double), a.passi * a.batch, replacement=True,
                                                  generator=torch.Generator().manual_seed(a.seme)),
                    num_workers=a.workers, drop_last=True, persistent_workers=False)
    if a.solo_testa:          # corpo congelato (pesi e BN): si allena solo la rifinitura 1/4 (+ testa 1/8 se 'testa')
        for p_ in net.parameters():
            p_.requires_grad_(False)
        mods = [net.rif_feat, net.rif_out] + ([net.final_layer] if a.solo_testa == "testa" else [])
        allena = [p_ for m in mods for p_ in m.parameters()]
        for p_ in allena:
            p_.requires_grad_(True)
        net.eval()
        for m in mods:
            m.train()
        opt = torch.optim.AdamW(allena, lr=a.lr, weight_decay=1e-4)
        print(f"solo {a.solo_testa}: {sum(p_.numel() for p_ in allena)} parametri allenati", flush=True)
    else:
        nuovi = [p_ for n_, p_ in net.named_parameters() if n_.startswith("r2_")]
        vecchi = [p_ for n_, p_ in net.named_parameters() if not n_.startswith("r2_")]
        gruppi = [dict(params=vecchi, m=1.0)] + ([dict(params=nuovi, m=a.lr_nuova)] if nuovi else [])
        opt = torch.optim.SGD(gruppi, lr=a.lr, momentum=0.9, weight_decay=5e-4)
    t0 = time.time(); it = 0; tl = 0.0
    for b in dl:
        x, y = b["x"].to(dev), b["y"].to(dev)
        lr = a.lr * (1 - it / a.passi) ** 0.9
        for g in opt.param_groups:
            g["lr"] = lr * g.get("m", 1.0)
        outs = net(x)
        if not isinstance(outs, (list, tuple)):          # corpo in eval: niente testa ausiliaria
            outs = [outs, outs]
        o = F.interpolate(outs[0], size=(H, W), mode="bilinear", align_corners=False)
        aux = F.interpolate(outs[1], size=(H, W), mode="bilinear", align_corners=False)
        yy = y
        if a.banda_ignora > 0:
            yy = torch.where(bordi_lab(y, a.banda_ignora), torch.full_like(y, 255), y)
        lp = F.cross_entropy(o, yy, weight=wt, ignore_index=255, reduction="none")
        pw = (yy != 255).float()
        if a.peso_bordi > 0:
            pw = pw * (1.0 + a.peso_bordi * bordi_lab(y, a.banda_bordi).float())
        if a.soft:
            ha = b["ha"].to(dev)
            si, sv = b["si"].to(dev), b["sv"].to(dev)
            ign = (si == NC).float() * sv
            q = sv * (si != NC).float()
            qs = q.sum(1, keepdim=True)
            q = q / qs.clamp(min=1e-6)
            lsm = F.log_softmax(o, 1)
            sic = si.clamp(max=NC - 1)
            ls = -(q * torch.gather(lsm, 1, sic) * wt[sic]).sum(1)              # CE morbida pesata per classe
            pws = (qs[:, 0] > 0.5).float() * (1 - ign.sum(1)).clamp(min=0)
            if a.peso_bordi > 0:
                pws = pws * (1.0 + a.peso_bordi * bordi_lab(y, a.banda_bordi).float())
            m = ha[:, None, None].float()
            lp = m * ls + (1 - m) * lp
            pw = m * pws + (1 - m) * pw
        loss = (lp * pw).sum() / pw.sum().clamp(min=1)
        if not a.solo_testa:
            loss = loss + 0.4 * F.cross_entropy(aux, y, weight=wt, ignore_index=255)
        if a.lovasz > 0:
            loss = loss + a.lovasz * lovasz(F.softmax(o, 1), y, NC)
        if a.kd > 0:
            with torch.no_grad():
                to = F.interpolate(tm(x), size=(H, W), mode="bilinear", align_corners=False)
            kl = (F.softmax(to, 1) * (F.log_softmax(to, 1) - F.log_softmax(o, 1))).sum(1)
            mk = (~bordi_lab(y, a.kd_banda)).float()
            loss = loss + a.kd * (kl * mk).sum() / mk.sum().clamp(min=1)
        if a.kd_maestro > 0:                               # KL dal maestro M3 (sue 4 classi piu' probabili), temperatura T
            mi = F.interpolate(b["mi"].to(dev).float(), size=(H, W), mode="nearest").long()
            ml = F.interpolate(b["ml"].to(dev), size=(H, W), mode="nearest")
            mv = (mi[:, 0] != 255).float()
            if a.kd_accordo:                               # fotogrammi SAM 3: KD solo dove il maestro e' d'accordo con SAM 3 (o SAM 3 ignora)
                es = b["es"].to(dev)[:, None, None]
                mv = mv * (es | (y == 255) | (mi[:, 0] == y)).float()
            T_ = a.kd_T
            pt = ml.clamp(min=0) ** (1.0 / T_); pt = pt / pt.sum(1, keepdim=True).clamp(min=1e-8)   # = softmax(logit/T) sulle 4
            ls_ = torch.gather(F.log_softmax(o / T_, 1), 1, mi.clamp(max=NC - 1))
            kl = (pt * (torch.log(pt.clamp(min=1e-8)) - ls_)).sum(1) * T_ * T_
            if a.kd_maestro_via:                           # 21/12: niente vecchio maestro su cordolo/marciapiede
                mv = mv * (~torch.isin(mi[:, 0], VIA) & ~torch.isin(y, VIA)).float()
            loss = loss + a.kd_maestro * (kl * mv).sum() / mv.sum().clamp(min=1)
        if a.kd_uso > 0 or a.pod > 0:
            with torch.no_grad():
                tuo = F.interpolate(tu(x), size=(H, W), mode="bilinear", align_corners=False)
        if a.pod > 0:                                      # P1: POD (PLOP, Douillard 2021): feature^2 sommate per righe e colonne, norma L2
            lp_ = 0.0
            for nm in ("layer5", "layer5_", "spp"):
                fs, ft = feat_s[nm].pow(2), feat_t[nm].pow(2)
                vs = F.normalize(torch.cat([fs.sum(3).flatten(1), fs.sum(2).flatten(1)], 1), dim=1)
                vt = F.normalize(torch.cat([ft.sum(3).flatten(1), ft.sum(2).flatten(1)], 1), dim=1)
                lp_ = lp_ + (vs - vt).norm(dim=1).mean()
            loss = loss + a.pod * lp_ / 3
        if a.dettaglio > 0:                                # P1: dettaglio STDC (BCE + Dice) sul bordo della fascia cordolo, a 1/4
            fa = (y == 46).float()[:, None]
            bd = (F.max_pool2d(fa, 5, 1, 2) - (-F.max_pool2d(-fa, 5, 1, 2))).clamp(0, 1)
            bd4 = F.max_pool2d(bd, 4, 4)
            pdl = det(feat_s["rif"])
            if pdl.shape[-2:] != bd4.shape[-2:]:
                bd4 = F.interpolate(bd4, size=pdl.shape[-2:], mode="nearest")
            pr_ = torch.sigmoid(pdl)
            dice = 1 - (2 * (pr_ * bd4).sum() + 1) / (pr_.sum() + bd4.sum() + 1)
            loss = loss + a.dettaglio * (F.binary_cross_entropy_with_logits(pdl, bd4) + dice)
        if a.kd_uso > 0:                                   # 21/12: protezione dalla rete in uso fuori dalla fascia del cordolo
            fascia = F.max_pool2d((y == 46).float()[:, None], 9, 1, 4)[:, 0] > 0
            mk = ((y != 255) & ~fascia).float()
            mk = mk * (1.0 + (a.kd_uso_forte - 1.0) * torch.isin(tuo.argmax(1), FORTI).float())
            T2 = 2.0
            klu = (F.softmax(tuo / T2, 1) * (F.log_softmax(tuo / T2, 1) - F.log_softmax(o / T2, 1))).sum(1) * T2 * T2
            loss = loss + a.kd_uso * (klu * mk).sum() / mk.sum().clamp(min=1)
        if a.loss_hr > 0:
            pts, ptg = b["pts"].to(dev), b["ptg"].to(dev)
            if (ptg >= 0).any():
                lg = F.grid_sample(o, pts[:, None], mode="bilinear", align_corners=False)[:, :, 0]     # (B, C, N)
                lh_ = F.cross_entropy(lg, ptg.clamp(min=0), weight=wt, reduction="none")
                mv = (ptg >= 0).float()
                loss = loss + a.loss_hr * (lh_ * mv).sum() / mv.sum().clamp(min=1)
        if a.maestro_hr > 0:
            with torch.no_grad():
                th = F.softmax(tm(b["xh"].to(dev)), 1)                        # 1/4 di 1152x648 = 288x162
                th = F.interpolate(th, size=(H, W), mode="bilinear", align_corners=False)
            mk = bordi_lab(y, a.kd_banda).float() * (y != 255).float()
            kl = (th * (torch.log(th.clamp(min=1e-6)) - F.log_softmax(o, 1))).sum(1)
            loss = loss + a.maestro_hr * (kl * mk).sum() / mk.sum().clamp(min=1)
        opt.zero_grad(set_to_none=True)
        if det is not None:
            opt_det.zero_grad(set_to_none=True)
        loss.backward(); opt.step()
        if det is not None:
            opt_det.step()
        tl += float(loss.detach()); it += 1
        if it % 100 == 0:
            print(f"passo {it}/{a.passi} loss {tl / 100:.3f} {(time.time() - t0) / 60:.1f} min", flush=True); tl = 0.0
            if dev.type == "mps":
                torch.mps.empty_cache()
    min_all = round((time.time() - t0) / 60, 2)
    net.cpu().eval()
    if gem:                                           # P2: ri-fusione delle gemelle in UNA conv + BN (stesso grafo di prima)
        xp = torch.randn(1, 1, H, W) * 50 + 120
        with torch.no_grad():
            prima = net(xp)
        for blk, i, g_ in gem:
            c_, b_ = g_.fondi()
            setattr(blk, f"conv{i}", c_); setattr(blk, f"bn{i}", b_)
        with torch.no_grad():
            dopo = net(xp)
        print(f"P2: fusione, differenza massima delle uscite {float((prima - dopo).abs().max()):.2e}", flush=True)
    torch.save({"modello": net.state_dict(), "rete": rete, "w": W, "h": H, "nc": NC, "ep": 0, "bordi": vars(a)}, os.path.join(od, "migliore.pt"))
    json.dump(dict(rete=rete, bordi=vars(a), minuti_allenamento=min_all, n_train=len(tr), n_hr=n_hr), open(os.path.join(od, "allenamento.json"), "w"), indent=1)
    print(f"ALLENATO {a.tag} in {min_all} min", flush=True)
    if not a.no_test:
        valuta(od, dev)


def valuta(od, dev):
    """misure della copia: test fisso (risultati.json, formato di train.py per confronta.py), test vero, bordi."""
    import test_vero as TV
    t1 = time.time()
    ck = torch.load(os.path.join(od, "migliore.pt"), map_location="cpu", weights_only=False)
    net = RETI[ck["rete"]](NC); net.load_state_dict(ck["modello"]); net.to(dev).eval()
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
    _, rr = T.carica_indice(0.05)
    te = [r for r in rr if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
    ris = json.load(open(os.path.join(od, "allenamento.json"))) if os.path.exists(os.path.join(od, "allenamento.json")) else {"rete": ck["rete"]}
    ris["prova_asmile-001"] = metriche.valuta(net, te, W, H, dev, D4, CL, corridoio=True)
    p = ris["prova_asmile-001"]
    print("FISSO macro " + " ".join(f"{k} {v:.3f}" for k, v in p["macro"]["per_classe"].items() if v is not None)
          + f"  media {p['macro']['miou_presenti']:.3f}", flush=True)
    json.dump(ris, open(os.path.join(od, "risultati.json"), "w"), indent=1)
    tv = TV.valuta(net, dev); json.dump(tv, open(os.path.join(od, "test_vero.json"), "w"), indent=1)
    lo = TV.valuta_linea_occhio(net, dev); json.dump(lo, open(os.path.join(od, "linea_occhio.json"), "w"), indent=1)
    print("TEST VERO persona giorno IoU", tv["giorno"]["persona"]["iou"], "sera", tv["sera"]["persona"]["iou"], " linea a occhio", lo, flush=True)
    print(f"misure {round((time.time() - t1) / 60, 2)} min", flush=True)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--solo-valuta":
        valuta(sys.argv[2], torch.device("mps" if torch.backends.mps.is_available() else "cpu"))
    else:
        main()
