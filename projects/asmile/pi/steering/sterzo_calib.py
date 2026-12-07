#!/usr/bin/env python3
"""sterzo_calib.py — UNICA porta per leggere l'encoder sterzo (AMT22 sul piantone), PER UNITA' e PER EPOCA. Pi e Mac.

Daniele 07/12: dopo il rimontaggio del 04/12 l'encoder di #001 ha il VERSO INVERTITO (centro 2440, dx 344, sx 4520: il valore
SALE verso SINISTRA); fino al 04/12 saliva verso DESTRA (centro 4112, prima 6606). "Verifica in ogni posto dove c'era lettura,
dal Pi al maestro, e correggi tutto." Da qui: nessun centro, verso, finecorsa o rapporto scritto nel codice.

Fonte: config/epoche_sterzo_<unita>.json (epoche con data VERA di inizio/fine). Convenzione FISSA: gradi di colonna dal centro,
+ = DESTRA, qualunque sia il verso fisico dell'encoder.

Mac / dati registrati:
    cal = calib_file(path_sensori)              # epoca dalla data VERA (colonna wall) del file
    cal = calib("2026-11-25T10:00")              # epoca da una data
    gradi(raw, cal), passi(raw, cal)            # + = destra (anche array numpy)
    Corridoio(unita, calib=cal)                  # il dict ha il formato di steering_limits_<unita>.json
Pi / script che comandano il VESC:
    cal = calib_bordo("asmile-001")              # /data/steering_limits_<unita>.json + ultima epoca: rifiuta se incompleta,
                                                 # se il verso non e' dichiarato, se non coincide con l'epoca, se manca il rapporto
    lim = limiti_raw(cal, margine_passi)         # finecorsa in raw (lo/hi e dx/sx), wrap gestito attorno al centro
    segno_su(cal)                                # segno del comando motore (corrente/erpm) che fa SALIRE l'encoder
Solo json/os/datetime (numpy opzionale): gira sul Pi senza dipendenze nuove.
"""
import datetime
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
CONFIG_DIR = os.path.join(ROOT, "config")
DATA_DIR = "/data"
REPO_PI = "/home/asmile/wip/Moving-One-Billion-People-/projects/asmile"
DATA_FINTA = "2026-10-30"          # orologio del Pi prima dell'NTP: mai una data vera


class CalibSterzoErrore(ValueError):
    """Calib sterzo assente, incompleta o incoerente: chi comanda il VESC si ferma."""


def _nome(unita):
    return unita.replace("asmile-", "")


def _verso_da_testo(s):
    s = str(s or "").upper()
    dx, sx = "DX" in s, "SX" in s
    if dx == sx:
        raise CalibSterzoErrore(f"verso encoder non dichiarato o ambiguo: {s!r} (serve 'DX' o 'SX')")
    return 1 if dx else -1


# ------------------------------------------------------------------------------------------------ epoche
def file_epoche(unita="asmile-001", path=None):
    cand = [path] if path else [os.path.join(CONFIG_DIR, f"epoche_sterzo_{_nome(unita)}.json"),
                                os.path.join(DATA_DIR, f"epoche_sterzo_{_nome(unita)}.json"),
                                os.path.join(REPO_PI, "config", f"epoche_sterzo_{_nome(unita)}.json")]
    for p in cand:
        if p and os.path.exists(p):
            return p
    raise CalibSterzoErrore(f"epoche sterzo di {unita} non trovate ({cand})")


def epoche(unita="asmile-001", path=None):
    d = json.load(open(file_epoche(unita, path)))
    if d.get("unita") != unita:
        raise CalibSterzoErrore(f"epoche sterzo di {d.get('unita')}, non di {unita}: nessun fallback fra unita'")
    return d


def _iso(quando):
    if quando is None:
        return None
    if isinstance(quando, datetime.datetime):
        return quando.isoformat(timespec="seconds")
    if isinstance(quando, (int, float)):
        return datetime.datetime.fromtimestamp(float(quando)).isoformat(timespec="seconds")   # ora locale, come wall del Pi
    s = str(quando).strip().replace(" ", "T")
    if len(s) == 8 and s.isdigit():                       # 20261125
        s = f"{s[:4]}-{s[4:6]}-{s[6:]}"
    return s


def epoca(quando=None, unita="asmile-001", path=None):
    """Epoca valida in `quando` (ISO 'YYYY-MM-DD[THH:MM[:SS]]', datetime, secondi epoch locali). None = ultima (Pi, oggi)."""
    d = epoche(unita, path)
    ep = d["epoche"]
    q = _iso(quando)
    if q is None:
        e = ep[-1]
    else:
        if not q[:4].isdigit() or q[:10] == DATA_FINTA:
            raise CalibSterzoErrore(f"data {q!r} non vera (orologio finto {DATA_FINTA} o vuota): serve la data vera del file (colonna wall)")
        e = None
        for x in ep:
            if (x.get("dal") is None or q >= x["dal"]) and (x.get("al") is None or q < x["al"]):
                e = x
        if e is None:
            raise CalibSterzoErrore(f"nessuna epoca sterzo di {unita} copre {q}")
    return _completa(d, e, unita)


def _completa(d, x, unita):
    out = dict(x)
    for k in ("deg_per_step", "encoder_bits", "encoder_steps_per_rev", "motore"):
        out[k] = d[k]
    out["unita"] = unita
    return out


def epoca_nome(nome, unita="asmile-001", path=None):
    """Epoca per nome (es. '09/11', '13/11-04/12'): per gli script che lavorano su un giorno preciso."""
    d = epoche(unita, path)
    for x in d["epoche"]:
        if x["nome"] == nome:
            return _completa(d, x, unita)
    raise CalibSterzoErrore(f"epoca {nome!r} non esiste per {unita}")


def calib_da_epoca(e, centro=None):
    """dict nel formato di steering_limits_<unita>.json (quello che Corridoio/CorridoioDueLetture leggono)."""
    c = e["centro"] if centro is None else int(centro)
    if c is None:
        raise CalibSterzoErrore(f"epoca {e['nome']!r}: centro non misurato ({e.get('centro_stimato', 'nessuna stima')}): "
                                f"usa calib(..., raw_sessione=...) o scarta i dati")
    v = _verso_da_testo(e["sale_verso"])
    dps = float(e["deg_per_step"]); cpr = int(e["encoder_steps_per_rev"])
    cal = {"unit": e["unita"], "epoca": e["nome"], "encoder_bits": int(e["encoder_bits"]), "encoder_steps_per_rev": cpr,
           "deg_per_step": dps, "encoder_center_raw": int(c),
           "encoder_pos_increases_to": "DX (destra)" if v > 0 else "SX (sinistra)",
           "rapporto_motore_piantone": e.get("rapporto_motore_piantone"),
           "giri_elettrici_per_giro_piantone": e.get("giri_elettrici_per_giro_piantone"), "motore": e.get("motore"),
           "dritto_vero_deg": e.get("dritto_vero_deg"), "centro_stimato": centro is not None}
    for lato in ("dx", "sx"):
        r = e.get(f"{lato}_max")
        if r is not None:
            cal[f"encoder_{lato}_max_raw"] = int(r)
            st = _wrap(int(r) - int(c), cpr)
            cal[f"delta_{lato}_steps"] = st
            cal[f"delta_{lato}_deg"] = round(st * dps, 2)            # come steering_limits: segno dei passi GREZZI
            cal[f"gradi_{lato}_max"] = round(v * st * dps, 2)        # + = destra
    for k in ("limite_sw_dx_raw", "limite_sw_sx_raw"):
        if e.get(k) is not None:
            cal[k] = int(e[k])
    if e.get("ripetibilita_centro_deg") is not None:
        cal["center_repeatability_deg"] = e["ripetibilita_centro_deg"]
    return cal


def calib(quando=None, unita="asmile-001", raw_sessione=None, path=None):
    """calib (formato steering_limits) dell'epoca di `quando`. Epoca senza centro misurato: centro = mediana di raw_sessione."""
    e = epoca(quando, unita, path)
    centro = None
    if e["centro"] is None and raw_sessione is not None and e.get("centro_stimato") == "mediana_sessione":
        import math
        import statistics
        vals = [float(x) for x in raw_sessione if x is not None and not math.isnan(float(x))]
        if not vals:
            raise CalibSterzoErrore(f"epoca {e['nome']!r}: nessuna lettura dell'encoder per stimare il centro")
        centro = int(statistics.median(vals))
    return calib_da_epoca(e, centro)


def data_vera_file(path):
    """Prima data VERA (colonna wall, non 2026-10-30) di un file sensori del sensor_hub. '' se non c'e'.
    Piu' file dello stesso avvio uniti con '+' (prove_corridoio.carica): conta il primo."""
    path = path.split("+")[0]
    if not os.path.exists(path):
        return ""
    with open(path) as fh:
        h = fh.readline().strip().split(",")
        if "wall" not in h:
            return ""
        iw = h.index("wall")
        for l in fh:
            r = l.split(",")
            w = r[iw] if len(r) > iw else ""
            if w[:4] == "2026" and w[:10] != DATA_FINTA:
                return w[:19]
    return ""


def calib_file(path, unita="asmile-001", raw_sessione=None):
    """calib dell'epoca del file sensori (data VERA dalla colonna wall). Senza data vera: errore (mai indovinare il verso)."""
    q = data_vera_file(path)
    if not q:
        raise CalibSterzoErrore(f"{os.path.basename(path)}: nessuna data vera nella colonna wall: epoca sterzo sconosciuta")
    return calib(q, unita, raw_sessione)


# ------------------------------------------------------------------------------------------------ conversioni
def _wrap(d, cpr=16384):
    return (d + cpr // 2) % cpr - cpr // 2


def verso(cal):
    """+1 se l'encoder SALE verso DESTRA, -1 se sale verso SINISTRA. Non dichiarato -> errore."""
    return _verso_da_testo(cal.get("encoder_pos_increases_to"))


def passi(raw, cal):
    """passi dal centro della calib, + = destra (scalare o array numpy), wrap del giro gestito."""
    cpr = 1 << int(cal.get("encoder_bits", 14)); c = int(cal["encoder_center_raw"]); v = verso(cal)
    try:
        import numpy as np
        if isinstance(raw, np.ndarray):
            return v * (((raw - c) + cpr // 2) % cpr - cpr // 2)
    except ImportError:
        pass
    return v * _wrap(int(raw) - c, cpr)


def gradi(raw, cal):
    """gradi di colonna dal centro della calib, + = destra."""
    return passi(raw, cal) * float(cal["deg_per_step"])


def raw_da_gradi(deg, cal):
    """raw encoder per un angolo di colonna (+ = destra)."""
    cpr = 1 << int(cal.get("encoder_bits", 14))
    return int(round(int(cal["encoder_center_raw"]) + verso(cal) * deg / float(cal["deg_per_step"]))) % cpr


def dritto_vero_deg(cal):
    """(gradi, misurato?) del dritto VERO rispetto al centro della calib; None nell'epoca = 0 e False (da rimisurare)."""
    d = cal.get("dritto_vero_deg")
    return (0.0, False) if d is None else (float(d), True)


# ------------------------------------------------------------------------------------------------ bordo (VESC)
CAMPI_BORDO = ("encoder_center_raw", "encoder_dx_max_raw", "encoder_sx_max_raw", "deg_per_step")


def calib_bordo(unita="asmile-001", path=None, epoche_path=None, max_ripetibilita_deg=None):
    """Calib per chi COMANDA lo sterzo: /data/steering_limits_<unita>.json (scritto da calibrate_steering_limits.py) controllata
    contro l'ultima epoca di config/epoche_sterzo_<unita>.json. Rifiuta (CalibSterzoErrore) se: file assente/altra unita',
    non 14 bit, centro/dx/sx mancanti, verso non dichiarato, dx/sx dalla parte sbagliata rispetto al verso, ampiezze assurde,
    ripetibilita' oltre max_ripetibilita_deg, file del Pi diverso dall'ultima epoca, rapporto motore:piantone non dichiarato."""
    p = path or os.path.join(DATA_DIR, f"steering_limits_{unita}.json")
    if not os.path.exists(p):
        raise CalibSterzoErrore(f"manca {p}: calibra prima lo sterzo di {unita} (nessun fallback)")
    try:
        cal = json.load(open(p))
    except (OSError, ValueError) as ex:
        raise CalibSterzoErrore(f"calib illeggibile {p}: {ex}")
    if cal.get("unit") != unita:
        raise CalibSterzoErrore(f"calib di un'altra unita' ({cal.get('unit')}): rifiuto")
    if cal.get("encoder_bits") != 14 or cal.get("encoder_steps_per_rev") != 16384:
        raise CalibSterzoErrore("calib non a 14 bit / 16384 passi: rifiuto")
    for k in CAMPI_BORDO:
        if not isinstance(cal.get(k), (int, float)) or isinstance(cal.get(k), bool):
            raise CalibSterzoErrore(f"calib senza campo numerico '{k}' (centro, dx max, sx max servono tutti): rifiuto")
    v = verso(cal)                                   # rifiuta se non dichiarato
    cpr = 16384; c = int(cal["encoder_center_raw"])
    for k in ("encoder_center_raw", "encoder_dx_max_raw", "encoder_sx_max_raw"):
        if not 0 <= int(cal[k]) < cpr:
            raise CalibSterzoErrore(f"{k} fuori range 0..{cpr - 1}: rifiuto")
    pdx, psx = passi(int(cal["encoder_dx_max_raw"]), cal), passi(int(cal["encoder_sx_max_raw"]), cal)
    if not (pdx > 0 and psx < 0):
        raise CalibSterzoErrore(f"dx max / sx max dalla parte sbagliata per il verso dichiarato ({cal['encoder_pos_increases_to']}): "
                                f"dx {pdx:+d} passi, sx {psx:+d} passi (+ = destra). Verso o finecorsa sbagliati: rifiuto")
    dps = float(cal["deg_per_step"])
    for nome, st in (("dx", pdx), ("sx", psx)):
        if not 10.0 <= abs(st) * dps <= 70.0:
            raise CalibSterzoErrore(f"finecorsa {nome} a {st * dps:+.1f} gradi: fuori da 10..70, calib assurda: rifiuto")
    rip = cal.get("center_repeatability_deg")
    if max_ripetibilita_deg is not None:
        if not isinstance(rip, (int, float)):
            raise CalibSterzoErrore("calib senza campo numerico 'center_repeatability_deg': rifiuto")
        if abs(rip) > max_ripetibilita_deg:
            raise CalibSterzoErrore(f"center_repeatability_deg > {max_ripetibilita_deg:g}: centro non affidabile, rifare la calibrazione")
    # coerenza con l'ultima epoca (una sola verita': il file del Pi e l'epoca del repo devono dire la stessa cosa)
    e = epoca(None, unita, epoche_path)
    attese = {"encoder_center_raw": e["centro"], "encoder_dx_max_raw": e["dx_max"], "encoder_sx_max_raw": e["sx_max"]}
    for k, x in attese.items():
        if x is None or int(cal[k]) != int(x):
            raise CalibSterzoErrore(f"{k} del Pi = {cal[k]} ma l'ultima epoca ({e['nome']}) dice {x}: aggiornare "
                                    f"config/epoche_sterzo_{_nome(unita)}.json o rifare gli zeri. Rifiuto")
    if _verso_da_testo(e["sale_verso"]) != v:
        raise CalibSterzoErrore(f"verso del Pi ({cal['encoder_pos_increases_to']}) diverso dall'ultima epoca ({e['sale_verso']}): rifiuto")
    if abs(float(e["deg_per_step"]) - dps) > 1e-6:
        raise CalibSterzoErrore("deg_per_step del Pi diverso dall'epoca: rifiuto")
    r = e.get("rapporto_motore_piantone")
    if not isinstance(r, (int, float)) or isinstance(r, bool) or r <= 0:
        raise CalibSterzoErrore(f"rapporto motore:piantone non dichiarato nell'epoca {e['nome']!r}: rifiuto")
    m = e.get("motore") or {}
    try:
        _verso_da_testo(m.get("corrente_positiva_porta_a"))
    except CalibSterzoErrore:
        raise CalibSterzoErrore("epoca senza motore.corrente_positiva_porta_a (DX/SX): segno del motore sconosciuto, rifiuto")
    out = dict(cal)
    g = e.get("giri_elettrici_per_giro_piantone")
    if not isinstance(g, (int, float)) or isinstance(g, bool) or g <= 0:
        raise CalibSterzoErrore(f"giri elettrici per giro di piantone non dichiarati nell'epoca {e['nome']!r}: rifiuto")
    out.update(epoca=e["nome"], rapporto_motore_piantone=float(r), giri_elettrici_per_giro_piantone=float(g), motore=m, calib_path=p,
               dritto_vero_deg=e.get("dritto_vero_deg"))
    for k in ("limite_sw_dx_raw", "limite_sw_sx_raw"):
        if k not in out and e.get(k) is not None:
            out[k] = int(e[k])
    return out


def limiti_raw(cal, margine_passi=0):
    """Finecorsa (meno margine) in raw 'srotolati' attorno al centro: dict(lo, hi, dx, sx). lo<hi sempre; dx/sx dicono da che
    parte e' la destra (con verso invertito dx < sx). Confronti fatti su c + passi_grezzi (vedi srotola)."""
    c = int(cal["encoder_center_raw"]); cpr = 1 << int(cal.get("encoder_bits", 14)); v = verso(cal)
    ddx = _wrap(int(cal["encoder_dx_max_raw"]) - c, cpr); dsx = _wrap(int(cal["encoder_sx_max_raw"]) - c, cpr)
    dx = c + ddx - v * margine_passi              # rientra verso il centro di margine_passi
    sx = c + dsx + v * margine_passi
    return dict(lo=min(dx, sx), hi=max(dx, sx), dx=dx, sx=sx)


def srotola(raw, cal):
    """raw -> centro + passi grezzi col wrap (da confrontare con limiti_raw)."""
    c = int(cal["encoder_center_raw"]); cpr = 1 << int(cal.get("encoder_bits", 14))
    return c + _wrap(int(raw) - c, cpr)


def segno_su(cal):
    """Segno del comando motore (corrente/duty/erpm positivi o negativi) che fa SALIRE l'encoder, dal verso dell'encoder e dal
    verso fisico del motore (epoca: motore.corrente_positiva_porta_a). 09/11-04/12 (sale verso DX, + porta a SX): -1. Dal 07/12: +1."""
    m = cal.get("motore") or {}
    dir_pos = _verso_da_testo(m.get("corrente_positiva_porta_a"))     # +1 se comando positivo -> manubrio a DESTRA
    return verso(cal) * dir_pos


def passi_per_giro_elettrico(cal):
    """count encoder piantone per un giro ELETTRICO del motore (cambia col rapporto: 1:5 -> ~449, 1:18,75 -> ~120)."""
    return (1 << int(cal.get("encoder_bits", 14))) / float(cal["giri_elettrici_per_giro_piantone"])


def erpm_per_deg_s(cal):
    """ERPM del motore per 1 grado/s di manubrio (giri elettrici al minuto)."""
    return float(cal["giri_elettrici_per_giro_piantone"]) * 60.0 / 360.0


def lato_raw(direzione, cal):
    """+1 se andare verso `direzione` ('dx'/'sx') vuol dire encoder che SALE, -1 se SCENDE."""
    d = direzione.lower()
    if d not in ("dx", "sx"):
        raise CalibSterzoErrore(f"direzione {direzione!r}: 'dx' o 'sx'")
    return verso(cal) * (1 if d == "dx" else -1)


def nome_lato(delta_raw, cal):
    """'DX'/'SX': da che parte va il manubrio se l'encoder cambia di delta_raw."""
    return "DX" if delta_raw * verso(cal) > 0 else "SX"
