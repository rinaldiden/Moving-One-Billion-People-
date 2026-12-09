#!/usr/bin/env python3
"""etichetta_stereo_piena.py — etichette di distanza a RISOLUZIONE PIENA per Asmile stereo (Daniele 03/12: "portalo piu' basso,
tra 1 e 2% max"). Le etichette di dataset_distanza_v2 venivano dalla SGBM a MEZZA risoluzione (640x400) ridotta a 256x144:
all'esame del metro la stereo a risoluzione piena fa 1,6%, quella a meta' molto peggio, e Asmile non puo' superare il suo
maestro. Qui, per gli STESSI fotogrammi (img/imgB restano quelli), si rifa' la SGBM a 1280x800 (calib dell'epoca della
sessione, tessitura + bordo della rettifica, controllo sinistra-destra), si ritaglia come l'ingresso e si riduce a 512x288
(la risoluzione dell'ingresso di Asmile) con la media delle disparita' valide di ogni cella (almeno meta' cella con dato).
Uscita: <dati>/dist_piena/ (03/12: con margine ai due lati, vedi sotto) <sessione>/f<frame>.png  uint16 mm, 0 = niente dato (0,5-20 m).
Sessioni in parallelo su piu' processi (CPU; MPS libero per l'allenamento). Riprende da dove era.
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/etichetta_stereo_piena.py [--processi 4] [--pulisci] [--nuovi 700]
--nuovi N: aggiunge fotogrammi da TUTTE le sessioni sul Mac fino a N per sessione (img + imgB + dist_piena + indice).
"""
import argparse, json, os, sys, time
from multiprocessing import Pool
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import etichetta_distanza as ED   # noqa: E402
sys.path.insert(0, os.path.join(ED.ASM, "pi", "autonomous"))
from montaggio import epoca_sessione   # noqa: E402
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice

X0, Y0, CW, CH = 64, 152, 1152, 648
WO, HO = 512, 288
Z_MIN, Z_MAX = 0.5, 20.0
DATI = os.path.expanduser("~/.asmile_seg_models/pi/dataset_distanza_v2")
VICINO_MIN_PX = 200


def riduci(d, v):
    """disparita' piena (0 = niente) -> WOxHO: media delle valide per cella, 0 se meno di meta' cella ha dato."""
    s = cv2.resize(np.where(v, d, 0).astype(np.float32), (WO, HO), interpolation=cv2.INTER_AREA)
    n = cv2.resize(v.astype(np.float32), (WO, HO), interpolation=cv2.INTER_AREA)
    return np.where(n >= 0.5, s / np.maximum(n, 1e-6), 0)


def etichetta(L, Rr, per, B):
    """coppia rettificata a piena risoluzione -> distanza 512x288 (m, 0 = niente) sul ritaglio dell'ingresso di Asmile."""
    s = per.sgbm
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
    return pulisci_vicino(zo)


def pulisci_vicino(zo, z_vicino=2.0, min_px=VICINO_MIN_PX):
    """03/12: sotto i 2 m restano solo le misure che formano un OGGETTO (componente >= min_px pixel a 512x288); i puntini
    sparsi della sera (rumore della SGBM con poca luce) facevano 'vedere' cose a 1 m che non c'erano."""
    m = ((zo > 0) & (zo < z_vicino)).astype(np.uint8)
    if not m.any():
        return zo
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    via = np.isin(lab, [i for i in range(1, n) if st[i, cv2.CC_STAT_AREA] < min_px])
    return np.where(via, 0, zo)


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
    for i, (gR, gL) in enumerate(CS.zip_coppie(r_, l_)):
        if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i > ultimo:
            break
        if i not in manca:
            continue
        L = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        zo = etichetta(L, Rr, per, B)
        cv2.imwrite(os.path.join(od, f"f{i:06d}.png"), np.round(zo * 1000).astype(np.uint16)); k += 1
    return n, len(frames) - len(manca) + k, "ok"


def nuovi(args):
    """(03/12, Daniele: "allenalo con i giri di ieri, con le etichette giuste e da tutte") FOTOGRAMMI NUOVI da una sessione:
    stesse regole di estrai_distanza.py (uno ogni `ogni`, solo se la scena si muove, luce 35-215), fino a `tetto` per sessione
    contando quelli gia' nel dataset. Scrive img (riferimento m1), imgB (altra camera m2), dist_piena; ritorna le righe d'indice."""
    n, gia, dati, ogni, tetto = args
    r_, l_ = ED.video(n, "right"), ED.video(n, "left")
    if not r_ or not l_ or min(os.path.getsize(r_), os.path.getsize(l_)) < 20e6 or len(gia) >= tetto:
        return n, [], "video assente o piccolo" if len(gia) < tetto else "piena"
    ep = epoca_sessione(os.path.join(ED.LOG, n))
    if ep is None or ep["dy"] is None or abs(ep["dy"]) > 2.0:
        return n, [], f"nessuna epoca allineata ({ep and ep['dy']})"
    cv2.setNumThreads(1)
    cfg = ED.carica_config("asmile-001"); cal = ED.Calib.load(ep["calib"]); R = cal.rectify()
    B = float(np.linalg.norm(cal.T)) / (1000.0 if np.linalg.norm(cal.T) > 10 else 1.0)
    per = ED.Percezione(cfg, R["focal_px"], R["P1"][0, 2], B, fattore=1.0, cy_full=R["P1"][1, 2])
    for c in ("img", "imgB", "dist_piena"):
        os.makedirs(os.path.join(dati, c, n), exist_ok=True)
    storia, righe = [], []
    for i, (gR, gL) in enumerate(CS.zip_coppie(r_, l_)):
        if gL is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        small = cv2.resize(gR, (160, 100), interpolation=cv2.INTER_AREA).astype(np.int16)
        storia.append((i, small)); storia = [x for x in storia if x[0] >= i - 6]
        if i % ogni or i in gia or len(storia) < 6 or float(np.abs(small - storia[0][1]).mean()) < 2.0:
            continue
        L = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); crop = L[Y0:Y0 + CH, X0:X0 + CW]
        if not 35 <= float(crop.mean()) <= 215:
            continue
        Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        zo = etichetta(L, Rr, per, B)
        if (zo > 0).mean() < 0.05:
            continue
        f = f"f{i:06d}.png"
        cv2.imwrite(os.path.join(dati, "img", n, f), cv2.resize(crop, (WO, HO), interpolation=cv2.INTER_AREA))
        cv2.imwrite(os.path.join(dati, "imgB", n, f), cv2.resize(Rr[Y0:Y0 + CH, X0:X0 + CW], (WO, HO), interpolation=cv2.INTER_AREA))
        cv2.imwrite(os.path.join(dati, "dist_piena", n, f), np.round(zo * 1000).astype(np.uint16))
        righe.append(dict(file=os.path.join(n, f), sessione=n, frame=i, validi=round(float((zo > 0).mean()), 3), fonte="v3_03/12"))
        if len(gia) + len(righe) >= tetto:
            break
    return n, righe, "ok"


def pulisci_esistenti(dati):
    """applica pulisci_vicino alle etichette dist_piena gia' scritte (prima della regola del 03/12)."""
    k = 0
    for r, _, fs in os.walk(os.path.join(dati, "dist_piena")):
        for f in fs:
            p = os.path.join(r, f); z = cv2.imread(p, -1).astype(np.float32) / 1000.0; zp = pulisci_vicino(z)
            if (zp != z).any():
                cv2.imwrite(p, np.round(zp * 1000).astype(np.uint16)); k += 1
    print(f"pulizia vicino: {k} etichette ritoccate", flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--dati", default=DATI); ap.add_argument("--processi", type=int, default=4)
    ap.add_argument("--nuovi", type=int, default=0, help="tetto di fotogrammi per sessione: aggiunge fotogrammi nuovi da tutte le sessioni")
    ap.add_argument("--ogni", type=int, default=7); ap.add_argument("--pulisci", action="store_true")
    a = ap.parse_args()
    if a.pulisci:
        pulisci_esistenti(a.dati)
    per_s = {}
    for l in open(os.path.join(a.dati, "indice.jsonl")):
        r = json.loads(l); per_s.setdefault(r["sessione"], set()).add(r["frame"])
    t0 = time.time()
    lav = sorted(((n, f, a.dati) for n, f in per_s.items()), key=lambda x: -len(x[1]))
    with Pool(a.processi) as p:
        for n, fatti, stato in p.imap_unordered(sessione, lav):
            print(f"{n}: {fatti}/{len(per_s[n])} {stato} ({(time.time() - t0) / 60:.1f} min)", flush=True)
    if a.nuovi:
        import glob
        sess = sorted({os.path.basename(p)[:-len("_right.h264")] for p in glob.glob(os.path.join(ED.LOG, "session_*_right.h264"))}
                      | {os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ED.LOG, "session_*", "video_right.h264"))})
        sp_f = os.path.join(HERE, "split_distanza.json"); sp = json.load(open(sp_f)); sp_seg = json.load(open(os.path.join(HERE, "split.json")))
        ind = open(os.path.join(a.dati, "indice.jsonl"), "a"); tot = 0
        with Pool(a.processi) as p:
            for n, righe, stato in p.imap_unordered(nuovi, [(n, per_s.get(n, set()), a.dati, a.ogni, a.nuovi) for n in sess]):
                for r in righe:
                    ind.write(json.dumps(r) + "\n")
                ind.flush(); tot += len(righe)
                if righe and not any(n in sp[k] for k in ("train", "val", "prova")):   # stessa regola di estrai_distanza.py
                    k = "prova" if (n.startswith("session_20261201") or n in sp_seg["prova"]) else "val" if n.startswith("session_20261129") else "train"
                    sp[k].append(n); json.dump(sp, open(sp_f, "w"), indent=1)
                print(f"{n}: +{len(righe)} {stato} ({(time.time() - t0) / 60:.1f} min)", flush=True)
        print(f"nuovi: {tot}", flush=True)
    print("FINE", flush=True)


if __name__ == "__main__":
    main()
