"""codifica.py -- st (ingresso di regole_asmile.decidi) -> tensore fisso (SCHEMA_ALLENAMENTO.md §3).
SOLO numpy + math: nessuna dipendenza dal Mac (la stessa funzione dovra' girare a bordo), deterministica, senza stato.

Uscita di codifica_passo(st):
   ogg  float32 [N_OGG, F_OGG]  oggetti, ORDINATI per tempo al contatto (poi distanza): ordine e numero non contano per la rete
   glob float32 [G_GLOB]        bici + corridoio/strada + contesto + qualita'
codifica_sequenza([st_t-4 .. st_t]) -> ogg [5,N_OGG,F_OGG], glob [5,G_GLOB]   (storia ~1 s a 5 Hz; i passi mancanti ripetono il primo)

Ogni campo che decidi()/dopo()/guida lo leggono e' in COPERTI_* (finisce nel tensore) oppure in ESCLUSI_* con il MOTIVO.
test_codifica.py lo verifica contro le letture vere (spia) di entrambe le versioni di regole.
Uscite delle regole (azione, decel, sterzo, precarica) NON sono ingressi: la precarica e lo sterzo_gradi di §3 non esistono in st.
"""
import math
import numpy as np

# VERSIONE del tensore (26/12, per la riga `st` di bordo della v1.3.1): cambia SOLO se cambia un nome, l'ordine o la scala di una colonna.
# firma() = sha256 dei nomi+scale: la riga di bordo la scrive accanto, il Mac rifiuta un tensore con firma diversa (vedi test_codifica).
VERSIONE = "1.0.0"
N_OGG = 12
STORIA = 5
CAT = ("vulnerabile", "veicolo", "statico", "struttura", "vetro")
# gruppi di classe (nome della classe della segmentazione -> macro). Primo gruppo che combacia (sottostringa).
GRUPPI = (
    ("persona", ("persona", "pedone")),
    ("bici", ("bici", "ciclista", "moto")),
    ("animale", ("animale", "cane", "gatto")),
    ("veicolo", ("veicolo", "auto", "camion", "bus", "furgone")),
    ("paletto", ("paletto", "palo", "transenna", "cono", "bidone", "barriera", "colonnina", "dissuasore", "lampione", "cartello")),
    ("basso", ("fioriera", "panchina", "buca", "gradino", "cordolo", "griglia", "marciapiede", "tombino")),
    ("vetro_porta", ("vetri", "vetrina", "porta", "cancello", "arco")),
    ("muro", ("muri", "muro", "edifici", "facciata", "recinzione", "ringhiera", "siepe", "alberi")),
    ("forma", ("ostacolo",)),
)
GRP_NOMI = tuple(g for g, _ in GRUPPI) + ("altro",)
HW = 0.65                                     # mezzo corridoio 1,30 m (stesso valore di soglie_attuazione_001.json / PC.HW)


def _f(x, d=0.0):
    try:
        if x is None:
            return d
        x = float(x)
        return x if math.isfinite(x) else d
    except (TypeError, ValueError):
        return d


def _grp(classe):
    c = (classe or "").lower()
    for i, (_, parole) in enumerate(GRUPPI):
        if any(p in c for p in parole):
            return i
    return len(GRUPPI)


def _chiusura(o, v):
    return max(v - _f(o.get("vp"), 0.0), 0.0)


def _ttc(o, v):
    vr = _chiusura(o, v)
    return _f(o.get("d"), 30.0) / vr if vr > 0.1 else 99.0


# ------------------------------------------------------------------------------------------------ OGGETTO
# (nome, funzione(o, st) , scala): il valore e' f/scala, tagliato a [-5, 5]
def _oggetto_campi():
    C = []
    add = lambda n, fn, s=1.0: C.append((n, fn, s))
    add("presente", lambda o, st: 1.0)
    for i, c in enumerate(CAT):
        add("cat_" + c, (lambda i: lambda o, st: float(o.get("cat") == CAT[i]))(i))
    for i, g in enumerate(GRP_NOMI):
        add("grp_" + g, (lambda i: lambda o, st: float(_grp(o.get("classe")) == i))(i))
    add("d", lambda o, st: _f(o.get("d"), 30.0), 10.0)
    add("d_primo", lambda o, st: _f(o.get("d_primo"), _f(o.get("d"), 30.0)), 10.0)
    add("xr0", lambda o, st: _f(o.get("xr0")), 1.0)
    add("xr1", lambda o, st: _f(o.get("xr1")), 1.0)
    add("xa0", lambda o, st: _f(o.get("xa0")), 1.0)          # bordi rispetto al percorso a curvatura costante (v1.2.7+)
    add("xa1", lambda o, st: _f(o.get("xa1")), 1.0)
    add("h_top", lambda o, st: _f(o.get("h_top")), 2.0)
    add("alto_fis", lambda o, st: _f(o.get("alto_fis")), 2.0)
    add("largo_fis", lambda o, st: _f(o.get("largo_fis")), 2.0)
    add("largo_tot", lambda o, st: _f(o.get("largo_tot")), 4.0)
    for k in ("vp", "vm_lat", "vm_lon", "vx", "vx_p", "vx0", "vx1", "vm_lat0", "vm_lat1"):
        add(k, (lambda k: lambda o, st: _f(o.get(k)))(k), 5.0)
    for k in ("vp_sig", "vm_lat_sig", "vm_lon_sig", "vx_psig", "sx0", "sx1", "vm_lat0_sig", "vm_lat1_sig"):
        add(k, (lambda k: lambda o, st: _f(o.get(k), 9.0))(k), 9.0)       # 9,0 = "non misurata"
    add("vm_salto", lambda o, st: _f(o.get("vm_salto")), 5.0)
    add("vm_n", lambda o, st: _f(o.get("vm_n")), 10.0)
    add("eta_s", lambda o, st: _f(o.get("eta_s")), 3.0)
    add("n", lambda o, st: _f(o.get("n")), 10.0)
    add("n_centro", lambda o, st: _f(o.get("n_centro")), 10.0)
    for k in ("tocca_fondo", "tocca_cima", "occlusione_ok", "da_lato"):
        add(k, (lambda k: lambda o, st: float(bool(o.get(k))))(k))
    add("frac_muro", lambda o, st: _f(o.get("frac_muro")), 1.0)
    add("q_veicolo", lambda o, st: _f(o.get("q_veicolo")), 1.0)            # solo se la catena lo scrive (veicoli)
    add("zona_dentro", lambda o, st: float(o.get("zona") == "dentro"))
    add("zona_lato", lambda o, st: float(o.get("zona") == "lato"))
    add("c6_n", lambda o, st: _f((st.get("c6_n") or {}).get(o.get("id"), 0)), 5.0)
    add("in_frena_per", lambda o, st: float(o.get("id") in (st.get("frena_per") or ())))
    add("in_tenuti_prima", lambda o, st: float(o.get("id") in (st.get("tenuti_prima") or ())))
    add("in_v3_prima", lambda o, st: float(o.get("id") in (st.get("v3_prima") or ())))
    add("chiusura", lambda o, st: _chiusura(o, _f(st.get("v"))), 5.0)
    add("ttc", lambda o, st: min(_ttc(o, _f(st.get("v"))), 20.0), 10.0)
    add("nel_corridoio", lambda o, st: float(_f(o.get("xr0")) < HW and _f(o.get("xr1")) > -HW))
    return C


OGG_CAMPI = _oggetto_campi()
F_OGG = len(OGG_CAMPI)
OGG_NOMI = tuple(n for n, _, _ in OGG_CAMPI)

# chiavi di OGNI oggetto (st['oggetti'][i] e st['lontani'][i]) lette dalle regole -> campo/i del tensore
COPERTI_O = {
    "d": "d", "d_primo": "d_primo", "classe": "grp_*", "cat": "cat_*", "eta_s": "eta_s", "n": "n", "xr0": "xr0", "xr1": "xr1",
    "h_top": "h_top", "occlusione_ok": "occlusione_ok", "vp": "vp", "vp_sig": "vp_sig", "largo_fis": "largo_fis", "largo_tot": "largo_tot",
    "n_centro": "n_centro", "vm_lat": "vm_lat", "vm_lat_sig": "vm_lat_sig", "vm_lon": "vm_lon", "vm_lon_sig": "vm_lon_sig",
    "vm_lat0": "vm_lat0", "vm_lat0_sig": "vm_lat0_sig", "vm_lat1": "vm_lat1", "vm_lat1_sig": "vm_lat1_sig", "vm_n": "vm_n",
    "vm_salto": "vm_salto", "vx": "vx", "vx_p": "vx_p", "vx_psig": "vx_psig", "vx0": "vx0", "sx0": "sx0", "vx1": "vx1", "sx1": "sx1",
    "xa0": "xa0", "xa1": "xa1", "tocca_fondo": "tocca_fondo", "tocca_cima": "tocca_cima", "da_lato": "da_lato", "frac_muro": "frac_muro",
    "x": "lontano*_x (x - xc: scarto dal centro del corridoio, solo per i lontani)", "xc": "lontano*_x",
    "q_veicolo": "q_veicolo", "alto_fis": "alto_fis", "zona": "zona_*", "id": "c6_n, in_* (identita' -> memorie, non un valore)",
}
ESCLUSI_O = {
    "z": "distanza dal muso: ridondante con d (d = z - MUSO)",
    "x0c": "bordi in coordinate corridoio: ridondanti con xr0/xr1/xa0/xa1", "x1c": "bordo destro in coordinate corridoio: ridondante come x0c", "x0t": "bordo tenuto: solo veicoli, derivato da xr0/xr1",
    "x1t": "bordo tenuto destro: come x0t, derivato da xr0/xr1", "celle": "numero di celle: dettaglio della misura, non letto dalle regole", "classe_mis": "classe grezza: coperta dalla macro classe",
    "classe_fine": "nome fine della classe: coperto dalla macro classe", "fonte": "provenienza della misura (sfondo/..): non letta da decidi",
    "bordo": "flag di bordo: non letto da decidi", "d50": "mediana distanza: non letta da decidi", "d_filtrata": "distanza filtrata: non letta da decidi",
    "occl80_ok": "variante di occlusione: non letta da decidi", "pezzi": "numero pezzi: non letto", "salto": "salto: non letto",
    "forma_no": "esito forma: non letto da decidi", "vt_prima": "memoria veicolo: derivata dal passato (la storia)", "_tenuta": "flag interno della catena",
}


# ------------------------------------------------------------------------------------------------ GLOBALE
def _lont(st):
    """veicoli lontani ordinati per distanza (calcolati una volta per passo da codifica_passo)"""
    L = st.get("_lont")
    return L if L is not None else sorted(st.get("lontani") or (), key=lambda o: _f(o.get("d"), 99.0))


def _glob_campi():
    C = []
    add = lambda n, fn, s=1.0: C.append((n, fn, s))
    # --- bici (12)
    add("v", lambda st: _f(st.get("v")), 5.0)
    add("a_mis", lambda st: _f(st.get("a_mis")), 2.0)
    add("k", lambda st: _f(st.get("k")), 0.3)
    add("dk", lambda st: _f(st.get("dk")), 0.1)
    add("dsterzo_dps", lambda st: _f(st.get("dsterzo_dps")), 100.0)
    add("k_recente", lambda st: _f(st.get("k_recente")), 0.3)
    add("k_max_1s", lambda st: _f(st.get("k_max_1s")), 0.3)
    add("k_stabile", lambda st: _f(st.get("k_stabile")), 0.3)
    add("k_stabile_si", lambda st: float(st.get("k_stabile") is not None))
    add("a_freno_proprio", lambda st: _f(st.get("a_freno_proprio")), 2.0)
    add("frenando", lambda st: float(bool(st.get("frenando"))))
    add("ferma", lambda st: float(bool(st.get("ferma"))))
    # --- qualita': flag di st + 4 colonne RISERVATE (non esistono in st oggi: eta' maschera, luce, % celle senza stereo, fotogrammi persi)
    add("sterzo_ok", lambda st: float(bool(st.get("sterzo_ok", True))))
    add("k_ok", lambda st: float(bool(st.get("k_ok", True))))
    add("v_ok", lambda st: float(bool(st.get("v_ok", True))))
    for n in ("q_eta_maschera", "q_luce", "q_celle_senza_stereo", "q_fot_persi"):
        add(n, lambda st: 0.0)
    add("q_riservate_presenti", lambda st: 0.0)
    # --- corridoio
    for i, nome in enumerate(("sx", "dx")):
        add("margine_" + nome, (lambda i: lambda st: _f((st.get("margini") or (None, None))[i], 3.0))(i), 1.0)
        add("margine_" + nome + "_si", (lambda i: lambda st: float((st.get("margini") or (None, None))[i] is not None))(i))
    add("varco_si", lambda st: float(st.get("varco") is not None))
    add("varco_larghezza", lambda st: _f((st.get("varco") or {}).get("larghezza"), 3.0), 3.0)
    add("varco_d", lambda st: _f((st.get("varco") or {}).get("d"), 10.0), 10.0)
    add("varco_centro", lambda st: _f((st.get("varco") or {}).get("centro")), 1.0)
    add("varco_fra_veicoli", lambda st: float(bool((st.get("varco") or {}).get("fra_veicoli"))))
    add("varco_conferme", lambda st: _f((st.get("varco") or {}).get("conferme")), 3.0)
    # strada vista di lato: 3 fasce (centri 2,25 / 4,0 / 6,5 m) x (presente, sx, dx)
    for j, zc in enumerate((2.25, 4.0, 6.5)):
        def _q(st, j=j, zc=zc):
            for q in (st.get("strada") or ()):
                if abs(_f(q[0]) - zc) < 0.6:
                    return q
            return None
        add(f"strada{j}_si", (lambda _q: lambda st: float(_q(st) is not None))(_q))
        add(f"strada{j}_sx", (lambda _q: lambda st: _f(_q(st)[1]) if _q(st) is not None else 0.0)(_q), 3.0)
        add(f"strada{j}_dx", (lambda _q: lambda st: _f(_q(st)[2]) if _q(st) is not None else 0.0)(_q), 3.0)
    add("fondo_marciapiede", lambda st: float(st.get("fondo") == "marciapiede"))
    add("fondo_prato", lambda st: float(st.get("fondo") not in (None, "strada", "marciapiede")))
    # --- contesto
    L = lambda st: st.get("linea_stop") or {}
    add("stop_si", lambda st: float(st.get("linea_stop") is not None))
    add("stop_d", lambda st: _f(L(st).get("d"), 30.0), 10.0)
    add("stop_viste", lambda st: _f(L(st).get("viste")), 5.0)
    add("stop_ignora", lambda st: float(bool(L(st).get("ignora"))))
    add("stop_memoria", lambda st: float("memoria" in str(L(st).get("da", ""))))
    S = lambda st: st.get("strisce") or {}
    add("strisce_si", lambda st: float(st.get("strisce") is not None))
    add("strisce_d", lambda st: _f(S(st).get("d"), 30.0), 10.0)
    add("strisce_viste", lambda st: _f(S(st).get("viste")), 5.0)
    add("strisce_memoria", lambda st: float(bool(S(st).get("memoria"))))
    add("incrocio_cieco_d", lambda st: _f(st.get("incrocio_cieco"), 0.0), 15.0)
    add("incrocio_cieco_si", lambda st: float(st.get("incrocio_cieco") is not None))
    add("fine_strada_si", lambda st: float(st.get("fine_strada") is not None))        # D082.10: assente nei st della catena 1.2.16
    add("fine_strada_d", lambda st: _f((st.get("fine_strada") or {}).get("d") if isinstance(st.get("fine_strada"), dict) else st.get("fine_strada"), 30.0), 10.0)
    add("cieca_n", lambda st: float(len(st.get("cieca") or ())), 3.0)
    add("cieca_corr", lambda st: float(any(q.get("nel_corridoio") for q in (st.get("cieca") or ()))))
    add("cieca_v_px", lambda st: max([_f(q.get("v_px")) for q in (st.get("cieca") or ())] or [0.0]), 200.0)
    add("cieca_eta", lambda st: max([_f(q.get("eta_s")) for q in (st.get("cieca") or ())] or [0.0]), 3.0)
    # --- veicoli lontani (15-30 m): i 3 piu' vicini x (presente, d, x - xc, vp, eta_s, n)
    for j in range(3):
        add(f"lontano{j}_si", (lambda j: lambda st: float(len(_lont(st)) > j))(j))
        for k, d0, s in (("d", 30.0, 30.0), ("x", 0.0, 3.0), ("vp", 0.0, 5.0), ("eta_s", 0.0, 3.0), ("n", 0.0, 10.0)):
            add(f"lontano{j}_{k}", (lambda j, k, d0: lambda st: ((_f(_lont(st)[j].get(k), d0) - (_f(_lont(st)[j].get("xc")) if k == "x" else 0.0))
                                                                 if len(_lont(st)) > j else d0))(j, k, d0), s)
    add("n_oggetti", lambda st: float(len(st.get("oggetti") or ())), 12.0)
    return C


GLOB_CAMPI = _glob_campi()
G_GLOB = len(GLOB_CAMPI)
GLOB_NOMI = tuple(n for n, _, _ in GLOB_CAMPI)

COPERTI_ST = {
    "v": "v", "k": "k", "dk": "dk", "dsterzo_dps": "dsterzo_dps", "k_recente": "k_recente", "a_mis": "a_mis", "frena_per": "oggetto.in_frena_per",
    "frenando": "frenando", "ferma": "ferma", "strada": "strada*", "lontani": "lontano*", "v3_prima": "oggetto.in_v3_prima", "strisce": "strisce_*",
    "cieca": "cieca_*", "tenuti_prima": "oggetto.in_tenuti_prima", "t": None, "k_max_1s": "k_max_1s", "k_stabile": "k_stabile*",
    "a_freno_proprio": "a_freno_proprio", "sterzo_ok": "sterzo_ok", "k_ok": "k_ok", "v_ok": "v_ok", "linea_stop": "stop_*", "varco": "varco_*",
    "margini": "margine_*", "fondo": "fondo_*", "c6_n": "oggetto.c6_n", "incrocio_cieco": "incrocio_cieco_*", "oggetti": "ogg[]",
    "fine_strada": "fine_strada_*",
}
ESCLUSI_ST = {
    "t": "tempo assoluto del fotogramma: le regole lo usano solo per le memorie interne (intervalli); il decisore ha la storia a 5 passi",
    "tenuti": "costruito da filtra() dentro dopo(): non e' un ingresso, e' un derivato dei campi oggetto",
    "sterzo_motivo": "testo (perche' lo sterzo non c'e'): sterzo_ok e' gia' dentro", "k_motivo": "testo: k_ok e' gia' dentro",
}
# sotto-chiavi dei dizionari annidati lette dalle regole
COPERTI_NIDI = {
    "st.varco": {"larghezza", "d", "centro", "fra_veicoli", "conferme"},
    "st.linea_stop": {"d", "viste", "ignora", "da"},
    "st.strisce": {"d", "d_lontano", "viste", "memoria", "px", "righe", "area_m2", "bande"},
    "st.cieca[]": {"lato", "bordo_px", "banda_px", "v_px", "eta_s", "nel_corridoio"},
}
ESCLUSI_NIDI = {
    "st.cieca[]": {"lato": "sx/dx della zona cieca: il tensore ha solo se c'e', se e' nel corridoio, velocita' ed eta' (il lato e' nei margini)",
                   "bordo_px": "pixel del bordo: dettaglio di misura", "banda_px": "pixel della banda: dettaglio di misura"},
    "st.strisce": {"d_lontano": "fine delle strisce: derivata da d", "px": "pixel: dettaglio di misura", "righe": "numero righe: dettaglio",
                   "area_m2": "area: dettaglio", "bande": "numero bande: dettaglio"},
    "st.linea_stop": {"da": "provenienza: ne resta solo 'memoria' (stop_memoria)"},
}


# ------------------------------------------------------------------------------------------------ API
def codifica_oggetto(o, st):
    out = np.empty(F_OGG, np.float32)
    for i, (_, fn, s) in enumerate(OGG_CAMPI):
        out[i] = fn(o, st) / s
    return np.clip(out, -5.0, 5.0)


def ordina_oggetti(st):
    """oggetti ordinati per tempo al contatto crescente, poi distanza, poi id (deterministico)."""
    v = _f(st.get("v"))
    return sorted(st.get("oggetti") or (), key=lambda o: (_ttc(o, v), _f(o.get("d"), 99.0), _f(o.get("id"), 0.0)))


def codifica_passo(st):
    """-> (ogg [N_OGG, F_OGG], glob [G_GLOB]) float32; righe oggetto vuote = tutto 0 (presente = 0)."""
    ogg = np.zeros((N_OGG, F_OGG), np.float32)
    for i, o in enumerate(ordina_oggetti(st)[:N_OGG]):
        ogg[i] = codifica_oggetto(o, st)
    g = np.empty(G_GLOB, np.float32)
    st = dict(st); st["_lont"] = _lont({"lontani": st.get("lontani")})
    for i, (_, fn, s) in enumerate(GLOB_CAMPI):
        g[i] = fn(st) / s
    return ogg, np.clip(g, -5.0, 5.0)


def codifica_sequenza(sts):
    """sts = lista di st (dal piu' vecchio), si usano gli ultimi STORIA; se meno, si ripete il primo."""
    sts = list(sts)[-STORIA:]
    sts = [sts[0]] * (STORIA - len(sts)) + sts
    P = [codifica_passo(s) for s in sts]
    return np.stack([p[0] for p in P]), np.stack([p[1] for p in P])


def firma():
    """impronta stabile del tensore: nomi e scale delle colonne, N_OGG, STORIA (12 caratteri di sha256)."""
    import hashlib
    t = "|".join([str(N_OGG), str(STORIA)] + [f"{n}/{s!r}" for n, _, s in OGG_CAMPI] + ["#"] + [f"{n}/{s!r}" for n, _, s in GLOB_CAMPI])
    return hashlib.sha256(t.encode()).hexdigest()[:12]


def descrizione():
    return dict(VERSIONE=VERSIONE, firma=firma(), N_OGG=N_OGG, F_OGG=F_OGG, G_GLOB=G_GLOB, STORIA=STORIA, ogg=OGG_NOMI, glob=GLOB_NOMI)
