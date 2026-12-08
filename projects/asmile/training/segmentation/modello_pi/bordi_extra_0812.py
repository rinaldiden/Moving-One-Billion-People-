#!/usr/bin/env python3
"""bordi_extra_0812.py — i fotogrammi delle CORREZIONI di Daniele sui video v1.1 (training/virtuale/registro_correzioni_video.md,
"Esempi per allenare la COPIA") portati nel formato del dataset del modello Pi, con l'etichetta SAM 3 a 1152x648 (fessure chiuse
alla fonte, etichetta_sam3.chiudi_fessure) e la sua riduzione NEAREST a 512x288. Solo per la COPIA (bordi_train.py --extra).

Ritaglio = quello della catena di bordo (piccolino.oggetti.CROP, centrato): e' quello che Asmile vede davvero sul giro.
Fotogrammi (fNNNN = indice nel video destro sorgente, come nel registro):
  165941 f1086-1161  linea di stop a terra nella nostra direzione (Daniele: frenare dolce fino alla linea)
  165941 f2246-2374  notte: muretto/cielo letti come 'veicolo'
  171444 f830-860    STOP dipinti a terra NON nella nostra direzione (positivi per la classe; la regola non frena)
  171444 f680+-15    fioriera (IoU oggi 0,118)
  171444 f339+-15    tronchi e pali letti come auto
  171444 f770+-15    persona che diventa auto
SAM 3 con la frase in piu' per la linea di stop (come etichetta_sam3.py --solo-extra). Lucchetto comune di SAM 3.
Uscite: ~/.asmile_seg_models/pi/bordi/extra0812/{img,hr,lab,lab_hr}/asmile-001/<sess>/f<frame>.png + extra.jsonl
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/bordi_extra_0812.py [--solo-estrai]
"""
import argparse, fcntl, gc, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordi/extra0812")
S1, S2 = "session_20261207_165941", "session_20261207_171444"
GRUPPI = [(S1, range(1086, 1162, 3), "stop a terra nella nostra direzione"),
          (S1, range(2246, 2375, 8), "notte: muretto/cielo come veicolo"),
          (S2, range(830, 861, 3), "STOP dipinti a terra non nella nostra direzione"),
          (S2, range(665, 696, 3), "fioriera"),
          (S2, range(324, 355, 3), "tronchi/pali come auto"),
          (S2, range(755, 786, 3), "persona -> auto")]


def estrai():
    import rigioca_corridoio_v5 as V5
    import maestro_video as M
    from stereo_common import Calib
    from piccolino.oggetti import CROP, W_IN, H_IN
    righe = []
    for sess in (S1, S2):
        testa = json.loads(open(os.path.join(V5.MV, f"{sess}.jsonl")).readline())
        cal = Calib.load(os.path.join(V5.ASM, testa["calib"])); R = cal.rectify()
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
        voglio = {}
        for s, rg, motivo in GRUPPI:
            if s == sess:
                for f in rg:
                    voglio[f] = motivo
        sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
        if os.path.exists(sd + "_right.h264"):
            def sorgente():
                for i, g in enumerate(M.gray_frames(sd + "_right.h264")):
                    if i > max(voglio):
                        return
                    if i in voglio:
                        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
                        yield i, rect[y0:y0 + ch, x0:x0 + cw], "grezzo h264"
        else:
            # 08/12: il .h264 e' su TeraBox e lo scarico va a ~0,1 MB/s (pacco da 3 GB = ore): ingresso VERO della rete (512x288)
            # dalla colonna destra del video v11 fatto dal grezzo (compresso crf 18), portato a 1152x648 per SAM 3 (che lavora a 644)
            import rigioca_copia_seg as RC
            def sorgente():
                for i, im in RC.ingressi_da_video_v11(sess, set(voglio)):
                    yield i, cv2.resize(im, (cw, ch), interpolation=cv2.INTER_CUBIC), "video v11 512x288 (ingrandito)"
        for i, crop, srg in sorgente():
            rel = os.path.join("asmile-001", sess, f"f{i:06d}.png")
            for sub, im in (("img", cv2.resize(crop, (W_IN, H_IN), interpolation=cv2.INTER_AREA)), ("hr", crop)):
                p = os.path.join(OUT, sub, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
                cv2.imwrite(p if sub == "img" else p[:-4] + ".jpg", im, [] if sub == "img" else [cv2.IMWRITE_JPEG_QUALITY, 95])
            righe.append(dict(file=os.path.join("img", rel), unita="asmile-001", sessione=sess, frame=i, motivo=voglio[i], _root=OUT, sorgente=srg))
    return righe


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--solo-estrai", action="store_true"); ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    righe = estrai()
    print(len(righe), "fotogrammi estratti", flush=True)
    json.dump(righe, open(os.path.join(OUT, "estratti.json"), "w"), indent=0)
    if a.solo_estrai:
        return
    import etichetta_sam3 as E
    E.PROMPTS.append("white stop line painted across the road"); E.P2ID.append(E.ID["stop line"])
    lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3 (coda_maestro/.lock)...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    import torch
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(E.MODELS, "sam3.pt"),
                                                device=a.device, verbose=False, save=False, show=False))
    fo = open(os.path.join(OUT, "extra.jsonl"), "w"); t0 = time.time()
    for n, r in enumerate(righe, 1):
        rel = r["file"].split(os.sep, 1)[1]
        img = cv2.imread(os.path.join(OUT, "hr", rel)[:-4] + ".jpg", 0)
        dets = E.etichetta(pred, img)
        lab, dubbi = E.dipingi(dets, *img.shape, img=img, orizzonte=E.ORIZZ["asmile-001"] * img.shape[0])
        ph = os.path.join(OUT, "lab_hr", rel); os.makedirs(os.path.dirname(ph), exist_ok=True); cv2.imwrite(ph, lab)
        l5 = cv2.resize(lab, (512, 288), interpolation=cv2.INTER_NEAREST)
        p5 = os.path.join(OUT, "lab", rel); os.makedirs(os.path.dirname(p5), exist_ok=True); cv2.imwrite(p5, l5)
        cnt = np.bincount(l5.ravel(), minlength=256)
        r.update(lab_hr=ph, pixel={str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}, dubbi=dubbi,
                 det=[dict(id=d["id"], conf=round(d["conf"], 3), box=d["box"], sicuro=bool(d["sicuro"])) for d in dets])
        fo.write(json.dumps(r) + "\n"); fo.flush()
        if n % 25 == 0:
            gc.collect(); torch.mps.empty_cache()
    print("FATTO", len(righe), "in", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
