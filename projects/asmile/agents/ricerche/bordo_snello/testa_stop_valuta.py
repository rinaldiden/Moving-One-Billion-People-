#!/usr/bin/env python3
"""testa_stop_valuta.py — misure della testa stop (14/12): 1) classi identiche all'in uso; 2) stop presi sul giro 11/12 sui tratti
FUORI allenamento (piega p1 allenata su B,D,F misura A,C,E,G; p2 il contrario); 3) falsi stop sul test fisso: pixel e fotogrammi con
>= 150 px di stop falso nel CORRIDOIO davanti (trapezio 512x288: base 96-416 a y=287, cima 216-296 a y=150); 4) ms Mac 1 thread.
stop finale = segmentazione {33,11} OPPURE testa > SOGLIA (solo per le regole dello stop)."""
import json, os, sys, time
import numpy as np, cv2, onnxruntime as ort
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import stop_giro1112 as SG
import testa_stop as TS
SOGLIA = float(os.environ.get("SOGLIA", "0.5"))
COR = np.zeros((288, 512), np.uint8); cv2.fillPoly(COR, [np.array([[96, 287], [416, 287], [296, 150], [216, 150]], np.int32)], 1); COR = COR > 0


def sess(p, th=1):
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def run(s, img):
    o = s.run(None, {"gray": img.astype(np.float32)[None, None]})
    c = o[0].reshape(288, 512); st = np.isin(c, (33, 11))
    if len(o) > 1:
        st = st | (o[1][0, 0] > SOGLIA)
    return c, st


def giro(onnx_p, tratti):
    s = sess(onnx_p, 3); R = [json.loads(l) for l in open(SG.OUT + "/stop.jsonl")]; R = [r for r in R if r["tratto"] in tratti]
    fr = []; I = U = 0
    for r in R:
        rel = r["file"].split(os.sep, 1)[1]; lab = cv2.imread(SG.OUT + "/lab/" + rel, 0)
        _, st = run(s, cv2.imread(SG.OUT + "/bordo/" + rel, 0)); g = np.isin(lab, (33, 11)); v = lab != 255
        I += (g & st).sum(); U += (g | (st & v)).sum()
        fr.append((r["t"], int(g.sum()), int((g & st).sum())))
    presi = []
    for ora, t, k, cosa in SG.CASI:
        if k not in tratti:
            continue
        w = [f for f in fr if t - 3 <= f[0] <= t + 1 and f[1] >= 30]
        n = sum(1 for f in w if f[2] >= 0.3 * f[1]); presi.append((ora, n, len(w), n >= 2))
    return presi, round(I / max(U, 1), 3)


def fisso(onnx_p):
    rows, D, T = None, None, None
    sys.path[:0] = [TS.MP, os.path.join(TS.MP, "..", "copia_veloce")]
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(TS.MP, "split_round3.json"))
    import train as T, metriche
    D = os.environ["ASMILE_SEG_DATI"]; sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"])); _, rr = T.carica_indice(0.05)
    te = [r for r in rr if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
    s = sess(onnx_p, 3); fp = fpc = nfr = tp = fn = 0; classi = []
    for r in te:
        lab = metriche.leggi_lab(D, r); c, st = run(s, cv2.imread(os.path.join(D, r["file"]), 0))
        g = np.isin(lab, (33, 11)); v = lab != 255; f = st & ~g & v
        fp += f.sum(); fpc += (f & COR).sum(); nfr += (f & COR).sum() >= 150; tp += (st & g).sum(); fn += (g & ~st).sum()
        classi.append(c)
    return dict(falsi_px=int(fp), falsi_px_corridoio=int(fpc), fotogrammi_stop_falso_corridoio=int(nfr), veri_px=int(tp), mancati_px=int(fn),
                iou=round(tp / max(tp + fp + fn, 1), 3), n=len(te)), classi


if __name__ == "__main__":
    O = TS.O; IU = TS.IN_USO; res = {}
    for nome, p in (("in_uso", IU), ("testa", O + "asmile_seg_s4m_s0_int8_nhwc_rs_testastop_%s.onnx")):
        g1 = giro(p % "p1" if "%" in p else p, "ACEG"); g2 = giro(p % "p2" if "%" in p else p, "BDF")
        res[nome] = dict(giro_fuori=g1[0] + g2[0], iou_fuori=(g1[1], g2[1]), presi=sum(x[3] for x in g1[0] + g2[0]))
        print(nome, "presi fuori", res[nome]["presi"], "/", len(g1[0] + g2[0]), res[nome]["giro_fuori"], "IoU", res[nome]["iou_fuori"], flush=True)
    f0, c0 = fisso(IU); f1, c1 = fisso(O + "asmile_seg_s4m_s0_int8_nhwc_rs_testastop_tutti.onnx")
    res["fisso"] = dict(in_uso=f0, testa=f1, classi_identiche=all(np.array_equal(a, b) for a, b in zip(c0, c1)))
    print("fisso in uso", f0); print("fisso testa", f1); print("61 classi identiche su", len(c0), "fotogrammi:", res["fisso"]["classi_identiche"])
    x = np.random.RandomState(0).rand(1, 1, 288, 512).astype(np.float32) * 255; ms = {}
    S = {k: sess(p, 1) for k, p in (("in_uso", IU), ("testa", O + "asmile_seg_s4m_s0_int8_nhwc_rs_testastop_tutti.onnx"))}
    T_ = {k: [] for k in S}
    for b in range(8):
        for k, s in S.items():
            for _ in range(25):
                t = time.perf_counter(); s.run(None, {"gray": x}); T_[k].append((time.perf_counter() - t) * 1000)
    for k, v in T_.items():
        v = np.array(v[50:]); ms[k] = (round(float(np.percentile(v, 50)), 2), round(float(np.percentile(v, 99)), 2))
    res["ms_mac_1thread_p50_p99"] = ms; print("ms Mac 1 thread", ms)
    json.dump(res, open(O + "valuta_soglia%s.json" % SOGLIA, "w"), indent=1, default=str)
