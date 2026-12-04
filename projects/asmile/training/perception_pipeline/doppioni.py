#!/usr/bin/env python3
"""doppioni.py — la stessa corsa importata piu' volte (04/12: session_20261130_155957 c'era 5 volte, ogni copia tagliata in un
punto diverso, e il maestro le ha segmentate tutte, ~6 h di Mac buttate). Due sessioni della stessa unita' sono la stessa corsa
se il video sinistro ha gli stessi primi 20 MB (md5) e frames_left.csv parte dallo stesso t_ms. Si tiene la copia PIU' LUNGA
(le altre ne sono l'inizio); le copie corte non si segmentano, non contano nel registro delle situazioni e non vanno nel dataset.
Scrive doppioni.json {unita/sessione_copia: sessione_tenuta}. Uso: python3 doppioni.py   (lo lancia maestro_auto a ogni giro)"""
import glob, hashlib, json, os

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGS = os.path.join(ROOT, "asmile-loggers")
OUT = os.path.join(HERE, "doppioni.json")
CACHE = os.path.join(HERE, "doppioni_cache.json")     # md5 per (file, taglia, mtime): non rileggere 20 MB a ogni giro
PREFISSO = 20_000_000


def impronta(video, cache):
    st = os.stat(video); k = f"{video}|{st.st_size}|{int(st.st_mtime)}"
    if k not in cache:
        with open(video, "rb") as f:
            cache[k] = hashlib.md5(f.read(PREFISSO)).hexdigest()
    return cache[k], st.st_size


def primo_t(sd):
    try:
        with open(os.path.join(sd, "frames_left.csv")) as f:
            next(f); return next(f).split(",")[1]
    except (OSError, StopIteration, IndexError):
        return None


def calcola():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    gruppi = {}
    for u in sorted(os.listdir(LOGS)):
        if u.startswith(("_", ".")) or not os.path.isdir(os.path.join(LOGS, u)):
            continue
        for v in glob.glob(os.path.join(LOGS, u, "session_*_left.h264")):
            s = os.path.basename(v)[:-len("_left.h264")]
            t = primo_t(os.path.join(LOGS, u, s))
            if t is None:
                continue
            h, sz = impronta(v, cache)
            gruppi.setdefault((u, h, t), []).append((sz, s))
    out = {}
    for (u, _, _), ss in gruppi.items():
        if len(ss) > 1:
            tenuta = max(ss)[1]
            out.update({f"{u}/{s}": tenuta for _, s in ss if s != tenuta})
    json.dump(cache, open(CACHE, "w"))
    json.dump(dict(sorted(out.items())), open(OUT, "w"), indent=1)
    return out


def carica():
    return json.load(open(OUT)) if os.path.exists(OUT) else {}


if __name__ == "__main__":
    d = calcola()
    for k, v in d.items():
        print(f"{k}  copia tagliata di  {v}")
    print(len(d), "copie")
