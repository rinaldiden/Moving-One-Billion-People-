#!/usr/bin/env python3
"""fermate_a_zero.py — D068 (Daniele 21/12 ~22:05): «di tutto quello che hai visto in asmile fai elenco delle frenate che mi
portano a 0. e se ostacolo o segmento c'è dopo essermi fermato.»

Per OGNI giro di #001 con registro di bordo sul Mac (dal 14/12) trova le fermate (ruota < 0,1 m/s) arrivate con il freno di
Asmile tirato, e per ognuna dice: regola e motivo di Asmile, cosa l'ha fatta frenare (classe, distanza, zona), quanto il freno
e' rimasto tirato DOPO essere fermi (e chi lo teneva), se l'ostacolo/segmento c'e' ancora davanti dopo la fermata (registro di
bordo + segmentazione del maestro dove c'e'), e cosa ha fatto Daniele dopo (quando riparte).

Fonti (lettura sola, niente reti, niente Pi):
  velocita' SOLO dall'encoder ruota (training/virtuale/velocita_ruota.py), ferma = < 0,1 m/s;
  registro di bordo asmile-loggers/asmile-001/_asmile_bordo/asmile_*.jsonl;
  sensori _sensors/sensors/sensors_*.csv agganciati per t_ms + colonna wall (anche i nomi con data finta 20261030_1800xx);
  chi muove il servo: actuators_*.csv (note "freno_asmile" = Asmile, "master_switch" = interruttore);
  segmentazione del maestro asmile-loggers/_seg_auto/<sessione>/cn_left/*.npz (serve numpy: ~/.asmile_depth_venv);
  decisioni del maestro (solo stato_prova confermata = prova forte) e risposte di Daniele.

Uso:  ~/.asmile_depth_venv/bin/python training/virtuale/v1_2_12_guida/fermate_a_zero.py
      -> training/virtuale/v1_2_12_guida/fermate_a_zero.md + fermate_a_zero.json (niente immagini, niente GPS)
"""
import bisect, csv, datetime, glob, json, os, re, statistics, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline"))
from velocita_ruota import velocita_ruota  # noqa: E402
import tempi_video  # noqa: E402

try:
    import numpy as np
except ImportError:                      # senza numpy si salta solo la segmentazione del maestro (detto nel rapporto)
    np = None

LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
BORDO = os.path.join(LOGS, "_asmile_bordo")
SENS = os.path.join(LOGS, "_sensors", "sensors")
SEG = os.path.join(ASM, "asmile-loggers", "_seg_auto")
DEC_MAESTRO = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_maestro.jsonl")
DEC_DANIELE = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")
RISPOSTE = os.path.join(ASM, "training", "set_manovre", "risposte_daniele_session_20261221_100308.jsonl")
PAGINE = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261221_100308")
OUT_MD = os.path.join(QUI, "fermate_a_zero.md")
OUT_JSON = os.path.join(QUI, "fermate_a_zero.json")

DAL = "20261214"                  # giri con registro di bordo dal 14/12 (v1.2.3 in poi)
V_FERMA = 0.1                     # m/s: ruota ferma (D068)
V_MOTO = 0.5                      # m/s: prima della fermata la bici andava (almeno 1,8 km/h negli ultimi 6 s)
V_RIPARTE = 0.3                   # m/s: Daniele riparte
FERMA_MIN_S = 0.5                 # la ruota resta sotto 0,1 m/s almeno 0,5 s
TIRATO = 18.0                     # gradi servo: da qui la pinza comincia a toccare (contatto_min_deg 18, morde 21-24)
MORDE = 22.0                      # gradi: frenata vera di Asmile se nei 3 s prima della fermata il servo e' arrivato qui
CORR = 0.65                       # m: meta' del corridoio 1,30 (feedback_corridoio_130)
DOPO_S = (0.5, 3.0)               # finestra "dopo la fermata" per il registro di bordo (bici ferma, stereo ferma)
LIVELLI = ("frenata", "emergenza", "stretto")
AV = ("campione", "pronto", "frenata", "emergenza", "stretto")
# segmentazione del maestro: cose che fermano la bici (non vernice, non cielo); stuff index -> nome in summary/npz
STUFF_OST = {"marciapiede", "cordolo", "prato", "alberi", "edifici", "muri", "ringhiera", "animale", "veicolo", "persona",
             "palo_cartello", "bidone"}
COSE_NO = {"road marking", "stop line", "arrow road marking", "pothole", "traffic sign", "traffic light", "shop sign",
           "street lamp", "bird"}


# ----------------------------------------------------------------------------------------------------------- lettura
def righe(path):
    with open(path, errors="ignore") as fh:
        for l in fh:
            try:
                yield json.loads(l)
            except ValueError:
                continue


def leggi_bordo(path):
    """registro di bordo -> dict con le serie che servono (t_ms dell'orologio del Pi, uguale a sensori e fotogrammi)."""
    g = dict(file=os.path.basename(path), sess=None, off=None, t0=None, t1=None, ver=None, freno=[], v1=[], av=[], ev=[])
    for r in righe(path):
        t = r.get("t_ms", r.get("t_ms_reg"))
        c = r.get("cosa")
        if g["off"] is None and "t_wall" in r and "t_ms_reg" in r:
            g["off"] = r["t_wall"] - r["t_ms_reg"] / 1000.0
        if t is not None:
            g["t0"] = t if g["t0"] is None else min(g["t0"], t)
            g["t1"] = t if g["t1"] is None else max(g["t1"], t)
        if c == "sessione":
            g["sess"] = r.get("sessione")
        elif c == "asmile_velocita_avvio":
            g["ver"] = r.get("versione")
        elif c == "asmile_comando_freno":
            g["freno"].append((t, r.get("livello"), r.get("regola"), r.get("motivo"), r.get("v_obiettivo"), r.get("a_voluta")))
        elif c == "asmile_v1":
            g["v1"].append((t, r.get("azione"), r.get("regola"), r.get("motivo"), r.get("ferma"), r.get("oggetti") or []))
        elif c in AV:
            g["av"].append((t, c, r.get("d"), r.get("motivo"), r.get("oggetti") or []))
        elif c in ("emergenza_suono", "errore"):
            g["ev"].append((t, c, r.get("motivo")))
    for k in ("freno", "v1", "av"):
        g[k].sort(key=lambda x: x[0])
    return g


def _testa_coda(f):
    with open(f, "rb") as fh:
        head = fh.readline().decode().strip().split(","); first = fh.readline().decode().strip().split(",")
        fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 4000))
        last = fh.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
    it, iw = head.index("t_ms"), head.index("wall")
    return int(first[it]), int(last[it]), datetime.datetime.fromisoformat(last[iw]).timestamp() - int(last[it]) / 1000.0


_INDICE = None


def indice_sensori():
    global _INDICE
    if _INDICE is None:
        _INDICE = []
        for f in sorted(glob.glob(os.path.join(SENS, "sensors_*.csv"))):
            try:
                _INDICE.append((f,) + _testa_coda(f))
            except (OSError, ValueError, IndexError):
                continue
    return _INDICE


def leggi_sensori(off, t0, t1):
    """righe del sensor_hub dello stesso avvio (scarto wall - t_ms entro 2 s) che coprono [t0, t1]; + chi muove il freno."""
    t, cum, deg = [], [], []
    att = []                                  # (t_ms, valore, chi) dal log delle uscite
    usati = []
    for f, a0, a1, o in indice_sensori():
        if abs(o - off) > 2.0 or a1 < t0 or a0 > t1:
            continue
        usati.append(os.path.basename(f))
        for r in csv.DictReader(open(f, errors="ignore")):
            try:
                tm = int(r["t_ms"])
            except (ValueError, TypeError, KeyError):
                continue
            if tm < t0 or tm > t1:
                continue
            c = (r.get("enc_wheel_cum") or "").strip()
            b = (r.get("brake_out_deg") or "").strip()
            t.append(tm); cum.append(int(float(c)) if c else None); deg.append(float(b) if b else None)
        fa = f.replace("sensors_", "actuators_")
        if os.path.exists(fa):
            for r in csv.DictReader(open(fa, errors="ignore")):
                if r.get("device") != "brake":
                    continue
                try:
                    tm = int(r["t_ms"]); val = float(r["value"])
                except (ValueError, TypeError, KeyError):
                    continue
                if t0 <= tm <= t1:
                    note = r.get("note") or ""
                    att.append((tm, val, "master" if note.startswith("master_switch") else "asmile", note))
    o = sorted(range(len(t)), key=lambda i: t[i])
    t = [t[i] for i in o]; cum = [cum[i] for i in o]; deg = [deg[i] for i in o]
    # cum mancanti: si tiene l'ultimo (l'encoder ruota scrive a 50 Hz, i buchi sono di una riga)
    last = None
    for i, c in enumerate(cum):
        if c is None:
            cum[i] = last
        else:
            last = c
    v = velocita_ruota(t, cum)
    att.sort()
    return dict(t=t, v=v, deg=deg, cum=cum, att=att, file=usati)


# ----------------------------------------------------------------------------------------------------------- video
_CARTELLE = None


def cartelle_video():
    """sessioni video sul Mac: (cartella, scarto wall-t_ms, primo t_ms, ultimo t_ms) per agganciare anche i nomi finti."""
    global _CARTELLE
    if _CARTELLE is None:
        _CARTELLE = []
        for sd in sorted(glob.glob(os.path.join(LOGS, "session_*"))):
            fr = os.path.join(sd, "frames_left.csv")
            md = os.path.join(sd, "metadata.json")
            if not (os.path.isdir(sd) and os.path.exists(fr)):
                continue
            try:
                off = json.load(open(md))["clock_map_start"]["wall_minus_boottime_s"] if os.path.exists(md) else None
                tt = tempi_video.tempi(fr)
            except (OSError, ValueError, KeyError, IndexError):
                continue
            if tt:
                _CARTELLE.append((os.path.basename(sd), off, tt))
    return _CARTELLE


def sessione_video(g):
    for nome, off, tt in cartelle_video():
        if nome == g["sess"]:
            return nome, tt
    for nome, off, tt in cartelle_video():   # ripiego: stesso avvio e stessi t_ms (nomi con ora finta)
        if off is not None and abs(off - g["off"]) < 2.0 and tt[0] <= g["t1"] and tt[-1] >= g["t0"]:
            return nome, tt
    return None, None


# ----------------------------------------------------------------------------------------------------------- maestro
_NPZ = {}


def npz_sessione(sess):
    if sess not in _NPZ:
        L = []
        for f in sorted(glob.glob(os.path.join(SEG, sess, "cn_left", "*.npz"))):
            m = re.search(r"f(\d+)\.npz$", f)
            if m:
                L.append((int(m.group(1)), f))
        _NPZ[sess] = L
    return _NPZ[sess]


def maestro_davanti(sess, tt, t_ms, max_dt=1500):
    """segmentazione del maestro nel fotogramma piu' vicino a t_ms (entro max_dt): quota di 'cose che fermano' nella zona
    davanti alla bici (striscia centrale bassa dell'immagine sinistra) e le classi principali. None se non c'e'."""
    if np is None or not tt:
        return None
    L = npz_sessione(sess)
    if not L:
        return None
    k = bisect.bisect_left(tt, t_ms)
    k = min(max(k, 0), len(tt) - 1)
    j = min(range(len(L)), key=lambda i: abs(L[i][0] - k))
    fr, f = L[j]
    if fr >= len(tt) or abs(tt[fr] - t_ms) > max_dt:
        return None
    z = np.load(f, allow_pickle=True)
    lab = z["lab"]
    cc = z["cose_cls"] if "cose_cls" in z.files else np.zeros_like(lab)   # npz vecchi: solo lo sfondo
    stuff = json.loads(str(z["stuff"])); cose = json.loads(str(z["things"])) if "things" in z.files else []
    H, W = lab.shape
    y0, y1, x0, x1 = int(0.62 * H), int(0.95 * H), int(0.38 * W), int(0.62 * W)   # zona davanti vicina (in basso al centro)
    zl, zc = lab[y0:y1, x0:x1], cc[y0:y1, x0:x1]
    n = zl.size
    ost = np.zeros(zl.shape, bool)
    for i, s in enumerate(stuff):
        if s in STUFF_OST:
            ost |= zl == i
    conta = {}
    for i, s in enumerate(stuff):
        p = float((zl == i).mean())
        if p > 0.03:
            conta[s] = round(p, 2)
    for i, s in enumerate(cose):
        m = zc == (i + 1)
        if m.any() and s not in COSE_NO:
            ost |= m
            p = float(m.mean())
            if p > 0.02:
                conta[s] = round(p, 2)
    return dict(frame=int(fr), dt_ms=int(tt[fr] - t_ms), ost=round(float(ost.sum()) / n, 2),
                classi=dict(sorted(conta.items(), key=lambda kv: -kv[1])[:4]),
                jpg=os.path.relpath(f.replace(".npz", ".jpg"), ASM))


# ----------------------------------------------------------------------------------------------------------- decisioni
def decisioni():
    """decisioni del maestro (ultima riga per caso, SOLO confermate) e risposte di Daniele con il loro intervallo di video."""
    maestro = {}
    if os.path.exists(DEC_MAESTRO):
        for d in righe(DEC_MAESTRO):
            maestro[d.get("caso_id")] = d
    conf = [d for d in maestro.values() if d.get("stato_prova") == "confermata"]
    # risposte di Daniele: id -> (sessione, da, a) dalle pagine dei dubbi
    mappa = {}
    try:
        sys.argv, argv = [sys.argv[0], os.devnull], sys.argv
        sys.path.insert(0, QUI)
        import dubbi_v1212, dubbi_altri   # noqa: E402
        for d in dubbi_v1212.DUBBI + dubbi_altri.DUBBI:
            mappa[d["id"]] = (d["sess"], d["da"], d["a"])
        sys.argv = argv
    except Exception:                          # pagine non importabili: si va avanti con quelle html
        pass
    giro = {"10:03": "session_20261221_100308", "11:34": "session_20261221_113424", "16:55": "session_20261221_165542",
            "17:01": "session_20261221_170120"}
    for nome in ("muri.html",):
        p = os.path.join(PAGINE, nome)
        if os.path.exists(p):
            for m in re.finditer(r'data-id="(\d+)"><h2>Giro (\d\d:\d\d), (\d+) s.*?video da (\d+) a (\d+) s', open(p).read()):
                mappa[int(m.group(1))] = (giro.get(m.group(2)), int(m.group(4)), int(m.group(5)))
    risp = {}
    if os.path.exists(RISPOSTE):
        for d in righe(RISPOSTE):
            i = d.get("frenata")
            prima = risp.get(i, {})
            risp[i] = dict(motivo=d.get("motivo") or prima.get("motivo"), nota=(d.get("nota") or prima.get("nota") or "").strip())
    dan = []
    for i, r in risp.items():
        if i in mappa and mappa[i][0]:
            dan.append(dict(id=i, sess=mappa[i][0], da=mappa[i][1], a=mappa[i][2], **r))
    return conf, dan


# ----------------------------------------------------------------------------------------------------------- analisi
def a_t(serie, t):
    """ultimo elemento di serie (ordinata per t) con t_ms <= t."""
    k = bisect.bisect_right([x[0] for x in serie], t) - 1
    return serie[k] if k >= 0 else None


def zona(o):
    if "zona" in o:
        return o["zona"]
    x0, x1 = o.get("xr0"), o.get("xr1")
    if x0 is None or x1 is None:
        return "?"
    return "dentro" if (x1 >= -CORR and x0 <= CORR) else "lato"


def causa(g, t_stop):
    """richiesta di freno attiva negli ultimi 4 s prima della fermata (ultima con livello) + oggetto che l'ha causata."""
    rich = [r for r in g["freno"] if t_stop - 4000 <= r[0] <= t_stop + 200 and r[1] in LIVELLI]
    if not rich:
        return None
    r = rich[-1]
    # oggetto: la regola v1 (oggetti tenuti) nello stesso istante, quello dentro il corridoio piu' vicino; poi il livello avoid
    v1 = a_t(g["v1"], r[0])
    ogg = None
    if v1:
        cand = [o for o in v1[5] if o.get("tenuto") and zona(o) == "dentro"] or [o for o in v1[5] if o.get("tenuto")]
        if cand:
            ogg = min(cand, key=lambda o: o.get("d") or 99)
    if ogg is None:
        av = a_t(g["av"], r[0])
        if av and av[4]:
            cand = [o for o in av[4] if zona(o) == "dentro"]
            if cand:
                ogg = min(cand, key=lambda o: abs((o.get("d") or 99) - (av[2] or 0)))
    regole = sorted({x[2] for x in rich if x[2]})
    return dict(t=r[0], livello=r[1], regola=r[2], motivo=r[3], regole=regole, v_obiettivo=r[4], a_voluta=r[5],
                azione=v1[1] if v1 else None,
                ogg=None if ogg is None else dict(classe=ogg.get("classe"), d=ogg.get("d"), zona=zona(ogg),
                                                  x=[ogg.get("xr0"), ogg.get("xr1")]))


def dopo(g, t_stop, ogg, fino):
    """registro di bordo DOPO la fermata (bici ferma): l'oggetto c'e' ancora dentro il corridoio? stessa classe (o qualunque
    cosa dentro) entro la distanza della fermata + 1,5 m, nei campioni fra 0,5 e 3 s (o fino alla ripartenza)."""
    a, b = t_stop + DOPO_S[0] * 1000, min(t_stop + DOPO_S[1] * 1000, fino)
    if b - a < 300:
        b = a + 300
    camp = [r for r in g["av"] if a <= r[0] <= b]
    camp1 = [r for r in g["v1"] if a <= r[0] <= b]
    if not camp and not camp1:
        return dict(n=0, stesso=None, qualcosa=None, d=None)
    dmax = (ogg["d"] if ogg and ogg.get("d") else 3.0) + 1.5
    cls = ogg["classe"] if ogg else None
    stesso = qual = 0
    ds = []
    for r in camp:
        den = [o for o in r[4] if zona(o) == "dentro" and (o.get("d") or 99) <= dmax]
        if den:
            qual += 1
        s = [o for o in den if o.get("classe") == cls]
        if s:
            stesso += 1
            ds.append(min(o["d"] for o in s))
    n = len(camp)
    # anche gli oggetti della regola v1 (classi del bordo: muri, persona...) — la classe della causa viene da li'
    st1 = sum(1 for r in camp1 if any(o.get("classe") == cls and zona(o) == "dentro" and (o.get("d") or 99) <= dmax for o in r[5]))
    q1 = sum(1 for r in camp1 if any(zona(o) == "dentro" and (o.get("d") or 99) <= dmax for o in r[5]))
    n1 = len(camp1)
    fr = lambda x, m: None if m == 0 else round(x / m, 2)   # noqa: E731
    return dict(n=n + n1, stesso=max(fr(stesso, n) or 0, fr(st1, n1) or 0), qualcosa=max(fr(qual, n) or 0, fr(q1, n1) or 0),
                d=round(statistics.median(ds), 2) if ds else None)


def fermate_giro(g, s):
    t, v, deg = s["t"], s["v"], s["deg"]
    out = []
    i, N = 0, len(t)
    ultimo_fine = -10 ** 12
    while i < N:
        if v[i] is None or v[i] >= V_FERMA or t[i] <= ultimo_fine:
            i += 1
            continue
        # prima: in moto negli ultimi 6 s?
        k0 = bisect.bisect_left(t, t[i] - 6000)
        vmax = max((x for x in v[k0:i] if x is not None), default=0)
        if vmax < V_MOTO:
            i += 1
            continue
        # resta ferma almeno FERMA_MIN_S?
        j = i
        while j < N and (v[j] is None or v[j] < V_RIPARTE):
            j += 1
        fine = t[j] if j < N else t[-1]
        ferma_fino = i
        while ferma_fino < N and (v[ferma_fino] is None or v[ferma_fino] < V_FERMA):
            ferma_fino += 1
        if t[min(ferma_fino, N - 1)] - t[i] < FERMA_MIN_S * 1000:
            i = ferma_fino + 1
            continue
        t_stop = t[i]
        ultimo_fine = fine
        # freno nei 3 s prima: servo e chi lo muove
        k3 = bisect.bisect_left(t, t_stop - 3000)
        dmax_prima = max((x for x in deg[k3:i + 1] if x is not None), default=0)
        chi_prima = [a for a in s["att"] if t_stop - 3000 <= a[0] <= t_stop]
        master_prima = any(a[2] == "master" for a in chi_prima)
        c = causa(g, t_stop)
        # v al momento in cui Asmile ha cominciato a chiedere (velocita' di partenza della frenata)
        v_in = None
        if c:
            prima = [r for r in g["freno"] if c["t"] - 6000 <= r[0] <= t_stop and r[1] in LIVELLI]
            t_in = prima[0][0] if prima else c["t"]
            # inizio della richiesta continua
            for r in reversed([r for r in g["freno"] if r[0] <= t_stop and r[0] >= t_stop - 8000]):
                if r[1] in LIVELLI:
                    t_in = r[0]
                else:
                    if r[0] < t_stop - 300:
                        break
            ki = bisect.bisect_left(t, t_in)
            v_in = v[ki] if ki < N else None
            c["t_inizio"] = t_in
        asmile_frena = dmax_prima >= MORDE and c is not None and not master_prima
        # dopo la fermata: quanto resta tirato il freno (servo >= TIRATO), fino alla ripartenza o al rilascio
        deg_stop = deg[i]
        k = i
        while k < N and (deg[k] or 0) >= TIRATO and t[k] <= fine:
            k += 1
        tenuto_s = (t[k] - t_stop) / 1000.0 if (deg_stop or 0) >= TIRATO else 0.0
        rilasciato_prima_di_ripartire = (deg[k] or 0) < TIRATO if k < N else None
        k_fine = bisect.bisect_left(t, fine)
        deg_alla_ripartenza = deg[min(k_fine, N - 1)]
        # chi teneva: richiesta di Asmile durante la tenuta, master, regola v1
        t_ten_a, t_ten_b = t_stop, t_stop + max(tenuto_s, 0.2) * 1000
        rich_ten = [r for r in g["freno"] if t_ten_a <= r[0] <= t_ten_b]
        liv_ten = sorted({str(r[1]) for r in rich_ten})
        mot_ten = sorted({r[3] for r in rich_ten if r[1] in LIVELLI})[:2]
        master_ten = [a for a in s["att"] if t_stop - 500 <= a[0] <= t_ten_b + 500 and a[2] == "master"]
        v1_ten = [r for r in g["v1"] if t_ten_a <= r[0] <= t_ten_b]
        z0 = sum(1 for r in v1_ten if r[2] == "Z0" or r[4])
        # rilascio: come scende il servo (gradi/s) dalla fine della tenuta
        rampa = None
        if k < N and tenuto_s > 0:
            kk = k
            while kk < N and (deg[kk] or 0) > 2 and t[kk] - t[k] < 5000:
                kk += 1
            if kk < N and t[kk] > t[k - 1]:
                rampa = round(((deg[k - 1] or 0) - (deg[kk] or 0)) / ((t[kk] - t[k - 1]) / 1000.0), 1)
        aspetta = (fine - t_stop) / 1000.0
        # oggi (v1.2.11): fin quando Asmile chiede ancora freno dopo la fermata, e quando il servo comincia a scendere
        # ultima richiesta con livello entro 3 s dalla fermata (il registro alterna righe "libero" e "frenata" durante la tenuta)
        fino = max([r[0] for r in g["freno"] if t_stop <= r[0] <= min(t_stop + 3000, fine) and r[1] in LIVELLI], default=t_stop)
        kp0 = bisect.bisect_left(t, t_stop - 1500); kp1 = bisect.bisect_left(t, t_stop + 3000)
        picco = max(range(kp0, max(kp0 + 1, kp1)), key=lambda x: deg[x] or 0) if kp1 > kp0 else i
        scende = next((t[x] for x in range(picco, kp1) if (deg[x] or 0) < (deg[picco] or 0) - 3), None)
        # dopo la ripartenza: Asmile frena di nuovo entro 5 s (servo >= MORDE con una sua richiesta)? ci si riferma?
        rif = None
        if j < N:
            kr0, kr1 = j, bisect.bisect_left(t, fine + 5000)
            dr = max((x for x in deg[kr0:kr1] if x is not None), default=0)
            rr = [r for r in g["freno"] if fine <= r[0] <= fine + 5000 and r[1] in LIVELLI]
            if dr >= MORDE and rr:
                kq = bisect.bisect_left(t, rr[0][0])
                strada = None
                if kq < N and s["cum"][kq] is not None and s["cum"][i] is not None:
                    from velocita_ruota import M_PER_COUNT
                    strada = round(abs(s["cum"][kq] - s["cum"][i]) * M_PER_COUNT, 2)
                rif = dict(dopo_s=round((rr[0][0] - fine) / 1000.0, 1), servo=round(dr, 1), regola=rr[0][2], motivo=rr[0][3],
                           metri_dalla_fermata=strada, v=None if kq >= N or v[kq] is None else round(v[kq], 2))
        dp = dopo(g, t_stop, c["ogg"] if c else None, fine)
        out.append(dict(t_stop=t_stop, fine=fine, aspetta_s=round(aspetta, 1), vmax_prima=round(vmax, 2),
                        v_inizio=None if v_in is None else round(v_in, 2), deg_max_prima=round(dmax_prima, 1),
                        deg_stop=None if deg_stop is None else round(deg_stop, 1), master_prima=master_prima,
                        asmile_frena=asmile_frena, causa=c, tenuto_s=round(tenuto_s, 1),
                        rilasciato_prima_di_ripartire=rilasciato_prima_di_ripartire,
                        deg_alla_ripartenza=None if deg_alla_ripartenza is None else round(deg_alla_ripartenza, 1),
                        tenuta_livelli=liv_ten, tenuta_motivi=mot_ten, master_in_tenuta=bool(master_ten),
                        master_note=sorted({a[3][:60] for a in master_ten})[:2],
                        v1_ferma_campioni=f"{z0}/{len(v1_ten)}", rampa_rilascio_deg_s=rampa, dopo=dp,
                        ripartito=j < N, rifrena=rif, richiesta_dopo_s=round((fino - t_stop) / 1000.0, 2),
                        servo_scende_s=None if scende is None else round((scende - t_stop) / 1000.0, 2),
                        servo_picco=round(deg[picco] or 0, 1)))
        i = j + 1
    return out


def verdetto(f):
    """ancora davanti / si allontana / non c'era / niente da fermarsi — dal registro di bordo, confermato dal maestro."""
    d, m = f["dopo"], f.get("maestro_dopo")
    ogg = f["causa"]["ogg"] if f["causa"] else None
    cosa = f["causa"]["motivo"] or "" if f["causa"] else ""
    if ogg is None and not re.search(r"\d", cosa):
        base = "niente_da_fermarsi"
    elif (d["stesso"] or 0) >= 0.5:
        base = "ancora_davanti"
        if d["d"] and ogg and ogg.get("d") and d["d"] - ogg["d"] > 1.0:
            base = "si_allontana"
    elif (d["qualcosa"] or 0) >= 0.5:
        base = "ancora_davanti"           # la classe cambia (muri/ostacolo/sfondo) ma dentro il corridoio c'e' qualcosa
    elif d["n"] == 0:
        base = "senza_dati"
    else:
        base = "non_piu_visto"
    # il maestro: se la zona davanti e' libera prima e dopo, e il bordo non lo vede piu', l'ostacolo non c'era
    if m is not None:
        f["maestro_dice"] = "occupato" if m["ost"] >= 0.25 else ("libero" if m["ost"] < 0.08 else "in parte")
        if base == "non_piu_visto":
            pm = f.get("maestro_prima")
            if m["ost"] < 0.08 and (pm is None or pm["ost"] < 0.08):
                base = "non_c_era"
    return base


def giri():
    fs = sorted(f for f in glob.glob(os.path.join(BORDO, "asmile_2026*.jsonl"))
                if os.path.basename(f)[7:15] >= DAL)
    return fs


def main():
    conf, dan = decisioni()
    tutte, giri_info = [], []
    for path in giri():
        g = leggi_bordo(path)
        if g["off"] is None or g["t0"] is None:
            continue
        s = leggi_sensori(g["off"], g["t0"] - 2000, g["t1"] + 120000)
        sess_v, tt = sessione_video(g)
        ora0 = datetime.datetime.fromtimestamp(g["off"] + g["t0"] / 1000.0)
        info = dict(file=g["file"], sess=g["sess"], video=sess_v, ver=g["ver"], ora=ora0.strftime("%d/%m %H:%M"),
                    min=round((g["t1"] - g["t0"]) / 60000.0, 1), sensori=s["file"], righe_sensori=len(s["t"]),
                    seg=bool(sess_v and npz_sessione(sess_v)))
        giri_info.append(info)
        if not s["t"]:
            continue
        for f in fermate_giro(g, s):
            f["giro"] = info["ora"]; f["file"] = g["file"]; f["sess"] = sess_v or g["sess"]
            f["ora"] = datetime.datetime.fromtimestamp(g["off"] + f["t_stop"] / 1000.0).strftime("%H:%M:%S")
            f["s_video"] = round((f["t_stop"] - tt[0]) / 1000.0, 1) if tt else None
            if sess_v and tt:
                f["maestro_prima"] = maestro_davanti(sess_v, tt, f["t_stop"] - 1500)
                f["maestro_dopo"] = maestro_davanti(sess_v, tt, f["t_stop"] + 2000)
                f["maestro_dopo_5s"] = maestro_davanti(sess_v, tt, f["t_stop"] + 5000) if f["aspetta_s"] > 5 else None
            f["verdetto"] = verdetto(f)
            # decisioni del maestro (confermate) e risposte di Daniele che toccano questo momento (+-6 s)
            sv = f["s_video"]
            if sv is not None:
                f["maestro_confermate"] = [dict(caso=d.get("caso_id"), decisione=d.get("decisione"), motivo=d.get("motivo"))
                                           for d in conf if d.get("sessione") == f["sess"] and d.get("t_video_s")
                                           and (d["t_video_s"][0] if isinstance(d["t_video_s"], list) else d["t_video_s"]) - 6 <= sv
                                           <= (d["t_video_s"][-1] if isinstance(d["t_video_s"], list) else d["t_video_s"]) + 6]
                f["daniele"] = [dict(id=d["id"], motivo=d["motivo"], nota=d["nota"][:160]) for d in dan
                                if d["sess"] == f["sess"] and d["da"] - 2 <= sv <= d["a"] + 4]
            tutte.append(f)
    for a, b in zip(tutte, tutte[1:]):          # catena: la fermata dopo arriva entro 8 s dalla ripartenza, stesso giro
        b["catena"] = a["file"] == b["file"] and a["asmile_frena"] and b["asmile_frena"] and (b["t_stop"] - a["fine"]) < 8000
    json.dump(dict(creato=datetime.datetime.now().isoformat(timespec="seconds"), giri=giri_info, fermate=tutte),
              open(OUT_JSON, "w"), indent=1, ensure_ascii=False, default=str)
    scrivi_md(giri_info, tutte)
    print("fermate:", len(tutte), "di Asmile:", sum(1 for f in tutte if f["asmile_frena"]), "->", OUT_MD)


# ----------------------------------------------------------------------------------------------------------- rapporto
VERD = {"ancora_davanti": "ancora davanti", "si_allontana": "si allontana", "non_piu_visto": "non piu' davanti",
        "non_c_era": "non c'era", "niente_da_fermarsi": "niente da fermarsi", "senza_dati": "senza dati"}


def _n(x, fmt="{:.1f}"):
    return "-" if x is None else fmt.format(x)


def _q(x, p):
    x = sorted(x)
    return x[min(len(x) - 1, int(p / 100.0 * len(x)))] if x else None


def scrivi_md(giri_info, tutte):
    A = [f for f in tutte if f["asmile_frena"]]
    altre = [f for f in tutte if not f["asmile_frena"]]
    cnt = {}
    for f in A:
        cnt[f["verdetto"]] = cnt.get(f["verdetto"], 0) + 1
    R = [f for f in A if f["rifrena"]]
    cat = sum(1 for f in A if f.get("catena"))
    ten = [f["tenuto_s"] for f in A]
    asp = [f["aspetta_s"] for f in A if f["ripartito"]]
    rich_tutte = [f["richiesta_dopo_s"] for f in A]
    rich = [x for x in rich_tutte if x > 0] or [0.0]
    sc = [f["servo_scende_s"] for f in A if f["servo_scende_s"] is not None]
    pic = [f["servo_picco"] for f in A]
    rampe = [f["rampa_rilascio_deg_s"] for f in A if f["rampa_rilascio_deg_s"] and 0 < f["rampa_rilascio_deg_s"] < 200]
    non_ril = [f for f in A if f["ripartito"] and not f["rilasciato_prima_di_ripartire"]]
    lunghi = sorted(A, key=lambda f: -f["tenuto_s"])[:3]
    rm = [f["rifrena"]["metri_dalla_fermata"] for f in R if f["rifrena"]["metri_dalla_fermata"] is not None]
    rv = [f["rifrena"]["v"] for f in R if f["rifrena"]["v"] is not None]
    rs = [f["rifrena"]["dopo_s"] for f in R]
    R_ancora = sum(1 for f in R if f["verdetto"] in ("ancora_davanti", "si_allontana"))
    master = sum(1 for f in A if f["master_in_tenuta"])
    L = []
    L.append("# Fermate a zero con il freno di Asmile (D068)\n")
    L.append("Generato da `fermate_a_zero.py` (si rigenera, non scriverlo a mano). Velocita' solo dall'encoder ruota, ferma = "
             "sotto 0,1 m/s per almeno 0,5 s dopo una corsa sopra 1,8 km/h. Una fermata e' \"di Asmile\" se nei 3 s prima il "
             f"servo del freno, mosso da Asmile (log delle uscite: freno_asmile, non master_switch), e' arrivato ad almeno {MORDE:.0f} "
             "gradi (la pinza morde da 21-24) con una richiesta di frenata di Asmile attiva. Daniele puo' aver frenato anche "
             "lui a mano: dai sensori non si separa.\n")
    L.append("## Riassunto\n")
    L.append(f"- Giri guardati: {len(giri_info)} (14/12 - 21/12). Fermate a ruota ferma dopo una corsa: {len(tutte)}; "
             f"**con il freno di Asmile: {len(A)}** (le altre {len(altre)} senza il freno di Asmile sono solo nel .json).")
    L.append(f"- Dopo la fermata l'ostacolo o il segmento e' **ancora davanti: {cnt.get('ancora_davanti', 0)}**; si allontana: "
             f"{cnt.get('si_allontana', 0)}; **non piu' davanti** (si e' spostato, era il muro della curva, o il bordo non lo "
             f"vede piu'): {cnt.get('non_piu_visto', 0) + cnt.get('non_c_era', 0)}; **niente da fermarsi** (nessun oggetto "
             f"dietro la regola): {cnt.get('niente_da_fermarsi', 0)}" + (f"; senza dati: {cnt['senza_dati']}" if cnt.get("senza_dati") else "") + ".")
    L.append(f"- Freno tirato (servo >= 18 gradi) DOPO essere fermi: mediana {statistics.median(ten):.1f} s, 90% entro "
             f"{_q(ten, 90):.1f} s, massimo {max(ten):.1f} s. Rilasciato prima che Daniele ripartisse in "
             f"{len(A) - len(non_ril)} su {len(A)}.")
    L.append(f"- Daniele riparte (ruota sopra 0,3 m/s) dopo: 10% entro {_q(asp, 10):.1f} s, mediana {statistics.median(asp):.1f} s, "
             f"90% entro {_q(asp, 90):.1f} s.")
    L.append(f"- **Appena riparte, Asmile frena di nuovo** (servo >= {MORDE:.0f} con una sua richiesta, entro 5 s): **{len(R)} su "
             f"{len(A)}**, mediana {statistics.median(rs):.1f} s dopo la ripartenza, dopo {statistics.median(rm):.2f} m di strada "
             f"(mediana; 25% entro {_q(rm, 25):.2f} m) a {statistics.median(rv) * 3.6:.1f} km/h. In {R_ancora} di queste "
             f"l'ostacolo della fermata era ancora davanti. {cat} fermate sono di nuovo una fermata entro 8 s (frena-riparti-frena).")
    L.append("")
    L.append("## Il freno da fermi oggi (v1.2.11, misurato)\n")
    L.append(f"- Chi tiene: nessuna regola tiene apposta la bici ferma. Il servo comincia a scendere {abs(statistics.median(sc)):.2f} s "
             f"PRIMA che la ruota sia ferma (mediana; servo al picco {statistics.median(pic):.0f} gradi): l'esecutore della frenata "
             f"molla quando la velocita' arriva all'obiettivo. La richiesta di Asmile (registro: asmile_comando_freno) resta "
             f"\"frenata\" anche dopo la fermata in {len([x for x in rich_tutte if x > 0])} su {len(A)} (fino a "
             f"{statistics.median(rich):.1f} s, mediana di quelle; righe alterne con \"libero\": tenuta R2), "
             "il servo pero' e' gia' in discesa.")
    L.append(f"- Rampa di rilascio misurata: mediana {statistics.median(rampe):.0f} gradi/s (dal valore a cui si ferma a 0): "
             "e' il rilascio rapido, non la rampa fine.")
    L.append(f"- Freno tenuto piu' a lungo: " + "; ".join(
        f"{f['giro']} {_n(f['s_video'])} s {f['tenuto_s']:.1f} s ({(f['causa'] or {}).get('regola')}: {'; '.join(f['tenuta_motivi'])[:90]})"
        for f in lunghi) + ".")
    L.append(f"- Non rilasciato quando Daniele riparte: {len(non_ril)} (" + "; ".join(
        f"{f['giro']} {_n(f['s_video'])} s, servo {_n(f['deg_alla_ripartenza'], '{:.0f}')} gradi" for f in non_ril) + ").")
    L.append(f"- Interruttore OFF (stazionamento 50 gradi del master) durante una tenuta: {master} volte. Non e' il freno di Asmile e "
             "non si tocca.")
    L.append("")
    L.append("## Proposta per la v1.2.12 (solo scritta: guida_v1212.py la sta cambiando un altro agente)\n")
    L.append("Regola RF (D068) \"fermi = rilascio\", nell'esecutore del freno di Asmile, dopo la scelta della regola (vale per "
             "TUTTE le regole, anche se l'ostacolo e' ancora davanti):")
    L.append(f"1. **Quando**: ruota ferma (< 0,1 m/s dall'encoder ruota) da **0,3 s** dopo una frenata di Asmile -> si rilascia, "
             f"qualunque cosa chieda la regola (oggi in {len([x for x in rich_tutte if x > 0])} fermate su {len(A)} la richiesta resta "
             f"\"frenata\" dopo la fermata, fino a {statistics.median(rich):.1f} s, e con \"troppo vicino\" il servo e' rimasto su fino a {max(ten):.1f} s).")
    L.append(f"2. **Come**: rampa dolce **30 gradi/s fino a 15 gradi** (sotto il contatto: la pinza non frena piu'), poi "
             f"**10 gradi/s fino a 0** e pin libero. Dal picco tipico ({statistics.median(pic):.0f} gradi) la pinza e' libera "
             f"in ~{(statistics.median(pic) - 15) / 30 + 0.3:.1f} s dalla fermata, prima della ripartenza tipica di Daniele "
             f"(mediana {statistics.median(asp):.1f} s). Se la ruota riparte prima della fine della rampa (il 10% piu' svelto "
             f"riparte entro {_q(asp, 10):.1f} s) e non c'e' un motivo nuovo, si finisce il rilascio subito (rapido, come oggi "
             f"~{statistics.median(rampe):.0f} gradi/s): mai una ripartenza contro la pinza.")
    L.append("3. **Da fermi non si frena di nuovo** finche' la ruota non riparte (> 0,1 m/s): niente freno su una bici ferma per "
             "un ostacolo che c'e' gia' (Z0 lo dice gia' per le regole, RF lo garantisce anche per la tenuta).")
    L.append(f"4. **Se riparte verso l'ostacolo ancora presente**: valgono di nuovo le regole normali, si puo' frenare di nuovo "
             f"(D068; D067: \"bici quasi ferma in manovra: li' andava frenato\"). Per non fare frena-riparti-frena "
             f"({cat} catene, {len(R)} rifrenate in {statistics.median(rs):.1f} s): lo STESSO oggetto della fermata (stessa classe, "
             "fermo, entro +-0,7 m dalla distanza della fermata) fa frenare di nuovo solo se (a) la bici ha fatto almeno "
             f"**0,4 m** da ferma (oggi il 25% delle rifrenate arriva entro {_q(rm, 25):.2f} m) e lo spazio di frenata alla "
             "velocita' di quel momento arriva all'oggetto, oppure (b) l'oggetto e' a meno di **0,6 m** dal muso, oppure "
             "(c) si muove verso di noi / e' una Persona che entra (emergenza come sempre, subito). Un oggetto NUOVO conta subito.")
    L.append("5. **Fuori dalla regola**: lo stazionamento del master OFF (50 gradi) resta com'e'; la regola ferrea \"frena per "
             "evitare la collisione da 0,1 km/h\" vale appena la ruota si muove.")
    L.append("6. **Prova prima della firma**: rigioco di queste fermate (questo elenco) con RF: servo sotto 15 gradi entro "
             f"{(statistics.median(pic) - 15) / 30 + 0.3:.1f} s in tutte; rifrenate sullo stesso oggetto entro 0,4 m = 0; "
             "le frenate che Daniele ha confermato (D067 \"andava frenato\") restano. Poi catena intera del freno sul mock.")
    L.append("")
    L.append("## Giri\n")
    L.append("| giro | registro | video | versione velocita' | min | sensori | segm. maestro |")
    L.append("|---|---|---|---|---|---|---|")
    for g in giri_info:
        L.append(f"| {g['ora']} | {g['file']} | {g['video'] or '-'} | {g['ver'] or '-'} | {g['min']} | "
                 f"{'si' if g['righe_sensori'] else 'NO'} | {'si' if g['seg'] else '-'} |")
    L.append("")
    L.append("## Le fermate con il freno di Asmile\n")
    L.append("**s video** = secondo del video della sessione (camera sinistra); **regola** = regola di Asmile e livello; "
             "**causa** = oggetto tenuto dalla regola (classe, distanza, zona del corridoio 1,30 m); **km/h** = velocita' massima "
             "nei 6 s prima; **servo** = gradi massimi nei 3 s prima / alla fermata; **tirato** = secondi a ruota ferma con il "
             "servo sopra 18 gradi; **Asmile chiede** = richiesta di freno mentre era tirato; **dopo** = registro di bordo fra "
             "0,5 e 3 s dalla fermata: quota di campioni con la stessa classe dentro il corridoio / con qualunque cosa dentro (e "
             "distanza); **maestro** = quota di cose che fermano nella zona vicina davanti, 2 s dopo (segmentazione del maestro); "
             "**riparte** = secondi da fermi a quando Daniele riparte; **rifrena** = Asmile frena di nuovo dopo la ripartenza "
             "(dopo quanti metri, regola).\n")
    L.append("| # | giro | s video | ora | regola | motivo di Asmile | causa | km/h | servo | tirato s | Asmile chiede | dopo | "
             "maestro | verdetto | riparte s | rifrena | note |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n, f in enumerate(A, 1):
        c = f["causa"] or {}
        o = c.get("ogg")
        ogg = "-" if not o else f"{o['classe']} {_n(o['d'], '{:.1f}')} m {o['zona']}"
        md = f.get("maestro_dopo")
        mtxt = "-" if not md else f"{md['ost']:.2f} ({', '.join(list(md['classi'])[:2])})"
        dp = f["dopo"]
        dtxt = "-" if not dp["n"] else f"{_n(dp['stesso'], '{:.0%}')} / {_n(dp['qualcosa'], '{:.0%}')}" + \
            (f" a {dp['d']} m" if dp["d"] else "")
        chiede = ", ".join("libero" if x == "None" else x for x in f["tenuta_livelli"]) or "-"
        rf = f["rifrena"]
        rtxt = "-" if not rf else f"{rf['dopo_s']:.1f} s, {_n(rf['metri_dalla_fermata'], '{:.2f}')} m, {rf['regola']}"
        note = []
        if f.get("catena"):
            note.append("si riferma entro 8 s")
        if f["verdetto"] == "non_piu_visto" and md and md["ost"] >= 0.25:
            note.append("il maestro vede ancora qualcosa davanti")
        if f["master_in_tenuta"]:
            note.append("interruttore OFF")
        if f.get("maestro_confermate"):
            note.append("maestro (confermata): " + "; ".join(f"{d['decisione']} ({d['motivo']})" for d in f["maestro_confermate"][:2]))
        if f.get("daniele"):
            note.append("Daniele: " + "; ".join(f"{d['id']} «{((d['motivo'] or '') + ' ' + d['nota']).strip()}»" for d in f["daniele"][:2]))
        if not f["ripartito"]:
            note.append("fine registro senza ripartenza")
        mot = (c.get("motivo") or "-").replace("|", "/")
        L.append(f"| {n} | {f['giro']} | {_n(f['s_video'])} | {f['ora']} | {c.get('regola') or '-'} ({c.get('livello')}) | {mot[:100]} | "
                 f"{ogg} | {f['vmax_prima'] * 3.6:.1f} | {f['deg_max_prima']:.0f}/{_n(f['deg_stop'], '{:.0f}')} | "
                 f"{f['tenuto_s']:.1f} | {chiede} | {dtxt} | {mtxt} | **{VERD[f['verdetto']]}** | "
                 f"{f['aspetta_s']:.1f} | {rtxt} | {'; '.join(note).replace('|', '/')} |")
    L.append("")
    open(OUT_MD, "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
