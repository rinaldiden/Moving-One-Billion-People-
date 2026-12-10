#!/usr/bin/env python3
"""test_casi_daniele.py — asmile-bordo-snello 10/12: due insegnamenti di VISIONE di Daniele (casi 101 e 105, decisioni_daniele.jsonl),
giro session_20261203_171330 (giro del RIGIOCO: solo prova, mai allenamento). Tempo del caso = t del primo fotogramma + minuto
(controllato: la X1 del caso 105 parte a 07:21.6 con c1).
  C (caso 101, 07:57.9): «deve riconoscere lo stop a terra! c'e' scritto e linea perpendicolare». Daniele inizia a frenare a
    t 5106,6 s. Misure: primo istante (da t-8 s) in cui la segmentazione ha >= 300 pixel 'linea di stop' (classe 33) nella meta'
    bassa e centrale dell'ingresso, e prima regola L1 (STOP) della catena con la sua distanza. Prima = meglio.
  D (caso 105, 07:21.4): «di notte prende i riflessi a terra per strisce... molto importante non confondere situazioni». Non ci sono
    strisce. Misure fra 07:20.4 e 07:24.4: pixel 'strisce' (classe 44) medi per fotogramma nella meta' bassa e numero di decisioni
    X1 ('sulle strisce'). Meno = meglio; lo studente non deve peggiorare c1.
Legge ricca_<sess>_<tag>.npz (classi) e nuovo_<sess>_bsn_<tag>.json (regole) di rigioco_code.sh.
Uso: test_casi_daniele.py snIUr sns3b0 ...   (prima = riferimento c1)"""
import json, os, sys
import numpy as np

RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
SESS = "session_20261203_171330"; T0 = 4628.680
T_101 = T0 + 7 * 60 + 57.9; T_105 = T0 + 7 * 60 + 21.4


def misura(tag):
    z = np.load(os.path.join(RUN, f"ricca_{SESS}_{tag}.npz")); t = z["t_ms"] / 1000.0; C = z["classi"]
    r = json.load(open(os.path.join(RUN, f"nuovo_{SESS}_bsn_{tag}.json")))
    out = dict(tag=tag)
    w = np.where((t >= T_101 - 8) & (t <= T_101 + 3))[0]
    px = [int((C[i, 144:, 128:384] == 33).sum()) for i in w]
    prima = next((t[i] for i, p in zip(w, px) if p >= 300), None)
    out["C_linea_px_max"] = max(px) if px else 0
    out["C_linea_vista_s_prima_di_Daniele"] = round(T_101 - prima, 1) if prima is not None else None
    l1 = [s for s in r["serie"] if T_101 - 8 <= s[0] <= T_101 + 3 and s[3] == "L1"]
    out["C_L1_s_prima_di_Daniele"] = round(T_101 - l1[0][0], 1) if l1 else None
    out["C_L1_prima_distanza"] = l1[0][4].split(" m")[0].split()[-1] if l1 else None
    w = np.where((t >= T_105 - 1) & (t <= T_105 + 3))[0]
    out["D_strisce_px_medi"] = int(np.mean([(C[i, 144:] == 44).sum() for i in w])) if len(w) else None
    out["D_X1_strisce"] = sum(1 for s in r["serie"] if T_105 - 1 <= s[0] <= T_105 + 3 and s[3] == "X1")
    return out


if __name__ == "__main__":
    for tag in sys.argv[1:]:
        try:
            print(json.dumps(misura(tag)))
        except FileNotFoundError as e:
            print(json.dumps(dict(tag=tag, errore=str(e))))
