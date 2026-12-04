"""regole.py — le regole della policy come FUNZIONI PURE (stessi ingressi -> stessa uscita, niente stato, niente I/O).
Testabili una per una (test_policy.py), uguali sul Mac (banco virtuale, rigioco) e sul Pi. Parametri: dict P di parametri.carica()."""
import math


def interp(tab, x):
    """tabella [[x, y], ...] ordinata per x: lineare dentro, piatta fuori."""
    if x <= tab[0][0]:
        return tab[0][1]
    for (x0, y0), (x1, y1) in zip(tab, tab[1:]):
        if x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0) if x1 > x0 else y1
    return tab[-1][1]


def spazio(v, prof, extra_m=0.0):
    """spazio di arresto dalla punta del muso: v*latenza + v^2/(2 decel) + cuscinetto (+ extra per bassa confidenza)."""
    return v * prof["t"] + v * v / (2 * prof["a"]) + prof["c"] + extra_m


def decel_per_fermarsi(v, d, prof):
    """decel che serve per fermarsi prima di d (meno il cuscinetto), mai sotto quella del profilo, mai oltre il suo picco."""
    return min(prof["amax"], max(prof["a"], v * v / (2 * max(d - prof["c"], 0.1))))


def isteresi(attivo, valore, entra, esce, sotto=True):
    """sotto=True: si accende quando valore < entra, si spegne quando valore > esce (entra < esce). sotto=False al rovescio."""
    if valore is None:
        return attivo
    if sotto:
        return valore < entra if not attivo else not (valore > esce)
    return valore > entra if not attivo else not (valore < esce)


def limita_rate(prec, obiettivo, su_per_s, giu_per_s, dt):
    """porta prec verso obiettivo con velocita' massima su/giu (unita'/s)."""
    if prec is None or dt <= 0:
        return obiettivo
    d = obiettivo - prec
    return prec + max(-giu_per_s * dt, min(su_per_s * dt, d))


def categoria(classe, fonte, h, P):
    """vulnerabile | veicolo | bici | segnaletica | statico_alto | statico_basso (voce 01/12: alto vs basso)."""
    C = P["classi"]
    c = (classe or "").lower()
    if fonte == "stop":
        return "segnaletica"
    for cat in ("vulnerabile", "veicolo", "bici", "segnaletica"):
        if any(k in c for k in C[cat]):
            return cat
    if any(k in c for k in C["alto_sempre"]):
        return "statico_alto"
    if any(k in c for k in C["basso_sempre"]):
        return "statico_basso"
    return "statico_alto" if (h is None or h >= C["h_alto_m"]) else "statico_basso"


def v_rel(o, v):
    """velocita' con cui la distanza cala: la nostra, o di piu' se l'oggetto viene verso di noi (mai meno)."""
    return max(v, o.get("vc") or 0.0)


def v_chiusura(o, v, P, coerente=True):
    """REGOLA Daniele 04/12 (R3 generalizzata): velocita' con cui la distanza cala da usare per lo spazio d'arresto, e se
    l'oggetto e' da tenere solo in ALLERTA. -> (vr, allerta).
    Chi si muove (categorie di moto_relativo) con traccia matura, COERENTE (lo decide stati.py) e vc misurato fra 0 e la nostra
    v (va nel nostro verso), con velocita' propria v - vc credibile per la categoria:
      vc <= soglia_allontana -> va come noi o si allontana: ALLERTA, vr = vc (nessuna azione dalle regole di distanza);
      soglia < vc < v        -> lo raggiungiamo piano: vr = vc misurato.
    RETI (vince la piu' prudente): d < max(gap_min_m, v*gap_min_s), oppure d < spazio(v, emergenza) - vL^2/(2*decel_leader)
    con vL = v - vc (se lui inchioda, noi con la nostra latenza ci fermiamo prima) -> vr = v e niente allerta.
    Fermi, tracce giovani o incoerenti, vc mancante o vc >= v (ci viene contro): come prima, vr = max(v, vc)."""
    M = P["moto_relativo"]
    vc = o.get("vc")
    if not coerente or o.get("cat") not in M["categorie"] or vc is None or o.get("eta_s", 0.0) < M["eta_min_s"] or vc >= v:
        return v_rel(o, v), False
    if v - vc > M["v_propria_max_ms"].get(o["cat"], 0.0):     # velocita' propria non credibile = traccia rumorosa
        return v_rel(o, v), False
    vc = max(vc, 0.0); vL = v - vc
    rete = max(M["gap_min_m"], v * M["gap_min_s"], spazio(v, P["profili"]["emergenza"]) - vL * vL / (2 * M["decel_leader_ms2"]))
    if o["d"] < rete:
        return v, False
    return vc, vc <= M["soglia_allontana_ms"]


def ttc(o, v):
    vr = v_rel(o, v)
    return o["d"] / vr if (vr > 0.05 and o["d"] > 0) else math.inf


def collisione_prevista(o, v, mezzo, P):
    """orizzonte di previsione (voce 01/12): proietta l'oggetto avanti (d cala di v_rel, lato si sposta di vx) e la bici
    (lungo il percorso). -> (collide, t_collisione, distanza_laterale_al_passaggio). La sagoma si allarga del margine della classe."""
    F = P["previsione"]
    marg = P["classi"]["margine_lato_m"].get(o["cat"], 0.3)
    vr, vx = v_rel(o, v), (o.get("vx") or 0.0)
    if abs(vx) < F["v_lat_min_ms"]:
        vx = 0.0
    n = int(round(F["orizzonte_s"] / F["dt_s"]))
    dlat_min, t_min = math.inf, None
    for i in range(n + 1):
        t = i * F["dt_s"]
        d = o["d"] - vr * t
        x0, x1 = o["xr0"] + vx * t, o["xr1"] + vx * t
        dl = max(0.0, x0 - mezzo, -mezzo - x1)          # 0 = sovrapposto alla sagoma
        if dl < dlat_min:
            dlat_min, t_min = dl, t
        if d <= F["cuscinetto_m"] and dl <= marg:
            return True, t, dl
        if d < -1.0:
            break
    return False, None, dlat_min


def rischio(o, v, P):
    """0..1 = peso classe * max(fattore TTC, fattore distanza). Persona > veicolo > bici > statico (voce 01/12)."""
    R = P["rischio"]
    t = ttc(o, v)
    ft = 1.0 if t <= R["ttc_pieno_s"] else max(0.0, (R["ttc_zero_s"] - t) / (R["ttc_zero_s"] - R["ttc_pieno_s"]))
    fd = 1.0 if o["d"] <= R["dist_pieno_m"] else max(0.0, (R["dist_zero_m"] - o["d"]) / (R["dist_zero_m"] - R["dist_pieno_m"]))
    return R["peso_classe"].get(o["cat"], 0.6) * max(ft, fd)


def corridoio_libero(ogg, P, zona=None):
    """larghezza libera nella zona 1,5-4 m (voce 01/12; 'zona' per il varco 0-8 m, redteam 04/12): lo spazio fra l'oggetto
    piu' vicino a sinistra e a destra del percorso. -> (larghezza, margine_sx, margine_dx) in m, margini = spazio fra sagoma e
    bordo (negativo = dentro)."""
    C = P["corridoio"]
    z0, z1 = zona or C["zona_m"]
    half_v = C["larghezza_vista_max_m"] / 2
    sx, dx = -half_v, half_v
    for o in ogg:
        if not (z0 <= o["d"] <= z1) or o["cat"] == "segnaletica":
            continue
        if o["xr1"] < 0:
            sx = max(sx, o["xr1"])
        elif o["xr0"] > 0:
            dx = min(dx, o["xr0"])
        else:                                            # sul percorso: chiude il corridoio dalla parte dove e' di piu'
            if -o["xr0"] > o["xr1"]:
                sx = max(sx, o["xr1"])
            else:
                dx = min(dx, o["xr0"])
    h = C["mezzo_corridoio_m"]                            # 04/12 REGOLA Daniele: corridoio 1,30 m (era la sagoma 1,10)
    return dx - sx, -h - sx, dx - h


def bias_margini(msx, mdx, P):
    """bias di sterzo (m, + = destra) proporzionale a quanto un margine scende sotto il minimo (voce 01/12)."""
    C = P["corridoio"]
    m = C["margine_lato_min_m"]
    b = 0.0
    if msx < m:
        b += C["k_bias_margine"] * (m - msx)
    if mdx < m:
        b -= C["k_bias_margine"] * (m - mdx)
    return b


def scanso(o, ogg, mezzo, P):
    """spostamento laterale (m, + = destra) che porta la sagoma fuori dall'oggetto con il margine della classe, dalla parte
    libera; None se non c'e' spazio o la classe non si scansa. Ostacolo alto: solo se dall'altra parte c'e' molto spazio."""
    K = P["classi"]
    marg = K["margine_lato_m"].get(o["cat"], 0.3)
    alto_ok = o["cat"] == "statico_alto"
    if not K["scanso_ammesso"].get(o["cat"], False) and not alto_ok:
        return None
    half_v = P["corridoio"]["larghezza_vista_max_m"] / 2
    altri = [q for q in ogg if q is not o and q["cat"] != "segnaletica" and abs(q["d"] - o["d"]) < 3.0]
    opz = []
    for lato in (1, -1):
        sposta = (o["xr1"] + marg + mezzo) if lato > 0 else (o["xr0"] - marg - mezzo)
        bordo_lontano = sposta + lato * mezzo
        libero = half_v - abs(bordo_lontano)
        for q in altri:                                  # nessun altro oggetto nella nuova sagoma
            if q["xr1"] >= sposta - mezzo and q["xr0"] <= sposta + mezzo:
                libero = -1
            else:
                libero = min(libero, (q["xr0"] - (sposta + mezzo)) if lato > 0 else ((sposta - mezzo) - q["xr1"]))
        if libero < 0:
            continue
        if alto_ok and libero + 2 * mezzo < K["scanso_alto_se_lato_libero_m"]:
            continue
        opz.append((abs(sposta), lato, sposta))
    if not opz:
        return None
    pref = 1 if P["corridoio"]["lato_preferito"] == "destra" else -1
    opz.sort(key=lambda x: (round(x[0], 1), x[1] != pref))
    return opz[0][2]


def stop_libero_min(v, P):
    """corridoio libero minimo davanti sotto cui ci si ferma (1,8-2,2 m secondo la velocita', voce 01/12)."""
    return interp(P["corridoio"]["stop_libero_min_m"], v)
