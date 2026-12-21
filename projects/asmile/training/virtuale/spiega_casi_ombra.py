#!/usr/bin/env python3
"""spiega_casi_ombra.py — la SPIEGAZIONE PROPOSTA DAL MAESTRO per i casi dell'ombra del freno (casi_confronto.py), Daniele 04/12:
"ricontrolla che tutti i video abbiano spiegazione proposta dal maestro o che io possa scrivere la spiegazione".
Per ogni caso aperto con stage ombra_freno legge i DATI VERI dell'intervallo (niente inventato):
  - registro di bordo di Asmile (asmile-loggers/asmile-001/_asmile_bordo/asmile_*.jsonl, stesso t_ms CLOCK_BOOTTIME):
    livello, motivo, distanza, oggetti (classe, dentro/lato, fonte, fermo/in moto);
  - sensori di #001 (sensor_hub dello stesso avvio): velocita' ruota, decelerazione, imbardata dal giroscopio (curva).
Il tempo del caso (t_video_s, minuti:secondi del video di confronto) torna in t_ms come in video_confronto.py:
t_ms = (t_video_s + primo t_ms di frames_left.csv / 1000) * 1000.
Scrive in testa a candidate_interpretations {"reading": "MAESTRO: ...", "confidence", "proposta": k (bottone 1..n), "fonti"}.
Se un dato manca lo dice. Non tocca status/resolution, ne' i casi chiusi. Rifarlo e' innocuo (sostituisce la sua riga).
04/12 (Daniele: "se migliora il corridoio di Asmile molte emergenze spariscono"): logica CORRIDOIO + STERZO, freno solo quando
serve. Per l'oggetto per cui Asmile frena: percorso VERO di Daniele (ruota + giroscopio, dai sensori) contro il percorso previsto
da Asmile (curvatura dell'istante); l'oggetto (xr0/xr1 del registro, laterale rispetto al percorso previsto) riportato sul
percorso vero; margine dal bordo bici (110 cm) contro i margini delle guide di esempio di Daniele (traiettoria_001_*.csv, p10 per
velocita'). Margine ok -> CORRIDOIO (seguendo la traiettoria non serviva frenare); se no spostamento laterale <= SPOSTA_MAX con
curvatura dolce e spazio libero dall'altro lato -> STERZO; altrimenti FRENO. Regole dalle risposte di Daniele:
training/perception_pipeline/knowledge/regole_maestro_ombra.json (tombino, persona a distanza costante, stop, guaina...).
Uso: python3 training/virtuale/spiega_casi_ombra.py [--sessione session_X] [--prova]
"""
import argparse, collections, csv, datetime, glob, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, ".."))
ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
QDIR = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "queue")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
BORDO = os.path.join(LOGS, "_asmile_bordo")
SENS = os.path.join(LOGS, "_sensors", "sensors")
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from corridoio import Corridoio, VelRuota                 # noqa: E402
import sterzo_calib as SC   # noqa: E402  calib sterzo per EPOCA del file (07/12: dal 04/12 l'encoder sale verso SX)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import percorso_vero as PV                                # noqa: E402  UNICA funzione del percorso vero

FRENI = ("frenata", "emergenza")
REGOLE = os.path.join(ASM, "training", "perception_pipeline", "knowledge", "regole_maestro_ombra.json")
MARGINI = os.path.join(ASM, "training", "perception_pipeline", "knowledge", "margini_guide_daniele.json")
HW_CORR = 0.65             # m: mezzo CORRIDOIO, regola di Daniele 04/12 = ingombro 130 cm (la bici e' 110: NON e' il corridoio)
HW_BICI = 0.55             # m: mezza bici; i margini delle guide (traiettoria_001_*.csv) sono misurati dal bordo BICI
SPOSTA_MAX = 0.45          # m: "sterzando leggermente" (Daniele 04/12); oltre = non e' una correzione leggera -> freno
K_DOLCE = 0.15             # 1/m: curvatura massima di una correzione dolce (Daniele in moto: p50 0,03, p95 0,26, p99 0,36)
A_LAT = 1.5                # m/s2: accelerazione laterale massima della correzione (comfort), k <= A_LAT / v^2
REAZIONE_S = 0.3
BASSO_H = 0.15             # m: ostacolo piu' basso = a terra (tombino, carta) -> regola R1
MURI = {"muro", "muri", "vetro", "edificio", "edifici", "sfondo", "parete"}
OPT_STERZO = "si', bastava sterzare/tenere il corridoio cosi' (niente freno)"
OPT_FRENO = "no, qui serviva frenare (anche Asmile)"
CURVA_DPS = 8.0            # imbardata media oltre = stai girando
EGO_D = 1.0                # oggetto "dentro" piu' vicino di cosi' davanti alla camera = probabile guaina/manubrio
PERICOLO = {"persona", "veicolo", "bici", "animale"}


def margini_guide():
    """margine laterale dal BORDO della bici (m) che Daniele tiene nelle guide di esempio, per velocita' e tipo (muri / altri
    ostacoli), da training/traiettoria/traiettoria_001_*.csv (margine_sx_m/margine_dx_m). Scritto anche in MARGINI (artefatto)."""
    rows = []
    for f in glob.glob(os.path.join(ASM, "training", "traiettoria", "traiettoria_001_*.csv")):
        for r in csv.DictReader(open(f)):
            try:
                v = float(r["v_ms"])
            except (ValueError, TypeError):
                continue
            for lato in ("sx", "dx"):
                m = r.get(f"margine_{lato}_m")
                if m not in ("", None) and float(m) > -0.3 and v > 1.0:
                    rows.append((v, float(m), "muri" if (r.get(f"ost_{lato}_cat") or "") == "muro" else "altri"))
    q = lambda a, p: round(float(np.quantile(a, p)), 2) if len(a) >= 20 else None
    out = {"fonte": "training/traiettoria/traiettoria_001_*.csv", "unita": "m dal bordo bici (larghezza 1,10 m)", "fasce": []}
    for lo, hi in ((1.0, 2.5), (2.5, 4.0), (4.0, 99.0)):
        for tipo in ("muri", "altri"):
            a = [m for v, m, t in rows if lo <= v < hi and t == tipo]
            out["fasce"].append(dict(v_da_kmh=round(lo * 3.6), v_a_kmh=round(min(hi, 6.1) * 3.6), tipo=tipo, n=len(a),
                                     p10=q(a, .1), p25=q(a, .25), mediana=q(a, .5)))
    json.dump(out, open(MARGINI, "w"), indent=1)
    return out


def margine_min(M, v, muro):
    """margine in piu' oltre il bordo del CORRIDOIO di 130 cm: p10 di Daniele dal bordo bici meno i 10 cm che il corridoio ha gia'
    in piu' per lato (mai sotto 0: il corridoio stesso e' il minimo)."""
    tipo = "muri" if muro else "altri"
    for f in M["fasce"]:
        if f["tipo"] == tipo and f["v_da_kmh"] / 3.6 <= v < (f["v_a_kmh"] / 3.6 if f["v_a_kmh"] < 22 else 99) and f["p10"] is not None:
            return max(0.0, f["p10"] - (HW_CORR - HW_BICI)), f
    return 0.2, None


def km(v):
    return f"{v * 3.6:.0f} km/h"


def _della_sessione(f, sess):
    """True se il registro di bordo f ha la riga 'sessione' = sess (nelle prime 50 righe)."""
    with open(f, errors="ignore") as fh:
        for i, l in enumerate(fh):
            if i > 50:
                return False
            if f'"sessione":"{sess}"' in l.replace(" ", ""):
                return True
    return False


def registro_per(t0, t1, sess=None):
    """righe del registro di bordo nell'intervallo [t0, t1] ms, dal file che lo copre.
    21/12 (D065): i t_ms sono BOOTTIME e ripartono a ogni accensione, quindi piu' file coprono gli stessi t_ms; prima si
    prendeva il primo in ordine di nome (asmile_20261030_*, orologio finto) e 118 casi su 130 dicevano "non trovo la frenata".
    Con sess si guarda prima il file della sessione (riga 'sessione')."""
    fs = sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl")))
    if sess:
        fs = [f for f in fs if _della_sessione(f, sess)] + [f for f in fs if not _della_sessione(f, sess)]
    for f in fs:
        out, lo, hi = [], None, None
        for l in open(f, errors="ignore"):
            try:
                r = json.loads(l)
            except ValueError:
                continue
            t = r.get("t_ms")
            if t is None:
                continue
            lo = t if lo is None else min(lo, t); hi = t if hi is None else max(hi, t)
            if t0 <= t <= t1:
                out.append(r)
        if lo is not None and lo <= t0 and hi >= t1:
            return out, os.path.relpath(f, ASM)
    return None, None


def sensori_per(sess, t0, t1):
    """campioni (t s, sterzo, ruota cum, gz) dal file sensor_hub dello stesso avvio (scarto wall - t_ms entro 2 s)."""
    md = os.path.join(LOGS, sess, "metadata.json")
    if not os.path.exists(md):
        return None, None
    off = json.load(open(md))["clock_map_start"]["wall_minus_boottime_s"]
    for f in sorted(glob.glob(os.path.join(SENS, "sensors_*.csv"))):
        with open(f, "rb") as fh:
            head = fh.readline().decode().strip().split(","); first = fh.readline().decode().strip().split(",")
            fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 4000)); last = fh.read().decode(errors="ignore").strip().splitlines()[-1].split(",")
        try:
            it, iw = head.index("t_ms"), head.index("wall")
            a0, a1 = int(first[it]), int(last[it])
            o = datetime.datetime.fromisoformat(last[iw]).timestamp() - a1 / 1000
        except (ValueError, IndexError):
            continue
        if a0 <= t0 and a1 >= t1 and abs(o - off) < 2.0:
            out = []
            for x in csv.DictReader(open(f)):
                try:
                    t = int(x["t_ms"])
                    if t0 - 15000 <= t <= t1 + 20000:      # 04/12: 20 s dopo, per il percorso vero in curva
                        out.append((t / 1000, int(float(x["enc_steer_raw"])), int(float(x["enc_wheel_cum"])), float(x["imu_gz_dps"])))
                except (ValueError, TypeError, KeyError):
                    pass
            return out, os.path.relpath(f, ASM)
    return None, None


def misura_daniele(sens, t0, t1, cor):
    """velocita' (inizio, fine, max), decelerazione massima, imbardata media nell'intervallo e nei 3 s dopo (curva)."""
    vr = VelRuota(cor.par["m_per_count_ruota"])
    tv = np.array([s[0] for s in sens]); vv = np.array([vr.update(s[0], s[2]) for s in sens]); gz = np.array([s[3] for s in sens])
    fermo = vv < 0.3
    bias = float(np.median(gz[fermo])) if fermo.sum() > 50 else 0.0
    yaw = cor.par["gz_segno"] * (gz - bias)                   # gradi/s, + = destra
    w = 25; vs = np.convolve(vv, np.ones(w) / w, mode="same"); acc = np.gradient(vs, tv) if len(tv) > w else np.zeros_like(vv)
    a, b = t0 / 1000, t1 / 1000
    m = (tv >= a) & (tv <= b); dopo = (tv >= a) & (tv <= b + 3); m1 = (tv >= a) & (tv <= b + 1)
    if not m.any():
        return None
    return dict(_tv=tv, _vv=vv, _vs=vs, _yaw=yaw, v0=float(vs[m][0]), v1=float(vs[m1].min()), vmax=float(vs[m].max()), dec=float(max(0.0, -acc[m].min())),
                yaw=float(yaw[m].mean()), yaw_dopo=float(yaw[dopo].mean()), yaw_max=float(np.abs(yaw[dopo]).max()))


def percorsi(dan, t_s, zmax=12.0):
    """percorso VERO dell'asse anteriore da t_s (UNICA funzione training/virtuale/percorso_vero.py: ruota + imbardata, + = destra,
    finisce quando la bici resta ferma 0,5 s, Daniele 21/12 22:13) e curvatura dell'istante (cio' che il corridoio di Asmile proietta
    in avanti, approssimato col solo giroscopio). Ritorna (z, x_vero, k0)."""
    tv, vs, yaw = dan["_tv"], dan["_vs"], np.radians(dan["_yaw"])
    i = int(np.searchsorted(tv, t_s)); i = min(i, len(tv) - 1)
    v0 = max(float(vs[i]), 0.3); k0 = float(yaw[i]) / v0
    P = PV.percorso_vero(tv, dan["_vv"], dan["_yaw"], t_s, smax=zmax, tmax=60.0)
    return P.z, P.x, k0


def gira(y):
    return "a destra" if y > 0 else "a sinistra"


def spiega_asmile_frena(reg, dan):
    fr = [r for r in reg if r.get("cosa") in FRENI]
    if not fr:
        return "Nel registro di Asmile non trovo la frenata in questo tratto (forse fuori di 1 s): guarda il video.", 0.2, 6
    mot = collections.Counter(r.get("motivo") for r in fr if r.get("motivo") and not str(r.get("motivo")).startswith("tengo"))
    motivo = mot.most_common(1)[0][0] if mot else (fr[0].get("motivo") or "?")
    dentro = [o for r in fr for o in (r.get("oggetti") or []) if o.get("zona") == "dentro" and o.get("d") is not None]
    dmin = min((o["d"] for o in dentro), default=None)
    vicini = sorted(dentro, key=lambda o: o["d"])[:3]
    cl = collections.Counter(o["classe"] for o in vicini); clas = ", ".join(f"{k}" for k in cl) or "nessun oggetto"
    fonti = collections.Counter(o.get("fonte") for o in vicini)
    em = sum(r.get("cosa") == "emergenza" for r in fr)
    t = f"Asmile ha frenato{' (anche emergenza)' if em else ''} per «{motivo}»"
    t += f": la cosa piu' vicina nel suo corridoio era {clas} a {dmin:.1f} m" if dmin is not None else ""
    t += f" (vista da {'segmentazione dello sfondo' if fonti.most_common(1)[0][0] == 'sfondo' else 'piccolino'})" if fonti else ""
    if dan is None:
        return t + ". Sensori di #001 assenti in questo tratto: non so cosa facevi tu.", 0.3, 6
    t += f". Tu andavi a {km(dan['v0'])}"
    curva = abs(dan["yaw_dopo"]) >= CURVA_DPS
    t += f" e stavi girando {gira(dan['yaw_dopo'])} ({abs(dan['yaw_dopo']):.0f} gradi/s)" if curva else " quasi dritto"
    if dmin is not None and dmin < EGO_D and dan["v0"] > 1.0:
        return t + (f". A {dmin:.1f} m in movimento senza che tu freni non puo' essere una cosa vera davanti: probabile "
                    "guaina/manubrio davanti alla camera."), 0.55, 5
    if dmin is None:
        return t + ". Nessun oggetto dentro il corridoio nel registro: probabile errore di Asmile (ostacolo che non c'era).", 0.45, 4
    if curva:
        return t + ": il corridoio dritto di Asmile non seguiva la tua curva, probabilmente l'oggetto era fuori dalla tua traiettoria.", 0.5, 2
    sfondo = bool(fonti) and fonti.most_common(1)[0][0] == "sfondo"
    if sfondo and dmin > 6:
        return t + f": muro/sfondo lontano ({dmin:.0f} m) preso per ostacolo, probabile errore di Asmile.", 0.4, 4
    if dmin < dan["v0"] * 1.5:     # davanti a meno di 1,5 s e tu non freni: non era nella tua strada
        if sfondo:
            return t + (f": a {dmin:.1f} m (meno di 1,5 s) e tu non freni, quindi non era nella tua strada: probabilmente un muro "
                        "o un bordo di lato che Asmile ha messo dentro al corridoio (errore di Asmile)."), 0.4, 4
        return t + (f": a {dmin:.1f} m (meno di 1,5 s) e tu non freni, quindi non era nella tua strada: probabilmente era "
                    "fuori dalla tua traiettoria."), 0.4, 2
    if dan["v0"] < 2.5 and dmin > 3:
        return t + ": andavi piano e l'oggetto era a qualche metro, probabilmente bastava rallentare.", 0.35, 3
    return t + ": oggetto vero davanti ma tu non hai frenato, probabilmente era fuori dalla tua traiettoria o lo stavi evitando.", 0.35, 2


def lato_it(x):
    return "a destra" if x > 0 else "a sinistra"


def trend_d(reg, classe):
    """pendenza (m/s) della distanza dell'oggetto piu' vicino di quella classe nel corridoio: >= 0 = non si avvicina."""
    pts = [(r["t_ms"] / 1000, min(o["d"] for o in r["oggetti"] if o.get("classe") == classe and o.get("zona") == "dentro"))
           for r in reg if any(o.get("classe") == classe and o.get("zona") == "dentro" and o.get("d") is not None
                               for o in (r.get("oggetti") or []))]
    if len(pts) < 3 or pts[-1][0] - pts[0][0] < 0.5:
        return None
    t, d = np.array(pts).T
    return float(np.polyfit(t - t[0], d, 1)[0])


def arresto(v):
    """spazio di arresto prudente (m): 0,5 s di reazione + frenata a 2 m/s2 + 1 m di cuscinetto."""
    return v * 0.5 + v * v / 4.0 + 1.0


def corridoio_sterzo(reg, dan, cor, M):
    """04/12 Daniele: corridoio che segue la traiettoria + sterzata leggera dove serve, freno solo se necessario.
    Tu (Daniele) in questi casi sei PASSATO senza frenare: una cosa ferma che sul tuo percorso vero risulta dentro la sagoma
    della bici (oltre l'incertezza del percorso) non puo' essere li' -> errore di posizione di Asmile, non un freno.
    Ritorna (testo, conf, azione, sterzo, regola) o None se mancano i dati (allora resta la spiegazione semplice)."""
    recs = [r for r in reg if r.get("cosa") in FRENI and r.get("oggetti")]
    if not recs or dan is None:
        return None
    con_xr = lambda r, zona=None: [o for o in r["oggetti"] if o.get("d") is not None and o.get("xr0") is not None
                                   and o["d"] > 0 and (zona is None or o.get("zona") == zona)]
    r0 = next((r for r in recs if con_xr(r, "dentro")), None)
    passaggio = r0 is None                    # nessun oggetto "dentro": Asmile ha frenato per i bordi del passaggio
    r0 = r0 or next((r for r in recs if con_xr(r)), None)
    if r0 is None:
        return None
    v = max(dan["v0"], 0.3); hw = HW_CORR       # 04/12 Daniele: corridoio 130 cm (cor.hw del Pi e' 0,55 = bici: segnalato)
    z, xv, k0 = percorsi(dan, r0["t_ms"] / 1000)

    def sul_vero(o):
        """l'oggetto (xr0/xr1 rispetto al percorso previsto da Asmile alla profondita' Z) riportato sul percorso VERO: scarto
        laterale dal punto piu' vicino del percorso vero (vale anche in curva, dove il percorso non arriva 'davanti')."""
        Z = o["d"] + cor.muso; xp = 0.5 * k0 * Z * Z
        P = np.array([xp + 0.5 * (o["xr0"] + o["xr1"]), Z])
        Q = np.stack([xv, z], 1); i = int(np.argmin(((Q - P) ** 2).sum(1)))
        j0, j1 = max(0, i - 3), min(len(Q) - 1, i + 3)
        tng = Q[j1] - Q[j0]; nt = float(np.hypot(*tng))
        if nt < 1e-3 or len(Q) < 5:
            return None
        tng /= nt; nor = np.array([tng[1], -tng[0]])          # normale verso destra (x in avanti a destra +)
        if abs(float((P - Q[i]) @ tng)) > 0.5:                # il percorso vero non arriva all'oggetto
            return None
        lat = lambda xr: float((np.array([xp + xr, Z]) - Q[i]) @ nor)
        l0, l1 = sorted((lat(o["xr0"]), lat(o["xr1"])))
        sh = float(l0 - o["xr0"]) if o["xr0"] <= o["xr1"] else float(l1 - o["xr0"])
        a0, a1 = l0, l1
        if a0 >= hw:
            c, lato = a0 - hw, 1
        elif a1 <= -hw:
            c, lato = -hw - a1, -1
        else:
            c, lato = -min(a1 + hw, hw - a0), (1 if (a0 + a1) > 0 else -1)
        muro = o.get("classe") in MURI or o.get("fonte") == "sfondo"
        return dict(o=o, c=c, lato=lato, sh=sh, muro=muro, sig=float(cor.incertezza(Z)), mmin=margine_min(M, v, muro)[0])

    tutti = [x for x in (sul_vero(o) for o in con_xr(r0, None if passaggio else "dentro")) if x]
    if not tutti:
        return None
    if not passaggio:
        x = min(tutti, key=lambda x: x["o"]["d"])           # la cosa piu' vicina dentro il corridoio di Asmile
    else:
        x = min(tutti, key=lambda x: x["c"] - x["mmin"])   # il bordo del passaggio piu' stretto
    o, c, lato_o, muro, mmin = x["o"], x["c"], x["lato"], x["muro"], x["mmin"]
    cl, d, h = o.get("classe"), o["d"], o.get("h") or 0.0
    fermo = muro or o.get("moto") in (None, "fermo")
    if d < EGO_D and v > 1.0 and not passaggio:
        return (f"a {d:.1f} m in movimento senza tua frenata = guaina/manubrio davanti alla camera, non un ostacolo (R10).",
                0.55, "niente", None, "R10_guaina")
    if cl == "ostacolo" and h <= BASSO_H and not passaggio:
        return (f"la cosa nel corridoio era un «ostacolo» alto {h * 100:.0f} cm a {d:.1f} m: a terra (tombino, carta): non e' un "
                "ostacolo, niente freno (R1, come hai detto per i tombini).", 0.5, "niente", None, "R1_tombino_non_ostacolo")
    testa = "nessun oggetto nel corridoio, il bordo piu' stretto era " if passaggio else ""
    cosa = "muro/bordo" if muro else cl
    da = "dai muri" if muro else "dagli ostacoli"
    serve = (f"a {km(v)} tu tieni almeno {mmin * 100:.0f} cm in piu' {da} (p10 delle tue guide)" if mmin > 0 else
             f"a {km(v)} {da} ti basta il corridoio stesso (p10 delle tue guide)")
    base = (f"{testa}{cosa} a {d:.1f} m {lato_it(lato_o)}; sulla tua traiettoria vera (il corridoio dritto di Asmile ne era "
            f"fuori di {abs(x['sh']) * 100:.0f} cm) passava a {c * 100:+.0f} cm dal bordo del corridoio di 130 cm; {serve}")
    if cl in ("persona", "animale") or (cl == "veicolo" and not fermo):
        tr = trend_d(reg, cl)
        if tr is not None and tr >= -0.2:
            return (f"ALLERTA: {cl} davanti con distanza costante o in aumento ({tr:+.1f} m/s): niente freno (R3). " + base + ".",
                    0.5, "allerta", None, "R3_persona_distanza_costante")
        if c < mmin and d <= arresto(v):
            return (f"FRENO: {base}; {cl} {'che si avvicina ' if tr is not None else ''}sul tuo percorso entro lo spazio di "
                    f"arresto ({arresto(v):.1f} m): qui si frena (R9).", 0.45, "freno", None, "R9_freno_necessario")
        if c < mmin:
            return (f"ALLERTA: {base}; {cl} ancora oltre lo spazio di arresto ({arresto(v):.1f} m): rallenta e preparati, frena "
                    "solo se resta sul tuo percorso (R7/R9).", 0.4, "allerta", None, "R7_allerta_non_eseguire")
    if c >= mmin:
        return (f"CORRIDOIO: {base}. Con un corridoio che segue la tua traiettoria non serviva frenare (R4/R5).",
                0.5 if c >= mmin + 0.1 else 0.4, "corridoio", None, "R4_corridoio_segue_traiettoria")
    if fermo and c < -x["sig"]:
        return (f"POSIZIONE SBAGLIATA: {base}; ma tu ci sei passato senza frenare, quindi quella cosa non era li' (oltre l'incertezza "
                f"del percorso, {x['sig'] * 100:.0f} cm): Asmile la mette nel posto sbagliato, niente freno ne' sterzo (errore di "
                "Asmile da correggere nella visione).", 0.4, "niente", None, "R4_corridoio_segue_traiettoria")
    # passaggio vicino (fra -incertezza e il tuo p10): ci sei passato, Asmile deve tenere il corridoio come te
    s_m = max(0.0, mmin - c); verso = -lato_o
    kmax = min(K_DOLCE, A_LAT / (v * v)); L = 2 * math.sqrt(s_m / kmax) if s_m > 0 else 0.0
    altri = [y for y in (sul_vero(b) for b in con_xr(r0) if b is not o) if y and y["lato"] == verso and abs(y["o"]["d"] - d) < 2.5]
    blocca = next((y for y in altri if y["c"] - s_m < y["mmin"]), None)
    if s_m <= SPOSTA_MAX and d >= L + v * REAZIONE_S and blocca is None:
        spazio = "dall'altro lato Asmile non vedeva niente" if not altri else "dall'altro lato c'e' spazio"
        return (f"STERZO: {base}. Spostati di {s_m * 100:.0f} cm {lato_it(verso)} nei prossimi {d:.1f} m (curvatura <= {kmax:.2f} "
                f"1/m, servono {L:.1f} m), {spazio}: niente freno, al massimo rallenta un po' (R6).", 0.4, "sterzo",
                dict(lato="dx" if verso > 0 else "sx", cm=round(s_m * 100), entro_m=round(d, 1), k_max=round(kmax, 2)),
                "R6_passa_di_lato_con_sterzo")
    oltre = (f"; dall'altro lato {blocca['o'].get('classe')} a {blocca['o']['d']:.1f} m, non c'e' altro spazio" if blocca else "")
    return (f"PASSAGGIO STRETTO: {base}; tu ci sei passato cosi', senza frenare: Asmile tiene il corridoio sulla tua linea e "
            f"la bici dritta con lo sterzo, rallentando un po' (R5){oltre}.",
            0.35, "sterzo", dict(lato="dritto", cm=0, entro_m=round(d, 1), k_max=round(kmax, 2)), "R5_spigoli_pali_lato")


def spiega_daniele_frena(reg, dan):
    if dan is None:
        return "Sensori di #001 assenti in questo tratto: non so come hai frenato. Guarda il video.", 0.2, 5
    t = f"Hai frenato da {dan['v0'] * 3.6:.1f} a {dan['v1'] * 3.6:.1f} km/h (decelerazione {dan['dec']:.1f} m/s2)"
    curva = abs(dan["yaw_dopo"]) >= CURVA_DPS or dan["yaw_max"] >= 2 * CURVA_DPS
    if curva:
        t += f" e subito dopo hai girato {gira(dan['yaw_dopo'])} (fino a {dan['yaw_max']:.0f} gradi/s)"
    if reg is None:
        return t + ". Registro di Asmile assente in questo tratto." + (" Probabile rallentamento per la curva/svolta." if curva else ""), 0.3, 2 if curva else 5
    dentro = [o for r in reg for o in (r.get("oggetti") or []) if o.get("zona") == "dentro" and o.get("d") is not None and o["d"] < 8]
    per = [o for o in dentro if o.get("classe") in PERICOLO]
    liv = collections.Counter(r.get("cosa") for r in reg if r.get("cosa") in ("campione", "pronto", "stretto"))
    if per:
        o = min(per, key=lambda o: o["d"])
        return t + f". Asmile vedeva {o['classe']} a {o['d']:.1f} m nel corridoio ma non ha frenato: probabilmente Asmile doveva frenare.", 0.45, 1
    vede = (f"Asmile vedeva {min(dentro, key=lambda o: o['d'])['classe']} vicino ma restava {('pronto' if liv.get('pronto') else 'normale')}"
            if dentro else "Asmile non vedeva niente davanti")
    if curva:
        return t + f". {vede}: probabile rallentamento per girare; Asmile resta in allerta, frena solo se serve (R7).", 0.5, 2
    if dan["v1"] < 3 / 3.6:
        return t + (f" fin quasi a fermarti andando dritto. {vede}: probabile STOP/incrocio/precedenza: Asmile lo deve vedere "
                    "e frenare (R8)."), 0.45, 3
    return t + f". {vede} e tu andavi dritto: forse incrocio/precedenza o una frenata di prova, dimmelo tu.", 0.25, 5


def risolti_vicini():
    """casi dell'ombra gia' risposti da Daniele: (sessione, tipo) -> [(t_video_s, testo della risposta)]."""
    out = collections.defaultdict(list)
    for f in glob.glob(os.path.join(QDIR, "*.json")):
        c = json.load(open(f))
        x = c.get("contesto") or {}
        if c.get("stage") == "ombra_freno" and c.get("status") == "resolved" and x.get("t_video_s"):
            r = c.get("resolution") or {}
            txt = (r.get("nota") or "").strip() or str(r.get("scelta") or "")
            out[(c["session"], x.get("tipo"))].append((float(x["t_video_s"][0]), txt))
    return out


def mmss(t):
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def indice(opts, *pezzi):
    for k, o in enumerate(opts, 1):
        if any(p in str(o) for p in pezzi):
            return k
    return None


def spiega(c, M, vicini):
    x = c.get("contesto") or {}; sess = c["session"]; tipo = x.get("tipo")
    fl = os.path.join(LOGS, sess, "frames_left.csv")
    with open(fl) as fh:
        next(fh); t_ini = int(next(fh).split(",")[1])
    a, b = x["t_video_s"]; t0, t1 = int(t_ini + a * 1000), int(t_ini + b * 1000)
    reg, freg = registro_per(t0 - 1000, t1 + 1000, sess)
    sens, fsens = sensori_per(sess, t0, t1)
    cor = Corridoio("asmile-001", calib=SC.calib_file(os.path.join(ASM, fsens))) if sens else None   # epoca sterzo del file (07/12)
    dan = misura_daniele(sens, t0, t1, cor) if sens else None
    opts = list(c.get("options") or [])
    for nuova in ([OPT_STERZO] if tipo == "asmile_frena_daniele_no" else [OPT_STERZO, OPT_FRENO]):
        if nuova not in opts:
            opts.append(nuova)                     # in coda: i numeri delle risposte gia' date restano validi
    azione, sterzo, regola = None, None, None
    if tipo == "asmile_frena_daniele_no":
        if reg is None:
            testo, conf, k = "Registro di Asmile assente in questo tratto: non so perche' ha frenato. Guarda il video.", 0.2, 6
        else:
            cs_ = corridoio_sterzo(reg, dan, cor, M)
            if cs_ is None:
                testo, conf, k = spiega_asmile_frena(reg, dan)
                testo += " (Corridoio+sterzo non calcolabile: manca l'oggetto con posizione laterale o il percorso vero.)"
            else:
                testo, conf, azione, sterzo, regola = cs_
                k = {"corridoio": indice(opts, OPT_STERZO), "sterzo": indice(opts, OPT_STERZO), "freno": indice(opts, "doveva frenare"),
                     "allerta": indice(opts, "bastava rallentare"),
                     "niente": indice(opts, "guaina") if regola == "R10_guaina" else indice(opts, "non c'era")}[azione]
    else:
        testo, conf, k = spiega_daniele_frena(reg, dan)
        azione = {1: "freno", 2: "allerta", 3: "freno"}.get(k, "niente")
    simili = sorted(vicini.get((sess, tipo), []), key=lambda r: abs(r[0] - a))
    if simili and abs(simili[0][0] - a) <= 20:
        testo += f" Come hai risposto al caso del min {mmss(simili[0][0])}: «{simili[0][1][:140]}»."
    fonti = [f for f in (freg, fsens) if f] + [f"t_ms {t0}-{t1}", os.path.relpath(REGOLE, ASM), os.path.relpath(MARGINI, ASM)]
    return dict(reading="MAESTRO (corridoio+sterzo): " + testo, confidence=round(conf, 2), proposta=k, azione=azione,
                sterzo=sterzo, regola=regola, fonti=fonti, manca=[n for n, f in (("registro Asmile", freg), ("sensori #001", fsens)) if not f]), opts


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione"); ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    M, vicini = margini_guide(), risolti_vicini()
    n = n_manca = 0; az = collections.Counter()
    for f in sorted(glob.glob(os.path.join(QDIR, "*.json"))):
        c = json.load(open(f))
        if c.get("stage") != "ombra_freno" or c.get("status") != "open" or (a.sessione and c.get("session") != a.sessione):
            continue
        opts = c.get("options")
        try:
            s, opts = spiega(c, M, vicini)
        except Exception as e:                       # un caso rotto non ferma gli altri
            s = dict(reading=f"MAESTRO (corridoio+sterzo): non riesco a leggere i dati di questo caso ({e}). Guarda il video.",
                     confidence=0.0, proposta=None, azione=None, fonti=[], manca=["errore"])
        n += 1; n_manca += bool(s["manca"]); az[s.get("azione")] += 1
        if a.prova:
            print(c["id"], c["contesto"]["tipo"], "->", s["reading"], "| proposta", s["proposta"], s.get("azione"), s["manca"])
            continue
        ci = [x for x in (c.get("candidate_interpretations") or []) if not str(x.get("reading", "")).startswith("MAESTRO")]
        c["candidate_interpretations"] = [{k: v for k, v in s.items() if k != "manca"}] + ci
        c["options"] = opts
        json.dump(c, open(f, "w"), ensure_ascii=False, indent=1)
    print(f"{n} casi con la proposta del maestro (corridoio+sterzo), {n_manca} con un dato mancante; azioni {dict(az)}")


if __name__ == "__main__":
    main()
