#!/usr/bin/env python3
"""sterzo_calib.py — UNICA porta per leggere l'encoder sterzo (AMT22 sul piantone), PER UNITA' e PER EPOCA. Pi e Mac.

Daniele 07/12: dopo il rimontaggio del 04/12 l'encoder di #001 ha il VERSO INVERTITO (centro 2440, dx 344, sx 4520: il valore
SALE verso SINISTRA); fino al 04/12 saliva verso DESTRA (centro 4112, prima 6606). "Verifica in ogni posto dove c'era lettura,
dal Pi al maestro, e correggi tutto." Da qui: nessun centro, verso, finecorsa o rapporto scritto nel codice.

Fonte: config/epoche_sterzo_<unita>.json (epoche con data VERA di inizio/fine). Convenzione FISSA: gradi di MANUBRIO (colonna)
dal centro, + = DESTRA, qualunque sia il verso fisico dell'encoder e DOVE sta l'encoder.

09/12 (Daniele, montaggio nuovo): l'AMT22 si SPOSTA dal piantone all'uscita della 1:5 (albero della puleggia da 20 denti, cinghia
20:45 verso il piantone). Ogni epoca dichiara:
  sorgente_angolo            da dove viene l'angolo: "amt22_piantone" (fino al 07/12), "amt22_1to5" (dall'08/12),
                             domani "vesc_encoder" (AS5047P sul motore letto dalla VESC: previsto, NON ancora implementato -> rifiuto)
  rapporto_encoder_manubrio  giri di encoder per giro di manubrio: 1.0 sul piantone, 2.25 sulla 1:5 (45/20)
  rapporto_motore_piantone   giri di motore per giro di manubrio: 5 (09/11), 18.75 (07/12), 11.25 (08/12)
gradi(raw) = passi(raw) * deg_per_step / rapporto_encoder_manubrio. passi() restano passi GREZZI dell'encoder (+ = destra).
Encoder fuori dal piantone (rapporto != 1): la corsa NON deve attraversare il salto 16383->0 (zero dell'AMT22 messo fuori corsa),
quindi niente "giro" nelle conversioni: una lettura oltre il salto resta lontana e finisce fuori dai limiti (non si avvolge).
Epoche vecchie: risultati IDENTICI a prima (pi/steering/test_sterzo_calib_epoche.py contro la fotografia del 09/12).

Mac / dati registrati:
    cal = calib_file(path_sensori)              # epoca dalla data VERA (colonna wall) del file
    cal = calib("2026-11-25T10:00")              # epoca da una data
    gradi(raw, cal), passi(raw, cal)            # + = destra (anche array numpy)
    Corridoio(unita, calib=cal)                  # il dict ha il formato di steering_limits_<unita>.json
Pi / script che comandano il VESC:
    cal = calib_bordo("asmile-001")              # /data/steering_limits_<unita>.json + ultima epoca: rifiuta se incompleta,
                                                 # se il verso non e' dichiarato, se non coincide con l'epoca, se manca il rapporto
    lim = limiti_raw(cal, margine_passi)         # finecorsa in raw (lo/hi e dx/sx), wrap gestito attorno al centro
    gradi_per_passo(cal)                         # gradi di MANUBRIO per passo encoder (0,02197 sul piantone, /2,25 sulla 1:5)
    passi_da_gradi_manubrio(gradi, cal)          # quanti passi encoder fa un angolo di manubrio (soglie in count degli script)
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


# ------------------------------------------------------------------------------------------------ sorgente dell'angolo
# Da dove viene l'angolo di sterzo. Un'epoca nuova con un'altra sorgente = solo il suo nome qui (e il lettore che scrive il file).
SORGENTI = {
    "amt22_piantone": dict(file="/tmp/encoder_steer", giro_avvolto=True, implementata=True,
                           cosa="AMT22 sul piantone (ponte Arduino-USB), fino al 07/12"),
    "amt22_1to5": dict(file="/tmp/encoder_steer", giro_avvolto=False, implementata=True,
                       cosa="AMT22 sull'uscita della 1:5 (albero della 20 denti), letto in SPI diretto dal Pi (amt22_spi_sterzo.py)"),
    "amt22_piantone_1to1": dict(file="/tmp/encoder_steer", giro_avvolto=False, implementata=True,
                                cosa="17/12 (D041): AMT22 direttamente sotto il piantone, 1:1 col manubrio (letto in SPI dal Pi); il motore "
                                     "e' pilotato dal VESC con l'AS5048A sul suo albero"),
    "vesc_encoder": dict(file=None, giro_avvolto=False, implementata=False,
                         cosa="AS5047P sull'albero del motore letto dalla VESC (agents/rapporti/encoder_as5047p_scelta_20261207.md): "
                              "multi-giro (11,25 giri di motore per giro di manubrio), serve il lettore dalla VESC e un riferimento assoluto"),
}
SORGENTE_DEFAULT = "amt22_piantone"     # calib/epoche senza il campo (scritte prima del 09/12) = encoder sul piantone


def sorgente(cal):
    """Descrizione della sorgente dell'angolo dell'epoca/calib. Sorgente sconosciuta -> errore."""
    n = cal.get("sorgente_angolo") or SORGENTE_DEFAULT
    if n not in SORGENTI:
        raise CalibSterzoErrore(f"sorgente_angolo {n!r} sconosciuta (note: {sorted(SORGENTI)})")
    return dict(SORGENTI[n], nome=n)


def rapporto_encoder(cal):
    """Giri di encoder per giro di manubrio (1.0 se il campo manca: calib scritte prima del 09/12, encoder sul piantone)."""
    r = cal.get("rapporto_encoder_manubrio")
    if r is None:
        return 1.0
    if not isinstance(r, (int, float)) or isinstance(r, bool) or r <= 0:
        raise CalibSterzoErrore(f"rapporto_encoder_manubrio non valido: {r!r}")
    return float(r)


def esci_se_non_piantone(cal, script):
    """Per gli script di bordo NON ancora convertiti all'encoder sulla 1:5 (09/12): soglie in count e gradi = 360/16384 scritti
    dentro. Con un'epoca che ha l'encoder fuori dal piantone escono subito, senza comandare nulla. Convertiti: sterzo_fluido_001,
    vesc_return_centro_001, impulso_verso_001, calibrate_steering_limits."""
    if rapporto_encoder(cal) != 1.0 or sorgente(cal)["nome"] != "amt22_piantone":
        import sys
        sys.exit(f"{os.path.basename(script)}: non ancora convertito per l'encoder fuori dal piantone (epoca {cal.get('epoca')}, "
                 f"sorgente {sorgente(cal)['nome']}, x{rapporto_encoder(cal):g}): usa sterzo_fluido_001.py. Rifiuto")


def _avvolto(cal):
    """True se le differenze si avvolgono sul giro (encoder sul piantone, come prima). Encoder sulla 1:5: mai."""
    return rapporto_encoder(cal) == 1.0 and sorgente(cal)["giro_avvolto"]


def _diff(d, cal, cpr):
    return _wrap(d, cpr) if _avvolto(cal) else d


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
        for i, x in enumerate(ep):
            if x.get("dal") is None and i > 0:
                continue                                  # 09/12: epoca preparata ma non ancora iniziata (montaggio da fare)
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
    dps = float(e["deg_per_step"]); cpr = int(e["encoder_steps_per_rev"]); rer = rapporto_encoder(e); sorgente(e)
    cal = {"unit": e["unita"], "epoca": e["nome"], "encoder_bits": int(e["encoder_bits"]), "encoder_steps_per_rev": cpr,
           "deg_per_step": dps, "encoder_center_raw": int(c),
           "encoder_pos_increases_to": "DX (destra)" if v > 0 else "SX (sinistra)",
           "rapporto_motore_piantone": e.get("rapporto_motore_piantone"),
           "giri_elettrici_per_giro_piantone": e.get("giri_elettrici_per_giro_piantone"), "motore": e.get("motore"),
           "dritto_vero_deg": e.get("dritto_vero_deg"), "centro_stimato": centro is not None}
    if "rapporto_encoder_manubrio" in e or "sorgente_angolo" in e:     # 09/12: dove sta l'encoder (le epoche vecchie danno 1.0)
        cal["rapporto_encoder_manubrio"] = rer
        cal["sorgente_angolo"] = e.get("sorgente_angolo") or SORGENTE_DEFAULT
    for lato in ("dx", "sx"):
        r = e.get(f"{lato}_max")
        if r is not None:
            cal[f"encoder_{lato}_max_raw"] = int(r)
            st = _diff(int(r) - int(c), cal, cpr)
            cal[f"delta_{lato}_steps"] = st
            cal[f"delta_{lato}_deg"] = round(st * dps / rer, 2)            # come steering_limits: segno dei passi GREZZI, gradi di MANUBRIO
            cal[f"gradi_{lato}_max"] = round(v * st * dps / rer, 2)        # + = destra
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
    avv = _avvolto(cal)
    try:
        import numpy as np
        if isinstance(raw, np.ndarray):
            return v * ((((raw - c) + cpr // 2) % cpr - cpr // 2) if avv else (raw - c))
    except ImportError:
        pass
    return v * (_wrap(int(raw) - c, cpr) if avv else int(raw) - c)


def gradi_per_passo(cal):
    """gradi di MANUBRIO per passo dell'encoder: deg_per_step sul piantone, deg_per_step / 2,25 con l'encoder sulla 1:5."""
    return float(cal["deg_per_step"]) / rapporto_encoder(cal)


def passi_da_gradi_manubrio(deg, cal):
    """passi encoder (interi, >= 1 se deg > 0) per un angolo di manubrio: le soglie in count degli script restano lo stesso angolo."""
    n = int(round(abs(deg) / gradi_per_passo(cal)))
    return max(n, 1) if deg else 0


def gradi(raw, cal):
    """gradi di MANUBRIO (colonna) dal centro della calib, + = destra."""
    return passi(raw, cal) * gradi_per_passo(cal)


def raw_da_gradi(deg, cal):
    """raw encoder per un angolo di manubrio (+ = destra)."""
    cpr = 1 << int(cal.get("encoder_bits", 14))
    r = int(round(int(cal["encoder_center_raw"]) + verso(cal) * deg / gradi_per_passo(cal)))
    return r % cpr if _avvolto(cal) else r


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
    # 09/12: l'ultima epoca dice DOVE sta l'encoder (piantone o uscita della 1:5) e da che sorgente viene l'angolo
    e = epoca(None, unita, epoche_path)
    mancano = [k for k in ("dal", "centro", "sale_verso", "dx_max", "sx_max") if e.get(k) is None]
    if mancano and len(epoche(unita, epoche_path)["epoche"]) > 1:
        raise CalibSterzoErrore(f"l'ultima epoca ({e['nome']}) non e' completa: mancano {mancano}. Si segnano con Daniele "
                                f"(centro e finecorsa a mano, verso, ora del montaggio) prima di muovere il motore. Rifiuto")
    so = sorgente(e)
    if not so["implementata"]:
        raise CalibSterzoErrore(f"sorgente dell'angolo {so['nome']!r} ({so['cosa']}) non ancora implementata sul Pi: rifiuto")
    rer = rapporto_encoder(e)
    if rer != 1.0 and "rapporto_encoder_manubrio" not in e:
        raise CalibSterzoErrore(f"epoca {e['nome']!r}: rapporto_encoder_manubrio non scritto esplicitamente: rifiuto")
    if "rapporto_encoder_manubrio" in cal and abs(rapporto_encoder(cal) - rer) > 1e-9:
        raise CalibSterzoErrore(f"rapporto encoder:manubrio del Pi ({cal['rapporto_encoder_manubrio']}) diverso dall'epoca ({rer}): rifiuto")
    if rer != 1.0 and "rapporto_encoder_manubrio" not in cal:
        raise CalibSterzoErrore(f"{p} senza rapporto_encoder_manubrio ma l'epoca ha l'encoder fuori dal piantone (x{rer:g}): "
                                f"calib vecchia, rifai calibrate_steering_limits.py. Rifiuto")
    if (cal.get("sorgente_angolo") or SORGENTE_DEFAULT) != so["nome"] and "sorgente_angolo" in cal:
        raise CalibSterzoErrore(f"sorgente_angolo del Pi ({cal['sorgente_angolo']}) diversa dall'epoca ({so['nome']}): rifiuto")
    cal = dict(cal)
    if rer != 1.0 or "sorgente_angolo" in e:
        cal["rapporto_encoder_manubrio"] = rer; cal["sorgente_angolo"] = so["nome"]
    for k in CAMPI_BORDO:
        if not isinstance(cal.get(k), (int, float)) or isinstance(cal.get(k), bool):
            raise CalibSterzoErrore(f"calib senza campo numerico '{k}' (centro, dx max, sx max servono tutti): rifiuto")
    v = verso(cal)                                   # rifiuta se non dichiarato
    cpr = 16384; c = int(cal["encoder_center_raw"])
    for k in ("encoder_center_raw", "encoder_dx_max_raw", "encoder_sx_max_raw"):
        if not 0 <= int(cal[k]) < cpr:
            raise CalibSterzoErrore(f"{k} fuori range 0..{cpr - 1}: rifiuto")
    if not _avvolto(cal):
        # encoder sulla 1:5: la corsa (sx..dx) non deve contenere il salto 16383->0, con margine da entrambe le parti
        m = int(round(float(e.get("margine_salto_min_gradi_encoder", 20.0)) / float(cal["deg_per_step"])))
        bassi = sorted(int(cal[k]) for k in ("encoder_dx_max_raw", "encoder_sx_max_raw"))
        if not bassi[0] < c < bassi[1]:
            raise CalibSterzoErrore(f"centro {c} non fra i finecorsa {bassi}: la corsa attraversa il salto 16383->0 (zero dell'encoder "
                                    f"dentro la corsa). Rifai il set-zero fuori corsa (amt22_set_zero_sterzo.py). Rifiuto")
        if bassi[0] < m or bassi[1] > cpr - 1 - m:
            raise CalibSterzoErrore(f"finecorsa {bassi}: a meno di {m} passi ({m * float(cal['deg_per_step']):.0f} gradi di encoder) dal salto 16383->0. "
                                    f"Sposta lo zero dell'encoder piu' in mezzo al tratto fuori corsa. Rifiuto")
    pdx, psx = passi(int(cal["encoder_dx_max_raw"]), cal), passi(int(cal["encoder_sx_max_raw"]), cal)
    if not (pdx > 0 and psx < 0):
        raise CalibSterzoErrore(f"dx max / sx max dalla parte sbagliata per il verso dichiarato ({cal['encoder_pos_increases_to']}): "
                                f"dx {pdx:+d} passi, sx {psx:+d} passi (+ = destra). Verso o finecorsa sbagliati: rifiuto")
    dps = float(cal["deg_per_step"]); gpp = gradi_per_passo(cal)
    for nome, st in (("dx", pdx), ("sx", psx)):
        if not 10.0 <= abs(st) * gpp <= 70.0:
            raise CalibSterzoErrore(f"finecorsa {nome} a {st * gpp:+.1f} gradi di manubrio: fuori da 10..70, calib assurda: rifiuto")
    rip = cal.get("center_repeatability_deg")
    if max_ripetibilita_deg is not None:
        if not isinstance(rip, (int, float)):
            raise CalibSterzoErrore("calib senza campo numerico 'center_repeatability_deg': rifiuto")
        if abs(rip) > max_ripetibilita_deg:
            raise CalibSterzoErrore(f"center_repeatability_deg > {max_ripetibilita_deg:g}: centro non affidabile, rifare la calibrazione")
    # coerenza con l'ultima epoca (una sola verita': il file del Pi e l'epoca del repo devono dire la stessa cosa)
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
    ddx = _diff(int(cal["encoder_dx_max_raw"]) - c, cal, cpr); dsx = _diff(int(cal["encoder_sx_max_raw"]) - c, cal, cpr)
    dx = c + ddx - v * margine_passi              # rientra verso il centro di margine_passi
    sx = c + dsx + v * margine_passi
    return dict(lo=min(dx, sx), hi=max(dx, sx), dx=dx, sx=sx)


def srotola(raw, cal):
    """raw -> centro + passi grezzi col wrap (da confrontare con limiti_raw). Encoder sulla 1:5: il raw cosi' com'e'."""
    c = int(cal["encoder_center_raw"]); cpr = 1 << int(cal.get("encoder_bits", 14))
    return c + _diff(int(raw) - c, cal, cpr)


def segno_su(cal):
    """Segno del comando motore (corrente/duty/erpm positivi o negativi) che fa SALIRE l'encoder, dal verso dell'encoder e dal
    verso fisico del motore (epoca: motore.corrente_positiva_porta_a). 09/11-04/12 (sale verso DX, + porta a SX): -1. Dal 07/12: +1."""
    m = cal.get("motore") or {}
    dir_pos = _verso_da_testo(m.get("corrente_positiva_porta_a"))     # +1 se comando positivo -> manubrio a DESTRA
    return verso(cal) * dir_pos


def passi_per_giro_elettrico(cal):
    """count ENCODER per un giro ELETTRICO del motore (cambia col rapporto: piantone 1:5 -> ~449, piantone 1:18,75 -> ~120;
    encoder sulla 1:5 -> ~449 come il 09/11, perche' fra motore ed encoder c'e' di nuovo solo la 1:5)."""
    giri_el_encoder = float(cal["giri_elettrici_per_giro_piantone"]) / rapporto_encoder(cal)
    return (1 << int(cal.get("encoder_bits", 14))) / giri_el_encoder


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
