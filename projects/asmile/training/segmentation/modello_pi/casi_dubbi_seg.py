#!/usr/bin/env python3
"""casi_dubbi_seg.py — CASI DUBBI delle etichette SAM 3 del modello Pi, nella coda di Daniele (pagina http://localhost:8766).

Legge sam3_index.jsonl (dubbi registrati da etichetta_sam3.py: linea di stop incerta / non trasversale / sopra una freccia,
vetro incerto, cordolo o gradino, conflitti fra classi di macro diverse), sceglie al massimo --max casi (default 15), i piu'
utili: prima la linea di stop (Daniele 25/11: "dalla segmentazione lo devi vedere"), poi vetro e cordolo, poi conflitti;
al massimo 2 per sessione e tipo, fotogrammi lontani fra loro. Solo #001 (il modello si valida su #001).
NON rifa' domande gia' nel registro: frecce = mai stop, vetrate = distanza dalla cornice, insegne, archi, lampioni,
porta dell'auto sono gia' decisi (decisioni_daniele.jsonl) e applicati in etichetta_sam3.py.
Per ogni caso: spezzone di video +-3 s (camera sinistra fisica rettificata, riquadro giallo sul punto dubbio) e un
fotogramma con le etichette colorate, nel formato della coda (queue/<id>.json, status "open").
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/casi_dubbi_seg.py [--max 15] [--prova]
"""
import argparse, csv, datetime, hashlib, json, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
from stereo_common import Calib  # noqa: E402

D = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
Q = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "queue")
CLIPD = os.path.join(ASM, "asmile-loggers", "_clip_casi_seg_pi")
FRD = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "frames")
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
IT = {v["id"]: v["it"] for v in CL}
MAN = {(r["sessione"], int(r["frame"])): r for r in csv.DictReader(open(os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv")))}
INV = {r["sessione"]: r for r in csv.DictReader(open(os.path.join(HERE, "..", "dataset_corridoio", "inventario_sessioni.csv")))}
PRIO = {"stop_incerto": 0, "stop_forma": 1, "stop_su_freccia": 2, "vetro_incerto": 3, "cordolo_o_gradino": 4, "cordolo_incerto": 5, "conflitto": 6}

DOMANDE = {
    "stop_incerto": ("SAM 3 vede una LINEA DI STOP a terra ma non e' sicuro (conf {conf}). Nel riquadro giallo c'e' davvero la linea di stop, nel nostro verso di marcia?",
                     ["si', linea di stop nel nostro verso", "linea di stop ma nell'altro verso (contromano)", "no: e' un'altra striscia (strisce pedonali, linea di corsia)",
                      "no: macchia, ombra o giunto del porfido", "non so"]),
    "stop_forma": ("SAM 3 ha detto 'linea di stop' (conf {conf}) ma la forma non e' una banda dritta di traverso: l'ho messa come segnaletica generica. Giusto?",
                   ["giusto: non e' uno stop", "sbagliato: e' una linea di stop (vista storta/in curva)", "e' la scritta STOP a terra", "non so"]),
    "stop_su_freccia": ("SAM 3 vedeva una linea di stop sopra una FRECCIA a terra; ho tenuto la freccia (tua regola: le frecce non sono stop). Nel riquadro c'e' anche una linea di stop vera?",
                        ["no, solo la freccia", "si', c'e' anche la linea di stop", "non so"]),
    "vetro_incerto": ("SAM 3 non e' sicuro (conf {conf}) che nel riquadro ci sia {cls}. E' vetro (vetrina, porta a vetri, facciata a vetri)?",
                      ["si', vetro", "no: muro o porta piena", "no: finestra con inferriata / griglia", "e' il vetro di un'auto", "non so"]),
    "cordolo_o_gradino": ("SAM 3 chiama lo stesso bordo sia 'cordolo' sia 'gradino' (conf {conf}). Per la bici cos'e'?",
                          ["cordolo basso (si sale piano)", "gradino (non si passa)", "bordo del marciapiede alto", "niente, e' piano", "non so"]),
    "cordolo_incerto": ("SAM 3 vede un CORDOLO incerto (conf {conf}) nel riquadro. C'e' un cordolo?",
                        ["si', cordolo", "no: e' una striscia o un giunto a terra", "no: e' un gradino", "non so"]),
    "conflitto": ("Nello stesso punto SAM 3 vede due cose diverse: {cls}. Quale e' giusta?",
                  None),
}


REG = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")


def gia_decisi():
    """(sessione, fotogramma) dove Daniele ha GIA' detto che c'e' (o non c'e') una linea di stop: niente domanda la' (+-90 fotogrammi)."""
    import re
    out = []
    for l in open(REG):
        r = json.loads(l); t = (str(r.get("motivo")) + " " + str(r.get("nota"))).lower()
        if "stop" not in t and "frecc" not in t:
            continue
        for m in re.finditer(r"(?:fotogramma |f)(\d{3,5})", str(r.get("domanda")) + " " + str(r.get("nota"))):
            out.append((r.get("sessione"), int(m.group(1))))
    return out


def scegli(idx, nmax):
    noti = gia_decisi()
    cand = []
    for r in idx:
        if r["unita"] != "asmile-001":
            continue
        for d in r["dubbi"]:
            if d["tipo"].startswith("stop") and any(se == r["sessione"] and abs(f - r["frame"]) <= 90 for se, f in noti):
                continue
            c = d["conf"] if not isinstance(d["conf"], list) else min(d["conf"])
            cand.append((PRIO.get(d["tipo"], 9), abs(c - 0.55), r, d))
    cand.sort(key=lambda x: (x[0], x[1]))
    out, per = [], {}
    tipi_max = {"stop_incerto": 5, "stop_forma": 2, "stop_su_freccia": 2, "vetro_incerto": 3, "cordolo_o_gradino": 2, "cordolo_incerto": 2, "conflitto": 3}
    nt = {}
    for p, _, r, d in cand:
        k = (r["sessione"], d["tipo"])
        if per.get(k, 0) >= 2 or nt.get(d["tipo"], 0) >= tipi_max.get(d["tipo"], 2):
            continue
        if any(o[0]["sessione"] == r["sessione"] and abs(o[0]["frame"] - r["frame"]) < 60 for o in out):
            continue
        out.append((r, d)); per[k] = per.get(k, 0) + 1; nt[d["tipo"]] = nt.get(d["tipo"], 0) + 1
        if len(out) >= nmax:
            break
    return out


def clip(r, d, cal, path_clip, path_jpg):
    m = MAN[(r["sessione"], r["frame"])]
    x0, y0, cw, ch = [int(v) for v in m["crop"].split(",")]
    inv = INV[r["sessione"]]; video = os.path.join(ASM, inv["video"])
    b = d["box"]; bx = (b[0] + x0, b[1] + y0, b[2] + x0, b[3] + y0)
    f0 = max(0, r["frame"] - 45); f1 = r["frame"] + 45
    R = cal.rectify()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    os.makedirs(os.path.dirname(path_clip), exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "960x600", "-framerate", "15", "-i", "-",
                           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", path_clip], stdin=subprocess.PIPE)
    i = 0
    while i <= f1:
        buf = p.stdout.read(1280 * 800)
        if len(buf) < 1280 * 800:
            break
        if i >= f0:
            g = cv2.remap(np.frombuffer(buf, np.uint8).reshape(800, 1280), R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            im = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
            cv2.rectangle(im, bx[:2], bx[2:], (0, 255, 255), 3 if i == r["frame"] else 2)
            cv2.putText(im, f"fotogramma {i}" + ("  <== QUI" if i == r["frame"] else ""), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
            ff.stdin.write(cv2.resize(im, (960, 600)).tobytes())
        i += 1
    p.kill(); ff.stdin.close(); ff.wait()
    # fotogramma con etichette colorate (ritaglio del dataset)
    img = cv2.cvtColor(cv2.imread(os.path.join(D, "hr", r["file"].split(os.sep, 1)[1][:-4] + ".jpg"), 0), cv2.COLOR_GRAY2BGR)
    lab = cv2.imread(os.path.join(D, "lab", r["file"].split(os.sep, 1)[1]), 0)
    lab = cv2.resize(lab, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
    rng = np.random.default_rng(5); pal = rng.integers(40, 255, (256, 3)).astype(np.uint8); pal[255] = 0
    ov = cv2.addWeighted(img, 0.55, pal[lab], 0.45, 0); ov[lab == 255] = img[lab == 255]
    cv2.rectangle(ov, tuple(b[:2]), tuple(b[2:]), (0, 255, 255), 3)
    os.makedirs(os.path.dirname(path_jpg), exist_ok=True)
    cv2.imwrite(path_jpg, np.hstack([img, ov]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--max", type=int, default=15); ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    idx = [json.loads(l) for l in open(os.path.join(D, "sam3_index.jsonl"))]
    # gia' chiesti (stessa sessione+fotogramma+tipo) -> mai due volte
    gia = set()
    for f in os.listdir(Q):
        try:
            c = json.load(open(os.path.join(Q, f)))
            if c.get("stage") == "segmentazione_pi":
                gia.add((c["session"], int(c["frame_ref_n"]), c["contesto"]["tipo"]))
        except Exception:
            pass
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json"))
    scelti = [(r, d) for r, d in scegli(idx, a.max) if (r["sessione"], r["frame"], d["tipo"]) not in gia]
    for r, d in scelti:
        cid = hashlib.sha1(f"segpi|{r['sessione']}|{r['frame']}|{d['tipo']}".encode()).hexdigest()[:12]
        conf = d["conf"] if not isinstance(d["conf"], list) else "/".join(str(c) for c in d["conf"])
        cls = " / ".join(IT[c] for c in d["classi"]) if d.get("classi") else IT.get(d.get("id"), "")
        q, opts = DOMANDE[d["tipo"]]
        q = q.format(conf=conf, cls=cls)
        if opts is None:
            opts = [f"{IT[c]}" for c in d["classi"]] + ["entrambe sbagliate", "non so"]
        clip_rel = os.path.relpath(os.path.join(CLIPD, r["sessione"], f"{cid}.mp4"), ASM)
        jpg_rel = os.path.relpath(os.path.join(FRD, f"{cid}.jpg"), ASM)
        if a.prova:
            print(r["sessione"], r["frame"], d["tipo"], q); continue
        clip(r, d, cal, os.path.join(ASM, clip_rel), os.path.join(ASM, jpg_rel))
        caso = dict(id=cid, session=r["sessione"], frame_range=[str(max(0, r["frame"] - 45)), str(r["frame"] + 45)], stage="segmentazione_pi",
                    created=datetime.date.today().isoformat(),
                    scene_summary=dict(classes=sorted({IT[x["id"]] for x in r["det"] if x["sicuro"]}), sam3_conf=conf),
                    frame_ref=jpg_rel, frame_ref_n=r["frame"],
                    candidate_interpretations=[dict(reading=f"SAM 3: {d['tipo']} {cls}".strip(), confidence=float(d["conf"] if not isinstance(d["conf"], list) else max(d["conf"])))],
                    question=f"Giro #001, {r['sessione']} fotogramma {r['frame']}: " + q, options=opts, is_general=False, status="open",
                    contesto=dict(unita="asmile-001", tipo=d["tipo"], box_ritaglio=d["box"], file=r["file"], clip=clip_rel,
                                  video=INV[r["sessione"]]["video"], uso="etichette del modello Pi (maestro, 01/12)",
                                  nota="a sinistra il ritaglio, a destra le etichette SAM 3 colorate; riquadro giallo = punto dubbio"))
        json.dump(caso, open(os.path.join(Q, cid + ".json"), "w"), indent=1, ensure_ascii=False)
        print("caso", cid, r["sessione"], r["frame"], d["tipo"])
    print(len(scelti), "casi")


if __name__ == "__main__":
    main()
