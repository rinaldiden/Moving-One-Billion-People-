#!/usr/bin/env python3
"""bordi_etichetta_hr.py — etichette SAM 3 a RISOLUZIONE PIENA (ritaglio 1152x648) per misurare e allenare i BORDI
(Daniele 06/12: "miglioriamo piu' possibile i bordi netti dei segmenti, senza perdere ms").

Le etichette in uso (etichetta_sam3.py) nascono a 1152x648 ma vengono salvate a 512x288 col NEAREST: la risoluzione piena
non e' mai stata salvata. Qui si rifa' SAM 3 (stesse frasi, stesse regole: etichetta() e dipingi() importate) e si salva
l'etichetta a 1152x648 (uint8, 255 = ignora), senza toccare il dataset in uso.

Insiemi (in quest'ordine, riprende da dove era rimasto):
  fisso   test fisso di confronta.py (prova asmile-001 di split_round3), 1 fotogramma su 3
  vero    test vero della copia veloce (test_vero.indice), 1 su 4
  train   train di round4 c1 (stesse sessioni, #001 e logger02), 1 su --train-ogni (solo per le prove di allenamento)
Uscite: ~/.asmile_seg_models/pi/bordi/hr_lab/<insieme>/<file>.png  +  indice.jsonl (file, insieme, sorgenti, accordo col
512x288 in uso dopo il NEAREST = controllo che SAM 3 rifatto sia lo stesso).
SAM 3: lucchetto comune coda_maestro/.lock (mai due SAM 3 insieme). Uso:
  nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/bordi_etichetta_hr.py [--insiemi fisso,vero,train]
"""
import argparse, gc, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PI = os.path.expanduser("~/.asmile_seg_models/pi")
os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4"))
os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(HERE, "split_round3.json"))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "copia_veloce"))
OUT = os.path.join(PI, "bordi", "hr_lab")
D4 = os.environ["ASMILE_SEG_DATI"]


def elenco(insiemi, train_ogni):
    import train as T
    import test_vero as TV
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"]))
    _, rows = T.carica_indice(0.05)
    out = []
    if "fisso" in insiemi:
        te = [r for r in rows if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
        for r in te[::3]:
            rel = r["file"].split(os.sep, 1)[1]
            out.append(dict(insieme="fisso", file=r["file"], hr=os.path.join(D4, "hr", rel)[:-4] + ".jpg",
                            lab512=os.path.join(D4, "lab", rel), unita=r["unita"]))
    if "vero" in insiemi:
        for r in TV.indice()[::4]:
            out.append(dict(insieme="vero", file=r["file"], hr=TV.hr_di(r), lab512=r["lab"], unita="asmile-001", quando=r["quando"]))
    if "train" in insiemi:
        esc = set(sp.get("escluse", [])) | {"session_20261203_114254"}
        tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in esc]
        # a passate: prima 1 su (4*ogni) di ogni sessione, poi il resto, cosi' un'interruzione lascia un sottoinsieme bilanciato
        tr = tr[::train_ogni]
        tr = sorted(enumerate(tr), key=lambda kr: (kr[0] % 4, kr[0]))
        for _, r in tr:
            rel = r["file"].split(os.sep, 1)[1]
            out.append(dict(insieme="train", file=r["file"], hr=os.path.join(D4, "hr", rel)[:-4] + ".jpg",
                            lab512=os.path.join(D4, "lab", rel), unita=r["unita"]))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--insiemi", default="fisso,vero"); ap.add_argument("--train-ogni", type=int, default=3)
    ap.add_argument("--max", type=int, default=10 ** 9); ap.add_argument("--device", default="mps")
    a = ap.parse_args()
    import etichetta_sam3 as E
    todo = elenco(a.insiemi.split(","), a.train_ogni)
    os.makedirs(OUT, exist_ok=True)
    ip = os.path.join(OUT, "indice.jsonl")
    done = {(json.loads(l)["insieme"], json.loads(l)["file"]) for l in open(ip)} if os.path.exists(ip) else set()
    todo = [t for t in todo if (t["insieme"], t["file"]) not in done and os.path.exists(t["hr"])][:a.max]
    print(f"{len(todo)} da fare ({len(done)} gia' fatti)", flush=True)
    if not todo:
        return
    import fcntl
    lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
    print("aspetto il lucchetto SAM 3 (coda_maestro/.lock)...", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
    from ultralytics.models.sam import SAM3SemanticPredictor
    import torch
    pred = SAM3SemanticPredictor(overrides=dict(conf=0.30, task="segment", mode="predict", model=os.path.join(E.MODELS, "sam3.pt"),
                                                device=a.device, verbose=False, save=False, show=False))
    fo = open(ip, "a"); t0 = time.time()
    for n, t in enumerate(todo, 1):
        img = cv2.imread(t["hr"], 0)
        if img is None:
            continue
        dets = E.etichetta(pred, img)
        lab, _ = E.dipingi(dets, *img.shape, img=img, orizzonte=E.ORIZZ.get(t["unita"], 0.3) * img.shape[0])
        rel = t["file"].split(os.sep, 1)[1]
        lp = os.path.join(OUT, t["insieme"], rel); os.makedirs(os.path.dirname(lp), exist_ok=True)
        cv2.imwrite(lp, lab)
        acc = None
        l5 = cv2.imread(t["lab512"], 0)
        if l5 is not None:
            ln = cv2.resize(lab, (l5.shape[1], l5.shape[0]), interpolation=cv2.INTER_NEAREST)
            v = (l5 != 255) & (ln != 255)
            acc = round(float((ln[v] == l5[v]).mean()), 4) if v.any() else None
        fo.write(json.dumps(dict(insieme=t["insieme"], file=t["file"], lab=lp, hr=t["hr"], lab512=t["lab512"], unita=t["unita"],
                                 quando=t.get("quando"), accordo_512=acc)) + "\n"); fo.flush()
        if n % 25 == 0:
            gc.collect(); torch.mps.empty_cache()
            el = time.time() - t0
            print(f"{n}/{len(todo)}  {el / n:.2f} s/img  restano {(len(todo) - n) * el / n / 3600:.2f} h", flush=True)
    print("FATTO", len(todo), "in", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
