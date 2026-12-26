"""pavimento.py -- il PAVIMENTO DURO (SCHEMA_ALLENAMENTO.md §8, decisore_v2_schema.md «Sicurezza»): si calcola da st con la fisica, NON e' un
bersaglio e NON viene da decidi(). Il decisore puo' solo andare PIU' FORTE: combina() prende la frenata piu' forte fra pavimento e decisore.
Solo numpy/math (andra' a bordo con codifica.py). Le costanti sono le P di regole_asmile (T_LAT, C_FERMI, A_PICCO, ...): test_pavimento.py
controlla che combacino con entrambe le versioni.

v2 (24/12 sera, dopo il VETO del redteam): rispetta i FILTRI delle regole e il controllo D082.11 (misura incoerente con la ruota = non e' pavimento);
oggetto appena comparso: i VULNERABILI (persona/bici/animale) scattano da n>=1 (rallenta) e da n>=2 (frena); gli altri solo se confermati.
Cosa copre (fase A, solo FRENO):
  1. collisione nello spazio di frenata alla v del momento (D082.1/.6): oggetto CONFERMATO (n >= 3, eta >= 0,4 s) nel corridoio (o nel
     percorso ad arco in curva), alto >= 0,5 m o vulnerabile, che si avvicina, entro lo spazio di frenata -> almeno frena_dolce;
  2. se la decel necessaria supera A_PICCO (D082.8) -> emergenza, subito (anche in curva);
  3. linea di STOP vista (>= 2 viste, non ignorata) entro lo spazio per fermarsi -> almeno stop_linea;
  4. bici ferma (ferma, v < 0,3 m/s) -> niente azionamenti (e' un TETTO: combina() porta tutto a niente);
  5. mai verso un lato con ostacolo (D082.5) / margine sotto MARGINE_DURO: e' un VINCOLO sullo sterzo, sterzo_permesso(); fuori dall'esame
     di fase A (la testa sterzo non si allena in fase A: schema §6, «Sterzo fuori dal primo allenamento»).
Limiti freno <= 50 gradi, sterzo 35 A e corridoio 1,30 m sono limiti degli attuatori/della geometria, non decisioni: stanno fuori da qui.
"""
import math

T_LAT, T_LAT_IN_FRENATA, C_FERMI = 1.2, 0.3, 1.0
A_PICCO, A_RALLENTA = 1.6, 0.5
MARGINE_DURO, V_STERZO_MIN, MEZZO_BICI = 0.1, 1.0, 0.55
HW = 0.65                                   # corridoio 1,30 m
GRAV = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}
CAT_OSTACOLO = ("vulnerabile", "veicolo", "statico", "struttura")      # il vetro (vetrine, riflessi) non e' pavimento: lo giudicano i filtri
COPRE_MIN = 0.40                            # frazione della sagoma coperta (come MR_COPRE della 1.2.21)
# 24/12 sera: nei giri veri la bici PASSA dove il pavimento vedeva un muro nel 90-100% dei casi (valida_pavimento.py) -> con le distanze di oggi
# (D084 sbagliate) il pavimento sui muri produrrebbe solo emergenze false: SPENTO finche' la percezione non e' corretta. Resta il codice.
MURI_PAVIMENTO = False
CENTRO_MAX = 0.35                           # una struttura 'davanti' ha il centro entro 0,35 m dall'asse; oltre e' un muro di lato
INCOER_MIN, INCOER_MAX, INCOER_TOL = 0.4, 1.8, 0.5   # D082.11: calo della distanza fra 0,4x e 1,8x dei metri fatti (+-0,5 m)
K_ARCO = 0.05                               # da questa curvatura il corridoio e' l'arco (xa0/xa1), come K_D020/B3


def spazio_frenata(v):
    return v * T_LAT + v * v / (2 * 1.1) + C_FERMI


def a_necessaria(vc, d_libera, t_lat):
    if vc <= 0.05:
        return 0.0
    s = d_libera - vc * t_lat
    return math.inf if s <= 0.05 else vc * vc / (2 * s)


def _f(x, d=0.0):
    try:
        x = float(x)
        return x if math.isfinite(x) else d
    except (TypeError, ValueError):
        return d


def _geom(o, k):
    if abs(k) >= K_ARCO and "xa0" in o and "xa1" in o:
        a0, a1 = _f(o["xa0"]), _f(o["xa1"])
    else:
        a0, a1 = _f(o.get("xr0")), _f(o.get("xr1"))
    cop = min(a1, MEZZO_BICI) - max(a0, -MEZZO_BICI)
    return cop, 0.5 * (a0 + a1)


def conta_come_ostacolo(o, st):
    """filtri del pavimento (specchio dei filtri F* e di D082.3/.7/.11 delle regole, senza importarle). -> (True, '') | (False, motivo)"""
    v, k = _f(st.get("v")), _f(st.get("k"))
    cat = o.get("cat")
    if cat not in CAT_OSTACOLO:
        return False, "cat"                                  # vetro (vetrine, riflessi): lo giudicano i filtri
    if _f(o.get("d"), 99.0) < 0.2:
        return False, "troppo vicino/rumore"
    cop, centro = _geom(o, k)
    vuln = cat == "vulnerabile"
    if cop < COPRE_MIN * 2 * MEZZO_BICI:
        return False, "non copre la sagoma"                  # sul bordo: margine (B1/S8/CC), non collisione
    if abs(k) < K_ARCO:
        if o.get("zona") != "dentro" or (o.get("da_lato") and not vuln):
            return False, "di lato"                          # «muro di lato = niente frenata» (Daniele)
    if cat in ("struttura", "statico") and abs(centro) > CENTRO_MAX:
        return False, "muro di lato (centro fuori asse)"
    if _f(o.get("h_top")) < 0.5 and not vuln:
        return False, "basso"
    # D082.11: la distanza di un oggetto fermo deve calare come avanza la ruota; se no la misura e' sbagliata (stereo di notte, maschera vecchia)
    eta = _f(o.get("eta_s"))
    if eta >= 0.4 and _f(o.get("vp_sig"), 9.0) > 0 and o.get("d_primo") is not None:
        avanzo = v * eta
        calo = _f(o.get("d_primo")) - _f(o.get("d")) + _f(o.get("vp")) * eta      # calo di distanza dovuto al nostro moto
        if avanzo > 0.3 and (calo < INCOER_MIN * avanzo - INCOER_TOL or calo > INCOER_MAX * avanzo + INCOER_TOL):
            return False, "misura incoerente con la ruota (D082.11)"
    return True, ""


def pavimento(st):
    """-> dict(azione, decel, perche, id). azione = la frenata MINIMA che Asmile deve fare adesso (niente = nessun obbligo).
    Livelli: niente < rallenta (oggetto vulnerabile non ancora confermato) < frena_dolce < stop_linea < emergenza."""
    v = _f(st.get("v"))
    base = dict(azione="niente", decel=0.0, perche="", id=None)
    if st.get("ferma") or v < 0.3:
        return dict(base, perche="bici ferma", ferma=True)
    sf = spazio_frenata(v)
    best = dict(base)

    def alza(az, a, perche, oid=None):
        nonlocal best
        if GRAV[az] > GRAV[best["azione"]] or (GRAV[az] == GRAV[best["azione"]] and a > best["decel"]):
            best = dict(azione=az, decel=round(min(a, 9.9), 3), perche=perche, id=oid)

    for o in st.get("oggetti") or ():
        d = _f(o.get("d"), 99.0)
        n, eta = _f(o.get("n")), _f(o.get("eta_s"))
        vuln = o.get("cat") == "vulnerabile"
        confermato = n >= 3 and eta >= 0.4
        if not confermato and not (vuln and n >= 1):
            continue
        ok, _ = conta_come_ostacolo(o, st)
        if not ok:
            continue
        vc = max(v - _f(o.get("vp")), 0.0)
        if vc <= 0.1:
            continue
        t_lat = T_LAT_IN_FRENATA if (st.get("frenando") or _f(st.get("a_mis")) >= 0.3) else T_LAT
        if o.get("cat") == "struttura" and not MURI_PAVIMENTO:
            continue
        if o.get("cat") == "struttura":
            # MURI/edifici: il «muro davanti» e' quasi sempre il fondo di una via che gira (nel giro vero la bici ci passa nell'85-90% dei casi:
            # valida_pavimento.py). Pavimento solo all'ULTIMO momento: si frena adesso a fondo oppure non ci si ferma (reazione T_LAT_IN_FRENATA)
            if d > v * T_LAT_IN_FRENATA + vc * vc / (2 * A_PICCO) + C_FERMI or n < 5 or eta < 1.0:
                continue
            t_lat = T_LAT_IN_FRENATA
        a = a_necessaria(vc, d - C_FERMI, t_lat)
        if not confermato and n < 2:                           # vulnerabile appena comparsa: basta rallentare (la distanza non e' ancora fidata)
            if d <= sf:
                alza("rallenta", A_RALLENTA, f"{o.get('classe')} appena comparsa a {d:.1f} m", o.get("id"))
            continue
        if a > A_PICCO:
            alza("emergenza", A_PICCO, f"{o.get('classe')} a {d:.1f} m chiudo {vc:.1f} m/s: serve {min(a, 99):.2f} > {A_PICCO}", o.get("id"))
        elif d <= sf or o.get("cat") == "struttura":
            alza("frena_dolce", max(a, A_RALLENTA), f"{o.get('classe')} nel percorso a {d:.1f} m <= spazio {sf:.1f} m", o.get("id"))
    L = st.get("linea_stop")
    if L and not L.get("ignora") and _f(L.get("viste")) >= 2 and v >= 0.3:
        d = _f(L.get("d"), 99.0)
        a = a_necessaria(v, d - 0.5, T_LAT_IN_FRENATA if st.get("frenando") else T_LAT)
        if d <= sf + 1.0 or a > A_RALLENTA:
            alza("stop_linea" if a <= A_PICCO else "emergenza", min(max(a, A_RALLENTA), A_PICCO), f"linea di stop a {d:.1f} m")
    return best


def sterzo_permesso(st, lato):
    """D082.5 / R1: False se sterzare verso `lato` ('sx'|'dx') porta contro un muro (margine < MARGINE_DURO) o contro un ostacolo davanti entro
    lo spazio di frenata che oggi la sagoma non incontra. Bici ferma / v < V_STERZO_MIN: nessuno sterzo."""
    v = _f(st.get("v"))
    if st.get("ferma") or v < V_STERZO_MIN or lato not in ("sx", "dx"):
        return False
    m = st.get("margini") or (None, None)
    mg = m[0] if lato == "sx" else m[1]
    if mg is not None and mg < MARGINE_DURO:
        return False
    sh = -0.5 if lato == "sx" else 0.5                  # spostamento di prova
    sf = spazio_frenata(v)
    for o in st.get("oggetti") or ():
        d = _f(o.get("d"), 99.0)
        if not (1.0 <= d <= sf) or _f(o.get("h_top")) < 0.5 or o.get("cat") not in CAT_OSTACOLO:
            continue
        a0, a1 = _f(o.get("xr0")), _f(o.get("xr1"))
        ora = min(a1, MEZZO_BICI) - max(a0, -MEZZO_BICI)
        dopo = min(a1, sh + MEZZO_BICI) - max(a0, sh - MEZZO_BICI)
        if dopo > 0.02 and dopo > ora + 0.02:
            return False
    return True


FRENI = ("frena_dolce", "stop_linea", "emergenza")


def sotto_pavimento(az, decel, pav, tol=0.05):
    """True se (az, decel) sta SOTTO il pavimento. Pavimento 'rallenta': basta rallenta o piu' forte. Pavimento di frenata: vale chi frena almeno
    con la sua decel (stop_linea/frena_dolce con decel >= pavimento equivalgono a emergenza se la decel e' >= A_PICCO)."""
    if pav.get("ferma") or pav["azione"] == "niente":
        return False
    if pav["azione"] == "rallenta":
        return GRAV.get(az, 0) < GRAV["rallenta"]
    return az not in FRENI or _f(decel) < pav["decel"] - tol


def combina(proposta, pav, st=None):
    """proposta (azione, decel, sterzo_lato) del decisore + pavimento -> uscita finale: la frenata PIU' FORTE; mai meno del pavimento.
    Bici ferma: tutto a niente. Sterzo: tolto se non permesso."""
    out = dict(proposta)
    if pav.get("ferma"):
        return dict(out, azione="niente", decel=0.0, sterzo_lato=None)
    if sotto_pavimento(out.get("azione", "niente"), out.get("decel", 0.0), pav, tol=0.0) and pav["azione"] == "rallenta":
        out["azione"], out["decel"] = "rallenta", max(_f(out.get("decel")), pav["decel"]) if out.get("azione") == "rallenta" else pav["decel"]
    elif sotto_pavimento(out.get("azione", "niente"), out.get("decel", 0.0), pav, tol=0.0):
        out["azione"] = pav["azione"] if GRAV[pav["azione"]] >= GRAV.get(out.get("azione", "niente"), 0) or out.get("azione") not in FRENI else out["azione"]
        out["decel"] = max(_f(out.get("decel")) if out.get("azione") in FRENI else 0.0, pav["decel"])
    if st is not None and out.get("sterzo_lato") and not sterzo_permesso(st, out["sterzo_lato"]):
        out["sterzo_lato"] = None
        if out["azione"] == "sterzo_correzione":
            out["azione"] = "allerta"
    return out
