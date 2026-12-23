#!/usr/bin/env python3
"""esposizione.py — km e ore in movimento di #001, contati SOLO dall'encoder ruota (V-25 / PMS).

Regola (Daniele 21/12): la velocita' viene solo dall'encoder ruota (enc_wheel_cum), mai da GPS o limiter.
Stessa fonte e stessa finestra di training/virtuale/velocita_ruota.py (0,3-0,5 s all'indietro,
m/count da config/corridoio_001.json). SOLO LETTURA: non scrive altro che verify/results/.

Uso:  python3 verify/esposizione.py [--root DIR] [--out DIR] [--data AAAA-MM-GG]

Per ogni sensors_*.csv sotto la radice (copie identiche contate una volta) calcola km e ore con la
bici in moto; marca le sessioni con data finta (orologio 30/10 dell'avvio, o fuori dal periodo del
progetto); ricava la versione di guida solo se nella stessa cartella c'e' un file json di bordo con
"asmile-v<versione>_" nel nome, altrimenti "n/d". Scarta le finestre con velocita' impossibile (glitch encoder).
"""
import argparse, csv, glob, hashlib, json, os, re, sys, datetime

QUI = os.path.dirname(os.path.abspath(__file__))
PROGETTO = os.path.dirname(QUI)
RADICE_DEFAULT = os.path.join(PROGETTO, "asmile-loggers", "asmile-001")
OUT_DEFAULT = os.path.join(QUI, "results")

M_PER_COUNT_DEFAULT = 2.1219e-05      # m per count encoder ruota (taratura metro 9/11)
FINESTRA_MS, MIN_MS = 500, 300        # come velocita_ruota.py
V_MOTO = 0.3                          # m/s: sotto = fermo (jitter encoder +-1 count non conta)
V_MAX = 8.0                           # m/s (28,8 km/h): sopra = glitch (umano max 19,9 km/h = 5,5 m/s)
GAP_MAX_MS = 200                      # un buco piu' lungo nel log non si conta come moto
DATA_FINTA = "2026-10-30"             # orologio finto all'avvio di #001 (memoria 001_orologio_finto_30ott)
INIZIO_PROGETTO = "2026-10-01"
NOME_RE = re.compile(r"^sensors_(\d{8})_(\d{6})(?:_[0-9a-f]{8})?\.csv$")


def m_per_count():
    try:
        with open(os.path.join(PROGETTO, "config", "corridoio_001.json")) as f:
            return float(json.load(f)["m_per_count_ruota"])
    except (OSError, ValueError, KeyError):
        return M_PER_COUNT_DEFAULT


def leggi_serie(percorso):
    """(wall_prima_riga, [t_ms], [cum]) tollerando byte NUL e righe tronche (SD, spegnimenti)."""
    t, cum, wall0 = [], [], None
    with open(percorso, "rb") as f:
        testa = f.readline().replace(b"\x00", b"").decode("utf-8", "replace").strip().split(",")
        try:
            it, iw, ic = testa.index("t_ms"), testa.index("wall"), testa.index("enc_wheel_cum")
        except ValueError:
            return None, t, cum
        for raw in f:
            p = raw.replace(b"\x00", b"").decode("utf-8", "replace").strip().split(",")
            if len(p) <= max(it, iw, ic):
                continue
            try:
                tm, c = int(p[it]), int(p[ic])
            except ValueError:
                continue
            if wall0 is None and p[iw]:
                wall0 = p[iw]
            t.append(tm)
            cum.append(c)
    return wall0, t, cum


def calcola(t, cum, mpc):
    """-> dict(km, ore, vmax_kmh, finestre, scartate). Moto = |v| in [V_MOTO, V_MAX] su finestra 0,3-0,5 s."""
    dist = tempo = 0.0
    vmax = 0.0
    finestre = scartate = 0
    i = 0
    for j in range(1, len(t)):
        dtj = t[j] - t[j - 1]
        if dtj <= 0:                      # il tempo torna indietro: nuovo segmento, riparti
            i = j
            continue
        while t[j] - t[i] > FINESTRA_MS:
            i += 1
        dt = t[j] - t[i]
        if dt < MIN_MS:
            continue
        finestre += 1
        v = abs(cum[j] - cum[i]) * mpc / (dt / 1000.0)
        if v > V_MAX:
            scartate += 1
            continue
        if v >= V_MOTO and dtj <= GAP_MAX_MS:
            dist += v * dtj / 1000.0
            tempo += dtj / 1000.0
            vmax = max(vmax, v)
    return {"km": dist / 1000.0, "ore": tempo / 3600.0, "vmax_kmh": vmax * 3.6,
            "finestre": finestre, "scartate": scartate}


def data_sessione(wall0, nome):
    """(data 'AAAA-MM-GG', finta bool, motivo). Finta = 30/10 o fuori dal periodo del progetto o futuro."""
    m = NOME_RE.match(nome)
    d_nome = "%s-%s-%s" % (m.group(1)[:4], m.group(1)[4:6], m.group(1)[6:]) if m else None
    d_wall = wall0[:10] if wall0 and re.match(r"\d{4}-\d{2}-\d{2}", wall0) else None
    d = d_wall or d_nome or "n/d"
    oggi = datetime.date.today().isoformat()
    if DATA_FINTA in (d_wall, d_nome):
        return d, True, "orologio finto 30/10"
    if d == "n/d":
        return d, True, "data assente"
    if d < INIZIO_PROGETTO or d > oggi:
        return d, True, "data fuori periodo"
    return d, False, ""


def versione_guida(cartella):
    v = set()
    for f in glob.glob(os.path.join(cartella, "*asmile-v*_*.json")):
        m = re.search(r"asmile-(v[0-9][0-9.]*[a-z]?)_", os.path.basename(f))
        if m:
            v.add(m.group(1))
    return "+".join(sorted(v)) if v else "n/d"


def trova(radice):
    visti, per_chiave, out = {}, {}, []
    for p in sorted(glob.glob(os.path.join(radice, "**", "sensors_*.csv"), recursive=True)):
        if not NOME_RE.match(os.path.basename(p)):
            continue
        with open(p, "rb") as fh:
            h = hashlib.sha1(fh.read()).hexdigest()
        if h in visti:
            continue                      # copia identica
        visti[h] = p
        out.append(p)
    return out


def analizza(radice):
    mpc = m_per_count()
    righe, chiavi = [], {}
    for p in trova(radice):
        nome = os.path.basename(p)
        wall0, t, cum = leggi_serie(p)
        if not t:
            continue
        r = calcola(t, cum, mpc)
        data, finta, motivo = data_sessione(wall0, nome)
        riga = {
            "file": os.path.relpath(p, radice), "sessione": nome[len("sensors_"):-len(".csv")],
            "data": data, "data_finta": "si" if finta else "no", "motivo_data": motivo,
            "versione": versione_guida(os.path.dirname(p)),
            "righe": len(t), "durata_s": round((t[-1] - t[0]) / 1000.0, 1),
            "km": round(r["km"], 3), "ore_moto": round(r["ore"], 3), "vmax_kmh": round(r["vmax_kmh"], 1),
            "finestre_scartate": r["scartate"],
            "in_moto": "si" if r["km"] >= 0.01 else "no",
        }
        k = (wall0, t[0])                 # stessa sessione copiata troncata: tieni la piu' lunga
        if k in chiavi:
            if riga["righe"] <= righe[chiavi[k]]["righe"]:
                continue
            righe[chiavi[k]] = riga
            continue
        chiavi[k] = len(righe)
        righe.append(riga)
    return righe, mpc


CAMPI = ["file", "sessione", "data", "data_finta", "motivo_data", "versione", "righe", "durata_s",
         "km", "ore_moto", "vmax_kmh", "finestre_scartate", "in_moto"]


def riassunto(righe, mpc):
    def tot(rs):
        return sum(r["km"] for r in rs), sum(r["ore_moto"] for r in rs)
    vere = [r for r in righe if r["data_finta"] == "no"]
    finte = [r for r in righe if r["data_finta"] == "si"]
    moto = [r for r in righe if r["in_moto"] == "si"]
    L = ["# Esposizione #001 (solo encoder ruota, %.4e m/count)" % mpc, "",
         "- file sensori distinti: %d, di cui con moto (>= 10 m): %d" % (len(righe), len(moto)),
         "- TOTALE: %.2f km, %.2f h in movimento" % tot(righe),
         "- data vera: %.2f km, %.2f h (%d file)" % (*tot(vere), len(vere)),
         "- data FINTA (orologio 30/10 o fuori periodo): %.2f km, %.2f h (%d file): esposizione reale, giorno ignoto" % (*tot(finte), len(finte)),
         "", "## Per versione di guida (solo dove il log la dichiara)"]
    per_v = {}
    for r in righe:
        per_v.setdefault(r["versione"], []).append(r)
    for v in sorted(per_v):
        L.append("- %s: %.2f km, %.2f h (%d file)" % (v, *tot(per_v[v]), len(per_v[v])))
    L += ["", "## Per mese (solo data vera)"]
    per_m = {}
    for r in vere:
        per_m.setdefault(r["data"][:7], []).append(r)
    for m in sorted(per_m):
        L.append("- %s: %.2f km, %.2f h" % (m, *tot(per_m[m])))
    L += ["", "Metodo: |v| da enc_wheel_cum su finestra 0,3-0,5 s; moto = %.1f <= |v| <= %.1f m/s; finestre oltre il massimo scartate come glitch." % (V_MOTO, V_MAX),
          "Limite noto: l'encoder grezzo ha salti; il conteggio e' una stima, non una misura certificata (V-04 la confronta con un riferimento esterno)."]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=RADICE_DEFAULT)
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--data", default=datetime.date.today().isoformat())
    a = ap.parse_args(argv)
    if not os.path.isdir(a.root):
        print("radice non trovata: %s" % a.root, file=sys.stderr)
        return 3
    righe, mpc = analizza(a.root)
    os.makedirs(a.out, exist_ok=True)
    pc = os.path.join(a.out, "esposizione_%s.csv" % a.data)
    with open(pc, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPI)
        w.writeheader()
        w.writerows(righe)
    testo = riassunto(righe, mpc)
    with open(os.path.join(a.out, "esposizione_%s.md" % a.data), "w") as f:
        f.write(testo)
    print(testo)
    print("scritto", pc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
