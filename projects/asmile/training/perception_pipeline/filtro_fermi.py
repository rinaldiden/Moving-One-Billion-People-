#!/usr/bin/env python3
"""filtro_fermi.py — i pezzi di video FERMI non vanno al maestro (Daniele 04/12: "i pezzi di video fermi in officina o fermi
dove non estraiamo niente non li devi passare in segmentazione ma eliminare direttamente. ed elaborare solo quelli buoni").

Come (veloce: niente SAM 3, solo i fotogrammi chiave del h264, ~1 al secondo, 160x100 grigio; 108 min di video ~20 s):
  - moto dal VIDEO: mediana dei blocchi 10x10 della differenza fra due fotogrammi chiave consecutivi (tutta la scena si sposta
    = la bici si muove; una persona che passa in officina muove pochi blocchi e la mediana resta ~0). Misurato 04/12 su
    session_20261203_114254: ferma 0,2, in moto 10-50, ripartenza lenta ~1,3 -> soglia MOTO_VIDEO 3,0 dopo mediana su 3 s;
  - moto dai SENSORI (#001, se c'e' l'estratto dell'ombra _ombra_freno/<sess>.jsonl, aggancio gia' verificato): ruota > 1 m/s;
  - in moto = video O sensori per almeno MIN_MOTO_S (10 s) di fila; ogni tratto si allarga di CONTESTO_S prima e dopo (regola dei
    6 s); due tratti separati da una fermata < FERMATA_TIENI_S si uniscono (semaforo, stop, pedone: e' una situazione).
04/12 Daniele: "basta che vedi i video con imu che si muove davvero non con imu ferma" -> il moto lo DECIDE L'IMU quando c'e'
  (#001: CSV del sensor_hub dello stesso avvio, aggancio di ombra_estrai_001.scegli_file_sensori): finestre di 1 s, giroscopio
  |g - bias| (bias = media delle finestre piu' quiete) con mediana su 3 s > GYRO_MOTO_DPS, E ruota > 1 m/s se la ruota c'e'
  (bici sul banco con la ruota che gira: giroscopio fermo; bici portata a mano: ruota ferma). Misurato 04/12: con ruota > 1 m/s
  il giroscopio supera 2,0 dps nel 97-100% delle finestre (171330, 173452, 114254, 144304); ferma 0,3-1% (garage 115553,
  officina 165352), soste al semaforo 0,7-5%. La deviazione dell'accelerazione non separa (garage p90 0,19 g, moto 0,25): non usata.
  Il video (differenza di scena) decide SOLO se l'IMU manca; e' comunque calcolato e scritto (decisione_video) per confronto.
Decisione (soglie: tratto >= 10 s in moto, sessione >= 60 s buoni): secondi buoni < MIN_BUONI_S -> "ferma"; buoni >= 90% -> "buona"; altrimenti "mista" (il maestro segmenta solo i tratti).
MAI "ferma" (decisione "buona" forzata, col motivo) se la sessione ha frenate/sterzate di Daniele (manovre_001.csv), casi dubbi o
un confronto dell'ombra (_confronti/).
Scrive asmile-loggers/_filtro_fermi/<sess>.json (+ <sess>_mosaico.jpg per ferme e miste). Con --prova non tocca niente altro.
Uso: python3 filtro_fermi.py <sessione> [--dir asmile-loggers/asmile-001]      oppure   --coda  (tutte quelle in coda_maestro)
"""
import argparse, csv, glob, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGS = os.path.join(ROOT, "asmile-loggers")
OUT = os.path.join(LOGS, "_filtro_fermi")
# 04/12 prima prova: in officina chi sposta la bici o la camera sul banco fa 'moto' per qualche secondo (fe73ac28: 78 s su
# 108 min). Un tratto vale solo se in moto per almeno 10 s di fila, e la sessione e' 'ferma' sotto 60 s buoni in tutto.
MOTO_VIDEO, V_MOTO_MS, MIN_MOTO_S, CONTESTO_S, FERMATA_TIENI_S, MIN_BUONI_S = 3.0, 1.0, 10, 6, 60, 60
GYRO_MOTO_DPS = 2.0
M_PER_COUNT = None
# 04/12: sessioni che col video erano buone/miste e con l'IMU diventano ferme: NON si cancellano finche' Daniele non conferma
DA_CONFERMARE = os.path.join(HERE, "filtro_fermi_da_confermare.json")
BUCO_S = 3
W, H = 160, 100


def chiavi(video):
    """indici (nel video) dei fotogrammi chiave, dai pacchetti: niente decodifica"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=flags", "-of", "csv=p=0", video],
                       capture_output=True, text=True)
    return [i for i, l in enumerate(r.stdout.split()) if "K" in l]


def decodifica_chiavi(video, scala=(W, H)):
    raw = subprocess.run(["nice", "-n", "15", "ffmpeg", "-v", "quiet", "-skip_frame", "nokey", "-i", video, "-vf",
                          f"scale={scala[0]}:{scala[1]},format=gray", "-vsync", "0", "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(raw) // (scala[0] * scala[1])
    return np.frombuffer(raw[:n * scala[0] * scala[1]], np.uint8).reshape(n, scala[1], scala[0])


def t_ms_fotogrammi(sd):
    out = []
    try:
        for r in csv.DictReader(open(os.path.join(sd, "frames_left.csv"), errors="ignore")):
            try:
                out.append(int(r["t_ms"]))
            except (TypeError, ValueError):
                break                                       # ultima riga tagliata (registrazione interrotta)
    except (OSError, KeyError):
        pass
    return out


def v_sensori(cart, sess):
    """frame -> velocita' ruota (m/s) dall'estratto dell'ombra (solo #001, aggancio gia' verificato)"""
    p = os.path.join(cart, "_ombra_freno", sess + ".jsonl"); v = {}
    if os.path.exists(p):
        for l in open(p):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            if "f" in r and r.get("v") is not None:
                v[int(r["f"])] = float(r["v"])
    return v


def imu_moto(cart, sess, tf):
    """#001: (t_ms per secondo, moto per secondo, info) dal CSV sensor_hub dello stesso avvio; None se non c'e' (-> video)."""
    global M_PER_COUNT
    sd = os.path.join(cart, sess)
    try:
        off = json.load(open(os.path.join(sd, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
        sys.path.insert(0, os.path.join(ROOT, "training", "freno"))
        import ombra_estrai_001 as E
        f, perche = E.scegli_file_sensori(sess, tf[0], tf[-1], off, cart)
    except Exception as e:
        return None, f"sensori non agganciabili: {e}"
    if f is None:
        return None, f"sensori: {perche}"
    if M_PER_COUNT is None:
        M_PER_COUNT = json.load(open(os.path.join(ROOT, "config", "corridoio_001.json")))["parametri"]["m_per_count_ruota"]
    t, g, w = [], [], []
    for r in csv.DictReader(open(f, errors="ignore")):
        try:
            tt = int(r["t_ms"])
        except (TypeError, ValueError):
            continue
        if tt < tf[0] or tt > tf[-1]:
            continue
        try:
            g.append((float(r["imu_gx_dps"]), float(r["imu_gy_dps"]), float(r["imu_gz_dps"]))); t.append(tt)
            w.append(float(r["enc_wheel_cum"]) if r.get("enc_wheel_cum") else np.nan)
        except (TypeError, ValueError):
            continue
    if len(t) < 500:                                        # meno di ~10 s di IMU: non decide
        return None, f"sensori: solo {len(t)} righe IMU nella sessione"
    t, g, w = np.array(t), np.array(g), np.array(w)
    win = (t - tf[0]) // 1000; nw = int(win.max()) + 1
    cnt = np.bincount(win, minlength=nw)
    ok = cnt > 5
    gm = np.stack([np.bincount(win, g[:, j], nw) for j in range(3)], 1) / np.maximum(cnt, 1)[:, None]
    q = np.array([np.abs(g[win == i] - gm[i]).mean() if ok[i] else np.inf for i in range(nw)])   # quiete della finestra
    bias = gm[ok & (q <= np.quantile(q[ok], 0.1))].mean(0)
    gn = np.linalg.norm(g - bias, axis=1)
    gw = np.bincount(win, gn, nw) / np.maximum(cnt, 1); gw[~ok] = 0.0
    gf = np.array([np.median(gw[max(0, i - 1):i + 2]) for i in range(nw)])
    ruota = not np.all(np.isnan(w))
    moto = gf > GYRO_MOTO_DPS
    if ruota:
        v = np.zeros(nw)
        for i in np.nonzero(ok)[0]:
            x = w[win == i]; x = x[~np.isnan(x)]
            v[i] = (x.max() - x.min()) * M_PER_COUNT if len(x) else 0.0
        moto = moto & (v > V_MOTO_MS)
    tt = [int(tf[0] + 1000 * i + 500) for i in range(nw)]
    return (tt, list(moto), dict(file=os.path.basename(f), bias_dps=[round(float(x), 2) for x in bias], ruota=ruota,
                                 gyro_p90=round(float(np.quantile(gf, 0.9)), 2))), None


def motivi_tieni(unita, sess):
    m = []
    man = os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv")
    if os.path.exists(man):
        n = sum(1 for r in csv.DictReader(open(man)) if r.get("sessione_video") == sess and r.get("chi") == "Daniele"
                and r.get("tipo") in ("frenata", "sterzata"))
        if n:
            m.append(f"{n} frenate/sterzate di Daniele")
    q = 0
    for f in glob.glob(os.path.join(HERE, "casi_dubbi", "queue", "*.json")):
        try:
            q += json.load(open(f)).get("session") == sess
        except (OSError, ValueError):
            pass
    if q:
        m.append(f"{q} casi dubbi")
    if glob.glob(os.path.join(LOGS, unita, "_confronti", f"confronto_{sess.replace('session_', '')}*.md")):
        m.append("confronto dell'ombra")
    return m


def tratti_da(moto, t):
    """moto: bool per fotogramma chiave; t: t_ms di ciascuno -> tratti buoni [[t0, t1], ...] in t_ms del video"""
    moto, n = list(moto), len(moto)
    i = 0
    while i < n:                                            # buchi brevi (<= BUCO_S) dentro il moto: rallentamenti, non fermate
        if not moto[i]:
            j = i
            while j < n and not moto[j]:
                j += 1
            if 0 < i and j < n and (t[j] - t[i - 1]) / 1000 <= BUCO_S + 1:
                moto[i:j] = [True] * (j - i)
            i = j
        else:
            i += 1
    seg, i = [], 0
    while i < n:
        if moto[i]:
            j = i
            while j + 1 < n and moto[j + 1]:
                j += 1
            if (t[j] - t[i]) / 1000 + 1 >= MIN_MOTO_S:
                seg.append([t[i] - CONTESTO_S * 1000, t[j] + CONTESTO_S * 1000])
            i = j + 1
        else:
            i += 1
    out = []
    for a, b in seg:
        if out and a - out[-1][1] < FERMATA_TIENI_S * 1000:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    if t:
        out = [[max(a, t[0]), min(b, t[-1])] for a, b in out]
    return out


def mosaico(video, idx_chiavi, scelti, dest):
    """3x3 fotogrammi chiave 320x200 (prova di cosa c'era) -> jpg"""
    import cv2
    g = decodifica_chiavi(video, (320, 200))
    if not len(g):
        return None
    pos = np.linspace(0, len(g) - 1, 9).astype(int) if scelti is None else scelti
    tiles = [cv2.putText(cv2.cvtColor(g[k], cv2.COLOR_GRAY2BGR), f"{k} s", (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
             for k in pos[:9]]
    while len(tiles) < 9:
        tiles.append(np.zeros((200, 320, 3), np.uint8))
    cv2.imwrite(dest, np.vstack([np.hstack(tiles[r * 3:r * 3 + 3]) for r in range(3)]), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return dest


def analizza(unita, sess, cart=None, scrivi=True):
    cart = cart or os.path.join(LOGS, unita)
    video = os.path.join(cart, f"{sess}_left.h264")
    sd = os.path.join(cart, sess)
    tf = t_ms_fotogrammi(sd)
    k = chiavi(video)
    g = decodifica_chiavi(video).astype(np.int16)
    if len(g) < 2 or not tf:
        return dict(unita=unita, sessione=sess, decisione="buona", motivo="video o frames_left.csv non leggibili: non filtro")
    if len(k) != len(g):                                    # fotogrammi chiave persi in decodifica: passo medio
        passo = (k[-1] - k[0]) / max(1, len(k) - 1) if len(k) > 1 else 15
        k = [int(round(i * passo)) for i in range(len(g))]
    k = [min(x, len(tf) - 1) for x in k]
    t = [tf[x] for x in k]
    d = np.abs(np.diff(g, axis=0)).reshape(len(g) - 1, 10, H // 10, 10, W // 10).mean((2, 4)).reshape(len(g) - 1, -1)
    mv = np.concatenate([[0.0], np.median(d, 1)])
    mv_f = np.array([np.median(mv[max(0, i - 1):i + 2]) for i in range(len(mv))])   # mediana su 3 s: via i picchi di esposizione
    moto = mv_f > MOTO_VIDEO
    vs = v_sensori(cart, sess)
    fonte = "video"
    if vs:
        fs = np.array(sorted(vs)); vv = np.array([vs[f] for f in fs])
        moto = moto | (vv[np.clip(np.searchsorted(fs, k), 0, len(fs) - 1)] > V_MOTO_MS)
        fonte = "video+ruota"
    tot = (tf[-1] - tf[0]) / 1000
    dec_di = lambda tr_: (lambda b: "ferma" if b < MIN_BUONI_S else ("buona" if b >= 0.9 * tot else "mista"))(sum(b - a for a, b in tr_) / 1000)
    tr_video = tratti_da(list(moto), t); dec_video = dec_di(tr_video)
    imu, perche_no = imu_moto(cart, sess, tf) if unita == "asmile-001" else (None, "IMU solo per #001 per ora")
    if imu is not None:                                     # 04/12 Daniele: decide l'IMU
        t_i, moto_i, info_imu = imu
        tr, fonte = tratti_da(moto_i, t_i), "imu+ruota" if info_imu["ruota"] else "imu"
    else:
        tr, info_imu = tr_video, None
    buoni = sum(b - a for a, b in tr) / 1000
    dec = dec_di(tr)
    tieni = motivi_tieni(unita, sess)
    r = dict(unita=unita, sessione=sess, secondi=round(tot, 1), secondi_buoni=round(buoni, 1), tratti=tr, decisione=dec,
             fonte_moto=fonte, n_chiavi=len(g), moto_mediana=round(float(np.median(mv_f)), 2),
             decisione_video=dec_video, imu=info_imu, imu_assente=None if imu is not None else perche_no,
             soglie=dict(moto_video=MOTO_VIDEO, gyro_moto_dps=GYRO_MOTO_DPS, v_moto_ms=V_MOTO_MS, min_moto_s=MIN_MOTO_S, contesto_s=CONTESTO_S,
                         fermata_tieni_s=FERMATA_TIENI_S, min_buoni_s=MIN_BUONI_S))
    if dec == "ferma" and tieni:
        r.update(decisione="buona", forzata="mai ferma: " + ", ".join(tieni), tratti=[[tf[0], tf[-1]]], secondi_buoni=round(tot, 1))
        if imu is not None and not any("frenate/sterzate" in x for x in tieni):
            # 04/12: IMU ferma ma casi aperti o confronto dell'ombra -> non si cancella, decide Daniele
            r["segnala"] = "IMU ferma ma " + ", ".join(tieni) + ": non cancellata, decide Daniele"
            print("ATTENZIONE", sess, r["segnala"], flush=True)
    if scrivi:
        os.makedirs(OUT, exist_ok=True)
        if r["decisione"] in ("ferma", "mista"):
            r["mosaico"] = mosaico(video, k, None, os.path.join(OUT, f"{sess}_mosaico.jpg"))
        json.dump(r, open(os.path.join(OUT, f"{sess}.json"), "w"), indent=1)
    return r


# Eliminare i video e' irreversibile: si fa solo se Daniele ha confermato il filtro (04/12: "la prima passata la faccio
# confermare guardando i mosaici"). Il file interruttore lo crea chi conferma: touch training/perception_pipeline/filtro_fermi.elimina
ELIMINA = os.path.join(HERE, "filtro_fermi.elimina")


def sessione_ferma(unita, sess, cart, r):
    """sessione 'ferma': niente maestro. Nella cartella piccola della sessione restano frames csv, metadata, il mosaico e
    <sessione>.ferma.json (TeraBox carica la cartella piccola e mai i video). I due h264 si cancellano solo con ELIMINA."""
    import shutil
    sd = os.path.join(cart, sess); os.makedirs(sd, exist_ok=True)
    dst = os.path.join(sd, f"{sess}_mosaico.jpg")
    if r.get("mosaico") and os.path.exists(r["mosaico"]) and os.path.abspath(r["mosaico"]) != os.path.abspath(dst):
        shutil.copy(r["mosaico"], dst)                     # 04/12: gia' copiato al primo passaggio -> stesso file, niente copia
    vids = [os.path.join(cart, f"{sess}_{c}.h264") for c in ("left", "right")]
    hold = json.load(open(DA_CONFERMARE)) if os.path.exists(DA_CONFERMARE) else {}
    elimina = os.path.exists(ELIMINA) and sess not in hold   # 04/12: video buono/misto ma IMU ferma -> conferma di Daniele
    via = 0
    if elimina:
        for v in vids:
            if os.path.exists(v):
                via += os.path.getsize(v); os.remove(v)
    json.dump(dict(r, video_eliminati=elimina, byte_liberati=via,
                   nota="Daniele 04/12: video fermi = niente da estrarre" + ("" if elimina else "; video tenuti finche' Daniele conferma il filtro")),
              open(os.path.join(sd, f"{sess}.ferma.json"), "w"), indent=1)
    return (f"ferma: eliminata (filtro_fermi, {via / 1e9:.1f} GB)" if elimina else
            "ferma: non lavorata (filtro_fermi), video tenuti in attesa della conferma di Daniele")


def elimina_confermate(unita="asmile-001"):
    """dopo la conferma: cancella i video delle sessioni gia' segnate .ferma.json (mai quella che il maestro sta lavorando)"""
    tot, fatte = 0, set()
    in_corso = subprocess.run(["pgrep", "-fl", "seg_teacher_student|ombra_estrai|video_confronto"], capture_output=True, text=True).stdout
    cand = [(os.path.dirname(f), json.load(open(f))) for f in glob.glob(os.path.join(LOGS, unita, "session_*", "*.ferma.json"))]
    cand += [(os.path.join(LOGS, unita, r["sessione"]), r) for r in (json.load(open(f)) for f in glob.glob(os.path.join(OUT, "*.json")))
             if r.get("unita") == unita and r.get("decisione") == "ferma"]          # analizzate con --prova (gia' passate dal maestro)
    for sd, r in cand:
        sess = os.path.basename(sd); cart = os.path.dirname(sd)
        if sess in fatte or sess in in_corso:
            continue
        fatte.add(sess)
        if r.get("video_eliminati") and not glob.glob(os.path.join(cart, f"{sess}_*.h264")):
            continue
        if not glob.glob(os.path.join(cart, f"{sess}_*.h264")):
            continue
        if motivi_tieni(unita, sess):                       # cambiato qualcosa dopo l'analisi (frenate, casi): non si tocca
            print("tengo", sess, motivi_tieni(unita, sess)); continue
        m = os.path.join(sd, f"{sess}_mosaico.jpg")
        r["mosaico"] = m if os.path.exists(m) else r.get("mosaico")
        print(sessione_ferma(unita, sess, cart, r), sess)
        tot += 1
    return tot


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione", nargs="?"); ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--dir"); ap.add_argument("--coda", action="store_true", help="tutte le sessioni in coda_maestro")
    ap.add_argument("--tutte", action="store_true", help="tutte le sessioni con video in asmile-loggers/<unita>")
    ap.add_argument("--prova", action="store_true", help="solo analisi e mosaici in _filtro_fermi, niente altro")
    ap.add_argument("--elimina-confermate", action="store_true", help="(dopo la conferma di Daniele) cancella i video delle sessioni .ferma.json")
    a = ap.parse_args()
    if a.elimina_confermate:
        if not os.path.exists(ELIMINA):
            sys.exit(f"manca {ELIMINA}: la conferma di Daniele non c'e'")
        print(elimina_confermate(a.unita), "sessioni"); return
    lista = []
    if a.coda:
        for q in sorted(glob.glob(os.path.join(HERE, "coda_maestro", "*.json"))):
            m = json.load(open(q)); lista.append((m["unita"], m["sessione"], os.path.dirname(m["left"])))
    if a.tutte:
        for v in sorted(glob.glob(os.path.join(LOGS, a.unita, "session_*_left.h264"))):
            s = os.path.basename(v)[:-len("_left.h264")]
            if not any(x[1] == s for x in lista):
                lista.append((a.unita, s, os.path.dirname(v)))
    if a.sessione:
        lista.append((a.unita, a.sessione, a.dir or os.path.join(LOGS, a.unita)))
    print(f"{'sessione':42s} {'min':>6s} {'buoni':>6s}  decisione")
    for u, s, c in lista:
        if not os.path.exists(os.path.join(c, f"{s}_left.h264")):
            print(f"{s:42s}  (video non sul Mac)"); continue
        r = analizza(u, s, c)
        print(f"{s:42s} {r.get('secondi', 0) / 60:6.1f} {r.get('secondi_buoni', 0) / 60:6.1f}  {r['decisione']}"
              f"{'  (' + r['forzata'] + ')' if r.get('forzata') else ''}{'  ' + r['mosaico'] if r.get('mosaico') else ''}", flush=True)


if __name__ == "__main__":
    main()
