#!/usr/bin/env python3
"""ombra_classi_001.py — maestro (30/11), stadio C: CHE COSA c'era davanti (SAM 3, classi di Daniele) nei momenti che contano.
Fotogrammi scelti dagli estratti dello stadio A: inizio di ogni frenata di Daniele (manovre_001.csv), inizio di ogni frenata
in ombra (stadio B) e ogni sterzata. Su ognuno: SAM 3 (seg_teacher_student.ThingsTeacher, stesse frasi di classi.json) sulla
vista rettificata di riferimento (h264 _right = cam0 DESTRA... la stessa usata dalla depth), poi a ogni ostacolo stereo (blob)
la classe della maschera SAM 3 che lo copre di piu'. Scrive training/freno/classi_eventi_001.csv:
  sessione, f, evento (daniele_frenata | ombra | sterzata), v_kmh, blob nel corridoio (d, classe), oggetti SAM 3 nel corridoio
  immagine NON visti dalla stereo (= dove la visione e' cieca, punto 4).
Uso: ombra_classi_001.py [--dir cartella_video] [sessioni...]"""
import argparse, csv, glob, json, os, subprocess, sys
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "segmentation")); sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001"); OMBRA = os.path.join(LOGS, "_ombra_freno")
CARTELLE = [LOGS, os.path.join(ASM, "asmile-loggers", "_terabox", "streaming", "asmile-001")]
HW = 0.65    # 04/12: mezzo corridoio 1,30 m (REGOLA Daniele; la bici e' 1,10)


def gray_frames(path, w=1280, h=800):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-framerate", "15", "-i", path, "-fps_mode", "passthrough", "-f", "rawvideo",
                          "-pix_fmt", "gray", "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            p.kill(); return
        yield np.frombuffer(b, np.uint8).reshape(h, w)


def momenti(sess):
    L = [json.loads(l) for l in open(os.path.join(OMBRA, sess + ".jsonl"))]
    meta, rows = L[0], L[1:]
    if not rows:
        return meta, rows, {}
    ts = np.array([r["ts"] for r in rows]); out = {}
    man = [r for r in csv.DictReader(open(os.path.join(ASM, "training", "set_manovre", "manovre_001.csv")))
           if os.path.basename(r["file_sensori"]) == meta.get("file_sensori")]
    for r in man:
        t = float(r["t_ms"]) / 1000
        if ts[0] <= t <= ts[-1]:
            k = int(np.argmin(np.abs(ts - t)))
            out.setdefault(rows[k]["f"], set()).add("daniele_" + r["tipo"])
    an = os.path.join(ASM, "agents", "prove", "freno_ostacoli_20261130", "ombra_analisi.json")
    if os.path.exists(an):
        for s in json.load(open(an))["sessioni"]:
            if s["sessione"] == sess:
                for e in s["episodi"]:
                    out.setdefault(e["f0"], set()).add("ombra_" + "+".join(e["livelli"]))
    return meta, rows, out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessioni", nargs="*"); a = ap.parse_args()
    import seg_teacher_student as S
    from stereo_common import Calib
    c = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); R = c.rectify()
    th = S.ThingsTeacher("mps"); th.pred.args.save = False; th.pred.args.show = False
    sess_l = a.sessioni or [os.path.basename(f)[:-6] for f in sorted(glob.glob(os.path.join(OMBRA, "session_*.jsonl")))]
    outp = os.path.join(HERE, "classi_eventi_001.csv"); fatti = set()
    if os.path.exists(outp):
        fatti = {(r["sessione"], int(r["f"])) for r in csv.DictReader(open(outp))}
    nuovo = not os.path.exists(outp)
    fo = open(outp, "a", newline=""); w = csv.writer(fo)
    if nuovo:
        w.writerow(["sessione", "f", "eventi", "v_kmh", "cieco", "blob_corridoio", "sam3_non_visti", "sam3_tutti"])
    for sess in sess_l:
        if not os.path.exists(os.path.join(OMBRA, sess + ".jsonl")):
            print("classi:", sess, "senza estratto in ombra (vedi .salto): niente da fare", flush=True)
            continue
        meta, rows, mom = momenti(sess)
        sel = {f: e for f, e in mom.items() if (sess, f) not in fatti}
        if not sel:
            continue
        cart = next((c_ for c_ in CARTELLE if os.path.exists(os.path.join(c_, sess + "_right.h264"))), None)
        if cart is None:
            continue
        byf = {r["f"]: r for r in rows}
        for i, g in enumerate(gray_frames(os.path.join(cart, sess + "_right.h264"))):
            if i > max(sel):
                break
            if i not in sel:
                continue
            Lr = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR); img = cv2.cvtColor(Lr, cv2.COLOR_GRAY2BGR)
            res = th(img)
            dets = []
            if res is not None and res.boxes is not None and len(res.boxes):
                for b, ci, cf in zip(res.boxes.xyxy.tolist(), res.boxes.cls.int().tolist(), res.boxes.conf.tolist()):
                    dets.append(dict(classe=S.THINGS[ci], conf=round(cf, 2), box=[int(v) for v in b]))
            r = byf.get(i, {}); bl = r.get("blob", [])
            dentro = [b for b in bl if b["d"] > 0 and b["xr0"] <= HW and b["xr1"] >= -HW]
            def classe_di(b):
                # sfondo / linea di stop (30/11) non hanno box: la classe ce l'hanno gia'
                if "box" not in b:
                    return b.get("classe") or "sconosciuto"
                best, bi = None, 0.0
                for d in dets:
                    x0, y0 = max(b["box"][0], d["box"][0]), max(b["box"][1], d["box"][1])
                    x1, y1 = min(b["box"][2], d["box"][2]), min(b["box"][3], d["box"][3])
                    inter = max(0, x1 - x0) * max(0, y1 - y0)
                    ab = (b["box"][2] - b["box"][0]) * (b["box"][3] - b["box"][1]) or 1
                    if inter / ab > bi:
                        best, bi = d["classe"], inter / ab
                return best if bi >= 0.3 else "sconosciuto"
            usati = set()
            bc = []
            for b in dentro:
                cl = classe_di(b); bc.append((b["d"], cl)); usati.add(cl)
            # oggetti SAM 3 nella parte bassa-centrale (dove passa la bici) che la stereo NON ha come ostacolo
            non_visti = [d["classe"] for d in dets if d["classe"] not in usati and d["box"][3] > 0.55 * 800
                         and d["box"][0] < 0.75 * 1280 and d["box"][2] > 0.25 * 1280]
            w.writerow([sess, i, "+".join(sorted(sel[i])), round(r.get("v", 0) * 3.6, 1), r.get("cieco"), json.dumps(bc),
                        json.dumps(non_visti), json.dumps([(d["classe"], d["conf"]) for d in dets])])
            fo.flush()
        print("classi:", sess, len(sel), "momenti", flush=True)


if __name__ == "__main__":
    main()
