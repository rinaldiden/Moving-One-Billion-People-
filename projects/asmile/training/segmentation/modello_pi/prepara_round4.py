#!/usr/bin/env python3
"""prepara_round4.py — dati del ROUND4 (03/12): copia delle etichette di round3 (gia' con le regole di Daniele) + la
REGOLA GUAINA estesa, applicata uguale a train, val e prova (e poi round2/round3 rimisurati sulla stessa prova pulita).

Perche' (diagnosi 03/12, ROUND4_REGISTRO.md ciclo 0): sulla prova #001 il 55% dei pixel 'persona' di SAM 3 e il 65% dei
'palo' sono la GUAINA DEL FRENO sfocata davanti alla camera (sessione 20261125_100852 quasi tutta); nel train il 23% della
persona e il 51% del palo. La regola EGO di correggi_daniele.py (caso 27e94544f61c) la prendeva solo se il riquadro di SAM 3
toccava il fondo entro 8 px e il riquadro intero era sfocato: quasi mai. Il modello imparava 'banda grigia sfocata = persona'
e la prova premiava chi lo faceva: la persona restava ferma a 0,24 qualunque cosa si facesse.
Regola nuova (sulla MASCHERA, non sul riquadro): ogni pezzo connesso di una classe 'cose' alto >= 60% del ritaglio, largo
<= 45%, e sfocato (varianza del Laplaciano dentro il pezzo < 0,25 di quella dell'immagine, sul ritaglio hr ridotto) -> 255
(ignora: non si insegna e non si misura). Una persona vera a meno di 1 m che riempie il 60% dell'altezza ed e' sfocata
diventa 'ignora', non 'sbagliata': il caso costa poco.
Immagini e hr = link al dataset condiviso (mai toccato); lab/ e indici = copia.
Uso: prepara_round4.py [--da ~/.asmile_seg_models/pi/dati_round3] [--a ~/.asmile_seg_models/pi/dati_round4] [--prova]
"""
import argparse, json, os, shutil
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
# solo oggetti SOTTILI (la guaina li imita); fuori le superfici grandi e lisce (porte, vetrine, archi, cancelli, griglie,
# veicoli vicini) che sfocate e alte possono essere vere: la prima prova ne toglieva 4,3 M pixel di porte.
SOTTILI = ("person", "child", "pole", "bollard", "railing", "animal", "dog", "cat", "bird", "horse", "bicycle", "motorcycle",
           "stroller", "wheelchair", "street lamp", "traffic sign", "traffic light", "barrier", "trash can", "chain", "fence")
COSE = {c["id"] for c in CL if c["chiave"].startswith("cose:") and c["chiave"].split(":", 1)[1] in SOTTILI}
ALTO, LARGO, SFOCATO = 0.60, 0.45, 0.25


def pulisci_guaina(lab, hr):
    """ritorna {classe: pixel tolti}; modifica lab sul posto."""
    H, W = lab.shape
    g = cv2.resize(hr, (W, H), interpolation=cv2.INTER_AREA) if hr.shape != lab.shape else hr
    lap = cv2.Laplacian(g, cv2.CV_32F); sh = float(lap.var()) + 1e-6
    tolti = {}
    for c in set(np.unique(lab).tolist()) & COSE:
        n, cc, st, _ = cv2.connectedComponentsWithStats((lab == c).astype(np.uint8))
        for j in range(1, n):
            x, y, w, h, a = st[j]
            if h >= ALTO * H and w <= LARGO * W:
                sel = cc == j
                if float(lap[sel].var()) < SFOCATO * sh:
                    lab[sel] = 255; tolti[c] = tolti.get(c, 0) + int(a)
    return tolti


def pulisci_aumentato(sorg, dest):
    sorg, dest = os.path.expanduser(sorg), os.path.expanduser(dest)
    os.makedirs(os.path.join(dest, "lab"), exist_ok=True)
    if not os.path.lexists(os.path.join(dest, "img")):
        os.symlink(os.path.realpath(os.path.join(sorg, "img")), os.path.join(dest, "img"))
    tot, nimg, out = {}, 0, []
    for l in open(os.path.join(sorg, "indice.jsonl")):
        r = json.loads(l)
        lab = cv2.imread(os.path.join(sorg, "lab", r["file"]), 0)
        g = cv2.imread(os.path.join(sorg, "img", r["file"]), 0)
        t = pulisci_guaina(lab, g) if r["sfondo"].split("/")[1] == "asmile-001" else {}
        if t:
            nimg += 1
            for k, v in t.items():
                tot[k] = tot.get(k, 0) + v
            cnt = np.bincount(lab.ravel(), minlength=256)
            r["pixel"] = {str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
            r["guaina_tolta"] = {str(k): v for k, v in t.items()}
        cv2.imwrite(os.path.join(dest, "lab", r["file"]), lab)
        out.append(json.dumps(r))
    open(os.path.join(dest, "indice.jsonl"), "w").write("\n".join(out) + "\n")
    nomi = {c["id"]: c["chiave"] for c in CL}
    print(f"regola guaina sul reale aumentato: {nimg} immagini toccate su {len(out)}")
    for k, v in sorted(tot.items(), key=lambda x: -x[1]):
        print(f"  {nomi[k]:26s} {v:9d} pixel -> ignora")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da", default=os.path.expanduser("~/.asmile_seg_models/pi/dati_round3"))
    ap.add_argument("--a", default=os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
    ap.add_argument("--prova", action="store_true", help="conta e basta")
    ap.add_argument("--aumentato", nargs=2, metavar=("SORG", "DEST"), default=None,
                    help="ciclo 2 (03/12): stessa regola sul REALE AUMENTATO (sfondi veri con la guaina etichettata): DEST/img = "
                         "link a SORG/img, DEST/lab e indice = copia pulita (sfocatura misurata sull'immagine 512x288 stessa)")
    a = ap.parse_args()
    if a.aumentato:
        pulisci_aumentato(*a.aumentato)
        return
    if not a.prova:
        os.makedirs(a.a, exist_ok=True)
        # img/ = cartella NOSTRA con un link per unita' (train.py ci aggiunge img/internet, img/aumentato_v2: cosi' non
        # scrive link nel dataset condiviso)
        im = os.path.join(a.a, "img"); os.makedirs(im, exist_ok=True)
        sorg_img = os.path.realpath(os.path.join(a.da, "img"))
        for u in os.listdir(sorg_img):
            if not os.path.lexists(os.path.join(im, u)):
                os.symlink(os.path.realpath(os.path.join(sorg_img, u)), os.path.join(im, u))
        for k in ("hr", "img_prec", "corridoi.jsonl"):
            ln = os.path.join(a.a, k)
            if not os.path.lexists(ln):
                os.symlink(os.path.realpath(os.path.join(a.da, k)), ln)
        if not os.path.exists(os.path.join(a.a, "lab")):
            os.makedirs(os.path.join(a.a, "lab"))
            for u in ("asmile-001", "logger02"):              # solo le vere (aumentato/internet sono link messi da train.py)
                shutil.copytree(os.path.join(a.da, "lab", u), os.path.join(a.a, "lab", u))
    dst = a.da if a.prova else a.a
    tot, nimg = {}, 0
    for f in ("sam3_index.jsonl", "sam3_index_extra.jsonl"):
        p = os.path.join(a.da, f)
        if not os.path.exists(p):
            continue
        out = []
        for l in open(p):
            r = json.loads(l)
            lp = os.path.join(dst, "lab", r["file"].split(os.sep, 1)[1])
            lab = cv2.imread(lp, 0)
            hr = cv2.imread(os.path.join(a.da, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", 0)
            if lab is not None and hr is not None and r["unita"] == "asmile-001":
                t = pulisci_guaina(lab, hr)
                if t:
                    nimg += 1
                    for k, v in t.items():
                        tot[k] = tot.get(k, 0) + v
                    if not a.prova:
                        cv2.imwrite(lp, lab)
                        cnt = np.bincount(lab.ravel(), minlength=256)
                        r["pixel"] = {str(int(k)): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
                        r["guaina_tolta"] = {str(k): v for k, v in t.items()}
            out.append(json.dumps(r))
        if not a.prova:
            open(os.path.join(a.a, f), "w").write("\n".join(out) + "\n")
    nomi = {c["id"]: c["chiave"] for c in CL}
    print(f"regola guaina: {nimg} immagini toccate")
    for k, v in sorted(tot.items(), key=lambda x: -x[1]):
        print(f"  {nomi[k]:26s} {v:9d} pixel -> ignora")


if __name__ == "__main__":
    main()
