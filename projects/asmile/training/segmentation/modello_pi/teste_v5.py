#!/usr/bin/env python3
"""teste_v5.py — v5 di Asmile (04/12): due TESTE NUOVE sul modello piccolo del Pi, allenate col SENNO DI POI.

 1. CORRIDOIO LUNGO: dal fotogramma (camera sinistra #001) il percorso VERO poi fatto da Daniele:
    x laterale (m, + destra) alle profondita' z = 0,5..15 m (30 valori) e la posizione [x, z] fra 1, 2, 3, 5 s.
 2. FRENATA VERA: quanto ha frenato Daniele dopo il fotogramma, dalla ruota: decelerazione di picco e media nei 3 s dopo,
    piu' la probabilita' che una sua frenata (manovre_001.csv, chi=Daniele) cominci entro 2 s.
    Le FRENATE DI PROVA (decisioni_daniele.jsonl uso 'solo_freno_come') e le frenate del limiter (non sono Daniele) sono
    tolte dalla perdita del freno: mai al maestro.

Base CONGELATA = il migliore della segmentazione (round4 c1, ddrnet23slim_r4): la segmentazione resta identica bit per bit.
Le teste leggono la stessa feature fusa a 1/8 (x + x_, 128x36x64) che usa la segmentazione, media 2x2 -> 128x18x32
(la media fa parte della testa). Ingressi in piu': velocita' ruota (sempre a bordo) e, nella variante 'ik', anche la
curvatura del corridoio di bordo (corridoio.py, sterzo+giroscopio).

Questo file: la testa (TesteV5), le etichette (prepara) e la cache delle feature della base (feature).
Uscite locali (fuori git): ~/.asmile_seg_models/pi/v5/{etichette_v5.jsonl, feat_18x32.f16, feat_18x32_specchio.f16, feat_indice.json}
Uso: ~/.asmile_depth_venv/bin/python teste_v5.py prepara      (etichette freno + curvatura bordo, solo CPU)
     nice -n 10 ~/.asmile_depth_venv/bin/python teste_v5.py feature   (una passata della base sulle immagini, MPS)
"""
import csv, json, os, re, sys, time
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "training", "traiettoria"))

D_CORR = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
PERCORSI = os.path.join(D_CORR, "percorsi_veri.jsonl")
INVENTARIO = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
MANOVRE = os.path.join(ASM, "training", "set_manovre", "manovre_001.csv")
DECISIONI = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")
OUTD = os.path.expanduser("~/.asmile_seg_models/pi/v5")
ETICHETTE = os.path.join(OUTD, "etichette_v5.jsonl")
FEAT = os.path.join(OUTD, "feat_18x32.f16"); FEAT_FLIP = os.path.join(OUTD, "feat_18x32_specchio.f16")
FEAT_IDX = os.path.join(OUTD, "feat_indice.json")
BASE_PT = os.path.expanduser("~/.asmile_seg_models/pi/runs/ddrnet23slim_r4_512x288_c1_guaina/migliore.pt")
SPLIT = os.path.join(HERE, "split_v5.json")

ORIZZ = ("1s", "2s", "3s", "5s")
NZ = 30                                  # z = 0,5..15 m ogni 0,5
FC, FH, FW = 128, 18, 32                 # feature in cache
H_FRENO = 3.0                            # s: finestra della decelerazione dopo il fotogramma
H_PREAVVISO = 2.0                        # s: "frenata entro 2 s"


# ------------------------------------------------------------------------------------------------------------- testa
class TesteV5(nn.Module):
    """feature 128x18x32 (+ v, + k) -> corridoio (30 x + 8 tempo) e freno (picco, media, logit 'frenata entro 2 s').
    Tronco comune piccolo (conv 1x1 + conv 3x3 passo 2), poi due MLP separati. Il corridoio esce come CORREZIONE di una
    previsione semplice che si fa a bordo senza rete (train_v5.prior): posizione = dritto a velocita' costante (0, v*t),
    x(z) = 0 (variante 'i') o il corridoio di bordo L 2,5 m (variante 'ik'). La rete impara solo quello che la strada aggiunge."""
    def __init__(self, n_extra=1, c=32, hid=256, drop=0.5):
        super().__init__()
        self.tronco = nn.Sequential(nn.Conv2d(FC, c, 1, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True),
                                    nn.Conv2d(c, c, 3, 2, 1, bias=False), nn.BatchNorm2d(c), nn.ReLU(inplace=True))
        n = c * (FH // 2) * (FW // 2) + n_extra
        self.corr = nn.Sequential(nn.Dropout(drop), nn.Linear(n, hid), nn.ReLU(inplace=True), nn.Dropout(drop), nn.Linear(hid, NZ + 8))
        self.freno = nn.Sequential(nn.Dropout(drop), nn.Linear(n, hid // 2), nn.ReLU(inplace=True), nn.Dropout(drop), nn.Linear(hid // 2, 3))

    def forward(self, f, extra):
        h = torch.cat([self.tronco(f).flatten(1), extra], 1)
        c = self.corr(h); b = self.freno(h)
        return c[:, :NZ], c[:, NZ:].view(-1, 4, 2), F.softplus(b[:, :2]), b[:, 2]


def base_congelata(dev):
    from reti import RETI
    sd = torch.load(BASE_PT, map_location="cpu", weights_only=False)
    net = RETI[sd.get("rete", "ddrnet23slim_r4")](sd.get("nc", 61)); net.load_state_dict(sd["modello"]); net.eval().to(dev)
    for p in net.parameters():
        p.requires_grad = False
    return net


@torch.no_grad()
def feature_base(b, x):
    """feature fusa 1/8 (x + x_) della DDRNet (stessa strada di train_distanza.DDRNetDistanza.feature) + media 2x2."""
    from reti import up
    x = b.inp(x); x = b.conv1(x)
    l1 = b.layer1(x); l2 = b.layer2(b.relu(l1)); l3 = b.layer3(b.relu(l2))
    x_ = b.layer3_(b.relu(l2)); x = l3 + b.down3(b.relu(x_)); x_ = x_ + up(b.compression3(b.relu(l3)), x_)
    l4 = b.layer4(b.relu(x)); x_ = b.layer4_(b.relu(x_)); x = l4 + b.down4(b.relu(x_))
    x_ = x_ + up(b.compression4(b.relu(l4)), x_); x_ = b.layer5_(b.relu(x_))
    x = up(b.spp(b.layer5(b.relu(x))), x_)
    return F.avg_pool2d(x + x_, 2)


# ------------------------------------------------------------------------------------------------------------- etichette
def frenate_di_prova():
    """[(sessione, t_s dall'inizio del video, durata_s)] dalle risposte di Daniele (uso 'solo_freno_come')."""
    out = []
    for l in open(DECISIONI):
        r = json.loads(l)
        if r.get("uso") != "solo_freno_come":
            continue
        a = re.search(r"alle ([0-9.]+) s", r["domanda"]); d = re.search(r"in ([0-9.]+) s", r["domanda"])
        out.append((r["sessione"], float(a.group(1)), float(d.group(1)) if d else 3.0))
    return out


def prepara():
    import prove_corridoio as PC
    os.makedirs(OUTD, exist_ok=True)
    inv = {r["sessione"]: r for r in csv.DictReader(open(INVENTARIO)) if r["unita"] == "asmile-001"}
    righe = [json.loads(l) for l in open(PERCORSI) if l.strip()]
    man = list(csv.DictReader(open(MANOVRE)))
    prova = frenate_di_prova()
    per_file = {}
    for r in righe:
        per_file.setdefault(inv[r["sessione"]]["sensori"], []).append(r)
    n_prova = n_lim = 0; out = []
    for sens, rr in sorted(per_file.items()):
        t0 = time.time()
        D = PC.prepara(PC.carica(os.path.join(ASM, sens)))
        K = PC.k_attuale(D)                                         # corridoio di bordo, causale (baseline e ingresso 'ik')
        t = D["t"]; vf = PC.vel(t, D["s"], 0.5)                     # velocita' liscia 0,5 s
        j0 = np.searchsorted(t, t - 0.25).clip(0, len(t) - 1); j1 = np.searchsorted(t, t + 0.25).clip(0, len(t) - 1)
        acc = np.where(t[j1] > t[j0], (vf[j1] - vf[j0]) / np.maximum(t[j1] - t[j0], 1e-3), 0.0)
        dec = np.clip(-acc, 0, None)
        mf = [m for m in man if m["file_sensori"] == sens and m["tipo"] == "frenata"]
        fd = sorted(int(m["t_ms"]) / 1000 for m in mf if m["chi"] == "Daniele")
        fl = [(int(m["t_ms"]) / 1000, float(m["durata_s"] or 3)) for m in mf if m["chi"] != "Daniele"]
        for r in rr:
            ts = r["t_ms"] / 1000; i = int(np.searchsorted(t, ts))
            if i <= 0 or i >= len(t) or abs(t[i] - ts) > 0.1:
                continue
            k = int(np.searchsorted(t, ts + H_FRENO)); ok_f = k < len(t)
            picco = float(dec[i:k + 1].max()) if ok_f else None
            media = float(max(0.0, vf[i] - vf[min(k, len(t) - 1)]) / H_FRENO) if ok_f else None
            entro2 = any(ts < f <= ts + H_PREAVVISO for f in fd)
            # fuori dal freno: frenate di prova (Daniele: "senza motivo, per avere frenata in piu'") e del limiter
            t_vid = ts - int(inv[r["sessione"]]["t0_ms"]) / 1000
            escl = any(s == r["sessione"] and a - 3.0 <= t_vid <= a + d + 1.0 for s, a, d in prova)
            n_prova += escl
            lim = any(a - 3.0 <= ts <= a + d + 1.0 for a, d in fl)
            n_lim += lim and not escl
            out.append(dict(file=r["file"], sessione=r["sessione"], t_ms=r["t_ms"], sensori=os.path.basename(sens),
                            v=round(float(D["v"][i]), 3), k=round(float(K[i]), 5), x=r["x_m"], tempo=[r["tempo_xz_m"].get(h) for h in ORIZZ],
                            dec_picco=None if picco is None else round(picco, 3), dec_media=None if media is None else round(media, 3),
                            frenata_entro2=entro2, freno_ok=bool(ok_f and not escl and not lim), escluso_prova=escl, escluso_limiter=lim))
        print(f"{os.path.basename(sens)}: {len(rr)} fotogrammi, frenate Daniele {len(fd)}, limiter {len(fl)} ({time.time() - t0:.0f} s)", flush=True)
    with open(ETICHETTE, "w") as o:
        for r in out:
            o.write(json.dumps(r) + "\n")
    print(f"FATTO: {len(out)} etichette v5 in {ETICHETTE}; tolti dal freno: {n_prova} fotogrammi di frenate di prova, {n_lim} del limiter")


def feature():
    """una passata della base congelata su tutte le immagini delle etichette -> cache fp16 (N, 128, 18, 32)."""
    import cv2
    righe = [json.loads(l) for l in open(ETICHETTE)]
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    b = base_congelata(dev)
    mm = np.lib.format.open_memmap(FEAT, mode="w+", dtype=np.float16, shape=(len(righe), FC, FH, FW))
    ms = np.lib.format.open_memmap(FEAT_FLIP, mode="w+", dtype=np.float16, shape=(len(righe), FC, FH, FW))
    t0 = time.time(); B = 16
    for s in range(0, len(righe), B):
        x = np.stack([cv2.imread(os.path.join(D_CORR, r["file"]), 0) for r in righe[s:s + B]]).astype(np.float32)[:, None]
        mm[s:s + len(x)] = feature_base(b, torch.from_numpy(x).to(dev)).cpu().numpy().astype(np.float16)
        # immagine SPECCHIATA (sinistra<->destra): aumento per il corridoio, x e curvatura cambiano segno (train_v5.py)
        ms[s:s + len(x)] = feature_base(b, torch.from_numpy(np.ascontiguousarray(x[..., ::-1])).to(dev)).cpu().numpy().astype(np.float16)
        if s % 1600 == 0:
            print(f"{s}/{len(righe)} {(time.time() - t0) / 60:.1f} min", flush=True)
    mm.flush(); ms.flush()
    json.dump(dict(file=[r["file"] for r in righe], base=BASE_PT, forma=[len(righe), FC, FH, FW], minuti=round((time.time() - t0) / 60, 1)),
              open(FEAT_IDX, "w"))
    print(f"FATTO: feature {len(righe)} in {(time.time() - t0) / 60:.1f} min -> {FEAT}")


if __name__ == "__main__":
    {"prepara": prepara, "feature": feature}[sys.argv[1]]()
