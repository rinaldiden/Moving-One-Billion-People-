#!/usr/bin/env python3
"""etichetta_stereo_piena.py — etichette di distanza a RISOLUZIONE PIENA per Asmile stereo (Daniele 03/12: "portalo piu' basso,
tra 1 e 2% max"). Le etichette di dataset_distanza_v2 venivano dalla SGBM a MEZZA risoluzione (640x400) ridotta a 256x144:
all'esame del metro la stereo a risoluzione piena fa 1,6%, quella a meta' molto peggio, e Asmile non puo' superare il suo
maestro. Qui, per gli STESSI fotogrammi (img/imgB restano quelli), si rifa' la SGBM a 1280x800 (calib dell'epoca della
sessione, tessitura + bordo della rettifica, controllo sinistra-destra), si ritaglia come l'ingresso e si riduce a 512x288
(la risoluzione dell'ingresso di Asmile) con la media delle disparita' valide di ogni cella (almeno meta' cella con dato).
Uscita: <dati>/dist_piena/ (03/12: con margine ai due lati, vedi sotto) <sessione>/f<frame>.png  uint16 mm, 0 = niente dato (0,5-20 m).
Sessioni in parallelo su piu' processi (CPU; MPS libero per l'allenamento). Riprende da dove era.
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/etichetta_stereo_piena.py [--processi 4]
"""
import argparse, json, os, sys, time
from multiprocessing import Pool
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import etichetta_distanza as ED   # noqa: E402
sys.path.insert(0, os.path.join(ED.ASM, "pi", "autonomous"))
from montaggio import epoca_sessione   # noqa: E402

X0, Y0, CW, CH = 64, 152, 1152, 648
WO, HO = 512, 288
Z_MIN, Z_MAX = 0.5, 20.0
DATI = os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza_v2")


def riduci(d, v):
    """disparita' piena (0 = niente) -> WOxHO: media delle valide per cella, 0 se meno di meta' cella ha dato."""
    s = cv2.resize(np.where(v, d, 0).astype(np.float32), (WO, HO), interpolation=cv2.INTER_AREA)
    n = cv2.resize(v.astype(np.float32), (WO, HO), interpolation=cv2.INTER_AREA)
    return np.where(n >= 0.5, s / np.maximum(n, 1e-6), 0)


def sessione(args):
    n, frames, dati = args
    od = os.path.join(dati, "dist_piena", n); os.makedirs(od, exist_ok=True)
    manca = {i for i in frames if not os.path.exists(os.path.join(od, f"f{i:06d}.png"))}
    r_, l_ = os.path.join(ED.LOG, n + "_right.h264"), os.path.join(ED.LOG, n + "_left.h264")
    if not manca or not (os.path.exists(r_) and os.path.exists(l_)):
        return n, len(frames) - len(manca), "video non sul Mac" if manca else "fatta"
    cv2.setNumThreads(1)
    cfg = ED.carica_config("asmile-001")
    ep = epoca_sessione(os.path.join(ED.LOG, n)); cal = ED.Calib.load(ep["calib"]); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    per = ED.Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=1.0, cy_full=R["P1"][1, 2]); s = per.sgbm
    ultimo, k = max(manca), 0
    for i, (gR, gL) in enumerate(zip(ED.fotogrammi(r_), ED.fotogrammi(l_))):
        if i > ultimo:
            break
        if i not in manca:
            continue
        L = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        # 03/12: MARGINE (P colonne nere) prima della SGBM. Senza, la SGBM non da' nulla nelle prime numDisparities colonne
        # del riferimento (striscia SINISTRA) e il controllo inverso fallisce dove x - d supera W - numDisparities (striscia
        # DESTRA): Asmile non vedeva mai etichette ai due lati (il punto B dell'esame del metro cadeva li').
        P = s.getNumDisparities(); ww = L.shape[1]
        dL = per.disparita_ridotta(cv2.copyMakeBorder(L, 0, 0, P, 0, cv2.BORDER_CONSTANT), cv2.copyMakeBorder(Rr, 0, 0, P, 0, cv2.BORDER_CONSTANT))[:, P:]
        val = per.valida[:, P:] & (dL > 1.0)
        Lp, Rp = cv2.copyMakeBorder(L, 0, 0, 0, P, cv2.BORDER_CONSTANT), cv2.copyMakeBorder(Rr, 0, 0, 0, P, cv2.BORDER_CONSTANT)
        dR = (s.compute(cv2.flip(Rp, 1), cv2.flip(Lp, 1)).astype(np.float32)[:, ::-1] / 16.0)[:, :ww]
        hh = dL.shape[0]; xs = np.clip((np.arange(ww)[None, :] - np.round(dL)).astype(int), 0, ww - 1)
        val &= np.abs(dL - dR[np.arange(hh)[:, None], xs]) <= 1.5
        z = per.fh * B / np.maximum(dL, 1e-3); val &= (z >= Z_MIN) & (z <= Z_MAX)
        dc = riduci(dL[Y0:Y0 + CH, X0:X0 + CW], val[Y0:Y0 + CH, X0:X0 + CW])
        zo = np.where(dc > 0, per.fh * B / np.maximum(dc, 1e-3), 0)
        cv2.imwrite(os.path.join(od, f"f{i:06d}.png"), np.round(zo * 1000).astype(np.uint16)); k += 1
    return n, len(frames) - len(manca) + k, "ok"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dati", default=DATI); ap.add_argument("--processi", type=int, default=4)
    a = ap.parse_args()
    per_s = {}
    for l in open(os.path.join(a.dati, "indice.jsonl")):
        r = json.loads(l); per_s.setdefault(r["sessione"], set()).add(r["frame"])
    t0 = time.time()
    lav = sorted(((n, f, a.dati) for n, f in per_s.items()), key=lambda x: -len(x[1]))
    with Pool(a.processi) as p:
        for n, fatti, stato in p.imap_unordered(sessione, lav):
            print(f"{n}: {fatti}/{len(per_s[n])} {stato} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    print("FINE", flush=True)


if __name__ == "__main__":
    main()
