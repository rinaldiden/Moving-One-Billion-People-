#!/usr/bin/env python3
"""registro_situazioni.py — REGISTRO DELLE SITUAZIONI DI GUIDA (asmile-seg-situation, 03/12/2026, richiesta di Daniele via /maestro)

"Un registro di situazioni nuove / che mancano in un contesto di guida, che servono per allenare Asmile: poi mandami a fare
video nelle situazioni che mancano."

Cosa fa (deterministico, solo CPU leggera, NESSUN SAM 3, rilanciabile dopo ogni sessione nuova del maestro):
  1. legge i MINIMI dichiarati PRIMA di contare:  03_situations/minimi_situazioni.json  (committati prima: 50c6cf08)
  2. raccoglie gli EPISODI da fonti gia' esistenti, sempre leggendo scena + sensori nell'insieme (non fotogramma per fotogramma):
       a) risposte di Daniele ('perche' ho frenato') -> training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl
          (le righe solo_freno_come / frenata_di_prova NON diventano MAI situazioni, e il loro intorno +-3 s e' escluso dalle scene)
       b) manovre dai sensori (sterzate -> curva) e regole del 'perche' (candidate, mai solide) -> training/set_manovre/set_manovre.jsonl
       c) scena per fotogramma a 1 Hz (oggetti + sfondo) incrociata coi sensori della stessa sessione (velocita', sterzo)
          -> asmile-loggers/_seg_auto/<sessione>/objects_left.csv, stuff_left.csv  (sensori solo se la sessione e' agganciata:
          compare come sessione_video in manovre_001.csv, stesso metodo di estrai_manovre_001; altrimenti scena sola, conf <= 0.5)
  3. confidenza per episodio (additiva, dichiarata sotto); solido = conf >= soglia_solido (0.6)
  4. conta per situazione: episodi, secondi, sessioni, giorni, luce, velocita', unita', esempi; confronta coi minimi ->
     coperta / scarsa / mancante;  unknown ricorrenti e proposte da_confermare restano proposte (mai definitive)
  5. scrive 03_situations/registro_situazioni.jsonl (una riga per situazione + riga meta), episodi_situazioni.jsonl (tutti gli
     episodi) e VIDEO_DA_FARE.md (italiano semplice, ordinato per quanto serve ad Asmile: sicurezza prima)

REGOLA D'ORO: meglio unknown che un'etichetta forzata. Le scene senza sensori non diventano mai episodi solidi. Una situazione
nuova entra solo come proposta 'da_confermare' (con le parole di Daniele), mai nella tassonomia da sola.
asmile2 (storico, altra unita') si mostra ma NON conta per i minimi. Mai trasferire fra unita': i conteggi sono per unita'.

Uso:  python3 training/perception_pipeline/registro_situazioni.py [--prova]
      (con python che ha numpy+pandas; maestro_auto lo lancia con PY)
"""
import argparse, collections, csv, glob, json, math, os, re, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))                 # projects/asmile
OUT = os.path.join(HERE, "03_situations")
MINIMI = os.path.join(OUT, "minimi_situazioni.json")
TASSONOMIA = os.path.join(HERE, "knowledge", "situation_taxonomy.md")
REGISTRO_DEC = os.path.join(HERE, "casi_dubbi", "decisioni_daniele.jsonl")
SET = os.path.join(ROOT, "training", "set_manovre", "set_manovre.jsonl")
MANOVRE001 = os.path.join(ROOT, "training", "set_manovre", "manovre_001.csv")
PERCHE95 = os.path.join(ROOT, "training", "set_manovre", "perche_frenate_001_20261125.csv")
INV = os.path.join(ROOT, "training", "set_manovre", "inventario_sessioni.csv")
SEG_AUTO = os.path.join(ROOT, "asmile-loggers", "_seg_auto")
FATTI = os.path.join(HERE, "coda_maestro", "fatti")
CLASSI_NUOVE = os.path.join(ROOT, "training", "segmentation", "classi_nuove.jsonl")
CORPUS = {"asmile-001", "asmile-logger001", "logger02"}              # unita' che alimentano Asmile (asmile2 = storico)
W, H = 1280.0, 800.0
CIRC = 0.3374                                                           # m per giro encoder (D011), come estrai_manovre_001
LUMA_BUIO = 45
FINTA = "2026-10-30"

# ---------------------------------------------------------------- confidenza (dichiarata) --------------------------------
CONF = dict(
    daniele=0.90,            # Daniele ha detto il perche' (motivo scelto)
    daniele_nota=0.75,       # solo parole della sua nota, mappate con parole chiave (lette a mano nella tabella del registro)
    curva_sensori_001=0.65,  # |gyro_z|>22 gradi/s + manubrio>=5 gradi su #001 (due sensori concordi)
    curva_sensori_altra=0.50,  # logger: solo IMU da video (qualita' bassa/media)
    regola=0.35,             # regola del perche' (13/30 giusta): MAI solida da sola
    scena_sensori_reazione=0.75,   # scena + bici in moto + reazione (rallenta >=0.5 m/s o sterzo >=5 gradi) entro 5 s
    scena_sensori_senza=0.55,      # scena + bici in moto ma nessuna reazione: forse non era nel corridoio
    scena_sola=0.50,         # nessun sensore agganciato: non so se la bici si muoveva
    scena_senza_posizione=0.55,    # cordolo/semaforo senza posizione laterale: mai solida da sola
)
SOLIDO = 0.6

# ---------------------------------------------------------------- risposte di Daniele -> situazione ----------------------
MOTIVI = {
    "curva": ["curva"], "curva_cieca": ["curva_cieca", "curva"], "curva cieca": ["curva_cieca", "curva"],
    "incrocio_cieco": ["incrocio"], "incrocio o immissione": ["incrocio"], "incrocio_immissione": ["incrocio"],
    "stop_segnale": ["stop_richiesto"], "stop_linea_a_terra": ["stop_richiesto"],
    "persona_bici": ["pedone_vicino"], "persona o bici": ["pedone_vicino"], "persone": ["bici_pedone_gruppo"],
    "auto_ferma_sulla_traiettoria": ["ostacolo_fermo"], "auto ferma davanti": ["ostacolo_fermo"],
    "passaggio_stretto": ["passaggio_stretto"], "auto_in_arrivo": ["veicolo_in_arrivo"], "svolta": ["curva"],
    "veicolo_in_manovra": ["veicolo_in_manovra"], "arrivo_destinazione": ["arrivo_destinazione"],
    "arrivo a destinazione": ["arrivo_destinazione"], "auto_ferma_laterale": ["auto_ferma_laterale"],
}
# parole chiave nelle note (ordine: la prima che scatta per gruppo; piu' gruppi possono scattare). Tutto minuscolo.
NOTE_KEYS = [
    (r"curva (secca|cieca)|curva_cieca", ["curva_cieca", "curva"]),
    (r"incrocio", ["incrocio"]),
    (r"linea (dello |di )?stop|\bstop\b", ["stop_richiesto"]),
    (r"passaggio stretto|assaggio stretto|stringono il passaggio|tra (i )?paletti|tra due paletti", ["passaggio_stretto"]),
    (r"gruppo di persone|le persone|persone\b", ["bici_pedone_gruppo"]),
    (r"\bpersona\b", ["pedone_vicino"]),
    (r"macchina (che era )?parcheggiata|contro (una )?macchina|muro|transenna|fioriera|fontana|bancale", ["ostacolo_fermo"]),
    (r"macchina che arrivava|arrivava una macchina|veniva verso di me", ["veicolo_in_arrivo"]),
    (r"furgone|in manovra", ["veicolo_in_manovra"]),
    (r"auto parcheggiata|auto ferme ai lati", ["auto_ferma_laterale"]),
    (r"destinazione", ["arrivo_destinazione"]),
    (r"cordolo", ["cordolo_marciapiede"]),
    (r"inversione", ["inversione_marcia"]),
    (r"lavorava|al lavoro", ["persona_al_lavoro_su_strada"]),
    (r"svolt|curv", ["curva"]),
]
# note che cambiano il senso della parola chiave (letto a mano, es. #21 e #13 del 30/11): la frenata e' per un'altra ragione
NOTE_ECCEZIONI = [
    (r"allargare e fare la curva", ["curva"]),
    (r"fatto inversione", ["inversione_marcia"]),
    (r"ci passavo accanto|doveva frenare|ho frenato anch'io|ho frenato anch.io", []),
]
REGOLA_MAP = {"curva": "curva", "ostacolo_traiettoria": "ostacolo_fermo", "persona_bici": "pedone_vicino",
              "incrocio_immissione": "incrocio", "stop_segnale": "stop_richiesto", "auto_ferma_laterale": "auto_ferma_laterale"}

CLASSI_PERSONA = {"person", "child", "stroller", "wheelchair"}
CLASSI_VEICOLO = {"car", "van", "truck", "bus", "motorcycle", "tractor"}
CLASSI_OSTACOLO = {"traffic cone", "bollard", "trash can", "planter", "barrier", "boom barrier", "chain", "bench"}
CLASSI_ANIMALE = {"animal", "dog", "cat", "horse"}

DOVE = {   # come lo dice Daniele: dove/quando girare, per situazione (italiano semplice)
    "pedone_vicino": "persone vicine in centro, a passo d'uomo e in un viale piu' veloce (fino a ~12 km/h)",
    "bici_pedone_gruppo": "gruppi di persone/bici ravvicinati: marciapiede stretto, uscita da scuola o bar, mercato",
    "stop_richiesto": "incrocio con stop e linea bianca dipinta: arrivarci piano e anche a ~12 km/h, fermarsi davvero",
    "ostacolo_fermo": "ostacoli bassi e fermi sul percorso: paletti, fioriere, cestini, transenne, muro dritto davanti, auto ferma",
    "passaggio_stretto": "passaggi tra paletti, auto parcheggiate e muri (pochi cm oltre la bici), con e senza persone",
    "veicolo_in_arrivo": "auto che arrivano incontro in una strada stretta o da un incrocio, a due velocita'",
    "incrocio": "incroci e immissioni, anche senza visuale (curva cieca), con auto che possono passare",
    "precedenza": "incrocio con precedenza (senza stop): cedere il passo a chi arriva",
    "semaforo": "un semaforo: rosso (fermarsi) e verde (ripartire)",
    "animale": "cani/gatti al guinzaglio o liberi vicino alla strada (anche solo 5 passaggi)",
    "cordolo_marciapiede": "cordoli e bordi del marciapiede alti vicino al percorso (aiuole, fioriere)",
    "curva": "curve a destra e a sinistra, lente e piu' veloci",
    "veicolo_sorpasso": "auto che ti superano da dietro/da lato vicino",
    "strada_aperta": "tratti liberi senza niente: servono anche questi, per non frenare a vuoto",
    "curva_cieca": "curva stretta senza visuale (come quella a sinistra di 90 gradi del 25/11)",
    "arrivo_destinazione": "arrivare alla meta e fermarsi (negozio, portone): non e' uno stop ne' un ostacolo",
    "veicolo_in_manovra": "furgoni o auto che fanno manovra davanti a te",
    "auto_ferma_laterale": "auto parcheggiate di lato: rallentare e allargare",
    "inversione_marcia": "strada chiusa o troppo stretta: fermarsi, fare manovra, ripartire",
    "persona_al_lavoro_su_strada": "cantiere o persona che lavora in strada con cartello",
}


# ------------------------------------------------------------------------------------- utilita' -----------------------
def leggi_jsonl(p):
    return [json.loads(l) for l in open(p) if l.strip().startswith("{")] if os.path.exists(p) else []


def tassonomia_nomi():
    t = open(TASSONOMIA).read()
    return set(re.findall(r"^- \*\*([a-z_]+)\*\*", t, re.M))


def luce_da_ora(hhmm):
    """giorno se fra 07:30 e 16:50 (Tirano, nov-dic); altrimenti poca_luce"""
    try:
        h, m = map(int, hhmm.split(":")[:2])
    except Exception:
        return "sconosciuta"
    x = h * 60 + m
    return "giorno" if 7 * 60 + 30 <= x <= 16 * 60 + 50 else "poca_luce"


def luce_da_luma(luma):
    if luma in (None, "", "nan"):
        return None
    try:
        return "giorno" if float(luma) >= LUMA_BUIO else "poca_luce"
    except Exception:
        return None


def data_da_nome(sess):
    m = re.match(r"(?:session|clip)_(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)", sess or "")   # 17/12: anche le clip di logger02
    if not m or (m.group(1) + "-" + m.group(2) + "-" + m.group(3) == FINTA and m.group(4) == "18"):
        return None, None                                              # orologio finto 30/10 18:00: data e ora sconosciute
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}", f"{m.group(4)}:{m.group(5)}"


def prove_e_risposte():
    """prove = {(sessione, n)} da escludere SEMPRE; risposte = {(sessione, n): riga ultima}"""
    prove, risp = set(), {}
    for r in sorted(leggi_jsonl(REGISTRO_DEC), key=lambda r: r.get("quando", "")):
        n = r.get("frenata")
        if n is None:
            continue
        try:
            k = (r["sessione"], int(n))
        except (TypeError, ValueError):
            continue                       # 06/12: frenate per tempo "mm:ss.d" (stage frenate_perse_v4), non per numero: qui non si abbinano
        if r.get("uso") == "solo_freno_come" or r.get("motivo") == "frenata_di_prova":
            prove.add(k); risp.pop(k, None)
            continue
        if k in prove:
            continue
        risp[k] = r
    return prove, risp


def mappa_risposta(r):
    """-> (lista situazioni, via) ; via = 'motivo' | 'nota' | None"""
    mot = (r.get("motivo") or "").strip().lower()
    nota = (r.get("nota") or "").strip().lower()
    out = []
    for tok in re.split(r"\+", mot) if mot else []:
        out += MOTIVI.get(tok.strip(), [])
    if out:
        return list(dict.fromkeys(out)), "motivo"
    for rx, sits in NOTE_ECCEZIONI:
        if re.search(rx, nota):
            return list(sits), ("nota" if sits else None)
    for rx, sits in NOTE_KEYS:
        if re.search(rx, nota):
            out += sits
    if "stop_richiesto" in out and "incrocio" in out:
        out.remove("incrocio")                    # 'stop prima di un incrocio' (frase del VLM): la situazione e' lo stop
    return list(dict.fromkeys(out)), ("nota" if out else None)


# --------------------------------------------------------------------------------------- luce / inventario --------------
def carica_inventario():
    inv = {}
    if os.path.exists(INV):
        for x in csv.DictReader(open(INV)):
            inv[(x["unita"], x["sessione"])] = x
    return inv


def carica_fatti():
    f = {}
    for p in glob.glob(os.path.join(FATTI, "asmile-001_session_*.json")):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        f[d.get("sessione")] = d
    return f


# ------------------------------------------------------------------------------------ episodi dal set ------------------
def episodi_dal_set(prove, risp, inv):
    ep, tabella, non_mappate = [], [], 0
    righe = leggi_jsonl(SET)
    # numerazione 1..N delle frenate di Daniele per sessione = quella di casi_sessione_001.frenate()
    per_sess = collections.defaultdict(list)
    for r in righe:
        if r.get("unita") == "asmile-001" and r.get("sessione_video") and r.get("tipo") == "frenata" \
                and r.get("chi") == "Daniele" and r.get("frame") is not None:
            per_sess[r["sessione_video"]].append(r)
    for s in per_sess:
        per_sess[s].sort(key=lambda r: float(r["t_ms"]))
    num = {}                                                           # (sess, n) -> riga del set
    for s, lst in per_sess.items():
        for i, r in enumerate(lst, 1):
            num[(s, i)] = r
    # 25/11 session_20261125_095037: le 30 frenate non hanno sessione_video nel set; n -> frame e t_wall da perche_frenate
    s95 = "session_20261125_095037"
    if os.path.exists(PERCHE95):
        for x in csv.DictReader(open(PERCHE95)):
            if x.get("gruppo") == "costruzione" or x.get("gruppo") == "verifica" or True:
                n = int(x["n"])
                num[(s95, n)] = dict(unita="asmile-001", sessione_video=s95, tipo="frenata", chi="Daniele", frame=x["frame"],
                                     t_ms=None, t_video_s=float(x["t_video_s"]), v0_kmh=x["v0_kmh"], ora="2026-11-25T09:50:00",
                                     ora_affidabile=True, perche=x.get("perche_regola"), conf="bassa")

    def chiave_sessione(r):
        return r.get("sessione_video") or r.get("sessione") or ("sensori:" + os.path.basename(r.get("file_sensori") or "?") +
                                                                "|" + (r.get("ora") or "?")[:10])

    def giorno_luce(r):
        ora = r.get("ora") or ""
        g = ora[:10] if re.match(r"\d{4}-\d\d-\d\d", ora) else None
        l = "sconosciuta"
        if len(ora) >= 16 and r.get("ora_affidabile") in (True, "True"):
            l = luce_da_ora(ora[11:16])
        else:
            x = inv.get((r.get("unita"), r.get("sessione") or r.get("sessione_video") or ""))
            if x:
                l = luce_da_luma(x.get("luminosita_media")) or "sconosciuta"
        return g, l

    def base(r, sit, conf, fonte, nota=""):
        g, l = giorno_luce(r)
        t_video = r.get("t_video_s")
        v = r.get("v0_kmh")
        return dict(situazione=sit, unita=r.get("unita"), sessione=chiave_sessione(r), giorno=g, luce=l,
                    t_ms=int(float(r["t_ms"])) if r.get("t_ms") not in (None, "", "nan") else None,
                    t_video_s=t_video, frame=int(float(r["frame"])) if str(r.get("frame") or "").replace(".0", "").isdigit() else None,
                    durata_s=float(r.get("durata_s") or 1.0) if str(r.get("durata_s") or "").replace(".", "").isdigit() else 1.0,
                    v_kmh=float(v) if v not in (None, "", "nan") else None, conf=round(conf, 2), fonte=fonte, nota=nota)

    risposte_usate = set()
    # (a) risposte di Daniele
    for (sess, n), d in sorted(risp.items()):
        r = num.get((sess, n))
        if r is None:
            non_mappate += 1
            continue
        sits, via = mappa_risposta(d)
        tabella.append(dict(sessione=sess, n=n, motivo=d.get("motivo"), nota=(d.get("nota") or "")[:90], situazioni=sits, via=via))
        if not sits:
            non_mappate += 1
            continue
        risposte_usate.add((sess, n))
        # 03/12 VETO scettico: un evento = una situazione, salvo prova distinta. 'curva cieca' include la curva; dalle sole PAROLE
        # della nota (parole chiave) si tiene una situazione sola (la prima della lista, ordinata per specificita'); dal MOTIVO scelto
        # da Daniele restano i token che ha scritto lui (es. curva_cieca+incrocio_cieco), perche' sono prove distinte dette da lui.
        if "curva_cieca" in sits and "curva" in sits:
            sits = [x for x in sits if x != "curva"]
        if via == "nota" and len(sits) > 1:
            sits = sits[:1]
        for s in sits:
            cf = CONF["daniele"] if via == "motivo" else CONF["daniele_nota"]
            if s == "bici_pedone_gruppo":
                cf = min(cf, 0.55)          # 'persone' al plurale non vuol dire >=3: mai solida da sola
            ep.append(base(r, s, cf, "daniele" if via == "motivo" else "daniele_nota", (d.get("nota") or "")[:90]))
    # frenate di Daniele (non prove) senza risposta: regola (candidata) o unknown
    giusti = {id(r): k for k, r in num.items()}
    for (sess, n), r in sorted(num.items()):
        if (sess, n) in prove or (sess, n) in risposte_usate:
            continue
        reg = (r.get("perche") or "").strip()
        sit = REGOLA_MAP.get(reg)
        if sit:
            ep.append(base(r, sit, CONF["regola"], "regola", "regola del perche' (bassa)"))
        else:
            ep.append(base(r, "unknown", 0.0, "frenata_senza_motivo", reg or "nessuna regola"))
    # (b) sterzate -> curva; altre frenate di Daniele senza sessione video: unknown se non spiegate (nessun motivo disponibile)
    for r in righe:
        if r.get("tipo") == "sterzata" and r.get("chi") == "Daniele":
            u = r.get("unita")
            if u == "asmile-001":
                ep.append(base(r, "curva", CONF["curva_sensori_001"], "sensori", f"imbardata {r.get('imbardata_picco_dps')} dps, manubrio {r.get('sterzo_ampiezza_deg')} gradi"))
            else:
                ep.append(base(r, "curva", CONF["curva_sensori_altra"] if u != "asmile2" else 0.3, "sensori", "solo IMU"))
    return ep, tabella, non_mappate


# ------------------------------------------------------------------------------------ scena + sensori ------------------
def sessioni_agganciate():
    """sessione -> file sensori (il piu' frequente fra le manovre agganciate): stesso aggancio per orologio di estrai_manovre_001"""
    c = collections.defaultdict(collections.Counter)
    if os.path.exists(MANOVRE001):
        for x in csv.DictReader(open(MANOVRE001)):
            if x.get("sessione_video") and x.get("file_sensori"):
                c[x["sessione_video"]][x["file_sensori"]] += 1
    return {s: cnt.most_common(1)[0][0] for s, cnt in c.items()}


def carica_sensori(path_rel):
    sys.path.insert(0, os.path.join(ROOT, "training", "eventi"))
    import soglie_dalle_guide as G
    f = os.path.join(ROOT, path_rel)
    name = os.path.basename(f)[8:-4]
    G.S = f.replace(name, "%s")
    d = G.load(name, CIRC)
    steer = d.steer_deg.values
    return dict(t_ms=d.t_ms.values.astype(float), v=d.v.values, steer=steer, wall=d.wall.values)


def runs_bool(a, gap=2, minlen=1):
    idx = np.where(a)[0]
    if len(idx) == 0:
        return []
    cut = np.where(np.diff(idx) > gap + 1)[0]
    st = np.r_[0, cut + 1]
    en = np.r_[cut, len(idx) - 1]
    return [(int(idx[a_]), int(idx[b_])) for a_, b_ in zip(st, en) if idx[b_] - idx[a_] + 1 >= minlen]


def episodi_scena(sess, sens_rel, escl_t, fatti, inv, ev_t=(), unita="asmile-001", d=None, cam="left"):
    d = d or os.path.join(SEG_AUTO, sess)
    po, ps = os.path.join(d, f"objects_{cam}.csv"), os.path.join(d, f"stuff_{cam}.csv")
    if not (os.path.exists(po) and os.path.exists(ps)) or os.path.getsize(po) < 50 or os.path.getsize(ps) < 50:
        return [], None
    obj = pd.read_csv(po); stf = pd.read_csv(ps)
    t0 = int(stf.t_ms.min())
    ns = int((stf.t_ms.max() - t0) // 1000) + 1
    obj = obj[obj.conf >= 0.6].copy()
    obj["sec"] = ((obj.t_ms - t0) // 1000).astype(int)
    stf["sec"] = ((stf.t_ms - t0) // 1000).astype(int)
    cx = (obj.x1 + obj.x2) / 2 / W; hh = (obj.y2 - obj.y1) / H; ww = (obj.x2 - obj.x1) / W; yb = obj.y2 / H
    obj["cx"], obj["h"], obj["w"], obj["yb"] = cx, hh, ww, yb

    HP = {}

    def flag(mask, nome=None):
        a = np.zeros(ns, bool)
        s = obj.loc[mask, "sec"].unique()
        a[s[s < ns]] = True
        if nome:                                              # altezza max del box (px) per secondo: per il controllo a campione
            hp = np.zeros(ns)
            m = (obj.loc[mask].groupby("sec").h.max() * H)
            hp[m.index.values[m.index.values < ns]] = m.values[m.index.values < ns]
            HP[nome] = hp
        return a

    c = obj["classe"]
    # 03/12 VETO scettico: 'piedi in basso' (yb) da solo scambia lontano per vicino nei vicoli stretti -> serve anche un'altezza minima del box
    # persona: altezza >=0.20 H (160 px, ~10 m) insieme ai piedi in basso, oppure >=0.35 H (280 px)
    p_near = flag(c.isin(CLASSI_PERSONA) & obj.cx.between(0.15, 0.85) & (((obj.yb >= 0.65) & (obj.h >= 0.20)) | (obj.h >= 0.35)), "pedone_vicino")
    veh_near_mask = c.isin(CLASSI_VEICOLO) & obj.cx.between(0.10, 0.90) & ((obj.w >= 0.30) | (obj.h >= 0.30))
    v_near = flag(veh_near_mask)
    o_near = flag(c.isin(CLASSI_OSTACOLO) & obj.cx.between(0.30, 0.70) & (obj.yb >= 0.65) & (obj.h >= 0.10), "ostacolo_fermo")   # >=80 px
    an_near = flag(c.isin(CLASSI_ANIMALE) & obj.cx.between(0.15, 0.85) & (obj.h >= 0.12), "animale")   # >=96 px; niente piu' 'yb>=0.60' da solo (cagnolino lontano, ombra sotto un'auto)
    tl = flag((c == "traffic light") & (obj.h >= 0.08))
    ss = flag((c == "stop sign") & (obj.h >= 0.08))
    # gruppo: >=3 persone/bici con h>=0.15 nello stesso fotogramma
    g = obj[(c.isin(CLASSI_PERSONA | {"bicycle"})) & (obj.h >= 0.15)].groupby(["sec", "frame"]).size().groupby("sec").max()
    grp = np.zeros(ns, bool); gs = g[g >= 3].index.values; grp[gs[gs < ns]] = True
    # larghezza max del veicolo vicino per secondo (crescita)
    vw = np.zeros(ns)
    if veh_near_mask.any():
        m = obj[veh_near_mask].groupby("sec").w.max()
        vw[m.index.values[m.index.values < ns]] = m.values[m.index.values < ns]
    line = np.zeros(ns, bool); ls = stf.loc[stf.linea_stop == 1, "sec"].unique(); line[ls[ls < ns]] = True
    pct = lambda col: stf.groupby("sec")[col].max().reindex(range(ns)).fillna(0).values
    p_strada, p_cordolo = pct("pct_strada"), pct("pct_cordolo")
    fr_sec = stf.groupby("sec").frame.min().reindex(range(ns)).ffill().fillna(0).astype(int).values

    # sensori, se agganciati
    sens = None
    if sens_rel:
        try:
            sens = carica_sensori(sens_rel)
        except Exception as e:
            print(f"  [{sess}] sensori non leggibili ({e}): scena sola", file=sys.stderr)
    tt = t0 + (np.arange(ns) + 0.5) * 1000.0
    if sens is not None and (tt[0] < sens["t_ms"][0] - 2000 or tt[-1] > sens["t_ms"][-1] + 2000):
        print(f"  [{sess}] sensori non coprono il video: scena sola", file=sys.stderr)
        sens = None
    if sens is not None:
        v = np.interp(tt, sens["t_ms"], sens["v"]); st = np.interp(tt, sens["t_ms"], sens["steer"])
        # reazione = una frenata di Daniele o una sterzata riconosciuta dal set (soglie dalle guide) fra t-1 e t+5 s.
        # (provato: 'v cala 0.5 m/s o manubrio 5 gradi' scatta nel 56-91% dei secondi in moto: non distingue nulla)
        reaz = np.zeros(ns, bool)
        for tev in ev_t:
            j = (tev - t0) / 1000.0
            reaz[max(0, int(math.floor(j - 5))): min(ns, int(math.ceil(j + 1)) + 1)] = True
        moving = v > 1.0
        ferma = v < 0.3
        wl = sens["wall"][int(len(sens["wall"]) // 2)]
        giorno = str(wl)[:10] if not str(wl).startswith(FINTA) else None
    else:
        v = reaz = moving = ferma = None
        giorno = None
    # esclusione +-3 s dalle frenate di prova
    esclusi = np.zeros(ns, bool)
    for tms in escl_t:
        i = int((tms - t0) // 1000)
        esclusi[max(0, i - 3): min(ns, i + 4)] = True
    # luce
    f = fatti.get(sess) or {}
    luce = luce_da_luma(f.get("luma"))
    dn, hn = data_da_nome(sess)
    if giorno is None:
        giorno = dn
    if luce is None:
        luce = luce_da_ora(hn) if hn else "sconosciuta"
    grp_nome = sess

    ep = []
    cap = None if sens is not None else CONF["scena_sola"]

    def add(sit, a, minlen, conf_fun, nota, gap=2):
        pezzi = []
        for r0, r1 in runs_bool(a & ~esclusi, gap=gap, minlen=minlen):
            # 04/12 (nota dello scettico): una scena lunga (pedone vicino per 88 s) contava 1 episodio: a pezzi di EPISODIO_MAX_S
            n_p = max(1, int((r1 - r0 + 1) // EPISODIO_MAX_S))
            passo = (r1 - r0 + 1) / n_p
            pezzi += [(int(r0 + k * passo), int(r0 + (k + 1) * passo) - 1 if k < n_p - 1 else r1) for k in range(n_p)]
        for s0, s1 in pezzi:
            cf, fonte = conf_fun(s0, s1)
            ep.append(dict(situazione=sit, unita=unita, sessione=sess, giorno=giorno, luce=luce,
                           t_ms=int(t0 + s0 * 1000), t_video_s=float(s0), frame=int(fr_sec[s0]), durata_s=float(s1 - s0 + 1),
                           v_kmh=round(float(v[s0:s1 + 1].mean() * 3.6), 1) if v is not None else None,
                           conf=round(cf, 2), fonte=fonte, nota=nota,
                           box_h_px=int(HP[sit][s0:s1 + 1].max()) if sit in HP else None))

    def cf_reaz(s0, s1, base_reaz=CONF["scena_sensori_reazione"], base_no=CONF["scena_sensori_senza"]):
        if sens is None:
            return CONF["scena_sola"], "scena"
        mov = bool(moving[s0:s1 + 1].any())
        if not mov:
            return 0.0, "scena+sensori"
        return (base_reaz if reaz[s0:s1 + 1].any() else base_no), "scena+sensori"

    def cf_semplice(c):
        return lambda s0, s1: (CONF["scena_sola"], "scena") if sens is None else (c, "scena+sensori")

    attivo = moving if moving is not None else np.ones(ns, bool)
    add("pedone_vicino", p_near & ~grp, 2, cf_reaz, "persona vicina nel corridoio (distanza grezza da posizione nel fotogramma)")
    add("bici_pedone_gruppo", grp, 2, cf_reaz, ">=3 persone/bici ravvicinate")
    add("ostacolo_fermo", o_near & ~p_near, 2, cf_reaz, "oggetto basso fermo al centro e vicino")
    add("animale", an_near, 3, cf_reaz, "animale vicino al corridoio")
    # veicolo: cresce di larghezza >=1.35 in 2 s con bici lenta (<4 km/h) -> in arrivo; altrimenti vicino ma non so se fermo o in arrivo -> unknown
    crescita = np.zeros(ns, bool)
    for i in range(2, ns):
        if vw[i] > 0 and vw[i - 2] > 0 and vw[i] / vw[i - 2] >= 1.35:
            crescita[i] = True
    if sens is not None:
        lenta = v * 3.6 < 4.0
        add("veicolo_in_arrivo", crescita & lenta & ~ferma, 1,
            lambda s0, s1: (CONF["scena_sensori_reazione"], "scena+sensori"), "il veicolo cresce nel fotogramma mentre la bici e' lenta")
        add("unknown", v_near & ~(crescita & lenta) & attivo, 3,
            lambda s0, s1: (0.0, "scena+sensori"), "veicolo grande e vicino davanti: fermo o in arrivo? senza distanza non si sa")
    else:
        add("unknown", v_near, 3, lambda s0, s1: (0.0, "scena"), "veicolo vicino, bici senza sensori agganciati")
    # stop: linea o cartello visto + bici ferma entro 6 s
    if sens is not None:
        stopfermo = np.array([bool((v[i:i + 7] < 0.3).any()) for i in range(ns)])
        add("stop_richiesto", (line | ss) & stopfermo, 1,
            lambda s0, s1: (CONF["scena_sensori_reazione"] - 0.05, "scena+sensori"), "linea/cartello di stop + bici ferma entro 6 s", gap=3)
        add("unknown", (line | ss) & ~stopfermo & moving, 1,
            lambda s0, s1: (0.0, "scena+sensori"), "linea o cartello di stop visto ma la bici non si ferma (contromano? frecce? strisce?)", gap=3)
        add("semaforo", tl & stopfermo, 2, lambda s0, s1: (CONF["scena_sensori_reazione"] - 0.05, "scena+sensori"), "semaforo visto + bici ferma")
    else:
        add("stop_richiesto", line | ss, 1, lambda s0, s1: (CONF["scena_sola"], "scena"), "linea/cartello visto, bici senza sensori", gap=3)
        add("semaforo", tl, 2, lambda s0, s1: (CONF["scena_sola"], "scena"), "semaforo visto, bici senza sensori")
    add("cordolo_marciapiede", p_cordolo >= 1.5, 2, lambda s0, s1: (CONF["scena_senza_posizione"] if sens is not None else CONF["scena_sola"],
        "scena+sensori" if sens is not None else "scena"), "cordolo nel fotogramma (senza posizione laterale: mai solida da sola)")
    libera = (p_strada >= 10) & ~p_near & ~o_near & ~v_near & ~an_near & ~line
    if sens is not None:
        add("strada_aperta", libera & (v * 3.6 >= 5.0), 5, lambda s0, s1: (0.70, "scena+sensori"), "strada libera, bici in moto >=5 km/h per >=5 s", gap=0)
    else:
        add("strada_aperta", libera, 5, lambda s0, s1: (CONF["scena_sola"], "scena"), "strada libera, bici senza sensori", gap=0)
    # scarta episodi con conf 0 (bici ferma: non e' guida) ma tieni gli unknown
    ep = [e for e in ep if e["conf"] > 0 or e["situazione"] == "unknown"]
    info = dict(sessione=sess, secondi=ns, sensori=("si: " + sens_rel) if sens is not None else "no (scena sola)", luce=luce, giorno=giorno,
                ferma_s=int(ferma.sum()) if ferma is not None else None, in_moto_s=int(moving.sum()) if moving is not None else None)
    return ep, info


# ----------------------------------------------------------------------------------------- aggregazione -----------------
EPISODIO_MAX_S = 15.0


def unisci(ep):
    """stessa situazione, stessa sessione, entro 3 s: un solo episodio (tiene la conf piu' alta; la scena corrobora Daniele)"""
    ep = sorted(ep, key=lambda e: (e["situazione"], e["sessione"], e["t_ms"] if e["t_ms"] is not None else (e["t_video_s"] or 0) * 1000, -e["conf"]))
    out = []
    for e in ep:
        t = e["t_ms"] if e["t_ms"] is not None else None
        merged = False
        for o in reversed(out[-8:]):
            if o["situazione"] != e["situazione"] or o["sessione"] != e["sessione"]:
                continue
            to = o.get("_t_ultimo", o["t_ms"])   # 04/12 (nota dello scettico): si unisce entro 3 s dall'ULTIMO campione, ma un
            if o["t_ms"] is not None and t is not None and t - o["t_ms"] > EPISODIO_MAX_S * 1000:   # episodio dura al massimo
                continue                                                                          # EPISODIO_MAX_S (catene da 88 s)
            if t is not None and to is not None and abs(t - to) <= 3000 or (t is None and to is None and abs((e["t_video_s"] or 0) - (o["t_video_s"] or 0)) <= 3):
                if t is not None:
                    o["_t_ultimo"] = t
                if e["conf"] > o["conf"]:
                    e["fonte"] = o["fonte"] + "+" + e["fonte"] if o["fonte"] != e["fonte"] else e["fonte"]
                    o.update({k: e[k] for k in ("conf", "fonte", "nota", "v_kmh") if e.get(k) is not None})
                else:
                    o["fonte"] = o["fonte"] if e["fonte"] in o["fonte"] else o["fonte"] + "+" + e["fonte"]
                o["durata_s"] = max(o["durata_s"], e["durata_s"])
                merged = True
                break
        if not merged:
            out.append(e)
    for o in out:
        o.pop("_t_ultimo", None)
    return out


PRIORITA_SCENA = ["stop_richiesto", "semaforo", "pedone_vicino", "bici_pedone_gruppo", "veicolo_in_arrivo", "animale", "ostacolo_fermo",
                  "cordolo_marciapiede", "strada_aperta"]


def un_evento(ep):
    """03/12 VETO scettico: lo stesso arresto contava come stop, semaforo e ostacolo con solo 'bici ferma' come prova.
    Un evento = una situazione: gli episodi dello stesso istante (+-3 s, stessa sessione) di situazioni diverse si contendono lo stesso
    evento; vince la risposta di Daniele, poi la confidenza, poi la priorita' sopra; gli altri scendono a candidati (conf 0.45).
    'curva' dai sensori (giroscopio+manubrio) e 'unknown' sono prove distinte e non si contendono."""
    def intervallo(e):
        if e["t_ms"] is None:
            return None
        return e["t_ms"] - 3000, e["t_ms"] + e["durata_s"] * 1000 + 3000

    def rango(e):
        umano = e["fonte"].startswith("daniele")
        pr = PRIORITA_SCENA.index(e["situazione"]) if e["situazione"] in PRIORITA_SCENA else -1
        return (0 if umano else 1, -e["conf"], pr)

    cand = [e for e in ep if e["unita"] in CORPUS and e["situazione"] not in ("unknown", "curva") and e["conf"] >= SOLIDO and intervallo(e)]
    cand.sort(key=lambda e: (e["sessione"], rango(e)))
    vincitori, n = [], 0
    for e in cand:
        a0, a1 = intervallo(e)
        for w_ in vincitori:
            if w_["sessione"] != e["sessione"] or w_["situazione"] == e["situazione"]:
                continue
            b0, b1 = intervallo(w_)
            if a0 <= b1 and b0 <= a1:
                e["conf"] = min(e["conf"], 0.45)
                e["fonte"] += "|stesso_evento_di:" + w_["situazione"]
                n += 1
                break
        else:
            vincitori.append(e)
    return ep, n


def esempio(e):
    ts = e.get("t_video_s")
    tvid = f"{int(ts) // 60:02d}:{int(ts) % 60:02d}" if ts is not None else "?"
    return dict(unita=e["unita"], sessione=e["sessione"], t_video=tvid, frame=e.get("frame"), t_ms=e.get("t_ms"), giorno=e["giorno"], luce=e["luce"],
                v_kmh=e.get("v_kmh"), conf=e["conf"], fonte=e["fonte"], nota=e.get("nota", "")[:90])


def valuta(nome, spec, eps):
    """conta e confronta coi minimi dichiarati"""
    conta = [e for e in eps if e["unita"] in CORPUS]
    solidi = [e for e in conta if e["conf"] >= SOLIDO]
    cand = [e for e in conta if 0 < e["conf"] < SOLIDO]
    stor = [e for e in eps if e["unita"] not in CORPUS]
    cond = spec.get("condizioni", {})
    ha = dict(
        luce_giorno=sum(1 for e in solidi if e["luce"] == "giorno"),
        luce_poca=sum(1 for e in solidi if e["luce"] == "poca_luce"),
        v_lenta=sum(1 for e in solidi if e["v_kmh"] is not None and e["v_kmh"] < 8),
        v_veloce=sum(1 for e in solidi if e["v_kmh"] is not None and e["v_kmh"] >= 8))
    sess = {(e["unita"], e["sessione"]) for e in solidi}
    giorni = {e["giorno"] for e in solidi if e["giorno"]}
    check = {"episodi": (len(solidi), spec["episodi"]), "sessioni": (len(sess), spec["sessioni"]), "giorni": (len(giorni), spec["giorni"])}
    for k, m in cond.items():
        check[k] = (ha[k], m)
    mancano = [f"{k} {a}/{b}" for k, (a, b) in check.items() if a < b]
    progresso = float(np.mean([min(1.0, a / b) for a, b in check.values()])) if check else 0.0
    if not solidi:
        stato = "mancante"
    elif not mancano:
        stato = "coperta"
    else:
        stato = "scarsa"
    # esempi: i migliori, una sessione per volta prima
    ordine = sorted(solidi or cand, key=lambda e: (-e["conf"], e["sessione"], e["t_ms"] or 0))
    visti, ex = set(), []
    for e in ordine:
        if e["sessione"] not in visti:
            visti.add(e["sessione"]); ex.append(esempio(e))
        if len(ex) >= 5:
            break
    perunita = collections.Counter(e["unita"] for e in solidi)
    return dict(stato=stato, progresso=round(progresso, 2), mancano=mancano,
                episodi_solidi=len(solidi), episodi_candidati=len(cand), episodi_storici_asmile2=len(stor),
                secondi_solidi=round(sum(e["durata_s"] for e in solidi), 1), sessioni=len(sess), giorni=sorted(giorni),
                luce=dict(collections.Counter(e["luce"] for e in solidi)),
                velocita=dict(lenta_sotto_8=ha["v_lenta"], veloce_da_8=ha["v_veloce"], sconosciuta=sum(1 for e in solidi if e["v_kmh"] is None)),
                per_unita=dict(perunita), per_fonte=dict(collections.Counter(e["fonte"] for e in solidi)), esempi=ex)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prova", action="store_true", help="calcola e stampa, non scrive i file")
    a = ap.parse_args()
    minimi = json.load(open(MINIMI))
    tassonomia = tassonomia_nomi()
    for k in minimi["situazioni"]:
        assert k in tassonomia, f"{k} non e' nella tassonomia fissa: entra solo come proposta da_confermare"
    inv = carica_inventario(); fatti = carica_fatti()
    prove, risp = prove_e_risposte()
    ep, tabella, non_mappate = episodi_dal_set(prove, risp, inv)
    # frenate di prova: tempi da escludere dalle scene (+-3 s) -> per sessione video
    escl = collections.defaultdict(list)
    per_sess = collections.defaultdict(list)
    for r in leggi_jsonl(SET):
        if r.get("unita") == "asmile-001" and r.get("sessione_video") and r.get("tipo") == "frenata" and r.get("chi") == "Daniele" and r.get("frame") is not None:
            per_sess[r["sessione_video"]].append(r)
    for s, lst in per_sess.items():
        lst.sort(key=lambda r: float(r["t_ms"]))
        for i, r in enumerate(lst, 1):
            if (s, i) in prove:
                escl[s].append(float(r["t_ms"]))
    evt = collections.defaultdict(list)                  # eventi (frenate di Daniele non di prova + sterzate) per sessione video
    for s, lst in per_sess.items():
        for i, r in enumerate(lst, 1):
            if (s, i) not in prove:
                evt[s].append(float(r["t_ms"]))
    for r in leggi_jsonl(SET):
        if r.get("unita") == "asmile-001" and r.get("sessione_video") and r.get("tipo") == "sterzata" and r.get("chi") == "Daniele":
            evt[r["sessione_video"]].append(float(r["t_ms"]))
    agg = sessioni_agganciate()
    info_sess = []
    import doppioni                                      # 04/12: copie tagliate della stessa corsa contano una volta sola
    dop = {k.split("/", 1)[1] for k in doppioni.carica() if k.startswith("asmile-001/")}
    for d in sorted(os.listdir(SEG_AUTO)):
        if not d.startswith("session_") or d in dop:
            continue
        e, info = episodi_scena(d, agg.get(d), escl.get(d, []), fatti, inv, evt.get(d, []))
        if info:
            info_sess.append(info)
        ep += e
        print(f"  scena {d}: {len(e)} episodi ({info['sensori'][:30] if info else 'vuota'})", flush=True)
    # 17/12 (Daniele: «segmenti nuovi, situazioni e altre cose che trovi tieni tutto fin quando alleniamo il nuovo modello»):
    # anche le clip dei logger segmentate da maestro_logger.py (_seg_auto/loggers/<unita>/clip_*/objects_A_<n>.csv). Ogni pezzo
    # di clip e' una "sessione" a se'; sensori non agganciati -> scena sola (conf <= scena_sola, mai solide da sole).
    for u in ("logger02",):
        for dc in sorted(glob.glob(os.path.join(SEG_AUTO, "loggers", u, "clip_*"))):
            if not os.path.isdir(dc):
                continue
            for po in sorted(glob.glob(os.path.join(dc, "objects_A_*.csv"))):
                cam = os.path.basename(po)[len("objects_"):-4]
                sess = f"{os.path.basename(dc)}/{cam}"
                e, info = episodi_scena(sess, None, [], fatti, inv, (), unita=u, d=dc, cam=cam)
                if info:
                    info_sess.append(info)
                ep += e
    ep = [x for x in ep if x.get("sessione") not in dop]
    ep = unisci(ep)
    ep, n_dup = un_evento(ep)
    per_sit = collections.defaultdict(list)
    for e in ep:
        per_sit[e["situazione"]].append(e)

    # ---------------------------------------------------- condizione poca luce (sessioni + secondi in moto, dall'inventario) --
    poca = dict(sessioni=0, giorni=set(), secondi_in_moto=0.0, secondi_durata=0.0, moto_non_misurato=0, per_unita=collections.Counter())
    for (u, s_), x in inv.items():
        if u in CORPUS and luce_da_luma(x.get("luminosita_media")) == "poca_luce":
            poca["sessioni"] += 1; poca["per_unita"][u] += 1
            if x.get("data"):
                poca["giorni"].add(x["data"])
            try:
                poca["secondi_durata"] += float(x.get("durata_s") or 0)
            except ValueError:
                pass
            try:
                poca["secondi_in_moto"] += float(x.get("in_movimento_s"))
            except (TypeError, ValueError):
                poca["moto_non_misurato"] += 1
    righe = []
    unk = per_sit.get("unknown", [])
    for nome, spec in sorted(minimi["situazioni"].items(), key=lambda kv: (kv[1]["priorita"], kv[0])):
        v = valuta(nome, spec, per_sit.get(nome, []))
        rilev = {"precedenza": "no: nessuna classe 'dai precedenza' in segmentazione e nessuna risposta di Daniele",
                 "veicolo_sorpasso": "no: serve il moto laterale del veicolo (tracce/distanza), oggi non c'e'",
                 "incrocio": "parziale: solo risposte di Daniele e regola candidata (la forma dell'incrocio non e' misurata)",
                 "passaggio_stretto": "parziale: solo risposte di Daniele; la larghezza richiede la distanza stereo (solo finestre delle frenate)",
                 "cordolo_marciapiede": "parziale: solo risposte di Daniele; nella scena manca la posizione laterale del bordo",
                 "semaforo": "parziale: la classe c'e' ma nessuna risposta di Daniele sul comportamento"}.get(nome, "si: scena + sensori")
        righe.append(dict(tipo="taxonomia", situazione=nome, priorita=spec["priorita"], minimo={k: spec[k] for k in ("episodi", "sessioni", "giorni", "condizioni")},
                          criterio_minimo=spec["criterio"], perche_minimo=spec["perche"], rilevabile=rilev, **v))
    for nome, spec in sorted(minimi["proposte_da_confermare"].items(), key=lambda kv: (kv[1]["priorita"], kv[0])):
        v = valuta(nome, spec, per_sit.get(nome, []))
        righe.append(dict(tipo="proposta_da_confermare", situazione=nome, priorita=spec["priorita"], minimo={k: spec[k] for k in ("episodi", "sessioni", "giorni", "condizioni")},
                          criterio_minimo=spec["criterio"], perche_minimo=spec["perche"], rilevabile="si: solo dalle parole di Daniele",
                          nota="PROPOSTA: entra nella tassonomia solo se Daniele conferma", **v))
    # condizione poca luce
    pc = minimi["condizione_poca_luce"]
    ok_pl = poca["sessioni"] >= pc["sessioni"] and len(poca["giorni"]) >= pc["giorni"] and poca["secondi_in_moto"] >= pc["secondi_in_moto"]
    sp_stato = "coperta" if ok_pl else ("scarsa" if poca["secondi_in_moto"] > 0 else "mancante")   # nessun secondo IN MOTO misurato = mancante
    poca_uno = poca["per_unita"].get("asmile-001", 0)
    righe.append(dict(tipo="condizione", situazione="condizione_poca_luce", priorita=pc["priorita"], minimo={k: pc[k] for k in ("sessioni", "giorni", "secondi_in_moto")},
                      criterio_minimo=pc["criterio"], perche_minimo=pc["perche"], rilevabile="si: luminosita' del video (soglia 45) o ora",
                      stato=sp_stato, progresso=round(min(1.0, poca["secondi_in_moto"] / pc["secondi_in_moto"]), 2),
                      mancano=[x for x in (f"sessioni {poca['sessioni']}/{pc['sessioni']}" if poca["sessioni"] < pc["sessioni"] else None,
                                           f"giorni {len(poca['giorni'])}/{pc['giorni']}" if len(poca["giorni"]) < pc["giorni"] else None,
                                           f"secondi_in_moto {int(poca['secondi_in_moto'])}/{pc['secondi_in_moto']}" if poca["secondi_in_moto"] < pc["secondi_in_moto"] else None) if x],
                      sessioni=poca["sessioni"], giorni=sorted(poca["giorni"]), secondi_in_moto=int(poca["secondi_in_moto"]),
                      per_unita=dict(poca["per_unita"]), episodi_solidi=0, esempi=[],
                      secondi_video_totali=int(poca["secondi_durata"]), sessioni_moto_non_misurato=poca["moto_non_misurato"],
                      nota=f"{poca['sessioni']} sessioni con video scuro (quasi tutte logger di novembre) ma il moto non e' misurato in "
                           f"{poca['moto_non_misurato']}: potrebbero essere ferme. #001 con poca luce: {poca_uno}. Nessuna scena segmentata dal maestro e' di poca luce."))
    # unknown ricorrenti: cosa c'e' di comune
    cause = collections.Counter(e["nota"][:60] for e in unk)
    unk_sess = {e["sessione"] for e in unk}
    righe.append(dict(tipo="unknown", situazione="unknown", priorita=0, stato="non_applicabile", episodi=len(unk), sessioni=len(unk_sess),
                      secondi=round(sum(e["durata_s"] for e in unk), 1), per_causa=dict(cause.most_common(8)),
                      per_unita=dict(collections.Counter(e["unita"] for e in unk)),
                      nota="risposta onesta: non e' un buco da riempire con video ma da guardare con Daniele (candidati ai casi dubbi / situazioni nuove)",
                      esempi=[esempio(e) for e in sorted(unk, key=lambda e: (e["sessione"], e["t_ms"] or 0))[:: max(1, len(unk) // 6)][:6]]))
    # cose nuove registrate (segmenti non conosciuti)
    cn = [r for r in leggi_jsonl(CLASSI_NUOVE) if r.get("stato") == "da_confermare"]
    meta = dict(tipo="meta", situazioni_taxonomia=len(minimi["situazioni"]), proposte=len(minimi["proposte_da_confermare"]),
                episodi_totali=len(ep), sessioni_con_scena=len(info_sess), sessioni_con_sensori=sum(1 for s in info_sess if s["sensori"].startswith("si")),
                sessioni=info_sess, risposte_daniele_usate=len(risp), frenate_di_prova_escluse=len(prove), risposte_non_mappate=non_mappate,
                soglia_solido=SOLIDO, minimi="03_situations/minimi_situazioni.json (committati prima di contare: 50c6cf08)",
                cose_nuove_da_confermare=len(cn), cose_nuove_nomi=sorted({r.get("nome_proposto", "?") for r in cn})[:20],
                tabella_risposte_mappate=tabella,
                dati_fino_al=max([e["giorno"] for e in ep if e["giorno"]] or [""]),
                avvertenze=["asmile2 e' storico: non conta per i minimi", "scena senza sensori = conf 0.5, mai solida",
                            "distanza dalla scena e' grezza (posizione nel fotogramma, ~+-25%)", "la luce delle sessioni #001 viene dal maestro (luma) quando c'e'; logger02 dall'inventario",
                            "sessioni con orologio finto 30/10 18:00: giorno e ora sconosciuti (non contano nei giorni)"])
    if a.prova:
        sintesi(righe, meta)
        return
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "registro_situazioni.jsonl"), "w") as f:
        f.write(json.dumps(meta, ensure_ascii=False, sort_keys=True) + "\n")
        for r in righe:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    with open(os.path.join(OUT, "episodi_situazioni.jsonl"), "w") as f:
        for e in sorted(ep, key=lambda e: (e["situazione"], e["sessione"], e["t_ms"] or 0, e["t_video_s"] or 0)):
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    scrivi_video_da_fare(righe, meta)
    sintesi(righe, meta)


def sintesi(righe, meta):
    c = collections.Counter(r["stato"] for r in righe if r["tipo"] != "meta")
    print("STATO:", dict(c))
    for r in righe:
        if r["tipo"] in ("taxonomia", "proposta_da_confermare", "condizione"):
            print(f"  {r['stato']:9s} p{r['priorita']} {r['situazione']:28s} solidi={r.get('episodi_solidi')} cand={r.get('episodi_candidati', '-')} "
                  f"sess={r.get('sessioni')} giorni={len(r.get('giorni', []))} mancano={r.get('mancano')}")


def passaggi_mancanti(r):
    m = r["minimo"]
    return max(1, m.get("episodi", 0) - r.get("episodi_solidi", 0))


def scrivi_video_da_fare(righe, meta):
    todo = [r for r in righe if r["tipo"] in ("taxonomia", "proposta_da_confermare", "condizione") and r["stato"] in ("mancante", "scarsa")]
    todo.sort(key=lambda r: (r["priorita"], r["tipo"] == "proposta_da_confermare", -(1 - r["progresso"]), r["situazione"]))
    L = ["# VIDEO DA FARE — ordinati per quanto servono ad Asmile (sicurezza prima)", "",
         f"Ricostruito da `registro_situazioni.py` (dati fino al {meta['dati_fino_al']}). Per ogni voce: cosa manca ai MINIMI scritti prima di contare "
         "(`03_situations/minimi_situazioni.json`). Un episodio conta solo se solido (sensori+scena o parole tue). "
         "Le voci marcate PROPOSTA sono situazioni nuove che restano da confermare da te.", "",
         "Regole per tutti i video: la bici DEVE muoversi (sulla ferma non conta), niente frenate di prova, e luoghi diversi (non sempre lo stesso vicolo).",
         "Attenzione ai numeri 'solidi' di persone/ostacoli/stop: vengono dalla scena (posizione nel fotogramma, distanza grezza ~+-25%) letta con i sensori solo su "
         f"{meta['sessioni_con_sensori']} sessioni agganciate: sono un massimo, non una garanzia. Le sessioni senza sensori contano solo come candidate.", ""]
    n = 0
    for r in todo:
        n += 1
        nome = r["situazione"]
        if nome == "condizione_poca_luce":
            nm = r.get("sessioni_moto_non_misurato", 0)
            mov = "moto NON MISURATO" if nm >= r["sessioni"] or r["secondi_in_moto"] == 0 else f"{r['secondi_in_moto']} s in moto misurati ({nm} sessioni non misurate)"
            L += [f"## {n}. [sicurezza] POCA LUCE: giri al tramonto (circa 16:30-17:15) (stato: {r['stato']})",
                  f"- Oggi: {r['sessioni']} sessioni con video scuro (quasi tutte logger, forse ferme): {mov}. Servono {r['minimo']['sessioni']} sessioni "
                  f"con la bici in moto, {r['minimo']['giorni']} giorni, {r['minimo']['secondi_in_moto']} s in moto.",
                  "- Avviso: le OV9281 (mono) con poca luce sono al limite. Meglio il TRAMONTO (circa 16:30-17:15, ancora un po' di luce) che il buio pieno: "
                  "al buio pieno il video e' quasi nero e non insegna niente ad Asmile.",
                  "- Dove/quando: gli stessi posti dove hai gia' filmato di giorno, al calare della luce (16:30-17:15 a dicembre), non al buio pieno, "
                  "con persone, stop e ostacoli bassi nei passaggi: cosi' ogni situazione di sicurezza ha anche la sua versione con poca luce.", ""]
            continue
        m = r["minimo"]
        dove = DOVE.get(nome, r["criterio_minimo"])
        tag = "PROPOSTA da confermare" if r["tipo"] == "proposta_da_confermare" else {1: "sicurezza", 2: "sicurezza", 3: "guida", 4: "base"}.get(r["priorita"], "")
        L.append(f"## {n}. [{tag}] {nome.replace('_', ' ').upper()} (stato: {r['stato']})")
        L.append(f"- Oggi: {r['episodi_solidi']} episodi solidi in {r['sessioni']} sessioni e {len(r['giorni'])} giorni "
                 f"(+{r['episodi_candidati']} candidati non sicuri). Minimo: {m['episodi']} episodi, {m['sessioni']} sessioni, {m['giorni']} giorni.")
        L.append(f"- Dove: {dove}.")
        c = m.get("condizioni", {})
        quando, gap_c = [], 0
        for k, txt in (("luce_poca", "con poca luce (sera/alba)"), ("luce_giorno", "di giorno"), ("v_lenta", "a passo d'uomo (sotto 8 km/h)"),
                       ("v_veloce", "a velocita' normale (8-15 km/h)")):
            have = r["luce"].get("poca_luce" if k == "luce_poca" else "giorno", 0) if k.startswith("luce") else \
                r["velocita"]["lenta_sotto_8" if k == "v_lenta" else "veloce_da_8"]
            if c.get(k) and have < c[k]:
                quando.append(f"almeno {c[k] - have} {txt}"); gap_c += c[k] - have
        passaggi = max(m["episodi"] - r["episodi_solidi"], gap_c, 1)
        luoghi, gg = m["sessioni"] - r["sessioni"], m["giorni"] - len(r["giorni"])
        extra = []
        if luoghi > 0:
            extra.append(f"in almeno {luoghi} posti nuovi")
        if gg > 0:
            extra.append(f"su {gg} giorn{'o' if gg == 1 else 'i'} in piu'")
        L.append(f"- Quanti: circa {passaggi} passaggi" + (", " + ", ".join(extra) if extra else "") + (f"; fra questi {', '.join(quando)}" if quando else "") + ".")
        if r.get("rilevabile", "").startswith(("no", "parziale")):
            L.append(f"- Attenzione (riconoscimento): {r['rilevabile'].split(': ', 1)[-1]}. Anche se la situazione c'e' gia' nei video, oggi non la riconosciamo: "
                     "va guardata insieme.")
        L.append("")
    L += ["---", "## Situazioni gia' coperte (non serve girare)", ""]
    for r in righe:
        if r["tipo"] in ("taxonomia", "proposta_da_confermare") and r["stato"] == "coperta":
            L.append(f"- {r['situazione']}: {r['episodi_solidi']} episodi, {r['sessioni']} sessioni, {len(r['giorni'])} giorni")
    if not any(r["stato"] == "coperta" and r["tipo"] != "meta" for r in righe):
        L.append("- (nessuna: tutte sotto i minimi)")
    unk = next((r for r in righe if r["tipo"] == "unknown"), None)
    if unk:
        L += ["", "## Da guardare con te (unknown, non sono video da fare)", "",
              f"- {unk['episodi']} momenti in {unk['sessioni']} sessioni non hanno una situazione chiara. Cause principali: "
              + "; ".join(f"{k} ({v})" for k, v in list(unk['per_causa'].items())[:4]) + "."]
    cn = meta.get("cose_nuove_da_confermare")
    if cn:
        L.append(f"- {cn} 'cose nuove' (segmenti non conosciuti) aspettano il tuo nome nel registro classi_nuove.")
    with open(os.path.join(OUT, "VIDEO_DA_FARE.md"), "w") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
