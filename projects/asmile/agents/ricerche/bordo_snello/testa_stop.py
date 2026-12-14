#!/usr/bin/env python3
"""testa_stop.py — asmile-bordo-snello 14/12 (Daniele 15:30: «allena solo quei segmenti per Asmile, fallo entrare nella v1.2.5»).
Asmile in uso (s4m_s0 int8 nhwc_rs) CONGELATO: le 61 classi restano identiche per costruzione (nessun nodo toccato, si aggiunge
solo un'uscita). Una TESTA PICCOLA binaria 'stop' (linea a terra 33 + cartello 11) legge le feature gia' calcolate a 1/4
('/net/Concat_4_output_0', ingresso della rif_out: logit 1/8 ricampionati + rif_feat) -> conv1x1 C->16, ReLU, conv1x1 16->1.
Dati: 506 fotogrammi del giro 11/12 corretti a mano (stop_giro1112) + fotogrammi del TRAIN del dataset (mai il test fisso) come
negativi/positivi con la loro etichetta (cordoli, tombini, frecce, zebrature, scritte = 0; linea di stop/cartello = 1).
Passi: feat (estrae pixel campionati) | allena <tratti_giro> <out.pt> | onnx <pt> | valuta
"""
import json, os, random, sys
import numpy as np, cv2, onnx, onnxruntime as ort
from onnx import helper, numpy_helper, TensorProto

QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
MP = os.path.join(ASM, "training", "segmentation", "modello_pi")
CH = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia/")
IN_USO = CH + "asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx"
O = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/testa_stop/")
S = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/stop1112/")
FEAT = "/net/Concat_4_output_0_DequantizeLinear_Output"


def sess_feat():
    m = onnx.load(IN_USO)
    m.graph.output.append(helper.make_tensor_value_info(FEAT, TensorProto.FLOAT, None))
    p = O + "in_uso_con_feat.onnx"; onnx.save(m, p)
    so = ort.SessionOptions(); so.intra_op_num_threads = 3
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def stop_lab(lab):
    y = np.full(lab.shape, 255, np.uint8); v = lab != 255
    y[v] = 0; y[(lab == 33) | (lab == 11)] = 1
    return y


def righe_train(n=700, seme=0):
    sys.path[:0] = [MP, os.path.join(MP, "..", "copia_veloce")]
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(MP, "split_round3.json"))
    import train as T
    sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"])); _, rows = T.carica_indice(0.05)
    esc = set(sp.get("escluse", [])) | {"session_20261203_114254"}
    tr = [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in esc
          and r["unita"] == "asmile-001"]
    dif = [r for r in tr if any(k in r["pixel"] for k in ("33", "11", "32", "40", "44", "46", "52"))]
    random.Random(seme).shuffle(dif)
    return dif[:n], os.environ["ASMILE_SEG_DATI"], T


def feat():
    s = sess_feat(); nin = s.get_inputs()[0].name
    X, Y, G = [], [], []
    def aggiungi(img, lab, gruppo, k):
        c, f = s.run(None, {nin: img.astype(np.float32)[None, None]})
        f = f[0]                                                         # (C, 72, 128)
        y = cv2.resize(stop_lab(lab), (f.shape[2], f.shape[1]), interpolation=cv2.INTER_NEAREST)
        pos = np.argwhere(y == 1); neg = np.argwhere(y == 0)
        sel = [pos] + ([neg[np.random.choice(len(neg), min(k, len(neg)), replace=False)]] if len(neg) else [])
        for q in sel:
            if len(q):
                X.append(f[:, q[:, 0], q[:, 1]].T.astype(np.float16)); Y.append(y[q[:, 0], q[:, 1]]); G.extend([gruppo] * len(q))
    for l in open(S + "stop.jsonl"):
        r = json.loads(l); rel = r["file"].split(os.sep, 1)[1]
        aggiungi(cv2.imread(S + "bordo/" + rel, 0), cv2.imread(S + "lab/" + rel, 0), "giro_" + r["tratto"], 600)
    rows, D, T = righe_train()
    import metriche
    for r in rows:
        aggiungi(cv2.imread(os.path.join(D, r["file"]), 0), metriche.leggi_lab(D, r), "train", 600)
    np.savez(O + "feat.npz", X=np.concatenate(X), Y=np.concatenate(Y), G=np.array(G))
    print("pixel", sum(len(y) for y in Y), "positivi", int(np.concatenate(Y).sum()))


def allena(tratti, out, epoche=8):
    import torch
    torch.set_num_threads(3)
    z = np.load(O + "feat.npz"); X, Y, G = z["X"].astype(np.float32), z["Y"].astype(np.float32), z["G"]
    m = np.array([g == "train" or g[-1] in tratti for g in G])
    X, Y = torch.tensor(X[m]), torch.tensor(Y[m])
    mu, sd = X.mean(0), X.std(0) + 1e-3
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], 16), torch.nn.ReLU(), torch.nn.Linear(16, 1))
    opt = torch.optim.Adam(net.parameters(), 3e-3, weight_decay=1e-4)
    pw = torch.tensor(min(10.0, float((Y == 0).sum() / max((Y == 1).sum(), 1))))
    for e in range(epoche):
        perm = torch.randperm(len(Y))
        for i in range(0, len(Y), 8192):
            b = perm[i:i + 8192]
            l = torch.nn.functional.binary_cross_entropy_with_logits(net((X[b] - mu) / sd)[:, 0], Y[b], pos_weight=pw)
            opt.zero_grad(); l.backward(); opt.step()
    torch.save(dict(net=net.state_dict(), mu=mu, sd=sd, C=X.shape[1]), out)
    print("allenata", out, "pixel", len(Y), "pos", int(Y.sum()))


def onnx_testa(pt, out):
    """in uso + testa: uscite 'classi' (IDENTICA) e 'stop_p' (probabilita' 288x512)."""
    import torch
    d = torch.load(pt); W1 = d["net"]["0.weight"].numpy(); b1 = d["net"]["0.bias"].numpy()
    W2 = d["net"]["2.weight"].numpy(); b2 = d["net"]["2.bias"].numpy(); mu = d["mu"].numpy(); sd = d["sd"].numpy()
    W1n = (W1 / sd[None]).astype(np.float32); b1n = (b1 - (W1 * (mu / sd)[None]).sum(1)).astype(np.float32)   # normalizzazione dentro
    m = onnx.load(IN_USO); g = m.graph
    g.initializer.extend([numpy_helper.from_array(W1n[:, :, None, None], "ts_w1"), numpy_helper.from_array(b1n, "ts_b1"),
                          numpy_helper.from_array(W2[:, :, None, None].astype(np.float32), "ts_w2"),
                          numpy_helper.from_array(b2.astype(np.float32), "ts_b2"),
                          numpy_helper.from_array(np.array([1, 1, 288, 512], np.int64), "ts_size")])
    g.node.extend([helper.make_node("Conv", [FEAT, "ts_w1", "ts_b1"], ["ts_h"]), helper.make_node("Relu", ["ts_h"], ["ts_hr"]),
                   helper.make_node("Conv", ["ts_hr", "ts_w2", "ts_b2"], ["ts_l"]), helper.make_node("Sigmoid", ["ts_l"], ["ts_s"]),
                   helper.make_node("Resize", ["ts_s", "", "", "ts_size"], ["stop_p"], mode="linear")])
    g.output.append(helper.make_tensor_value_info("stop_p", TensorProto.FLOAT, [1, 1, 288, 512]))
    onnx.save(m, out); print("ONNX", out)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "feat":
        feat()
    elif c == "allena":
        allena(sys.argv[2], sys.argv[3])
    elif c == "onnx":
        onnx_testa(sys.argv[2], sys.argv[3])
