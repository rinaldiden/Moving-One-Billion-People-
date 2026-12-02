#!/usr/bin/env python3
"""valuta_visuale.py — le immagini internet convertite SEMBRANO nostre? Stesse misure sui nostri fotogrammi veri di #001 e
sulle convertite: luminosita' (media, deviazione, percentili, istogramma), nitidezza (varianza del Laplaciano), rumore,
blocchi 8x8, riga della strada piu' alta (dove finisce il suolo: proxy dell'orizzonte), rapporto vegetazione/strada
(controlla i pesi del grigio), quanta strada c'e' nell'immagine. Piu' un mosaico: righe alterne nostre / convertite, e le
convertite con l'etichetta colorata sopra.
Uso: ~/.asmile_depth_venv/bin/python -I valuta_visuale.py --out <cartella png> [--n 400] [--json <numeri.json>]
"""
import argparse, json, os, random, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import converti_visuale as CV  # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/internet")
ALB, STR = CV.ID["sfondo:alberi"], CV.ID["sfondo:strada"]


def misure(g, lab):
    m = dict(media=float(g.mean()), dev=float(g.std()), p5=float(np.percentile(g, 5)), p95=float(np.percentile(g, 95)),
             lap=CV.nitidezza(g), rumore=float((g.astype(np.float32) - cv2.medianBlur(g, 3)).std()), blocchi=CV.blocchi(g),
             top=CV.strada_alta(lab), suolo=float(np.isin(lab, CV.SUOLO).mean()))
    a, s = lab == ALB, lab == STR
    m["veg_su_strada"] = float(g[a].mean() / max(g[s].mean(), 1)) if a.sum() > 500 and s.sum() > 500 else None
    return m


def riassumi(ms):
    out = {}
    for k in ms[0]:
        v = np.array([m[k] for m in ms if m[k] is not None], float)
        if len(v):
            out[k] = dict(n=len(v), p10=round(float(np.percentile(v, 10)), 3), mediana=round(float(np.median(v)), 3),
                          p90=round(float(np.percentile(v, 90)), 3))
    return out


def colora(lab):
    rng = np.random.default_rng(3); pal = rng.integers(40, 255, (256, 3)).astype(np.uint8); pal[255] = 0
    return pal[lab]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--json", default=None); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rif = CV.Riferimento()
    nostri = []
    for f in rif.file[:a.n]:
        g = cv2.imread(os.path.join(CV.D, f), 0); lab = cv2.imread(os.path.join(CV.D, "lab", f.split(os.sep, 1)[1]), 0)
        nostri.append((f, g, lab))
    idx = [json.loads(l) for l in open(os.path.join(OUT, "indice.jsonl"))]
    random.Random(2).shuffle(idx)
    loro = {}
    for r in idx:
        s = r["sorgente"]
        if len(loro.setdefault(s, [])) < a.n:
            loro[s].append((r["file"], cv2.imread(os.path.join(OUT, "img", r["file"]), 0), cv2.imread(os.path.join(OUT, "lab", r["file"]), 0)))
    numeri = {"nostri_001": riassumi([misure(g, l) for _, g, l in nostri])}
    for s, v in loro.items():
        numeri[f"internet_{s}"] = riassumi([misure(g, l) for _, g, l in v])
    # istogramma medio (16 classi di luminosita')
    def ist(v):
        h = sum(np.bincount(g.ravel() // 16, minlength=16) for _, g, _ in v).astype(float); return [round(x, 3) for x in h / h.sum()]
    numeri["istogramma_16"] = {"nostri_001": ist(nostri), **{f"internet_{s}": ist(v) for s, v in loro.items()}}
    print(json.dumps(numeri, indent=1))
    if a.json:
        json.dump(numeri, open(a.json, "w"), indent=1)
    # mosaico: 4 righe nostre e 4 convertite alternate (3 colonne), poi convertite con etichetta
    tutte = [x for v in loro.values() for x in v]; random.Random(4).shuffle(tutte)
    sc = lambda g: cv2.resize(g, (384, 216), interpolation=cv2.INTER_AREA)
    righe = []
    for i in range(4):
        righe.append(np.hstack([cv2.cvtColor(sc(nostri[3 * i + j][1]), cv2.COLOR_GRAY2BGR) for j in range(3)]))
        righe.append(np.hstack([cv2.cvtColor(sc(tutte[3 * i + j][1]), cv2.COLOR_GRAY2BGR) for j in range(3)]))
    cv2.imwrite(os.path.join(a.out, "mosaico_nostri_vs_internet.png"), np.vstack(righe))
    righe = []
    for i in range(4):
        r = []
        for j in range(3):
            _, g, l = tutte[12 + 3 * i + j]
            b = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR); c = colora(l)
            r.append(cv2.resize(np.where((l != 255)[..., None], (0.55 * b + 0.45 * c).astype(np.uint8), b), (384, 216)))
        righe.append(np.hstack(r))
    cv2.imwrite(os.path.join(a.out, "mosaico_etichette_internet.png"), np.vstack(righe))
    print("mosaici in", a.out)


if __name__ == "__main__":
    main()
