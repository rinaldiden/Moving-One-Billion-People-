#!/usr/bin/env python3
"""etichette_allineate.py — asmile-bordo-snello 09/12: etichette SAM 3 a 1152x648 ALLINEATE alle correzioni di Daniele, per il
maestro grande (strada 3). Stessa regola di bordi_train.py: bordi_misura.allinea(lab_1152, lab_512_in_uso) = ogni pezzo connesso
del 1152 prende la classe che l'etichetta in uso a 512 (correggi_daniele.py: pavimento percorribile = strada, guaina = ignora,
cordolo incerto, persona sul camion, stop sulle strisce, scarti del test vero) gli da' a maggioranza: CLASSI dal 512 corretto,
BORDI dal 1152 di SAM 3. Per train, test fisso e test vero (bordi/hr_lab/indice.jsonl). CPU (4 processi), riprende da dove era.
Uscita: ~/.asmile_seg_models/pi/bordo_snello/maestro/lab_allineate/<insieme>/<sessione>/f<n>.png + indice.jsonl
Uso: etichette_allineate.py [--processi 4]"""
import argparse, json, os, sys, time
from multiprocessing import Pool
import cv2

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
os.environ.setdefault("ASMILE_SEG_DATI", os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
import bordi_misura as BM  # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/maestro/lab_allineate")


def una(r):
    rel = r["file"].split("asmile-001/", 1)[-1] if "asmile-001/" in r["file"] else r["file"].split("/", 1)[-1]
    p = os.path.join(OUT, r["insieme"], rel)
    if not os.path.exists(p):
        lh = cv2.imread(r["lab"], 0); l5 = cv2.imread(r["lab512"], 0)
        if lh is None or l5 is None:
            return None
        if lh.shape != (648, 1152):
            lh = cv2.resize(lh, (1152, 648), interpolation=cv2.INTER_NEAREST)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        cv2.imwrite(p, BM.allinea(lh, l5))
    return dict(r, lab_allineata=p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--processi", type=int, default=4); a = ap.parse_args()
    rows = [json.loads(l) for l in open(BM.IDX)]
    rows = [r for r in rows if r.get("unita", "asmile-001") == "asmile-001" or r["insieme"] == "train"]
    t0 = time.time(); out = []
    with Pool(a.processi) as p:
        for k, r in enumerate(p.imap_unordered(una, rows, chunksize=8), 1):
            if r:
                out.append(r)
            if k % 500 == 0:
                print(f"{k}/{len(rows)} {(time.time() - t0) / 60:.1f} min", flush=True)
    with open(os.path.join(OUT, "indice.jsonl"), "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print("fatte", len(out), "su", len(rows), f"in {(time.time() - t0) / 60:.1f} min")
