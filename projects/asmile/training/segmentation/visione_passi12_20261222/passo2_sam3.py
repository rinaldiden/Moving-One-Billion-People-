#!/usr/bin/env python3
"""passo2_sam3.py — Fonderia 22/12, piano aiengineer passo 2 (fonderia/visione_20261222/aiengineer.md §5-6): I PIXEL CONTANO PER
LO STOP? SAM 3 (il maestro) sullo stesso fotogramma due volte:
  PIENA   = ritaglio rettificato 1152x648 della camera di Asmile (*_right), come il dataset;
  RIDOTTA = lo stesso ridotto a 512x288 (INTER_AREA: quello che vede la rete di bordo) e riportato a 1152x648 (bilineare).
Frasi: "stop line" + "white stop line painted across the road" (come l'etichetta del giro 11/12), "stop sign", "traffic light";
soglia del predittore 0,30 come il maestro, oggetti tenuti con conf >= 0,45 (CONF_MIN del maestro; riportata anche 0,30).
Fotogrammi:
  A) giro 11/12 (stop1112: 1152x648 gia' estratti, etichetta SAM 3 + correzioni a mano): fotogrammi con linea di stop (33, >= 30 px
     a 512) o cartello stop (11, >= 10 px);
  B) set stop del maestro (stop_maestro, D062/D064: geometria + OSM + controprove): tutti i positivi di #001 con video sul Mac;
  C) semaforo e cartello stop: fotogrammi dove il maestro (objects_left.csv, conf >= 0,45) ha 'traffic light' / 'stop sign'
     (max 40 per classe, >= 2 s fra due), sessioni #001 con video sul Mac.
Misure:
  - linea di stop PRESA = le maschere 'stop line' (a 512, allargate di 3 px) coprono >= 20% dei pixel di linea dell'etichetta;
    distanza della linea = piano piatto dalla riga mediana dell'etichetta (h 0,828 m, f 619, cy 113,6 a 512): fasce <5, 5-8, 8-12, >12 m;
  - cartello nell'etichetta (A) preso = >= 20% dei pixel coperti da 'stop sign';
  - C: riferimento = oggetti della PIENA; un oggetto e' tenuto dalla RIDOTTA se c'e' un riquadro della stessa classe con IoU >= 0,3.
REGOLA SCRITTA PRIMA nel piano: P3 si propone a Daniele solo se la RIDOTTA perde >= 30% delle linee di stop oltre 8 m che la PIENA
prende (o >= 30% dei corpi di semaforo). Perdita = 1 - prese(ridotta e piena) / prese(piena).
Un solo SAM 3 sul Mac: lucchetto del maestro (coda_maestro/.lock), MPS. Uscite: passo2_sam3.json (qui) + dettaglio locale.
ATTENZIONE (22/12, visto nel log): il maestro chiama SAM3SemanticPredictor senza imgsz -> ultralytics lo fa girare a 644 di lato
lungo (non ai 1008 nativi di SAM 3): la "piena" del maestro vede 644x362, appena 1,26 volte i 512 di Asmile. Per la domanda vera
("i pixel contano?") si rifa' anche con --imgsz 1008 (piena a 1008 contro ridotta riportata a 1008).
Uso: ~/.asmile_depth_venv/bin/python passo2_sam3.py [--max-c 40] [--imgsz 1008]"""
import argparse, bisect, csv, fcntl, gc, glob, json, os, sys, time
os.environ.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "0.45"); os.environ.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.4")
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "perception_pipeline", "stop"), os.path.join(ASM, "training", "perception_pipeline")]
import stop_maestro as S
import tempi_video
LOGS = os.path.join(ASM, "asmile-loggers"); SEG = os.path.join(LOGS, "_seg_auto")
G1112 = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/stop1112/")
SSTOP = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_stop/")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/visione_passi12/")
CALIB = os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")
PROMPTS = ["stop line", "white stop line painted across the road", "stop sign", "traffic light"]
CLS = {0: "linea", 1: "linea", 2: "cartello", 3: "semaforo"}
CW, CH, Y0 = 1152, 648, 152; X0 = (1280 - CW) // 2
F512, CY512, H0 = 619.0, 113.6, 0.828


def z_riga(v):
    return H0 * F512 / max(float(v) - CY512, 1.0)


def fascia(z):
    return "<5" if z < 5 else "5-8" if z < 8 else "8-12" if z < 12 else ">12"


def video_r(sess):
    for p in (os.path.join(LOGS, "asmile-001", f"{sess}_right.h264"), os.path.join(LOGS, "asmile-001", sess, "video_right.h264")):
        if os.path.exists(p):
            return p


def raccogli(max_c):
    items = []
    # A) giro 11/12
    for l in open(G1112 + "stop.jsonl"):
        r = json.loads(l); rel = r["file"].split(os.sep, 1)[1]
        lab = cv2.imread(G1112 + "lab/" + rel, 0)
        if lab is None:
            continue
        lin, car = lab == 33, lab == 11
        if lin.sum() >= 30 or car.sum() >= 10:
            items.append(dict(fonte="A_giro1112", sess=r["sessione"], t=r["t"], hr=G1112 + "hr/" + rel[:-4] + ".jpg",
                              lin=lin if lin.sum() >= 30 else None, car=car if car.sum() >= 10 else None))
    # B) set stop, positivi #001 con video
    for l in open(SSTOP + "indice.jsonl"):
        r = json.loads(l)
        if r["unita"] == "asmile-001" and r["tipo"] == "positivo" and video_r(r["sessione"]):
            lab = cv2.imread(SSTOP + r["lab"], 0)
            if lab is not None and (lab == 1).sum() >= 30:
                items.append(dict(fonte="B_set_stop", sess=r["sessione"], t=r["t"], lin=lab == 1, car=None, evento=r["provenienza"].get("t0")))
    # C) semaforo / cartello dal maestro (camera left), sessioni con video
    for classe in ("traffic light", "stop sign"):
        cand = []
        for f in sorted(glob.glob(os.path.join(SEG, "session_*", "objects_left.csv"))):
            sess = f.split(os.sep)[-2]
            if not video_r(sess) or sess < "session_20261202":                # calib di #001 valida dal 02/12
                continue
            for r in csv.DictReader(open(f)):
                if r["classe"] == classe and float(r["conf"]) >= 0.45:
                    cand.append((sess, int(r["t_ms"])))
        cand = sorted(set(cand)); sel = []; ult = {}
        for s, t in cand:
            if t - ult.get(s, -1e9) >= 2000:
                sel.append((s, t)); ult[s] = t
        rng = np.random.RandomState(22)
        for k in sorted(rng.choice(len(sel), min(max_c, len(sel)), replace=False)):
            s, t = sel[k]; items.append(dict(fonte="C_" + ("semaforo" if classe == "traffic light" else "cartello"), sess=s, t_left=t, lin=None, car=None))
    return items


def carica_hr(items):
    """riempie it['img'] (1152x648 uint8) dai video grezzi per B e C (rettifica della calib di #001, ritaglio dell'Ingresso)."""
    U = S.Unita("asmile-001", CALIB); R = U.R
    per = {}
    for it in items:
        if "hr" in it:
            it["img"] = cv2.imread(it["hr"], 0)
        else:
            per.setdefault(it["sess"], []).append(it)
    for sess, its in per.items():
        sd = os.path.join(LOGS, "asmile-001", sess); tR = tempi_video.tempi(os.path.join(sd, "frames_right.csv"))
        want = {}
        for it in its:
            t = int(round(it["t"] * 1000)) if "t" in it else it["t_left"]
            j = bisect.bisect_left(tR, t); j = min(range(max(0, j - 1), min(len(tR), j + 1)), key=lambda k: abs(tR[k] - t))
            if abs(tR[j] - t) <= 40:
                want.setdefault(j, []).append(it)
        if not want:
            continue
        for j, g in S.decodifica(video_r(sess)):
            if j > max(want):
                break
            if j in want:
                hr = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)[Y0:Y0 + CH, X0:X0 + CW]
                for it in want[j]:
                    it["img"] = hr
    return [it for it in items if it.get("img") is not None]


def sam3(pred, img):
    pred.set_image(cv2.cvtColor(img, cv2.COLOR_GRAY2BGR))
    pred.model.max_text_batch = 2                                           # come il maestro: picco MPS 7 GB invece di 25
    res = pred(text=PROMPTS)[0]; pred.reset_image()
    out = []
    if res is not None and res.boxes is not None and len(res.boxes):
        md = res.masks.data.cpu().numpy() if res.masks is not None else None
        for k, (b, c, cf) in enumerate(zip(res.boxes.xyxy.tolist(), res.boxes.cls.int().tolist(), res.boxes.conf.tolist())):
            m = cv2.resize(md[k].astype(np.uint8), (512, 288), interpolation=cv2.INTER_AREA) > 0 if md is not None else None
            out.append(dict(c=CLS[c], conf=float(cf), box=[v * 512 / CW for v in b], m=m))
    return out


def copre(dets, cls, lab, conf):
    ms = [d["m"] for d in dets if d["c"] == cls and d["conf"] >= conf and d["m"] is not None]
    if not ms:
        return 0.0
    u = cv2.dilate(np.any(ms, 0).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    return float((u & lab).sum() / max(lab.sum(), 1))


def biou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0])); iy = max(0, min(a[3], b[3]) - max(a[1], b[1])); I = ix * iy
    return I / max((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - I, 1e-6)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max-c", type=int, default=40); ap.add_argument("--device", default="mps")
    ap.add_argument("--imgsz", type=int, default=0, help="0 = come il maestro (ultralytics 640 -> 644); 1008 = risoluzione nativa di SAM 3")
    a = ap.parse_args(); suf = f"_imgsz{a.imgsz}" if a.imgsz else ""
    os.nice(5)
    items = carica_hr(raccogli(a.max_c))
    print("fotogrammi:", len(items), {f: sum(1 for i in items if i["fonte"] == f) for f in sorted({i["fonte"] for i in items})}, flush=True)
    lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    import torch
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.expanduser("~/.asmile_seg_models/sam3.pt"),
                                                device=a.device, verbose=False, save=False, show=False, **({"imgsz": a.imgsz} if a.imgsz else {})))
    righe = []; t0 = time.time()
    for n, it in enumerate(items):
        hr = it["img"]; rid = cv2.resize(cv2.resize(hr, (512, 288), interpolation=cv2.INTER_AREA), (CW, CH), interpolation=cv2.INTER_LINEAR)
        D = {"piena": sam3(pred, hr), "ridotta": sam3(pred, rid)}
        r = dict(fonte=it["fonte"], sess=it["sess"], t=it.get("t", it.get("t_left", 0) / 1000.0), evento=it.get("evento"))
        if it["lin"] is not None:
            v = np.nonzero(it["lin"])[0]; z = z_riga(np.median(v))
            r.update(z_linea=round(z, 2), fascia=fascia(z), px_linea=int(it["lin"].sum()),
                     spessore_px=float(np.median(np.bincount(np.nonzero(it["lin"])[1])[np.bincount(np.nonzero(it["lin"])[1]) > 0])))
            for k in D:
                for cf in (0.45, 0.30):
                    r[f"lin_{k}_{cf}"] = round(copre(D[k], "linea", it["lin"], cf), 3)
        if it["car"] is not None:
            for k in D:
                for cf in (0.45, 0.30):
                    r[f"car_{k}_{cf}"] = round(copre(D[k], "cartello", it["car"], cf), 3)
        if it["fonte"].startswith("C_"):
            cls = "semaforo" if it["fonte"] == "C_semaforo" else "cartello"
            for cf in (0.45, 0.30):
                P = [d for d in D["piena"] if d["c"] == cls and d["conf"] >= cf]; Rr = [d for d in D["ridotta"] if d["c"] == cls and d["conf"] >= cf]
                r[f"ogg_{cf}"] = [dict(alto_px512=round(p["box"][3] - p["box"][1], 1), tenuto=any(biou(p["box"], q["box"]) >= 0.3 for q in Rr)) for p in P]
                r[f"solo_ridotta_{cf}"] = sum(1 for q in Rr if not any(biou(p["box"], q["box"]) >= 0.3 for p in P))
        righe.append(r)
        if n % 20 == 0:
            gc.collect(); torch.mps.empty_cache(); print(n, "/", len(items), round(time.time() - t0), "s", flush=True)
    lk.close()
    os.makedirs(OUT, exist_ok=True); json.dump(righe, open(OUT + f"passo2_righe{suf}.json", "w"), indent=0)
    json.dump(riassumi(righe), open(os.path.join(QUI, f"passo2_sam3{suf}.json"), "w"), indent=1)
    print(json.dumps(riassumi(righe), indent=1))


def riassumi(righe):
    out = dict(n=len(righe))
    for cf in (0.45, 0.30):
        res = {}
        for fonte in ("A_giro1112", "B_set_stop", "tutte"):
            rr = [r for r in righe if "z_linea" in r and (fonte == "tutte" or r["fonte"] == fonte)]
            per = {}
            for fa in ("<5", "5-8", "8-12", ">12", "oltre 8"):
                ff = [r for r in rr if (r["fascia"] in ("8-12", ">12") if fa == "oltre 8" else r["fascia"] == fa)]
                p = [r[f"lin_piena_{cf}"] >= 0.2 for r in ff]; q = [r[f"lin_ridotta_{cf}"] >= 0.2 for r in ff]
                both = sum(1 for x, y in zip(p, q) if x and y)
                per[fa] = dict(fotogrammi=len(ff), eventi=len({(r["sess"], r.get("evento")) for r in ff if r.get("evento") is not None}) or None,
                               presi_piena=sum(p), presi_ridotta=sum(q), presi_entrambe=both,
                               perdita=(round(1 - both / sum(p), 3) if sum(p) else None),
                               spessore_px512_mediano=(round(float(np.median([r["spessore_px"] for r in ff])), 1) if ff else None))
            res[fonte] = per
        car = [r for r in righe if f"car_piena_{cf}" in r]
        p = [r[f"car_piena_{cf}"] >= 0.2 for r in car]; q = [r[f"car_ridotta_{cf}"] >= 0.2 for r in car]
        res["cartello_giro1112"] = dict(fotogrammi=len(car), presi_piena=sum(p), presi_ridotta=sum(q),
                                        perdita=(round(1 - sum(1 for x, y in zip(p, q) if x and y) / sum(p), 3) if sum(p) else None))
        for c in ("C_semaforo", "C_cartello"):
            oo = [o for r in righe if r["fonte"] == c for o in r.get(f"ogg_{cf}", [])]
            res[c] = dict(fotogrammi=sum(1 for r in righe if r["fonte"] == c), oggetti_piena=len(oo), tenuti_ridotta=sum(o["tenuto"] for o in oo),
                          perdita=(round(1 - sum(o["tenuto"] for o in oo) / len(oo), 3) if oo else None),
                          perdita_piccoli_sotto_15px=(round(1 - sum(o["tenuto"] for o in oo if o["alto_px512"] < 15) / max(1, sum(1 for o in oo if o["alto_px512"] < 15)), 3)
                                                      if any(o["alto_px512"] < 15 for o in oo) else None),
                          n_piccoli=sum(1 for o in oo if o["alto_px512"] < 15),
                          solo_ridotta=sum(r.get(f"solo_ridotta_{cf}", 0) for r in righe if r["fonte"] == c))
        out[f"conf_{cf}"] = res
    return out


if __name__ == "__main__":
    main()
