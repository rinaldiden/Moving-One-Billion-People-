"""dataset.py -- dagli st salvati (estrai_st.py) ai tensori + bersagli di fase A.
 * tensori per sessione in ~/.asmile_seg_models/decisore/tensori/<sess>.npz (cache; si rifa' se codifica.py cambia: chiave = hash dei campi)
 * bersagli = uscita della versione di regole scelta, FILTRATA da regole_buone.json:
     buona                -> dentro (con qualunque versione)
     buona dopo D082      -> dentro SOLO con la versione D082 (v1221); con la 1.2.16 e' fuori
     tolta (SN)           -> fuori
     regola non nel set   -> fuori (Z0 bici ferma, C7, MR, ... li decide il capo/Daniele se entrano)
     '-' (nessuna regola) -> dentro, bersaglio 'niente'
   bici ferma (ferma, v < 0,3) -> fuori: e' il pavimento (tetto), non un bersaglio.
 * il PAVIMENTO e' calcolato a parte (pavimento.py) e salvato accanto: non e' un bersaglio.
 * giorni: split per GIORNO. Il giorno del BANCO INTATTO (BANCO_INTATTO.md) NON si carica: giorni_lavoro() lo toglie e carica_*() rifiuta
   la sua sessione se non c'e' ASMILE_BANCO_INTATTO_PROMOZIONE=1 (da usare solo per la promozione, mai nel lavoro).
"""
import glob, gzip, hashlib, json, os, pickle, re, sys
import numpy as np
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import codifica as C            # noqa: E402
import pavimento as PV          # noqa: E402

# 26/12: di default gli st della catena VERA 1.3.0 (estrai_st.py v2); ASMILE_DECISORE_ST=st per quelli vecchi della 1.2.16
_ST = os.environ.get("ASMILE_DECISORE_ST", "st130")
ST_DIR = os.path.expanduser(f"~/.asmile_seg_models/decisore/{_ST}")
TEN_DIR = os.path.expanduser(f"~/.asmile_seg_models/decisore/tensori_{_ST}" if _ST != "st" else "~/.asmile_seg_models/decisore/tensori")
VERSIONI_D082 = ("v1221", "v130")          # versioni di regole che contengono le D082 (la 1.3.0 = 1.2.22 = 1.2.21 + tempi)
AZIONI = ("niente", "allerta", "rallenta", "frena_dolce", "stop_linea", "emergenza", "sterzo_correzione")
AZ_IDX = {a: i for i, a in enumerate(AZIONI)}
LATI = (None, "sx", "dx")
FRENI = ("frena_dolce", "stop_linea", "emergenza")
# stato delle regole vinte dalle regole 'buone' (regole_buone.json), letto qui e non copiato
def _json():
    return json.load(open(os.path.join(QUI, "regole_buone.json")))


def stato_regole():
    S = {r["regola"]: r["stato"] for r in _json()["regole"]}
    return S


def regole_dentro(versione):
    """insieme degli id regola accettati come bersaglio per questa versione"""
    ok = set()
    for r, s in stato_regole().items():
        if s.startswith("buona dopo D082"):
            if versione in VERSIONI_D082:
                ok.add(r)
        elif s.startswith("buona"):
            ok.add(r)
    return ok | {"-"}           # "in rifacimento", "dubbia", "tolta": fuori dal bersaglio


def regole_elenco():
    """classi del 'regola' head: tutte le regole buone (ordine del file) + '-' + 'altro' (mai bersaglio)"""
    return ["-"] + [r["regola"] for r in _json()["regole"] if r["stato"].startswith("buona")]


def sha_regole(sess):
    """sha delle regole con cui sono stati etichettati gli st di questa sessione (per versione)"""
    m = pickle.load(gzip.open(os.path.join(ST_DIR, f"{sess}.pkl.gz"), "rb"))["meta"]
    return {n: m["regole_file"][n]["sha256"] for n in m["regole_file"]}


def giorno(sess):
    return sess.split("_")[1]


def banco_intatto():
    p = os.path.join(QUI, "BANCO_INTATTO.md")
    if not os.path.exists(p):
        return set()
    return set(re.findall(r"GIORNO_INTATTO:\s*(\d{8})", open(p).read()))


def sessioni():
    return sorted(os.path.basename(f)[:-7] for f in glob.glob(os.path.join(ST_DIR, "session_*.pkl.gz")))


def giorni_lavoro():
    g = sorted({giorno(s) for s in sessioni()} - banco_intatto())
    return g


def _guardia(sess):
    if giorno(sess) in banco_intatto() and os.environ.get("ASMILE_BANCO_INTATTO_PROMOZIONE") != "1":
        raise PermissionError(f"{sess}: giorno del BANCO INTATTO, mai guardato (BANCO_INTATTO.md)")


def _chiave():
    return hashlib.sha256((",".join(C.OGG_NOMI) + "|" + ",".join(C.GLOB_NOMI) + open(os.path.join(QUI, "pavimento.py")).read()).encode()).hexdigest()[:12]


def tensori(sess):
    _guardia(sess)
    os.makedirs(TEN_DIR, exist_ok=True)
    p = os.path.join(TEN_DIR, f"{sess}.npz")
    k = _chiave()
    if os.path.exists(p):
        z = np.load(p, allow_pickle=True)
        if str(z["chiave"]) == k:
            return {n: z[n] for n in z.files}
    d = pickle.load(gzip.open(os.path.join(ST_DIR, f"{sess}.pkl.gz"), "rb"))
    R = d["recs"]; T = len(R)
    ogg = np.zeros((T, C.N_OGG, C.F_OGG), np.float16); glob_ = np.zeros((T, C.G_GLOB), np.float32)
    pav_az = np.zeros(T, np.int8); pav_dec = np.zeros(T, np.float32); ferma = np.zeros(T, bool); v = np.zeros(T, np.float32); t = np.zeros(T)
    out = dict(chiave=np.array(k), sess=np.array(sess), t=t, v=v, ferma=ferma, ogg=ogg, glob=glob_, pav_az=pav_az, pav_dec=pav_dec)
    vers = list(d["meta"]["versioni"])
    lab = {n: dict(az=np.zeros(T, np.int8), regola=np.empty(T, object), decel=np.zeros(T, np.float32), lato=np.zeros(T, np.int8),
                   sterzo_m=np.zeros(T, np.float32), err=np.zeros(T, bool)) for n in vers}
    for i, r in enumerate(R):
        o, g = C.codifica_passo(r["st"]); ogg[i], glob_[i] = o, g
        t[i], v[i] = r["t"], r["v"]; ferma[i] = bool(r["st"].get("ferma")) or r["v"] < 0.3
        p_ = PV.pavimento(r["st"]); pav_az[i] = AZ_IDX[p_["azione"]]; pav_dec[i] = p_["decel"]
        for n in vers:
            x = r["dec"][n]
            L = lab[n]
            if "errore" in x:
                L["err"][i] = True; L["regola"][i] = "ERR"; continue
            L["az"][i] = AZ_IDX[x["azione"]]; L["regola"][i] = x["regola"] or "-"; L["decel"][i] = x["decel"] or 0.0
            L["lato"][i] = LATI.index(x["sterzo_lato"]) if x["sterzo_lato"] in LATI else 0
            L["sterzo_m"][i] = x["sterzo_m"] or 0.0
    for n in vers:
        for kk, vv in lab[n].items():
            out[f"{n}__{kk}"] = vv.astype(str) if kk == "regola" else vv
    out["versioni"] = np.array(vers)
    np.savez_compressed(p, **out)
    return {n: out[n] for n in out}


def finestre(T, i0=0):
    """indici [T,5] delle righe della storia (clamp all'inizio della sessione: ripete il primo passo, come codifica_sequenza)"""
    base = np.arange(T)[:, None] + np.arange(-(C.STORIA - 1), 1)[None, :]
    return np.clip(base, 0, T - 1)


def bersagli(Z, versione):
    """-> dict(valido[T], az, regola_idx, decel, lato, sterzo_m, motivo_fuori) con i filtri di regole_buone.json"""
    ok_r = regole_dentro(versione)
    reg = Z[f"{versione}__regola"].astype(str)
    az = Z[f"{versione}__az"].astype(int)
    elenco = regole_elenco(); idx = {r: i for i, r in enumerate(elenco)}
    ferma = Z["ferma"]; err = Z[f"{versione}__err"]
    fuori = np.full(len(reg), "", object)
    fuori[ferma] = "ferma"
    for i, r in enumerate(reg):
        if fuori[i]:
            continue
        if err[i]:
            fuori[i] = "errore_regole"
        elif r not in ok_r:
            st = stato_regole().get(r)
            st = st or ""
            fuori[i] = ("tolta" if st.startswith("tolta") else "in_rifacimento" if st.startswith("in rifacimento") else "dubbia" if st.startswith("dubbia")
                        else "buona_dopo_D082_con_versione_vecchia" if st.startswith("buona dopo") else "regola_non_nel_set")
    valido = fuori == ""
    ri = np.array([idx.get(r, 0) for r in reg])
    return dict(valido=valido, az=az, regola_idx=ri, regola=reg, decel=Z[f"{versione}__decel"], lato=Z[f"{versione}__lato"].astype(int),
                sterzo_m=Z[f"{versione}__sterzo_m"], fuori=fuori)


if __name__ == "__main__":
    for s in sessioni():
        Z = tensori(s)
        for n in Z["versioni"]:
            B = bersagli(Z, str(n))
            print(s, n, "passi", len(Z["t"]), "validi", int(B["valido"].sum()))
