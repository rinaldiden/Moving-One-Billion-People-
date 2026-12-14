#!/usr/bin/env python3
"""stop_giro1112.py — asmile-bordo-snello 14/12. Daniele: «riallenare la segmentazione solo per questi stop mancati in modo da
fare un miglioramento mirato». Comparto 1 (segmentazione) e basta: regole, corridoio, freno non si toccano.

Giro comandato 11/12 (session_20261211_143045, pezzo moto_502_1252). Camera di Asmile = file *_right.h264 (fisicamente sinistra).
TRATTI (uno per avvicinamento a uno stop; lo split si fa per TRATTO, mai per fotogramma), finestre in s della sessione
(confronto_giro_comandato.ora(): 14:41:13 = 1697 s):
  A 1690-1714  14:41:13 stop a terra (risposta di Daniele)
  B 1838-1873  14:44:00 e 14:44:03 cartello (8,7 e 1,8 m), persi
  C 1904-1925  14:44:45 e 14:44:58 linea a terra (1,6 e 2,3 m), persi
  D 1957-1969  14:45:39 cartello visto + linea 1964-66
  E 1990-2005  14:46:10 (Daniele: anche stop)
  F 2097-2109  14:47:57 linea vista, 14:48:03 stop a terra (Daniele)
  G 2118-2134  14:48:18 linea (persa), 14:48:28 «ha perso lo stop a terra 001 e anche il maestro»
Passi:
  estrai     fotogrammi ogni PASSO del video (3,75 Hz): ritaglio 1152x648 del rettificato (hr, come il dataset), 512x288 INTER_AREA
             (img, come il dataset) e l'ingresso VERO di bordo (Ingresso 'rif', per misurare come sul Pi) -> OUT + estratti.json
  etichetta  SAM 3 (maestro, etichetta_sam3 + frase in piu' per la linea di stop, come bordi_extra_0812) sul ritaglio 1152x648,
             lucchetto comune di SAM 3 -> lab_hr, lab, stop.jsonl (indice nel formato del dataset, con 'tratto')
  mano       maschere fatte A MANO (poligoni in MANO, coordinate 1152x648) dove il maestro sbaglia: sostituiscono/aggiungono
             la linea di stop (33) e il cartello (11) sopra l'etichetta del maestro; segnate 'mano': true
  valuta     modelli ONNX (int8 nhwc_rs, uscita classi 288x512) sugli ingressi di bordo: per tratto IoU linea di stop e cartello,
             e per gli 11 casi 'preso' = in almeno 2 fotogrammi della finestra [-3 s, +1 s] la rete colora >= 30% dei pixel stop
             dell'etichetta (>= 150 px per la linea, >= 30 per il cartello), come s4m_stop_frac del confronto. Falsi: pixel stop della rete fuori dall'etichetta.
Uso: ~/.asmile_depth_venv/bin/python stop_giro1112.py estrai|etichetta|mano|valuta [onnx...]
"""
import csv, fcntl, gc, json, os, subprocess, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
MP = os.path.join(ASM, "training", "segmentation", "modello_pi")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/stop1112")
SD = os.path.join(ASM, "asmile-loggers", "asmile-001", "session_20261211_143045")
PEZZO = "moto_502_1252"
SESS = "session_20261211_143045"
TRATTI = {"A": (1690, 1714), "B": (1838, 1873), "C": (1904, 1925), "D": (1957, 1969), "E": (1990, 2005), "F": (2097, 2109),
          "G": (2118, 2134)}
# gli 11 casi: (ora, t s, tratto, cosa)
CASI = [("14:41:13", 1697, "A", "stop a terra (Daniele)"), ("14:44:00", 1864, "B", "cartello 8,7 m"), ("14:44:03", 1867, "B", "cartello 1,8 m"),
        ("14:44:45", 1909, "C", "linea 1,6 m"), ("14:44:58", 1922, "C", "linea 2,3 m"), ("14:45:39", 1963, "D", "cartello (visto)"),
        ("14:46:10", 1994, "E", "stop (Daniele)"), ("14:47:57", 2101, "F", "linea (vista)"), ("14:48:03", 2107, "F", "stop a terra (Daniele)"),
        ("14:48:18", 2122, "G", "linea 2,3 m"), ("14:48:28", 2132, "G", "stop a terra, perso anche dal maestro")]
PASSO = 4
# tratti dove la "freccia" che ha fatto togliere la linea a SAM 3 NON c'e' (guardato a occhio: linea consumata, nessuna freccia dipinta);
# in B la freccia di svolta c'e' davvero (f3960): li' la regola di SAM 3 resta
RIPRISTINA_FRECCIA = {"A"}
STOP_L, STOP_C = 33, 11


def tratto(t):
    for k, (a, b) in TRATTI.items():
        if a <= t <= b:
            return k
    return None


def estrai():
    sys.path[:0] = [os.path.join(ASM, "logger", "depth"), os.path.join(ASM, "pi", "autonomous")]
    from stereo_common import Calib
    from asmile.ingresso import Ingresso, CROP
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = cal.rectify()
    ing = Ingresso(R); cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    tR = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(SD, f"{PEZZO}_frames_right.csv")))]
    voglio = {}
    for i, t in enumerate(tR):
        k = tratto(t / 1000.0)
        if k and i % PASSO == 0:
            voglio[i] = k
    pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-i", os.path.join(SD, f"{PEZZO}_right.h264"),
                           "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    righe = []; last = max(voglio)
    for i in range(last + 1):
        b = pr.stdout.read(1024000)
        if len(b) < 1024000:
            break
        if i not in voglio:
            continue
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        crop = rect[y0:y0 + ch, x0:x0 + cw]
        rel = os.path.join("asmile-001", SESS, f"f{i:06d}.png")
        for sub, im in (("img", cv2.resize(crop, (512, 288), interpolation=cv2.INTER_AREA)), ("hr", crop), ("bordo", ing(g, "rif"))):
            p = os.path.join(OUT, sub, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
            cv2.imwrite(p if sub != "hr" else p[:-4] + ".jpg", im, [] if sub != "hr" else [cv2.IMWRITE_JPEG_QUALITY, 95])
        righe.append(dict(file=os.path.join("img", rel), unita="asmile-001", sessione=SESS, frame=i, t=round(tR[i] / 1000.0, 3),
                          tratto=voglio[i], _root=OUT, sorgente="grezzo h264 giro comandato 11/12"))
    pr.kill()
    json.dump(righe, open(os.path.join(OUT, "estratti.json"), "w"), indent=0)
    print(len(righe), "fotogrammi;", {k: sum(r["tratto"] == k for r in righe) for k in TRATTI})


def etichetta(device="mps"):
    sys.path.insert(0, MP)
    import etichetta_sam3 as E
    E.PROMPTS.append("white stop line painted across the road"); E.P2ID.append(E.ID["stop line"])
    righe = json.load(open(os.path.join(OUT, "estratti.json")))
    fatti = {}
    pj = os.path.join(OUT, "stop_sam3.jsonl")
    if os.path.exists(pj):
        for l in open(pj):
            r = json.loads(l); fatti[r["file"]] = r
    lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3 (coda_maestro/.lock)...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    import torch
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(E.MODELS, "sam3.pt"),
                                                device=device, verbose=False, save=False, show=False))
    fo = open(pj, "a"); t0 = time.time(); n = 0
    for r in righe:
        if r["file"] in fatti and os.path.exists(os.path.join(OUT, "stop_maschere", r["file"].split(os.sep, 1)[1][:-4] + ".npz")):
            continue
        rel = r["file"].split(os.sep, 1)[1]
        img = cv2.imread(os.path.join(OUT, "hr", rel)[:-4] + ".jpg", 0)
        dets = E.etichetta(pred, img)
        lab, dubbi = E.dipingi(dets, *img.shape, img=img, orizzonte=E.ORIZZ["asmile-001"] * img.shape[0])
        ph = os.path.join(OUT, "lab_hr_sam3", rel); os.makedirs(os.path.dirname(ph), exist_ok=True); cv2.imwrite(ph, lab)
        st = [d for d in dets if d["id"] in (STOP_L, STOP_C) and d["conf"] >= 0.45]     # maschere stop GREZZE (anche quelle tolte dalle regole)
        pm = os.path.join(OUT, "stop_maschere", rel[:-4] + ".npz"); os.makedirs(os.path.dirname(pm), exist_ok=True)
        np.savez_compressed(pm, m=np.packbits(np.stack([d["mask"] for d in st]) if st else np.zeros((0, *img.shape), bool), axis=-1),
                            id=np.array([d["id"] for d in st], np.int16), conf=np.array([d["conf"] for d in st], np.float32),
                            tolta=np.array([d.get("tolta", "") for d in st]), forma=np.array([bool(E.forma_stop(d["mask"])) for d in st]))
        r.update(lab_hr_sam3=ph, dubbi=dubbi, det=[dict(id=d["id"], conf=round(d["conf"], 3), box=d["box"], sicuro=bool(d["sicuro"]),
                                                       tolta=d.get("tolta", "")) for d in dets if d["id"] in (STOP_L, STOP_C, 32)])
        fo.write(json.dumps(r) + "\n"); fo.flush(); n += 1
        if n % 25 == 0:
            gc.collect(); torch.mps.empty_cache()
            print(n, "in", round(time.time() - t0), "s", flush=True)
    fo.close(); ult = {}
    for l in open(pj):
        r = json.loads(l); ult[r["file"]] = r
    open(pj, "w").write("".join(json.dumps(r) + "\n" for r in sorted(ult.values(), key=lambda r: r["frame"])))
    print("FATTO", n, "in", round(time.time() - t0), "s", flush=True)


def mano():
    """etichetta finale = SAM 3 + correzioni a mano (MANO: file -> lista di (classe, poligono 1152x648, 'aggiungi'|'togli'))."""
    M = json.load(open(os.path.join(QUI, "stop_giro1112_mano.json"))) if os.path.exists(os.path.join(QUI, "stop_giro1112_mano.json")) else {}
    SUF = "_nc" if os.environ.get("STOP_SENZA_CONSUMATE") else ""          # variante senza le linee consumate rimesse
    fo = open(os.path.join(OUT, f"stop{SUF}.jsonl"), "w"); nm = 0
    ult = {}
    for l in open(os.path.join(OUT, "stop_sam3.jsonl")):
        r = json.loads(l); ult[r["file"]] = r
    for r in sorted(ult.values(), key=lambda r: r["frame"]):
        rel = r["file"].split(os.sep, 1)[1]
        lab = cv2.imread(r["lab_hr_sam3"], 0)
        # 1) linee di stop VISTE da SAM 3 (conf >= 0,6, forma trasversale) ma tolte dalle regole di pittura perche' la vernice e'
        #    consumata ('non abbastanza chiara') o perche' SAM 3 ci vede sopra anche una 'freccia': su questo giro i tratti sono
        #    TUTTI avvicinamenti a uno stop confermato da Daniele o dal maestro, quindi le rimetto come linea di stop (guardate a occhio)
        if not os.path.exists(os.path.join(OUT, "stop_maschere", rel[:-4] + ".npz")):
            continue
        z = np.load(os.path.join(OUT, "stop_maschere", rel[:-4] + ".npz"))
        mk = np.unpackbits(z["m"], axis=-1)[..., :lab.shape[1]].astype(bool) if len(z["id"]) else []
        rip = 0
        for k in range(len(z["id"])):
            if os.environ.get("STOP_SENZA_CONSUMATE"):
                break
            if int(z["id"][k]) == STOP_L and float(z["conf"][k]) >= 0.6 and bool(z["forma"][k]) and (str(z["tolta"][k]).startswith("non abbastanza") or (str(z["tolta"][k]).startswith("freccia") and r["tratto"] in RIPRISTINA_FRECCIA)):
                ok = mk[k] & np.isin(lab, [43, 44, 45, 52, 54, 32, 40, 255])
                lab[ok] = STOP_L; rip += int(ok.sum() > 0)
        r["stop_ripristinati"] = rip
        corr = [c for c in M.get("regole", []) if c["tratto"] == r["tratto"] and c["t0"] <= r["t"] <= c["t1"]] + M.get(f"f{r['frame']:06d}", [])
        for c in corr:
            poly = np.array(c["poli"], np.int32)
            m = np.zeros_like(lab); cv2.fillPoly(m, [poly], 1); m = m > 0
            if c.get("modo") == "ricolora":                     # es. lettere STOP prese per 'freccia' (40) -> linea di stop (33)
                lab[m & (lab == c["da"])] = c["classe"]
            elif c.get("modo", "aggiungi") == "togli":            # il maestro mette stop dove non c'e': torna strada
                lab[m & np.isin(lab, [c["classe"]])] = c.get("in", 43)
            else:
                lab[m] = c["classe"]
        r["mano"] = bool(corr); nm += bool(corr)
        ph = os.path.join(OUT, "lab_hr" + SUF, rel); os.makedirs(os.path.dirname(ph), exist_ok=True); cv2.imwrite(ph, lab)
        l5 = cv2.resize(lab, (512, 288), interpolation=cv2.INTER_NEAREST)
        p5 = os.path.join(OUT, "lab" + SUF, rel); os.makedirs(os.path.dirname(p5), exist_ok=True); cv2.imwrite(p5, l5)
        cnt = np.bincount(l5.ravel(), minlength=256)
        r.update(lab_hr=ph, pixel={str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]})
        fo.write(json.dumps(r) + "\n")
    print("stop.jsonl scritto;", nm, "fotogrammi corretti a mano")


def predici(onnx, files):
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    s = ort.InferenceSession(onnx, so, providers=["CPUExecutionProvider"]); nin = s.get_inputs()[0].name
    out = {}
    for f in files:
        x = cv2.imread(f, 0).astype(np.float32)[None, None]
        y = s.run(None, {nin: x})[0]
        y = np.asarray(y).reshape(288, 512) if y.size == 288 * 512 else np.asarray(y)[0].argmax(0)
        out[f] = y.astype(np.uint8)
    return out


def valuta(onnxs, solo=None, out_json=None):
    R = [json.loads(l) for l in open(os.path.join(OUT, "stop.jsonl"))]
    if solo:
        R = [r for r in R if r["tratto"] in solo]
    res = {}
    for o in onnxs:
        nome = os.path.basename(o)
        P = predici(o, [os.path.join(OUT, "bordo", r["file"].split(os.sep, 1)[1]) for r in R])
        per = {}; fr = []
        for r in R:
            lab = cv2.imread(os.path.join(OUT, "lab", r["file"].split(os.sep, 1)[1]), 0)
            y = P[os.path.join(OUT, "bordo", r["file"].split(os.sep, 1)[1])]
            v = lab != 255
            d = per.setdefault(r["tratto"], {c: [0, 0, 0] for c in (STOP_L, STOP_C)})   # inter, union, gt
            rec = {}
            for c in (STOP_L, STOP_C):
                g = (lab == c); p = (y == c) & v
                d[c][0] += int((g & p).sum()); d[c][1] += int((g | p).sum()); d[c][2] += int(g.sum())
                rec[c] = (int(g.sum()), int((g & p).sum()), int((p & ~g).sum()))
            fr.append(dict(t=r["t"], tratto=r["tratto"], rec=rec))
        tot = {c: [sum(per[k][c][i] for k in per) for i in range(3)] for c in (STOP_L, STOP_C)}
        casi = []
        for ora_, t, k, cosa in CASI:
            if solo and k not in solo:
                continue
            win = [f for f in fr if t - 3 <= f["t"] <= t + 1]
            pres = 0; gt_any = 0
            for f in win:
                for c in (STOP_L, STOP_C):
                    g, i_, _ = f["rec"][c]
                    if g >= (150 if c == STOP_L else 30):
                        gt_any += 1
                        if i_ >= 0.3 * g:
                            pres += 1; break
            casi.append(dict(ora=ora_, tratto=k, cosa=cosa, fotogrammi=len(win), con_stop_in_etichetta=gt_any, presi=pres, preso=pres >= 2))
        fp = {c: sum(f["rec"][c][2] for f in fr) for c in (STOP_L, STOP_C)}
        res[nome] = dict(iou_linea=round(tot[STOP_L][0] / max(tot[STOP_L][1], 1), 3), iou_cartello=round(tot[STOP_C][0] / max(tot[STOP_C][1], 1), 3),
                         per_tratto={k: {"linea": round(per[k][STOP_L][0] / max(per[k][STOP_L][1], 1), 3),
                                         "cartello": round(per[k][STOP_C][0] / max(per[k][STOP_C][1], 1), 3)} for k in sorted(per)},
                         falsi_px=fp, casi=casi, presi=sum(c["preso"] for c in casi), n_casi=len(casi))
        print(nome, "linea", res[nome]["iou_linea"], "cartello", res[nome]["iou_cartello"], "presi", res[nome]["presi"], "/", len(casi),
              "falsi px", fp, flush=True)
        for c in casi:
            print("   ", c["ora"], c["tratto"], c["cosa"], "presi", c["presi"], "/", c["fotogrammi"], "(etichetta con stop", c["con_stop_in_etichetta"], ")")
    if out_json:
        json.dump(res, open(out_json, "w"), indent=1)
    return res


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "estrai":
        estrai()
    elif cmd == "etichetta":
        etichetta()
    elif cmd == "mano":
        mano()
    elif cmd == "valuta":
        args = sys.argv[2:]
        solo = None; oj = None
        if args and args[0].startswith("--solo="):
            solo = set(args.pop(0).split("=", 1)[1])
        if args and args[0].startswith("--out="):
            oj = args.pop(0).split("=", 1)[1]
        valuta(args, solo, oj)
