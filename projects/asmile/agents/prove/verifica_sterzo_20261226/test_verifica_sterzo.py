#!/usr/bin/env python3
"""Deve FALLIRE su 22/12 e 26/12, PASSARE su 24/12 17:26. Uso: /opt/homebrew/bin/python3.14 test_verifica_sterzo.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import strato_b as B
att = {"1222": False, "1224": True, "1226": False}
ko = 0
for k, atteso in att.items():
    s = B.scheda(k); ok, mot = B.esito_giro(s)
    print(f"{k}: {'PASSA' if ok else 'FALLISCE'} (atteso {'PASSA' if atteso else 'FALLISCE'})", "; ".join(mot))
    ko += ok != atteso
print("TUTTO OK" if not ko else f"{ko} ERRORI"); sys.exit(bool(ko))
