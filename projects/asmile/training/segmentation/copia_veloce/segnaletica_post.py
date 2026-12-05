#!/usr/bin/env python3
"""segnaletica_post.py — DOPO la segmentazione (05/12, "al top" anche linee di stop e segnaletica): regole e classificatori
leggeri che girano sull'uscita della rete, senza toccare la rete.

Perche' (diagnosi sul test vero, confusione dei pixel veri, Asmile in uso c1): entro 15 m la linea di stop e' VISTA come segno
a terra nel 100% dei casi (9/9 giorno, 11/11 sera) ma chiamata 'strisce' (39% dei pixel) o 'segnaletica orizzontale' (39%):
manca il TIPO, non la vista. Il tipo di una linea a terra si legge dalla GEOMETRIA sul piano strada, che conosciamo (altezza
camera e pitch di montaggio di #001):
  - linea di arresto (CdS art. 144 reg.: continua, 50 cm, di traverso alla corsia): fascia LARGA di lato (>= ~1,2 m) e
    STRETTA in profondita' (~0,5 m), con niente di largo subito prima e subito dopo;
  - strisce pedonali: righe da 50 cm PARALLELE all'asse della strada, lunghe >= 2,5 m: da lontano un blocco largo e
    PROFONDO 2,5-4 m, da vicino righe strette di lato;
  - linee di corsia: strette di lato, lunghe in profondita'.
linea_stop_bev(pred) rietichetta 33 (linea di stop) i pixel di segno a terra delle fasce che passano la regola.
La regola si TARA sui fotogrammi di TRAIN con la linea di stop (tara_linea), mai sul test.
"""
import os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_vero as TV  # noqa: E402

SEGNI = np.array(TV.SEGNI_TERRA)
P_DEF = dict(larg_min=1.2, prof_max=1.0, vuoto=0.6, z_max=25.0, frac=0.6)


def _bordi_z():
    """distanza sul piano strada ai bordi di riga (riga r va da zb[r] (alto, lontano) a zb[r+1] (basso, vicino))."""
    G = TV.geometria()
    if "zb" not in G:
        import math
        import cancello_sam3 as CS
        z = G["z_riga"]; f = G["f"]; sc = G["sc"]
        from stereo_common import Calib
        cy = float(Calib.load(CS.CALIB_001).rectify()["P1"][1, 2])
        cw, ch, y0 = CS.CROP; p = math.radians(CS.PITCH_DEG)
        zb = np.full(CS.H_IN + 1, np.inf)
        for r in range(CS.H_IN + 1):
            ang = math.atan2(y0 + r / sc - cy, f) + p
            if ang > 1e-3:
                zb[r] = CS.H_CAM / math.tan(ang)
        G["zb"] = zb; G["f512"] = f * sc
    return G


def run_max(row):
    """lunghezza della corsa piu' lunga di True in una riga."""
    if not row.any():
        return 0
    d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
    s, e = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
    return int((e - s).max())


def linea_stop_bev(pred, p=None):
    p = dict(P_DEF, **(p or {}))
    G = _bordi_z(); zb = G["zb"]; z = G["z_riga"]; f = G["f512"]
    M = np.isin(pred, SEGNI)
    H = pred.shape[0]
    # larghezza (m) della corsa piu' lunga di segno a terra per riga
    larg = np.zeros(H)
    for r in range(H):
        if np.isfinite(z[r]) and z[r] <= p["z_max"] and M[r].any():
            larg[r] = run_max(M[r]) * z[r] / f
    wide = larg >= p["larg_min"]
    out = pred
    r = 0
    while r < H:
        if not wide[r]:
            r += 1; continue
        r0 = r
        while r < H and wide[r]:
            r += 1
        r1 = r - 1                                           # fascia di righe larghe r0..r1
        prof = zb[r0] - zb[r1 + 1]                           # profondita' sul piano strada
        # niente di largo subito prima e subito dopo (strisce pedonali / scritta STOP / blocchi)
        za, zbb = zb[r0], zb[r1 + 1]
        sopra = [k for k in range(r0) if np.isfinite(z[k]) and z[k] - za <= p["vuoto"]]
        sotto = [k for k in range(r1 + 1, H) if zbb - z[k] <= p["vuoto"]]
        vicino_largo = any(larg[k] >= p["frac"] * p["larg_min"] for k in sopra + sotto)
        if prof <= p["prof_max"] and not vicino_largo:
            if out is pred:
                out = pred.copy()
            band = np.zeros_like(M); band[r0:r1 + 1] = M[r0:r1 + 1]
            out[band] = 33
    return out


def righe_tara():
    """fotogrammi di TRAIN (dati_round4, sessioni non di prova/val/escluse) con la linea di stop vera: per tarare la regola."""
    import json
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(TV.PI, "dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(TV.MP, "split_round3.json"))
    import train as T
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"])); D4 = os.environ["ASMILE_SEG_DATI"]
    _, rows = T.carica_indice(0.05)
    esc = {"session_20261203_114254", "session_20261202_154400", "session_20261203_171330", "session_20261203_173452"}
    out = []
    for r in rows:
        if r["unita"] != "asmile-001" or r["sessione"] in sp["prova"] or r["sessione"] in sp["val"] or r["sessione"] in esc:
            continue
        if r["pixel"].get("33", 0) >= 15 or r["pixel"].get("44", 0) >= 300:      # linee di stop + strisce (per i falsi)
            out.append(dict(file=r["file"], img=os.path.join(D4, r["file"]), lab=os.path.join(D4, "lab", r["file"].split(os.sep, 1)[1]),
                            quando="tara", sessione=r["sessione"]))
    return out


# ------------------------------------------------------------------------------------------------ linea di stop dalla VISTA DALL'ALTO
# (2a prova 05/12) La regola sulle maschere a 512x288 non regge: le maschere sono grasse (SAM 3 e rete) e la linea di stop si
# fonde con strisce e linee di corsia nello stesso pezzo (pezzi profondi 9-20 m). Il fotogramma NATIVO (hr, 1152x648) invece
# risolve la linea: a 15 m una riga hr = 0,2 m, la linea da 50 cm = 2,5 righe (a 512x288 era 1,1). Si raddrizza il piano strada
# dall'alto (5 cm per cella, X -4..4 m, Z 3..16 m) e la linea di arresto diventa una BARRA ORIZZONTALE chiara, lunga >= 1,2 m
# e spessa <= ~0,9 m; le strisce pedonali diventano barre VERTICALI (parallele alla strada), le linee di corsia pure.
# La barra trovata rietichetta 33 i pixel di segno a terra della rete nelle sue righe (stessa misura del test).
BEV = dict(cella=0.05, xmax=6.0, zmin=3.0, zmax=16.0)
P_BEV = dict(lung=1.2, spess_max=0.9, contrasto=18.0, angoli=(-20, 0, 20), su_segni=0.3)
_MAPPE = {}
_X0 = {}


def _x0_di(r):
    """colonna del ritaglio nel rettificato (dal manifest della sorgente); 64 = centrato."""
    if not _X0:
        import csv
        for man in (os.path.join(TV.HERE, "..", "dataset_corridoio", "manifest.csv"), os.path.join(TV.PI, "prova_giro0312", "manifest.csv"),
                    os.path.join(TV.PI, "copia_veloce", "test_allargato", "manifest.csv")):
            if os.path.exists(man):
                for x in csv.DictReader(open(man)):
                    _X0[x["file"]] = int(x["crop"].split(",")[0])
    return _X0.get(r["file"], 64)


def mappe_bev(x0):
    if x0 in _MAPPE:
        return _MAPPE[x0]
    import math
    import cancello_sam3 as CS
    from stereo_common import Calib
    P1 = Calib.load(CS.CALIB_001).rectify()["P1"]; f, cx, cy = P1[0, 0], P1[0, 2], P1[1, 2]
    cw, ch, y0 = CS.CROP; p = math.radians(CS.PITCH_DEG)
    c = BEV["cella"]; nx = int(2 * BEV["xmax"] / c); nz = int((BEV["zmax"] - BEV["zmin"]) / c)
    X = (np.arange(nx) + 0.5) * c - BEV["xmax"]; Z = BEV["zmax"] - (np.arange(nz) + 0.5) * c      # riga 0 = lontano
    XX, ZZ = np.meshgrid(X, Z)
    v = cy + f * np.tan(np.arctan2(CS.H_CAM, ZZ) - p) - y0
    u = cx + f * XX / ZZ - x0
    _MAPPE[x0] = (u.astype(np.float32), v.astype(np.float32), ZZ, XX, cw / CS.W_IN)
    return _MAPPE[x0]


def barre_bev(hr, x0, p=None):
    """vista dall'alto + barre orizzontali chiare: (maschera barre nella vista, mappe)."""
    p = dict(P_BEV, **(p or {}))
    u, v, ZZ, XX, k = mappe_bev(x0)
    B = cv2.remap(hr, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0).astype(np.float32)
    valido = (u >= 0) & (u < hr.shape[1]) & (v >= 0) & (v < hr.shape[0])
    c = BEV["cella"]
    bg = cv2.blur(B, (int(1.5 / c) | 1, int(1.5 / c) | 1))
    chiaro = ((B - bg) > p["contrasto"]) & valido
    L = int(p["lung"] / c)
    acc = np.zeros_like(chiaro)
    for a in p["angoli"]:
        ker = np.zeros((L, L), np.uint8)
        t = np.radians(a); cx_ = cy_ = L // 2
        dx, dy = np.cos(t) * L / 2, np.sin(t) * L / 2
        cv2.line(ker, (int(cx_ - dx), int(cy_ - dy)), (int(cx_ + dx), int(cy_ + dy)), 1, 1)
        acc |= cv2.morphologyEx(chiaro.astype(np.uint8), cv2.MORPH_OPEN, ker) > 0
    # spessore: righe della barra (lungo Z) <= spess_max; via i blocchi (strisce lontane fuse, scritte grandi, macchie di luce)
    n, cc, st, _ = cv2.connectedComponentsWithStats(acc.astype(np.uint8))
    out = np.zeros_like(acc)
    for i in range(1, n):
        x, y, w, h, a = st[i]
        spess = a / max(w, 1) * c                      # spessore medio in m
        if w * c >= p["lung"] and spess <= p["spess_max"]:
            out[cc == i] = True
    return out, (u, v, ZZ, XX, k)


def linea_stop_vista(r, pred, p=None):
    """post per test_vero.valuta: barre orizzontali della vista dall'alto -> 33 sui pixel di segno a terra della rete."""
    p = dict(P_BEV, **(p or {}))
    hr = cv2.imread(TV.hr_di(r), 0)
    if hr is None:
        return pred
    bar, (u, v, ZZ, XX, k) = barre_bev(hr, _x0_di(r), p)
    if not bar.any():
        return pred
    M = np.isin(pred, SEGNI)
    n, cc, st, _ = cv2.connectedComponentsWithStats(bar.astype(np.uint8))
    out = pred
    for i in range(1, n):
        m = cc == i
        us, vs = (u[m] / k).astype(int), (v[m] / k).astype(int)          # celle -> pixel 512x288
        ok = (us >= 0) & (us < pred.shape[1]) & (vs >= 0) & (vs < pred.shape[0])
        us, vs = us[ok], vs[ok]
        if len(us) == 0:
            continue
        sel = np.zeros(pred.shape, bool); sel[vs, us] = True
        sel = cv2.dilate(sel.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        if (M & sel).sum() < p["su_segni"] * sel.sum():                  # deve stare su un segno a terra visto dalla rete
            continue
        # tutte le righe della barra, dentro la sua larghezza: i pixel di segno a terra -> linea di stop
        band = np.zeros(pred.shape, bool); band[vs.min():vs.max() + 1, us.min():us.max() + 1] = True
        band = cv2.dilate(band.astype(np.uint8), np.ones((3, 1), np.uint8)) > 0
        if out is pred:
            out = pred.copy()
        out[band & M] = 33
    return out
