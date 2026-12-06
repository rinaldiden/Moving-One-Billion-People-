#!/usr/bin/env python3
"""misura_bordi_sam3.py — quanto sono netti i CONTORNI della segmentazione di Asmile (round4 c1 INT8, come a bordo) rispetto
a SAM 3 del maestro, sugli stessi fotogrammi (Daniele 06/12: "i segmenti sono sfocati nei contorni").

Per N fotogrammi in moto di ogni giro (sparsi, con oggetti) prende il ritaglio rettificato 1152x648 (lo stesso che va nel
modello, dove il modello lo vede ridotto a 512x288), e confronta alla risoluzione del ritaglio (1152x648):
  ASMILE      la mappa 512x288 della cache del rigioco (ricca_<sessione>.npz = quella usata dalle decisioni), ingrandita nearest;
              controllo: il modello int8 rifatto girare sullo stesso fotogramma deve dare la stessa mappa (accordo pixel).
  LIMITE_512  l'etichetta di SAM 3 ridotta a 512x288 (nearest) e ringrandita: un modello PERFETTO a 512x288 non fa meglio.
  LIMITE_128  idem a 128x72: la griglia dove il modello calcola davvero i logit (poi il grafo li ingrandisce bilineare a 512x288).
SAM 3 = etichetta del maestro come per il dataset (training/segmentation/modello_pi/etichetta_sam3.py: etichetta + dipingi),
fatta alla risoluzione nativa del ritaglio. Pixel 255 (ignoti per SAM 3) esclusi.
Misure per famiglia (oggetti = persona+veicolo+bici/moto+ostacolo+animale+stop, poi le famiglie e la strada):
  IoU della maschera; F dei bordi (precisione/richiamo dei pixel di bordo entro t px, t = 2, 5, 10 px nel ritaglio 1152:
  2 px ~ 1 pixel del modello, 10 px ~ una cella dei logit 128x72); IoU dei bordi (fascia di 5 px dentro le maschere).
Uscite: training/virtuale/risultati_bordi_sam3.json + .md; immagini di confronto in asmile-loggers/_confronti_arancione/bordi_sam3/.
SAM 3: un processo alla volta (lucchetto coda_maestro/.lock, come etichetta_sam3/maestro_auto).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/misura_bordi_sam3.py [--n 12] [--device mps]
"""
import argparse, csv, fcntl, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "training", "segmentation", "modello_pi"))
sys.path.insert(0, os.path.join(ROOT, "training", "perception_pipeline"))
import video_confronto_v5_regole as VC      # noqa: E402  (Calib, CROP, RUN, LOGS, GRUPPI)
import resa_seg_v3 as RS                    # noqa: E402  (famiglie per id)

SESSIONI = ["session_20261201_151327", "session_20261203_114254"]
TOLL = (2, 5, 10)
W, H = 1152, 648


def bordo(m):
    m8 = m.astype(np.uint8)
    return (m8 - cv2.erode(m8, np.ones((3, 3), np.uint8))) > 0


def conta_bordi(p, g, valido):
    """somme per F dei bordi: (pixel bordo pred entro t da bordo gt, bordo pred, bordo gt entro t da pred, bordo gt) per t."""
    bp, bg = bordo(p) & valido, bordo(g) & valido
    out = {}
    dg = cv2.distanceTransform((~bordo(g)).astype(np.uint8), cv2.DIST_L2, 3)
    dp = cv2.distanceTransform((~bordo(p)).astype(np.uint8), cv2.DIST_L2, 3)
    for t in TOLL:
        out[t] = [int((dg[bp] <= t).sum()), int(bp.sum()), int((dp[bg] <= t).sum()), int(bg.sum())]
    # IoU dei bordi (Cheng 2021): fascia di 5 px dentro ciascuna maschera
    fp = p & (cv2.distanceTransform(p.astype(np.uint8), cv2.DIST_L2, 3) <= 5) & valido
    fg = g & (cv2.distanceTransform(g.astype(np.uint8), cv2.DIST_L2, 3) <= 5) & valido
    out["biou"] = [int((fp & fg).sum()), int((fp | fg).sum())]
    out["iou"] = [int((p & g & valido).sum()), int(((p | g) & valido).sum())]
    return out


def scegli(sess, n):
    L = [json.loads(l) for l in open(os.path.join(VC.LOGS, "_maestro_video", f"{sess}.jsonl"))]
    fot = [x for x in L if x["tipo"] == "fotogramma"]
    cls = np.load(os.path.join(VC.RUN, f"ricca_{sess}.npz"))["classi"]
    oggetti = RS.ID_OGGETTO
    q = np.array([np.isin(cls[k], oggetti).mean() for k in range(len(fot))])
    cand = [k for k in range(len(fot)) if q[k] > 0.01 and fot[k]["v"] > 1.0]
    sel = [cand[int(i)] for i in np.linspace(0, len(cand) - 1, n)] if len(cand) >= n else cand
    return L[0], fot, cls, sorted(set(sel))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=12); ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    import onnxruntime as ort
    from stereo_common import Calib
    seg = ort.InferenceSession(os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx"),
                               providers=["CPUExecutionProvider"])
    # 1) fotogrammi (prima tutto quello che non e' SAM 3)
    lavori = []
    for sess in SESSIONI:
        testa, fot, cls, sel = scegli(sess, a.n)
        cal = Calib.load(os.path.join(ROOT, testa["calib"])); R = cal.rectify()
        cw, ch, y0 = VC.CROP; x0 = (1280 - cw) // 2
        voglio = {fot[k]["frame"]: k for k in sel}
        sd = os.path.join(VC.LOGS, "asmile-001", sess)
        import subprocess
        pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", sd + "_right.h264",
                               "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
        i = -1
        while voglio:
            b = pr.stdout.read(1024000)
            if len(b) < 1024000:
                break
            i += 1
            if i not in voglio:
                continue
            k = voglio.pop(i)
            g = np.frombuffer(b, np.uint8).reshape(800, 1280)
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            crop = rect[y0:y0 + ch, x0:x0 + cw].copy()
            img = cv2.resize(crop, (512, 288), interpolation=cv2.INTER_AREA)
            ora = seg.run(None, {"gray": img[None, None].astype(np.float32)})[0][0]
            lavori.append(dict(sess=sess, k=k, frame=i, crop=crop, asm=cls[k], accordo=float((ora == cls[k]).mean())))
        pr.kill()
    print(f"{len(lavori)} fotogrammi; accordo modello rifatto / cache: min {min(l['accordo'] for l in lavori):.4f}", flush=True)
    # 2) SAM 3 (lucchetto)
    import etichetta_sam3 as ES
    lk = open(os.path.join(ROOT, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(ES.MODELS, "sam3.pt"),
                                                device=a.device, verbose=False, save=False, show=False))
    t0 = time.time()
    for n, l in enumerate(lavori, 1):
        dets = ES.etichetta(pred, l["crop"])
        l["sam"], _ = ES.dipingi(dets, H, W, img=l["crop"], orizzonte=ES.ORIZZ["asmile-001"] * H)
        print(f"  SAM 3 {n}/{len(lavori)} {(time.time() - t0) / n:.1f} s/fot", flush=True)
    fcntl.flock(lk, fcntl.LOCK_UN); del pred
    # 3) misure
    fam = dict(RS.FAMIGLIE_ID); fam = {"oggetti": RS.ID_OGGETTO, **{k: v for k, v in fam.items()}, "strada": RS.ID_STRADA}
    varianti = ("ASMILE", "LIMITE_512", "LIMITE_128")
    tot = {v: {f: None for f in fam} for v in varianti}
    per_fot = []
    od = os.path.join(VC.LOGS, "_confronti_arancione", "bordi_sam3"); os.makedirs(od, exist_ok=True)
    for l in lavori:
        G = l["sam"]; valido = G != 255
        P = {"ASMILE": cv2.resize(l["asm"], (W, H), interpolation=cv2.INTER_NEAREST),
             "LIMITE_512": cv2.resize(cv2.resize(G, (512, 288), interpolation=cv2.INTER_NEAREST), (W, H), interpolation=cv2.INTER_NEAREST),
             "LIMITE_128": cv2.resize(cv2.resize(G, (128, 72), interpolation=cv2.INTER_NEAREST), (W, H), interpolation=cv2.INTER_NEAREST)}
        riga = dict(sess=l["sess"], frame=l["frame"], accordo_cache=round(l["accordo"], 4))
        for v in varianti:
            for f, ids in fam.items():
                g, p = np.isin(G, ids), np.isin(P[v], ids)
                if g.sum() < 50 and p.sum() < 50:
                    continue
                c = conta_bordi(p, g, valido)
                T = tot[v][f]
                tot[v][f] = c if T is None else {kk: [x + y for x, y in zip(T[kk], c[kk])] for kk in c}
                if f == "oggetti":
                    riga[v] = round(2 * c[5][0] / max(1, c[5][1]) * c[5][2] / max(1, c[5][3]) /
                                    max(1e-9, c[5][0] / max(1, c[5][1]) + c[5][2] / max(1, c[5][3])), 3)
        per_fot.append(riga)
        # immagine: sopra SAM 3, sotto Asmile (oggetti, contorno sui pixel veri)
        viz = []
        for nome, M in (("SAM 3 (maestro, 1152x648)", G), ("Asmile round4 c1 int8 (512x288, come a bordo)", P["ASMILE"])):
            im = cv2.cvtColor(l["crop"], cv2.COLOR_GRAY2BGR)
            for fn, ids in RS.FAMIGLIE_ID:
                m = np.isin(M, ids).astype(np.uint8)
                cs, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
                cv2.drawContours(im, cs, -1, RS.COL_FAM[fn], 2)
            cv2.putText(im, nome, (10, 30), 0, 0.9, (255, 255, 255), 2, cv2.LINE_AA); viz.append(im)
        cv2.imwrite(os.path.join(od, f"{l['sess']}_f{l['frame']}.jpg"), cv2.resize(np.vstack(viz), (W // 2 * 2 // 2, H)), [cv2.IMWRITE_JPEG_QUALITY, 85])

    def fscore(c, t):
        pr, rc = c[t][0] / max(1, c[t][1]), c[t][2] / max(1, c[t][3])
        return round(pr, 3), round(rc, 3), round(2 * pr * rc / max(1e-9, pr + rc), 3)
    ris = dict(_nota=__doc__.split("\n")[0], fotogrammi=per_fot, risultati={})
    for v in varianti:
        ris["risultati"][v] = {}
        for f in fam:
            c = tot[v][f]
            if c is None:
                continue
            ris["risultati"][v][f] = dict(iou=round(c["iou"][0] / max(1, c["iou"][1]), 3), iou_bordi=round(c["biou"][0] / max(1, c["biou"][1]), 3),
                                          **{f"F_bordi_{t}px": fscore(c, t) for t in TOLL})
    json.dump(ris, open(os.path.join(HERE, "risultati_bordi_sam3.json"), "w"), indent=1, ensure_ascii=False)
    with open(os.path.join(HERE, "risultati_bordi_sam3.md"), "w") as fo:
        fo.write(f"# Contorni di Asmile contro SAM 3 ({len(lavori)} fotogrammi in moto, {', '.join(SESSIONI)})\n\n"
                 "Misura al ritaglio 1152x648. F dei bordi = (precisione, richiamo, F) dei pixel di bordo entro t px. "
                 "LIMITE_512/128 = SAM 3 stesso ridotto a 512x288 / 128x72 e ringrandito (il meglio possibile a quella griglia).\n\n")
        fo.write("| famiglia | variante | IoU | IoU bordi (5 px) | F bordi 2 px | F bordi 5 px | F bordi 10 px |\n|---|---|---|---|---|---|---|\n")
        for f in fam:
            for v in varianti:
                r = ris["risultati"][v].get(f)
                if r:
                    fo.write(f"| {f} | {v} | {r['iou']} | {r['iou_bordi']} | {r['F_bordi_2px'][2]} | {r['F_bordi_5px'][2]} | {r['F_bordi_10px'][2]} |\n")
    print(json.dumps(ris["risultati"], indent=1))


if __name__ == "__main__":
    main()
