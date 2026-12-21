#!/usr/bin/env python3
"""maestro_auto.py — il maestro parte DA SOLO sulle sessioni nuove delle bici (Daniele 26/11: "io non dovrei avvisarti").

Lo scarico (loggers/pull_from_loggers.py) mette ogni sessione #001 completa (left + right + sensori) in
training/perception_pipeline/coda_maestro/<unita>_<sessione>.json. Questo script (launchd ogni 10 min) prende UNA
sessione alla volta (lock: mai due maestri insieme) e fa girare i passi GIA' ESISTENTI del maestro, con le loro opzioni vere:
  0. registro decisioni_daniele.jsonl: letto per primo; le frenate segnate solo_freno_come (frenate di prova) non vanno
     al maestro
  1. luminosita' (3 fotogrammi): sotto LUMA_BUIO la sessione e' "buio" -> solo segmentazione
  2. segmentazione SAM 3 + sfondo:  training/segmentation/seg_teacher_student.py <sessione> --cam left --out _seg_auto
  3. manovre dai sensori:           training/set_manovre/estrai_manovre_001.py   (tutte le sessioni #001, deterministico)
  4. classi attorno alle manovre:   training/set_manovre/classi_finestre.py --lista ... --out _seg_sam3/auto_001/<sessione>
  5. distanza stereo per oggetto:   training/perception_pipeline/frenate_estrai_001.py --sess <sessione> --frames ...
                                    (griglia 3 Hz da -4 a +1 s attorno alle manovre di Daniele) -> _seg_sam3/set_manovre_001/<sessione>
  6. indice del set + perche' della regola: training/set_manovre/build_set.py (usa le distanze del passo 5)
  7. perche' del VLM:               training/vlm/descrivi.py sessione --sessione <sessione> --escludi <frenate di prova>
  8. casi dubbi = OMBRA DI ASMILE valutata dal maestro (Daniele 04/12; prima casi_sessione_001.py, tolto dalla catena):
     registro di bordo _asmile_bordo/ + sensori -> training/virtuale/video_confronto.py -> casi_confronto.py (spiegazione del
     maestro) -> pagina http://localhost:8766/. Senza registro di bordo: niente casi, motivo nel log, sessione non 'parziale'.
  9. traiettoria:                   training/traiettoria/traiettoria_vera.py run --sessione <sessione> (CSV; i suoi casi NON
                                    vanno in coda: la regola della traiettoria e' ancora da pulire)
 10. casi dubbi nuovi in coda -> avviso a Daniele (agents/avvisa.py info)
 11. (05/12, dopo la segmentazione SAM 3) maestro_video.py --sessioni <sessione>: perche' di ogni frenata + distanze stereo a 5 Hz,
     poi training/freno/regole_da_daniele.py: REGOLE DI DANIELE per Asmile (regole_da_daniele.json/.md), solo sul Mac, Pi non toccato
A ogni giro, anche con la coda vuota, le risposte date sulla pagina (risposte_daniele_<sessione>.csv) entrano nel registro
(casi_dubbi/registra_decisioni.py, si aggiunge soltanto). Un passo che fallisce non ferma gli altri: finisce nel log.
Video e pesi restano sul Mac (asmile-loggers/, mai su git).

Uso:  python3 maestro_auto.py            # una sessione dalla coda, se c'e'
      python3 maestro_auto.py --prova [--sessione session_X]   # mostra i passi e i comandi, non calcola niente
Log: /tmp/asmile-maestro-auto.log   Stato: coda_maestro/fatti/<unita>_<sessione>.json
"""
import argparse, csv, datetime, fcntl, glob, json, os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))                       # projects/asmile
CODA = os.path.join(HERE, "coda_maestro")
FATTI = os.path.join(CODA, "fatti")
REGISTRO = os.path.join(HERE, "casi_dubbi", "decisioni_daniele.jsonl")
QUEUE_CASI = os.path.join(HERE, "casi_dubbi", "queue")
LOG = "/tmp/asmile-maestro-auto.log"
VENV = os.path.expanduser("~/.asmile_depth_venv/bin/python")                 # torch/MPS (SAM 3, Mask2Former)
VLM = os.path.expanduser("~/.asmile_vlm_venv/bin/python")                    # mlx-vlm (Qwen3-VL)
RISPOSTE = os.path.join(ROOT, "training", "set_manovre")
STEP_Z = 5                                                                    # griglia 3 Hz come frenate_estrai_001
def _py_con_pandas():
    """30/11: Homebrew ha portato python3 a 3.15 SENZA numpy/pandas e i passi manovre/set/casi/traiettoria fallivano
    (codice 1). Si usa il primo interprete che importa davvero numpy+pandas+scipy."""
    for c in ("/opt/homebrew/bin/python3.14", "/opt/homebrew/bin/python3", "/opt/homebrew/bin/python3.13", sys.executable):
        if os.path.exists(c) and subprocess.run([c, "-c", "import numpy, pandas, scipy"], capture_output=True).returncode == 0:
            return c
    return sys.executable


PY = _py_con_pandas()
LUMA_BUIO = 45            # media 0-255 sul video della camera destra fisica; di giorno ~90-110
OFFS_S = (-4, -2, -1, 0, 1)                                                   # fotogrammi attorno a ogni manovra
FPS = 15
SEG_OUT = os.path.join(ROOT, "asmile-loggers", "_seg_auto")
BORDO = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_asmile_bordo")       # registro di bordo di Asmile (pull_from_loggers)
CONFRONTI = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_confronti")
SENS_001 = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_sensors", "sensors")


def log(msg):
    riga = f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(riga, flush=True)
    with open(LOG, "a") as f:
        f.write(riga + "\n")


def luma(video):
    """media di 3 fotogrammi (a 10, 30, 60 s, o prima se il video e' corto)"""
    vals = []
    for t in (10, 30, 60):
        p = subprocess.run(["ffmpeg", "-v", "error", "-framerate", str(FPS), "-i", video, "-frames:v", "1",   # h264 grezzo:
                            "-vf", f"select=eq(n\\,{t * FPS}),scale=320:-1,format=gray",          # niente -ss, scelgo il numero
                            "-f", "rawvideo", "-"], capture_output=True)
        if p.stdout:
            vals.append(sum(p.stdout) / len(p.stdout))
    return sum(vals) / len(vals) if vals else None


def frenate_di_prova(sess):
    """frame delle frenate che Daniele ha segnato come prova (uso solo_freno_come): mai al maestro"""
    out = set()
    if not os.path.exists(REGISTRO):
        return out
    ultimo = {}
    for r in map(json.loads, filter(str.strip, open(REGISTRO))):
        ultimo[r.get("caso_id") or r.get("id") or len(ultimo)] = r                 # l'ultima riga per caso vince
    for r in ultimo.values():
        if r.get("sessione") == sess and r.get("uso") == "solo_freno_come":
            for k in ("frame", "fotogramma"):
                if str(r.get(k, "")).isdigit():
                    out.add(int(r[k]))
            f = re.search(r"fotogramma (\d+)", r.get("domanda", ""))     # 25/11: il frame sta nel testo della domanda
            if f:
                out.add(int(f.group(1)))
    return out


def prove_numeri(sess):
    """numeri delle frenate (numerazione di casi_sessione_001) che Daniele ha segnato come prova: mai al maestro"""
    out = set()
    if os.path.exists(REGISTRO):
        ultimo = {}
        for r in map(json.loads, filter(str.strip, open(REGISTRO))):
            if r.get("sessione") == sess and r.get("frenata") is not None:
                ultimo[int(r["frenata"])] = r
        out = {n for n, r in ultimo.items() if r.get("uso") == "solo_freno_come" or r.get("motivo") == "frenata_di_prova"}
    return out


def frame_distanze(sess, escludi):
    """griglia 3 Hz da -4 a +1 s attorno alle manovre di Daniele della sessione (senza frenate di prova)"""
    src = os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv")
    out = set()
    if os.path.exists(src):
        for r in csv.DictReader(open(src)):
            if r.get("sessione_video") != sess or r.get("chi") != "Daniele" or not str(r.get("frame", "")).replace(".0", "").isdigit():
                continue
            f0 = int(float(r["frame"]))
            if r.get("tipo") == "frenata" and any(abs(f0 - f) <= FPS for f in escludi):
                continue
            out |= {f for f in range(max(0, f0 - 4 * FPS), f0 + FPS + 1) if f % STEP_Z == 0}
    return sorted(out)


def registra_risposte(prova):
    """risposte date sulla pagina /casi/<sessione>/ -> registro (idempotente: registra_decisioni salta le gia' scritte)"""
    for f in sorted(glob.glob(os.path.join(RISPOSTE, "risposte_daniele_session_*.csv"))):
        sess = os.path.basename(f)[len("risposte_daniele_"):-4]
        segno = os.path.join(FATTI, f".registrato_{sess}")
        if os.path.exists(segno) and os.path.getmtime(segno) >= os.path.getmtime(f):
            continue                                                  # nessuna risposta nuova da quel giro
        if passo(f"registro {sess}", [PY, os.path.join(HERE, "casi_dubbi", "registra_decisioni.py"), f, "asmile-001", sess], prova) and not prova:
            open(segno, "w").close()


def passo(nome, cmd, prova, cwd=ROOT):
    log(f"  passo {nome}: {' '.join(cmd)}")
    if prova:
        return True
    p = subprocess.run(["nice", "-n", "10"] + cmd, cwd=cwd, capture_output=True, text=True)
    with open(LOG, "a") as f:
        f.write((p.stdout or "")[-3000:] + (p.stderr or "")[-3000:] + "\n")
    log(f"  passo {nome}: {'OK' if p.returncode == 0 else 'FALLITO (codice %d)' % p.returncode}")
    return p.returncode == 0


def lista_manovre(sess, video, out_csv, escludi):
    """righe video,frame attorno alle manovre di questa sessione (da manovre_001.csv), senza le frenate di prova"""
    src = os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv")
    n, righe = 0, []
    if os.path.exists(src):
        for r in csv.DictReader(open(src)):
            if r.get("sessione_video") != sess or not str(r.get("frame", "")).replace(".0", "").isdigit():
                continue
            f0 = int(float(r["frame"]))
            if r.get("tipo") == "frenata" and any(abs(f0 - f) <= FPS for f in escludi):
                continue
            n += 1
            righe += [dict(video=video, frame=max(0, f0 + o * FPS), meta="") for o in OFFS_S]
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["video", "frame", "meta"]); w.writeheader(); w.writerows(righe)
    return n


def _righe(f, n=None):
    for i, l in enumerate(open(f, errors="ignore")):
        if n is not None and i >= n:
            return
        try:
            yield json.loads(l)
        except ValueError:
            continue


def _copre(f, sess, left):
    """ripiego per i nomi con ora finta (sul Mac la sessione ha il nome VERO, nel registro quello del Pi): stesso avvio
    (t_wall - t_ms_reg entro 2 s dallo scarto del metadata.json) e t_ms del registro che coprono i fotogrammi del video."""
    sd = os.path.join(os.path.dirname(left), sess)
    try:
        off = json.load(open(os.path.join(sd, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
        fr = open(os.path.join(sd, "frames_left.csv")).read().strip().splitlines()
        t0, t1 = int(fr[1].split(",")[1]), int(fr[-1].split(",")[1])
    except (OSError, ValueError, IndexError, KeyError):
        return False
    lo = hi = None
    for r in _righe(f):
        t = r.get("t_ms_reg", r.get("t_ms"))
        if t is None:
            continue
        if lo is None and "t_wall" in r and abs(r["t_wall"] - t / 1000 - off) > 2.0:
            return False
        lo = t if lo is None else min(lo, t); hi = t if hi is None else max(hi, t)
    return lo is not None and lo <= t0 + 5000 and hi >= t0 + 0.5 * (t1 - t0)


def metadata_da_bordo(sess, left):
    """07/12: le camere di Asmile non scrivono metadata.json (gia' visto il 03/12) -> senza, l'aggancio video-sensori fallisce e il
    maestro fa solo la segmentazione. Se manca lo ricostruisce dalla riga {"cosa":"sessione"} del registro di bordo di QUESTA
    sessione (stesso orologio t_ms dei fotogrammi): scarto = t_wall - t_ms_reg/1000. L'aggancio poi lo verifica coi sensori."""
    sd = os.path.join(os.path.dirname(left), sess)
    md = os.path.join(sd, "metadata.json")
    if os.path.exists(md) or not os.path.isdir(sd):
        return
    for f in sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl"))):
        for r in _righe(f, 50):
            if r.get("cosa") == "sessione" and r.get("sessione") == sess and "t_wall" in r and "t_ms_reg" in r:
                with open(md, "w") as fh:
                    json.dump({"clock_map_start": {"wall_minus_boottime_s": round(r["t_wall"] - r["t_ms_reg"] / 1000, 3)},
                               "ricostruito": "maestro_auto: Asmile camere non scrive metadata.json; scarto dal registro di Asmile "
                               + os.path.basename(f)}, fh, indent=1)
                log(f"  metadata.json ricostruito dal registro di bordo {os.path.basename(f)}")
                return


def registro_bordo(sess, left):
    """04/12: il registro di bordo di Asmile di QUESTA sessione: la riga {"cosa":"sessione","sessione":sess} che Asmile scrive
    all'avvio (prime righe del file), o in ripiego lo stesso avvio e gli stessi t_ms (_copre). Ritorna (file, tag versione
    del modello stereo da 'avvio', es. 'v3d') o (None, motivo)."""
    for f in sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl"))):
        righe = list(_righe(f, 200))
        if not any(r.get("cosa") == "sessione" and r.get("sessione") == sess for r in righe) and not _copre(f, sess, left):
            continue
        tag = "v"
        for r in righe:
            if r.get("cosa") == "avvio":                 # pacchetti.depth = modello stereo di Asmile (es. fine4-v3d-20261203)
                m = re.search(r"(v\d+[a-z]?)", str(((r.get("pacchetti") or {}).get("depth") or {}).get("versione_modello", "")))
                tag = m.group(1) if m else tag
                break
        return f, tag
    return None, "nessun registro di bordo per questa sessione"


def sensori_sessione(sess, left):
    """file sensor_hub dello stesso avvio che copre il video (t_ms di frames_left.csv; scarto wall - t_ms entro 2 s dal
    metadata.json), come spiega_casi_ombra.sensori_per. None se non c'e'."""
    sd = os.path.join(os.path.dirname(left), sess)
    try:
        off = json.load(open(os.path.join(sd, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
        fr = open(os.path.join(sd, "frames_left.csv")).read().strip().splitlines()
        t0, t1 = int(fr[1].split(",")[1]), int(fr[-1].split(",")[1])
    except (OSError, ValueError, IndexError, KeyError):
        return None
    for f in sorted(glob.glob(os.path.join(SENS_001, "sensors_*.csv"))):
        with open(f, "rb") as fh:
            head = fh.readline().decode().strip().split(","); first = fh.readline().decode().strip().split(",")
            fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 4000))
            last = fh.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
        try:
            it, iw = head.index("t_ms"), head.index("wall")
            a0, a1 = int(first[it]), int(last[it])
            o = datetime.datetime.fromisoformat(last[iw]).timestamp() - a1 / 1000
        except (ValueError, IndexError):
            continue
        if a0 <= t0 and a1 >= t1 and abs(o - off) < 2.0:
            return f
    return None


def ombra_asmile(stato, sess, left, prova):
    """REGOLA Daniele 04/12: "i prossimi dubbi devono arrivare cosi', da ombra di Asmile valutata dal maestro".
    Registro di bordo (decisioni di Asmile in ombra) + sensori -> video_confronto.py (video + .md dei disaccordi) ->
    casi_confronto.py (casi dubbi uno per uno con la spiegazione del maestro, spiega_casi_ombra.py). Senza registro di bordo
    il passo non c'e' (motivo nel log) e la sessione NON diventa 'parziale'."""
    reg, tag = registro_bordo(sess, left)
    if reg is None:
        log(f"  passo ombra_asmile: saltato, {tag}"); stato["ombra_asmile"] = tag
        return
    fatti = glob.glob(os.path.join(CONFRONTI, f"confronto_{sess[8:]}_*.md"))
    if fatti and not prova:
        log(f"  passo ombra_asmile: confronto gia' fatto ({os.path.basename(fatti[0])}), niente doppioni"); stato["ombra_asmile"] = "gia_fatto"
        return
    sens = sensori_sessione(sess, left)
    if sens is None and not prova:
        log("  passo ombra_asmile: saltato, nessun file sensori dello stesso avvio che copre il video"); stato["ombra_asmile"] = "senza_sensori"
        return
    mp4 = os.path.join(CONFRONTI, f"confronto_{sess[8:]}_{tag}.mp4")
    os.makedirs(CONFRONTI, exist_ok=True)
    stato["passi"]["ombra_asmile"] = ok = passo("ombra_asmile", [VENV, "training/virtuale/video_confronto.py", sess,
                                                 sens or "<sensori>", reg, mp4], prova)
    if ok:
        stato["passi"]["ombra_asmile_casi"] = passo("ombra_asmile_casi", [VENV, "training/virtuale/casi_confronto.py",
                                                     os.path.splitext(mp4)[0] + ".md"], prova)


def lavora(m, prova):
    unita, sess, left = m["unita"], m["sessione"], m["left"]
    stato = dict(m, inizio=datetime.datetime.now().isoformat(timespec="seconds"), passi={})
    n_dec = sum(1 for _ in open(REGISTRO)) if os.path.exists(REGISTRO) else 0
    escludi = frenate_di_prova(sess)
    log(f"{unita}/{sess}: registro decisioni {n_dec} righe, frenate di prova escluse {sorted(escludi) or 'nessuna'}")
    if unita != "asmile-001":
        log(f"{unita}: per ora il maestro automatico lavora solo #001 (calib e sensori per unita')")
        stato["esito"] = "unita_non_gestita"
        return stato
    # 04/12 Daniele: "i pezzi di video fermi in officina o fermi dove non estraiamo niente non li devi passare in segmentazione
    # ma eliminare direttamente. ed elaborare solo quelli buoni" -> filtro_fermi.py PRIMA di tutto (fotogrammi chiave, ~20 s)
    tratti_json = None
    if not prova:
        metadata_da_bordo(sess, left)                   # 07/12: prima del filtro fermi e dell'aggancio, che lo usano entrambi
        # 04/12: il filtro usa numpy -> gira nel venv (questo processo e' il python di sistema: importarlo qui faceva fallire
        # TUTTE le sessioni con "No module named numpy" e svuotava la coda)
        fj = os.path.join(os.path.dirname(left), sess, f"{sess}.ferma.json")
        cod = ("import sys, json; sys.path.insert(0, sys.argv[1]); import filtro_fermi as F; "
               "r = F.analizza(sys.argv[2], sys.argv[3], sys.argv[4]); "
               "r['esito_ferma'] = F.sessione_ferma(sys.argv[2], sys.argv[3], sys.argv[4], r) if r['decisione'] == 'ferma' else None; "
               "r['out'] = F.OUT; print('FF' + json.dumps(r))")
        try:
            if os.path.exists(fj):
                ff = json.load(open(fj)); ff.setdefault("esito_ferma", "ferma (gia' segnata)")
            else:
                r = subprocess.run([VENV, "-c", cod, HERE, unita, sess, os.path.dirname(left)], capture_output=True, text=True, timeout=1800)
                righe = [l for l in r.stdout.splitlines() if l.startswith("FF")]
                if not righe:
                    raise RuntimeError((r.stderr or "nessuna uscita").strip()[-300:])
                ff = json.loads(righe[-1][2:])
        except Exception as e:                   # il filtro non deve mai bloccare il maestro: in dubbio si lavora tutto
            ff = dict(decisione="buona", motivo=f"filtro non riuscito: {e}")
        stato["filtro_fermi"] = {k: ff.get(k) for k in ("decisione", "secondi", "secondi_buoni", "forzata", "motivo", "mosaico")}
        log(f"  filtro fermi: {ff['decisione']} ({ff.get('secondi_buoni', '?')} s buoni su {ff.get('secondi', '?')})"
            f"{' - ' + ff['forzata'] if ff.get('forzata') else ''}")
        if ff["decisione"] == "ferma":
            stato["esito"] = ff.get("esito_ferma") or "ferma"
            log(f"  {stato['esito']}")
            return stato
        if ff["decisione"] == "mista":
            tratti_json = os.path.join(ff.get("out") or os.path.join(ROOT, "asmile-loggers", "_filtro_fermi"), f"{sess}.json")
    lu = None if prova else luma(left)
    stato["luma"] = lu
    buio = lu is not None and lu < LUMA_BUIO
    stato["buio"] = buio
    log(f"  luminosita' {lu if lu is None else round(lu)} -> {'BUIO: solo segmentazione' if buio else 'giorno'}")
    casi_prima = set(glob.glob(os.path.join(QUEUE_CASI, "*.json")))
    seg_dir = os.path.join(os.path.dirname(left), sess)
    # 30/11: prima di unire video e sensori, l'aggancio deve essere CERTO (orologio finto '30/10 18:00' uguale fra le
    # accensioni: la 180025 era la bici in garage con le frenate di un altro giro -> 5 casi dubbi sbagliati a Daniele)
    agg = None if prova else subprocess.run([VENV, os.path.join(ROOT, "training", "freno", "verifica_aggancio.py"), sess,
                                             "--dir", os.path.dirname(left)], capture_output=True, text=True, cwd=ROOT)
    agganciata = prova or agg.returncode == 0
    stato["aggancio_sensori"] = "prova" if prova else (agg.stdout.strip().splitlines() or ["?"])[-1]
    log(f"  aggancio video-sensori: {stato['aggancio_sensori']}")
    if not buio and not agganciata:
        log("  sensori NON agganciati con certezza: solo segmentazione (niente manovre, perche', casi dubbi, ombra)")
    if not buio and agganciata:
        stato["passi"]["manovre"] = passo("manovre", [PY, "training/set_manovre/estrai_manovre_001.py"], prova)
        lista = os.path.join(SEG_OUT, sess, "lista_manovre.csv")
        os.makedirs(os.path.dirname(lista), exist_ok=True)
        n = lista_manovre(sess, os.path.relpath(left, ROOT), lista, escludi) if not prova else "?"
        log(f"  manovre di questa sessione: {n}")
        if prova or n:
            stato["passi"]["classi_manovre"] = passo("classi_manovre", [VENV, "training/set_manovre/classi_finestre.py",
                                                     "--lista", lista, "--out",
                                                     os.path.join(ROOT, "asmile-loggers", "_seg_sam3", "auto_001", sess)], prova)
        fz = frame_distanze(sess, escludi) if not prova else []
        log(f"  fotogrammi per le distanze: {len(fz) if not prova else '?'}")
        if prova or fz:
            stato["passi"]["distanze"] = passo("distanze", [VENV, "training/perception_pipeline/frenate_estrai_001.py", "--sess", sess,
                                               "--frames", ",".join(map(str, fz)) or "0", "--out",
                                               os.path.join(ROOT, "asmile-loggers", "_seg_sam3", "set_manovre_001", sess)], prova)
            # 03/12 Daniele: i segmenti gia' conosciuti non interessano, quelli NON conosciuti si' -> registro cose nuove
            stato["passi"]["cose_nuove"] = passo("cose_nuove", [VENV, "training/set_manovre/cose_nuove.py", "--sess", sess,
                                                 "--seg", os.path.join(ROOT, "asmile-loggers", "_seg_sam3", "set_manovre_001", sess),
                                                 "--out", os.path.join(ROOT, "asmile-loggers", "_cose_nuove", sess)], prova)
        stato["passi"]["set"] = passo("set", [PY, "training/set_manovre/build_set.py"], prova)
        pn = prove_numeri(sess)
        stato["passi"]["vlm"] = passo("vlm", [VLM, "training/vlm/descrivi.py", "sessione", "--sessione", sess,
                                      "--escludi", ",".join(map(str, sorted(pn)))], prova)
        # 04/12 Daniele: "da oggi i dubbi arrivano dall'ombra di Asmile valutata dal maestro". Il vecchio passo "casi"
        # (casi_sessione_001.py: frenate di Daniele, regola contro VLM) produceva SOLO clip + coda dei casi: il perche' resta
        # calcolato da build_set (set_manovre.jsonl) e descrivi.py (vlm_<sess>.csv), quindi lo tolgo dalla catena (a mano resta).
        stato["passi"]["traiettoria"] = passo("traiettoria", [PY, "training/traiettoria/traiettoria_vera.py", "run",
                                              "--sessione", sess], prova)
        # 30/11 Daniele: freno contro ostacoli (avoid_collision) in OMBRA + sterzate di evitamento + che cosa c'era davanti
        stato["passi"]["ombra_freno"] = passo("ombra_freno", [VENV, "training/freno/ombra_estrai_001.py", sess,
                                              "--dir", os.path.dirname(left)], prova)
        stato["passi"]["ombra_analisi"] = passo("ombra_analisi", [VENV, "training/freno/ombra_analisi_001.py"], prova)
        stato["passi"]["ombra_classi"] = passo("ombra_classi", [VENV, "training/freno/ombra_classi_001.py", sess], prova)
        ombra_asmile(stato, sess, left, prova)
    # 26/11 decisione del maestro: la segmentazione della sessione INTERA (SAM 3 ogni 3 fotogrammi, sfondo ogni 5) non serve
    # a nessun passo qui sopra (manovre, distanze, perche', casi lavorano da soli sulle finestre attorno alle manovre): e'
    # il materiale per l'allievo e per le classi nuove. Va per ULTIMA, cosi' i casi dubbi arrivano a Daniele in minuti,
    # non dopo ore. Densita' invariata: e' gia' rada, e per l'allievo servono anche i tratti senza manovre.
    stato["passi"]["segmentazione"] = passo("segmentazione", [VENV, "training/segmentation/seg_teacher_student.py",
                                            seg_dir, "--cam", "left", "--out", SEG_OUT]
                                            + (["--tratti", tratti_json] if tratti_json else []), prova)   # 04/12: solo i tratti buoni
    # 05/12 Daniele ("il maestro dalle mie guide avrebbe dovuto gia' estrarre come guido, come e in base a cosa freno"): dopo
    # manovre, perche' del VLM e SAM 3 (servono tutti e tre) il maestro guarda il giro a 5 Hz (maestro_video: perche' di ogni
    # frenata + distanze stereo, finche' il video e' ancora sul Mac) e AGGIORNA LE REGOLE DI DANIELE per Asmile
    # (training/freno/regole_da_daniele.json + .md: inizio, decel, distanza residua per causa, varchi, curve). Solo file sul Mac:
    # il Pi e pi/ non si toccano, le regole restano PROPOSTA da firmare. Le sessioni tenute da parte non entrano nei numeri.
    if not buio:
        stato["passi"]["maestro_video"] = passo("maestro_video", [VENV, "training/perception_pipeline/maestro_video.py",
                                                "--sessioni", sess, "--v5", ""], prova)
        stato["passi"]["regole_da_daniele"] = passo("regole_da_daniele", [VENV, "training/freno/regole_da_daniele.py"], prova)
    # 04/12 Daniele ("con i video nuovi facciamo gia' le cose giuste"): prima che i video vadano su TeraBox si salvano i
    # fotogrammi del corridoio (2 al secondo, con t_ms) per insegnare al piccolino il corridoio dalla strada; il percorso vero
    # si ricalcola quando serve dai sensori, che restano sempre sul Mac. carica.py aspetta che la sessione sia nell'inventario.
    stato["passi"]["dataset_corridoio"] = passo("dataset_corridoio", [VENV, "training/segmentation/dataset_corridoio/costruisci.py",
                                                "--solo-nuove", "--no-logger"], prova)
    stato["passi"]["percorso_vero"] = passo("percorso_vero", [VENV, "training/segmentation/dataset_corridoio/etichette_percorso.py",
                                            "--sessione", sess], prova)   # etichetta col senno di poi per ogni fotogramma
    if not buio:
        # 21/12 Fonderia (fonderia/cercatore_20261221/): il CERCATORE DI COSE NUOVE sostituisce cose_nuove_1hz (ritagli sfocati
        # nominati da CLIP: sul 10:03 un gruppo inutile). Dopo la segmentazione: accordo Asmile/maestro per classe x zona (tralascia
        # i molto bene, segna i bene-non-benissimo), registro di bordo (oggetto dentro ma 'libero', frenate su cose piatte),
        # blocchi senza classe; max 5 dubbi. Uscite in asmile-loggers/_cercatore/<sess>/ + catalogo_segmenti.jsonl. Leggero.
        stato["passi"]["cercatore"] = passo("cercatore", [VENV, "training/perception_pipeline/cercatore/cercatore.py", sess,
                                            "--unita", unita], prova)
        if unita == "asmile-001":
            # 21/12 D062-D063 (asmile-bordo-snello): dal 17/12 gli stop di #001 non si etichettavano piu' (lo faceva solo
            # maestro_logger). Stop confermati dal maestro (due camere + OSM + Daniele + contro-prova strisce) e stato del semaforo
            # (lampada accesa, mono) dopo la segmentazione. CPU leggera; se falliscono la sessione NON diventa 'parziale'.
            stato["passi"]["stop_maestro"] = passo("stop_maestro", [VENV, "training/perception_pipeline/stop/stop_maestro.py",
                                                   "sessione", unita, sess], prova)
            stato["passi"]["semaforo_maestro"] = passo("semaforo_maestro", [VENV,
                                                       "training/segmentation/stop_semaforo_20261221/semaforo_maestro.py", sess], prova)
    # 03/12 Daniele: registro delle situazioni di guida (cosa c'e', cosa manca) -> 03_situations/VIDEO_DA_FARE.md; solo CPU leggera,
    # deterministico; a mano: python3 training/perception_pipeline/registro_situazioni.py. Se fallisce NON rende 'parziale' la sessione.
    stato["passi"]["registro_situazioni"] = passo("registro_situazioni", [PY, "training/perception_pipeline/registro_situazioni.py"], prova)
    # solo i casi di QUESTA sessione (03/12: contava anche i casi messi da altri nella coda mentre girava -> "51 dubbi" falsi)
    nuovi = sum(1 for f in set(glob.glob(os.path.join(QUEUE_CASI, "*.json"))) - casi_prima
                if json.load(open(f)).get("session") == sess)
    stato["casi_nuovi"] = nuovi
    ok = [k for k, v in stato["passi"].items() if v]; ko = [k for k, v in stato["passi"].items() if not v]
    # le cose nuove sono un extra: se falliscono la sessione NON diventa 'parziale' (TeraBox aspetterebbe per sempre, disco pieno)
    # maestro_video / regole_da_daniele (05/12): se falliscono si vede nel log, ma TeraBox non resta bloccato (disco)
    ko_veri = [k for k in ko if not k.startswith(("cose_nuove", "cercatore", "registro_situazioni", "ombra_asmile", "maestro_video", "regole_da_daniele",
                                                  "stop_maestro", "semaforo_maestro"))]
    stato["esito"] = "buio" if buio else ("ok" if not ko_veri else "parziale")
    log(f"{unita}/{sess}: fatto ({', '.join(ok) or '-'}), falliti: {', '.join(ko) or 'nessuno'}, casi dubbi nuovi {nuovi}")
    if nuovi > 0 and not prova:
        subprocess.run([PY, os.path.join(ROOT, "agents", "avvisa.py"), "info",
                        f"Il maestro ha guardato il giro {sess} di asmile #001 e ha {nuovi} dubbi nuovi. "
                        f"Quando puoi rispondi qui: http://localhost:8765/casi/{sess}/"])
    return stato


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prova", action="store_true", help="mostra passi e comandi, non calcola e non tocca la coda")
    ap.add_argument("--sessione", help="con --prova: sessione #001 gia' scaricata da mostrare")
    a = ap.parse_args()
    os.makedirs(FATTI, exist_ok=True)
    if a.prova and a.sessione:
        d = os.path.join(ROOT, "asmile-loggers", "asmile-001")
        m = dict(unita="asmile-001", sessione=a.sessione, left=os.path.join(d, f"{a.sessione}_left.h264"),
                 right=os.path.join(d, f"{a.sessione}_right.h264"))
        lavora(m, True)
        return
    lock = open(os.path.join(CODA, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("maestro gia' al lavoro: salto"); return
    registra_risposte(a.prova)
    if not a.prova:                              # 27/11: dy e altezza camere di logger02 a ogni giro nuovo (Daniele:
        with open("/tmp/asmile-monitor-calib.log", "a") as lg:   # «monitoralo e dimmelo se cambia»); in background,
            subprocess.Popen([PY, os.path.join(ROOT, "logger02", "monitor_calib.py"), "--auto"],   # lock suo, idempotente
                             stdout=lg, stderr=subprocess.STDOUT, cwd=ROOT, start_new_session=True)
    # 04/12: una sessione dopo l'altra nello stesso lancio (prima: una ogni 10 min di launchd, fino a 10 min persi a
    # sessione). Tra una e l'altra il lock si molla per 5 s: l'ombra (ombra_classi, SAM 3) che aspetta passa prima.
    while True:
        coda = sorted(glob.glob(os.path.join(CODA, "*.json")), key=os.path.getmtime)
        if not coda:
            return
        path = coda[0]
        m = json.load(open(path))
        import doppioni                          # 04/12: la stessa corsa importata piu' volte -> solo la copia piu' lunga
        dop = doppioni.calcola().get(f"{m.get('unita')}/{m.get('sessione')}")
        if dop and not a.prova:
            log(f"=== {os.path.basename(path)}: copia tagliata di {dop}, non la segmento")
            json.dump(dict(m, esito=f"doppione di {dop}", fine=datetime.datetime.now().isoformat(timespec="seconds")),
                      open(os.path.join(FATTI, os.path.basename(path)), "w"), indent=1)
            os.remove(path)
            continue
        log(f"=== maestro automatico: {os.path.basename(path)} ({len(coda)} in coda)")
        if a.prova:
            lavora(m, True); return
        try:
            stato = lavora(m, False)
        except Exception as e:                       # mai bloccare la coda su una sessione rotta
            stato = dict(m, esito=f"errore: {e}")
            log(f"  ERRORE: {e}")
        stato["fine"] = datetime.datetime.now().isoformat(timespec="seconds")
        json.dump(stato, open(os.path.join(FATTI, os.path.basename(path)), "w"), indent=1)
        os.remove(path)
        fcntl.flock(lock, fcntl.LOCK_UN); lock.close()
        time.sleep(5)
        lock = open(os.path.join(CODA, ".lock"), "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return                                   # l'ombra ha preso SAM 3: riprende launchd fra <=10 min

if __name__ == "__main__":
    main()
