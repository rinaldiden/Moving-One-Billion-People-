#!/usr/bin/env python3
"""regole_asmile.py — LIVELLO REGOLE DETERMINISTICO di Asmile (PROPOSTA, copia in training/: pi/ NON toccato).
Daniele 05/12 (22 correzioni sul video 03/12 11:42): "regole deterministiche che dicono al modello cosa fare, in nanosecondi di
lettura e azionamento". La rete VEDE (segmentazione, distanza stereo, corridoio); queste regole DECIDONO.

Due funzioni PURE (niente rete, niente I/O, niente stato: stessi ingressi -> stessa uscita), solo confronti e qualche moltiplicazione:
  filtra(o, st)  -> (conta: bool, id_regola)      un oggetto tracciato e' da considerare? (filtri F*, in ordine)
  decidi(st)     -> dict(azione, decel, sterzo_lato, sterzo_m, regola, motivo)
Azioni (gravita' crescente): niente < allerta < sterzo_correzione < rallenta < frena_dolce < stop_linea < emergenza.
Vince l'azione piu' grave; a parita' la regola che viene prima in TABELLA. La correzione di sterzo si somma a rallenta/frena_dolce.

STATO st (dict):
  v (m/s ruota), k (1/m curvatura dell'encoder), dk (1/m per m, dove va la curvatura), dsterzo_dps (variazione dell'encoder),
  oggetti: lista di dict (uno per traccia, da tracce_asmile.py):
     id, classe, cat (vulnerabile|veicolo|statico|struttura|vetro), d (m dalla punta del muso), xr0/xr1 (m, bordi rispetto al centro
     del corridoio a quella distanza, + destra), h_top (m sopra il piano strada), alto_fis (m), largo_fis (m), tocca_fondo (bool),
     occlusione_ok (bool: la strada vista SOTTO l'oggetto non e' piu' lontana di quanto dice la stereo), frac_muro (0..1),
     eta_s (da quanto e' seguita), n (misure coerenti), d_primo (distanza alla prima misura), vp (m/s velocita' propria lungo il
     percorso, + = va nel nostro verso), vx (m/s laterale, + destra), da_lato (bool: la traccia e' nata fuori dal corridoio),
     salti (misure scartate perche' la distanza saltava)
  linea_stop: None | dict(d, viste (su ultime 3), ignora (bool: gia' fermi 2 s davanti a questa linea))
  varco: None | dict(larghezza (m), d (m), conferme (n))
  margini: (sx, dx) m fra il bordo del corridoio e il muro/oggetto piu' vicino di lato a 1,5-4 m (None = niente)
Fonti dei numeri: training/freno/regole_da_daniele.json (stop, veicolo, persona, varchi, curve), margini_guide_daniele.json,
config/soglie_attuazione_001.json (profili frenata/emergenza, firmati 30/11), agents/rapporti/correzioni_daniele_114254/README.md.
"""
import math

# ------------------------------------------------------------------------------------------------ numeri (ognuno con la fonte)
P = dict(
    HW=0.65,                  # mezzo corridoio 1,30 m (C1, regola di Daniele)
    MEZZO_BICI=0.55,          # sagoma 1,10 m
    H_TERRA=0.30,             # F1: oggetto con la cima <= 0,30 m dal piano strada = A TERRA (tombini, porfido, sassi, vetri, macchie)
                              #     (#3, #7, #9, #13; cella di 8 px a 5 m = 0,07 m; rumore stereo sul piano ~0,1 m a 5 m)
    GRANDI=("animale", "fioriera", "palo", "paletto", "cono", "bidone", "barriera", "cancello", "panchina", "lampione"),   # #9 classi grandi note
    LARGO_MIN=dict(vulnerabile=0.12, veicolo=0.30),   # F3: largo fisico minimo plausibile (m) = pixel * Z / f
    ALTO_MIN_PERSONA=0.8,     # F8 (#16): una persona intera ha la cima >= 0,8 m dal piano strada (se non e' tagliata dal fondo)
    ANIMALE_LARGO_MAX=1.6,    # F7 (#20): un animale non e' piu' largo di 1,6 m (un muretto si')
    FRAC_MURO_ANIMALE=0.30,   # F7: animale attaccato a un muro per >= 30% del contorno e fermo = muretto
    D_VICINO=1.5,             # F5 (#16, #17, #21): sotto 1,5 m un oggetto vero ci arriva da una traccia piu' lontana o da un lato
    D_GUAINA=1.0,             # F6 (R10): < 1 m davanti, sospeso (non tocca il fondo), in moto = guaina/manubrio
    N_CONF=2, ETA_CONF_S=0.3,     # F10: almeno 2 misure coerenti in 0,3 s per agire (a bordo 15 fps: 5 fotogrammi)
    N_EMERG=3, ETA_EMERG_S=0.4,   # E1: per l'emergenza almeno 3 misure coerenti in 0,4 s (S1: distanza coerente e confermata)
    P_PERSONA=0.45,           # #21: una persona che entra nel corridoio di almeno 0,45 m conta come "nel corridoio" (frenata dolce)
    P_BORDO=0.45,             # B*: un oggetto che entra nel corridoio meno di 0,45 m da un lato e' "sul bordo" (#2, #10, #11, #13)
    STERZO_MARGINE=0.10,      # correzione = quanto entra + 0,10 m (Daniele dagli oggetti tiene ~0,6-0,7 m dal bordo bici: margini_guide)
    STERZO_MAX=0.50,          # correzione leggera: mai piu' di 0,5 m di spostamento laterale
    SCANSO_MAX=1.0, SCANSO_D_MIN=4.0,   # B4: passare di lato a un fermo spostandosi fino a 1 m, solo se e' ad almeno 4 m
    # frenata (profili firmati 30/11 in soglie_attuazione_001.json + numeri di Daniele 05/12)
    T_LAT=1.2,                # latenza percezione + comando -> decel (profilo 'frenata')
    T_LAT_IN_FRENATA=0.3,     # se si sta GIA' frenando (decel misurata dalla ruota >= 0,3 m/s2) resta solo l'aumento della pinza
    A_INIZIO=0.68,            # Daniele: comincia a frenare quando la decel necessaria arriva a 0,68 m/s2 (stop, n 17)
    A_PICCO=1.6,              # Daniele: picco p90 1,6 m/s2; oltre la frenata dolce non basta -> emergenza (S5)
    A_EMERG=2.5,              # emergenza: morde di piu' (S5); servo comunque <= 50 gradi (S6, lo limita lo speed_limiter)
    C_FERMI=1.0,              # cuscinetto davanti a un ostacolo fermo (profilo frenata)
    D_MOBILI=3.0,             # persone/veicoli: fermi ad almeno 3 m (Daniele 04/12 "teniamo min 3 metri")
    D_RES_STOP=0.5,           # STOP: fermi 0,5 m prima della linea (Daniele nei giri tenuti da parte si ferma OLTRE: NON VERIFICATO)
    T_LAT_STOP=0.6,           # STOP: la linea si vede presto, il comando parte subito; resta la latenza dell'attuatore (~0,6 s)
    V_ALLONTANA=0.3,          # R3: va come noi o si allontana se v - vp <= 0,3 m/s
    GAP_MIN_M=2.0, GAP_MIN_S=1.0,  # R3 rete: anche se va come noi, sotto max(2 m, 1 s) si frena
    TTC_PERSONA=1.5, TTC_VEICOLO=1.3,   # Daniele (regole_da_daniele): inizio frenata per TTC
    CUTIN_VX=0.4, CUTIN_T=2.0, CUTIN_ETA=0.6,   # C6/#18: taglia la traiettoria solo con vx >= 0,4 m/s verso il corridoio, entro 2 s
    VP_ETA_S=1.0, VP_N=5,     # R3: la velocita' propria di una traccia vale solo se seguita >= 1 s con >= 5 misure (prima = ferma)
    VP_ETA_VEICOLO_S=2.0,     # #15, #17: un veicolo e' FERMO finche' il suo moto non e' confermato per 2 s (la stereo oltre 8 m "accorcia"
                              # la distanza mentre ci si avvicina: un'auto parcheggiata sembrava venirci contro a 4 m/s)
    MURO_ETA_S=1.0,           # S2: un muro davanti conta solo se resta nel corridoio >= 1 s e dentro lo spazio di frenata dolce
    K_GIRA=0.05, DSTERZO_GIRA=5.0,   # #5, #6, #14: "si sta curvando" = curvatura dell'encoder >= 0,05 1/m (raggio <= 20 m) o encoder che ruota >= 5 gradi/s
    LONTANO_X_SF=1.5,         # #4, #8: oggetto fermo oltre 1,5 x lo spazio di frenata = al massimo ALLERTA
    VARCO_STOP=1.10, VARCO_STRETTO=1.30,      # C3
    V_VARCO=[[1.10, 2.57], [1.30, 2.84], [1.60, 3.87], [2.0, 3.5], [3.0, 4.03]],   # Daniele: velocita' nel varco (m/s) per larghezza
                              # (regole_da_daniele 'stretto': p50 sotto 1,30 m, p75 sopra: piu' veloci di 3 Daniele su 4 = troppo)
    D_F3=3.0, D_F4=4.0, D_F8=5.0,   # F3/F4/F8 solo vicino (dove stanno i falsi vicini della stereo): lontano il piano strada (pitch) non e' abbastanza preciso (giri della sera: persone vere a 9-10 m tolte;
                              # F3 lontano toglieva pezzi di auto vere confermate dal maestro)
    P5_GAP=0.30,              # P5: persona/bici a lato a meno di 0,30 m dal corridoio (0,40 m dal bordo bici) che si avvicina (sera 09:20: 0,16 m
                              # Daniele frena; #18: 0,44 m Daniele dice 'fuori dal corridoio')
    VARCO_CONF=3,             # varco confermato su 3 fotogrammi (0,6 s)
    A_RALLENTA=0.5,           # rallenta: decel media di Daniele (0,41-0,5 m/s2)
    K_CURVA=0.12,             # curva vera: |k| >= 0,12 1/m (raggio <= 8 m; soglia del corridoio nuovo, corridoio_curva.py)
    A_LAT=1.31,               # curva: v_max = sqrt(A_LAT / |k|) (Daniele p90, n 3199)
    V_MAX=15 / 3.6,           # S7: sopra 15 km/h si riporta a 15
    MARGINE_BASE=0.30, MARGINE_PER_MS=0.05,   # S8: margine laterale minimo = 0,30 + 0,05 * v (m)
)

GRAVITA = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}

# TABELLA delle regole in ordine di priorita' (id, condizione, azione, fonte) — la stessa che sta in REGOLE_DANIELE_dal_maestro_20261205.md
TABELLA = [
    ("F1", "cima dell'oggetto <= 0,30 m dal piano strada e classe non grande nota", "non e' ostacolo", "R1, #3, #7, #9, #13"),
    ("F2", "vetro/vetrina piu' piccolo di 1 m x 1 m (vetro a terra, riflesso)", "non e' ostacolo", "#7, #13, #19"),
    ("F3", "(sotto 3 m) largo fisico (pixel x distanza stereo / f) sotto il minimo della classe (persona 0,12 m, veicolo 0,30 m: anche visto di sbieco o a meta')", "falso (distanza sbagliata)", "#16, #17, #21"),
    ("F4", "(sotto 4 m) occlusione impossibile: sotto l'oggetto si vede strada piu' lontana di 1,6 x la sua distanza stereo + 0,5 m", "falso (stereo vicino finto: luci, vetri)", "#12, #13, #16, #17, #19, #21"),
    ("F5", "oggetto a < 1,5 m in moto (> 0,5 m/s) che non arriva da una traccia piu' lontana ne' da un lato", "falso vicino", "#16, #17, #21"),
    ("F6", "< 1 m davanti, sospeso (non tocca il fondo immagine), in moto", "guaina/manubrio", "R10"),
    ("F7", "animale largo > 1,6 m, o attaccato a un muro (>= 30% del contorno) e fermo", "falso (muretto)", "#20"),
    ("F8", "(sotto 5 m) persona con la cima sotto 0,8 m dal piano strada e non tagliata dal fondo immagine", "falso (persona a terra)", "#16"),
    ("F10", "traccia con meno di 2 misure coerenti in 0,3 s", "al massimo allerta", "S1, #17"),
    ("E1", "oggetto confermato (3 misure, 0,4 s, e al centro del corridoio negli ultimi 3 fotogrammi) nella sagoma, non scansabile, e la frenata dolce non basta (decel necessaria > 1,6 m/s2 con latenza 1,2 s); un MURO solo se resta >= 1 s, non in curva e lo sterzo non gira via", "EMERGENZA", "S1, S2, S5, R9"),
    ("E2", "dopo una curva (|k| >= 0,12 negli ultimi 2 s) lo sterzo e' dritto e un muro resta al CENTRO del corridoio da >= 1 s, la frenata dolce non basta", "EMERGENZA (dritti contro il muro a meta' curva)", "#6"),
    ("B3", "muro al centro ma si sta curvando (curvatura encoder >= 0,05 1/m o encoder che ruota >= 5 gradi/s): il muro davanti e' la curva", "allerta (+ sterzo), niente freno, mai emergenza", "#5, #6, #14 (frenata dolce in #14: DA DECIDERE)"),
    ("L1", "linea di STOP / scritta STOP / riga bianca larga trasversale alla via, vista in 2 degli ultimi 3 fotogrammi, decel necessaria >= 0,68", "stop_linea con decel = necessaria (0,68-1,6), fino a fermi", "R8, #12, #22, regola stop di Daniele"),
    ("V1", "varco confermato < 1,10 m", "frena_dolce fino a fermi prima del varco", "C3"),
    ("P1", "persona/bici/animale nel corridoio (al centro, o sul bordo senza posto per scansarla dall'altra parte, o gia' in frenata per lei e ancora dentro), che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,5 s)", "frena_dolce presto (decel di Daniele)", "R3, R9, #21"),
    ("P2", "veicolo (anche fermo: si resta a 3 m) al CENTRO del corridoio che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,3 s)", "frena_dolce", "R3, R9, C2"),
    ("P3", "chi ci precede va come noi o si allontana ma e' sotto max(2 m, 1 s)", "frena_dolce", "R3 rete"),
    ("P4", "persona/veicolo FUORI dal corridoio che ci entra (vx >= 0,4 m/s verso di noi, seguito 0,6 s) prima che ci passiamo (< 2 s)", "frena_dolce", "C6, #18"),
    ("O1", "ostacolo fermo al CENTRO del corridoio (non in curva coerente), decel necessaria per fermarsi a 1 m >= 0,68; se e' un MURO solo se resta >= 1 s ed e' dentro lo spazio di frenata dolce", "frena_dolce", "R9, S2, #4"),
    ("V2", "varco 1,10-3,0 m e piu' veloci di Daniele in quel varco (sotto 1,30 m: 9,3 km/h; sopra: la velocita' che Daniele supera solo 1 volta su 4)", "rallenta + centra con lo sterzo", "C3, #9, #15, #19, stretto"),
    ("P5", "persona/bici FUORI dal corridoio ma a meno di 0,30 m dal bordo, che si avvicina, entro lo spazio di frenata", "rallenta", "R9 (giro sera 09:20)"),
    ("C1", "curva: v > sqrt(1,31 / |k|)", "rallenta", "curve di Daniele (a_lat p90 1,31)"),
    ("S7", "v > 15 km/h", "rallenta", "S7"),
    ("B1", "oggetto (anche muro, veicolo fermo, palo) sul BORDO: entra < 0,45 m da un lato e dall'altro lato c'e' spazio", "sterzo_correzione dal lato libero (+ rallenta se varco < 1,6 m)", "R5, R6, #2, #10, #11, #13, #15, #17"),
    ("B4", "ostacolo FERMO al centro (anche auto parcheggiata) ad almeno 4 m e a lato c'e' posto per tutto il corridoio spostandosi <= 1 m", "sterzo verso il passaggio (+ rallenta a 9 km/h se non e' un muro ed e' entro 1,5 x spazio di frenata), non frena", "R6, #9, #10, #15, #17"),
    ("B2", "in curva coerente (|k| >= 0,12) muro/oggetto fermo nel corridoio ma non al centro", "sterzo_correzione, niente freno", "#6, #14"),
    ("S8", "margine laterale dal muro sotto 0,30 + 0,05 v", "sterzo_correzione via dal muro", "S8"),
    ("A1", "oggetto confermato nel corridoio, lontano (oltre 1,5 x spazio di frenata) o senza direzione netta contro", "allerta", "R7, #4, #8"),
    ("A2", "persona/veicolo a lato, fuori dal corridoio, entro 1 m dal bordo", "allerta (tenuto d'occhio)", "C6, #13, #18"),
]
_ORDINE = {r[0]: i for i, r in enumerate(TABELLA)}


def _interp(tab, x):
    if x <= tab[0][0]:
        return tab[0][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return tab[-1][1]


def a_necessaria(v_chiusura, d_libera, t_lat):
    """decel per fermarsi (o portare a zero la velocita' di chiusura) in d_libera m, dopo t_lat s a velocita' costante."""
    if v_chiusura <= 0.05:
        return 0.0
    s = d_libera - v_chiusura * t_lat
    return math.inf if s <= 0.05 else v_chiusura * v_chiusura / (2 * s)


def spazio_frenata(v):
    return v * P["T_LAT"] + v * v / (2 * 1.1) + P["C_FERMI"]


def cen_lato(o):
    """-1 se l'oggetto sta a sinistra del centro del corridoio, +1 a destra."""
    return -1.0 if (o["xr0"] + o["xr1"]) < 0 else 1.0


def penetrazione(o):
    """(quanto entra nel corridoio dal lato da cui viene, lato da cui viene -1 sx / +1 dx); quanto <= 0 = fuori."""
    hw = P["HW"]
    p_sx, p_dx = o["xr1"] + hw, hw - o["xr0"]
    if p_sx <= 0 or p_dx <= 0:
        return min(p_sx, p_dx), (-1 if p_sx <= 0 else 1)
    return (p_sx, -1) if p_sx <= p_dx else (p_dx, 1)


# ------------------------------------------------------------------------------------------------ filtri F*
def filtra(o, st):
    """-> (conta, id_regola). conta=False: l'oggetto non entra nelle decisioni (il motivo va nel registro e nel video)."""
    cat, cl, v = o["cat"], o.get("classe", ""), st["v"]
    grande = cl in P["GRANDI"] or cat in ("vulnerabile", "veicolo")
    if o["h_top"] <= P["H_TERRA"] and not grande:
        return False, "F1"
    if cat == "vetro" and (o["largo_fis"] < 1.0 or o["alto_fis"] < 1.0):
        return False, "F2"
    if cat in P["LARGO_MIN"] and o["largo_fis"] < P["LARGO_MIN"][cat] and not o["tocca_fondo"] and o["d"] < P["D_F3"]:
        return False, "F3"
    if not o["occlusione_ok"] and o["d"] < P["D_F4"]:
        return False, "F4"
    if o["d"] < P["D_VICINO"] and v > 0.5 and not o["da_lato"] and o["d_primo"] - o["d"] < 0.5:
        return False, "F5"
    if o["d"] < P["D_GUAINA"] and v > 0.5 and not o["tocca_fondo"]:
        return False, "F6"
    fermo = o["eta_s"] < P["VP_ETA_S"] or abs(o["vp"]) - 2 * o.get("vp_sig", 0.0) < 0.3
    if cl == "animale" and (o["largo_fis"] > P["ANIMALE_LARGO_MAX"] or (o["frac_muro"] >= P["FRAC_MURO_ANIMALE"] and fermo)):
        return False, "F7"
    if cl == "persona" and o["h_top"] < P["ALTO_MIN_PERSONA"] and not o["tocca_fondo"] and o["d"] < P["D_F8"]:
        return False, "F8"
    if o["n"] < P["N_CONF"] or o["eta_s"] < P["ETA_CONF_S"]:
        return False, "F10"
    return True, None


# ------------------------------------------------------------------------------------------------ decisione
def _proponi(best, azione, regola, motivo, decel=0.0, sterzo=None, oid=None):
    g = GRAVITA[azione]
    if best is None or g > GRAVITA[best["azione"]] or (g == GRAVITA[best["azione"]] and _ORDINE[regola] < _ORDINE[best["regola"]]):
        best = dict(azione=azione, decel=round(decel, 2), regola=regola, motivo=motivo, sterzo_lato=None, sterzo_m=0.0, oid=oid)
        if sterzo:
            best["sterzo_lato"], best["sterzo_m"] = sterzo
    elif sterzo and best["sterzo_lato"] is None and g <= GRAVITA[best["azione"]]:
        best["sterzo_lato"], best["sterzo_m"] = sterzo
        best["motivo"] += f" + sterzo {sterzo[0]} {sterzo[1]:.2f} m ({regola})"
    return best


def _lato_libero(o, lato_da, st, contati):
    """dall'altro lato del corridoio (rispetto a da dove entra o) c'e' spazio per spostarsi di 'quanto'? niente altro oggetto
    contato che entra da quel lato a +-3 m di distanza, e il margine dal muro di quel lato (se c'e') basta."""
    q, _ = penetrazione(o); serve = q + P["STERZO_MARGINE"]
    for b in contati:
        if b is o or abs(b["d"] - o["d"]) > 3.0:
            continue
        qb, lb = penetrazione(b)
        if lb == -lato_da and qb > -serve:
            return False
    m = st.get("margini") or (None, None)
    mm = m[1] if lato_da < 0 else m[0]
    return mm is None or mm >= serve


def scanso(o, contati, st):
    """spostamento laterale (m, + destra) che porta il corridoio 1,30 m fuori da o con 0,10 m di margine, dalla parte dove fra o e
    il prossimo oggetto/muro (a +-3 m di distanza) c'e' posto per tutto il corridoio; None se non c'e' o serve piu' di SCANSO_MAX."""
    hw, mg = P["HW"], P["STERZO_MARGINE"]
    opz = []
    for lato in (1, -1):
        sposta = (o["xr1"] + mg + hw) if lato > 0 else (o["xr0"] - mg - hw)
        if abs(sposta) > P["SCANSO_MAX"]:
            continue
        a, b = sposta - hw - 0.05, sposta + hw + 0.05
        if any(q is not o and abs(q["d"] - o["d"]) < 3.0 and q["xr1"] >= a and q["xr0"] <= b for q in contati):
            continue
        m = st.get("margini") or (None, None)
        mm = m[1] if lato > 0 else m[0]
        if mm is not None and mm < abs(sposta) + 0.05:
            continue
        opz.append((abs(sposta), sposta))
    return min(opz)[1] if opz else None


def decidi(st):
    """-> dict(azione, decel, sterzo_lato ('sx'|'dx'|None), sterzo_m, regola, motivo)."""
    v, k = st["v"], st.get("k", 0.0)
    tl = P["T_LAT_IN_FRENATA"] if st.get("a_mis", 0.0) >= 0.3 else P["T_LAT"]
    in_curva = abs(k) >= P["K_CURVA"]
    best = None
    contati, scartati = [], []
    for o in st.get("oggetti", ()):
        ok, rid = filtra(o, st)
        (contati if ok else scartati).append(o if ok else (o, rid))
    # L1: STOP
    L = st.get("linea_stop")
    if L and not L.get("ignora") and L["viste"] >= 2 and v > 0.3:
        a = a_necessaria(v, L["d"] - P["D_RES_STOP"], P["T_LAT_STOP"])
        if a >= P["A_INIZIO"]:
            best = _proponi(best, "stop_linea", "L1", f"STOP a {L['d']:.1f} m: decel {min(a, P['A_PICCO']):.2f}", min(a, P["A_PICCO"]))
    # V1/V2: varco
    W = st.get("varco")
    if W and W.get("conferme", 0) >= P["VARCO_CONF"] and v > 0.3:
        w = W["larghezza"]
        if w < P["VARCO_STOP"]:
            a = a_necessaria(v, W["d"] - P["C_FERMI"], tl)
            if a >= P["A_INIZIO"] or W["d"] < spazio_frenata(v):
                best = _proponi(best, "frena_dolce", "V1", f"varco {w:.2f} m < 1,10 a {W['d']:.1f} m", min(max(a, P["A_INIZIO"]), P["A_PICCO"]))
        elif w < P["V_VARCO"][-1][0] and v > _interp(P["V_VARCO"], w) + 0.1:
            best = _proponi(best, "rallenta", "V2", f"varco {w:.2f} m a {W['d']:.1f} m: a {_interp(P['V_VARCO'], w) * 3.6:.0f} km/h",
                            P["A_RALLENTA"], (("dx" if W.get("centro", 0) > 0 else "sx"), min(abs(W.get("centro", 0)), P["STERZO_MAX"])) if abs(W.get("centro", 0)) > 0.05 else None)
    sf = spazio_frenata(v)
    for o in contati:
        q, lato = penetrazione(o)
        cat, d = o["cat"], o["d"]
        mobile = cat in ("vulnerabile", "veicolo")
        dentro = q > 0
        centrale = dentro and q >= P["P_BORDO"]
        sagoma = o["xr0"] <= P["MEZZO_BICI"] and o["xr1"] >= -P["MEZZO_BICI"]
        vp = 0.0                                                    # moto proprio: solo da traccia matura, ridotto di 2 sigma
        if mobile and o["eta_s"] >= (P["VP_ETA_VEICOLO_S"] if cat == "veicolo" else P["VP_ETA_S"]) and o["n"] >= P["VP_N"]:
            vp = math.copysign(max(abs(o["vp"]) - 2 * o.get("vp_sig", 0.0), 0.0), o["vp"])
        vr = max(v - vp, 0.0)                                       # velocita' di chiusura (fermi: la nostra)
        conf_e = o["n"] >= P["N_EMERG"] and o["eta_s"] >= P["ETA_EMERG_S"] and o.get("n_centro", 99) >= P["N_EMERG"]
        nome = f"{o.get('classe', cat)} {d:.1f} m"
        if not dentro:
            # P4 taglia la traiettoria / A2 tenuto d'occhio
            if mobile and o["eta_s"] >= P["CUTIN_ETA"]:
                verso = -lato                                       # da sx (lato -1) entra andando a destra (vx > 0)
                vx = o["vx"] * verso
                gap = -q
                if vx >= P["CUTIN_VX"] and vr > 0.3:
                    t_in, t_arr = gap / vx, d / vr
                    if t_in <= P["CUTIN_T"] and abs(t_in - t_arr) <= 1.0:
                        best = _proponi(best, "frena_dolce", "P4", f"{nome} entra nel corridoio fra {t_in:.1f} s", P["A_INIZIO"])
                        continue
                if cat == "vulnerabile" and gap < P["P5_GAP"] and vr > 0.3 and d <= sf:
                    best = _proponi(best, "rallenta", "P5", f"{nome} a lato a {gap:.2f} m dal corridoio", P["A_RALLENTA"])
                    continue
                if gap < 1.0:
                    best = _proponi(best, "allerta", "A2", f"{nome} a lato")
            continue
        # E1 / E2: emergenza solo se serve davvero
        if sagoma and centrale and conf_e:
            a_dolce = a_necessaria(max(v - max(vp, -2.0), 0.0), d - 0.5, tl)   # evitare la collisione: fermi a 0,5 m
            if a_dolce > P["A_PICCO"]:
                if cat != "struttura":
                    best = _proponi(best, "emergenza", "E1", f"collisione con {nome}: dolce non basta ({a_dolce:.1f})", P["A_EMERG"])
                    continue
                curva_in_corso = in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]
                if o["eta_s"] >= P["MURO_ETA_S"] and not curva_in_corso:
                    rid = "E2" if st.get("k_recente", 0.0) >= P["K_CURVA"] else "E1"
                    best = _proponi(best, "emergenza", rid, ("meta' curva dritti contro " if rid == "E2" else "collisione con ") + f"{nome}", P["A_EMERG"])
                    continue
                if curva_in_corso:                            # #5, #6, #14: si sta curvando -> il muro davanti e' la curva: allerta + sterzo
                    best = _proponi(best, "allerta", "B3", f"{nome} davanti ma si sta curvando (k {k:+.2f})")
                    continue
        bloccato = dentro and not centrale and mobile and not _lato_libero(o, lato, st, contati)   # persona/auto sul bordo e niente posto dall'altra parte
        if mobile and (centrale or bloccato or (cat == "vulnerabile" and q >= P["P_PERSONA"]) or o.get("id") in st.get("frena_per", ())):
            if vr <= P["V_ALLONTANA"] and o["eta_s"] >= P["VP_ETA_S"]:
                if d < max(P["GAP_MIN_M"], v * P["GAP_MIN_S"]):
                    best = _proponi(best, "frena_dolce", "P3", f"{nome} davanti troppo vicino", P["A_INIZIO"])
                else:
                    best = _proponi(best, "allerta", "A1", f"{nome} va come noi")
                continue
            a = a_necessaria(vr, d - P["D_MOBILI"], tl)
            ttc = d / vr if vr > 0.05 else math.inf
            ttc_s = P["TTC_PERSONA"] if cat == "vulnerabile" else P["TTC_VEICOLO"]
            if a >= P["A_INIZIO"] or ttc <= ttc_s:
                rid = "P1" if cat == "vulnerabile" else "P2"
                best = _proponi(best, "frena_dolce", rid, f"{nome} nel corridoio: decel {min(max(a, P['A_INIZIO']), P['A_PICCO']):.2f}",
                                min(max(a, P["A_INIZIO"]), P["A_PICCO"]), oid=o.get("id"))
            else:
                best = _proponi(best, "allerta", "A1", f"{nome} nel corridoio, lontano")
            continue
        if not centrale:
            # B1 / B2: sul bordo -> correzione di sterzo leggera dal lato libero, niente freno
            if _lato_libero(o, lato, st, contati):
                quanto = min(q + P["STERZO_MARGINE"], P["STERZO_MAX"])
                rid = "B2" if (in_curva and not mobile) else "B1"
                best = _proponi(best, "sterzo_correzione", rid, f"{nome} sul bordo {'sx' if lato < 0 else 'dx'}: sterzo {quanto:.2f} m",
                                sterzo=("dx" if lato < 0 else "sx", quanto))
            else:
                best = _proponi(best, "allerta", "A1", f"{nome} sul bordo, niente spazio dall'altro lato")
            continue
        # B4 (R6, #15, #17): fermo al centro ma c'e' un passaggio libero a lato -> passa di lato con lo sterzo (+ rallenta se vicino e
        # non e' un muro: i muri lontani al centro sono la via che gira, #4)
        if not mobile or abs(vp) < 0.5:
            sp = scanso(o, contati, st)
            if sp is not None and d >= P["SCANSO_D_MIN"]:
                vv = _interp(P["V_VARCO"], 1.30)
                frena = v > vv + 0.1 and cat != "struttura" and d <= P["LONTANO_X_SF"] * sf
                best = _proponi(best, "rallenta" if frena else "sterzo_correzione", "B4",
                                f"{nome} al centro, passaggio a {'dx' if sp > 0 else 'sx'}: sposta {abs(sp):.2f} m",
                                P["A_RALLENTA"] if frena else 0.0, ("dx" if sp > 0 else "sx", abs(sp)))
                continue
        # fermo al centro del corridoio
        if cat == "struttura" and (in_curva or abs(k) >= P["K_GIRA"] or abs(st.get("dsterzo_dps", 0.0)) >= P["DSTERZO_GIRA"]):
            best = _proponi(best, "allerta", "B3", f"{nome} al centro ma si sta curvando (k {k:+.2f})")
            continue
        if d > P["LONTANO_X_SF"] * sf:
            best = _proponi(best, "allerta", "A1", f"{nome} lontano")
            continue
        if cat == "struttura" and (d > sf or o["eta_s"] < P["MURO_ETA_S"]):
            best = _proponi(best, "allerta", "A1", f"{nome} davanti: muro non ancora contro (S2)")
            continue
        a = a_necessaria(v, d - P["C_FERMI"], tl)
        if a >= P["A_INIZIO"]:
            best = _proponi(best, "frena_dolce", "O1", f"{nome} al centro: decel {min(a, P['A_PICCO']):.2f}", min(max(a, P["A_INIZIO"]), P["A_PICCO"]))
        else:
            best = _proponi(best, "allerta", "A1", f"{nome} al centro")
    # C1 / S7 velocita'
    if in_curva and v > math.sqrt(P["A_LAT"] / abs(k)) + 0.1:
        best = _proponi(best, "rallenta", "C1", f"curva raggio {1 / abs(k):.1f} m: max {math.sqrt(P['A_LAT'] / abs(k)) * 3.6:.0f} km/h", P["A_RALLENTA"])
    if v > P["V_MAX"]:
        best = _proponi(best, "rallenta", "S7", "sopra 15 km/h", P["A_RALLENTA"])
    # S8 margine dal muro
    m = st.get("margini") or (None, None)
    mmin = P["MARGINE_BASE"] + P["MARGINE_PER_MS"] * v
    for lato, mm in (("sx", m[0]), ("dx", m[1])):
        mb = None if mm is None else mm + P["HW"] - P["MEZZO_BICI"]           # margine dal bordo della BICI
        if mb is not None and 0 <= mb < mmin:
            best = _proponi(best, "sterzo_correzione", "S8", f"margine {lato} {mb:.2f} m < {mmin:.2f}",
                            sterzo=("dx" if lato == "sx" else "sx", min(mmin - mb, P["STERZO_MAX"])))
    if best is None:
        best = dict(azione="niente", decel=0.0, regola="-", motivo="libero", sterzo_lato=None, sterzo_m=0.0, oid=None)
    best["scartati"] = [(o.get("id"), rid) for o, rid in scartati]
    return best


if __name__ == "__main__":
    import time
    o = dict(id=1, classe="persona", cat="vulnerabile", d=6.0, xr0=-0.2, xr1=0.2, h_top=1.6, alto_fis=1.5, largo_fis=0.5, tocca_fondo=False,
             occlusione_ok=True, frac_muro=0.0, eta_s=1.0, n=5, d_primo=12.0, vp=0.0, vx=0.0, da_lato=False, salti=0)
    st = dict(v=2.8, k=0.0, dk=0.0, dsterzo_dps=0.0, oggetti=[o, dict(o, id=2, classe="muri", cat="struttura", d=4.0, xr0=0.4, xr1=1.2)],
              linea_stop=None, varco=None, margini=(None, None))
    N = 20000; t0 = time.perf_counter()
    for _ in range(N):
        r = decidi(st)
    print(r, f"{(time.perf_counter() - t0) / N * 1e6:.1f} us/chiamata")
