#!/usr/bin/env python3
"""valuta_onnx.py — misura uno o piu' modelli ONNX del Pi (fp32 / int8) sulle sessioni di PROVA, con le stesse metriche
di train.py (metriche.py: IoU per le 61 classi e per le 12 macro, ritaglio intero e corridoio+margine) e l'ACCORDO
pixel di ogni modello col primo della lista (di solito il fp32 dello stesso giro: misura cosa perde l'int8).
Gira solo su CPU (onnxruntime): niente MPS, si puo' lanciare mentre un allenamento usa la GPU.
Dati e split: come train.py (ASMILE_SEG_DATI / ASMILE_SEG_SPLIT; round3: prepara_round3.py).
BORDI (Daniele 03/12, 'bordi definiti come il maestro'): Boundary IoU (Cheng et al., CVPR 2021) per classe e per macro,
con banda d = 3 px a 512x288: per ogni classe la fascia interna di larghezza d lungo il contorno, nella verita' (SAM 3)
e nella predizione; IoU delle due fasce, sommate su tutte le immagini. Il bordo dell'immagine non conta come contorno,
i pixel 'ignora' (255) sono fuori. Una macchia giusta 'in media' ma coi bordi sbagliati prende IoU alto e Boundary IoU basso.
Uso: valuta_onnx.py --out <file.json> a_fp32.onnx [b_int8.onnx ...] [--ms]
"""
import argparse, json, os, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import train as T  # noqa: E402
import metriche  # noqa: E402


def righe_prova():
    _, rows = T.carica_indice(0.05)
    sp = json.load(open(T.SPLIT))
    esc = set(sp.get("escluse", []))
    return [r for r in rows if r["sessione"] in sp["prova"] and r["sessione"] not in esc]


def leggi(r, w, h):
    img = cv2.imread(os.path.join(T.D, r["file"]), 0)
    if img.shape[1] != w or img.shape[0] != h:
        img = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
    return img.astype(np.float32)[None, None]


PER_IMMAGINE = None     # lista: valuta() ci aggiunge tp/fn/fp/bordi per immagine (--per-immagine)
D_BORDO = 3
_K = cv2.getStructuringElement(cv2.MORPH_RECT, (2 * D_BORDO + 1, 2 * D_BORDO + 1))


def fascia(m):
    """fascia interna di larghezza D_BORDO lungo il contorno della maschera (il bordo dell'immagine non e' contorno)."""
    m8 = m.astype(np.uint8)
    er = cv2.erode(m8, _K, borderType=cv2.BORDER_CONSTANT, borderValue=1)
    return (m8 > 0) & (er == 0)


def accumula_bordi(y, p, valid, n, inter, unione):
    for c in np.union1d(np.unique(y[valid]), np.unique(p[valid])):
        c = int(c)
        if c >= n:
            continue
        g = fascia(y == c) & valid; q = fascia(p == c) & valid
        inter[c] += int((g & q).sum()); unione[c] += int((g | q).sum())


def biou(inter, unione, nomi):
    per = {nomi[i]: (round(float(inter[i] / unione[i]), 4) if unione[i] > 0 else None) for i in range(len(nomi))}
    v = [x for x in per.values() if x is not None]
    return dict(media=float(np.mean(v)) if v else 0.0, per_classe=per)


def valuta(sess, rows, w, h, rif=None):
    """confusione per classe (intero + corridoio) e predizioni (per l'accordo col riferimento)."""
    nc = len(T.CL); nomi = [v["chiave"] for v in T.CL]
    ml = json.load(open(os.path.join(HERE, "macro_avoid.json"))); mn = ml["macro"]
    i2m = np.array([ml["id_a_macro"][str(i)] for i in range(nc)])
    cm = np.zeros((nc, nc), np.int64); cmc = np.zeros((nc, nc), np.int64); cor = metriche.corridoi(T.D)
    preds, acc = [], []
    bi, bu = np.zeros(nc, np.int64), np.zeros(nc, np.int64); mbi, mbu = np.zeros(len(mn), np.int64), np.zeros(len(mn), np.int64)
    for k, r in enumerate(rows):
        y = metriche.leggi_lab(T.D, r)
        p = sess.run(None, {"gray": leggi(r, w, h)})[0][0]
        preds.append(p)
        if rif is not None:
            acc.append(float((p == rif[k]).mean()))
        if p.shape != y.shape:
            p = cv2.resize(p, (y.shape[1], y.shape[0]), interpolation=cv2.INTER_NEAREST)
        m = y != 255
        ci = np.bincount(y[m].astype(np.int64) * nc + p[m].astype(np.int64), minlength=nc * nc).reshape(nc, nc)
        cm += ci
        b0i, b0u, mb0i, mb0u = bi.copy(), bu.copy(), mbi.copy(), mbu.copy()
        accumula_bordi(y, p, m, nc, bi, bu)
        ym = np.where(m, i2m[np.minimum(y, nc - 1)], 255); pm_ = i2m[np.minimum(p, nc - 1)]
        accumula_bordi(ym, pm_, m, len(mn), mbi, mbu)
        if PER_IMMAGINE is not None:            # round4: conteggi per immagine -> intervalli bootstrap (confronta_round4.py)
            cmi = np.zeros((len(mn), len(mn)), np.int64)
            np.add.at(cmi, (i2m[:, None].repeat(nc, 1), i2m[None, :].repeat(nc, 0)), ci)
            tp, tpm = np.diag(ci), np.diag(cmi)
            PER_IMMAGINE.append(dict(file=r["file"], sessione=r["sessione"],
                                     cl=np.stack([tp, ci.sum(1) - tp, ci.sum(0) - tp, bi - b0i, bu - b0u]).astype(np.int32),
                                     ma=np.stack([tpm, cmi.sum(1) - tpm, cmi.sum(0) - tpm, mbi - mb0i, mbu - mb0u]).astype(np.int32)))
        if r["file"] in cor:
            pm = np.zeros_like(y, np.uint8); cv2.fillPoly(pm, [np.array(cor[r["file"]], np.int32)], 1)
            mm = m & (pm > 0)
            cmc += np.bincount(y[mm].astype(np.int64) * nc + p[mm].astype(np.int64), minlength=nc * nc).reshape(nc, nc)

    def con_macro(c):
        out = metriche.iou_da_conf(c, nomi)
        cmm = np.zeros((len(mn), len(mn)), np.int64)
        np.add.at(cmm, (i2m[:, None].repeat(nc, 1), i2m[None, :].repeat(nc, 0)), c)
        out["macro"] = metriche.iou_da_conf(cmm, mn)
        out.pop("pixel_veri", None)
        return out
    res = con_macro(cm); res["corridoio"] = con_macro(cmc); res["n_immagini"] = len(rows)
    res["confusione"] = cm.tolist()          # round4: righe = verita', colonne = predetto (tombino->buca, persona->palo...)
    res["bordi"] = biou(bi, bu, nomi); res["bordi"]["d_px"] = D_BORDO; res["bordi"]["macro"] = biou(mbi, mbu, mn)
    if acc:
        res["accordo_pixel_col_primo"] = round(float(np.mean(acc)), 4)
    return res, preds


def tempo(sess, x, thr):
    for _ in range(5):
        sess.run(None, {"gray": x})
    t = []
    for _ in range(40):
        t0 = time.perf_counter(); sess.run(None, {"gray": x}); t.append((time.perf_counter() - t0) * 1000)
    return dict(thread=thr, p50=round(float(np.percentile(t, 50)), 1), p95=round(float(np.percentile(t, 95)), 1))


def main():
    import onnxruntime as ort
    ap = argparse.ArgumentParser(); ap.add_argument("modelli", nargs="+"); ap.add_argument("--out", required=True)
    ap.add_argument("--ms", action="store_true", help="misura anche i ms sul Mac (CPU, 2 e 4 thread)")
    ap.add_argument("--w", type=int, default=512); ap.add_argument("--h", type=int, default=288)
    ap.add_argument("--per-immagine", action="store_true",
                    help="salva anche <out>.npz con tp/fn/fp/bordi per immagine e classe (bootstrap in confronta_round4.py)")
    a = ap.parse_args()
    global PER_IMMAGINE
    npz = {}
    rows = righe_prova(); unita = sorted({r["unita"] for r in rows})
    out = dict(dati=T.D, split=T.SPLIT, n_prova={u: sum(r["unita"] == u for r in rows) for u in unita}, modelli={})
    rif = {}
    for i, mp in enumerate(a.modelli):
        so = ort.SessionOptions(); so.intra_op_num_threads = 4
        s = ort.InferenceSession(mp, so, providers=["CPUExecutionProvider"])
        rm = dict(mb=round(os.path.getsize(mp) / 1e6, 1))
        for u in unita:
            ru = [r for r in rows if r["unita"] == u]
            PER_IMMAGINE = [] if a.per_immagine else None
            res, preds = valuta(s, ru, a.w, a.h, rif.get(u))
            if PER_IMMAGINE:
                b = os.path.basename(mp)
                npz[f"{b}|{u}|cl"] = np.stack([x["cl"] for x in PER_IMMAGINE])
                npz[f"{b}|{u}|ma"] = np.stack([x["ma"] for x in PER_IMMAGINE])
                npz[f"{b}|{u}|sessione"] = np.array([x["sessione"] for x in PER_IMMAGINE])
                npz[f"{b}|{u}|file"] = np.array([x["file"] for x in PER_IMMAGINE])
            if i == 0:
                rif[u] = preds
            rm[f"prova_{u}"] = res
        if a.ms:
            x = leggi(rows[0], a.w, a.h); rm["ms_mac_cpu"] = []
            for thr in (2, 4):
                so = ort.SessionOptions(); so.intra_op_num_threads = thr
                rm["ms_mac_cpu"].append(tempo(ort.InferenceSession(mp, so, providers=["CPUExecutionProvider"]), x, thr))
        out["modelli"][mp] = rm
        p = rm.get("prova_asmile-001", {})
        print(f"{os.path.basename(mp)}: 61cl {p.get('miou_presenti', 0):.4f} macro {p.get('macro', {}).get('miou_presenti', 0):.4f}"
              f" bordi macro {p.get('bordi', {}).get('macro', {}).get('media', 0):.4f}"
              f" accordo {p.get('accordo_pixel_col_primo', 1.0)} ms {rm.get('ms_mac_cpu')}", flush=True)
    json.dump(out, open(a.out, "w"), indent=1)
    if npz:
        np.savez_compressed(a.out[:-5] + ".npz" if a.out.endswith(".json") else a.out + ".npz", **npz)


if __name__ == "__main__":
    main()
