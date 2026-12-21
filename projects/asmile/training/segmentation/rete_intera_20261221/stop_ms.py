#!/usr/bin/env python3
"""stop_ms.py — banco stop (giro 11/12 con i 10 stop veri e la zebratura 14:44:58; banco fisso 658 fotogrammi: stop falsi davanti)
e tempo sul Mac (1 thread, 200 giri, p50/p99) per la rete nuova e quella in uso. Uso: stop_ms.py <onnx_nuovo> <dir_out>
(valuta_banco.py e valuta_stop_1112.py misurano le ETICHETTE del maestro dello stop, non una rete: per la rete si usano le stesse
due prove con testa_stop_valuta.giro/fisso, come riallena_testa.py.)"""
import json, os, sys, time
import numpy as np, onnxruntime as ort
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "agents", "ricerche", "bordo_snello"))
import testa_stop_valuta as TV
sys.path.insert(0, QUI); import prepara_set as P
nuovo, D = sys.argv[1], sys.argv[2]
M = {"nuova": nuovo, "in_uso": P.T.IN_USO}
S = {}
for k, p in M.items():
    g, iou = TV.giro(p, "ABCDEFG"); f, _ = TV.fisso(p)
    S[k] = dict(giro_presi=sum(x[3] for x in g if x[0] != "14:44:58"), zebratura=any(x[3] for x in g if x[0] == "14:44:58"), giro_iou=iou,
                fisso_falsi_corridoio=f["fotogrammi_stop_falso_corridoio"], fisso_iou=f["iou"])
    print(k, S[k], flush=True)
json.dump(S, open(os.path.join(D, "stop.json"), "w"), indent=1)
import glob
x = np.load(sorted(glob.glob(P.T.CACHE + "session_20261221_100308/*.npz"))[100])["rif"].astype(np.float32)[None, None]
ms = {}
for giro in range(2):                                       # alternati due volte: niente vantaggio a chi va per secondo
    for k, p in M.items():
        so = ort.SessionOptions(); so.intra_op_num_threads = 1; so.inter_op_num_threads = 1
        s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
        for _ in range(20):
            s.run(None, {"gray": x})
        t = []
        for _ in range(200):
            a = time.perf_counter(); s.run(None, {"gray": x}); t.append((time.perf_counter() - a) * 1000)
        ms.setdefault(k, []).extend(t)
ms = {k: dict(p50=round(float(np.percentile(v, 50)), 2), p99=round(float(np.percentile(v, 99)), 2)) for k, v in ms.items()}
print("ms", ms); json.dump(ms, open(os.path.join(D, "ms.json"), "w"), indent=1)
