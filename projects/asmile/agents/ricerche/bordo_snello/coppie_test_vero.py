#!/usr/bin/env python3
"""coppie_test_vero.py — asmile-bordo-snello 09/12: la SECONDA immagine (camera sinistra, rettificata con la calib dell'epoca) e la
distanza a risoluzione piena per i fotogrammi del TEST VERO che hanno l'etichetta SAM 3 a 1152x648 (bordi/hr_lab, insieme 'vero')
e il video sinistro sul Mac: giri 03/12 114254, 171330, 173452 (mai nel train della segmentazione ne' nel dataset stereo).
Serve a misurare la visione FUSA (segmentazione che guarda anche la distanza) sugli stessi fotogrammi del cancello.
Il ritaglio della segmentazione (dataset_corridoio/costruisci.py) segue il corridoio: y0 = 152 fisso, x0 cambia per fotogramma.
Qui x0 si RITROVA cercando il ritaglio del destro rettificato che coincide con l'hr di SAM 3 (scarto medio riportato: deve
essere ~0); la sinistra e la distanza usano lo stesso x0. Controllo: scarto con l'ingresso della segmentazione.
Scrive solo in ~/.asmile_seg_models/pi/bordo_snello/fusa_dati/test_vero/. CPU. Uso: coppie_test_vero.py"""
import json, os, re, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
import etichetta_stereo_piena as ESP  # noqa: E402
ED = ESP.ED
sys.path.insert(0, os.path.join(ED.ASM, "pi", "autonomous"))
from montaggio import epoca_sessione  # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../training")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/fusa_dati/test_vero")


def main():
    rows = [json.loads(l) for l in open(os.path.expanduser("~/.asmile_seg_models/pi/bordi/hr_lab/indice.jsonl"))]
    per = {}
    for r in rows:
        if r["insieme"] != "vero":
            continue
        m = re.search(r"(session_[0-9_a-f]+)/f(\d+)\.png", r["file"]); per.setdefault(m.group(1), {})[int(m.group(2))] = r
    out_ind = []
    for n, fr in sorted(per.items()):
        r_, l_ = ED.video(n, "right"), ED.video(n, "left")
        ep = epoca_sessione(os.path.join(ED.LOG, n))
        if not r_ or not l_ or ep is None or ep["dy"] is None or abs(ep["dy"]) > 2.0:
            print(n, "saltata (video o epoca)", flush=True); continue
        cfg = ED.carica_config("asmile-001"); cal = ED.Calib.load(ep["calib"]); R = cal.rectify()
        B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
        pe = ED.Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=1.0, cy_full=R["P1"][1, 2])
        for c in ("img", "imgB", "dist_piena"):
            os.makedirs(os.path.join(OUT, c, n), exist_ok=True)
        ultimo, t0, scarti = max(fr), time.time(), []
        for i, (gR, gL) in enumerate(CS.zip_coppie(r_, l_)):
            if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
                continue
            if i > ultimo:
                break
            if i not in fr:
                continue
            L = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            hr = cv2.imread(fr[i]["hr"], 0)
            if hr is None:
                continue
            Y = ESP.Y0; hs = hr[::4, ::4].astype(np.int16)
            x0 = min(range(0, L.shape[1] - ESP.CW + 1), key=lambda x: float(np.abs(L[Y:Y + ESP.CH:4, x:x + ESP.CW:4].astype(np.int16) - hs).mean()))
            crop = L[Y:Y + ESP.CH, x0:x0 + ESP.CW]
            a = cv2.resize(crop, (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA)
            rif = cv2.resize(hr, (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA)
            scarto = float(np.abs(a.astype(np.int16) - rif.astype(np.int16)).mean())
            scarti.append(scarto)
            ESP.X0 = x0                                    # etichetta() ritaglia con il globale X0 del modulo
            zo = ESP.etichetta(L, Rr, pe, B)
            f = f"f{i:06d}.png"
            cv2.imwrite(os.path.join(OUT, "img", n, f), a)
            cv2.imwrite(os.path.join(OUT, "imgB", n, f), cv2.resize(Rr[Y:Y + ESP.CH, x0:x0 + ESP.CW], (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA))
            cv2.imwrite(os.path.join(OUT, "dist_piena", n, f), np.round(zo * 1000).astype(np.uint16))
            out_ind.append(dict(file=os.path.join(n, f), sessione=n, frame=i, lab=fr[i]["lab"], quando=fr[i]["quando"],
                                validi=round(float((zo > 0).mean()), 3), x0=x0, scarto_ingresso_seg=round(scarto, 2)))
        s = np.array(scarti)
        print(f"{n}: {len(s)}/{len(fr)} fotogrammi, scarto medio con l'ingresso della seg {s.mean():.2f} (max {s.max():.2f}) "
              f"in {(time.time() - t0) / 60:.1f} min", flush=True)
    with open(os.path.join(OUT, "indice.jsonl"), "w") as f:
        for r in out_ind:
            f.write(json.dumps(r) + "\n")
    print("scritti", len(out_ind))


if __name__ == "__main__":
    main()
