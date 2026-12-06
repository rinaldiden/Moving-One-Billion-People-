"""resa_seg_v3.py — come si DISEGNA la segmentazione di Asmile nei video di confronto (v3, Daniele 06/12).

Regola di Daniele: "il video lo voglio vedere come segmenta e vede REALE Asmile in guida". Quindi qui cambia solo COME si
disegna, mai COSA vede Asmile:
  - la mappa e' quella 512x288 del modello round4 c1 INT8 (cache del rigioco = quella usata dalle decisioni); a bordo non
    viene mai ingrandita (oggetti.py e seg_ombra lavorano a 512x288 e a celle 8x8), quindi nel video si ingrandisce 2x
    NEAREST (ogni pixel del modello = 2x2 pixel del video): i gradini restano, nessun lisciamento, nessuna interpolazione;
  - il contorno e' disegnato sui pixel veri della maschera (findContours CHAIN_APPROX_NONE, niente approssimazione);
  - solo gli OGGETTI sono riempiti (trasparenza) col colore della distanza (rosso vicino -> blu lontano, 0-20 m); il
    contorno ha il colore della famiglia; strada/muri non dipinti (opzione: solo il bordo della strada, sottile);
  - distanza dell'oggetto: quella della traccia di Asmile (viste del rigioco) se cade sulla macchia, altrimenti la stereo
    delle celle 8x8 coperte (stessa griglia Z 36x64 della catena di bordo).
Correzione rispetto a v2: v2 colorava per NOME e i nomi doppi di classi_pi.json (persona 0/58, bidone 18/60, ringhiera
24/55, buca 30/53) prendevano solo l'id 'sfondo:' -> persona, bidone e ringhiera del modello (id 0, 18, 24) non erano
colorati. Qui le famiglie sono per ID. (Solo disegno: le decisioni usano nomi univoci e non erano toccate.)
"""
import json, os
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
_CL = json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
_K = {c["chiave"]: c["id"] for c in _CL}
NOME = {c["id"]: c["it"] for c in _CL}

# famiglie OGGETTO per id (chiavi univoche di classi_pi.json), colore del contorno BGR
FAMIGLIE = [
    ("persona", (60, 60, 255), ["cose:person", "cose:child", "cose:stroller", "cose:wheelchair", "sfondo:persona"]),
    ("veicolo", (255, 140, 30), ["cose:car", "cose:van", "cose:truck", "cose:bus", "cose:tractor", "sfondo:veicolo"]),
    ("bici/moto", (230, 60, 200), ["cose:bicycle", "cose:motorcycle"]),
    ("animale", (60, 200, 120), ["cose:dog", "cose:cat", "cose:bird", "cose:horse", "cose:animal", "sfondo:animale"]),
    ("stop", (255, 255, 255), ["cose:stop sign", "cose:stop line"]),
    ("ostacolo", (0, 200, 255), ["cose:traffic cone", "cose:bollard", "cose:pole", "cose:barrier", "cose:trash can", "cose:bench",
                                 "cose:gate", "cose:fence", "cose:railing", "cose:chain", "cose:boom barrier", "cose:metal grille",
                                 "cose:pothole", "cose:step", "cose:street lamp", "cose:planter", "cose:traffic sign",
                                 "cose:traffic light", "sfondo:palo_cartello", "sfondo:bidone", "sfondo:ringhiera", "sfondo:buca"]),
]
FAMIGLIE_ID = [(n, [_K[k] for k in ks if k in _K]) for n, _, ks in FAMIGLIE]
COL_FAM = {n: c for n, c, _ in FAMIGLIE}
FAM_DI_NOME = {NOME[i]: n for n, ids in FAMIGLIE_ID for i in ids}   # classe della traccia -> famiglia (muri/edifici: nessuna)
ID_OGGETTO = sorted({i for _, ids in FAMIGLIE_ID for i in ids})
ID_STRADA = [_K[k] for k in ("sfondo:strada", "sfondo:strisce", "sfondo:tombino", "sfondo:linee_stradali", "cose:road marking",
                             "cose:arrow road marking")]
D_MAX = 20.0
_FAM_DI = np.full(256, -1, np.int16)
for _n, (_, _ids) in enumerate(FAMIGLIE_ID):
    _FAM_DI[_ids] = _n


def colore_distanza(d):
    """rosso a 0 m -> blu a 20 m (scala jet), BGR."""
    v = int(255 * (1.0 - min(max(d, 0.0), D_MAX) / D_MAX))
    return tuple(int(x) for x in cv2.applyColorMap(np.uint8([[v]]), cv2.COLORMAP_JET)[0, 0])


def macchie(cls512, Z=None, min_px=6):
    """macchie oggetto della mappa 512x288 (8-connesse, per famiglia): lista di dict con maschera 512x288, famiglia,
    classe prevalente, distanza stereo (mediana delle celle 8x8 coperte >= 30%, None se nessuna)."""
    fam = _FAM_DI[cls512]
    out = []
    for n, (nome, _) in enumerate(FAMIGLIE_ID):
        m = (fam == n).astype(np.uint8)
        if not m.any():
            continue
        k, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
        for j in range(1, k):
            if st[j, cv2.CC_STAT_AREA] < min_px:
                continue
            mk = lab == j
            ids, cnt = np.unique(cls512[mk], return_counts=True)
            d = None
            if Z is not None:
                cop = cv2.resize(mk.astype(np.float32), (Z.shape[1], Z.shape[0]), interpolation=cv2.INTER_AREA) >= 0.3
                zz = np.asarray(Z, np.float32)[cop]; zz = zz[np.isfinite(zz) & (zz > 0)]
                d = float(np.median(zz)) if zz.size else None
            out.append(dict(m=mk, fam=nome, classe=NOME[int(ids[np.argmax(cnt)])], d=d, area=int(st[j, cv2.CC_STAT_AREA]),
                            box=(int(st[j, 0]), int(st[j, 1]), int(st[j, 2]), int(st[j, 3]))))
    return out


def disegna(base, cls512, mac, sfondo="bordo_strada", alfa=0.45):
    """base = fotogramma BGR al doppio della mappa (1024x576). Riempie le macchie col colore della distanza (grigio se
    ignota), contorno sui pixel veri col colore della famiglia. Ritorna i contorni (per le etichette)."""
    s = base.shape[1] // cls512.shape[1]
    assert base.shape[0] == cls512.shape[0] * s, "la resa v3 vuole un ingrandimento intero (2x)"
    if sfondo == "bordo_strada":
        st = np.isin(cls512, ID_STRADA).astype(np.uint8)
        st = cv2.resize(st, (base.shape[1], base.shape[0]), interpolation=cv2.INTER_NEAREST)
        cs, _ = cv2.findContours(st, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(base, cs, -1, (70, 140, 70), 1)
    over = base.copy(); conts = []
    for o in mac:
        mg = cv2.resize(o["m"].astype(np.uint8), (base.shape[1], base.shape[0]), interpolation=cv2.INTER_NEAREST)
        col = colore_distanza(o["d"]) if o["d"] is not None else (150, 150, 150)
        over[mg > 0] = col
        cs, _ = cv2.findContours(mg, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        conts.append(cs)
    cv2.addWeighted(over, alfa, base, 1 - alfa, 0, dst=base)
    for o, cs in zip(mac, conts):
        cv2.drawContours(base, cs, -1, COL_FAM[o["fam"]], 2 if o.get("evidenzia") else 1)
    return conts


def pannello(img512, cls512, alt, altre=()):
    """colonna a destra (512 x alt), per onesta': in alto il fotogramma che entra davvero nella rete (512x288 grigio, 1:1,
    nessun ingrandimento), sotto cosa esce (classi 512x288 1:1, oggetti colorati per famiglia, strada verde scuro), poi la
    legenda (scala distanza 0-20 m, famiglie, righe in piu')."""
    P = np.zeros((alt, 512, 3), np.uint8)
    t = lambda s_, y, c=(255, 255, 255), sc=0.45: cv2.putText(P, s_, (8, y), 0, sc, c, 1, cv2.LINE_AA)
    t("cosa vede la rete: ingresso 512x288 (1:1, vero)", 15)
    P[20:308] = cv2.cvtColor(img512, cv2.COLOR_GRAY2BGR)
    t("cosa esce: classi 512x288 (1:1) usate dalle decisioni", 325)
    m = (cv2.cvtColor(img512, cv2.COLOR_GRAY2BGR) * 0.45).astype(np.uint8)
    m[np.isin(cls512, ID_STRADA)] = (40, 90, 40)
    fam = _FAM_DI[cls512]
    for n, (nm, _) in enumerate(FAMIGLIE_ID):
        m[fam == n] = COL_FAM[nm]
    P[330:618] = m
    y0, w = 632, 200
    for i in range(w):
        cv2.line(P, (8 + i, y0), (8 + i, y0 + 12), colore_distanza(D_MAX * i / (w - 1)), 1)
    for d in (0, 5, 10, 15, 20):
        cv2.putText(P, str(d), (8 + int(d / D_MAX * (w - 1)) - 4, y0 + 26), 0, 0.38, (255, 255, 255), 1, cv2.LINE_AA)
    t("distanza m: rosso vicino, blu lontano", y0 + 42, (230, 230, 230), 0.4)
    for k, (nm, col, _) in enumerate(FAMIGLIE):
        x, y = 230 + 95 * (k % 3), y0 + 4 + 18 * (k // 3)
        cv2.rectangle(P, (x, y), (x + 12, y + 10), col, 2); cv2.putText(P, nm, (x + 17, y + 10), 0, 0.38, (230, 230, 230), 1, cv2.LINE_AA)
    t("riempimento = distanza; contorno = famiglia, sui pixel veri della maschera", y0 + 60, (230, 230, 230), 0.4)
    for k, (s_, c) in enumerate(altre):
        t(s_, y0 + 80 + 17 * k, c, 0.42)
    return P
