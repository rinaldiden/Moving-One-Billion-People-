#!/usr/bin/env python3
"""bordi_visivo.py — confronto VISIVO e misura dei bordi sui 24 fotogrammi del coordinatore (training/virtuale/misura_bordi_sam3.py:
giri 01/12 15:13 e 03/12 11:42, MAI nel train di c1), SAM 3 | Asmile oggi (c1 int8) | candidato (int8).

  --etichetta   ricava i ritagli rettificati 1152x648 dai video (come misura_bordi_sam3.py) e fa SAM 3 (lucchetto comune):
                cache in ~/.asmile_seg_models/pi/bordi/v24/ (crop_*.png, sam_*.png). Una volta sola.
  --modelli nome=file.onnx,...   misura i bordi (bordi_misura.misura_una, stesse regole: fessure riempite) e disegna
  --out DIR     cartella delle immagini (una per fotogramma: tre pannelli, famiglie a contorno + riempimento leggero)
Uso: bordi_visivo.py --etichetta ;  bordi_visivo.py --modelli oggi=<c1_int8>,candidato=<x_int8> --out ~/Desktop/asmile_bordi_prima_dopo
"""
import argparse, fcntl, glob, json, os, re, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
CACHE = os.path.expanduser("~/.asmile_seg_models/pi/bordi/v24")
SRC = os.path.join(ASM, "asmile-loggers", "_confronti_arancione", "bordi_sam3")
W, H = 1152, 648


def fotogrammi():
    out = []
    for f in sorted(glob.glob(os.path.join(SRC, "*.jpg"))):
        m = re.match(r"(session_\d+_\d+)_f(\d+)\.jpg", os.path.basename(f))
        if m:
            out.append((m.group(1), int(m.group(2))))
    return out


def etichetta(device):
    import video_confronto_v5_regole as VC
    from stereo_common import Calib
    os.makedirs(CACHE, exist_ok=True)
    per_s = {}
    for s, f in fotogrammi():
        if not os.path.exists(os.path.join(CACHE, f"sam_{s}_f{f}.png")):
            per_s.setdefault(s, set()).add(f)
    crops = {}
    for sess, voglio in per_s.items():
        testa = json.loads(open(os.path.join(VC.LOGS, "_maestro_video", f"{sess}.jsonl")).readline())
        R = Calib.load(os.path.join(ASM, testa["calib"])).rectify()
        cw, ch, y0 = VC.CROP; x0 = (1280 - cw) // 2
        sd = os.path.join(VC.LOGS, "asmile-001", sess)
        pr = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", sd + "_right.h264",
                               "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
        i = -1; vv = set(voglio)
        while vv:
            b = pr.stdout.read(1024000)
            if len(b) < 1024000:
                break
            i += 1
            if i not in vv:
                continue
            vv.discard(i)
            g = np.frombuffer(b, np.uint8).reshape(800, 1280)
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            crop = rect[y0:y0 + ch, x0:x0 + cw].copy()
            cv2.imwrite(os.path.join(CACHE, f"crop_{sess}_f{i}.png"), crop); crops[(sess, i)] = crop
        pr.kill()
    if not crops:
        return
    import etichetta_sam3 as ES
    lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(ES.MODELS, "sam3.pt"),
                                                device=device, verbose=False, save=False, show=False))
    for (s, f), crop in crops.items():
        dets = ES.etichetta(pred, crop)
        lab, _ = ES.dipingi(dets, H, W, img=crop, orizzonte=ES.ORIZZ["asmile-001"] * H)
        cv2.imwrite(os.path.join(CACHE, f"sam_{s}_f{f}.png"), lab)
    print("SAM 3 fatto", len(crops), flush=True)


def disegna(gray, lab):
    import resa_seg_v3 as RS
    im = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)
    over = im.copy()
    for fn, ids in RS.FAMIGLIE_ID + [("strada", RS.ID_STRADA)]:
        col = RS.COL_FAM.get(fn, (120, 120, 120))
        m = np.isin(lab, ids).astype(np.uint8)
        if not m.any():
            continue
        over[m > 0] = col
    im = cv2.addWeighted(im, 0.7, over, 0.3, 0)
    for fn, ids in RS.FAMIGLIE_ID:
        m = np.isin(lab, ids).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(im, cs, -1, RS.COL_FAM[fn], 2)
    return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--etichetta", action="store_true"); ap.add_argument("--device", default="mps")
    ap.add_argument("--modelli", default=""); ap.add_argument("--out", default=""); ap.add_argument("--json", default="")
    ap.add_argument("--scegli", type=int, default=8, help="quanti fotogrammi disegnare (i piu' ricchi di oggetti)")
    ap.add_argument("--extra", default="", help="08/12: fotogrammi delle correzioni di Daniele (bordi_extra_0812.py, extra.jsonl) al posto dei 24; "
                    "disegna tutti quelli elencati in --frame (sess6:frame,...) o, senza, i primi --scegli")
    ap.add_argument("--frame", default="")
    a = ap.parse_args()
    if a.etichetta:
        etichetta(a.device); return
    import onnxruntime as ort
    import bordi_misura as BM
    mod = [kv.split("=", 1) for kv in a.modelli.split(",") if kv]
    sess = {n: ort.InferenceSession(p, providers=["CPUExecutionProvider"]) for n, p in mod}
    C = {n: BM.Conti() for n, _ in mod}
    righe = []
    if a.extra:
        ex = [json.loads(l) for l in open(a.extra)]
        vog = {tuple(x.split(":")) for x in a.frame.split(",") if x}
        ex = [r for r in ex if not vog or (r["sessione"][-6:], str(r["frame"])) in vog]
        sorg = [(r["sessione"], r["frame"], os.path.join(r["_root"], "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", r["lab_hr"]) for r in ex]
    else:
        sorg = [(s, f, os.path.join(CACHE, f"crop_{s}_f{f}.png"), os.path.join(CACHE, f"sam_{s}_f{f}.png")) for s, f in fotogrammi()]
    for s, f, cp, sp in sorg:
        if not (os.path.exists(cp) and os.path.exists(sp)):
            continue
        crop = cv2.imread(cp, 0); sam = cv2.imread(sp, 0)
        img = cv2.resize(crop, (512, 288), interpolation=cv2.INTER_AREA)
        P = {}
        for n, se in sess.items():
            p = se.run(None, {"gray": img[None, None].astype(np.float32)})[0][0].astype(np.uint8)
            P[n] = cv2.resize(p, (W, H), interpolation=cv2.INTER_NEAREST)
            BM.misura_una(C[n], s[8:16], P[n], sam)
        righe.append((s, f, crop, sam, P, float((sam < 43).mean())))
    res = {n: dict(C[n].risultati(), _errori_grossi=C[n].errori_grossi()) for n in C}
    res["_n"] = len(righe)
    for n in C:
        t = res[n]["tutti"]
        print(f"== {n} ({len(righe)} fotogrammi)  errori: edifici->veicolo {res[n]['_errori_grossi']['edifici_muri_come_veicolo']}  "
              f"panchina IoU {res[n]['_errori_grossi']['iou_classi']['panchina']}")
        for g, o in t.items():
            print(f"    {g:20s} BF3 {o['bf3']:.3f} BF6 {o['bf6']:.3f}" + ("" if g == "tutte" else f"  bIoU {o['biou']:.3f} IoU {o['iou']:.3f}"))
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)
    if a.out:
        os.makedirs(a.out, exist_ok=True)
        sel = righe if (a.extra and a.frame) else sorted(righe, key=lambda r: -r[5])[:a.scegli]
        for s, f, crop, sam, P, _ in sel:
            pann = [("SAM 3 (maestro, 1152x648)", disegna(crop, BM.riempi(sam)[0]))] + [(f"{n} (512x288, int8 come a bordo)", disegna(crop, P[n])) for n in P]
            out = []
            for t, im in pann:
                im = cv2.resize(im, (768, 432), interpolation=cv2.INTER_AREA)
                cv2.rectangle(im, (0, 0), (768, 26), (0, 0, 0), -1)
                cv2.putText(im, t, (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
                out.append(im)
            cv2.imwrite(os.path.join(a.out, f"{s}_f{f}.jpg"), np.vstack(out), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print("immagini in", a.out)


if __name__ == "__main__":
    main()
