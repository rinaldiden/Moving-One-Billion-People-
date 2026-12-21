#!/usr/bin/env python3
"""prepara_set.py — RETE INTERA di Asmile, 21/12 sera (Daniele: «rivedere la rete di Asmile completa con le nuove etichette. e DEVE
uscire NETTAMENTE MIGLIORE di quella che ci gira ora»). Set di fotogrammi #001 con ETICHETTA A 61 CLASSI nell'ingresso di bordo
(rif 288x512, camera *_right, tempi veri dei fotogrammi):
  - MAESTRO: sfondo (Mask2Former, 18 classi) + cose (SAM 3) della camera 'left', portati alla rif con la rettifica e la disparita'
    della stereo di bordo (cordoli_estrai.py); i pixel dove la disparita' salta (bordi di occlusione) = 255;
  - CORDOLO: la fascia confermata dalla stereo (testa_cordoli/cordoli_geo.py, label 1) diventa 'cordolo' (46) sopra lo sfondo
    (mai sopra una cosa del maestro); dove il maestro dice cordolo ma la stereo misura piatto = 255.
Gruppi (per SESSIONE/TRATTO, mai per fotogramma):
  esame      = parchetto 21/12 430-660 s (+-20 s di stacco), 16/12 17:00, 19/12 18:04 notte: MAI in allenamento
  controllo  = 16/12 10:29, 14/12 18:13 (scelte e soglie)
  allena     = tutto il resto (giro di oggi 10:03 e 11:34, 16:55, 17:01, sessioni dal 02/12).
Uscite locali: ~/.asmile_seg_models/pi/bordo_snello/rete_intera/{img,lab}/asmile-001/<sess>/fNNNNNN.png + set.jsonl (una riga per
fotogramma, forma delle righe --giro di studente_morbido.py, con la provenienza). Mai su git.
Uso: prepara_set.py"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "perception_pipeline", "stop"))
import numpy as np, cv2
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "segmentation", "testa_cordoli"))
import cordoli_testa as T
CL = json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
KEY = {c["chiave"]: c["id"] for c in CL}
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rete_intera/")
SEG = os.path.join(ASM, "asmile-loggers", "_seg_auto")
ESAME = ("session_20261216_170033", "session_20261219_180454")
CONTROLLO = ("session_20261216_102929", "session_20261214_181315")
CORDOLO = KEY["sfondo:cordolo"]
STOP_L, STRISCE = KEY["cose:stop line"], KEY["sfondo:strisce"]
SET_STOP = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_stop/")
_stop = None


def stop_confermati():
    """21/12 (D062): lo STOP nell'etichetta solo dove il maestro dello stop (stop_maestro.py: geometria delle due camere + OSM +
    Daniele che rallenta + contro-prova strisce del maestro) l'ha confermato. SAM 3 da solo prende le strisce pedonali per linea di
    stop (10:03: 9 eventi su 11). Ritorna {sessione: (finestre positive [(t0-10, t1+2)], {t: lab dello stop})} per le sessioni fatte."""
    global _stop
    if _stop is None:
        _stop = {}
        fatte = json.load(open(SET_STOP + "fatte.json")) if os.path.exists(SET_STOP + "fatte.json") else {}
        for k in fatte:
            if k.startswith("asmile-001/"):
                _stop[k.split("/", 1)[1]] = ([], {})
        if os.path.exists(SET_STOP + "indice.jsonl"):
            for l in open(SET_STOP + "indice.jsonl"):
                r = json.loads(l)
                if r["unita"] != "asmile-001" or r["tipo"] != "positivo" or r["sessione"] not in _stop:
                    continue
                pv = r["provenienza"]; fin, pos = _stop[r["sessione"]]
                if pv.get("t0") is not None:
                    fin.append((pv["t0"] - 10, pv["t1"] + 2))
                pos[round(r["t"], 2)] = SET_STOP + r["lab"]
    return _stop


sys.path.insert(0, os.path.join(ASM, "agents", "ricerche", "bordo_snello"))
import fuga                                                                 # stesse regole di studente_morbido.py (split_round3 + rigioco)


def gruppo(sess, t):
    if fuga.vietata(sess):
        return "vietata"                                                    # 21/12 notte: giri del rigioco / prova / val: mai in allenamento
    if sess == T.PARCO[0] and T.PARCO[1] - 20 <= t <= T.PARCO[2] + 20:
        return "esame_parco" if T.PARCO[1] <= t <= T.PARCO[2] else "stacco"
    if sess in ESAME:
        return "esame"
    if sess in CONTROLLO:
        return "controllo"
    return "allena"


_lut = {}


def lut(sess):
    """indice sfondo/cose del maestro di quella sessione -> id delle 61 classi (le liste sono scritte nei npz del maestro)."""
    if sess not in _lut:
        p = sorted(glob.glob(os.path.join(SEG, sess, "cn_left", "f*.npz")))[0]
        z = np.load(p, allow_pickle=True); st = json.loads(str(z["stuff"]))
        # prima del 19/12 il maestro salvava solo la maschera delle cose senza classe (niente 'cose_cls'): la cache ha cose = 0,
        # quindi la lista non serve; si prende quella della stessa versione di classi del 19/12 per non avere buchi
        th = json.loads(str(z["things"])) if "things" in z.files else json.loads(str(np.load(sorted(glob.glob(os.path.join(
            SEG, "session_20261219_180454", "cn_left", "f*.npz")))[0], allow_pickle=True)["things"]))
        ls = np.full(256, 255, np.uint8); lc = np.full(256, 255, np.uint8)
        for i, n in enumerate(st):
            ls[i] = KEY.get("sfondo:" + n, 255)
        for i, n in enumerate(th):
            lc[i + 1] = KEY.get("cose:" + n, 255)
        _lut[sess] = (ls, lc)
    return _lut[sess]


_U = None


def maschera_cose(z, sess):
    """maschera di TUTTE le cose del maestro (anche senza classe) portata alla rif: prima del 19/12 il maestro salvava solo la
    maschera (niente classe) e sotto le cose lo sfondo dice spesso 'strada': senza questa maschera persone e auto diventerebbero
    strada nell'etichetta (16/12: persona IoU 0,0)."""
    global _U
    import stop_maestro as S
    if _U is None:
        _U = S.Unita("asmile-001", os.path.join(ASM, "logger", "depth", "calib_asmile-001.json"))
    q = os.path.join(SEG, sess, "cn_left", f"f{int(z['_frame']):06d}.npz")
    if not os.path.exists(q):
        return None
    o = np.load(q, allow_pickle=True)
    m = np.unpackbits(o["cose"])[:400 * 640].reshape(400, 640)
    a = cv2.remap(m, _U.ing.m["altra"][0], _U.ing.m["altra"][1], cv2.INTER_NEAREST, borderValue=0)
    D = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
    uu = (np.arange(512, dtype=np.float32)[None, :] - D).astype(np.float32); vv = np.repeat(np.arange(288, dtype=np.float32)[:, None], 512, 1)
    return cv2.remap(a, uu, vv, cv2.INTER_NEAREST, borderValue=0) > 0


def etichetta61(z, sess, lab_c):
    ls, lc = lut(sess)
    lab = ls[z["m2f"]]
    cose = z["cose"]; mc = cose > 0
    lab[mc] = lc[cose[mc]]
    tutte = maschera_cose(z, sess)
    if tutte is not None:
        lab[tutte & ~mc] = 255                                              # cosa senza classe: ignora, mai 'strada'
        mc = mc | tutte
    # stop solo se confermato dal maestro dello stop (D062): fuori dagli eventi positivi la 'stop line' di SAM 3 diventa strisce dove
    # il maestro vede strisce, altrimenti ignora; nei fotogrammi positivi la maschera geometrica dello stop entra come 'stop line'
    sc = stop_confermati().get(sess)
    if sc is not None:
        t = float(z["t_ms"]) / 1000.0; fin, pos = sc
        if not any(a <= t <= b for a, b in fin):
            m = lab == STOP_L
            lab[m & (ls[z["m2f"]] == STRISCE)] = STRISCE
            lab[m & (ls[z["m2f"]] != STRISCE)] = 255
        k = min(pos, key=lambda x: abs(x - t)) if pos else None
        if k is not None and abs(k - t) <= 0.06:
            ls_ = cv2.imread(pos[k], 0)
            if ls_ is not None:
                lab[(ls_ == 1) & ~mc] = STOP_L
    # cordolo dalla stereo: fascia confermata sopra lo sfondo (non sopra le cose del maestro)
    if lab_c is not None:
        lab[(lab_c == 1) & ~mc] = CORDOLO
        lab[(lab == CORDOLO) & (lab_c == 0)] = 255                          # il maestro dice cordolo, la stereo piatto
    # bordi di occlusione: la disparita' salta -> il trasporto dalla camera 'left' non e' affidabile
    D = cv2.resize(z["disp"], (512, 288), interpolation=cv2.INTER_LINEAR)
    gx = np.abs(cv2.Sobel(D, cv2.CV_32F, 1, 0, ksize=3)) / 8.0
    occ = cv2.dilate((gx > 0.6).astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    lab[occ] = 255
    return lab


def controlla(tr):
    """PRIMA di allenare (bloccante): le stesse due prove di fuga di studente_morbido.py, per nome e per indice."""
    fuga.controlla([r["sessione"] for r in tr], "rete intera"); fuga.controlla_file([r["file"] for r in tr], "rete intera")
    print(f"fuga di dati: PULITO ({len(tr)} fotogrammi, {len({r['sessione'] for r in tr})} sessioni)", flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    righe = []; n = {}
    for sd in sorted(glob.glob(T.CACHE + "session_*")):
        sess = os.path.basename(sd)
        if not glob.glob(os.path.join(SEG, sess, "cn_left", "f*.npz")):
            continue
        for p in sorted(glob.glob(sd + "/f*.npz")):
            z = dict(np.load(p)); z["_frame"] = int(os.path.basename(p)[1:7]); t = float(z["t_video"]); g = gruppo(sess, t)
            if g in ("stacco", "vietata") or (z["m2f"] == 255).mean() > 0.95:
                continue                                                     # senza maestro: niente etichetta a 61 classi
            fr = os.path.basename(p)[:-4]
            lc = cv2.imread(f"{T.BASE}lab/{sess}/{fr}.png", 0)
            lab = etichetta61(z, sess, lc)
            rel = f"asmile-001/{sess}/{fr}.png"
            for sub, im in (("img", z["rif"]), ("lab", lab)):
                q = os.path.join(OUT, sub, rel); os.makedirs(os.path.dirname(q), exist_ok=True); cv2.imwrite(q, im)
            u, c = np.unique(lab[lab != 255], return_counts=True)
            righe.append(dict(file="img/" + rel, unita="asmile-001", sessione=sess, frame=int(fr[1:]), t=round(t, 2), insieme=g,
                              _root=OUT, lab_hr=None, pixel={str(int(a)): int(b) for a, b in zip(u, c)},
                              cordolo_stereo=int((lc == 1).sum()) if lc is not None else 0,
                              provenienza="maestro (sfondo Mask2Former + cose SAM 3, camera left portata alla rif con la stereo) + "
                                          "fascia cordolo confermata dalla stereo (cordoli_geo); occlusioni 255"))
            n[g] = n.get(g, 0) + 1
    with open(OUT + "set.jsonl", "w") as f:
        for r in righe:
            f.write(json.dumps(r) + "\n")
    tr = [r for r in righe if r["insieme"] == "allena"]
    controlla(tr)
    with open(OUT + "allena.jsonl", "w") as f:
        for r in tr:
            f.write(json.dumps(r) + "\n")
    print("set", n, "sessioni", len({r["sessione"] for r in righe}))
    json.dump(dict(gruppi=n, sessioni=sorted({r["sessione"] for r in righe})), open(OUT + "set_stato.json", "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--controlla"]:                                     # solo il controllo, sull'allena.jsonl gia' scritto
        controlla([json.loads(l) for l in open(OUT + "allena.jsonl")])
    else:
        main()
