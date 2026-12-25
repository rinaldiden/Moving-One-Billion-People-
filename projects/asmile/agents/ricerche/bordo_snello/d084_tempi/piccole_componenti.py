"""D084 (VETO di asmile-bordo-misura 24/12, punto 3): la coda144 perde le cose PICCOLE? Su 7 giri di #001 (i 7 con piu'
fotogrammi etichettati da SAM 3 nel set round4, fino a 200 fotogrammi a giro, a passo fisso) conta per classe le componenti
connesse viste dalla seg in uso e cosa diventano con la coda144:
  presa  = >= 30% dei suoi pixel ha la stessa classe nella coda144 e la componente coda144 che la copre ne copre solo lei;
  fusa   = presa, ma la componente coda144 che la copre copre anche un'altra componente in uso della stessa classe (2 -> 1);
  persa  = < 30% dei pixel con la stessa classe nella coda144.
Ogni persa si confronta con l'etichetta SAM 3: 'vera' se >= 30% dei suoi pixel sono quella classe nell'etichetta, altrimenti
'falsa' (la seg in uso la vedeva per sbaglio). Conta anche le componenti nuove della coda144 (non coperte da quelle in uso).
Classi: persona (cose:person, cose:child, sfondo:persona), palo (cose:pole, sfondo:palo_cartello, cose:street lamp),
paracarro (cose:bollard), cordolo (sfondo:cordolo). Taglie in pixel a 512x288: < 80, 80-400, > 400.
Uso: ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=.../split_round3.json python piccole_componenti.py
     <in_uso.onnx> <coda144.onnx> --out <json>"""
import argparse, collections, json, os, sys
import numpy as np, cv2, onnxruntime as ort

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "..", "..", "..", "training", "segmentation", "modello_pi"))
import train as T  # noqa: E402
import metriche  # noqa: E402

GRUPPI = {"persona": ["cose:person", "cose:child", "sfondo:persona"], "palo": ["cose:pole", "sfondo:palo_cartello", "cose:street lamp"],
          "paracarro": ["cose:bollard"], "cordolo": ["sfondo:cordolo"]}
TAGLIE = ((0, 80, "<80"), (80, 400, "80-400"), (400, 10 ** 9, ">400"))


def taglia(n):
    return next(t for a, b, t in TAGLIE if a <= n < b)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("uso"); ap.add_argument("coda"); ap.add_argument("--out", required=True)
    ap.add_argument("--giri", type=int, default=7); ap.add_argument("--per_giro", type=int, default=200); a = ap.parse_args()
    nomi = [v["chiave"] for v in T.CL]; idx = {g: [nomi.index(c) for c in cs if c in nomi] for g, cs in GRUPPI.items()}
    _, rows = T.carica_indice(0.05)
    c = collections.Counter(r["sessione"] for r in rows if r["unita"] == "asmile-001")
    giri = [s for s, _ in c.most_common(a.giri)]
    so = ort.SessionOptions(); so.intra_op_num_threads = 4
    S = [ort.InferenceSession(p, so, providers=["CPUExecutionProvider"]) for p in (a.uso, a.coda)]
    R = {g: {t: collections.Counter() for _, _, t in TAGLIE} for g in GRUPPI}
    per_giro = {}
    for s in giri:
        rs = sorted([r for r in rows if r["sessione"] == s], key=lambda r: r["file"])
        rs = rs[::max(1, len(rs) // a.per_giro)][:a.per_giro]
        pg = {g: collections.Counter() for g in GRUPPI}
        for r in rs:
            img = cv2.imread(os.path.join(T.D, r["file"]), 0)
            if img.shape != (288, 512):
                img = cv2.resize(img, (512, 288), interpolation=cv2.INTER_AREA)
            x = img.astype(np.float32)[None, None]
            p0 = S[0].run(None, {"gray": x})[0][0]
            p1 = S[1].run(None, {"gray": x})[0][0]
            if p1.shape != p0.shape:
                p1 = cv2.resize(p1, (512, 288), interpolation=cv2.INTER_NEAREST)
            y = metriche.leggi_lab(T.D, r)
            if y.shape != p0.shape:
                y = cv2.resize(y, (512, 288), interpolation=cv2.INTER_NEAREST)
            for g, ii in idx.items():
                m0, m1, my = np.isin(p0, ii), np.isin(p1, ii), np.isin(y, ii)
                n0, l0 = cv2.connectedComponents(m0.astype(np.uint8), connectivity=8)
                n1, l1 = cv2.connectedComponents(m1.astype(np.uint8), connectivity=8)
                coperte = collections.Counter()       # componente coda144 -> quante componenti in uso copre
                stato = {}
                for k in range(1, n0):
                    cm = l0 == k; npx = int(cm.sum())
                    if m1[cm].mean() < 0.3:
                        stato[k] = ("persa", npx, bool(my[cm].mean() >= 0.3)); continue
                    lab = np.bincount(l1[cm][l1[cm] > 0]).argmax()
                    coperte[lab] += 1; stato[k] = ("presa", npx, lab)
                for k, (st, npx, extra) in stato.items():
                    t = taglia(npx)
                    if st == "persa":
                        R[g][t]["persa_vera" if extra else "persa_falsa"] += 1; pg[g]["persa_vera" if extra else "persa_falsa"] += 1
                    else:
                        kk = "fusa" if coperte[extra] > 1 else "presa"; R[g][t][kk] += 1; pg[g][kk] += 1
                    R[g][t]["in_uso"] += 1; pg[g]["in_uso"] += 1
                for k in range(1, n1):                # nuove: componenti coda144 con < 30% dei pixel nella classe in uso
                    cm = l1 == k
                    if m0[cm].mean() < 0.3:
                        t = taglia(int(cm.sum())); R[g][t]["nuova"] += 1; pg[g]["nuova"] += 1
                        R[g][t]["nuova_vera" if my[cm].mean() >= 0.3 else "nuova_falsa"] += 1
        per_giro[s] = {g: dict(v) for g, v in pg.items()}
        print(s, len(rs), {g: dict(v) for g, v in pg.items()}, flush=True)
    out = dict(giri=giri, fotogrammi_per_giro=a.per_giro, totale={g: {t: dict(v) for t, v in d.items()} for g, d in R.items()}, per_giro=per_giro)
    json.dump(out, open(a.out, "w"), indent=1)
    for g, d in R.items():
        print(g, {t: dict(v) for t, v in d.items()})


if __name__ == "__main__":
    main()
