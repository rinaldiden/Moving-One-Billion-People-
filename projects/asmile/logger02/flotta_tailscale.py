"""Scrive l'IP Tailscale di un logger nella colonna 8 di flotta.csv (file locale). Uso: flotta_tailscale.py <flotta.csv> <nome> <ip>"""
import csv, sys

f, nome, ts = sys.argv[1:]
righe = list(csv.reader(open(f)))
for x in righe:
    if x and x[0] == nome:
        x += [''] * (8 - len(x))
        x[7] = ts
csv.writer(open(f, 'w'), lineterminator='\n').writerows(righe)
