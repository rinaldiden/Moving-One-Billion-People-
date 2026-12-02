#!/usr/bin/env python3
"""converti_visuale.py — porta un'immagine da internet (colore, camera da auto o da telefono) NELLA NOSTRA VISUALE:
quella del ritaglio 512x288 di #001 (OV9281 mono global shutter, rettificato 1280x800 -> 1152x648 da y0=152 -> 512x288).

Passi (Daniele 02/12: "le metti nella nostra condizione di visuale"):
  1. GRIGIO con pesi da sensore mono al silicio con filtro IR (R 0,40 G 0,42 B 0,18): il datasheet OV9281 non da' la curva
     (solo 13000 mV/uW.cm2.s a 850 nm, NIR forte) e il filtro del modulo Inno-Maker non e' scritto da nessuna parte; i pesi
     si verificano a valle col rapporto di luminosita' vegetazione/strada misurato sui nostri fotogrammi (valuta_visuale.py).
  2. GEOMETRIA: ritaglio 16:9 con campo visivo come il nostro (f 613 px su 512 = 45 gradi orizzontali): larghezza 0,55-0,8
     della sorgente (telefoni/auto 55-75 gradi, la focale vera non c'e'). In verticale il ritaglio si mette in modo che la
     STRADA PIU' LONTANA (riga piu' alta col suolo nella fascia centrale) cada dove cade nei nostri fotogrammi: riga
     campionata dalla distribuzione vera di #001 (mediana ~156 su 288). NB: l'orizzonte vero dei nostri fotogrammi e' verso
     la riga ~115-125 (pitch effettivo ~0 nel ritaglio), NON a riga 34 come direbbe un pitch di 7,4 gradi: quel 7,4 e' il
     pitch RELATIVO fra le due camere della selfcalib (vedi rapporto). L'altezza 0,83 m contro 1,2-1,6 m dell'auto NON si
     compensa senza profondita': le cose alte restano "piu' basse rispetto all'orizzonte" che da noi (limite scritto).
  3. OTTICA E VIDEO: a 1152x648 (la scala del rettificato) sfocatura fino alla nitidezza dei nostri fotogrammi, rumore del
     sensore, compressione JPEG a blocchi 8x8 bassa qualita' (come l'h264 di #001), poi riduzione a 512x288.
  4. LUCE: istogramma portato su quello di un nostro fotogramma vero preso a caso (esposizione e contrasto come i video).
Le etichette seguono la stessa geometria (vicino piu' prossimo); fuori dal ritaglio niente; 255 = ignora.
Uso (libreria): from converti_visuale import Riferimento, converti
      python3 converti_visuale.py --rif   (ricostruisce la cache delle misure sui nostri fotogrammi)
"""
import argparse, json, os, random
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
D = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
CL = json.load(open(os.path.join(HERE, "..", "modello_pi", "classi_pi.json")))["classi"]
ID = {v["chiave"]: v["id"] for v in CL}
W, H = 512, 288
SCALA_HR = (1152, 648)                       # rettificato ritagliato: e' qui che l'h264 fa i suoi blocchi
PESI_GRIGIO = (0.40, 0.42, 0.18)             # R, G, B
SUOLO = [ID[k] for k in ("sfondo:strada", "sfondo:strisce", "sfondo:marciapiede", "sfondo:cordolo", "sfondo:tombino",
                         "sfondo:linee_stradali", "cose:road marking", "cose:stop line", "cose:arrow road marking")]
CACHE = os.path.expanduser("~/.asmile_seg_models/pi/internet/riferimento.json")


def nitidezza(g):
    return float(cv2.Laplacian(g.astype(np.float32), cv2.CV_32F).var())


def strada_alta(lab):
    """riga piu' alta con suolo (>30% della fascia centrale 3/8-5/8 della larghezza); None se non c'e' suolo."""
    w = lab.shape[1]; c = lab[:, int(w * 3 / 8):int(w * 5 / 8)]
    r = np.where(np.isin(c, SUOLO).mean(1) > 0.3)[0]
    return int(r.min()) if len(r) else None


def blocchi(g):
    """quanto si vedono i blocchi 8x8: salto medio sui bordi dei blocchi / salto medio dentro (1 = nessun blocco)."""
    d = np.abs(np.diff(g.astype(np.float32), axis=1))
    bordo = d[:, 7::8].mean(); dentro = np.delete(d, np.s_[7::8], axis=1).mean()
    return float(bordo / max(dentro, 1e-3))


class Riferimento:
    """misure sui nostri fotogrammi veri di #001 (cache su disco): istogrammi, nitidezza, rumore, riga della strada piu' alta."""
    def __init__(self, n=500, rifai=False):
        if os.path.exists(CACHE) and not rifai:
            r = json.load(open(CACHE))
        else:
            idx = [json.loads(l) for l in open(os.path.join(D, "sam3_index.jsonl"))]
            idx = [x for x in idx if x["unita"] == "asmile-001"]
            random.Random(5).shuffle(idx)
            r = dict(cdf=[], lap=[], top=[], rumore=[], file=[])
            for x in idx:
                if len(r["cdf"]) >= n:
                    break
                g = cv2.imread(os.path.join(D, x["file"]), 0); lab = cv2.imread(os.path.join(D, "lab", x["file"].split(os.sep, 1)[1]), 0)
                if g is None or lab is None or g.shape != (H, W):
                    continue
                t = strada_alta(lab)
                if t is None:                    # come nel train: senza strada non e' un fotogramma "di strada"
                    continue
                h = np.bincount(g.ravel(), minlength=256).astype(np.float64)
                r["cdf"].append(np.round(np.cumsum(h) / h.sum(), 5).tolist()); r["lap"].append(nitidezza(g)); r["top"].append(t)
                r["rumore"].append(float((g.astype(np.float32) - cv2.medianBlur(g, 3)).std())); r["file"].append(x["file"])
            os.makedirs(os.path.dirname(CACHE), exist_ok=True); json.dump(r, open(CACHE, "w"))
        self.cdf = np.array(r["cdf"]); self.lap = np.array(r["lap"]); self.top = np.array(r["top"]); self.rumore = np.array(r["rumore"])
        self.file = r["file"]


def grigio(rgb):
    r, g, b = PESI_GRIGIO
    return np.clip(rgb[..., 0] * r + rgb[..., 1] * g + rgb[..., 2] * b, 0, 255).astype(np.uint8)


def porta_istogramma(g, cdf_t, alpha):
    h = np.bincount(g.ravel(), minlength=256).astype(np.float64); cdf = np.cumsum(h) / h.sum()
    lut = np.searchsorted(cdf_t, cdf).clip(0, 255).astype(np.float32)
    lut = alpha * lut + (1 - alpha) * np.arange(256)
    return lut[g].astype(np.uint8)


def ritaglio(lab_src, rng, rif, centro_x=None):
    """(x0, y0, cw, ch) sulla sorgente; None se non si puo' (niente suolo, immagine troppo bassa)."""
    hs, ws = lab_src.shape
    for _ in range(6):
        frac = rng.uniform(0.55, 0.8)
        cw = int(ws * frac); ch = int(cw * 9 / 16)
        if ch > hs:
            ch = hs; cw = int(ch * 16 / 9)
        cx = ws / 2 if centro_x is None else float(np.clip(centro_x + rng.normal(0, 0.12 * cw), cw / 2, ws - cw / 2))
        x0 = int(np.clip(cx - cw / 2, 0, ws - cw))
        t = strada_alta(lab_src[:, x0:x0 + cw])
        if t is None:
            continue
        t_dst = float(rif.top[rng.integers(len(rif.top))])
        y0 = int(round(t - t_dst * ch / H))
        if y0 < 0 or y0 + ch > hs:           # non ci sta: prova un altro campo visivo / un'altra riga
            continue
        return x0, y0, cw, ch
    return None


def converti(rgb, lab_src, rng, rif, centro_x=None):
    """rgb (h, w, 3) uint8 RGB, lab_src (h, w) uint8 gia' nei nostri id (255 = ignora) -> (img 288x512 grigio, lab 288x512) o None."""
    rq = ritaglio(lab_src, rng, rif, centro_x)
    if rq is None:
        return None
    x0, y0, cw, ch = rq
    g = grigio(rgb[y0:y0 + ch, x0:x0 + cw])
    lab = cv2.resize(lab_src[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_NEAREST)
    if (lab == 255).mean() > 0.35 or (lab[int(H * 0.8):] == 255).mean() > 0.3:
        return None                                  # troppo da ignorare o cofano/supporto dell'auto in basso
    hr = cv2.resize(g, SCALA_HR, interpolation=cv2.INTER_AREA if cw > SCALA_HR[0] else cv2.INTER_LINEAR).astype(np.float32)
    k = rng.integers(len(rif.lap)); lap_t = rif.lap[k]                  # nitidezza di un nostro fotogramma a caso
    hr = cv2.GaussianBlur(hr, (0, 0), rng.uniform(0.6, 1.3))          # ottica (lente M12 economica) prima del sensore
    hr = hr + rng.normal(0, rng.uniform(1.5, 3.5), hr.shape)            # rumore del sensore (prima della compressione)
    ok, buf = cv2.imencode(".jpg", np.clip(hr, 0, 255).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, int(rng.integers(18, 45))])
    hr = cv2.imdecode(buf, 0)
    img = cv2.resize(hr, (W, H), interpolation=cv2.INTER_AREA)
    img = porta_istogramma(img, rif.cdf[rng.integers(len(rif.cdf))], rng.uniform(0.7, 1.0))
    for s in (0.5, 0.8, 1.1, 1.5):                                       # ancora troppo nitida rispetto ai nostri: sfoca
        if nitidezza(img) <= lap_t * 1.15:
            break
        img = cv2.GaussianBlur(img, (0, 0), s)
    return img, lab


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--rif", action="store_true"); a = ap.parse_args()
    r = Riferimento(rifai=a.rif)
    print(f"riferimento: {len(r.lap)} fotogrammi #001; nitidezza mediana {np.median(r.lap):.0f}; strada piu' alta mediana "
          f"riga {np.median(r.top):.0f} (5-95%: {np.percentile(r.top, 5):.0f}-{np.percentile(r.top, 95):.0f}); rumore {np.median(r.rumore):.2f}")
