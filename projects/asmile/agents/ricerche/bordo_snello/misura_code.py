#!/usr/bin/env python3
"""misura_code.py — asmile-bordo-snello 09/12: le varianti di coda (chirurgia_uscita.py) contro l'ONNX in uso sugli stessi 200
fotogrammi: accordo, richiamo/precisione delle classi PROTETTE (persone, bici, pali, strisce...) e della persona, ms Mac a 1 e 2
thread (blocchi alterni, senza spinning come a bordo). Leggero (CPU). Uscita: risultati_code_mac.json.
Uso: misura_code.py [q2,q2p,q2pl]"""
import json, os, sys, time
import numpy as np, onnxruntime as ort

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
from chirurgia_uscita import PROTETTE, IN, OUT  # noqa: E402

PERS = [0, 1, 20, 21, 58]
var = (sys.argv[1] if len(sys.argv) > 1 else "q2,q2p,q2pl").split(",")
X = np.load(os.path.expanduser("~/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy")).astype(np.float32)
M = {"in_uso": IN, **{v: os.path.join(OUT, os.path.basename(IN)[:-5] + f"_{v}.onnx") for v in var}}
Y = {}
for k, p in M.items():
    s = ort.InferenceSession(p, providers=["CPUExecutionProvider"])
    Y[k] = np.stack([s.run(None, {"gray": x[None, None]})[0][0] for x in X])
ref = Y["in_uso"]; pr = np.isin(ref, PROTETTE); pe = np.isin(ref, PERS)
res = dict(pixel_protetti_in_uso=int(pr.sum()), protette=PROTETTE, qualita={}, ms={})
for k in var:
    y = Y[k]; py = np.isin(y, PROTETTE)
    res["qualita"][k] = dict(accordo=round(float((y == ref).mean()), 4), richiamo_protette=round(float((y[pr] == ref[pr]).mean()), 4),
                             precisione_protette=round(float((y[py] == ref[py]).mean()), 4), richiamo_persona=round(float((y[pe] == ref[pe]).mean()), 4),
                             persona_in_piu=round(float((np.isin(y, PERS) & ~pe).sum() / max(1, pe.sum())), 4),
                             sicurezza_in_piu=round(float((py & ~pr).sum() / max(1, pr.sum())), 4))
print(json.dumps(res["qualita"]), flush=True)
for thr in (1, 2):
    S = {}
    for k, p in M.items():
        so = ort.SessionOptions(); so.intra_op_num_threads = thr; so.inter_op_num_threads = 1
        so.add_session_config_entry("session.intra_op.allow_spinning", "0")
        S[k] = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
    T = {k: [] for k in S}
    for g in range(10):
        for k in (list(S) if g % 2 == 0 else list(S)[::-1]):
            for i in range(30):
                a = time.perf_counter(); S[k].run(None, {"gray": X[i][None, None]}); T[k].append((time.perf_counter() - a) * 1e3)
    res["ms"][f"{thr}t"] = {k: dict(zip(("p50", "p95", "p99"), [round(float(v), 2) for v in np.percentile(t, [50, 95, 99])])) for k, t in T.items()}
    print(thr, res["ms"][f"{thr}t"], flush=True)
json.dump(res, open(os.path.join(QUI, "risultati_code_mac.json"), "w"), indent=1)
