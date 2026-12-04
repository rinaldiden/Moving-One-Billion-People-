#!/usr/bin/env python3
"""prova_giro.py — SECONDA PROVA del modello Pi (round4, 03/12): il giro di prova del 03/12 (session_20261203_114254), che
NESSUN modello ha mai visto (round2 e' di prima, round3 e round4 lo escludono con --escludi), etichettato dal maestro SAM 3
con le STESSE regole del dataset (etichetta_sam3.py + correggi_daniele.py + regola guaina di prepara_round4.py).
Perche': sulla prova #001 di round2/round3 la linea di stop c'e' in 5 immagini, il cartello stop in 3, le strisce quasi
solo inventate da SAM 3 nella sessione 100852 (guaina davanti alla camera): gli intervalli bootstrap dicono che le
differenze su persona/stop/strisce fra round2 e round3 sono rumore. Serve una prova in piu', vera e mai vista.

Passi (ognuno riprende se interrotto):
  campiona  ritagli come costruisci.py (2 al secondo, bici in moto, corridoio vero dai sensori) in
            ~/.asmile_seg_models/pi/prova_giro0312/{img,hr}/ + manifest.csv + corridoi.jsonl (dataset condiviso MAI toccato)
  etichetta SAM 3 (lucchetto coda_maestro/.lock: uno alla volta col maestro automatico), --max immagini
  correggi  correggi_daniele.py + regola guaina sulla copia
Poi: ASMILE_SEG_DATI=~/.asmile_seg_models/pi/prova_giro0312 ASMILE_SEG_SPLIT=.../split_giro0312.json misura_round4.sh ...
Uso: prova_giro.py campiona|etichetta|correggi [--max 400]
"""
import csv, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ASM_VERO = "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile"      # video e sensori stanno qui
SES = "session_20261203_114254"
OUT = os.path.expanduser("~/.asmile_seg_models/pi/prova_giro0312")
MAN = os.path.join(OUT, "manifest.csv")


def campiona():
    sys.path.insert(0, os.path.join(HERE, "..", "dataset_corridoio"))
    import costruisci as C
    C.ASM = ASM_VERO; C.LOGS = os.path.join(ASM_VERO, "asmile-loggers"); C.OUT = OUT
    C.ESTRATTI = os.path.join(C.LOGS, "_terabox", "estratto_20261125")
    sidx = C.sensori_001(); C.SIDX.extend(sidx)
    inv = [r for r in C.inventario_001(sidx) if r["sessione"] == SES]
    print(inv)
    assert inv and inv[0]["esito"] == "ok", "sessione non abbinata ai sensori"
    os.makedirs(OUT, exist_ok=True)
    with open(MAN, "w", newline="") as fm, open(os.path.join(OUT, "corridoi.jsonl"), "w") as fc:
        wm = csv.DictWriter(fm, fieldnames=C.CAMPI); wm.writeheader()
        n = C.campiona_001(inv[0], 512, 288, wm, fc, 0)
    print("campionate", n)


def etichetta(mx):
    import etichetta_sam3 as E
    E.OUT = OUT; E.MANIFEST = MAN
    sys.argv = ["etichetta_sam3.py", "--max", str(mx)]
    E.main()


def correggi():
    env = dict(os.environ, ASMILE_SEG_DATI=OUT)
    open(os.path.join(OUT, "sam3_index_extra.jsonl"), "a").close()
    subprocess.run([sys.executable, "-u", os.path.join(HERE, "correggi_daniele.py")], env=env, check=True)
    ex = os.path.join(OUT, "sam3_index_extra.jsonl")
    if os.path.exists(ex) and not open(ex).read().strip():      # vuoto (qui non ci sono fotogrammi extra_stop): train.py lo leggerebbe
        os.remove(ex)
    import prepara_round4 as P, numpy as np, cv2
    rows = [json.loads(l) for l in open(os.path.join(OUT, "sam3_index.jsonl"))]
    for r in rows:
        if "guaina_tolta" in r:
            continue
        lp = os.path.join(OUT, "lab", r["file"].split(os.sep, 1)[1]); lab = cv2.imread(lp, 0)
        hr = cv2.imread(os.path.join(OUT, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", 0)
        t = P.pulisci_guaina(lab, hr)
        r["guaina_tolta"] = {str(k): v for k, v in t.items()}
        if t:
            cv2.imwrite(lp, lab); cnt = np.bincount(lab.ravel(), minlength=256)
            r["pixel"] = {str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
    open(os.path.join(OUT, "sam3_index.jsonl"), "w").write("\n".join(json.dumps(r) for r in rows) + "\n")
    json.dump({"prova": [SES], "val": [], "escluse": [],
               "regola": "round4 (03/12): seconda prova = giro di prova del 03/12, mai visto da nessun modello"},
              open(os.path.join(HERE, "split_giro0312.json"), "w"), indent=1)
    print("pronta:", len(rows), "immagini")


if __name__ == "__main__":
    passo = sys.argv[1]
    mx = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 400
    {"campiona": campiona, "etichetta": lambda: etichetta(mx), "correggi": correggi}[passo]()
