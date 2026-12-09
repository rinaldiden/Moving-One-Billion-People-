#!/usr/bin/env python3
"""estrai_distanza.py — dataset SOLO DISTANZA per la testa nuova del modello piccolino (notte 01/12): la testa in fase A
non ha bisogno delle etichette SAM 3, solo di immagine + distanza della stereo. Prende fotogrammi da TUTTE le sessioni di
#001 che hanno ancora i due video sul Mac (il manifest del dataset corridoio ne copre poche: le altre sono su TeraBox).

Per sessione: un fotogramma ogni `--ogni` (15 fps -> ~2 Hz), solo se la scena si muove (stessa regola di costruisci.py:
differenza media >= 2 livelli col fotogramma di 0,4 s prima, cosi' la bici ferma in garage non riempie il dataset) e
luminosita' 35-215. Ritaglio CENTRATO (x0 = 64; sul Pi seg_ombra usa lo stesso), immagine 512x288 PNG + distanza
256x144 uint16 mm (etichetta_distanza.py: SGBM di avoid + L-R, minimo per cella, 0,5-15 m).
Divisione per SESSIONE (split_distanza.json): prova = giorno 01/12 + sessioni di prova della segmentazione (split.json),
val = 29/11, train = il resto. Tetto: --max-sessione fotogrammi per sessione.
Uscita: ~/.asmile_seg_models/pi/dataset_distanza/{img,dist}/<sessione>/f<frame>.png + indice.jsonl
Uso: ~/.asmile_depth_venv/bin/python estrai_distanza.py [--ogni 7] [--max-sessione 160]
"""
import argparse, glob, json, os, sys, time
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import etichetta_distanza as ED   # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

OUT = os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza")
X0, Y0, CW, CH = 64, 152, 1152, 648


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ogni", type=int, default=7); ap.add_argument("--max-sessione", type=int, default=160)
    ap.add_argument("--uscita", default=OUT, help="(v2) cartella del dataset"); ap.add_argument("--riduzione", default="minimo", choices=["minimo", "mediana"])
    a = ap.parse_args()
    cfg = ED.carica_config("asmile-001")
    cal = ED.Calib.load(os.path.join(ED.ASM, cfg["camera"]["calib"])); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    per = ED.Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=0.5, cy_full=R["P1"][1, 2]); s = per.sgbm
    sp_seg = json.load(open(os.path.join(HERE, "split.json")))
    sess = []
    for r in sorted(glob.glob(os.path.join(ED.LOG, "session_*_right.h264"))):
        n = os.path.basename(r)[:-len("_right.h264")]; l = r.replace("_right.h264", "_left.h264")
        if os.path.exists(l) and min(os.path.getsize(r), os.path.getsize(l)) > 20e6:
            sess.append(n)
    # 02/12: prova anche session_20261202_154400 (epoca dopo il rimontaggio, mai vista) per misurare B4 sulla calib nuova
    split = {"prova": [n for n in sess if n.startswith("session_20261201") or n in sp_seg["prova"] or n == "session_20261202_154400"],
             "val": [n for n in sess if n.startswith("session_20261129")]}
    split["train"] = [n for n in sess if n not in split["prova"] and n not in split["val"]]
    split["regola"] = "sessioni intere; prova = 01/12 + prova della segmentazione; val = 29/11"
    json.dump(split, open(os.path.join(HERE, "split_distanza.json"), "w"), indent=1)
    os.makedirs(a.uscita, exist_ok=True); ind = open(os.path.join(a.uscita, "indice.jsonl"), "a")
    fatti = set(json.loads(x)["file"] for x in open(os.path.join(a.uscita, "indice.jsonl"))) if os.path.getsize(os.path.join(a.uscita, "indice.jsonl")) else set()
    t0 = time.time(); tot = 0
    sys.path.insert(0, os.path.join(ED.ASM, "training", "depth")); sys.path.insert(0, os.path.join(ED.ASM, "pi", "autonomous"))
    from allineamento_stereo import DY_MAX
    from montaggio import epoca_sessione
    for n in sess:
        di, dd = os.path.join(a.uscita, "img", n), os.path.join(a.uscita, "dist", n)
        if os.path.isdir(di) and len(os.listdir(di)) >= a.max_sessione:
            continue
        # 02/12: ogni rimontaggio = un'epoca con la sua calib (config/epoche_camera_001.json); si usa quella con cui la sessione e'
        # allineata. Nessuna epoca allineata (dy > DY_MAX) = stereo spazzatura -> niente etichette di distanza
        ep = epoca_sessione(os.path.join(ED.LOG, n))
        if ep is None or ep["dy"] is None or abs(ep["dy"]) > DY_MAX:
            print(f"{n}: salto, nessuna epoca allineata ({ep and ep['dy']} px): rettifica da ritoccare", flush=True); continue
        cal = ED.Calib.load(ep["calib"]); R = cal.rectify()
        per = ED.Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=0.5, cy_full=R["P1"][1, 2]); s = per.sgbm
        os.makedirs(di, exist_ok=True); os.makedirs(dd, exist_ok=True)
        gia = len(os.listdir(di)); storia = []; k = 0
        for i, (gR, gL) in enumerate(CS.zip_coppie(os.path.join(ED.LOG, n + "_right.h264"), os.path.join(ED.LOG, n + "_left.h264"))):
            if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
                continue
            small = cv2.resize(gR, (160, 100), interpolation=cv2.INTER_AREA).astype(np.int16)
            storia.append((i, small)); storia = [x for x in storia if x[0] >= i - 6]
            if i % a.ogni or len(storia) < 6 or float(np.abs(small - storia[0][1]).mean()) < 2.0:
                continue
            Lr = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            crop = Lr[Y0:Y0 + CH, X0:X0 + CW]
            if not 35 <= float(crop.mean()) <= 215:
                continue
            f = f"f{i:06d}.png"
            if os.path.join(n, f) in fatti:
                continue
            Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            Lh = cv2.resize(Lr, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA); Rh = cv2.resize(Rr, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            dL = per.disparita_ridotta(Lh, Rh); val = per.valida & (dL > 1.0)
            dR = s.compute(cv2.flip(Rh, 1), cv2.flip(Lh, 1)).astype(np.float32)[:, ::-1] / 16.0
            hh, ww = dL.shape; xs = np.clip((np.arange(ww)[None, :] - np.round(dL)).astype(int), 0, ww - 1)
            lr = np.abs(dL - dR[np.arange(hh)[:, None], xs]) <= 1.5
            z = np.where(val & lr, per.fh * B / np.maximum(dL, 1e-3), 0.0).astype(np.float32); z[(z < ED.Z_MIN) | (z > ED.Z_MAX)] = 0
            zo = (ED.mediana_celle if a.riduzione == "mediana" else ED.minimo_celle)(z[Y0 // 2:(Y0 + CH) // 2, X0 // 2:(X0 + CW) // 2], ED.WO, ED.HO)
            if (zo > 0).mean() < 0.05:
                continue
            cv2.imwrite(os.path.join(di, f), cv2.resize(crop, (512, 288), interpolation=cv2.INTER_AREA))
            cv2.imwrite(os.path.join(dd, f), np.round(zo * 1000).astype(np.uint16))
            ind.write(json.dumps(dict(file=os.path.join(n, f), sessione=n, frame=i, validi=round(float((zo > 0).mean()), 3))) + "\n"); ind.flush()
            k += 1; tot += 1
            if gia + k >= a.max_sessione:
                break
        print(f"{n}: {gia + k} fotogrammi ({(time.time() - t0) / 60:.1f} min)", flush=True)
    print(f"FINE: {tot} nuovi; split {[(k, len(v)) for k, v in split.items() if k != 'regola']}", flush=True)


if __name__ == "__main__":
    main()
