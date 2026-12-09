#!/usr/bin/env python3
"""coppie_fusa.py — asmile-bordo-snello 09/12: coppie stereo + distanza a risoluzione piena per la VISIONE FUSA (fase A), dai
.h264 grezzi tornati da TeraBox. Usa la funzione `nuovi` di etichetta_stereo_piena.py (stesse regole: uno ogni N, scena che si
muove, luce 35-215, SGBM a 1280x800 con controllo sinistra-destra, calib dell'epoca) ma scrive SOLO nella mia cartella
(~/.asmile_seg_models/pi/bordo_snello/fusa_dati): NON tocca dataset_distanza_v2, il suo indice ne' split_distanza.json del repo.
CPU (2 processi), MPS libero. Uso: coppie_fusa.py [sessione ...] [--ogni 7] [--tetto 400]"""
import argparse, json, os, sys, time
from multiprocessing import Pool

QUI = os.path.dirname(os.path.abspath(__file__))
MP = os.path.normpath(os.path.join(QUI, "../../../training/segmentation/modello_pi")); sys.path.insert(0, MP)
import etichetta_stereo_piena as ESP  # noqa: E402

DATI = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/fusa_dati")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("sessioni", nargs="*", default=["session_20261207_165941", "session_20261207_171444"])
    ap.add_argument("--ogni", type=int, default=7); ap.add_argument("--tetto", type=int, default=400)
    a = ap.parse_args()
    os.makedirs(DATI, exist_ok=True); ind = os.path.join(DATI, "indice.jsonl")
    gia = {}
    if os.path.exists(ind):
        for l in open(ind):
            r = json.loads(l); gia.setdefault(r["sessione"], set()).add(r["frame"])
    t0 = time.time()
    with Pool(min(2, len(a.sessioni))) as p, open(ind, "a") as f:
        for n, righe, stato in p.imap_unordered(ESP.nuovi, [(n, gia.get(n, set()), DATI, a.ogni, a.tetto) for n in a.sessioni]):
            for r in righe:
                f.write(json.dumps(r) + "\n")
            f.flush()
            print(f"{n}: +{len(righe)} {stato} ({(time.time() - t0) / 60:.1f} min)", flush=True)
