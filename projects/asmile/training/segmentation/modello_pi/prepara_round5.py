#!/usr/bin/env python3
"""prepara_round5.py — dati del ROUND5 (04/12) = dati del round4 (etichette con le regole di Daniele + regola guaina) + le
etichette NUOVE dei giri dopo il round4 (etichetta_round5.py: 02/12 14:43, 15:42, 15:44, prima i fotogrammi vicini agli stop).
Alle nuove si applicano le STESSE regole: correggi_daniele.py (risposte ai casi dubbi: guaina del freno = bici, cordolo incerto,
porfido sotto la bici = strada, linea di stop sopra le strisce = strisce, ...) e la regola guaina sulla maschera di
prepara_round4.py. Le etichette di prova e val NON cambiano (stesse di round4: i numeri restano confrontabili con c1).
Le sessioni di prova del rigioco (03/12 17:13, 17:34) e il giro 03/12 11:42 (seconda prova) restano fuori.
Immagini/hr = link al dataset condiviso (mai toccato); lab/ e indici = copia.
Uso: prepara_round5.py [--da dati_round4] [--a dati_round5]
"""
import argparse, json, os, shutil, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import prepara_round4 as P4          # noqa: E402
from etichetta_round5 import TRENO, MAI   # noqa: E402

PI = os.path.expanduser("~/.asmile_seg_models/pi")
SHARED = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--da", default=os.path.join(PI, "dati_round4")); ap.add_argument("--a", default=os.path.join(PI, "dati_round5"))
    a = ap.parse_args()
    assert not os.path.exists(a.a), f"{a.a} esiste gia'"
    os.makedirs(os.path.join(a.a, "img")); os.makedirs(os.path.join(a.a, "lab"))
    for u in ("asmile-001", "logger02"):
        os.symlink(os.path.join(SHARED, "img", u), os.path.join(a.a, "img", u))
        shutil.copytree(os.path.join(a.da, "lab", u), os.path.join(a.a, "lab", u))
    for k in ("hr", "img_prec", "corridoi.jsonl"):
        os.symlink(os.path.join(SHARED, k), os.path.join(a.a, k))
    shutil.copy(os.path.join(a.da, "sam3_index_extra.jsonl"), a.a)
    vecchie = [json.loads(l) for l in open(os.path.join(a.da, "sam3_index.jsonl"))]
    fatti = {r["file"] for r in vecchie}
    nuove = [json.loads(l) for l in open(os.path.join(SHARED, "sam3_index.jsonl"))]
    nuove = [r for r in nuove if r["sessione"] in TRENO and r["file"] not in fatti]
    assert not any(r["sessione"] in MAI for r in nuove)
    for r in nuove:
        rel = r["file"].split(os.sep, 1)[1]; d = os.path.join(a.a, "lab", os.path.dirname(rel)); os.makedirs(d, exist_ok=True)
        shutil.copy(os.path.join(SHARED, "lab", rel), os.path.join(a.a, "lab", rel))
    # indice: vecchie + nuove (correggi_daniele lavora su tutte; sulle vecchie e' idempotente: le ha gia' avute)
    open(os.path.join(a.a, "sam3_index.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in vecchie + nuove))
    print(f"round5: {len(vecchie)} etichette di round4 + {len(nuove)} nuove ({sorted({r['sessione'] for r in nuove})})", flush=True)
    subprocess.run([sys.executable, "-u", os.path.join(HERE, "correggi_daniele.py")], env=dict(os.environ, ASMILE_SEG_DATI=a.a), check=True)
    # regola guaina solo sulle nuove (le vecchie l'hanno gia' avuta in prepara_round4)
    rows = [json.loads(l) for l in open(os.path.join(a.a, "sam3_index.jsonl"))]
    nn = {r["file"] for r in nuove}; tot, nimg = {}, 0
    for r in rows:
        if r["file"] not in nn:
            continue
        rel = r["file"].split(os.sep, 1)[1]; lp = os.path.join(a.a, "lab", rel)
        lab = cv2.imread(lp, 0); hr = cv2.imread(os.path.join(SHARED, "hr", rel)[:-4] + ".jpg", 0)
        t = P4.pulisci_guaina(lab, hr)
        r["guaina_tolta"] = {str(k): v for k, v in t.items()}
        if t:
            nimg += 1; cv2.imwrite(lp, lab); cnt = np.bincount(lab.ravel(), minlength=256)
            r["pixel"] = {str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
            for k, v in t.items():
                tot[k] = tot.get(k, 0) + v
    open(os.path.join(a.a, "sam3_index.jsonl"), "w").write("".join(json.dumps(r) + "\n" for r in rows))
    print(f"regola guaina sulle nuove: {nimg} immagini toccate, {tot}")
    ss = sum(1 for r in rows if r["file"] in nn and "11" in r["pixel"]); sl = sum(1 for r in rows if r["file"] in nn and "33" in r["pixel"])
    print(f"nuove con cartello stop: {ss}, con linea di stop: {sl}")


if __name__ == "__main__":
    main()
