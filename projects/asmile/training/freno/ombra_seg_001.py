#!/usr/bin/env python3
"""ombra_seg_001.py — maestro (30/11): maschere del maestro per avoid_collision in ombra, asmile #001.
Daniele 30/11: "tutto quello che sappiamo segmentare entra in avoid_collision, dal marciapiede alla persona, al gatto, al
muro, all'albero, al cancello alla vetrata. Ogni singola cosa". A 3 Hz (regola: sempre 3 fotogrammi al secondo) sulla
STESSA vista rettificata della depth (h264 _right = riferimento), salva per fotogramma (mezza risoluzione 640x400):
  cose   = SAM 3 con le frasi di classi.json (seg_teacher_student.ThingsTeacher, stessa pulizia del maestro), etichetta
           di istanza uint8 + classe e confidenza per istanza
  sfondo = Mask2Former Mapillary -> nostre classi (StuffTeacher), uint8
  stop   = linee di stop dipinte (linee_stop: banda trasversale davanti alla bici) in coordinate mezza risoluzione
in asmile-loggers/asmile-001/_ombra_freno/seg/<sessione>/f<frame>.npz. Le legge percezione.misura_seg() (stadio A).
Uso: ombra_seg_001.py <sessione> [--dir cartella] [--hz 3]"""
import argparse, csv, json, os, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "segmentation")); sys.path.insert(0, os.path.join(ASM, "training", "depth"))
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--dir", default=LOGS)
    ap.add_argument("--hz", type=float, default=3.0); a = ap.parse_args()
    import seg_teacher_student as S
    import depth_seg_001 as D
    import gc, torch
    out = os.path.join(LOGS, "_ombra_freno", "seg", a.sessione); os.makedirs(out, exist_ok=True)
    fr = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(a.dir, a.sessione, "frames_left.csv")))]
    meta = json.load(open(os.path.join(a.dir, a.sessione, "metadata.json")))
    passo = max(1, round(float(meta.get("fps", 15)) / a.hz))
    rc = D.Rect()
    th, st = S.ThingsTeacher("mps"), S.StuffTeacher("mps")
    th.pred.args.save = False; th.pred.args.show = False
    json.dump(dict(cose=S.THINGS, sfondo=list(S.STUFF), passo=passo, hz=a.hz), open(os.path.join(out, "classi.json"), "w"))
    n = 0
    for i, g in enumerate(D.gray_frames(os.path.join(a.dir, a.sessione + "_right.h264"))):
        if i >= len(fr):
            break
        if i % passo or os.path.exists(os.path.join(out, f"f{i:06d}.npz")):
            continue
        L = cv2.remap(g, rc.r["m1x"], rc.r["m1y"], cv2.INTER_LINEAR)
        img = cv2.cvtColor(L, cv2.COLOR_GRAY2BGR)
        r = th(img)
        inst = np.zeros((400, 640), np.uint8); cls, conf = [], []
        if r is not None and r.boxes is not None and len(r.boxes) and r.masks is not None:
            order = np.argsort(r.boxes.conf.tolist())                       # le piu' sicure dipinte per ultime
            for j, k in enumerate(order[:250]):
                mk = cv2.resize(r.masks.data[k].cpu().numpy().astype(np.uint8), (640, 400), interpolation=cv2.INTER_NEAREST) > 0
                inst[mk] = j + 1
                cls.append(S.THINGS[int(r.boxes.cls[k])]); conf.append(round(float(r.boxes.conf[k]), 3))
        lab = st(img)
        stuff = cv2.resize(lab, (640, 400), interpolation=cv2.INTER_NEAREST)
        stop = [dict(cx=s["rect"][0][0] / 2, cy=s["rect"][0][1] / 2, lung=s["lung"], ang=s["ang"]) for s in S.linee_stop(st.raw)]
        np.savez_compressed(os.path.join(out, f"f{i:06d}.npz"), cose=inst, sfondo=stuff,
                            meta=json.dumps(dict(f=i, t_ms=fr[i], cls=cls, conf=conf, stop=stop)))
        n += 1
        if n % 20 == 0:
            gc.collect()
            if torch.backends.mps.is_available():
                torch.mps.empty_cache()
            print(a.sessione, i, n, flush=True)
    print("fatto", a.sessione, n)


if __name__ == "__main__":
    main()
