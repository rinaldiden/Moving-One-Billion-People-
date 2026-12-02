#!/usr/bin/env python3
"""scarica_converti.py — scarica da Hugging Face SOLO le immagini utili per le classi deboli, le porta nella nostra visuale
(converti_visuale.py) e salva solo il risultato 512x288: gli originali non toccano mai il disco (letti in memoria a pezzi).

Sorgenti (licenze e mappa in mappa_classi.json, fatta da fai_mappa.py):
  mapillary  Mapillary Vistas v2.0, zip ufficiale (29 GB) letto A DISTANZA: si scaricano solo i file scelti (immagine +
             etichetta v2.0). Scelta dal json panoptico (che classi ci sono e quanto grandi): persona, linea di stop, strisce,
             linee, tombini, buche, cordoli, bici, animali, con strada o marciapiede visibili.
  sidewalk   segments/sidewalk-semantic: 1000 foto da marciapiede (Belgio), punto di vista basso: tutte.
  coco       COCO panoptic val2017: solo foto con cane/gatto/cavallo/persona/bici E strada o marciapiede.
Uscita: ~/.asmile_seg_models/pi/internet/{img,lab}/<sorgente>/<id>.png + indice.jsonl (una riga per immagine: file relativo
a img/, sorgente, id, pixel per classe nostra). Riprende da dove era (salta gli id gia' nell'indice).
Dati scaricati = NON fidati: lanciare con python -I; i json/parquet scaricati stanno in internet/_scaricati/.
Uso: ~/.asmile_depth_venv/bin/python -I scarica_converti.py --sorgente mapillary --n 3500 [--thread 6] [--min-libero-gb 6]
"""
import argparse, io, json, os, shutil, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import converti_visuale as CV  # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/internet")
SC = os.path.join(OUT, "_scaricati")
MAPPA = json.load(open(os.path.join(HERE, "mappa_classi.json")))
ZIP_MAP = "datasets/candylion/mapillary-vistas-v2/mapillary-vistas-dataset_public_v2.0.zip"
# priorita' (Daniele 02/12): persona, animale, strisce, linee, linea di stop, poi fondo/cordolo/buca/tombino/gradino, bici
PUNTI_MAP = {"human--person--individual": 5, "human--person--person-group": 4, "human--rider--bicyclist": 3,
             "animal--ground-animal": 6, "animal--bird": 1, "marking--discrete--crosswalk-zebra": 4,
             "marking-only--discrete--crosswalk-zebra": 4, "marking--discrete--stop-line": 5, "marking--continuous--solid": 1.5,
             "marking--continuous--dashed": 1.5, "marking--discrete--arrow--straight": 1, "marking--discrete--other-marking": 1,
             "object--manhole": 2, "object--catch-basin": 2, "object--pothole": 4, "construction--barrier--curb": 1.5,
             "object--vehicle--bicycle": 3, "construction--flat--pedestrian-area": 1}
FONDO_MAP = {"construction--flat--road", "construction--flat--sidewalk", "construction--flat--pedestrian-area"}
_lock = threading.Lock()


def libero_gb():
    return shutil.disk_usage("/").free / 1e9


def lut(mappa):
    t = np.full(256, 255, np.uint8)
    for k, v in mappa.items():
        if v is not None:
            t[int(k)] = v
    return t


class Uscita:
    def __init__(self, sorgente):
        self.s = sorgente
        for k in ("img", "lab"):
            os.makedirs(os.path.join(OUT, k, sorgente), exist_ok=True)
        self.fatti = set()
        if os.path.exists(os.path.join(OUT, "indice.jsonl")):
            for l in open(os.path.join(OUT, "indice.jsonl")):
                r = json.loads(l)
                if r["sorgente"] == sorgente:
                    self.fatti.add(r["id"])
        self.fh = open(os.path.join(OUT, "indice.jsonl"), "a")

    def salva(self, iid, img, lab, extra=None):
        nome = f"{self.s}/{iid}.png"
        cv2.imwrite(os.path.join(OUT, "img", nome), img); cv2.imwrite(os.path.join(OUT, "lab", nome), lab)
        px = {str(int(c)): int(n) for c, n in zip(*np.unique(lab, return_counts=True)) if c != 255}
        r = dict(file=nome, sorgente=self.s, id=iid, pixel=px, **(extra or {}))
        with _lock:
            self.fh.write(json.dumps(r) + "\n"); self.fh.flush(); self.fatti.add(iid)


# ----------------------------------------------------------------------------------------------- Mapillary
def scegli_mapillary(n, seme):
    rng = np.random.default_rng(seme); cand = []
    for sp in ("training", "validation"):
        p = json.load(open(os.path.join(SC, "mapillary", f"{sp}_v2.0_panoptic_panoptic_2020.json")))
        cat = {c["id"]: c["name"] for c in p["categories"]}
        area = {i["id"]: i["width"] * i["height"] for i in p["images"]}
        for a in p["annotations"]:
            A = area[a["image_id"]]; nomi = {}
            for s in a["segments_info"]:
                nm = cat[s["category_id"]]; nomi[nm] = nomi.get(nm, 0) + s["area"] / A
            if sum(nomi.get(k, 0) for k in FONDO_MAP) < 0.05:          # serve suolo visibile
                continue
            punti = sum(PUNTI_MAP.get(k, 0) * min(1.0, v * 200) for k, v in nomi.items())
            if punti < 2:
                continue
            cand.append((punti + rng.uniform(0, 2), sp, a["image_id"], a["segments_info"], cat))
    cand.sort(key=lambda c: -c[0])
    return cand[:n]


def centro_priorita(segs, cat):
    best, cx = 0, None
    for s in segs:
        pt = PUNTI_MAP.get(cat[s["category_id"]], 0) * min(1, s["area"] / 2e4)
        if pt > best:
            best = pt; cx = s["bbox"][0] + s["bbox"][2] / 2
    return cx


def lavora_mapillary(blocco, us, seme, stop):
    from huggingface_hub import HfFileSystem
    z = zipfile.ZipFile(HfFileSystem().open(ZIP_MAP, "rb", block_size=2 * 2**20))
    t = lut(MAPPA["mapillary_v2"]["mappa_idx"])
    rif = CV.Riferimento(); n = 0
    for k, (_, sp, iid, segs, cat) in enumerate(blocco):
        if stop.is_set():
            break
        if iid in us.fatti:
            continue
        try:
            rgb = np.array(Image.open(io.BytesIO(z.read(f"{sp}/images/{iid}.jpg"))).convert("RGB"))
            lab_raw = np.array(Image.open(io.BytesIO(z.read(f"{sp}/v2.0/labels/{iid}.png"))))
        except Exception as e:
            print("salto", iid, e, flush=True); continue
        if lab_raw.shape != rgb.shape[:2]:
            continue
        rng = np.random.default_rng(seme + hash(iid) % 100000)
        r = CV.converti(rgb, t[lab_raw], rng, rif, centro_priorita(segs, cat))
        if r is None:
            continue
        us.salva(iid, r[0], r[1], dict(split_sorgente=sp)); n += 1
    return n


# ----------------------------------------------------------------------------------------------- parquet (sidewalk, coco)
def righe_parquet(repo, colonne):
    import pyarrow.parquet as pq
    from huggingface_hub import HfFileSystem
    fs = HfFileSystem()
    for f in sorted(fs.glob(f"datasets/{repo}/data/*.parquet")):
        pf = pq.ParquetFile(fs.open(f, "rb", block_size=8 * 2**20))
        for g in range(pf.num_row_groups):
            tab = pf.read_row_group(g, columns=colonne).to_pylist()
            for r in tab:
                yield r


def fai_sidewalk(us, n, seme, stop):
    t = lut(MAPPA["sidewalk"]["mappa_idx"]); rif = CV.Riferimento(); k = fatte = 0
    for r in righe_parquet("segments/sidewalk-semantic", ["pixel_values", "label"]):
        iid = f"sw{k:05d}"; k += 1
        if stop.is_set() or fatte >= n:
            break
        if iid in us.fatti:
            continue
        rgb = np.array(Image.open(io.BytesIO(r["pixel_values"]["bytes"])).convert("RGB"))
        lab = np.array(Image.open(io.BytesIO(r["label"]["bytes"])))
        if lab.ndim == 3:
            lab = lab[..., 0]
        res = CV.converti(rgb, t[lab], np.random.default_rng(seme + k), rif)
        if res is not None:
            us.salva(iid, res[0], res[1]); fatte += 1
    return fatte


COCO_SERVE = {1, 2, 17, 18, 19}          # persona, bici, gatto, cane, cavallo
COCO_FONDO = {149, 191}                   # road, pavement-merged


def fai_coco(us, n, seme, stop):
    m = {int(k): v for k, v in MAPPA["coco_panoptic"]["mappa"].items()}; rif = CV.Riferimento(); fatte = 0
    for r in righe_parquet("nielsr/coco-panoptic-val2017", ["image", "label", "segments_info", "image_id"]):
        iid = f"coco{r['image_id']}"
        if stop.is_set() or fatte >= n:
            break
        if iid in us.fatti:
            continue
        segs = r["segments_info"]; cats = {s["category_id"] for s in segs}
        if not (cats & COCO_SERVE) or not (cats & COCO_FONDO):
            continue
        rgb = np.array(Image.open(io.BytesIO(r["image"]["bytes"])).convert("RGB"))
        pan = np.array(Image.open(io.BytesIO(r["label"]["bytes"])).convert("RGB")).astype(np.int64)
        pid = pan[..., 0] + 256 * pan[..., 1] + 65536 * pan[..., 2]
        lab = np.full(pid.shape, 255, np.uint8); cx = None
        for s in segs:
            v = m.get(s["category_id"])
            if v is not None and not s.get("iscrowd"):
                lab[pid == s["id"]] = v
            if s["category_id"] in (18, 17, 19) and cx is None:
                cx = s["bbox"][0] + s["bbox"][2] / 2
        res = CV.converti(rgb, lab, np.random.default_rng(seme + r["image_id"]), rif, cx)
        if res is not None:
            us.salva(iid, res[0], res[1]); fatte += 1
    return fatte


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sorgente", required=True, choices=["mapillary", "sidewalk", "coco"])
    ap.add_argument("--n", type=int, default=3500); ap.add_argument("--thread", type=int, default=6)
    ap.add_argument("--seme", type=int, default=11); ap.add_argument("--min-libero-gb", type=float, default=6.0)
    a = ap.parse_args()
    # la mappa nel json e' per NOME; per le etichette serve per INDICE (Mapillary: ordine di config_v2.0.json)
    if "mappa_idx" not in MAPPA["mapillary_v2"]:
        cfg = json.load(open(os.path.join(SC, "mapillary", "config_v2.0.json")))
        MAPPA["mapillary_v2"]["mappa_idx"] = {str(i): MAPPA["mapillary_v2"]["mappa"][l["name"]] for i, l in enumerate(cfg["labels"])}
    i2l = json.load(open(os.path.join(HERE, "mappa_classi.json")))["sidewalk"]["chiavi"]
    SW_ID2LABEL = {"0": "unlabeled", "1": "flat-road", "2": "flat-sidewalk", "3": "flat-crosswalk", "4": "flat-cyclinglane",
                   "5": "flat-parkingdriveway", "6": "flat-railtrack", "7": "flat-curb", "8": "human-person", "9": "human-rider",
                   "10": "vehicle-car", "11": "vehicle-truck", "12": "vehicle-bus", "13": "vehicle-tramtrain", "14": "vehicle-motorcycle",
                   "15": "vehicle-bicycle", "16": "vehicle-caravan", "17": "vehicle-cartrailer", "18": "construction-building",
                   "19": "construction-door", "20": "construction-wall", "21": "construction-fenceguardrail", "22": "construction-bridge",
                   "23": "construction-tunnel", "24": "construction-stairs", "25": "object-pole", "26": "object-trafficsign",
                   "27": "object-trafficlight", "28": "nature-vegetation", "29": "nature-terrain", "30": "sky", "31": "void-ground",
                   "32": "void-dynamic", "33": "void-static", "34": "void-unclear"}       # id2label.json del dataset
    MAPPA["sidewalk"]["mappa_idx"] = {k: MAPPA["sidewalk"]["mappa"][v] for k, v in SW_ID2LABEL.items() if v in i2l}
    us = Uscita(a.sorgente); stop = threading.Event()

    def guardia():                                 # disco: sotto la soglia si ferma tutto
        while not stop.is_set():
            if libero_gb() < a.min_libero_gb:
                print(f"STOP: disco libero {libero_gb():.1f} GB < {a.min_libero_gb}", flush=True); stop.set()
            time.sleep(10)
    threading.Thread(target=guardia, daemon=True).start()
    t0 = time.time()
    if a.sorgente == "mapillary":
        cand = scegli_mapillary(a.n, a.seme)
        print(f"mapillary: scelte {len(cand)} immagini, gia' fatte {len(us.fatti)}", flush=True)
        blocchi = [cand[i::a.thread] for i in range(a.thread)]
        with ThreadPoolExecutor(a.thread) as ex:
            tot = sum(ex.map(lambda b: lavora_mapillary(b, us, a.seme, stop), blocchi))
    elif a.sorgente == "sidewalk":
        tot = fai_sidewalk(us, a.n, a.seme, stop)
    else:
        tot = fai_coco(us, a.n, a.seme, stop)
    stop.set()
    print(f"{a.sorgente}: convertite {tot} in {(time.time() - t0) / 60:.1f} min; disco libero {libero_gb():.1f} GB", flush=True)


if __name__ == "__main__":
    main()
