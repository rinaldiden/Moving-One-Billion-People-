#!/usr/bin/env python3
"""vocali_giro.py — abbina i vocali di Daniele detti DURANTE il giro al video e ai sensori di #001 (Daniele 21/12/2026).

«passo al maestro le cose che vedo subito; il vocale timestampato coi sensori+cam del giro, così quando torno e scarichi
il video non devo scrivere niente perché sai già dai vocali».

I vocali li salva il bot del doppio (doppio/telegram-brain/giro_vocali.py) in asmile-loggers/_vocali_giro/vocali.jsonl
con l'ora VERA del server Telegram. Qui, a scarico finito:
  1. per ogni sessione video di #001 trovo lo scarto ora vera - t_ms (stesso orologio di camere e sensori, METODO UNICO):
     metadata.json clock_map_end/clock_map_start, altrimenti le righe del CSV sensori con 'wall' gia' sincronizzata
     (vale anche per le sessioni col nome finto 20261030_1800xx, vedi loggers/ora_vera.py);
  2. ogni vocale diventa t_ms -> fotogramma del video -> riga dei sensori (velocita', freno, sterzo) in quell'istante;
  3. la cosa vista e' APPENA PRIMA del vocale: la finestra per il maestro va da 20 s prima a fine vocale.
Scrive <sessione>/vocali_daniele.json (per la pagina rivedi e il maestro) e 03_situations/vocali_giro.jsonl
(registro unico, una riga per vocale abbinato, rifatto da capo ogni volta: niente doppioni).
Un vocale che non cade in nessuna sessione resta in vocali.jsonl e lo si dice (non si butta niente).

Uso: python3 training/perception_pipeline/03_situations/vocali_giro.py [--unita asmile-001] [--da 2026-12-21]
"""
import argparse, bisect, csv, glob, json, os, sys
from datetime import datetime

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "loggers"))
from ora_vera import EPOCA_FINTA          # noqa: E402
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
from velocita_ruota import velocita_ruota  # noqa: E402

LOGGERS = os.path.join(ASM, "asmile-loggers")
VOCALI = os.path.join(LOGGERS, "_vocali_giro", "vocali.jsonl")
REGISTRO = os.path.join(QUI, "vocali_giro.jsonl")
PRIMA_S = 20.0                             # la cosa vista sta prima del vocale
CAMPI_SENSORI = ("brake_target_deg", "brake_cmd_deg", "brake_out_deg", "enc_steer_raw",
                 "steer_out_mean_a", "imu_gz_dps", "lim_zone", "lim_source")


def _prima_ultima(p):
    """(primo t_ms, ultimo t_ms) di un CSV con colonna t_ms, senza leggerlo tutto."""
    with open(p, errors="replace") as fh:
        r = csv.DictReader(fh)
        primo = None
        for x in r:
            try:
                primo = int(float(x["t_ms"])); break
            except (KeyError, ValueError, TypeError):
                continue
        intest = r.fieldnames
    with open(p, "rb") as fh:
        fh.seek(0, 2)
        fh.seek(max(0, fh.tell() - 65536))
        righe = fh.read().decode(errors="replace").strip().splitlines()
    i = intest.index("t_ms") if intest and "t_ms" in intest else 0
    for riga in reversed(righe):
        try:
            return primo, int(float(riga.split(",")[i]))
        except (IndexError, ValueError):
            continue
    return primo, None


def _scarto_righe(p, t0=None, t1=None):
    """mediana di (wall - t_ms) sulle righe gia' sincronizzate, opzionalmente dentro [t0, t1]."""
    v = []
    with open(p, errors="replace") as fh:
        for x in csv.DictReader(fh):
            try:
                t = int(float(x["t_ms"]))
                if t0 is not None and not (t0 <= t <= t1):
                    continue
                w = datetime.fromisoformat(x["wall"]).timestamp()
            except (KeyError, ValueError, TypeError):
                continue
            if w > EPOCA_FINTA:
                v.append(w - t / 1000.0)
                if len(v) >= 300:
                    break
    return sorted(v)[len(v) // 2] if v else None


def file_sensori(unita):
    out = []
    for p in sorted(glob.glob(os.path.join(LOGGERS, unita, "_sensors", "sensors", "sensors_*.csv"))):
        t0, t1 = _prima_ultima(p)
        if t0 is not None and t1 is not None:
            out.append({"p": p, "t0": t0, "t1": t1, "mtime": os.path.getmtime(p)})
    return out


def finestre(unita, sensori):
    """sessioni video con la loro finestra in ora vera: [{sessione, dir, t0, t1, scarto, metodo}]."""
    out = []
    for d in sorted(glob.glob(os.path.join(LOGGERS, unita, "session_*"))):
        fl = os.path.join(d, "frames_left.csv")
        if not os.path.isdir(d) or not os.path.exists(fl):
            continue
        t0, t1 = _prima_ultima(fl)
        if t0 is None or t1 is None:
            continue
        scarto, metodo = None, None
        mp = os.path.join(d, "metadata.json")
        if os.path.exists(mp):
            try:
                m = json.load(open(mp))
            except ValueError:
                m = {}
            for k in ("clock_map_end", "clock_map_start"):
                s = (m.get(k) or {}).get("wall_minus_boottime_s")
                if s and s > EPOCA_FINTA:
                    scarto, metodo = s, f"metadata {k}"
                    break
        if scarto is None:
            mt = os.path.getmtime(fl)  # stesso avvio: il file sensori copre gli stessi t_ms ed e' stato scritto nelle stesse ore
            for s in sensori:
                if s["t0"] <= t1 and t0 <= s["t1"] and abs(s["mtime"] - mt) < 12 * 3600:
                    scarto = _scarto_righe(s["p"], t0, t1) or _scarto_righe(s["p"])
                    if scarto:
                        metodo = f"righe sensori {os.path.basename(s['p'])}"
                        break
        if scarto is None:
            continue
        out.append({"sessione": os.path.basename(d), "dir": d, "t0": t0, "t1": t1, "scarto": scarto, "metodo": metodo,
                    "inizio": scarto + t0 / 1000.0, "fine": scarto + t1 / 1000.0})
    return out


def fotogramma(fl, t_ms):
    fr, ts = [], []
    with open(fl) as fh:
        for x in csv.DictReader(fh):
            try:
                fr.append(int(x["frame"])); ts.append(int(x["t_ms"]))
            except (KeyError, ValueError):
                continue
    i = min(max(bisect.bisect_left(ts, t_ms), 0), len(ts) - 1)
    if i > 0 and abs(ts[i - 1] - t_ms) < abs(ts[i] - t_ms):
        i -= 1
    return fr[i], i, ts[i]


def sensori_in(sensori, scarto, t_ms, mt):
    """riga dei sensori piu' vicina a t_ms (stesso avvio), con i soli campi utili al maestro."""
    for s in sensori:
        if s["t0"] <= t_ms <= s["t1"] and abs(s["mtime"] - mt) < 12 * 3600:
            best, storia = None, []           # storia: (t, cum) dell'ultimo secondo per la velocita' dalla ruota
            with open(s["p"], errors="replace") as fh:
                for x in csv.DictReader(fh):
                    try:
                        t = int(float(x["t_ms"]))
                    except (KeyError, ValueError, TypeError):
                        continue
                    if t < t_ms - 1000:
                        continue
                    try:
                        storia.append((t, float(x["enc_wheel_cum"])))
                    except (KeyError, ValueError, TypeError):
                        pass
                    if best is None or abs(t - t_ms) < abs(best[0] - t_ms):
                        best = (t, x)
                    if t > t_ms + 1000:
                        break
            if best:
                r = {k: best[1].get(k) for k in CAMPI_SENSORI if best[1].get(k) not in (None, "")}
                st = [p for p in storia if p[0] <= best[0]]
                v = velocita_ruota([p[0] for p in st], [p[1] for p in st])[-1] if st else None
                if v is not None:
                    r["v_kmh"] = round(v * 3.6, 1)  # SOLO dall'encoder ruota (Daniele 21/12)
                return {"file": os.path.basename(s["p"]), "t_ms": best[0], **r}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--da", help="solo vocali da questo giorno (AAAA-MM-GG)")
    a = ap.parse_args()
    if not os.path.exists(VOCALI):
        print(f"nessun vocale salvato ({VOCALI})")
        return
    vocali = [json.loads(r) for r in open(VOCALI) if r.strip()]
    if a.da:
        vocali = [v for v in vocali if v["ora"][:10] >= a.da]
    sensori = file_sensori(a.unita)
    fin = finestre(a.unita, sensori)
    abbinati, per_sess, soli = [], {}, []
    for v in vocali:
        t_evento = v["t_inizio"]
        w = next((f for f in fin if f["inizio"] - PRIMA_S <= t_evento <= f["fine"] + 5), None)
        if w is None:
            soli.append(v)
            continue
        t_ms = int(round((t_evento - w["scarto"]) * 1000))
        t_ms = min(max(t_ms, w["t0"]), w["t1"])
        fl = os.path.join(w["dir"], "frames_left.csv")
        fr, riga, t_fr = fotogramma(fl, t_ms)
        rec = {
            "id": v["id"], "unita": a.unita, "sessione": w["sessione"], "testo": v["testo"], "tipo": v.get("tipo"),
            "ora": v["ora"], "durata_s": v.get("durata_s"), "modo_giro": v.get("modo_giro"),
            "t_ms": t_ms, "frame": fr, "t_video_s": round((t_fr - w["t0"]) / 1000.0, 2),
            "finestra_maestro_s": [round(max(0.0, (t_ms - w["t0"]) / 1000.0 - PRIMA_S), 1),
                                   round((t_ms - w["t0"]) / 1000.0 + (v.get("durata_s") or 0), 1)],
            "sensori": sensori_in(sensori, w["scarto"], t_ms, os.path.getmtime(fl)),
            "ora_metodo": w["metodo"], "audio": v.get("audio"), "fonte": "vocale di Daniele durante il giro (Telegram)",
        }
        abbinati.append(rec)
        per_sess.setdefault(w["dir"], []).append(rec)
    for d, recs in per_sess.items():
        p = os.path.join(d, "vocali_daniele.json")
        json.dump(sorted(recs, key=lambda r: r["t_ms"]), open(p + ".tmp", "w"), ensure_ascii=False, indent=1)
        os.replace(p + ".tmp", p)
    # registro unico: tengo le righe di altre unita', rifaccio quelle di questa
    vecchi = [json.loads(r) for r in open(REGISTRO)] if os.path.exists(REGISTRO) else []
    tutti = [r for r in vecchi if r.get("unita") != a.unita] + sorted(abbinati, key=lambda r: r["ora"])
    with open(REGISTRO + ".tmp", "w") as fh:
        for r in tutti:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(REGISTRO + ".tmp", REGISTRO)
    print(f"{len(abbinati)} vocali abbinati su {len(vocali)} ({len(fin)} sessioni con ora vera in {a.unita})")
    for r in abbinati:
        s = r["sensori"] or {}
        print(f"  {r['ora'][11:]}  {r['sessione']}  t={r['t_video_s']:7.1f}s fot.{r['frame']:6d}  "
              f"{s.get('v_kmh', '?')} km/h freno {s.get('brake_out_deg', '?')}°  «{r['testo'][:80]}»")
    for v in soli:
        print(f"  NON abbinato {v['ora']}  «{v['testo'][:80]}» (nessuna sessione scaricata a quell'ora)")


if __name__ == "__main__":
    main()
