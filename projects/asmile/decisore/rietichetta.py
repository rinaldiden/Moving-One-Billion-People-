#!/usr/bin/env python3
"""rietichetta.py -- §1 dello schema: dagli st GIA' salvati ricalcola l'uscita di OGNI versione di regole (anche una nuova del capo),
senza rifare il rigioco ne' la percezione. ~1 s per mille passi. Riscrive la chiave 'dec' e i metadati delle versioni nel .pkl.gz.
Uso: ~/.asmile_depth_venv/bin/python decisore/rietichetta.py [--sessioni a,b | --tutte]  ;  poi cancella tensori/ della sessione (si rifanno)."""
import argparse, gzip, os, pickle, sys, time, copy
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import versioni as VV, dataset as D   # noqa: E401,E402


def rietichetta(sess, vers):
    p = os.path.join(D.ST_DIR, f"{sess}.pkl.gz")
    d = pickle.load(gzip.open(p, "rb")); mem = {n: v.memoria() for n, v in vers.items()}
    campi = ("azione", "regola", "decel", "sterzo_lato", "sterzo_m", "sterzo_gradi", "precarica", "oid", "s8_lato", "motivo")
    t = time.time()
    for r in d["recs"]:
        r["dec"] = {}
        for n, v in vers.items():
            try:
                x = v.decidi_dopo(copy.deepcopy(r["st"]), mem[n]); r["dec"][n] = {k: x.get(k) for k in campi}
            except Exception as e:
                r["dec"][n] = dict(errore=repr(e)[:200])
    d["meta"]["versioni"] = list(vers); d["meta"]["regole_file"] = {n: dict(cartella=v.cartella, sha256=v.sha()) for n, v in vers.items()}
    with gzip.open(p, "wb", 3) as fh:
        pickle.dump(d, fh, protocol=4)
    tf = os.path.join(D.TEN_DIR, f"{sess}.npz")
    if os.path.exists(tf):
        os.remove(tf)
    return len(d["recs"]), round(time.time() - t, 1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--sessioni", default=""); ap.add_argument("--tutte", action="store_true"); a = ap.parse_args()
    ss = D.sessioni() if a.tutte else a.sessioni.split(",")
    vers = VV.tutte()
    for s in ss:
        print(s, rietichetta(s, vers), flush=True)
