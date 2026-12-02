#!/usr/bin/env python3
"""banca_reale.py — la BANCA DEL REALE per il mondo virtuale di #001 (Daniele 02/12: camere simulate che valgano Unity/Godot).

Il ray casting numpy di camera_001.py ha la geometria esatta della camera calibrata; quello che gli mancava e' l'ASPETTO.
Qui si prende l'aspetto dai NOSTRI video (camere grigie OV9281, stessa ottica): niente modelli 3D generici.
Solo sessioni di ALLENAMENTO (split.json: prova e val escluse, cosi' il test fisso resta pulito). Dal dataset corridoio
(hr/ = ritaglio nativo 1152x648, lab/ = etichette SAM 3 512x288 corrette con le regole di Daniele):
  oggetti/  ritagli di oggetti INTERI (non toccano i bordi) delle classi "cose": grigio + maschera + classe   (#001 e logger02)
  suolo/    tessere viste DALL'ALTO (1 cm/px, 1,2x2 m, prese fra 3 e 9 m) di strada e marciapiede, riproiettate col piano strada (solo #001)
  pareti/   pezzi di muri ed edifici; sfondo/ alberi, prato; cielo/  (finestre interamente di quella classe)
  ego/      il pezzo di bici che entra a destra (maschera_ego) preso dai fotogrammi veri: nel sintetico resta 255 come nel reale
Uscita: ~/.asmile_seg_models/pi/banca_reale/{oggetti,suolo,pareti,sfondo,cielo,ego}/*.png + indice.json
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/banca_reale.py
"""
import csv, json, math, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
D = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
MOD = os.path.join(ASM, "training", "segmentation", "modello_pi")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/banca_reale")
CL = json.load(open(os.path.join(MOD, "classi_pi.json")))["classi"]
ID = {v["chiave"]: v["id"] for v in CL}
OGGETTI = [v["id"] for v in CL if v["chiave"].startswith("cose:") and v["chiave"] not in
           ("cose:road marking", "cose:stop line", "cose:arrow road marking", "cose:pothole", "cose:shop window",
            "cose:glass storefront", "cose:glass door", "cose:door", "cose:arch", "cose:railing", "cose:fence", "cose:street lamp")]
SUOLO = {"strada": ID["sfondo:strada"], "marciapiede": ID["sfondo:marciapiede"]}
PARETI = {"muri": ID["sfondo:muri"], "edifici": ID["sfondo:edifici"]}
SFONDO = {"alberi": ID["sfondo:alberi"], "prato": ID["sfondo:prato"]}
H_CAM, PITCH = 0.828, math.radians(7.4)
CONF_OGG = 0.75
MAX_PER = dict(oggetti=120, suolo=250, pareti=250, sfondo=150, cielo=120, ego=60)


def calib():
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    R = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")).rectify()
    return R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2])


def mappa_suolo(f, cx, cy, x0c, y0c, X=(-1.2, 1.2), Z=(3.0, 9.0), px_m=100):
    """mappe remap: tessera vista dall'alto (righe = Z da lontano a vicino, colonne = X) -> pixel del ritaglio hr."""
    xs = np.arange(X[0], X[1], 1 / px_m); zs = np.arange(Z[1], Z[0], -1 / px_m)
    XX, ZZ = np.meshgrid(xs, zs)
    cyc = -H_CAM * math.cos(PITCH) + ZZ * math.sin(PITCH); czc = H_CAM * math.sin(PITCH) + ZZ * math.cos(PITCH)   # camera in giu
    u = cx + f * XX / czc - x0c; v = cy - f * cyc / czc - y0c
    return u.astype(np.float32), v.astype(np.float32)


def finestre(lab_hr, ids, lato, passo):
    """finestre lato x lato interamente di una delle classi ids."""
    m = np.isin(lab_hr, ids).astype(np.uint8)
    ii = cv2.integral(m)
    out = []
    for y in range(0, lab_hr.shape[0] - lato, passo):
        for x in range(0, lab_hr.shape[1] - lato, passo):
            if ii[y + lato, x + lato] - ii[y, x + lato] - ii[y + lato, x] + ii[y, x] == lato * lato:
                out.append((x, y))
    return out


def main():
    rng = np.random.default_rng(11)
    sp = json.load(open(os.path.join(MOD, "split.json"))); escluse = set(sp["prova"]) | set(sp["val"])
    man = {r["file"]: r for r in csv.DictReader(open(os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "manifest.csv")))}
    righe = [json.loads(l) for l in open(os.path.join(D, "sam3_index.jsonl"))]
    righe = [r for r in righe if r["sessione"] not in escluse and r["file"] in man]
    rng.shuffle(righe)
    for k in MAX_PER:
        os.makedirs(os.path.join(OUT, k), exist_ok=True)
    f, cx, cy = calib()
    ego = np.load(os.path.expanduser("~/.asmile_seg_models/pi/maschera_ego_256x144.npy"))
    ego512 = cv2.resize(ego.astype(np.uint8), (512, 288), interpolation=cv2.INTER_NEAREST) > 0
    indice = {k: [] for k in MAX_PER}; per_classe = {}
    for r in righe:
        if all(len(indice[k]) >= MAX_PER[k] for k in MAX_PER if k != "oggetti") and len(indice["oggetti"]) >= 1500:
            break
        lp = os.path.join(D, "lab", r["file"].split(os.sep, 1)[1]); hp = os.path.join(D, r["file"].replace("img" + os.sep, "hr" + os.sep, 1)[:-4] + ".jpg")
        if not (os.path.exists(lp) and os.path.exists(hp)):
            continue
        lab = cv2.imread(lp, 0); hr = cv2.imread(hp, 0)
        lab_hr = cv2.resize(lab, (hr.shape[1], hr.shape[0]), interpolation=cv2.INTER_NEAREST)
        base = os.path.basename(r["file"])[:-4] + "_" + r["sessione"][-15:]
        # oggetti interi (tutte le unita': stessa camera grigia): SOLO rilevamenti SAM 3 sicuri (conf >= CONF_OGG), oggetto intero
        # dentro il riquadro (non tocca i bordi del ritaglio), maschera = la sua classe dentro il riquadro (02/12: con le maschere
        # qualsiasi uscivano "sedie a rotelle" e "animali" che non lo erano)
        for det in r.get("det", []):
            cid = det["id"]
            if cid not in OGGETTI or not det.get("sicuro") or det.get("ego") or det["conf"] < CONF_OGG or "tolta" in det:
                continue
            if per_classe.get(cid, 0) >= MAX_PER["oggetti"]:
                continue
            x0b, y0b, x1b, y1b = [int(v) for v in det["box"]]
            if x0b <= 2 or y0b <= 2 or x1b >= hr.shape[1] - 3 or y1b >= hr.shape[0] - 3:
                continue
            w, h = x1b - x0b, y1b - y0b
            if w < 24 or h < 60:
                continue
            m = (lab_hr[y0b:y1b, x0b:x1b] == cid).astype(np.uint8)
            n, cc, st, _ = cv2.connectedComponentsWithStats(m)
            if n < 2:
                continue
            j = 1 + int(np.argmax(st[1:, 4]))
            if st[j, 4] < 0.3 * w * h:
                continue
            k = len(indice["oggetti"]); nome = f"o{k:05d}"
            cv2.imwrite(os.path.join(OUT, "oggetti", nome + "_g.png"), hr[y0b:y1b, x0b:x1b])
            cv2.imwrite(os.path.join(OUT, "oggetti", nome + "_m.png"), (cc == j).astype(np.uint8) * 255)
            indice["oggetti"].append(dict(nome=nome, classe=cid, chiave=CL[cid]["chiave"], w_px=int(w), h_px=int(h), conf=det["conf"],
                                          unita=r["unita"], da=r["file"]))
            per_classe[cid] = per_classe.get(cid, 0) + 1
        if r["unita"] != "asmile-001":
            continue
        # suolo dall'alto (geometria di #001)
        x0c, y0c = [int(v) for v in man[r["file"]]["crop"].split(",")[:2]]
        if len(indice["suolo"]) < MAX_PER["suolo"]:
            mu, mv = mappa_suolo(f, cx, cy, x0c, y0c)
            tg = cv2.remap(hr, mu, mv, cv2.INTER_LINEAR, borderValue=0)
            tl = cv2.remap(lab_hr, mu, mv, cv2.INTER_NEAREST, borderValue=255)
            for nome_s, cid in SUOLO.items():
                # finestre 1,2 x 2 m (120 x 200 px) quasi tutte di quella classe, al massimo 2 per fotogramma
                presi = 0
                m = ((tl == cid) & (tg > 0)).astype(np.uint8); ii = cv2.integral(m)
                for wy in range(0, tg.shape[0] - 200, 100):
                    for wx in range(0, tg.shape[1] - 120, 60):
                        a_ = ii[wy + 200, wx + 120] - ii[wy, wx + 120] - ii[wy + 200, wx] + ii[wy, wx]
                        dentro = (tg[wy:wy + 200, wx:wx + 120] > 0).all()
                        if presi >= 2 or not dentro or a_ < 0.9 * 120 * 200 or len(indice["suolo"]) >= MAX_PER["suolo"]:
                            continue
                        pz, pl = tg[wy:wy + 200, wx:wx + 120], tl[wy:wy + 200, wx:wx + 120]
                        buchi = (pl != cid).astype(np.uint8)
                        pz = cv2.inpaint(pz, cv2.dilate(buchi, np.ones((5, 5), np.uint8)), 7, cv2.INPAINT_TELEA) if buchi.any() else pz
                        k = len(indice["suolo"]); nome = f"s{k:05d}"
                        cv2.imwrite(os.path.join(OUT, "suolo", nome + ".png"), pz)
                        indice["suolo"].append(dict(nome=nome, classe=cid, tipo=nome_s, px_m=100, z_m=round(3.0 + (tg.shape[0] - wy - 200) / 100, 1), da=r["file"]))
                        presi += 1
        for gruppo, ids, lato in (("pareti", PARETI, 160), ("sfondo", SFONDO, 96), ("cielo", {"cielo": ID["sfondo:cielo"]}, 64)):
            if len(indice[gruppo]) >= MAX_PER[gruppo]:
                continue
            for nome_s, cid in ids.items():
                fw = finestre(lab_hr, [cid], lato, lato // 2)
                if fw:
                    x, y = fw[rng.integers(len(fw))]
                    k = len(indice[gruppo]); nome = f"{gruppo[0]}{k:05d}"
                    cv2.imwrite(os.path.join(OUT, gruppo, nome + ".png"), cv2.resize(hr[y:y + lato, x:x + lato], (160, 160)))
                    indice[gruppo].append(dict(nome=nome, classe=cid, tipo=nome_s, da=r["file"]))
        if len(indice["ego"]) < MAX_PER["ego"]:
            img = cv2.imread(os.path.join(D, r["file"]), 0)
            if img is not None and float((lab[ego512] == 255).mean()) > 0.6:
                k = len(indice["ego"]); nome = f"e{k:05d}"
                cv2.imwrite(os.path.join(OUT, "ego", nome + ".png"), img)
                indice["ego"].append(dict(nome=nome, da=r["file"]))
    np.save(os.path.join(OUT, "ego", "maschera_512x288.npy"), ego512)
    json.dump(indice, open(os.path.join(OUT, "indice.json"), "w"), indent=0)
    print({k: len(v) for k, v in indice.items()})
    print("oggetti per classe:", {CL[c]["chiave"]: n for c, n in sorted(per_classe.items(), key=lambda x: -x[1])})


if __name__ == "__main__":
    main()
