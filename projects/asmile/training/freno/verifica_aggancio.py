#!/usr/bin/env python3
"""verifica_aggancio.py — la sessione video di #001 e' agganciata con CERTEZZA a un file sensori? (30/11)
Stesso controllo dell'ombra (ombra_estrai_001.scegli_file_sensori): orologio giusto -> stesso scarto wall - t_ms;
orologio finto (avvio prima dell'NTP: tutte le accensioni partono da '30/10 18:00') -> giorno vero + movimento del video
che correla con la ruota. Stampa il file sensori e esce 0; se non e' certo stampa il motivo e esce 2.
Uso: verifica_aggancio.py <sessione> [--dir cartella]"""
import argparse, csv, json, os, sys
sys.argv_ = list(sys.argv); sys.argv = sys.argv[:1]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ombra_estrai_001 as E   # noqa: E402
sys.argv = sys.argv_
ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--dir", default=E.D.LOGS); a = ap.parse_args()
sd = os.path.join(a.dir, a.sessione)
fr = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_left.csv")))]
off = json.load(open(os.path.join(sd, "metadata.json")))["clock_map_start"]["wall_minus_boottime_s"]
f, perche = E.scegli_file_sensori(a.sessione, fr[0], fr[-1], off, a.dir)
if f:
    print(os.path.basename(f)); sys.exit(0)
print("NON AGGANCIATA:", perche); sys.exit(2)
