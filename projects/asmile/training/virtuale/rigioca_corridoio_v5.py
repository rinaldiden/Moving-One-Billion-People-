#!/usr/bin/env python3
"""rigioca_corridoio_v5.py — CORRIDOIO DI ASMILE v5 (tempo_v5, video) + REGOLE (Daniele 04/12: "fallo").
Le regole di oggi (pi/autonomous/policy, importate come in rigioca_moto_relativo.py, NIENTE modificato) decidono la frenata, ma
"oggetto dentro il corridoio 1,30 m" si giudica sul corridoio PREDETTO da Asmile v5 (x(z) +- 0,65 m) invece che su quello di bordo.
Rigioco sulle due sessioni di PROVA 171330 e 173452 (mai viste in allenamento), in ordine di tempo, previsione v5 dell'ultimo passo
GIA' calcolato (solo passato, come a bordo; piu' vecchia di 0,5 s = si tiene il corridoio di bordo e si conta).
Due fonti di oggetti:
  A) REGISTRO DI BORDO (_asmile_bordo, ~3 Hz, piccolino a bordo): xr0/xr1 sono rispetto al corridoio di bordo; si spostano di
     x_bordo(z) - x_corridoio(z) a z = d + muso (come prove_corridoio.rigioca);
  B) CATENA DI BORDO, TUTTA ASMILE (Daniele 04/12: "deve vedere stop, ostacoli sul corridoio o altro. come sara' nella realta'") =
     VARIANTE PRINCIPALE: a ogni fotogramma a 5 Hz in ordine di tempo la segmentazione di Asmile (round4 c1 INT8, l'export per il Pi,
     onnxruntime) -> distanza STEREO delle due camere (calib dell'epoca) -> piccolino/oggetti.py (senza piede a terra) + LINEA DI STOP
     e CARTELLO STOP dalle maschere (oggetti.py a bordo NON li produce: aggiunti qui, fonte 'stop' che la policy gia' tratta) ->
     dentro/fuori il corridoio in prova -> regole di oggi. Chiave 'bordo_asmile' nel json. Diagnosi per ogni frenata di Daniele.
Corridoi: bordo (oggi), v5 (Asmile video), vero (oracolo col senno di poi: il massimo ottenibile, non realizzabile a bordo).
Misure: frenate di Daniele prese (STOP/EMERGENZA in moto da 2 s prima a 0,5 s dopo l'inizio), episodi in moto, emergenze, frenate in
piu' al minuto in moto (episodi dentro i tratti in moto del maestro senza una frenata di Daniele che comincia entro 2 s o in corso),
e PERICOLOSI = frenate di Daniele prese col corridoio di bordo e perse col v5. Nessuna soglia toccata (parametri della policy di oggi).
Uscite: training/virtuale/risultati_corridoio_v5_regole.json (git) + ~/.asmile_seg_models/pi/runs/tempo_v5/regole_<sess>.json (video)
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/rigioca_corridoio_v5.py [--senza-stereo]
ROUND5 (04/12, opzioni; senza opzioni il rigioco e' IDENTICO a quello del commit 1a876b23):
  --seg <onnx> --tag r5   stessa catena con un'altra segmentazione; uscite risultati_corridoio_v5_regole_<tag>.json,
                          regole_<sess>_<tag>.json, catena_<sess>_<tag>.npz (le uscite di prima restano)
  --lr                    VARIANTE stereo: controllo destra-sinistra vero (seconda SGBM con la destra come riferimento, immagini
                          specchiate); pixel con |d_sx - d_dx| > LR_MAX_PX = non validi. Copia qui, pi/ non toccato.
  --linea                 VARIANTE regola: frena (STOP) per una linea/cartello di stop visto nel corridoio se d <= spazio di frenata
                          dolce (profilo 'frenata' di oggi) e v > LINEA_V_MIN; dopo esser stati fermi stop_fermo_s la stessa
                          zona si ignora per stop_ignora_s (segnaletica di policy_001.json). Valori da far firmare a Daniele.
ARANCIONE (05/12, Daniele: "prendi un giro campione e misura Asmile rispetto a me reale con il corridoio arancione"):
  --arancione             aggiunge il corridoio ARANCIONE = linea Tesla T4 (training/traiettoria/corridoio_due_letture.py, variante
                          T4 di risultati_linea_tesla.json: tabella sterzo (gradi) -> curvatura misurata, dritto vero dall'epoca, clotoide
                          dalle due ultime letture, ritorno al dritto L 1,5 m), ricalcolato dai sensori fino all'istante di ogni
                          fotogramma (solo passato, come a bordo). Tag di default 'arancione'. Per ogni frenata IN PIU' dice cosa
                          vedeva Asmile (classe, distanza, dentro l'arancione ma fuori dal percorso vero? vicino < 1,5 m? il maestro
                          SAM 3 + stereo vede qualcosa li'?). Uscita in piu': arancione_<sess>.npz (t_ms, x) per il video.
  --sessioni a,b,...      sessioni da rigiocare (default le due di prova). Senza rigioco_<sess>.npz di tempo_v5 (es. 114254) il
                          corridoio v5 manca e quello di bordo si ricostruisce da k_bordo del maestro con L 2,5 m (stessa formula
                          di tempo_v5.prior_bordo, verificata uguale a x_bordo dei npz entro 1e-6 m).
"""
import argparse, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ASM, "training", "traiettoria"), os.path.join(ASM, "training", "perception_pipeline"),
          os.path.join(ASM, "training", "segmentation", "modello_pi"), os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "logger", "depth")):
    sys.path.insert(0, p)
import rigioca_moto_relativo as RG          # noqa: E402
import prove_corridoio as PC                # noqa: E402

PROVA = [("session_20261203_171330", "asmile_20261203_171331.jsonl"), ("session_20261203_173452", "asmile_20261203_173452.jsonl")]
MV = os.path.join(ASM, "asmile-loggers", "_maestro_video")
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
OUT = os.path.join(HERE, "risultati_corridoio_v5_regole.json")
MUSO = PC.MUSO; ZG = PC.ZG; VECCHIO_S = 0.5; HW = PC.HW
agisce = lambda x: x[2] in ("STOP", "EMERGENZA") and x[1] > RG.IN_MOTO


def leggi(sess):
    L = [json.loads(l) for l in open(os.path.join(MV, f"{sess}.jsonl"))]
    fot = [x for x in L if x["tipo"] == "fotogramma"]
    xv = np.array([[np.nan if q is None else q for q in f["x_vero"]] for f in fot])
    ev = [x for x in L if x["tipo"] == "frenata" and not x.get("prova")]
    # 06/12 (correzioni 27-28): fuori anche le frenate che Daniele nel registro ha segnato come PROVA (solo_freno_come) o NON SUE
    # (non_daniele); la lista resta nella testa della sessione per i rapporti
    import esclusioni_daniele as ED
    ev, L[0]["frenate_escluse"] = ED.filtra_frenate(sess, ev)
    pr = os.path.join(RUN, f"rigioco_{sess}.npz")
    if not os.path.exists(pr):                    # niente v5 per questa sessione: bordo da k_bordo (= tempo_v5.prior_bordo, L 2,5 m)
        xb = np.array([PC.percorso_k(f["k_bordo"], 2.5) for f in fot])
        return L[0], fot, ev, np.array([f["t_ms"] for f in fot]) / 1000.0, None, xb, xv
    rg = np.load(pr)
    return L[0], fot, ev, rg["t_ms"] / 1000.0, rg["x"], rg["x_bordo"], xv


def registro_di(sess):
    """file del registro di bordo della sessione (prima riga 'sessione')."""
    for s, f in PROVA:
        if s == sess:
            return f
    for f in sorted(os.listdir(RG.BORDO)):
        if f.endswith(".jsonl"):
            try:
                if json.loads(open(os.path.join(RG.BORDO, f)).readline()).get("sessione") == sess:
                    return f
            except ValueError:
                pass
    raise SystemExit(f"registro di bordo di {sess} non trovato")


def corridoio_arancione(testa, fot):
    """x(ZG) del corridoio ARANCIONE (linea Tesla T4) a ogni fotogramma, dai sensori fino all'istante del fotogramma (causale)."""
    from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, linea_tesla
    RIS = json.load(open(os.path.join(ASM, "training", "traiettoria", "risultati_linea_tesla.json")))
    par = dict(PARAMETRI, **{k: (float("inf") if v == "inf" else v) for k, v in RIS["varianti"]["T4_tesla_clotoide_ritorno_migliore"].items()})
    par = linea_tesla(par)                                  # tabella in gradi + dritto vero dall'epoca (07/12)
    D = PC.prepara(PC.carica(os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors", testa["sensori"])))
    c = CorridoioDueLetture(D["cal"], params=par)           # calib sterzo dell'epoca del giro
    X = np.full((len(fot), len(ZG)), np.nan); j = 0
    for n, r in enumerate(fot):
        tf_ = r["t_ms"] / 1000.0
        while j < len(D["t"]) and D["t"][j] <= tf_:
            c.update(D["t"][j], D["st"][j], D["cum"][j], D["gz"][j]); j += 1
        if j:
            X[n] = c.x_percorso(ZG)
    return X


def dettaglio_in_piu(in_piu, ser, cs, cs_vero, fot, tfot):
    """per ogni frenata IN PIU': cosa vedeva Asmile (oggetto critico), se sta anche nel percorso VERO, se e' vicino < 1,5 m, se il
    maestro (SAM 3 + stereo, fotogramma piu' vicino) vede un oggetto li' (entro max(1 m, 30% d) e 1 m di lato)."""
    import re
    MOB = {"vulnerabile": ("persona", "bici", "animale"), "veicolo": ("veicolo",)}
    tcs = np.array([c[0] for c in cs]); out = []
    for e in in_piu:
        k = int(np.argmin(np.abs(tcs - e["t"]))) if len(tcs) else None          # e["t"] e' arrotondato a 0,01 s
        k = k if k is not None and abs(tcs[k] - e["t"]) < 0.02 else None; o = None
        if k is not None:
            bl = cs[k][2]; den = [b for b in bl if b.get("zona") == "dentro" or b.get("fonte") == "stop"]
            m = re.search(r"a (\d+\.\d+) m", e["motivo"] or ""); cat = e.get("categoria")
            pool = [b for b in (den or bl) if cat not in MOB or b["classe"] in MOB[cat]] or den or bl
            if pool and m:                 # l'oggetto della regola = quello con la distanza scritta nel motivo
                o = min(pool, key=lambda b: abs(b["d"] - float(m.group(1))))
            elif pool:
                o = min(pool, key=lambda b: b["d"])
        r = dict(e, classe=o["classe"] if o else None, d=o["d"] if o else None, fonte=o.get("fonte") if o else None,
                 x=o.get("x") if o else None, zona_arancione=o.get("zona") if o else None)
        cl, d = r["classe"], r["d"]
        if o is not None and o.get("x") is not None:
            # geometria: l'oggetto (x +- larghezza/2) tocca la fascia 1,30 m attorno al percorso VERO alla sua distanza?
            nv = int(np.argmin(np.abs(tfot - e["t"]))); xv = np.array([np.nan if q is None else q for q in fot[nv]["x_vero"]])
            z = d + MUSO; w2 = max(0.5 * (o["xr1"] - o["xr0"]), 0.0)
            if np.isfinite(xv).sum() >= 2 and z <= ZG[np.isfinite(xv)][-1]:
                xc = float(np.interp(z, ZG[np.isfinite(xv)], xv[np.isfinite(xv)]))
                r["zona_percorso_vero"] = "dentro" if abs(o["x"] - xc) <= HW + w2 else "fuori"
                r["scarto_dal_vero_m"] = round(abs(o["x"] - xc) - w2 - HW, 2)
            else:
                r["zona_percorso_vero"] = "percorso vero non arriva li'"
        r["vicino_sotto_1_5m"] = d is not None and d < 1.5
        con = [n for n in range(len(fot)) if "sam3" in fot[n] and abs(tfot[n] - e["t"]) <= 0.5]
        n = min(con, key=lambda n: abs(tfot[n] - e["t"])) if con else None
        m3 = [q for q in (fot[n].get("sam3") or []) if q.get("d") is not None] if n is not None else []
        if n is None:
            r["maestro_conferma"] = "maestro senza SAM 3 entro 0,5 s"
        elif o is not None and o.get("x") is not None and d is not None:
            ok = [q for q in m3 if abs(q["d"] - (d + MUSO)) <= max(1.0, 0.3 * d) and abs(q["x"] - o["x"]) <= 1.0]
            r["maestro_conferma"] = f"{ok[0]['nome']} a {ok[0]['d']} m" if ok else "nessun oggetto del maestro li'"
        else:
            r["maestro_conferma"] = None
        r["maestro_vede_entro_15m"] = sorted(f"{q['nome']} {q['d']} m x {q['x']}" for q in m3 if q["d"] <= 15)[:4]
        out.append(r)
    return out


def corridoio_a(t, tf, X):
    """x(ZG) dell'ultimo passo con t_f <= t (solo passato); None se piu' vecchio di VECCHIO_S."""
    j = int(np.searchsorted(tf, t + 1e-6)) - 1
    if j < 0 or t - tf[j] > VECCHIO_S:
        return None
    return X[j]


def riempi(x):
    ok = np.isfinite(x)
    return np.interp(ZG, ZG[ok], x[ok]) if ok.sum() >= 2 else None


# ------------------------------------------------------------------------------------------------ A: registro di bordo
def campioni_registro(f, tf, Xb, Xc):
    """sposta gli oggetti del registro dal corridoio di bordo al corridoio Xc (stessi passi del rigioco v5)."""
    cs = RG.campioni(os.path.join(RG.BORDO, f)); out = []; vecchi = 0
    for t, v, bl, cosa in cs:
        xb = corridoio_a(t, tf, Xb); xc = corridoio_a(t, tf, Xc)
        if xc is not None:
            xc = riempi(xc)
        if xb is None or xc is None:
            vecchi += 1; out.append((t, v, bl, cosa)); continue
        nb = []
        for o in bl:
            z = min(max(o["d"] + MUSO, ZG[0]), ZG[-1]); dl = float(np.interp(z, ZG, xb) - np.interp(z, ZG, xc))
            nb.append(dict(o, xr0=o["xr0"] + dl, xr1=o["xr1"] + dl))
        out.append((t, v, nb, cosa))
    return out, vecchi


# ------------------------------------------------------------------------------------------------ B: CATENA DI BORDO (tutta Asmile)
SEG_INT8 = os.path.expanduser("~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx")
LR_MAX_PX = 1.0               # variante --lr: scarto massimo fra disparita' sinistra e destra (px a mezza risoluzione)
LINEA_V_MIN = 1.0             # variante --linea: sotto 1 m/s (3,6 km/h) la linea non fa frenare (gia' quasi fermi)
STOP_RAGGIO_M = 0.5            # come percezione.py: linea di stop se sta entro corridoio + 0,5 m


def stop_dalle_maschere(classi, Z, cor, ogg, id_linea, id_cartello, muso):
    """LINEA DI STOP e CARTELLO STOP dalle maschere di Asmile, distanza STEREO per cella (36x64). piccolino/oggetti.py a bordo NON
    li produce (la linea e' 'suolo', il cartello e' un 'ostacolo' qualsiasi): qui si aggiungono come blob fonte='stop' che la policy
    di oggi gia' sa trattare (mondo.py: stop line). Il cartello (a lato) vale come linea alla sua distanza se e' entro 3 m dal corridoio."""
    import cv2
    out = []
    for idc, nome, lat in ((id_linea, "linea", STOP_RAGGIO_M), (id_cartello, "cartello", 3.0)):
        q = cv2.resize((classi == idc).astype(np.float32), (ogg.wc, ogg.hc), interpolation=cv2.INTER_AREA)
        m = (q >= 0.25) & np.isfinite(Z)
        if m.sum() < 2:
            continue
        zz = Z[m]; X = ((ogg.u[None, :] - ogg.cx) * Z / ogg.f)[m]
        k = np.argsort(zz)[: max(2, len(zz) // 3)]
        z = float(np.median(zz[k])); x = float(np.median(X[k]))
        if not (muso < z <= 15.0):
            continue
        xp = float(cor.x_percorso(np.array([z]))[0])
        if abs(x - xp) <= HW + lat:
            out.append(dict(d=round(z - muso, 2), xr0=-0.3, xr1=0.3, h=0.0, classe="stop line", fonte="stop", da=nome, x=round(x, 2)))
    return out


def controllo_lr(per, Lh, Rh, disp):
    """VARIANTE --lr: disparita' con la DESTRA come riferimento (specchio, SGBM, specchio) e confronto pixel per pixel."""
    import cv2
    dR = per.sgbm.compute(cv2.flip(Rh, 1), cv2.flip(Lh, 1)).astype(np.float32)[:, ::-1] / 16.0
    H, W = disp.shape
    uu = np.arange(W)[None, :].repeat(H, 0); yy = np.arange(H)[:, None].repeat(W, 1)
    ur = np.clip(np.round(uu - disp).astype(int), 0, W - 1)
    return np.abs(disp - dR[yy, ur]) <= LR_MAX_PX


def catena_bordo(sess, testa, fot, corridoi, seg_path=None, lr=False):
    """{nome_corridoio: [(t, v, blobs, 'campione')]} + per il video (classi 144x256 e blob v5 per fotogramma).
    A ogni fotogramma (5 Hz, in ordine di tempo): segmentazione di ASMILE (round4 c1 INT8, la stessa esportata per il Pi, onnxruntime
    CPU) -> stereo SGBM delle due camere (avoid_collision.percezione, calib dell'epoca) -> oggetti.py (distanza stereo per cella, niente
    piede a terra) + linea/cartello di stop dalle maschere -> rispetto al corridoio in prova."""
    import cv2, onnxruntime as ort
    import maestro_video as M
    from stereo_common import Calib
    from avoid_collision.percezione import Percezione, carica_config
    from piccolino.oggetti import CROP, W_IN, H_IN
    cl_nomi = {c["it"]: c["id"] for c in json.load(open(os.path.join(ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]}
    sd = os.path.join(ASM, "asmile-loggers", "asmile-001", sess)
    cal = Calib.load(os.path.join(ASM, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]; nT = float(np.linalg.norm(cal.T)); B = nT / (1000.0 if nT > 10 else 1.0)
    per = Percezione(carica_config(), f, cx, B, fattore=0.5, cy_full=cy); dmin = per.c["disp_min_px"]
    ogg = M.OggettiStereo(f, cx, cy, montaggio_path=os.path.join(ASM, testa["montaggio"]))
    so = ort.SessionOptions(); so.intra_op_num_threads = 2
    seg = ort.InferenceSession(seg_path or SEG_INT8, so, providers=["CPUExecutionProvider"]); nin = seg.get_inputs()[0].name
    tR = M.leggi_tms(os.path.join(sd, "frames_right.csv")); tL = M.leggi_tms(os.path.join(sd, "frames_left.csv"))
    voglio = {r["frame"]: n for n, r in enumerate(fot)}
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2
    gR = M.gray_frames(sd + "_right.h264"); gL = M.gray_frames(sd + "_left.h264"); jL, Lf = -1, None
    out = {k: [None] * len(fot) for k in corridoi}; viste = {k: [None] * len(fot) for k in corridoi}; cls_small = np.zeros((len(fot), 144, 256), np.uint8)
    for i, g in enumerate(gR):
        if i > max(voglio):
            break
        while jL < len(tL) - 1 and (jL < 0 or abs(tL[jL + 1] - tR[i]) <= abs(tL[jL] - tR[i])):
            Lf = next(gL); jL += 1
        if i not in voglio:
            continue
        n = voglio[i]; r = fot[n]
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR); rectR = cv2.remap(Lf, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
        img = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (W_IN, H_IN), interpolation=cv2.INTER_AREA)
        classi = seg.run(None, {nin: img[None, None].astype(np.float32)})[0][0].astype(np.uint8)
        cls_small[n] = cv2.resize(classi, (256, 144), interpolation=cv2.INTER_NEAREST)
        Lh = cv2.resize(rect, (640, 400), interpolation=cv2.INTER_AREA); Rh = cv2.resize(rectR, (640, 400), interpolation=cv2.INTER_AREA)
        disp = per.disparita_ridotta(Lh, Rh)
        if lr:
            per.valida = per.valida & controllo_lr(per, Lh, Rh, disp)
        Z = M.distanza_celle(disp, per.valida, per.fh, B, x0 // 2, y0 // 2, cw // 2, ch // 2, dmin)
        for k, X in corridoi.items():
            x = riempi(X[n]) if X[n] is not None else None
            if x is None:
                x = np.zeros(len(ZG))
            cv_ = M.CorVero(x, MUSO)
            bl = [dict(d=o["d"], xr0=o["xr0"], xr1=o["xr1"], h=o["h"], classe=o["classe"], fonte=o["fonte"], zona=o["zona"],
                       x=round(0.5 * (o["xs0"] + o["xs1"]), 2)) for o in ogg.misura(classi, Z, cv_)]
            bl += stop_dalle_maschere(classi, Z, cv_, ogg, cl_nomi["linea di stop a terra"], cl_nomi["cartello stop"], MUSO)
            out[k][n] = (r["t_ms"] / 1000.0, r["v"], bl, "campione")
            viste[k][n] = bl
    gR.close(); gL.close()
    return {k: [c for c in v if c is not None] for k, v in out.items()}, viste, cls_small


def gira_completo(cs, trio, linea=False):
    """come rigioca_moto_relativo.gira ma tiene anche l'oggetto critico (classe, distanza) per dire PERCHE' frena.
    linea=True: VARIANTE regola linea di stop (vedi --linea), sopra le regole di oggi (non toglie mai una loro frenata)."""
    carica, Mondo, Policy = trio
    import importlib
    R = importlib.import_module("policy.regole")
    P = carica(); m, p, out = Mondo(P), Policy(P), []
    S = P["segnaletica"]; fermo_da, ignora_fino = None, -1.0
    for t, v, bl, _ in cs:
        sc = m.aggiorna(t, v, bl)
        o = p.passo(t, sc); cr = o.get("critico") or {}
        riga = (t, v, o["stato"], o.get("allerta", False), o["motivo"], cr.get("cat"), cr.get("classe"), cr.get("d"))
        if linea:
            st = sc.get("stop")
            if v < 0.3:
                fermo_da = t if fermo_da is None else fermo_da
                if t - fermo_da >= S["stop_fermo_s"]:
                    ignora_fino = t + S["stop_ignora_s"]
            else:
                fermo_da = None
            if (st is not None and t > ignora_fino and v > LINEA_V_MIN and o["stato"] not in ("STOP", "EMERGENZA")
                    and st["d"] - S["stop_davanti_m"] <= R.spazio(v, P["profili"]["frenata"])):
                riga = (t, v, "STOP", False, f"linea di stop a {st['d']:.1f} m (variante --linea)", "segnaletica", "stop line", st["d"])
        out.append(riga)
    return out


def diagnosi(e, ser, cs, campioni_maestro):
    """per una frenata di Daniele: l'ha presa la catena di bordo? se no, cosa vedeva la segmentazione di Asmile nei 2 s prima."""
    t = e["t_ms"] / 1000
    w = [c for c in cs if t - RG.ANTICIPO_S <= c[0] <= t + RG.TOLL_S]
    st = [x for x in ser if t - RG.ANTICIPO_S <= x[0] <= t + RG.TOLL_S]
    presa = any(agisce(x) for x in st)
    stop = [o for c in w for o in c[2] if o["fonte"] == "stop"]
    mob = [o for c in w for o in c[2] if o["classe"] in ("persona", "bici", "veicolo", "animale")]
    den = [o for o in mob if o.get("zona") == "dentro"]
    altri = [o for c in w for o in c[2] if o.get("zona") == "dentro" and o["fonte"] != "sfondo" and o["classe"] not in ("persona", "bici", "veicolo", "animale")]
    m3 = [o for c in campioni_maestro for o in c.get("sam3", []) if o["classe"] in ("persona", "bici", "veicolo", "stop") and o["d"] <= 15]
    cosa = []
    if stop:
        s0 = min(stop, key=lambda o: o["d"]); cosa.append(f"stop visto ({s0['da']}) a {s0['d']:.1f} m")
    if den:
        o = min(den, key=lambda o: o["d"]); cosa.append(f"{o['classe']} DENTRO il corridoio a {o['d']:.1f} m")
    elif mob:
        o = min(mob, key=lambda o: o["d"]); cosa.append(f"{o['classe']} FUORI dal corridoio (a lato) a {o['d']:.1f} m")
    if altri:
        o = min(altri, key=lambda o: o["d"]); cosa.append(f"{o['classe']} dentro a {o['d']:.1f} m")
    if not cosa:
        cosa.append("niente nel corridoio")
    c = e["causa"]
    if presa:
        x = next(x for x in st if agisce(x)); perche = f"presa: {x[2]} per {x[6] or x[5] or '?'} a {x[7] if x[7] is not None else '?'} m ({x[4]})"
    elif c == "stop" and not stop:
        perche = "PERSA: STOP NON VISTO dalla segmentazione di Asmile" + (f" (SAM 3 del maestro lo vedeva: {m3[0]['nome']} a {m3[0]['d']} m)" if any(o['classe'] == 'stop' for o in m3) else "")
    elif c == "stop":
        perche = "PERSA: stop visto ma la policy non frena ancora (troppo lontano o gia' piano)"
    elif c in ("persona_bici", "veicolo") and den:
        perche = "PERSA: oggetto dentro ma la policy non lo giudica pericoloso (distanza/tempo al contatto)"
    elif c in ("persona_bici", "veicolo") and mob:
        perche = "PERSA: oggetto visto ma FUORI dal corridoio previsto"
    elif c in ("persona_bici", "veicolo"):
        perche = "PERSA: oggetto NON VISTO dalla segmentazione di Asmile" + (f" (SAM 3: {m3[0]['nome']} a {m3[0]['d']} m)" if m3 else "")
    elif c == "stretto":
        perche = "PERSA: passaggio stretto, nessun ostacolo dentro abbastanza vicino per le regole"
    else:
        perche = "PERSA: nessuna causa visibile (Daniele rallenta: nessuna regola deve frenare)"
    return dict(presa=presa, diagnosi=perche, asmile_vedeva="; ".join(cosa),
                stati=sorted({x[2] for x in st}))


# ------------------------------------------------------------------------------------------------ misure
def misura(ser, ev, tf, t0v, minuti):
    """ser: (t, v, stato, allerta, motivo, cat, ...)"""
    ep = RG.episodi(ser, agisce)
    vicino = lambda e: any(-0.5 <= x["t_ms"] / 1000 - e[0] <= 2.0 or x["t_ms"] / 1000 <= e[0] <= x["t_ms"] / 1000 + x["durata_s"] for x in ev)
    nei_tratti = lambda e: np.any(np.abs(tf - e[0]) < 0.3)
    in_piu = [e for e in ep if nei_tratti(e) and not vicino(e)]
    prese = {x["t_ms"]: any(agisce(s) for s in ser if x["t_ms"] / 1000 - RG.ANTICIPO_S <= s[0] <= x["t_ms"] / 1000 + RG.TOLL_S) for x in ev}
    return dict(frenate_daniele=len(ev), prese=sum(prese.values()), episodi_in_moto=len(ep),
                emergenze=sum(any(x[2] == "EMERGENZA" for x in e[2]) for e in ep), in_piu=len(in_piu),
                in_piu_al_minuto=round(len(in_piu) / max(minuti, 1e-6), 2),
                secondi_frena=round(sum(b[0] - a[0] for a, b in zip(ser, ser[1:]) if agisce(a)), 1)), prese, \
        [dict(video=f"{int((e[0] - t0v) // 60):02d}:{(e[0] - t0v) % 60:04.1f}", t=round(e[0], 2), durata_s=round(e[1] - e[0], 1),
              motivo=e[2][0][4], categoria=e[2][0][5]) for e in in_piu]


def cosa_cera(ser, t):
    st = [x for x in ser if t - RG.ANTICIPO_S <= x[0] <= t + RG.TOLL_S and agisce(x)]
    return f"{st[0][2]}: {st[0][4]} ({st[0][5]})" if st else ""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--senza-stereo", action="store_true")
    ap.add_argument("--seg", default=None); ap.add_argument("--tag", default=""); ap.add_argument("--lr", action="store_true")
    ap.add_argument("--linea", action="store_true"); ap.add_argument("--arancione", action="store_true")
    ap.add_argument("--sessioni", default=None, help="sessioni separate da virgola (default: le due di prova)"); a = ap.parse_args()
    if a.arancione and not a.tag:
        a.tag = "arancione"
    suf = f"_{a.tag}" if a.tag else ""
    sessioni = PROVA if not a.sessioni else [(x, registro_di(x)) for x in a.sessioni.split(",")]
    out_json = OUT[:-5] + suf + ".json"
    trio = RG.carica_policy(ASM); t0 = time.time()
    ris = dict(_nota="Corridoio di Asmile v5 (video) + regole di oggi, rigiocati sulle sessioni di PROVA (mai viste in allenamento). "
                     "Nessun parametro della policy toccato; la previsione v5 e' quella dell'ultimo passo gia' calcolato (solo passato). "
                     "'vero' = oracolo col percorso poi fatto da Daniele (non realizzabile, e' il massimo). Una frenata vera PERSA e' peggio "
                     "di tante frenate in piu'.", fonti={}, pericolosi=[])
    tot = {}
    for sess, freg in sessioni:
        testa, fot, ev, tf, Xv5, Xb, Xvero = leggi(sess); t0v = testa["t0_ms"] / 1000; minuti = len(fot) * 0.2 / 60
        serie = {}; nomi = ["bordo"] + (["v5"] if Xv5 is not None else []) + (["arancione"] if a.arancione else []) + ["vero"]
        Xara = None
        if a.arancione:
            Xara = corridoio_arancione(testa, fot)
            np.savez_compressed(os.path.join(RUN, f"arancione_{sess}.npz"), t_ms=np.array([r["t_ms"] for r in fot]), x=Xara)
        XC = {"bordo": None, "v5": Xv5, "arancione": Xara, "vero": Xvero}
        for nome in nomi:
            Xc = XC[nome]
            if Xc is None:
                cs = RG.campioni(os.path.join(RG.BORDO, freg)); vec = 0
            else:
                cs, vec = campioni_registro(freg, tf, Xb, Xc)
            serie[("registro", nome)] = (RG.gira(cs, trio), vec, cs)
        if not a.senza_stereo:
            cor = {"bordo": list(Xb)}
            if Xv5 is not None:
                cor["v5"] = list(Xv5)
            if Xara is not None:
                cor["arancione"] = list(Xara)
            cor["vero"] = [x if np.isfinite(x).sum() >= 2 else None for x in Xvero]
            st, viste, cls_small = catena_bordo(sess, testa, fot, cor, a.seg, a.lr)
            for nome, cs in st.items():
                serie[("bordo_asmile", nome)] = (gira_completo(cs, trio, a.linea), 0, cs)
            np.savez_compressed(os.path.join(RUN, f"catena_{sess}{suf}.npz"), classi=cls_small)
            ris.setdefault("frenate_catena_di_bordo", [])
            for x in ev:
                w = [r for r in fot if x["t_ms"] / 1000 - 2 <= r["t_ms"] / 1000 <= x["t_ms"] / 1000]
                dgb = diagnosi(x, serie[("bordo_asmile", "bordo")][0], st["bordo"], w)
                dg = diagnosi(x, serie[("bordo_asmile", "v5")][0], st["v5"], w) if "v5" in st else None
                rec = dict(sessione=sess, video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}",
                           v0_kmh=x["v0_kmh"], causa_maestro=x["causa"], causa_da=x["causa_da"],
                           presa_v5=dg["presa"] if dg else None, presa_corridoio_bordo=dgb["presa"], diagnosi=(dg or dgb)["diagnosi"],
                           asmile_vedeva=(dg or dgb)["asmile_vedeva"], stati=(dg or dgb)["stati"])
                if a.arancione:
                    dga = diagnosi(x, serie[("bordo_asmile", "arancione")][0], st["arancione"], w)
                    dgv = diagnosi(x, serie[("bordo_asmile", "vero")][0], st["vero"], w)
                    rec.update(presa_arancione=dga["presa"], presa_vero=dgv["presa"], diagnosi_arancione=dga["diagnosi"],
                               asmile_vedeva_arancione=dga["asmile_vedeva"], diagnosi_bordo=dgb["diagnosi"])
                ris["frenate_catena_di_bordo"].append(rec)
        for (fonte, nome), (ser, vec, cs) in serie.items():
            m, prese, in_piu = misura(ser, ev, tf, t0v, minuti)
            m["campioni"] = len(cs); m["campioni_senza_v5_recente"] = vec; m["minuti_in_moto"] = round(minuti, 1)
            if a.arancione and fonte == "bordo_asmile" and nome != "vero":
                in_piu = dettaglio_in_piu(in_piu, ser, cs, serie[("bordo_asmile", "vero")][2], fot, np.array([r["t_ms"] for r in fot]) / 1000.0)
            ris["fonti"].setdefault(fonte, {}).setdefault(nome, {})[sess] = dict(m, frenate_in_piu=in_piu)
            serie[(fonte, nome)] = (ser, vec, cs, prese)
        for fonte in sorted({k[0] for k in serie}):
            pb = serie[(fonte, "bordo")][3]
            for cn in [q for q in ("v5", "arancione") if q in nomi]:
                pv = serie[(fonte, cn)][3]
                for x in ev:
                    if pb[x["t_ms"]] and not pv[x["t_ms"]]:
                        pe = dict(fonte=fonte, sessione=sess, video=f"{int(x['t_video_s'] // 60):02d}:{x['t_video_s'] % 60:04.1f}",
                                  v0_kmh=x["v0_kmh"], causa_maestro=x["causa"], causa_da=x["causa_da"],
                                  fonti_perche=x.get("fonti"), bordo_faceva=cosa_cera(serie[(fonte, "bordo")][0], x["t_ms"] / 1000))
                        if a.arancione:
                            pe["corridoio"] = cn
                        ris["pericolosi"].append(pe)
            for nome in nomi:
                tot.setdefault((fonte, nome), []).append(ris["fonti"][fonte][nome][sess])
        # per il video: stati della policy (bordo e v5) nel tempo, fonte registro e stereo
        vid = {f"{fo}_{no}": [(round(x[0], 3), x[2], x[1], x[4], x[5]) + (tuple(x[6:8]) if len(x) > 6 else (None, None)) for x in serie[(fo, no)][0]]
               for (fo, no) in serie if no in ("bordo", "v5", "arancione")}
        if not a.senza_stereo:
            for no in ("v5", "arancione"):
                if no in viste:
                    vid[f"viste_{no}"] = viste[no]
        json.dump(dict(sessione=sess, serie=vid, frenate=[dict(t=x["t_ms"] / 1000, video_s=x["t_video_s"], causa=x["causa"],
                                                               prese={f"{fo}_{no}": bool(serie[(fo, no)][3][x["t_ms"]]) for (fo, no) in serie})
                                                          for x in ev]),
                  open(os.path.join(RUN, f"regole_{sess}{suf}.json"), "w"))
    ris["totale"] = {}
    for (fonte, nome), lst in tot.items():
        s = {k: sum(x[k] for x in lst) for k in ("frenate_daniele", "prese", "episodi_in_moto", "emergenze", "in_piu", "campioni", "campioni_senza_v5_recente")}
        s["minuti_in_moto"] = round(sum(x["minuti_in_moto"] for x in lst), 1); s["in_piu_al_minuto"] = round(s["in_piu"] / s["minuti_in_moto"], 2)
        if a.arancione or a.sessioni:
            s["sessioni"] = len(lst)
        ris["totale"].setdefault(fonte, {})[nome] = s
    ris["minuti_mac"] = round((time.time() - t0) / 60, 1)
    ris["opzioni"] = dict(seg=a.seg or SEG_INT8, tag=a.tag, lr=a.lr, linea=a.linea)
    if a.arancione or a.sessioni:
        ris["opzioni"].update(arancione=a.arancione, sessioni=[x for x, _ in sessioni])
    json.dump(ris, open(out_json, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(dict(totale=ris["totale"], pericolosi=ris["pericolosi"]), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
