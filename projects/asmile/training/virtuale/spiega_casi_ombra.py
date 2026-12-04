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
Uso: python3 training/virtuale/spiega_casi_ombra.py [--sessione session_X] [--prova]
"""
import argparse, collections, csv, datetime, glob, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, ".."))
ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
QDIR = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "queue")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
BORDO = os.path.join(LOGS, "_asmile_bordo")
SENS = os.path.join(LOGS, "_sensors", "sensors")
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from corridoio import Corridoio, VelRuota                 # noqa: E402

FRENI = ("frenata", "emergenza")
CURVA_DPS = 8.0            # imbardata media oltre = stai girando
EGO_D = 1.0                # oggetto "dentro" piu' vicino di cosi' davanti alla camera = probabile guaina/manubrio
PERICOLO = {"persona", "veicolo", "bici", "animale"}


def km(v):
    return f"{v * 3.6:.0f} km/h"


def registro_per(t0, t1):
    """righe del registro di bordo nell'intervallo [t0, t1] ms, dal file che lo copre."""
    for f in sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl"))):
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
                    if t0 - 15000 <= t <= t1 + 8000:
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
    return dict(v0=float(vs[m][0]), v1=float(vs[m1].min()), vmax=float(vs[m].max()), dec=float(max(0.0, -acc[m].min())),
                yaw=float(yaw[m].mean()), yaw_dopo=float(yaw[dopo].mean()), yaw_max=float(np.abs(yaw[dopo]).max()))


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
        return t + f". {vede}: probabile rallentamento per girare.", 0.5, 2
    return t + f". {vede} e tu andavi dritto: forse incrocio/precedenza o una frenata di prova, dimmelo tu.", 0.25, 5


def spiega(c):
    x = c.get("contesto") or {}; sess = c["session"]; tipo = x.get("tipo")
    fl = os.path.join(LOGS, sess, "frames_left.csv")
    with open(fl) as fh:
        next(fh); t_ini = int(next(fh).split(",")[1])
    a, b = x["t_video_s"]; t0, t1 = int(t_ini + a * 1000), int(t_ini + b * 1000)
    reg, freg = registro_per(t0 - 1000, t1 + 1000)
    sens, fsens = sensori_per(sess, t0, t1)
    cor = Corridoio("asmile-001", calib=json.load(open(os.path.join(ASM, "fleet", "001", "data", "steering_limits_asmile-001.json"))))
    dan = misura_daniele(sens, t0, t1, cor) if sens else None
    if tipo == "asmile_frena_daniele_no":
        if reg is None:
            testo, conf, k = "Registro di Asmile assente in questo tratto: non so perche' ha frenato. Guarda il video.", 0.2, 6
        else:
            testo, conf, k = spiega_asmile_frena(reg, dan)
    else:
        testo, conf, k = spiega_daniele_frena(reg, dan)
    fonti = [f for f in (freg, fsens) if f] + [f"t_ms {t0}-{t1}"]
    return dict(reading="MAESTRO: " + testo, confidence=round(conf, 2), proposta=k, fonti=fonti,
                manca=[n for n, f in (("registro Asmile", freg), ("sensori #001", fsens)) if not f])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--sessione"); ap.add_argument("--prova", action="store_true")
    a = ap.parse_args()
    n = n_manca = 0
    for f in sorted(glob.glob(os.path.join(QDIR, "*.json"))):
        c = json.load(open(f))
        if c.get("stage") != "ombra_freno" or c.get("status") != "open" or (a.sessione and c.get("session") != a.sessione):
            continue
        try:
            s = spiega(c)
        except Exception as e:                       # un caso rotto non ferma gli altri
            s = dict(reading=f"MAESTRO: non riesco a leggere i dati di questo caso ({e}). Guarda il video.", confidence=0.0,
                     proposta=None, fonti=[], manca=["errore"])
        n += 1; n_manca += bool(s["manca"])
        if a.prova:
            print(c["id"], c["contesto"]["tipo"], "->", s["reading"], "| proposta", s["proposta"], s["manca"])
            continue
        ci = [x for x in (c.get("candidate_interpretations") or []) if not str(x.get("reading", "")).startswith("MAESTRO:")]
        c["candidate_interpretations"] = [{k: v for k, v in s.items() if k != "manca"}] + ci
        json.dump(c, open(f, "w"), ensure_ascii=False, indent=1)
    print(f"{n} casi con la spiegazione del maestro, {n_manca} con un dato mancante")


if __name__ == "__main__":
    main()
