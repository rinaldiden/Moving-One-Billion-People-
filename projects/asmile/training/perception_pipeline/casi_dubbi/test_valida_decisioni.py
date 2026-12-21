#!/usr/bin/env python3
"""test_valida_decisioni.py — un perché senza prove non diventa lezione (D066). Fallisce se torna il caso del 21/12."""
import valida_decisioni_maestro as V
assert V.stato({"decisione": "non_frenare", "fiducia": 0.9, "prove": ["registro di bordo", "sensori: freno servo max 34.5 gradi"]})[0] == "da_chiedere"
assert V.stato({"decisione": "nessun_motivo_trovato", "fiducia": 0.9, "prove": []})[0] == "da_chiedere"
assert V.stato({"decisione": "non_frenare", "fiducia": 0.7, "prove": ["percorso vero: fuori 0,7 m", "segmentazione maestro: muri"]})[0] == "probabile"
assert V.stato({"decisione": "non_frenare", "fiducia": 0.85, "prove": ["sensori: freno servo max 30 gradi", "segmentazione maestro", "fotogramma chiave guardato dal maestro"]})[0] == "probabile"
assert V.stato({"decisione": "non_frenare", "fiducia": 0.85, "prove": ["percorso vero: fuori 0,7 m", "segmentazione maestro", "freno servo max 30 gradi"]})[0] == "confermata"
print("ok 5/5")
