#!/usr/bin/env python3
"""confronto_logger_001.py — D042 (Daniele 17/12, «importantissimo»): registro di confronto LOGGER <-> #001 per situazione.

Da nessun logger Asmile impara a guidare: i logger mostrano situazioni e cosa fa chi guida; LA VERITA' E' #001.
Per ogni situazione della tassonomia:
  - cosa fa #001 (verita'): reazione misurata con ruota + giroscopio, stessa regola e stesse soglie del logger (reazione_logger.classifica)
  - cosa fanno i logger (logger02): reazione misurata con la IMU (reazione_logger.py)
  - concordano: si | no | manca_001 (#001 non ha ancora abbastanza esempi) | manca_logger
  - dove concordano il maestro impara; dove no / manca_001: DUBBIO -> lo decide il maestro se le regole lo coprono,
    altrimenti coda per Daniele (formato casi_dubbi/queue, stage "confronto_logger", prefisso confronto_).
    Daniele 18/12: «quando arriviamo a 10 le guardiamo insieme io e il maestro»: i dubbi nascono con status "accumula" (la pagina
    casi mostra solo "open") e diventano "open" tutti insieme quando sono almeno DUBBI_INSIEME.
Uscite: confronto_logger_001.jsonl (una riga per situazione), CONFRONTO_LOGGER_001.md, casi_dubbi/queue/confronto_*.json,
clip video in asmile-loggers/_clip_confronto_logger/ (mai su git).
Solo CPU leggera (+ un ffmpeg piccolo per al massimo 5 clip). Mai SAM 3.
Lancio: python3 confronto_logger_001.py   (dopo registro_situazioni.py e reazione_logger.py; vedi maestro_logger.situazioni_dopo)
"""
import collections, datetime, hashlib, json, os, re, subprocess, sys
import numpy as np
import pandas as pd
from scipy.ndimage import uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
PIPE = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(PIPE, "..", ".."))
sys.path.insert(0, PIPE); sys.path.insert(0, os.path.join(ROOT, "training", "eventi"))
import reazione_logger as RL                      # soglie e classifica(): una regola sola per logger e #001
import registro_situazioni as RS                  # aggancio sessione -> file sensori #001
import soglie_dalle_guide as G

EPISODI = os.path.join(HERE, "episodi_situazioni.jsonl")
OUT_J = os.path.join(HERE, "confronto_logger_001.jsonl")
OUT_MD = os.path.join(HERE, "CONFRONTO_LOGGER_001.md")
QUEUE = os.path.join(PIPE, "casi_dubbi", "queue")
CLIP_DIR = os.path.join(ROOT, "asmile-loggers", "_clip_confronto_logger")
S001 = os.path.join(ROOT, "asmile-loggers", "asmile-001", "_sensors", "sensors")
MIN_SESS = 2               # sessioni diverse minime per lato (non imparare un posto solo)
MIN_N = 5                  # esempi in marcia minimi per lato, sotto non si giudica
SOGLIA_DIFF = 0.25         # differenza massima fra le quote (rallenta/frena, curva) perche' si dica "concordano"
MAX_DUBBI = 10
DUBBI_INSIEME = 10         # Daniele 18/12: si guardano insieme quando sono 10
TOLLERANZA_T = 2000        # ms: la finestra deve stare dentro i sensori

# Le regole (DECISION_LOG + regole_da_daniele.json + decisioni_daniele.jsonl) coprono la situazione? Si' = decide il maestro.
# per_causa di regole_da_daniele.json (n frenate di Daniele): stop 46, veicolo 30, persona_bici 16, stretto 36, curva 17.
COPERTA = {
    "stop_richiesto": "regole_da_daniele: causa stop (46 frenate di Daniele, a_inizio 0,68, ferma a 2,45 m dalla linea)",
    "veicolo_in_arrivo": "regole_da_daniele: causa veicolo (30 frenate)",
    "veicolo_in_manovra": "regole_da_daniele: causa veicolo (30) + decisione di Daniele 25/11 #24: si lascia spazio",
    "veicolo_sorpasso": "regole_da_daniele: causa veicolo (30): stabilita', non sterzare verso",
    "pedone_vicino": "regole_da_daniele: causa persona_bici (16) + zone <5/5-10/>10 m di Daniele",
    "bici_pedone_gruppo": "regole_da_daniele: causa persona_bici (16): prudenza, velocita' bassa",
    "passaggio_stretto": "regole_da_daniele: causa stretto (36)",
    "curva": "regole_da_daniele: causa curva (17); curva = sterzata vera, non frenata",
    "curva_cieca": "decisioni di Daniele 25/11 (#7, #28): si frena per essere certi",
    "ostacolo_fermo": "REGOLA FERREA frena sempre per evitare la collisione + muro = ostacolo se resta e si avvicina",
    "auto_ferma_laterale": "decisione di Daniele 25/11 #25: rallenta e allarga; 'niente se e' ferma e di lato'",
    "arrivo_destinazione": "decisioni di Daniele (4 risposte): fermata voluta, non e' un ostacolo",
    "strada_aperta": "regola generale: nessun freno a vuoto (niente falsi allarmi)",
    "cordolo_marciapiede": "regola di Daniele: sotto il margine dal bordo si frena o si sterza",
}
ORDINE = ["stop_richiesto", "pedone_vicino", "bici_pedone_gruppo", "ostacolo_fermo", "passaggio_stretto", "veicolo_in_arrivo",
          "veicolo_in_manovra", "veicolo_sorpasso", "incrocio", "curva", "curva_cieca", "cordolo_marciapiede", "auto_ferma_laterale",
          "animale", "semaforo", "arrivo_destinazione", "strada_aperta"]
def nata_da_frenata(e):
    """episodio nato da una frenata/sterzata/risposta di Daniele (scelto PER la reazione). 'scena+sensori' invece e' nato dalla scena
    (i sensori sono solo l'aggancio): conta come verita' non di parte. (Bug 17/12: prima 'sensori' dentro 'scena+sensori' li escludeva tutti.)"""
    f = e["fonte"].split("+")
    return any(x in ("daniele", "regola", "frenata_senza_motivo") for x in f) or f == ["sensori"]


# ---------------------------------------------------------------------------------------------------------- #001 ----------
_S1 = {}


def sensori_001(path):
    if path not in _S1:
        try:
            name = os.path.basename(path)[8:-4]
            G.S = path.replace(name, "%s")
            d = G.load(name, RS.CIRC)
            v = d.v.values
            dv = np.gradient(uniform_filter1d(v, 50), 1 / G.HZ)
            _S1[path] = dict(t=d.t_ms.values.astype(float), v=v, decel=-dv, yaw=d.gz.values)
        except Exception as e:
            print(f"  #001 sensori non leggibili {path}: {e}", file=sys.stderr)
            _S1[path] = None
    return _S1[path]


def path_001(e, agganciate):
    s = e["sessione"]
    if s.startswith("sensori:"):
        return os.path.join(S001, s[len("sensori:"):])
    rel = agganciate.get(s)
    return os.path.join(ROOT, rel) if rel else None


def reazione_001(e, S):
    t0 = float(e["t_ms"]); dur = float(e.get("durata_s") or 1.0)
    lo = t0 - RL.PRE_S * 1000; hi = t0 + (min(dur, RL.DUR_MAX_S) + RL.POST_S) * 1000
    if lo < S["t"][0] - TOLLERANZA_T or hi > S["t"][-1] + TOLLERANZA_T:
        return None
    i, j = np.searchsorted(S["t"], [lo, hi])
    if j - i < 50:
        return None
    fer = S["v"][i:j] < 0.3                    # ferma = ruota sotto 0,3 m/s (come registro_situazioni)
    n1 = min(50, (j - i) // 3)
    dec = S["decel"][i:j]; yaw = S["yaw"][i:j]
    ypk = float(yaw[int(np.argmax(np.abs(yaw)))])
    r = RL.classifica(float(dec.max()), ypk, float(fer.mean()), float(fer[:n1].mean()), float(fer[-n1:].mean()), con_lato=False)
    return dict(reazione=r, decel_max=round(float(dec.max()), 2), yaw_picco=round(abs(ypk), 1), v_kmh=round(float(S["v"][i:j].mean() * 3.6), 1))


# ----------------------------------------------------------------------------------------------------- aggregazione ------
def quote(righe):
    """righe = episodi con reazione. Le quote sono sugli episodi IN MARCIA (la bici ferma non e' guida)."""
    marcia = [r for r in righe if r["reazione"] != "ferma"]
    n = len(marcia)
    c = collections.Counter(r["reazione"] for r in righe)
    if n == 0:
        return dict(n_totale=len(righe), n_marcia=0, reazioni=dict(c))
    rf = sum(1 for r in marcia if re.search(r"frena|rallenta|si_ferma", r["reazione"])) / n
    fr = sum(1 for r in marcia if re.search(r"frena|si_ferma", r["reazione"])) / n
    cu = sum(1 for r in marcia if "curva" in r["reazione"]) / n
    dm = [r["decel_max"] for r in marcia if r.get("decel_max") is not None]
    df = [r["decel_max"] for r in marcia if re.search(r"frena|si_ferma", r["reazione"]) and r.get("decel_max") is not None]
    return dict(n_totale=len(righe), n_marcia=n, reazioni=dict(c.most_common()), quota_rallenta_o_frena=round(rf, 2),
                quota_frena=round(fr, 2), quota_curva=round(cu, 2), quota_ferma=round(c.get("ferma", 0) / len(righe), 2),
                decel_max_p50=round(float(np.median(dm)), 2) if dm else None, decel_max_p90=round(float(np.percentile(dm, 90)), 2) if dm else None,
                decel_se_frena_p50=round(float(np.median(df)), 2) if df else None, n_frena=len(df),
                n_sessioni=len({r["sessione"] for r in righe}), n_giorni=len({r["giorno"] for r in righe if r.get("giorno")}))


def esempi(righe, k=3):
    if not righe:
        return []
    marcia = [r for r in righe if r["reazione"] != "ferma"] or righe
    marcia = sorted(marcia, key=lambda r: (r["sessione"], r.get("t_ms") or 0))
    pick = [marcia[int(i * (len(marcia) - 1) / max(k - 1, 1))] for i in range(min(k, len(marcia)))]
    out = []
    for r in pick:
        out.append({a: r.get(a) for a in ("sessione", "giorno", "t_ms", "t_video_s", "frame", "reazione", "decel_max", "gz_medio", "yaw_picco", "v_kmh", "conf")
                    if r.get(a) is not None})
    return out


def dominante(q):
    r = q.get("reazioni") or {}
    r = {k: v for k, v in r.items() if k != "ferma"}
    return max(r, key=r.get) if r else None


def giudizio(q1, ql):
    if ql.get("n_marcia", 0) < MIN_N or ql.get("n_sessioni", 0) < MIN_SESS:
        return "manca_logger", "i logger hanno %d episodi in marcia con reazione misurata in %d sessioni (servono %d episodi e %d sessioni)" % (
            ql.get("n_marcia", 0), ql.get("n_sessioni", 0), MIN_N, MIN_SESS)
    if q1.get("n_marcia", 0) < MIN_N or q1.get("n_sessioni", 0) < MIN_SESS:
        return "manca_001", "#001 ha %d episodi in marcia con sensori in %d sessioni (servono %d episodi e %d sessioni)" % (
            q1.get("n_marcia", 0), q1.get("n_sessioni", 0), MIN_N, MIN_SESS)
    d1 = abs(q1["quota_rallenta_o_frena"] - ql["quota_rallenta_o_frena"]); d2 = abs(q1["quota_curva"] - ql["quota_curva"])
    if d1 <= SOGLIA_DIFF and d2 <= SOGLIA_DIFF:
        return "si", "quote vicine: rallenta/frena %.0f%% (#001) contro %.0f%% (logger), curva %.0f%% contro %.0f%%" % (
            100 * q1["quota_rallenta_o_frena"], 100 * ql["quota_rallenta_o_frena"], 100 * q1["quota_curva"], 100 * ql["quota_curva"])
    return "no", "quote lontane (>%.0f punti): rallenta/frena %.0f%% (#001) contro %.0f%% (logger), curva %.0f%% contro %.0f%%" % (
        100 * SOGLIA_DIFF, 100 * q1["quota_rallenta_o_frena"], 100 * ql["quota_rallenta_o_frena"], 100 * q1["quota_curva"], 100 * ql["quota_curva"])


# ------------------------------------------------------------------------------------------------------- dubbi/clip -----
def fps_clip(pref, pezzo):
    fr = RL.frames_clip(pref, pezzo)
    return fr, (len(fr) - 1) / ((fr[-1] - fr[0]) / 1e6) if fr is not None and len(fr) > 1 else (None, None)


def ha_video(ep):
    m = re.match(r"clip_(\d{8}_\d{6})/A_(\d+)$", ep["sessione"])
    return bool(m) and os.path.exists(os.path.join(RL.LOG02, f"clip_{m.group(1)}_A_{m.group(2)}.h264"))


def fai_clip(ep, cid):
    """clip +-6 s dal video h264 originale del logger (CPU leggera, 640 px). None se manca il video."""
    m = re.match(r"clip_(\d{8}_\d{6})/A_(\d+)$", ep["sessione"])
    if not m:
        return None
    pref, pezzo = m.groups()
    out = os.path.join(CLIP_DIR, f"{cid}.mp4")
    if os.path.exists(out) and os.path.getsize(out) > 1000:
        return os.path.relpath(out, ROOT)          # gia' fatta: il video originale puo' essere andato su TeraBox
    h264 = os.path.join(RL.LOG02, f"clip_{pref}_A_{pezzo}.h264")
    fr = RL.frames_clip(pref, pezzo)
    if not os.path.exists(h264) or fr is None or len(fr) < 30:
        return None
    fps = (len(fr) - 1) / ((fr[-1] - fr[0]) / 1e6)
    f0 = max(0, int(ep["frame"] - 6 * fps)); f1 = min(len(fr) - 1, int(ep["frame"] + (min(ep["durata_s"], 6) + 6) * fps))
    os.makedirs(CLIP_DIR, exist_ok=True)
    out = os.path.join(CLIP_DIR, f"{cid}.mp4")
    r = subprocess.run(["nice", "-n", "10", "ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "h264", "-framerate", f"{fps:.3f}", "-i", h264,
                        "-vf", f"select='between(n,{f0},{f1})',setpts=N/({fps:.3f}*TB),scale=640:-2", "-an", "-c:v", "libx264", "-crf", "28",
                        "-preset", "veryfast", "-r", f"{fps:.0f}", out], capture_output=True, timeout=300)
    return os.path.relpath(out, ROOT) if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 1000 else None


def scrivi_dubbio(r, ep_log, oggi):
    cid = hashlib.sha1(("confronto_logger|" + r["situazione"]).encode()).hexdigest()[:12]
    path = os.path.join(QUEUE, f"confronto_{cid}.json")
    if os.path.exists(path):
        try:
            stato = json.load(open(path)).get("status")
            if stato not in ("open", "accumula"):
                return None, "gia' risolto da Daniele"                 # mai riaprire una risposta
        except Exception:
            stato = None
    else:
        stato = None
    ql = r["logger"]
    dom = dominante(ql) or "prosegue"
    testo = {"frena": "ha frenato forte", "rallenta": "ha rallentato", "si_ferma": "si e' fermato", "prosegue": "e' andato avanti senza rallentare",
             "curva_sx": "ha girato a sinistra", "curva_dx": "ha girato a destra"}
    dom_t = " e ".join(testo.get(x, x) for x in dom.split("+"))
    clip = fai_clip(ep_log, cid)
    pref = ep_log["sessione"].split("/")[0]
    q = {
        "id": cid, "session": ep_log["sessione"], "frame_range": [str(max(0, ep_log.get("frame", 0) - 90)), str(ep_log.get("frame", 0) + 90)],
        "stage": "confronto_logger", "created": oggi,
        "scene_summary": {"classes": [], "situazione": r["situazione"],
                          "sensors": {"unita": "logger02", "reazione_dominante": dom, "episodi_logger_in_marcia": ql.get("n_marcia"),
                                      "quota_rallenta_o_frena": ql.get("quota_rallenta_o_frena"), "decel_max_p50": ql.get("decel_max_p50"),
                                      "esempio_decel_max": ep_log.get("decel_max"), "esempio_imbardata_picco_dps": ep_log.get("yaw_picco"),
                                      "episodi_001": r["verita_001"].get("n_marcia", 0)}},
        "frame_ref": None,
        "candidate_interpretations": [{"reading": f"logger: chi guidava {dom_t} ({ql.get('n_marcia')} episodi, IMU)", "confidence": 0.5}],
        "question": (f"Situazione «{r['situazione']}» vista dal logger02 il {ep_log.get('giorno')}: chi guidava {dom_t}. "
                     f"Su #001 non abbiamo ancora abbastanza esempi per dire cosa fa (la verita' e' #001). "
                     f"Nel video qui accanto (+-6 s): cosa deve fare Asmile in questa situazione?"),
        "options": ["frenare / fermarsi", "rallentare e passare piano", "non fare niente (proseguire)", "sterzare / aggirare",
                    "dipende dal caso (scrivilo)", "non e' una situazione che mi interessa", "non so"],
        "is_general": True, "status": stato or "accumula",
        "contesto": {"unita": "logger02", "tipo": "confronto_logger_001", "situazione": r["situazione"], "clip": clip,
                     "video": f"asmile-loggers/logger02/{pref}_{ep_log['sessione'].split('/')[1]}.h264",
                     "t_video_s": ep_log.get("t_video_s"), "nota_clip": None if clip else "clip non generata (video originale non piu' sul Mac): guardare il video a t_video_s"}}
    json.dump(q, open(path, "w"), indent=1, ensure_ascii=False)
    return path, clip


# -------------------------------------------------------------------------------------------------------------- main ----
def main():
    oggi = datetime.date.today().isoformat()
    eps = [json.loads(l) for l in open(EPISODI)]
    agg = RS.sessioni_agganciate()
    ep001 = []
    n_senza = 0
    for e in eps:
        if e["unita"] != "asmile-001" or e["situazione"] == "unknown" or e.get("t_ms") is None:
            continue
        if e["fonte"] == "frenata_senza_motivo" or "frenata_senza_motivo" in e["fonte"]:
            continue
        p = path_001(e, agg)
        S = sensori_001(p) if p and os.path.exists(p) else None
        r = reazione_001(e, S) if S else None
        if r is None:
            n_senza += 1
            continue
        e = dict(e); e.update(r); ep001.append(e)
    log = [e for e in eps if e["unita"] == "logger02" and e.get("reazione")]
    n_log_tot = sum(1 for e in eps if e["unita"] == "logger02")

    sits = sorted({e["situazione"] for e in ep001 + log if e["situazione"] != "unknown"}, key=lambda s: ORDINE.index(s) if s in ORDINE else 99)
    righe = []
    for s in sits:
        e1 = [e for e in ep001 if e["situazione"] == s]
        e1s = [e for e in e1 if not nata_da_frenata(e)]       # nate dalla scena: non scelte per la reazione
        e1f = [e for e in e1 if e not in e1s]
        el = [e for e in log if e["situazione"] == s]
        q1, ql, q1f = quote(e1s), quote(el), quote(e1f)
        g, perche = giudizio(q1, ql)
        cop = COPERTA.get(s)
        r = dict(situazione=s, concordano=g, perche=perche, verita_001=q1, verita_001_esempi=esempi(e1s),
                 frenate_001_etichettate=dict(**q1f, nota="episodi nati da una frenata/sterzata di Daniele: scelti PER la reazione, non per la scena"),
                 logger=ql, logger_esempi=esempi(el), n_episodi_001=len(e1), n_episodi_logger=len(el),
                 coperta_da_regole=bool(cop), regole=cop)
        if g == "si":
            r["decisione"] = "il maestro impara: logger e #001 si comportano uguale (verita' = #001)"
        elif cop:
            r["decisione"] = "il maestro decide da solo con le regole (verita' = #001 + regole): " + cop
        else:
            r["decisione"] = "DUBBIO per Daniele: nessuna regola copre la situazione"
        righe.append(r)

    # dubbi: solo non concordi / mancanti, non coperti dalle regole, con esempi di logger; i piu' frequenti, max 5
    cand = sorted([r for r in righe if r["concordano"] in ("no", "manca_001") and not r["coperta_da_regole"] and r["logger"].get("n_marcia", 0) >= MIN_N],
                  key=lambda r: -r["logger"]["n_marcia"])[:MAX_DUBBI]
    os.makedirs(QUEUE, exist_ok=True)
    dubbi = []
    for r in cand:
        el = [e for e in log if e["situazione"] == r["situazione"] and e["reazione"] != "ferma" and (e.get("fermo_frac") or 0) < 0.3]   # esempio davvero in marcia
        dom = dominante(r["logger"])
        if not el:
            r["dubbio"] = None; r["dubbio_nota"] = "nessun esempio del logger davvero in marcia: dubbio non creato"
            continue
        pool = [e for e in el if e["reazione"] == dom] or el
        ep_log = sorted(pool, key=lambda e: (not ha_video(e), -(e.get("conf") or 0), e["sessione"]))[0]      # meglio un esempio col video ancora sul Mac
        path, clip = scrivi_dubbio(r, ep_log, oggi)
        r["dubbio"] = os.path.relpath(path, ROOT) if path else None
        r["dubbio_clip"] = clip if path else None
        dubbi.append((r["situazione"], r["dubbio"], clip))

    # Daniele 18/12: i dubbi del confronto si tengono finche' sono DUBBI_INSIEME, poi si aprono tutti insieme
    acc = []
    for f in sorted(os.listdir(QUEUE)):
        if f.startswith("confronto_") and f.endswith(".json"):
            d = json.load(open(os.path.join(QUEUE, f)))
            if d.get("status") == "accumula":
                acc.append((f, d))
    if len(acc) >= DUBBI_INSIEME:
        for f, d in acc:
            d["status"] = "open"; d["aperto_insieme"] = oggi
            json.dump(d, open(os.path.join(QUEUE, f), "w"), indent=1, ensure_ascii=False)
        print(f"confronto_logger_001: PRONTI {len(acc)} dubbi da guardare insieme a Daniele")
    in_attesa = 0 if len(acc) >= DUBBI_INSIEME else len(acc)

    def _q(lst):
        return quote([e for e in lst])
    base = dict(asmile_001=_q([e for e in ep001 if not nata_da_frenata(e)]), logger02=_q(log))
    meta = dict(_meta=True, base_tutte_le_situazioni={k: {a: v.get(a) for a in ("n_marcia", "quota_rallenta_o_frena", "quota_frena", "quota_curva", "decel_max_p50")} for k, v in base.items()}, data=oggi, episodi_001_confrontabili=len(ep001), episodi_001_senza_sensori=n_senza, episodi_logger_totali=n_log_tot,
                episodi_logger_con_reazione=len(log), soglie=dict(frena_ms2=RL.SOGLIA_FRENA, rallenta_ms2=RL.SOGLIA_RALLENTA, curva_dps=RL.SOGLIA_CURVA_DPS,
                                                                  min_esempi_in_marcia=MIN_N, differenza_max_quote=SOGLIA_DIFF),
                conteggio=dict(collections.Counter(r["concordano"] for r in righe)), dubbi_creati=[d[0] for d in dubbi])
    with open(OUT_J, "w") as f:
        f.write(json.dumps(meta, ensure_ascii=False, sort_keys=True) + "\n")
        for r in righe:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    scrivi_md(meta, righe, dubbi)
    print(f"confronto_logger_001: {len(righe)} situazioni {meta['conteggio']}, dubbi {len(dubbi)}, #001 confrontabili {len(ep001)}, logger con reazione {len(log)}/{n_log_tot}")


NOMI = {"frena": "frena forte", "rallenta": "rallenta", "si_ferma": "si ferma", "prosegue": "prosegue", "ferma": "bici ferma",
        "curva_sx": "gira a sinistra", "curva_dx": "gira a destra", "curva": "gira"}


def txt_reaz(q):
    if not q.get("n_totale"):
        return "nessun esempio"
    c = q["reazioni"]
    return ", ".join(f"{' + '.join(NOMI.get(x, x) for x in k.split('+'))} {v}" for k, v in list(c.items())[:4])


def scrivi_md(meta, righe, dubbi):
    L = ["# Confronto logger <-> #001 per situazione", "",
         f"Aggiornato il {meta['data']}. Regola di Daniele (D042, 17/12): **da nessun logger Asmile impara a guidare**. I logger mostrano le "
         "situazioni e cosa fa chi guida; **la verita' e' #001**. Dove logger e #001 si comportano uguale il maestro impara; dove no, "
         "o #001 non ha ancora quella situazione, e' un dubbio: lo decide il maestro se le regole lo coprono, altrimenti va a Daniele (max 5).", "",
         "## Come e' fatto il confronto (in breve)",
         f"- Per ogni episodio si guarda una finestra da 1,5 s prima a 1,5 s dopo (max 6 s di durata). Stessa regola per #001 e logger: "
         f"**frena** = rallentamento di almeno {RL.SOGLIA_FRENA} m/s2, **rallenta** da {RL.SOGLIA_RALLENTA}, **curva** = giro oltre {RL.SOGLIA_CURVA_DPS:.0f} gradi/s, "
         "**ferma** = sta ferma (la bici ferma non e' guida e non conta nelle percentuali).",
         "- #001: la velocita' viene dalla ruota (encoder) e la curva dal giroscopio. Logger02: tutto dalla IMU (accelerometro in avanti e imbardata); "
         "assi gia' calibrati con la visione del 23-24/11.",
         f"- \"Concordano\" = almeno {MIN_N} episodi in marcia per lato **e** quote di rallenta/frena e di curva entro {int(SOGLIA_DIFF * 100)} punti. "
         "Per #001 si usano solo gli episodi nati dalla scena (non quelli nati da una frenata di Daniele, che sono scelti proprio perche' c'e' una frenata: "
         "sono riportati a parte).", "",
         "## Numeri", f"- Episodi #001 confrontabili (con sensori nella finestra): {meta['episodi_001_confrontabili']} (senza sensori: {meta['episodi_001_senza_sensori']}).",
         f"- Episodi logger02: {meta['episodi_logger_totali']}, con reazione dalla IMU: {meta['episodi_logger_con_reazione']}.",
         "- Situazioni: " + ", ".join(f"{k} = {v}" for k, v in sorted(meta["conteggio"].items())) + ".", "",
         "## Tabella", "", "| situazione | #001 (verita') | logger02 | concordano | chi decide |", "|---|---|---|---|---|"]
    for r in righe:
        q1, ql = r["verita_001"], r["logger"]
        chi = "maestro (impara)" if r["concordano"] == "si" else ("maestro (regole)" if r["coperta_da_regole"] else
                                                                 ("**Daniele**" if r.get("dubbio") else "nessuno (pochi dati)"))
        L.append(f"| {r['situazione']} | {q1.get('n_totale', 0)} ep: {txt_reaz(q1)} | {ql.get('n_totale', 0)} ep: {txt_reaz(ql)} | {r['concordano']} | {chi} |")
    L += ["", "## Una situazione per volta", ""]
    for r in righe:
        q1, ql, qf = r["verita_001"], r["logger"], r["frenate_001_etichettate"]
        L.append(f"### {r['situazione']} — concordano: **{r['concordano']}**")
        L.append(f"- {r['perche']}.")
        if q1.get("n_marcia"):
            L.append(f"- #001 (verita'): {q1['n_marcia']} episodi in marcia in {q1['n_sessioni']} sessioni; rallenta/frena {int(100 * q1['quota_rallenta_o_frena'])}%, "
                     f"frena forte {int(100 * q1['quota_frena'])}%, curva {int(100 * q1['quota_curva'])}%; decelerazione massima mediana {q1['decel_max_p50']} m/s2 (p90 {q1['decel_max_p90']}).")
            for x in r["verita_001_esempi"]:
                L.append(f"  - esempio #001: {x.get('sessione')} t={x.get('t_ms')} ms, v {x.get('v_kmh')} km/h, {NOMI.get(x['reazione'], x['reazione'])}, decel max {x.get('decel_max')} m/s2")
        else:
            L.append("- #001: nessun episodio in marcia con sensori per questa situazione.")
        if qf.get("n_totale"):
            L.append(f"- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: {qf['n_totale']} (reazioni: {txt_reaz(qf)})."
                     + (f" Quando frena, decelerazione massima mediana {qf['decel_se_frena_p50']} m/s2 su {qf['n_frena']} frenate" if qf.get("n_frena") else "")
                     + (f"; sul logger quando frena {ql['decel_se_frena_p50']} m/s2 su {ql['n_frena']}." if ql.get("n_frena") else "."))
        if ql.get("n_marcia"):
            L.append(f"- Logger02: {ql['n_marcia']} episodi in marcia in {ql['n_sessioni']} sessioni / {ql['n_giorni']} giorni; rallenta/frena {int(100 * ql['quota_rallenta_o_frena'])}%, "
                     f"curva {int(100 * ql['quota_curva'])}%, ferma {int(100 * ql['quota_ferma'])}% (sul totale); decel max mediana {ql['decel_max_p50']} m/s2.")
            for x in r["logger_esempi"]:
                L.append(f"  - esempio logger: {x.get('sessione')} t_video={x.get('t_video_s')} s, {NOMI.get(x['reazione'], x['reazione'])}, decel max {x.get('decel_max')} m/s2, imbardata picco {x.get('yaw_picco')} dps")
        else:
            L.append("- Logger02: nessun episodio in marcia con reazione misurata.")
        L.append(f"- **Decisione:** {r['decisione']}.")
        if r.get("dubbio"):
            L.append(f"- Dubbio creato: `{r['dubbio']}`; clip: {r.get('dubbio_clip') or 'NON generata (guardare il video originale a t_video_s)'}.")
        if r.get("dubbio_nota"):
            L.append(f"- Dubbio NON creato: {r['dubbio_nota']}.")
        L.append("")
    L += ["## Dubbi per Daniele (si guardano insieme quando sono 10, Daniele 18/12)", ""]
    if dubbi:
        for s, p, c in dubbi:
            L.append(f"- {s}: `{p}` — clip {c or 'non generata'}" if p else f"- {s}: gia' risolto da Daniele, non riaperto")
    else:
        L.append("- Nessuno: tutte le situazioni non concordi sono coperte dalle regole, oppure hanno troppo pochi esempi.")
    L += ["", "## Cosa NON e' provato",
          "- La reazione del logger02 viene da una IMU montata su una bici guidata da una persona: dice **cosa ha fatto chi guidava**, non cosa e' giusto fare. Non e' mai una verita' da sola.",
          "- Gli assi della IMU di logger02 sono stati verificati con la visione il 23-24/11. Dopo il 25/11 non c'e' una verifica visiva nuova: si e' solo controllato che il montaggio non sia cambiato (verticale da fermo entro 20 gradi).",
          "- Le soglie (0,7 / 0,4 m/s2, 22 gradi/s) sono un giudizio di mestiere preso da #001; la IMU filtrata a 1 s non vede i rallentamenti brevi e la pedalata puo' sporcare i valori piccoli.",
          "- Curva: su tutte le situazioni insieme, #001 gira nel %d%% degli episodi in marcia e logger02 nel %d%% (rallenta/frena: %d%% contro %d%%). "
          "Un salto cosi' puo' essere vero (posti diversi) o essere il montaggio: se il logger02 ruota col manubrio vede curve che la bici non fa. Non e' stato verificato." % (
              100 * meta["base_tutte_le_situazioni"]["asmile_001"]["quota_curva"], 100 * meta["base_tutte_le_situazioni"]["logger02"]["quota_curva"],
              100 * meta["base_tutte_le_situazioni"]["asmile_001"]["quota_rallenta_o_frena"], 100 * meta["base_tutte_le_situazioni"]["logger02"]["quota_rallenta_o_frena"]),
          "- #001: molti episodi di scena non hanno i sensori agganciati (sessioni senza aggancio nel set delle manovre: vedi 'senza sensori' in alto); la verita' #001 usa solo gli altri. Un aggancio per orologio sarebbe un lavoro a parte: non l'ho tirato a indovinare.",
          "- Curva: gli episodi logger02 di curva (67) vengono da sessioni vecchie di novembre senza clip/IMU agganciabile: la riga 'curva' non ha esempi logger. Dove il 'no' dipende soprattutto dalla quota di curva (stop_richiesto, ostacolo_fermo) va letto con prudenza: la curva del logger e' la misura meno sicura.",
          "- La situazione dell'episodio logger e' quella della scena (confidenza 0,5): se la scena e' letta male, il confronto lo e' anche.",
          "- Le \"quote\" su pochi episodi (meno di 20) sono indicative, non statistiche."]
    open(OUT_MD, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
