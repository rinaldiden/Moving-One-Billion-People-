#!/usr/bin/env python3
"""tetto.py — 21/12: quanto PUO' imparare una testa sulla rete congelata? Allena la v2 e la v3 SUL parchetto stesso (barando apposta)
e misura sul parchetto: se anche cosi' resta lontana dal maestro, la fascia sottile non ci sta nelle feature congelate di Asmile
e serve altro (sbloccare la rete). Non e' un esame: e' il tetto. Mappe in set_cordoli/tetto_*.npy."""
import json, os, sys, numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import cordoli_testa as T
B0 = T.BASE
R = [json.loads(l) for l in open(B0 + "indice.jsonl")]
sel = [r for r in R if r["gruppo"] == "parco"]
s = T.sess_feat(); nin = s.get_inputs()[0].name
F = np.lib.format.open_memmap(B0 + "tetto_X.npy", "w+", np.float16, (len(sel), 93, 72 - T.R0, 128))
for k, r in enumerate(sel):
    z = np.load(f"{T.CACHE}{r['sessione']}/{r['f']}.npz"); _, f = s.run(None, {nin: z["rif"].astype(np.float32)[None, None]}); F[k] = f[0, :, T.R0:].astype(np.float16)
F.flush()
# le funzioni di allenamento leggono mappe_*.npy: le scambio il tempo dell'allenamento
for a in ("X", "Yf", "I", "Y"):
    if os.path.exists(B0 + f"mappe_{a}.npy"):
        os.replace(B0 + f"mappe_{a}.npy", B0 + f"mappe_{a}.npy.giro2")
os.replace(B0 + "mappe_righe.json", B0 + "mappe_righe.json.giro2")
try:
    os.replace(B0 + "tetto_X.npy", B0 + "mappe_X.npy")
    json.dump([dict(sessione=r["sessione"], f=r["f"]) for r in sel], open(B0 + "mappe_righe.json", "w"))
    T.GIRO_OGGI = ()
    ris = json.load(open(T.OUT + "tetto.json")) if os.path.exists(T.OUT + "tetto.json") else {}
    if "v2" not in ris:
        p2 = T.onnx_conv(T.allena_conv(20, pw=3.0, out=T.OUT + "tetto_v2.pt"), T.OUT + "tetto_v2.onnx")
        ris["v2"] = T.valuta(p2, soglie=(0.4, 0.5, 0.6, 0.7), gruppi=("parco",))
    p3 = T.onnx_v3(T.allena_v3(20, pw=3.0, out=T.OUT + "tetto_v3L.pt"), T.OUT + "tetto_v3L.onnx")
    ris["v3L"] = T.valuta(p3, soglie=(0.4, 0.5, 0.6, 0.7), gruppi=("parco",))
    json.dump(ris, open(T.OUT + "tetto.json", "w"), indent=1)
finally:
    for a in ("X", "Yf", "I"):
        if os.path.exists(B0 + f"mappe_{a}.npy"):
            os.remove(B0 + f"mappe_{a}.npy")
    for a in ("X", "Yf", "I", "Y"):
        if os.path.exists(B0 + f"mappe_{a}.npy.giro2"):
            os.replace(B0 + f"mappe_{a}.npy.giro2", B0 + f"mappe_{a}.npy")
    os.replace(B0 + "mappe_righe.json.giro2", B0 + "mappe_righe.json")
print("FINITO tetto")
