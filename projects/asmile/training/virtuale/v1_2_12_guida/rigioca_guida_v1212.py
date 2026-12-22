#!/usr/bin/env python3
"""rigioca_guida_v1212.py — (21/12 sera, maestro GUIDA, solo Mac, LEGGERO: niente reti, niente video, niente Pi)

Rigioca a GIRO APERTO sui registri dei 4 giri del 21/12 lo strato di guida della v1.2.12 (training/virtuale/guida_v1212.py) sopra le
decisioni VERE della v1.2.11 di bordo (righe asmile_v1: azione, regola, motivo, oggetti tenuti dai filtri), con la velocita' SOLO
dall'encoder ruota (velocita_ruota.py) e la curvatura dal giroscopio del sensor_hub. Misura PRIMA (v1.2.11, cosa ha chiesto a bordo)
e DOPO (v1.2.12, cosa chiederebbe sugli stessi fotogrammi):
  - frenate chieste (episodi), giuste / evitabili con il perche', frenate GIUSTE perse (devono essere 0), frenate nuove;
  - frenate VERE del servo (> 24 gradi = oltre la precarica 20 e il morso 23,6) con la regola che le chiedeva, e quante tenute a >= 45;
  - fermate agli STOP: distanza dalla linea quando la bici si e' fermata (vero) e dove il "rallenta" della v1.2.12 finisce;
  - margine dai muri: correzioni (episodi), gradi chiesti, anticipo; serie ping-pong (lati alternati entro 3 s);
  - sterzate chieste oltre 20 gradi sotto 8 km/h (D055) e mai oltre 20 sopra; il caso albero (10:03, 384-389 s);
  - D059: corse dello sterzo fermate dallo scarto motore/AMT22 (prima) e quante resterebbero ferme con la regola nuova (dopo).
Limite: giro APERTO (le correzioni nuove non cambiano la strada registrata): i numeri valgono come prima/dopo sugli stessi fotogrammi.

Uso: python3 training/virtuale/v1_2_12_guida/rigioca_guida_v1212.py [--json out.json] [--giri 1003,1134,1655,1701]
Uscita: tabella a schermo + asmile-loggers/asmile-001/_maestro_v1_2_12/rigioco_guida.json (fuori da git) + riassunto.json qui accanto.
"""
import argparse, bisect, collections, csv, datetime, json, math, os, re, statistics, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TV = os.path.abspath(os.path.join(QUI, ".."))
ASM = os.path.abspath(os.path.join(TV, "..", ".."))
sys.path.insert(0, TV)
import regole_asmile as RA  # noqa: E402
import guida_v1212 as G  # noqa: E402
from velocita_ruota import velocita_ruota, metri_ruota, M_PER_COUNT  # noqa: E402

LOG = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT_LOCALE = os.path.join(LOG, "_maestro_v1_2_12")
GIRI = {
    "1003": dict(b="100308", s="sensors_20261221_095842.csv", sess="session_20261221_100308", tv0=3877608),
    "1134": dict(b="113427", s="sensors_20261030_180022_6824f070.csv", sess="session_20261221_113424", tv0=239349),
    "1655": dict(b="165551", s="sensors_20261030_180026_62c331eb.csv", sess="session_20261221_165542", tv0=117888),
    "1701": dict(b="170121", s="sensors_20261030_180026_62c331eb.csv", sess="session_20261221_170120", tv0=447734),
}
# tv0 = t_ms del primo fotogramma del video (cercatore.tempi_sessione / tempi_video.py): i "secondi del video" del rapporto partono da li'.
SERVO_FRENA = 24.0          # gradi: oltre la precarica (20) e il morso (23,6) = frenata vera
SERVO_TENUTO = 45.0
PING_S = 3.0
V8 = 8.0 / 3.6
RE_STOP = re.compile(r"STOP a ([\d.]+) m")
RE_GIOCO = re.compile(r"motore ([-+\d.]+) e AMT22 ([-+\d.]+) gradi dalla partenza: oltre il gioco")
RE_VERSO = re.compile(r"VERSO SBAGLIATO: motore ([-+\d.]+) gradi nel verso del comando, AMT22 ([-+\d.]+)")


def jl(p):
    out = []
    for l in open(p):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def ora(tw):
    return datetime.datetime.fromtimestamp(tw).strftime("%H:%M:%S")


def carica(nome, bordo_file=None, sensori=None):
    """un giro: i 4 del 21/12 per nome, o un altro giro col file del registro di bordo e i file dei sensori (fermate_a_zero.json)."""
    if bordo_file is not None:
        GIRI.setdefault(nome, dict(b=None, s=sensori[0], sens_tutti=sensori, sess=None, tv0=None))
    g = GIRI[nome]
    bordo = jl(os.path.join(LOG, "_asmile_bordo", bordo_file or f"asmile_20261221_{g['b']}.jsonl"))
    sp = os.path.join(LOG, "_asmile_bordo", (bordo_file or "").replace("asmile_", "sterzo_")) if bordo_file else \
        os.path.join(LOG, "_asmile_bordo", f"sterzo_20261221_{g['b']}.jsonl")
    sterzo = jl(sp) if os.path.exists(sp) else []
    T0 = next((d["t_ms_reg"] for d in bordo if d.get("cosa") == "sessione"), None)
    if T0 is None:
        T0 = min(d.get("t_ms") or d.get("t_ms_reg") or 10 ** 12 for d in bordo)
    if g.get("tv0") is None:
        g["tv0"] = T0
    T1 = max(d.get("t_ms", 0) for d in bordo)
    v1 = sorted([d for d in bordo if d.get("cosa") == "asmile_v1"], key=lambda d: d["t_ms"])
    ev = [d for d in bordo if d.get("cosa") in ("stretto", "emergenza", "frenata", "pronto", "campione")]
    sens = []
    righe = (x for f in g.get("sens_tutti", [g["s"]]) for x in csv.DictReader(open(os.path.join(LOG, "_sensors", "sensors", f), errors="replace")))
    for x in righe:
        try:
            t = int(float(x["t_ms"]))
        except (TypeError, ValueError):
            continue
        if not (T0 - 3000 <= t <= T1 + 3000):
            continue

        def f(k):
            try:
                return float(x[k])
            except (TypeError, ValueError):
                return None
        sens.append(dict(t=t, wall=x["wall"], deg=f("brake_out_deg") or 0.0, cum=f("enc_wheel_cum"), gz=f("imu_gz_dps")))
    vv = velocita_ruota([r["t"] for r in sens], [r["cum"] for r in sens])
    for r, v in zip(sens, vv):
        r["v"] = v
    sens.sort(key=lambda r: r["t"])
    return dict(nome=nome, T0=T0, TV0=g["tv0"], T1=T1, v1=v1, ev=ev, sterzo=sterzo, sens=sens, ts=[r["t"] for r in sens])


def riga_sens(G_, t):
    i = bisect.bisect_left(G_["ts"], t)
    i = min(max(i, 0), len(G_["ts"]) - 1)
    # la v dell'encoder alla riga piu' vicina con v valida
    for j in (i, i - 1, i + 1, i - 2, i + 2):
        if 0 <= j < len(G_["sens"]) and G_["sens"][j]["v"] is not None:
            return G_["sens"][j]
    return G_["sens"][i]


def dec_da_riga(d):
    m = d.get("motivo") or ""
    dec = dict(azione=d["azione"], regola=d["regola"], motivo=m, decel=d.get("decel") or 0.0, sterzo_lato=d.get("sterzo_lato"),
               sterzo_m=d.get("sterzo_m") or 0.0, sterzo_gradi=d.get("sterzo_gradi"), precarica=bool(d.get("precarica")))
    raw = dec
    if "(tenuta" in m and d["azione"] in G.FRENI:
        dec["tenuta"] = True
        if "| prima: " in m:
            pm = m.split("| prima: ", 1)[1]
            raw = dict(azione="allerta", regola=None, motivo=pm, decel=0.0, sterzo_lato=None, sterzo_m=0.0)
    if m.startswith("tenuta breve") or m.startswith("tenuta laterale"):
        dec["tenuta_lat"] = True
    return dec, raw


TAU_S, RITORNO_S = 1.0, 3.0     # semichiuso: la bici segue lo spostamento chiesto in ~1 s; Daniele la riporta sulla sua linea in ~3 s


def _spost(dec):
    l = dec.get("sterzo_lato") if dec.get("azione") != "emergenza" else None
    return 0.0 if l is None else (1.0 if l == "dx" else -1.0) * float(dec.get("sterzo_m") or 0.0)


SEM_MAESTRO = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/semaforo")


def semaforo_maestro(G_):
    """D069: stato della lampada confermato dal maestro del semaforo (semaforo_maestro.per_guida -> <sess>_guida.jsonl), per t_ms."""
    sess = GIRI.get(G_["nome"], {}).get("sess")
    f = os.path.join(SEM_MAESTRO, f"{sess}_guida.jsonl") if sess else None
    if not f or not os.path.exists(f):
        return []
    return sorted(((d["t_ms"], d["semaforo"]) for d in jl(f)), key=lambda x: x[0])


def rigioca(G_, semichiuso=False):
    """-> lista di fotogrammi: dict(t, ora, v, prima, dopo). semichiuso=True: anello chiuso LEGGERO per lo sterzo: la differenza fra lo
    spostamento chiesto dalla v1.2.12 e quello chiesto dalla v1.2.11 sposta la bici di lato (primo ordine, TAU_S) rispetto alla strada
    registrata, e Daniele la riporta sulla sua linea (RITORNO_S); gli oggetti si vedono spostati di conseguenza. Solo per il ping-pong."""
    mem = G.memoria_nuova()
    out, ks = [], []
    dy, t_prec = 0.0, None
    sems = semaforo_maestro(G_); tsem = [x[0] for x in sems]
    for d in G_["v1"]:
        t = d["t_ms"] / 1000.0
        r = riga_sens(G_, d["t_ms"])
        v = abs(r["v"] or 0.0)                    # il registro di bordo usa |v| (anche in retromarcia, 10:03 386-389 s)
        # curvatura col segno delle regole (+ = gira a destra): -gz / v (controllato sui motivi "(k +0.xx)" del registro di bordo)
        k = -math.radians(r["gz"]) / v if (r["gz"] is not None and v > 1.0) else 0.0
        ks = [(tt, kk) for tt, kk in ks if t - tt <= 1.0] + [(t, k)]
        dec, raw = dec_da_riga(d)
        ten = [o for o in d.get("oggetti") or [] if o.get("tenuto")]
        if semichiuso and dy:
            ten = [dict(o, xr0=o["xr0"] - dy, xr1=o["xr1"] - dy) for o in ten]
        f10 = [o for o in d.get("oggetti") or [] if not o.get("tenuto") and o.get("perche") == "F10"]
        f5 = [o for o in d.get("oggetti") or [] if not o.get("tenuto") and o.get("perche") == "F5"]
        if semichiuso and dy:
            f10 = [dict(o, xr0=o["xr0"] - dy, xr1=o["xr1"] - dy) for o in f10]
            f5 = [dict(o, xr0=o["xr0"] - dy, xr1=o["xr1"] - dy) for o in f5]
        js = bisect.bisect_right(tsem, d["t_ms"]) - 1
        sem_st = dict(sems[js][1], conferme=2) if (js >= 0 and d["t_ms"] - tsem[js] <= 1000) else None   # il maestro: 1 riga/s confermata
        st = dict(t=t, v=v, k=k, semaforo=sem_st, s_ruota=metri_ruota(r["cum"]), k_max_1s=max(abs(kk) for _, kk in ks), tenuti=ten, f10=f10, f5=f5, oggetti_tutti=d.get("oggetti") or [], ferma=d["regola"] == "Z0" or bool(d.get("ferma")),
                  sterzo_ok=True)
        dopo = G.correggi(dict(dec), st, mem, dict(raw))
        if semichiuso:
            dt = 0.0 if t_prec is None else min(t - t_prec, 0.5)
            dy += (_spost(dopo) - _spost(dec)) * dt / TAU_S * (1.0 if v >= 1.0 else 0.0) - dy * dt / RITORNO_S
            dy = max(-0.6, min(0.6, dy))
        t_prec = t
        out.append(dict(t=t, t_ms=d["t_ms"], tv=(d["t_ms"] - G_["TV0"]) / 1000.0, ora=ora(d["t_wall"]), v=v, k=k, prima=dec, dopo=dopo,
                        ogg=st["tenuti"]))
    return out


# ------------------------------------------------------------------------------------------------ misure
# ------------------------------------------------------------------------------------------------ D065: verita' del maestro
DECISIONI = os.path.join(TV, "..", "perception_pipeline", "casi_dubbi", "decisioni_maestro.jsonl")
NEGATIVI = ("non_frenare", "rallentare_non_emergenza", "togliere_giusto")
POSITIVI = ("frenare", "frenata_giusta_persa")
CONFERMATI = ("confermata", "confermata_d067")        # "frenare_ok" = la frenata di Asmile era accettabile: non obbligatoria
# D066: un negativo e' ERRORE solo se stato_prova == "confermata" (valida_decisioni_maestro.py); "probabile" / "da_chiedere" = AVVISO
# (non sono etichette). I casi "frenare" restano obbligatori qualunque sia lo stato (sicurezza).


def decisioni_d065(sess):
    """ultima riga per caso di decisioni_maestro.jsonl (D065) per la sessione: [dict(caso_id, a, b, decisione, motivo, fiducia)]."""
    if not os.path.exists(DECISIONI):
        return []
    last = {}
    for l in open(DECISIONI):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("sessione") == sess and d.get("t_video_s"):
            last[d["caso_id"]] = d
    out = []
    for k, d in last.items():
        c = dict(caso_id=k, a=float(d["t_video_s"][0]), b=float(d["t_video_s"][-1]), decisione=d.get("decisione"),
                 motivo=d.get("motivo"), fiducia=float(d.get("fiducia") or 0.0), stato=d.get("stato_prova"))
        # D067 (Daniele 21/12 ~21:40, pagina gruppi): «bici quasi ferma, in manovra» a 11:34 e 16:55 = NO, li' andava frenato;
        # 11:34 "curva" e 16:55 "l'ostacolo non c'era" = motivo giusto (confermati); 17:01 manovra non chiesto = avviso
        if c["motivo"] == "bici_quasi_ferma_manovra":
            if sess.endswith(("113424", "165542")):
                c.update(decisione="frenare", stato="confermata_d067")
            else:
                c["stato"] = "da_chiedere"
        elif (c["motivo"] == "curva_ostacolo_esce_dal_corridoio_vero" and sess.endswith("113424")) or \
                (c["motivo"] == "ostacolo_che_non_c_era" and sess.endswith("165542")):
            c["stato"] = "confermata"
        out.append(c)
    # D067 risposte puntuali (id 3000011-3000042, mappa in dubbi_altri.py / dubbi_muri.py)
    for (s_, a, b, dec, mot) in D067_CASI:
        if sess.endswith(s_):
            out.append(dict(caso_id=mot, a=a, b=b, decisione=dec, motivo=mot, fiducia=1.0, stato="confermata"))
    return out


D067_CASI = [
    # Daniele: «niente, ho rallentato per verificare» (strisce), «qui nessuno stop ... la macchina era gia' passata»
    ("100308", 881.0, 886.0, "non_frenare", "d067_3000011_strisce_883"),
    ("100308", 1107.0, 1111.0, "non_frenare", "d067_3000016_nessuno_stop_1109"),
    # muri: 3000032 «distanza giusta, non bisognava frenare, sterzavo in curva a sx»; 3000033 «nessun muro: auto a dx, cordolino»
    ("100308", 105.0, 106.0, "non_frenare", "d067_3000032_curva_sx_105"),
    ("100308", 486.5, 488.0, "non_frenare", "d067_3000033_cordolino_487"),
    # «andava frenato» / persone che entrano / frenata per la persona (tenerla)
    ("100308", 1012.6, 1015.1, "frenare", "d067_3000034_persone_entrano_1014"),
    ("100308", 1073.3, 1075.8, "frenare", "d067_3000035_persona_1075"),
    ("113424", 9.6, 12.1, "frenare", "d067_3000036_muro_11"),
    ("170120", 53.4, 55.9, "frenare", "d067_3000041_cancello_55"),
    ("170120", 70.2, 72.7, "frenare", "d067_3000042_muro_72"),
    # "libero" che erano muri (3000018-20): ostacolo vero dentro il corridoio = frenare (o sterzare via: vedi test)
    ("113424", 203.5, 206.5, "frenare", "d067_3000018_muretto_206"),
    ("165542", 189.5, 192.0, "frenare", "d067_3000019_muro_letto_persona_191"),
    ("170120", 49.5, 52.5, "frenare", "d067_3000020_muri_50"),
    # maestro 21/12 sera (percorso vero dopo le fermate): 11:34 a 596 s era da FRENARE (prova Daniele); oggi frena gia' con E1 da 595,9 s
    ("113424", 595.6, 597.0, "frenare", "maestro_596_frenare"),
    # D069: ripartiti col verde, la L1 frena per le strisce subito dopo la linea (quasi tamponati): NON frenare
    ("100308", 829.5, 832.5, "non_frenare", "d069_evento_verde_strisce"),
    # D070 (Daniele 21/12 22:53-23:01): auto contro nel vicolo, Persona che cammina verso la bici, auto in retromarcia = FRENARE
    ("113424", 544.0, 548.5, "frenare", "d070_auto_contro_vicolo"),
    ("165542", 287.0, 290.5, "frenare", "d070_persona_verso_la_bici"),
    ("100308", 984.0, 995.5, "frenare", "d070_auto_retromarcia"),
    # D070 "Daniele frena, Asmile no" e stop 129 s: frenate dovute che oggi NESSUNA regola chiede (mancano vista/classe): restano "mancati"
    ("113424", 447.0, 449.5, "frenare", "d070_ostacolo_davanti_da_vedere"),
    ("113424", 318.0, 320.5, "frenare", "d070_muro_letto_veicolo"),
    ("165542", 50.5, 52.5, "frenare", "d070_incrocio_stop"),
    ("100308", 127.5, 131.0, "frenare", "d070_stop_129"),
]


def in_negativo(tv, negs, marg=0.2):
    return any(n["a"] - marg <= tv <= n["b"] + marg for n in negs)


def misura_d065(G_, fot):
    """per ogni caso deciso dal maestro: la guida frena nella finestra? negativo frenato = errore (fiducia >= 0,65) o avviso;
    positivo (frenare) non frenato = frenata giusta persa."""
    cas = decisioni_d065(GIRI[G_["nome"]]["sess"])
    out = dict(negativi=0, negativi_frenati_prima=0, negativi_frenati_dopo=0, errori_dopo=[], avvisi_dopo=[], positivi=0, positivi_persi=[],
               per_motivo={}, confermati=0, confermati_frenati_prima=0, confermati_frenati_dopo=0, probabili=0,
               probabili_frenati_prima=0, probabili_frenati_dopo=0)
    for c in cas:
        sub = [f for f in fot if c["a"] - 0.2 <= f["tv"] <= c["b"] + 0.2]
        if c["decisione"] in NEGATIVI and c.get("stato") in CONFERMATI and sub and \
                c["motivo"] == "curva_ostacolo_esce_dal_corridoio_vero" and max(f["v"] for f in sub) < G.G["D065_V_MANOVRA"]:
            # D067 in contraddizione: "curva" confermato (non frenare) ma la bici e' sotto 5 km/h, dove «li' andava frenato»: dubbio
            c = dict(c, stato="conflitto_d067")
        fp = [f for f in sub if frena(f["prima"])]
        fd = [f for f in sub if frena(f["dopo"])]
        if c["decisione"] in NEGATIVI:
            out["negativi"] += 1
            out["negativi_frenati_prima"] += bool(fp)
            out["negativi_frenati_dopo"] += bool(fd)
            conf = c.get("stato") in CONFERMATI
            q = "confermati" if conf else "probabili"
            out[q] += 1; out[q + "_frenati_prima"] += bool(fp); out[q + "_frenati_dopo"] += bool(fd)
            pm = out["per_motivo"].setdefault(c["motivo"], [0, 0, 0])
            pm[0] += 1; pm[1] += bool(fp); pm[2] += bool(fd)
            if fd:
                r = dict(caso=c["caso_id"], tv=round(c["a"], 1), motivo=c["motivo"], fiducia=c["fiducia"],
                         regole=sorted({f["dopo"]["regola"] for f in fd}), esempio=fd[0]["dopo"]["motivo"][:110])
                r["stato"] = c.get("stato")
                (out["errori_dopo"] if conf else out["avvisi_dopo"]).append(r)
        elif c["decisione"] in POSITIVI:
            out["positivi"] += 1
            # la signora: caso a 93,2 s (tempi dell'ombra del freno), SG frena da 95,6 s: finestra +3 s solo per i casi D064 del maestro
            dopo_s = 3.0 if c["motivo"] == "frenata_giusta_D064" else 1.0
            win = [f for f in fot if c["a"] - 1.0 <= f["tv"] <= c["b"] + dopo_s]
            if not fd and not any(frena(f["dopo"]) for f in win):
                r = dict(caso=c["caso_id"], tv=c["a"], motivo=c["motivo"])
                # persa = la v1.2.11 frenava e la v1.2.12 no; mancata = non frenava nessuna delle due (serve vista/regola nuova)
                (out["positivi_persi"] if any(frena(f["prima"]) for f in win) else out.setdefault("positivi_mancati", [])).append(r)
    return out


def episodi(fot, chi, pred, gap=0.6):
    eps, cur = [], None
    for f in fot:
        if pred(f[chi]):
            if cur and f["t"] - cur["t1"] <= gap:
                cur["t1"] = f["t"]; cur["fot"].append(f)
            else:
                cur = dict(t0=f["t"], t1=f["t"], fot=[f]); eps.append(cur)
    return eps


def frena(dec):
    return dec.get("azione") in G.FRENI


def sovrapposto(e, eps, marg=0.5):
    return any(x["t0"] - marg <= e["t1"] and e["t0"] - marg <= x["t1"] for x in eps)


def perche_evitabile(e, fot):
    """episodio di frenata chiesto dalla v1.2.11 per un ostacolo fisso: perche' e' evitabile (o None)."""
    d0 = e["fot"][0]["prima"]
    if any(G.giusta(f["prima"], f["v"], f["k"]) for f in e["fot"]):
        return None
    c = G.classe_causa(d0["motivo"])
    vicini = [f for f in fot if e["t0"] - 0.6 <= f["t"] <= e["t1"] + 0.6 and not frena(f["prima"])]
    if any(G.passa(f["prima"]) for f in vicini) or any("causa sparita" in f["prima"]["motivo"] for f in e["fot"]):
        return f"{c or d0['regola']}: nello stesso tratto le regole dicevano che il corridoio passa (muro accanto/curva)"
    if d0.get("regola") == "X1":
        return "X1: persona sulle strisce"
    return None


def misura_frenate(G_, fot):
    pre = episodi(fot, "prima", frena)
    dop = episodi(fot, "dopo", frena)
    negs = [c for c in decisioni_d065(GIRI[G_["nome"]]["sess"]) if c["decisione"] in NEGATIVI]
    righe, perse, nuove, d072_fatte = [], [], [], []
    for e in pre:
        f0 = e["fot"][0]
        # D065: una frenata dentro un negativo deciso dal maestro NON e' giusta (anche se la regola e' di quelle "giuste")
        giu = any(G.giusta(f["prima"], f["v"], f["k"]) and not in_negativo(f["tv"], negs) for f in e["fot"])
        resta = sovrapposto(e, dop)
        ev = perche_evitabile(e, fot)
        dopo_mot = None
        if not resta:
            cand = [f["dopo"]["motivo"] for f in e["fot"] if not frena(f["dopo"])]
            dopo_mot = cand[0][:140] if cand else None
        if giu and not resta and all(f["dopo"].get("d072_fatto") for f in e["fot"] if frena(f["prima"])):
            # D072/D062: la stessa linea dove la bici si e' gia' fermata (entro 1 m) richiesta di nuovo alla ripartenza: rallentamento inutile
            d072_fatte.append(dict(ora=f0["ora"], tv=round(f0["tv"], 1), regola=f0["prima"]["regola"], motivo=f0["prima"]["motivo"][:120]))
        elif giu and not resta:
            perse.append(dict(ora=f0["ora"], tv=round(f0["tv"], 1), regola=f0["prima"]["regola"], motivo=f0["prima"]["motivo"][:120]))
        righe.append(dict(ora=f0["ora"], tv=round(f0["tv"], 1), durata=round(e["t1"] - e["t0"], 1), regola=f0["prima"]["regola"],
                          motivo=f0["prima"]["motivo"][:120], giusta=giu, evitabile=ev, resta=resta, dopo=dopo_mot, v_kmh=round(f0["v"] * 3.6, 1)))
    for e in dop:
        if not sovrapposto(e, pre):
            f0 = e["fot"][0]
            nuove.append(dict(ora=f0["ora"], tv=round(f0["tv"], 1), regola=f0["dopo"]["regola"], motivo=f0["dopo"]["motivo"][:140],
                              v_kmh=round(f0["v"] * 3.6, 1)))
    sg = [e for e in dop if any(f["dopo"].get("regola") == "SG" and f["dopo"].get("v_obiettivo_min") for f in e["fot"])]
    sg_tot = [e for e in pre if any(f["prima"].get("regola") == "SG" for f in e["fot"])]
    return dict(sg_episodi=len(sg_tot), sg_segue_non_fino_a_fermi=len(sg), prima=len(pre), dopo=len(dop), giuste=sum(r["giusta"] for r in righe), evitabili=sum(bool(r["evitabile"]) for r in righe),
                tolte=sum(not r["resta"] for r in righe), tolte_evitabili=sum((not r["resta"]) and bool(r["evitabile"]) for r in righe),
                giuste_perse=perse, nuove=nuove, episodi=righe, stop_gia_fatti_d072=d072_fatte)


def misura_servo(G_, fot):
    """frenate VERE del servo con la regola che il limiter eseguiva (ultima riga asmile_comando_freno) e il 'perche'' di avoid vecchio."""
    bordo_cmd = []
    for d in jl(os.path.join(LOG, "_asmile_bordo", f"asmile_20261221_{GIRI[G_['nome']]['b']}.jsonl")):
        if d.get("cosa") == "asmile_comando_freno":
            bordo_cmd.append((d["t_ms"], d.get("livello") if d.get("scritto") else None, d.get("regola")))
    tc = [c[0] for c in bordo_cmd]
    eps, cur = [], None
    for r in G_["sens"]:
        if not (G_["T0"] <= r["t"] <= G_["T1"]):
            continue
        if r["deg"] > 8.0:
            if cur and r["t"] - cur["t1"] < 1500:
                cur["t1"] = r["t"]; cur["max"] = max(cur["max"], r["deg"]); cur["n45"] += r["deg"] >= SERVO_TENUTO
            else:
                cur = dict(t0=r["t"], t1=r["t"], max=r["deg"], n45=int(r["deg"] >= SERVO_TENUTO)); eps.append(cur)
    vere = [e for e in eps if e["max"] > SERVO_FRENA]
    regole = collections.Counter()
    avoid_vecchio = 0
    for e in vere:
        i = bisect.bisect_right(tc, e["t0"] + 200) - 1
        lv = [c for c in bordo_cmd[max(i - 3, 0): i + 1] if c[1]]
        regole[lv[-1][2] if lv else "precarica/limite"] += 1
        evv = [x for x in G_["ev"] if e["t0"] - 1200 <= x["t_ms"] <= e["t0"] + 300 and x["cosa"] in ("stretto", "emergenza", "frenata")]
        if evv and evv[-1]["cosa"] in ("stretto", "emergenza"):
            avoid_vecchio += 1
    return dict(episodi_oltre_8=len(eps), solo_precarica=len(eps) - len(vere), frenate_vere=len(vere),
                tenute_45=sum(e["n45"] > 0 for e in vere), regole=dict(regole.most_common()),
                con_evento_avoid_stretto_emergenza=avoid_vecchio)


def misura_stop(G_, fot):
    """D062: per ogni linea di STOP vista (regola L1) -> dove si ferma la bici rispetto alla linea (encoder ruota dall'ultima misura della
    linea), decelerazione media dall'inizio della frenata a fermi, ripartenza (s da fermi a 1,5 m/s) e rallentamenti/frenate L1 chiesti
    nei 8 s dopo la ripartenza (inutili: la linea e' gia' fatta). Dopo (v1.2.12): dove finisce il rallenta della linea (v minima 1,2 m/s)
    e quante richieste L1 restano dopo la ripartenza."""
    eps = episodi(fot, "prima", lambda d: d.get("regola") == "L1", gap=1.5)
    out = []
    for e in eps:
        ult = [f for f in e["fot"] if RE_STOP.search(f["prima"]["motivo"])]
        if not ult:
            continue
        fu = ult[-1]
        d_lin = float(RE_STOP.search(fu["prima"]["motivo"]).group(1))
        i0 = bisect.bisect_left(G_["ts"], fu["t_ms"])
        c0 = G_["sens"][i0]["cum"]
        ferma = None
        for r in G_["sens"][i0: i0 + 1200]:
            if r["t"] - fu["t_ms"] > 8000:
                break
            if r["v"] is not None and abs(r["v"]) < 0.1:
                ferma = r; break
        dist = None if ferma is None or c0 is None or ferma["cum"] is None else round(d_lin - (ferma["cum"] - c0) * M_PER_COUNT, 2)
        f0 = e["fot"][0]
        dec_media = None
        if ferma is not None and f0["v"] > 0.3:
            dec_media = round(f0["v"] / max((ferma["t"] - f0["t_ms"]) / 1000.0, 0.1), 2)
        rip, dopo_rip_prima, dopo_rip_dopo = None, None, None
        if ferma is not None:
            j = bisect.bisect_left(G_["ts"], ferma["t"])
            t_rip = next((r["t"] for r in G_["sens"][j: j + 3000] if r["v"] is not None and abs(r["v"]) >= 1.5), None)
            if t_rip is not None:
                rip = round((t_rip - ferma["t"]) / 1000.0, 1)
                fin = [f for f in fot if t_rip <= f["t_ms"] <= t_rip + 8000]
                dopo_rip_prima = sum(1 for f in fin if f["prima"].get("regola") == "L1" and f["prima"]["azione"] in G.FRENI_E_RALL)
                dopo_rip_dopo = sum(1 for f in fin if f["dopo"].get("regola") == "L1" and f["dopo"]["azione"] in G.FRENI_E_RALL)
        fine_rall = next((f for f in e["fot"] if f["dopo"].get("azione") != "rallenta" and f["prima"]["azione"] == "rallenta"), None)
        d_fine = None
        if fine_rall is not None and RE_STOP.search(fine_rall["prima"]["motivo"]):
            d_fine = float(RE_STOP.search(fine_rall["prima"]["motivo"]).group(1))
        m0 = RE_STOP.search(f0["prima"]["motivo"])
        out.append(dict(ora=f0["ora"], tv=round(f0["tv"], 1), d_prima_vista=float(m0.group(1)) if m0 else None,
                        azioni="".join(sorted({f["prima"]["azione"][0] for f in e["fot"]})),
                        fermata=ferma is not None, distanza_linea_ferma_m=dist, decel_media_ms2=dec_media, ripartenza_s=rip,
                        L1_dopo_ripartenza_prima=dopo_rip_prima, L1_dopo_ripartenza_dopo=dopo_rip_dopo,
                        v1212_rallenta_finisce_a_m=d_fine, v_obiettivo_v1211_kmh=round(max(0.0, f0["v"] - 1.4) * 3.6, 1),
                        v_iniziale_kmh=round(f0["v"] * 3.6, 1)))
    return out


def lato_sterzo(dec):
    return dec.get("sterzo_lato") if dec.get("azione") != "emergenza" else None


def corse(fot, chi, gap=0.45):
    """sequenza di correzioni (lato costante, buchi <= 0,45 s)."""
    out, cur = [], None
    for f in fot:
        l = lato_sterzo(f[chi])
        if l is None:
            continue
        if cur and cur["lato"] == l and f["t"] - cur["t1"] <= gap:
            cur["t1"] = f["t"]; cur["fot"].append(f)
        else:
            cur = dict(lato=l, t0=f["t"], t1=f["t"], fot=[f]); out.append(cur)
    return out


def ping_pong(cs):
    """serie di >= 3 correzioni a lato alternato, ognuna che parte entro 3 s dalla partenza della precedente (D060: «corse a lato
    alternato in meno di 3 s»)."""
    serie, cur = [], [cs[0]] if cs else []
    for a, b in zip(cs, cs[1:]):
        if b["lato"] != a["lato"] and b["t0"] - a["t0"] <= PING_S:
            cur.append(b)
        else:
            if len(cur) >= 3:
                serie.append(cur)
            cur = [b]
    if len(cur) >= 3:
        serie.append(cur)
    return serie


def misura_sterzo(G_, fot):
    res = {}
    for chi in ("prima", "dopo"):
        cs = corse(fot, chi)
        marg = [c for c in cs if any(f[chi].get("regola") in ("S8", "CC", "B1") or f[chi].get("d058") for f in c["fot"])]
        g = [f[chi].get("sterzo_gradi") for c in marg for f in c["fot"] if f[chi].get("sterzo_gradi")]
        pp = ping_pong(cs)
        oltre20_lento = sum(1 for f in fot if (f[chi].get("sterzo_gradi") or 0) > 20.0 and f["v"] < V8)
        oltre20_veloce = sum(1 for f in fot if (f[chi].get("sterzo_gradi") or 0) > 20.0 + 1e-6 and f["v"] >= V8)
        res[chi] = dict(correzioni=len(cs), correzioni_margine=len(marg), gradi_p50=round(statistics.median(g), 1) if g else None,
                        gradi_p90=round(sorted(g)[int(0.9 * (len(g) - 1))], 1) if g else None,
                        gradi_12_o_piu=round(sum(x >= 11.9 for x in g) / len(g), 2) if g else None,
                        ping_pong_serie=len(pp), ping_pong_cambi=sum(len(s) - 1 for s in pp),
                        ping_pong=[dict(da=round(s[0]["fot"][0]["tv"], 1), a=round(s[-1]["fot"][-1]["tv"], 1), lati="".join(c["lato"][0] for c in s)) for s in pp],
                        oltre_20_sotto_8kmh=oltre20_lento, oltre_20_sopra_8kmh=oltre20_veloce)
    # anticipo: correzioni di margine dopo che partono prima di quelle della v1.2.11 (stesso lato, entro 2 s)
    pre = [c for c in corse(fot, "prima") if any(f["prima"].get("regola") in ("S8", "CC", "B1") for f in c["fot"])]
    dop = [c for c in corse(fot, "dopo") if any(f["dopo"].get("d058") for f in c["fot"])]
    ant = []
    for c in pre:
        m = [d for d in dop if d["lato"] == c["lato"] and c["t0"] - 2.0 <= d["t0"] <= c["t0"] + 0.5]
        if m:
            ant.append(round(c["t0"] - min(d["t0"] for d in m), 2))
    res["anticipo_s_p50"] = round(statistics.median(ant), 2) if ant else None
    res["anticipo_n_prima"] = sum(a > 0.05 for a in ant)
    res["prima_da_lontano"] = sum(1 for f in fot if "D058 prima" in (f["dopo"].get("motivo") or ""))
    return res


def finestra_pp(fot, a, b):
    out = {}
    for chi in ("prima", "dopo"):
        sub = [f for f in fot if a <= f["tv"] <= b]
        cs = corse(sub, chi)
        out[chi] = dict(cambi_lato=sum(1 for x, y in zip(cs, cs[1:]) if x["lato"] != y["lato"] and y["t0"] - x["t0"] <= PING_S),
                        lati="".join(c["lato"][0] for c in cs), serie=len(ping_pong(cs)))
    return out


def misura_d059(G_):
    gioco = verso = resta_gioco = resta_verso = contro = 0
    for d in G_["sterzo"]:
        if d.get("cosa") != "sterzo_attuazione" or d.get("esito") != "STOP":
            continue
        m = d.get("motivo") or ""
        a = RE_GIOCO.search(m)
        if a:
            gioco += 1
            mot, amt = float(a.group(1)), float(a.group(2))
            if mot * amt < 0 and abs(amt) > 4.0:                  # manubrio dalla parte opposta oltre 4 gradi (si allontana: presunto)
                resta_gioco += 1
            continue
        b = RE_VERSO.search(m)
        if b:
            verso += 1
            if abs(float(b.group(2))) > 4.0:
                resta_verso += 1
        elif "contro il comando" in m:
            contro += 1
    return dict(stop_gioco=gioco, stop_verso_amt=verso, stop_motore_contro_comando=contro,
                dopo_stop_gioco=resta_gioco, dopo_stop_verso=resta_verso + 0, dopo_stop_motore_contro=contro)


def albero(fot):
    sub = [f for f in fot if 384.0 <= f["tv"] <= 390.0]
    return dict(prima_frena=any(frena(f["prima"]) for f in sub), dopo_frena=any(frena(f["dopo"]) for f in sub),
                dopo_regole=sorted({f["dopo"]["regola"] for f in sub if frena(f["dopo"])}),
                dopo_primo=next((dict(tv=round(f["tv"], 2), motivo=f["dopo"]["motivo"][:150]) for f in sub
                                 if frena(f["dopo"])), None))


# ------------------------------------------------------------------------------------------------ D072: dove si FERMEREBBE (giro chiuso, modello)
# Le 11 fermate della tabella D062 (RAPPORTO.md): giro, secondo del video della prima L1. 10:03 743 s e' la FRECCIA a terra (D064.5:
# «la prima e' una freccia»): non e' uno stop, la deve togliere la vista (comparto 1); qui si misura solo dove si fermerebbe.
FERMATE_D062 = [("1003", 226.6), ("1003", 337.0), ("1003", 576.7), ("1003", 712.4), ("1003", 743.0), ("1003", 751.3), ("1003", 1022.7),
                ("1134", 202.4), ("1134", 209.4), ("1134", 284.7), ("1134", 291.5)]
FRECCE_D064 = {("1003", 743.0)}
# modello del freno di rigioca_stop_v1_2_11.ferma() (tarato sui due STOP veri della notte 19/12): latenza 1,2 s a freno aperto, 0,5 s con
# la pre-carica, 0,25 s con la pinza gia' in contatto; rampa (servo 50 gradi/s) ~3 m/s3. Il limiter: richiesta come asmile/guida.richiesta_v1
# (frena finche' v scende a v_obiettivo con a_voluta; stop_linea: v_obiettivo 0, a >= 0,5; rallenta: v_obiettivo max(v - 1,4, minima), a >= 0,3).
LAT_APERTO, LAT_PRE, LAT_CONTATTO, JERK = 1.2, 0.5, 0.25, 3.0
ROTOLA = 0.05     # m/s2: la bici a ruota libera rallenta da sola (rotolamento; senza, a 0,1 m/s rotolerebbe per sempre)


def caso_fermata(G_, fot, tv0):
    """dal registro di bordo: la prima L1 dell'episodio a tv0, la velocita' (encoder ruota), il freno (servo) e le viste della linea
    (strada fatta dall'encoder + distanza) -> dict(v0, d0, s_linea, viste=[(d, errore della stima)], d_min, pre, vero_m)."""
    eps = episodi(fot, "prima", lambda d: d.get("regola") == "L1", gap=1.5)
    e = min(eps, key=lambda e: abs(e["fot"][0]["tv"] - tv0))
    f0 = e["fot"][0]
    r0 = riga_sens(G_, f0["t_ms"])
    s0 = metri_ruota(r0["cum"])
    viste = []
    for f in e["fot"]:
        m = RE_STOP.search(f["prima"]["motivo"])
        r = riga_sens(G_, f["t_ms"])
        if m and r["cum"] is not None:
            d = float(m.group(1)); viste.append((d, metri_ruota(r["cum"]) - s0 + d))
    dmin = min(d for d, _ in viste)
    vic = sorted(x for d, x in viste if d <= dmin + G.G["PF_STIMA_VICINE"])
    s_lin = statistics.median(vic)
    vero = next((s_["distanza_linea_ferma_m"] for s_ in misura_stop(G_, fot) if abs(s_["tv"] - f0["tv"]) < 0.05), None)
    return dict(giro=G_["nome"], tv=round(f0["tv"], 1), v0=f0["v"], d0=viste[0][0], s_linea=round(s_lin, 2), d_min=dmin,
                viste=[(d, round(x - s_lin, 2)) for d, x in viste], pre=r0["deg"] >= 15.0, vero_m=vero,
                freccia=(G_["nome"], round(tv0, 1)) in FRECCE_D064)


def _l1_v1211(v, d, frenando):
    """la L1 di bordo (regole_asmile.decidi, v1.2.11): stessa formula e soglie."""
    P = RA.P
    if d is None or v <= 0.3:
        return dict(azione="niente", regola="-", motivo="libero", decel=0.0)
    a = RA.a_necessaria(v, d - P["D_RES_STOP"], P["T_LAT_STOP"])
    if a >= P["A_INIZIO"]:
        return dict(azione="stop_linea", regola="L1", motivo=f"STOP a {d:.1f} m: decel {min(a, P['A_PICCO']):.2f}", decel=min(a, P["A_PICCO"]))
    if d <= P["STOP_RALL_D"] and a >= (P["STOP_RALL_A_TIENI"] if frenando else P["STOP_RALL_A_MIN"]):
        return dict(azione="rallenta", regola="L1", motivo=f"STOP a {d:.1f} m: rallenta (decel necessaria {a:.2f} < {P['A_INIZIO']:.2f})",
                    decel=P["STOP_RALL_A"])
    return dict(azione="niente", regola="-", motivo="libero", decel=0.0)


def richiesta(dec, v):
    """come asmile/guida.richiesta_v1 (bordo v1.2.12): -> (v_obiettivo, a_voluta, precarica) o (None, None, pre)."""
    az, a = dec.get("azione"), dec.get("decel") or 0.0
    pre = az in ("rallenta", "frena_dolce", "stop_linea", "emergenza") or bool(dec.get("precarica"))
    vmin = dec.get("v_obiettivo_min")
    vmin = float(vmin) if isinstance(vmin, (int, float)) and vmin > 0 else 0.0
    if az == "emergenza":
        return 0.0, max(a, 1.5), pre
    if az in ("frena_dolce", "stop_linea"):
        return (vmin if az == "frena_dolce" else 0.0), max(a, 0.5), pre
    if az == "rallenta":
        return max(0.0, v - 1.4, vmin), max(a, 0.3), pre
    return None, None, pre


def simula_fermata(c, versione="d072", pedala=False, errore=0.0, dt=0.05, passo=0.2):
    """giro CHIUSO col modello del freno: la bici parte a v0 con la linea a s_linea (dalle viste vicine), la vista da' la linea con l'errore
    misurato sul giro (per distanza) finche' la linea e' sopra d_min (poi sparisce sotto la bici) + `errore` (m, piu' lontana); a bordo la
    memoria di asmile_nuovo la porta avanti con l'odometro. versione: 'v1211' (la L1 di bordo da sola) | 'v1212' (+ guida del 21/12, senza
    D072) | 'd072'. pedala: col freno aperto e sotto 1 m/s Daniele pedala piano (+0,4 m/s2, come a 10:03 230-232 s e 716-718 s).
    -> dict(muso_m (> 0 = prima della linea), ruota_m, decel_max, decel_media, t_s, frenate)."""
    v, x, t = c["v0"], 0.0, 0.0
    coda, a_att, tgt, pre_on = [], 0.0, 0.0, c["pre"]
    mem, mem_d, t_dec, frenando = G.memoria_nuova(), None, -1.0, False
    G.G["PF"] = versione == "d072"
    viste = sorted(c["viste"])
    a_max, t_freno0, v_freno0, frenato, n_freni, att_prec = 0.0, None, None, False, 0, False
    try:
        while t < 40.0 and x < c["s_linea"] + 4.0:
            if t - t_dec >= passo - 1e-9:
                dtd = 0.0 if t_dec < 0 else t - t_dec
                t_dec = t
                d_vero = c["s_linea"] - x
                vista = None
                if d_vero >= c["d_min"] - 0.05:
                    err = min(viste, key=lambda q: abs(q[0] - d_vero))[1] if viste else 0.0
                    vista = d_vero + err + errore
                if mem_d is not None:
                    mem_d -= v * dtd
                    if mem_d <= 0.0:
                        mem_d = None
                if vista is not None:
                    mem_d = vista
                dec = _l1_v1211(v, mem_d, frenando)
                if versione != "v1211":
                    st = dict(t=t, v=v, k=0.0, tenuti=[], ferma=False, sterzo_ok=True, s_ruota=x, a_mis=a_att, frenando=frenando)
                    dec = G.correggi(dict(dec), st, mem, dict(dec))
                vo, av, pre = richiesta(dec, v)
                frenando = dec.get("azione") in ("rallenta", "stop_linea", "frena_dolce", "emergenza")
                lat = LAT_CONTATTO if a_att > 0.05 else (LAT_PRE if pre_on else LAT_APERTO)
                coda.append((t + lat, vo, av))
                pre_on = pre
            dovuti = [q for q in coda if q[0] <= t]
            if dovuti:
                _, vo_e, av_e = max(dovuti, key=lambda q: q[0])
                coda = [q for q in coda if q[0] > t]
                cur = (vo_e, av_e)
            elif t == 0.0:
                cur = (None, None)
            vo_e, av_e = cur
            tgt = av_e if (vo_e is not None and v > vo_e + 0.02) else 0.0
            a_att += max(-JERK * dt, min(JERK * dt, tgt - a_att))
            a_att = max(a_att, 0.0)
            if a_att > 0.05:
                if t_freno0 is None:
                    t_freno0, v_freno0 = t, v
                frenato = True
                n_freni += not att_prec
            att_prec = a_att > 0.05
            a_max = max(a_max, a_att)
            acc = -a_att + (0.4 if (pedala and a_att <= 0.05 and v < 1.0) else (-ROTOLA if a_att <= 0.05 else 0.0))
            v = max(0.0, v + acc * dt)
            x += v * dt
            t += dt
            if frenato and v <= 0.02:
                break
    finally:
        G.G["PF"] = True
    muso = c["s_linea"] - x
    return dict(muso_m=round(muso, 2), ruota_m=round(muso + G.G["PF_RUOTA_DIETRO_MUSO"], 2), decel_max=round(a_max, 2),
                decel_media=None if t_freno0 is None else round(v_freno0 / max(t - t_freno0, 0.1), 2), t_s=round(t, 1),
                frenate=n_freni, fermo=v <= 0.02)


def fermata_minima(c, dt=0.05):
    """il meglio possibile entro il picco di Daniele: freno chiesto a 1,6 m/s2 dalla prima vista (stesso modello, stessa pre-carica) ->
    ruota anteriore (m prima della linea). < 0 = nessuna regola di guida puo' fermarsi prima della linea: la linea va vista prima."""
    v, x, t, a_att = c["v0"], 0.0, 0.0, 0.0
    t_eff = min(LAT_APERTO, (passo := 0.2) + LAT_PRE) if not c["pre"] else LAT_PRE
    while v > 0.0 and t < 20.0:
        tgt = RA.P["A_PICCO"] if t >= t_eff else 0.0
        a_att += max(-JERK * dt, min(JERK * dt, tgt - a_att))
        v = max(0.0, v - a_att * dt); x += v * dt; t += dt
    return round(c["s_linea"] - x + G.G["PF_RUOTA_DIETRO_MUSO"], 2)


def fermate_d072(giri_caricati):
    """le 11 fermate della tabella D062: vero (bordo v1.2.11) e modello (v1.2.11, v1.2.12 del 21/12, D072; anche con Daniele che pedala
    e con la linea vista 0,3 m piu' lontana/vicina)."""
    out = []
    for g, tv in FERMATE_D062:
        G_, fot = giri_caricati[g]
        c = caso_fermata(G_, fot, tv)
        r = dict(giro=g, tv=c["tv"], v0_kmh=round(c["v0"] * 3.6, 1), d0=c["d0"], d_min=c["d_min"], vero_m=c["vero_m"], freccia=c["freccia"],
                 meglio_possibile_m=fermata_minima(c))
        for ver in ("v1211", "v1212", "d072"):
            for ped in (False, True):
                r[f"{ver}{'_pedala' if ped else ''}"] = simula_fermata(c, ver, pedala=ped)
        r["d072_err+0.3"] = simula_fermata(c, "d072", errore=0.3)
        r["d072_err-0.3"] = simula_fermata(c, "d072", errore=-0.3)
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--giri", default="1003,1134,1655,1701")
    ap.add_argument("--json", default=os.path.join(OUT_LOCALE, "rigioco_guida.json"))
    a = ap.parse_args()
    tutto, riass, _caricati = {}, {}, {}
    for nome in a.giri.split(","):
        G_ = carica(nome)
        fot = rigioca(G_)
        _caricati[nome] = (G_, fot)
        fsc = rigioca(G_, semichiuso=True)
        r = dict(d065=misura_d065(G_, fot), semichiuso=dict(ping_pong=len(ping_pong(corse(fsc, "dopo"))), discesa=finestra_pp(fsc, 37.0, 49.0)["dopo"]),fotogrammi=len(fot), minuti=round((G_["T1"] - G_["T0"]) / 60000.0, 1), frenate=misura_frenate(G_, fot), servo=misura_servo(G_, fot),
                 stop=misura_stop(G_, fot), sterzo=misura_sterzo(G_, fot), d059=misura_d059(G_))
        if nome == "1003":
            r["albero"] = albero(fot)
        if nome == "1655":
            r["discesa_37_49"] = finestra_pp(fot, 37.0, 49.0)
        tutto[nome] = r
        fr, sv, sz = r["frenate"], r["servo"], r["sterzo"]
        dd = r["d065"]
        riass[nome] = dict(d065=dict(confermati=(dd["confermati"], dd["confermati_frenati_prima"], dd["confermati_frenati_dopo"]),
                                     probabili=(dd["probabili"], dd["probabili_frenati_prima"], dd["probabili_frenati_dopo"]), negativi=dd["negativi"], frenati_prima=dd["negativi_frenati_prima"], frenati_dopo=dd["negativi_frenati_dopo"],
                                     errori=len(dd["errori_dopo"]), avvisi=len(dd["avvisi_dopo"]), positivi=dd["positivi"],
                                     positivi_persi=len(dd["positivi_persi"]), positivi_mancati=[(m["tv"], m["motivo"]) for m in dd.get("positivi_mancati", [])],
                                     per_motivo=dd["per_motivo"]), minuti=r["minuti"], servo_frenate_vere=sv["frenate_vere"], servo_tenute_45=sv["tenute_45"],
                           richieste_prima=fr["prima"], richieste_dopo=fr["dopo"], giuste=fr["giuste"], evitabili=fr["evitabili"],
                           tolte=fr["tolte"], tolte_evitabili=fr["tolte_evitabili"], sg=(fr["sg_episodi"], fr["sg_segue_non_fino_a_fermi"]),
                           servo=sv, giuste_perse=len(fr["giuste_perse"]), nuove=len(fr["nuove"]),
                           stop=[(s["ora"], s["tv"], s["azioni"], s["distanza_linea_ferma_m"], s["decel_media_ms2"], s["ripartenza_s"],
                                  s["L1_dopo_ripartenza_prima"], s["L1_dopo_ripartenza_dopo"], s["v1212_rallenta_finisce_a_m"]) for s in r["stop"]],
                           margine=dict(prima=(sz["prima"]["correzioni_margine"], sz["prima"]["gradi_p50"], sz["prima"]["gradi_12_o_piu"]),
                                        dopo=(sz["dopo"]["correzioni_margine"], sz["dopo"]["gradi_p50"], sz["dopo"]["gradi_12_o_piu"]),
                                        anticipo_s=sz["anticipo_s_p50"], prima_da_lontano=sz["prima_da_lontano"]),
                           ping_pong=(sz["prima"]["ping_pong_serie"], sz["dopo"]["ping_pong_serie"]), ping_pong_semichiuso=r["semichiuso"]["ping_pong"],
                           oltre20_lento=(sz["prima"]["oltre_20_sotto_8kmh"], sz["dopo"]["oltre_20_sotto_8kmh"]),
                           oltre20_veloce_dopo=sz["dopo"]["oltre_20_sopra_8kmh"], d059=r["d059"],
                           **({"albero": r["albero"]} if "albero" in r else {}), **({"discesa_37_49": r["discesa_37_49"]} if "discesa_37_49" in r else {}))
        print(f"== {nome} ({r['minuti']} min, {len(fot)} fotogrammi)")
        print(json.dumps(riass[nome], ensure_ascii=False))
    if all(g in a.giri.split(",") for g in ("1003", "1134")):
        fm = fermate_d072(_caricati)
        tutto["fermate_d072"] = fm
        riass["fermate_d072"] = [dict(giro=f["giro"], tv=f["tv"], freccia=f["freccia"], vero=f["vero_m"],
                                      **{k: f[k]["ruota_m"] for k in f if isinstance(f[k], dict)}) for f in fm]
        # D072: gli scenari per la prova sul MOCK (catena intera col limiter e il servo finto): stessi casi, nessun dato di sicurezza
        sc = []
        for g, tv in FERMATE_D062:
            c = caso_fermata(*_caricati[g], tv)
            sc.append(dict(giro=g, tv=c["tv"], v0_ms=round(c["v0"], 2), linea_a_m=c["s_linea"], prima_vista_m=c["d0"], vista_fino_a_m=c["d_min"],
                           errore_vista_per_distanza=c["viste"], freno_precaricato=c["pre"], freccia_d064=c["freccia"],
                           atteso_ruota_m=[0.0, 1.0], modello_d072_ruota_m=next(f["d072"]["ruota_m"] for f in fm if f["tv"] == c["tv"] and f["giro"] == g)))
        json.dump(dict(_nota="D072: scenari delle 11 fermate (RAPPORTO.md sezione D072) per asmile-mock-001: bici finta a v0 verso la linea a "
                             "linea_a_m, la vista da' la linea (con l'errore misurato) finche' e' oltre vista_fino_a_m; anche con Daniele che "
                             "ripedala a freno aperto (+0,4 m/s2 sotto 1 m/s). Atteso: ruota anteriore 0..1 m prima della linea, decel <= 1,6.",
                       scenari=sc), open(os.path.join(QUI, "prova_mock_d072.json"), "w"), ensure_ascii=False, indent=1)
        print("== fermate D072 (ruota anteriore, m prima della linea; < 0 = oltre)")
        for f in riass["fermate_d072"]:
            print(json.dumps(f, ensure_ascii=False))
    os.makedirs(os.path.dirname(a.json), exist_ok=True)
    json.dump(tutto, open(a.json, "w"), ensure_ascii=False, indent=1)
    json.dump(riass, open(os.path.join(QUI, "riassunto.json"), "w"), ensure_ascii=False, indent=1)
    return tutto


if __name__ == "__main__":
    main()
