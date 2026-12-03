#!/usr/bin/env python3
"""ora_vera.py — ora VERA delle sessioni #001 col nome finto (03/12, Daniele).

Con la root in sola lettura e senza batteria dell'RTC, #001 a ogni avvio parte dal 30/10/2026 18:00 e prende l'ora
da internet ~30 s dopo: chi parte prima (sensor_hub sempre, il recorder se parte subito) ha il nome session_20261030_1800xx
/ sensors_20261030_1800xx. Dentro pero' l'ora vera c'e':
  1. metadata.json  clock_map_end.wall_minus_boottime_s  (sessione video chiusa dopo la sincronizzazione)
     sensors_*.json clocks_end.wall_minus_monotonic_s    (file sensori chiuso dopo la sincronizzazione)
  2. righe del CSV sensori con 'wall' gia' corretta: ora vera = wall - t_ms
  3. ora del file (rsync -a la conserva: e' l'ora del Pi all'ultima scrittura, gia' sincronizzata)  -> solo stima
Inizio vero = scarto (ora del giorno - t_ms) + primo t_ms.

Uso: python3 loggers/ora_vera.py [cartella unita']   -> scrive <cartella>/ora_vera.csv (nome finto -> inizio vero, metodo)
Non rinomina niente: i nomi finti sono citati da manifest, split e indice SAM 3 (round3 li usa).
"""
import csv, glob, json, os, sys
from datetime import datetime

FINTO = "20261030_1800"                       # prefisso dell'ora finta all'avvio di #001
EPOCA_FINTA = datetime(2026, 10, 31).timestamp()   # scarti che portano prima di questa data = orologio non ancora sincronizzato


def _ok(scarto_s):
    return scarto_s is not None and scarto_s > EPOCA_FINTA


def inizio_sessione(meta, primo_t_ms):
    """epoch dell'inizio vero di una sessione video, o None. meta = metadata.json, primo_t_ms = frames_*.csv riga 0."""
    s = (meta.get("clock_map_end") or {}).get("wall_minus_boottime_s")
    if _ok(s) and primo_t_ms is not None:
        return s + primo_t_ms / 1000.0
    return None


def nome_vero(nome_finto, epoch):
    """session_20261030_180023[_abcd1234] -> session_20261130_105925[_abcd1234] (suffisso conservato)."""
    pre, resto = nome_finto.split(FINTO, 1)
    coda = resto[2:]                           # dopo i secondi finti (es. '23_abcd1234' -> '_abcd1234')
    return f"{pre}{datetime.fromtimestamp(epoch):%Y%m%d_%H%M%S}{coda}"


def _primo_t_ms(d):
    for f in ("frames_left.csv", "frames_right.csv"):
        p = os.path.join(d, f)
        if os.path.exists(p):
            with open(p) as fh:
                r = csv.DictReader(fh)
                for x in r:
                    try:
                        return int(x["t_ms"])
                    except (KeyError, ValueError):
                        break
    return None


def _scarto_da_righe(p):
    """scarto ora del giorno - t_ms dalle righe del CSV sensori con 'wall' gia' sincronizzata (mediana)."""
    v = []
    with open(p, errors="replace") as fh:
        for x in csv.DictReader(fh):
            try:
                w = datetime.fromisoformat(x["wall"]).timestamp()
                t = int(float(x["t_ms"]))
            except (KeyError, ValueError, TypeError):
                continue
            if w > EPOCA_FINTA:
                v.append(w - t / 1000.0)
                if len(v) >= 200:
                    break
    return sorted(v)[len(v) // 2] if v else None


def tabella(base):
    righe = []
    for d in sorted(glob.glob(os.path.join(base, f"session_{FINTO}*"))):
        if not os.path.isdir(d):
            continue
        n, t0 = os.path.basename(d), _primo_t_ms(d)
        meta = {}
        if os.path.exists(os.path.join(d, "metadata.json")):
            meta = json.load(open(os.path.join(d, "metadata.json")))
        e, metodo = inizio_sessione(meta, t0), "metadata clock_map_end"
        if e is None and os.path.exists(os.path.join(d, "frames_left.csv")):
            e, metodo = os.path.getmtime(os.path.join(d, "frames_left.csv")), "STIMA: ora del file frames (fine sessione)"
        righe.append((n, "sessione", e, metodo))
    for p in sorted(glob.glob(os.path.join(base, "_sensors", "sensors", f"sensors_{FINTO}*.csv"))):
        n = os.path.basename(p)[:-4]
        j = p[:-4] + ".json"
        s = (json.load(open(j)).get("clocks_end") or {}).get("wall_minus_monotonic_s") if os.path.exists(j) else None
        metodo = "json clocks_end"
        if not _ok(s):
            s, metodo = _scarto_da_righe(p), "righe con wall sincronizzata"
        t0 = None
        with open(p, errors="replace") as fh:
            for x in csv.DictReader(fh):
                try:
                    t0 = int(float(x["t_ms"])); break
                except (KeyError, ValueError, TypeError):
                    continue
        e = s + t0 / 1000.0 if _ok(s) and t0 is not None else None
        if e is None:
            e, metodo = os.path.getmtime(p), "STIMA: ora del file (fine registrazione)"
        righe.append((n, "sensori", e, metodo))
    return righe


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                              "..", "asmile-loggers", "asmile-001")
    righe = tabella(base)
    out = os.path.join(base, "ora_vera.csv")
    with open(out + ".tmp", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["nome_finto", "tipo", "inizio_vero", "nome_vero", "metodo"])
        for n, tipo, e, metodo in righe:
            w.writerow([n, tipo, datetime.fromtimestamp(e).isoformat(timespec="seconds") if e else "",
                        nome_vero(n, e) if e and not metodo.startswith("STIMA") else "", metodo])
    os.replace(out + ".tmp", out)
    print(f"{len(righe)} nomi finti -> {out}")
    for n, tipo, e, metodo in righe:
        print(f"  {n:45s} {tipo:8s} {datetime.fromtimestamp(e):%d/%m %H:%M:%S}  {metodo}" if e else f"  {n}  ?")


if __name__ == "__main__":
    main()
