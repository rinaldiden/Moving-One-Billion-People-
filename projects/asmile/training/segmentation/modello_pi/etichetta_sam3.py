#!/usr/bin/env python3
"""etichetta_sam3.py — ETICHETTE del modello Pi con SAM 3 a frasi, per OGGETTI e SFONDO (niente Mapillary, Daniele 01/12).

Per ogni ritaglio del dataset corridoio (hr/, risoluzione nativa) SAM 3 riceve TUTTE le frasi di classi_pi.json
(una sola passata dell'encoder, poi le frasi). Ogni maschera diventa pixel della sua classe (indice stabile del modello Pi).
Pittura (l'ultimo vince): superfici grandi -> cose in ordine di confidenza crescente -> segnaletica a terra, che puo'
coprire SOLO strada/strisce/marciapiede/nulla (mai un oggetto).
Soglie come seg_sam3_001.py (L1.classi v2): sicuro >=0.70, basso 0.45-0.70 (tenuto), ignoto <0.45 -> pixel 255 (ignora)
se nessun'altra classe sicura li copre; cancello/recinzione sotto 0.90 = ignoto. Pezzo di bici davanti (ego) = 255.
Decisioni di Daniele applicate (decisioni_daniele.jsonl, classi.json, casi 2-verification risolti il 01/12):
  - buche solo sulla strada (e sicure); ringhiere solo a livello strada/marciapiede (no balconi);
  - muretto/parapetto = muro (non recinzione); portone di casa = porta, portone carrabile chiuso = cancello (SAM 3 decide);
  - liste di pietra chiara nel porfido = segnaletica SOLO se molto chiare (vernice), altrimenti niente;
  - frecce a terra NON sono stop: linea di stop sovrapposta a una freccia -> freccia (e caso dubbio registrato);
  - linea di stop = banda TRASVERSALE (forma come linea_stop.py: angolo <=18 gradi, lunga e sottile), altrimenti diventa
    'road marking' e si registra il dubbio;
  - porta dentro un'auto/furgone = porta dell'auto -> tolta (f3690 26/11);
  - insegne: nessuna classe; archi = contesto; lampioni a lato = classe propria; vetrate = classe propria (distanza a valle).
Uscite (locali): _dataset_corridoio/lab/<...>.png (uint8, id classe, 255 = ignora) alla risoluzione di img/,
                 _dataset_corridoio/sam3_index.jsonl (per immagine: rilevamenti, dubbi, frazione di strada).
Dopo le etichette: correggi_daniele.py (risposte ai casi dubbi del modello Pi). Riprende da dove era rimasto. Uso:
  ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/etichetta_sam3.py [--max N] [--logger-ogni 2]
"""
import argparse, csv, gc, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
MANIFEST = os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv")
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
MODELS = os.path.expanduser("~/.asmile_seg_models")

PROMPTS, P2ID = [], []
for v in CL:
    for p in v["prompt"]:
        PROMPTS.append(p); P2ID.append(v["id"])
ID = {v["chiave"].split(":", 1)[1]: v["id"] for v in CL}
SUPERFICI = [ID[k] for k in ("cielo", "edifici", "muri", "alberi", "prato", "ringhiera", "strada", "marciapiede", "cordolo",
                             "strisce", "tombino", "linee_stradali", "veicolo")]
SEGNALETICA = [ID["road marking"], ID["arrow road marking"], ID["stop line"]]   # ordine di pittura: stop per ultimo
SOTTO_SEGNALETICA = {ID["strada"], ID["strisce"], ID["marciapiede"], ID["tombino"], ID["linee_stradali"], ID["road marking"], 255}
GF = {ID["gate"]: 0.90, ID["fence"]: 0.90}
EGO_LIKE = {ID[k] for k in ("pole", "bollard", "barrier", "traffic sign", "traffic light", "traffic cone")}
VEICOLI = {ID[k] for k in ("car", "van", "truck", "bus", "tractor", "veicolo")}
VETRO = {ID[k] for k in ("glass door", "shop window", "glass storefront")}
MACRO = {v["id"]: v["macro"] for v in CL}
CONF_LOW, CONF_SURE = 0.45, 0.70
CHIARO_MIN = 20          # livelli di grigio: segnaletica vera = vernice nettamente piu' chiara del suolo attorno
ORIZZ = {"asmile-001": 77 / 648, "logger02": 244 / 524}   # riga dell'orizzonte nel ritaglio (#001 pitch 7,4; logger02 pitch ignoto = 0)


def forma_stop(mask):
    """True se la maschera e' una banda trasversale lunga e sottile (come linee_stop in seg_teacher_student.py)."""
    m = mask.astype(np.uint8)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m)
    h, w = m.shape
    for i in range(1, n):
        if st[i, cv2.CC_STAT_AREA] < 0.0003 * h * w:
            continue
        pts = np.column_stack(np.nonzero(lab == i)[::-1]).astype(np.float32)
        (cx, cy), (a, b), ang = cv2.minAreaRect(pts)
        L, T = max(a, b), max(1.0, min(a, b))
        ang = (((ang + 90 if a < b else ang) + 90) % 180) - 90
        if abs(ang) <= 18 and L >= 0.12 * w and L / T >= 4.0:
            return True
    return False


FESSURA_1152 = 6   # px a 1152x648 (BORDI_REGISTRO.md 06/12): 'ignora' fino a 6 px da un pixel valido = fessura fra due maschere


def chiudi_fessure(lab, ego=None, rim=None):
    """08/12 (BORDI_REGISTRO.md): le maschere di SAM 3 NON si toccano. Fra auto e strada, strada e muro resta una fessura di
    'ignora' larga 2-12 px (94% dei contorni di persone e veicoli) e il pixel di bordo non entrava MAI nella perdita.
    Qui, ALLA FONTE e prima del NEAREST: ogni pixel 'ignora' a <= rim px (6 a 1152x648, in scala con la larghezza) da un pixel
    valido prende la classe valida piu' vicina (il bordo va a meta' fessura). Restano 'ignora': le zone larghe (incerti grandi,
    con il loro bordo) e SEMPRE i pixel della bici (ego/guaina), anche se sottili."""
    if rim is None:
        rim = max(1, int(round(FESSURA_1152 * lab.shape[1] / 1152)))
    ign = (lab == 255).astype(np.uint8)
    if not ign.any() or ign.all():
        return lab
    d, lb = cv2.distanceTransformWithLabels(ign, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    vals = lab[ign == 0]
    larga = (cv2.dilate((d > rim).astype(np.uint8), np.ones((2 * rim + 1, 2 * rim + 1), np.uint8)) > 0) & (ign > 0)
    f = (ign > 0) & ~larga
    if ego is not None:
        f &= ~ego
    out = lab.copy()
    out[f] = vals[lb[f] - 1]
    return out


def etichetta(pred, img):
    h, w = img.shape[:2]
    pred.set_image(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    res = pred(text=PROMPTS)[0]
    pred.reset_image()
    dets = []
    if res is not None and res.boxes is not None and len(res.boxes):
        boxes, cls, conf = res.boxes.xyxy.tolist(), res.boxes.cls.int().tolist(), res.boxes.conf.tolist()
        md = res.masks.data.cpu().numpy() if res.masks is not None else None
        lap = cv2.Laplacian(img, cv2.CV_32F); sh = float(lap.var()) + 1e-6
        for k, (b, ci, cf) in enumerate(zip(boxes, cls, conf)):
            cid = P2ID[ci]
            mk = cv2.resize(md[k].astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST) > 0 if md is not None else None
            if mk is None or not mk.any():
                continue
            ego = (((cid in EGO_LIKE and b[3] >= h - 4 and (b[3] - b[1]) > 0.55 * h)
                    # guaina del freno davanti alle camere (Daniele 01/12, caso 27e94544f61c): qualsiasi classe, alta quasi tutta
                    or (b[3] >= h - 8 and (b[3] - b[1]) > 0.80 * h))
                   and (b[2] - b[0]) < 0.35 * w and float(lap[mk].var()) < 0.3 * sh)
            sicuro = cf >= GF.get(cid, CONF_LOW)
            dets.append(dict(id=cid, conf=float(cf), box=[int(v) for v in b], mask=mk, ego=ego, sicuro=sicuro))
    return dets


def dipingi(dets, h, w, img=None, orizzonte=None):
    lab = np.full((h, w), 255, np.uint8)
    dubbi, note = [], []
    # regole di Daniele prima della pittura
    auto = [d for d in dets if d["id"] in VEICOLI and d["sicuro"]]
    for d in dets:
        if d["id"] == ID["door"] and any((d["mask"] & a["mask"]).sum() > 0.5 * d["mask"].sum() for a in auto):
            d["sicuro"] = False; d["tolta"] = "porta dell'auto (Daniele 26/11)"
    frecce = [d for d in dets if d["id"] == ID["arrow road marking"] and d["sicuro"]]
    for d in dets:
        if d["id"] != ID["stop line"] or not d["sicuro"]:
            continue
        if any((d["mask"] & f["mask"]).sum() > 0.3 * d["mask"].sum() for f in frecce):
            d["sicuro"] = False; d["tolta"] = "freccia, non stop (Daniele 26/11)"
            dubbi.append(dict(tipo="stop_su_freccia", conf=round(d["conf"], 2), box=d["box"]))
        elif not forma_stop(d["mask"]):
            d["id"] = ID["road marking"]; d["tolta"] = "forma non trasversale -> segnaletica"
            dubbi.append(dict(tipo="stop_forma", conf=round(d["conf"], 2), box=d["box"]))
        elif d["conf"] < CONF_SURE:
            dubbi.append(dict(tipo="stop_incerto", conf=round(d["conf"], 2), box=d["box"]))
    # Daniele 01/12 (casi 2-verification risolti stamattina):
    #  - buche "stanno sulla strada": tenute solo se sicure (>=0.70) e per meta' almeno sopra strada/marciapiede;
    #  - ringhiere "solo quelle in strada e sui marciapiedi": fuori quelle dei balconi (bordo basso sopra l'orizzonte);
    #  - liste di pietra nel porfido: segnaletica "se sono molto chiare si', ma vanno riconosciute come linee o simboli",
    #    altrimenti disegni senza significato -> la segnaletica deve essere nettamente piu' chiara della strada attorno.
    suolo = np.zeros((h, w), bool)
    for d in dets:
        if d["sicuro"] and d["id"] in (ID["strada"], ID["marciapiede"], ID["strisce"], ID["tombino"]):
            suolo |= d["mask"]
    for d in dets:
        if not d["sicuro"]:
            continue
        if d["id"] in (ID["pothole"],) and (d["conf"] < CONF_SURE or (d["mask"] & suolo).sum() < 0.5 * d["mask"].sum()):
            d["sicuro"] = False; d["tolta"] = "buca fuori strada o incerta (Daniele 01/12)"
        if d["id"] in (ID["railing"], ID["ringhiera"]) and orizzonte is not None and d["box"][3] < orizzonte:
            d["sicuro"] = False; d["tolta"] = "ringhiera di balcone (Daniele 01/12: solo strada e marciapiedi)"
        if img is not None and d["id"] in (ID["road marking"], ID["linee_stradali"], ID["arrow road marking"], ID["stop line"]):
            k = np.ones((15, 15), np.uint8)
            anello = (cv2.dilate(d["mask"].astype(np.uint8), k) > 0) & ~d["mask"] & suolo
            if anello.sum() > 50 and float(img[d["mask"]].mean()) - float(img[anello].mean()) < CHIARO_MIN:
                if d["id"] == ID["stop line"]:
                    dubbi.append(dict(tipo="stop_scuro", conf=round(d["conf"], 2), box=d["box"]))
                d["sicuro"] = False; d["tolta"] = "non abbastanza chiara: disegno del porfido (Daniele 01/12)"
    #  - "muretto basso continuo / parapetto" = muro (Daniele 01/12: 'wall'), non recinzione/barriera
    muri = [d for d in dets if d["sicuro"] and d["id"] == ID["muri"]]
    for d in dets:
        if d["sicuro"] and d["id"] in (ID["fence"], ID["barrier"]) and any((d["mask"] & m["mask"]).sum() > 0.5 * d["mask"].sum() for m in muri):
            d["id"] = ID["muri"]; d["tolta"] = "muretto/parapetto = muro (Daniele 01/12)"
    # pittura
    sup = sorted([d for d in dets if d["sicuro"] and not d["ego"] and d["id"] in SUPERFICI], key=lambda d: (SUPERFICI.index(d["id"]), d["conf"]))
    cose = sorted([d for d in dets if d["sicuro"] and not d["ego"] and d["id"] not in SUPERFICI and d["id"] not in SEGNALETICA], key=lambda d: d["conf"])
    seg = sorted([d for d in dets if d["sicuro"] and not d["ego"] and d["id"] in SEGNALETICA], key=lambda d: (SEGNALETICA.index(d["id"]), d["conf"]))
    for d in sup + cose:
        lab[d["mask"]] = d["id"]
    for d in seg:
        ok = d["mask"] & np.isin(lab, list(SOTTO_SEGNALETICA))
        lab[ok] = d["id"]
    ego = np.zeros((h, w), bool)
    for d in dets:                                  # ego e incerti: 255 dove nessuna classe sicura
        if d["ego"]:
            lab[d["mask"]] = 255; ego |= d["mask"]
    lab = chiudi_fessure(lab, ego)
    # conflitti fra macro diverse (due cose sicure sullo stesso posto)
    for i, a in enumerate(cose):
        for b in cose[i + 1:]:
            if MACRO[a["id"]] == MACRO[b["id"]]:
                continue
            inter = (a["mask"] & b["mask"]).sum()
            if inter > 0.5 * min(a["mask"].sum(), b["mask"].sum()):
                dubbi.append(dict(tipo="conflitto", classi=[a["id"], b["id"]], conf=[round(a["conf"], 2), round(b["conf"], 2)], box=b["box"]))
    for d in dets:
        if d["id"] in VETRO and CONF_LOW <= d["conf"] < CONF_SURE:
            dubbi.append(dict(tipo="vetro_incerto", id=d["id"], conf=round(d["conf"], 2), box=d["box"]))
        if d["id"] == ID["cordolo"] and CONF_LOW <= d["conf"] < 0.6:
            dubbi.append(dict(tipo="cordolo_incerto", conf=round(d["conf"], 2), box=d["box"]))
    curbs = [d for d in dets if d["id"] == ID["cordolo"] and d["sicuro"]]
    steps = [d for d in dets if d["id"] == ID["step"] and d["sicuro"]]
    for a in curbs:
        for b in steps:
            if (a["mask"] & b["mask"]).sum() > 0.5 * min(a["mask"].sum(), b["mask"].sum()):
                dubbi.append(dict(tipo="cordolo_o_gradino", conf=[round(a["conf"], 2), round(b["conf"], 2)], box=b["box"]))
    return lab, dubbi


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max", type=int, default=10 ** 9); ap.add_argument("--logger-ogni", type=int, default=2)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--solo-extra", action="store_true", help="solo le righe 'extra_stop' (aggiungi_stop.py) e 'difficile_*' (aggiungi_difficili.py) del manifest, con la frase in piu' per la linea di stop")
    a = ap.parse_args()
    rows = list(csv.DictReader(open(MANIFEST)))
    if a.solo_extra:
        rows = [r for r in rows if r["sorgente_corridoio"].startswith(("extra_stop", "difficile_"))]
        PROMPTS.append("white stop line painted across the road"); P2ID.append(ID["stop line"])
    sel = [r for r in rows if r["unita"] == "asmile-001"]
    lg = [r for r in rows if r["unita"] != "asmile-001"]
    sel += lg[::a.logger_ogni]
    idx_path = os.path.join(OUT, "sam3_index_extra.jsonl" if a.solo_extra else "sam3_index.jsonl")   # due processi = due file
    done = set()
    if os.path.exists(idx_path):
        done = {json.loads(l)["file"] for l in open(idx_path)}
    # ordine a passate (1 su 4 di ogni sessione, poi le altre): si puo' allenare su un sottoinsieme gia' bilanciato
    pos = {}
    for r in sel:
        k = (r["unita"], r["sessione"]); r["_k"] = pos.get(k, 0); pos[k] = r["_k"] + 1
    sel.sort(key=lambda r: (r["_k"] % 4, r["unita"] != "asmile-001", r["sessione"], r["_k"]))
    todo = [r for r in sel if r["file"] not in done][:a.max]
    print(f"{len(sel)} scelte, {len(done)} gia' fatte, {len(todo)} da fare; {len(PROMPTS)} frasi", flush=True)
    import fcntl                                  # SAM 3: UN processo alla volta sul Mac (01/12: due insieme = scambio 28 GB, Mac piantato)
    _lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")   # stesso lucchetto di maestro_auto/ombra
    print("aspetto il lucchetto SAM 3 (coda_maestro/.lock)...", flush=True); fcntl.flock(_lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    import torch
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(MODELS, "sam3.pt"),
                                                device=a.device, verbose=False, save=False, show=False))
    fo = open(idx_path, "a"); t0 = time.time()
    for n, r in enumerate(todo, 1):
        hr = os.path.join(OUT, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg"
        img = cv2.imread(hr, 0); lo = cv2.imread(os.path.join(OUT, r["file"]), 0)
        if img is None or lo is None:
            continue
        tt = time.time(); dets = etichetta(pred, img); dt = time.time() - tt
        lab, dubbi = dipingi(dets, *img.shape, img=img, orizzonte=ORIZZ.get(r["unita"], 0.3) * img.shape[0])
        lab_lo = cv2.resize(lab, (lo.shape[1], lo.shape[0]), interpolation=cv2.INTER_NEAREST)
        lp = os.path.join(OUT, "lab", r["file"].split(os.sep, 1)[1]); os.makedirs(os.path.dirname(lp), exist_ok=True)
        cv2.imwrite(lp, lab_lo)
        cnt = np.bincount(lab_lo.ravel(), minlength=256)
        strada = float(cnt[[ID["strada"], ID["strisce"], ID["marciapiede"], ID["tombino"], ID["linee_stradali"], ID["road marking"],
                            ID["stop line"], ID["arrow road marking"], ID["cordolo"]]].sum() / lab_lo.size)
        rec = dict(file=r["file"], unita=r["unita"], sessione=r["sessione"], frame=int(r["frame"]), sam3_s=round(dt, 2),
                   n_det=len(dets), ignora=round(float(cnt[255] / lab_lo.size), 3), frazione_strada=round(strada, 3),
                   det=[dict(id=d["id"], conf=round(d["conf"], 3), box=d["box"], sicuro=bool(d["sicuro"]), ego=bool(d["ego"]),
                             **({"tolta": d["tolta"]} if "tolta" in d else {})) for d in dets],
                   pixel={int(k): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}, dubbi=dubbi)
        fo.write(json.dumps(rec) + "\n"); fo.flush()
        if n % 25 == 0:
            gc.collect(); torch.mps.empty_cache()
            el = time.time() - t0
            print(f"{n}/{len(todo)}  {el / n:.2f} s/img  restano {(len(todo) - n) * el / n / 3600:.1f} h", flush=True)
    print("FATTO", len(todo), "in", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
