#!/usr/bin/env python3
"""correggi_daniele.py — applica le risposte di Daniele ai casi dubbi del modello Pi (01/12 pomeriggio) alle etichette
GIA' fatte da etichetta_sam3.py (lab/*.png), senza rifare SAM 3. Si lancia dopo le etichette e prima di train.py.
Idempotente: rilanciarlo non cambia di nuovo niente. Copia di sicurezza di lab/ in lab_prima_correzioni/ la prima volta.

Regole generali (tutte le immagini, dai rilevamenti salvati in sam3_index*.jsonl):
  - EGO: la guaina del freno finita davanti alle camere (caso 27e94544f61c) -> qualsiasi rilevamento alto quasi tutta
    l'immagine, stretto e sfocato = pezzo di bici -> 255. Prima sfuggiva: il riquadro finiva a 5 px dal fondo (soglia 4)
    e valeva solo per pali/paletti, non per 'persona'.
  - CORDOLO sotto 0,60 = striscia o giunto a terra (186f9c449166, 52174b2444e8) -> 255.
  - PERSONA incerta dentro un camion sicuro = carico del camion (matasse di cavi, 6e73d5c506fd) -> camion.
  - LINEA DI STOP sopra strisce pedonali sicure = strisce (35a2b162df6d, 6dd6583a2dc4).
  - PAVIMENTO PERCORRIBILE (Daniele 02/12: porfido e pave' delle piazze dove passa in bici = strada, il cordolo resta
    cordolo): il pezzo di 'marciapiede' sotto la bici (basso al centro dell'immagine) e' il fondo su cui si pedala ->
    strada, tutto il pezzo connesso. Il marciapiede solo ai lati resta marciapiede.
Casi singoli (fotogramma del caso; per lo stop anche i fotogrammi vicini della stessa sessione, +-45, tutta l'immagine):
  - stop contromano o 'S' di STOP vista dall'altra parte -> segnaletica (6dc61b44faeb, 532119abce4f, 6a015e979dd1);
  - rampa in discesa a filo strada -> strada (6afc9bd0c8f0); bordo che non si passa -> gradino (9ddf85e7f7b8);
  - vetro confermato: porta a vetri -> vetrina dove Daniele ha detto 'vetrina' (3934eb65816d).
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/correggi_daniele.py [--prova]
"""
import argparse, json, os, shutil
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
D = os.environ.get("ASMILE_SEG_DATI") or os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")   # round3: copia
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
ID = {v["chiave"].split(":", 1)[1]: v["id"] for v in CL}
STOP, SEGN, STRISCE = ID["stop line"], ID["road marking"], ID["strisce"]
VEICOLO_CARICO = {ID["truck"], ID["van"], ID["veicolo"]}

# caso -> (file, box nel ritaglio hr, {da: a} dentro il box, vicini: stop di tutta l'immagine -> segnaletica)
CASI = {
    "186f9c449166": ("img/asmile-001/session_20261125_092522/f001376.png", [0, 334, 391, 545], {ID["cordolo"]: 255}, False),
    "52174b2444e8": (None, None, {ID["cordolo"]: 255}, False),
    "27e94544f61c": ("img/asmile-001/session_20261125_093152/f000422.png", [848, 0, 1152, 643], "tutto_255", False),
    "6e73d5c506fd": ("img/asmile-001/session_20261125_095037/f000007.png", [930, 118, 995, 194], {ID["person"]: ID["truck"]}, False),
    "3934eb65816d": ("img/asmile-001/session_20261125_095037/f003432.png", [702, -4, 1150, 421], {ID["glass door"]: ID["shop window"]}, False),
    "6afc9bd0c8f0": ("img/asmile-001/session_20261125_100852/f000198.png", [656, 562, 1122, 648], {ID["cordolo"]: ID["strada"], ID["step"]: ID["strada"]}, False),
    "9ddf85e7f7b8": ("img/asmile-001/session_20261125_101706/f000422.png", [0, 483, 243, 643], {ID["cordolo"]: ID["step"]}, False),
    "6a015e979dd1": ("img/asmile-001/session_20261125_100852/f001609.png", [0, 504, 111, 550], {STOP: SEGN}, True),
    "532119abce4f": ("img/asmile-001/session_20261125_100852/f002257.png", [0, 431, 89, 522], {STOP: SEGN}, True),
    "35a2b162df6d": ("img/asmile-001/session_20261130_090751/f001685.png", [955, 369, 1149, 421], {STOP: STRISCE, SEGN: STRISCE}, False),
    "6dd6583a2dc4": ("img/asmile-001/session_20261130_090751/f001581.png", [487, 352, 676, 452], {STOP: SEGN}, False),
    "6dc61b44faeb": ("img/asmile-001/session_20261130_090751/f004267.png", [4, 457, 1145, 643], {STOP: SEGN}, True),
}
VICINI = 45
SOTTO_Y, SOTTO_X, SOTTO_MIN = 0.85, (0.30, 0.70), 0.30   # zona sotto la bici (frazioni dell'immagine) e quota coperta


def pavimento_percorribile(lab):
    """marciapiede connesso alla zona sotto la bici -> strada; ritorna i pixel cambiati."""
    h, w = lab.shape
    m = (lab == ID["marciapiede"]).astype(np.uint8)
    if not m.any():
        return 0
    n, cc = cv2.connectedComponents(m, connectivity=8)
    zona = cc[int(SOTTO_Y * h):, int(SOTTO_X[0] * w):int(SOTTO_X[1] * w)]
    tot = zona.size; cambiati = 0
    for k in range(1, n):
        if (zona == k).sum() >= SOTTO_MIN * tot:
            sel = cc == k; cambiati += int(sel.sum()); lab[sel] = ID["strada"]
    return cambiati


def scala(box, sx, sy, lab):
    x0, y0, x1, y1 = box
    return (slice(max(0, int(y0 * sy)), min(lab.shape[0], int(y1 * sy) + 1)),
            slice(max(0, int(x0 * sx)), min(lab.shape[1], int(x1 * sx) + 1)))


def cambia(lab, sl, mappa):
    sub = lab[sl]; n = 0
    for a, b in mappa.items():
        m = sub == a; n += int(m.sum()); sub[m] = b
    return n


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--prova", action="store_true", help="conta e basta, non scrive")
    a = ap.parse_args()
    if not a.prova and not os.path.exists(os.path.join(D, "lab_prima_correzioni")):
        shutil.copytree(os.path.join(D, "lab"), os.path.join(D, "lab_prima_correzioni"))
    rows = []
    for f in ("sam3_index.jsonl", "sam3_index_extra.jsonl"):
        p = os.path.join(D, f)
        if os.path.exists(p):
            rows += [json.loads(l) for l in open(p)]
    per_file = {c[0]: (k, c) for k, c in CASI.items() if c[0]}
    vicini = [(c[0].split("/")[2], int(c[0][-10:-4])) for c in CASI.values() if c[0] and c[3]]
    cont = {}
    def conta(k, n):
        if n:
            cont[k] = cont.get(k, [0, 0]); cont[k][0] += 1; cont[k][1] += n
    for r in rows:
        lp = os.path.join(D, "lab", r["file"].split(os.sep, 1)[1])
        lab = cv2.imread(lp, 0)
        hr = cv2.imread(os.path.join(D, "hr", r["file"].split(os.sep, 1)[1])[:-4] + ".jpg", 0)
        if lab is None or hr is None:
            continue
        H, W = hr.shape; sx, sy = lab.shape[1] / W, lab.shape[0] / H
        prima = lab.copy()
        lap = cv2.Laplacian(hr, cv2.CV_32F); sh = float(lap.var()) + 1e-6
        dets = r.get("det", [])
        # EGO: alto quasi tutta l'immagine, stretto, attaccato al fondo (entro 8 px), sfocato
        for d in dets:
            x0, y0, x1, y1 = d["box"]
            if y1 >= H - 8 and (y1 - y0) > 0.80 * H and (x1 - x0) < 0.35 * W:
                reg = lap[max(0, y0):y1, max(0, x0):x1]
                if reg.size and float(reg.var()) < 0.3 * sh:
                    conta("ego_guaina", cambia(lab, scala(d["box"], sx, sy, lab), {d["id"]: 255}))
        # cordolo incerto (<0,60) senza un cordolo sicuro che lo copra
        forti = [d["box"] for d in dets if d["id"] == ID["cordolo"] and d["conf"] >= 0.60]
        for d in dets:
            if d["id"] == ID["cordolo"] and 0 < d["conf"] < 0.60:
                x0, y0, x1, y1 = d["box"]
                if not any(min(x1, b[2]) > max(x0, b[0]) and min(y1, b[3]) > max(y0, b[1]) for b in forti):
                    conta("cordolo_incerto", cambia(lab, scala(d["box"], sx, sy, lab), {ID["cordolo"]: 255}))
        # persona incerta dentro un camion/furgone sicuro = carico
        carichi = [d["box"] for d in dets if d["id"] in VEICOLO_CARICO and d["conf"] >= 0.70]
        for d in dets:
            if d["id"] == ID["person"] and d["conf"] < 0.70:
                x0, y0, x1, y1 = d["box"]; ar = max(1, (x1 - x0) * (y1 - y0))
                for b in carichi:
                    inter = max(0, min(x1, b[2]) - max(x0, b[0])) * max(0, min(y1, b[3]) - max(y0, b[1]))
                    if inter > 0.7 * ar:
                        conta("persona_su_camion", cambia(lab, scala(d["box"], sx, sy, lab), {ID["person"]: ID["truck"]})); break
        # stop sopra strisce pedonali sicure
        for d in dets:
            if d["id"] == STRISCE and d["conf"] >= 0.70:
                conta("stop_su_strisce", cambia(lab, scala(d["box"], sx, sy, lab), {STOP: STRISCE}))
        # pavimento percorribile (porfido, pave', piazze) sotto la bici
        conta("pavimento_percorribile", pavimento_percorribile(lab))
        # casi singoli
        if r["file"] in per_file:
            k, (f, box, mappa, _) = per_file[r["file"]]
            sl = scala(box, sx, sy, lab)
            if mappa == "tutto_255":
                n = int((lab[sl] != 255).sum()); lab[sl] = 255
            else:
                n = cambia(lab, sl, mappa)
            conta("caso_" + k, n)
        # stop contromano: anche i fotogrammi vicini, tutta l'immagine
        if any(r["sessione"] == s and abs(r["frame"] - fr) <= VICINI for s, fr in vicini):
            conta("stop_contromano_vicini", cambia(lab, (slice(None), slice(None)), {STOP: SEGN}))
        if not a.prova and (lab != prima).any():
            cv2.imwrite(lp, lab)
            cnt = np.bincount(lab.ravel(), minlength=256)
            r["pixel"] = {int(k): int(cnt[k]) for k in np.nonzero(cnt[:255])[0]}
    print(f"{len(rows)} immagini guardate")
    for k, (ni, npx) in sorted(cont.items()):
        print(f"  {k:28s} {ni:5d} immagini  {npx:8d} pixel")
    if not a.prova:
        for f in ("sam3_index.jsonl", "sam3_index_extra.jsonl"):   # aggiorna i conteggi pixel (servono a pesi e sovracampionamento)
            p = os.path.join(D, f)
            if os.path.exists(p):
                by = {r["file"]: r for r in rows}
                out = [json.dumps(by.get(json.loads(l)["file"], json.loads(l))) for l in open(p)]
                open(p + ".tmp", "w").write("\n".join(out) + "\n"); os.replace(p + ".tmp", p)


if __name__ == "__main__":
    main()
