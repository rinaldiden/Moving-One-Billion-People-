#!/usr/bin/env python3
"""etichetta_test.py — etichette SAM 3 per il TEST VERO della copia veloce (Daniele 05/12: "alleni una copia di asmile ... e
vediamo se il modello di asmile riconosce al top quello che manca").

Il test vero di SERA = i due giri di prova del rigioco (03/12 17:13 = session_20261203_171330, 17:34 = session_20261203_173452),
MAI usati per allenare niente. I fotogrammi sono gia' ritagliati nel dataset condiviso (_dataset_corridoio/img e hr, manifest);
qui SAM 3 (etichetta_sam3.py, stesse frasi e stesse regole, lucchetto coda_maestro/.lock) li etichetta in una cartella A PARTE
(~/.asmile_seg_models/pi/copia_veloce/test_sera/lab + sam3_index.jsonl): il dataset condiviso non si tocca.
Scelta: TUTTI i fotogrammi vicini (+-1,5 s) a un cartello/linea di stop o a una persona trovati dal maestro a 1 Hz
(_seg_auto/<sess>/objects_left.csv), poi 1 su --ogni degli altri.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/copia_veloce/etichetta_test.py [--ogni 2] [--conta]
"""
import argparse, csv, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MP = os.path.join(HERE, "..", "modello_pi"); sys.path.insert(0, MP)
SEG = os.path.join(ASM, "asmile-loggers", "_seg_auto")
DS = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/copia_veloce/test_sera")
SERA = ("session_20261203_171330", "session_20261203_173452")
VICINO_MS = 1500


def tempi(sess, classi, conf=0.5):
    f = os.path.join(SEG, sess, "objects_left.csv")
    if not os.path.exists(f):
        return []
    return sorted(int(r["t_ms"]) for r in csv.DictReader(open(f)) if r["classe"] in classi and float(r["conf"] or 0) >= conf)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--ogni", type=int, default=2); ap.add_argument("--conta", action="store_true")
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, "..", "dataset_corridoio", "manifest.csv"))) if r["sessione"] in SERA]
    os.makedirs(os.path.join(OUT, "lab"), exist_ok=True)
    for k in ("img", "hr"):
        if not os.path.lexists(os.path.join(OUT, k)):
            os.symlink(os.path.join(DS, k), os.path.join(OUT, k))
    idx = os.path.join(OUT, "sam3_index.jsonl")
    fatti = {json.loads(l)["file"] for l in open(idx)} if os.path.exists(idx) else set()
    vicini, altri = [], []
    for s in SERA:
        ts = tempi(s, ("stop sign", "stop line")) + tempi(s, ("person",), 0.6)
        k = 0
        for r in (x for x in rows if x["sessione"] == s):
            if r["file"] in fatti:
                continue
            if any(abs(int(r["t_ms"]) - t) <= VICINO_MS for t in ts):
                vicini.append(r)
            else:
                if k % a.ogni == 0:
                    altri.append(r)
                k += 1
    print(f"{len(rows)} fotogrammi di sera, {len(fatti)} gia' fatti, vicini {len(vicini)}, altri {len(altri)} -> "
          f"~{(len(vicini) + len(altri)) * 4.4 / 60:.0f} min di SAM 3", flush=True)
    if a.conta:
        return
    import etichetta_sam3 as E
    for nome, sel in (("vicini", vicini), ("altri", altri)):
        if not sel:
            continue
        tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
        w = csv.DictWriter(tmp, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(sel); tmp.close()
        print(f"== {nome}: {len(sel)}", flush=True)
        E.OUT = OUT; E.MANIFEST = tmp.name
        sys.argv = ["etichetta_sam3.py", "--logger-ogni", "1"]
        E.main()
        os.remove(tmp.name)


if __name__ == "__main__":
    main()
