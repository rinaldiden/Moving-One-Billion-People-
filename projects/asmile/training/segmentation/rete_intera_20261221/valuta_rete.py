#!/usr/bin/env python3
"""valuta_rete.py — esame della RETE INTERA nuova contro Asmile in uso (21/12 sera). Stessi fotogrammi, stesso ingresso di bordo.
Gruppi: esame_parco (parchetto 21/12 430-660 s), esame (16/12 17:00 e 19/12 notte, separati), controllo.
Misure (contro il MAESTRO a 61 classi di prepara_set.py, 255 esclusi):
  - IoU per classe e mIoU (classi con >= 2 000 px di etichetta nel gruppo); gruppi di SICUREZZA (persona, veicolo, bici, palo,
    albero, muri, cordolo, marciapiede, strisce, linea di stop, semaforo);
  - rumore: bootstrap a blocchi di 60 s (300 ricampionamenti) della DIFFERENZA nuova - in uso: "peggiore oltre il rumore" =
    differenza < 0 con l'intervallo al 95% tutto sotto zero E calo > 0,02;
  - cordolo nel parchetto: somiglianza al maestro (IoU con maestro E stereo), pezzi visti, cordoli inventati davanti (come
    testa_cordoli/cordoli_testa.valuta);
  - ostacoli inventati nel corridoio davanti: fotogrammi con >= 300 px di cosa/ostacolo dove il maestro dice suolo guidabile.
Uso: valuta_rete.py <onnx_nuovo> [<onnx_in_uso>] [--out f.json]"""
import argparse, json, os, sys
import numpy as np, cv2, onnxruntime as ort
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import prepara_set as P
T = P.T
SICUREZZA = {"persona": (0, 1, 58), "veicolo": (3, 4, 5, 6, 7, 8, 57), "bici": (2,), "palo": (15, 16, 38, 59), "albero": (48,),
             "muri": (50,), "cordolo": (46,), "marciapiede": (45,), "strisce": (44,), "linea di stop": (33,), "semaforo": (13,)}
SUOLO = (43, 44, 45, 52, 54, 32, 33, 40)
OSTACOLO = tuple(range(0, 32)) + (37, 38, 39, 41, 42, 49, 50, 55, 57, 58, 59, 60)
NC = 61
# MACRO-classi (21/12, scritto prima di guardare la rete nuova): il maestro chiama 'veicolo'/'persona' (sfondo) quello che le
# 61 classi chiamano auto/furgone/persona; la mIoU si conta anche per macro-classe, cosi' una convenzione diversa non pesa.
MACRO = {"persona": (0, 1, 58), "veicolo": (3, 4, 5, 6, 7, 8, 57), "bici": (2,), "palo": (15, 16, 38, 59), "cartello": (11, 12),
         "semaforo": (13,), "albero": (48,), "muri_edifici": (49, 50, 37, 39, 41, 25, 26), "recinzioni": (17, 22, 23, 24, 27, 28, 29, 55),
         "strada": (43, 52, 53, 30), "marciapiede": (45,), "cordolo": (46, 31), "prato": (47, 42), "cielo": (51,), "strisce": (44,),
         "linea di stop": (33,), "segnaletica": (32, 40, 54), "arredo": (14, 18, 19, 20, 21, 60), "animali": (9, 10, 34, 35, 36, 56)}


def sess(p):
    so = ort.SessionOptions(); so.intra_op_num_threads = 3
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def confusione(pred, lab):
    """matrice (etichetta, previsione) 61x61 sui pixel etichettati."""
    v = lab != 255
    return np.bincount(lab[v].astype(np.int64) * NC + pred[v].astype(np.int64), minlength=NC * NC).reshape(NC, NC)


def iou_gruppo(C, ids):
    ids = list(ids); I = C[np.ix_(ids, ids)].sum(); B = C[ids].sum(); A = C[:, ids].sum()
    return I, A + B - I, B


def cordolo_stats(pred46, lc, m2):
    """come cordoli_testa.valuta: pezzi visti, inventati davanti, IoU contro maestro E stereo."""
    pezzi = visti = 0
    nk, L = cv2.connectedComponents((lc == 1).astype(np.uint8), connectivity=8)
    pd = cv2.dilate(pred46.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    for i in range(1, nk):
        mm = L == i
        if mm.sum() >= 30:
            pezzi += 1; visti += int((pd & mm).sum() >= 0.3 * mm.sum())
    lontano = cv2.dilate((lc == 1).astype(np.uint8), np.ones((31, 31), np.uint8)) == 0
    inv = int((pred46 & (lc == 0) & T.COR & lontano).sum() >= 150)
    Tm = (m2 == 3) & (lc == 1); ok = lc != 255
    return pezzi, visti, inv, int((pred46 & Tm).sum()), int((pred46 & ~Tm & ok).sum()), int((~pred46 & Tm).sum())


def esamina(modelli, gruppi=("esame_parco", "esame", "controllo")):
    R = [json.loads(l) for l in open(P.OUT + "set.jsonl")]
    S = {k: sess(p) for k, p in modelli.items()}
    out = {}
    for g in gruppi:
        rr = [r for r in R if r["insieme"] == g]
        sottogruppi = {g: rr} if g != "esame" else {s: [r for r in rr if r["sessione"] == s] for s in P.ESAME}
        for gn, rows in sottogruppi.items():
            acc = {k: dict(blocchi={}, cord=np.zeros(6, np.int64), ost=0, n=0) for k in S}
            for r in rows:
                z = np.load(f"{T.CACHE}{r['sessione']}/f{r['frame']:06d}.npz"); lab = cv2.imread(os.path.join(P.OUT, "lab", r["file"][4:]), 0)
                lc = cv2.imread(f"{T.BASE}lab/{r['sessione']}/f{r['frame']:06d}.png", 0)
                blk = int(r["t"] // 60)
                suolo = np.isin(lab, SUOLO) & T.COR
                for k, s in S.items():
                    pred = s.run(None, {"gray": z["rif"].astype(np.float32)[None, None]})[0].reshape(288, 512)
                    b = acc[k]["blocchi"].setdefault(blk, np.zeros((NC, NC), np.int64))
                    b += confusione(pred, lab)
                    if lc is not None:
                        acc[k]["cord"] += np.array(cordolo_stats(pred == 46, lc, z["m2f"]))
                    acc[k]["ost"] += int((np.isin(pred, OSTACOLO) & suolo).sum() >= 300); acc[k]["n"] += 1
            out[gn] = riassumi(acc)
            print(gn, json.dumps({k: {x: v[x] for x in ("miou", "miou_macro", "sicurezza", "cordolo", "ostacoli_inventati", "n")} for k, v in out[gn].items()
                                  if k != "differenze"}, ensure_ascii=False), flush=True)
            if "differenze" in out[gn]:
                print("  differenze", json.dumps(out[gn]["differenze"], ensure_ascii=False), flush=True)
    return out


def riassumi(acc):
    res = {}
    nomi = list(acc)
    keys = sorted(acc[nomi[0]]["blocchi"])
    Ct = sum(acc[nomi[0]]["blocchi"][k] for k in keys)
    classi = [c for c in range(NC) if Ct[c].sum() >= 2000]
    macro = [n for n, ids in MACRO.items() if Ct[list(ids)].sum() >= 2000]
    sic_ok = {n: Ct[list(ids)].sum() >= 2000 for n, ids in SICUREZZA.items()}
    def misure(bl, ks):
        C = sum(bl[k] for k in ks)
        iou = {c: iou_gruppo(C, (c,)) for c in classi}
        ic = [I / U for I, U, _ in iou.values() if U > 0]
        im = [I / U for I, U, _ in (iou_gruppo(C, MACRO[n]) for n in macro) if U > 0]
        sic = {}
        for n, ids in SICUREZZA.items():
            I, U, _ = iou_gruppo(C, ids); sic[n] = float(I / U) if sic_ok[n] and U > 0 else None
        return (float(np.mean(ic)) if ic else None), (float(np.mean(im)) if im else None), sic, {c: (I / U if U else None) for c, (I, U, _) in iou.items()}
    for k in nomi:
        m, mm, sic, iou = misure(acc[k]["blocchi"], keys)
        c = acc[k]["cord"]
        res[k] = dict(miou=round(m, 4) if m is not None else None, miou_macro=round(mm, 4) if mm is not None else None,
                      sicurezza={a: (round(b, 4) if b is not None else None) for a, b in sic.items()},
                      per_classe={str(cl): (round(float(v), 4) if v is not None else None) for cl, v in iou.items()},
                      cordolo=dict(pezzi=round(c[1] / max(c[0], 1), 3), n_pezzi=int(c[0]), inventati=int(c[2]),
                                   iou_maestro=round(c[3] / max(c[3] + c[4] + c[5], 1), 3)),
                      ostacoli_inventati=acc[k]["ost"], n=acc[k]["n"])
    if len(nomi) == 2:                                                       # bootstrap a blocchi della differenza nuovo - in uso
        a, b = nomi; rng = np.random.RandomState(0); dm = []; dmm = []; ds = {n: [] for n in SICUREZZA}
        for _ in range(300):
            ks = [keys[i] for i in rng.randint(0, len(keys), len(keys))]
            ma, mma, sa, _ = misure(acc[a]["blocchi"], ks); mb, mmb, sb, _ = misure(acc[b]["blocchi"], ks)
            if ma is not None and mb is not None:
                dm.append(ma - mb); dmm.append(mma - mmb)
            for n in SICUREZZA:
                if sa[n] is not None and sb[n] is not None:
                    ds[n].append(sa[n] - sb[n])
        q = lambda x: [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)] if len(x) else None
        res["differenze"] = dict(nome=f"{a} - {b}", miou=q(dm), miou_macro=q(dmm), sicurezza={n: q(v) for n, v in ds.items()})
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("nuovo"); ap.add_argument("in_uso", nargs="?", default=T.IN_USO); ap.add_argument("--out")
    a = ap.parse_args()
    r = esamina({"nuova": a.nuovo, "in_uso": a.in_uso})
    if a.out:
        json.dump(r, open(a.out, "w"), indent=1, ensure_ascii=False)
