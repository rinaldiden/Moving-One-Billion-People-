#!/usr/bin/env python3
"""giro2.py — 2o giro della testa cordoli (21/12 pomeriggio, Daniele: «fai meglio su quei cordoli al parchetto e su altri che hai
visto nel giro di stamattina»; «li devi vedere tutti anche tu maestro»).
Etichetta = fascia intera (maestro E stereo); allenamento col giro di oggi (10:03 fuori dal parchetto +-20 s, 11:34) pesato x2;
soglia scelta sul CONTROLLO (16/12 10:29 + 14/12 18:13), esame su parchetto 430-660 s + 16/12 17:00 + 19/12 notte.
Confronta: v2 (solo feature di Asmile a 1/4) e v3 (feature + immagine a 1/2, due semi). CPU, nice 10, 4 thread.
Uso: giro2.py [--salta-mappe] [--solo-v3]   (v3L = v3 con LeakyReLU: con ReLU moriva)"""
import json, os, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import cordoli_testa as T

if "--salta-mappe" not in sys.argv:
    for f in ("mappe_Yf.npy", "mappe_I.npy"):
        if os.path.exists(T.BASE + f):
            os.remove(T.BASE + f)
    T.feat_mappe(5400)
ris = json.load(open(T.OUT + "giro2.json")) if os.path.exists(T.OUT + "giro2.json") else {}
# v2: solo feature a 1/4 (la fascia ci sta?)
if "--solo-v3" not in sys.argv:
    pt = T.allena_conv(12, pw=3.0, out=T.OUT + "g2_v2.pt"); p = T.onnx_conv(pt, T.OUT + "g2_v2.onnx")
    so, rc = T.scegli_soglia(p); ris["v2"] = dict(soglia=so, controllo=rc, esame=T.valuta(p, soglie=(so,), gruppi=("parco", "fuori")))
# v3: feature + immagine a 1/2, due semi
for seme in (0, 1):
    pt = T.allena_v3(14, pw=3.0, out=T.OUT + f"g2_v3L_s{seme}.pt", seme=seme); p = T.onnx_v3(pt, T.OUT + f"g2_v3L_s{seme}.onnx")
    so, rc = T.scegli_soglia(p)
    ris[f"v3L_s{seme}"] = dict(soglia=so, controllo=rc, esame=T.valuta(p, soglie=(so,), gruppi=("parco", "fuori")))
    json.dump(ris, open(T.OUT + "giro2.json", "w"), indent=1)
print("FINITO giro2")
