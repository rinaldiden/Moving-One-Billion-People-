#!/usr/bin/env python3
"""testa_ctx.py — D071 Fase 3 opzione A (fronte stop): testa stop "piu' larga" = col CONTESTO, solo se la Fase 2.2 non passa.
Stessa entrata della testa di sempre (feature Concat_4 di Asmile in uso, 93 canali a 72x128, rete CONGELATA: le 61 classi restano
identiche per costruzione), ma: conv 1x1 93->16, ReLU, conv 3x3 16->16 (contesto: una linea sottile si riconosce dai vicini),
ReLU, conv 1x1 16->1, sigmoide, ricampionata a 288x512; perdita a PIENA risoluzione (lezione del fronte cordolo 22/12).
ms misurati PRIMA sul Mac (int8 + testa fp32, 1 thread): in uso 23,04/23,81, testa 1x1 x1,032, questa x1,040/x1,042 (h16);
h24 x1,053/x1,063 -> fuori dal +5%, scartata prima di allenare.
Split per GIRO come misura_stop (teste 'banco' e lascia-un-giorno-fuori), stesso giudice (giudica_d071.giudica_stop).
Feature in cache come uint8 (sono gia' int8 nel grafo: scala 0,06951841, zero 89): ~0,9 MB a fotogramma, locale.
Uso: ~/.asmile_depth_venv/bin/python testa_ctx.py cache|allena|tutto   poi  D071_STOP_PREF=ctx_ D071_STOP_NOME=valuta_ctx misura_stop.py uscite/valuta
"""
import json, os, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import misura_stop as MS
OUT = MS.OUT; C = OUT + "ctx_cache/"
SCALA, ZERO = 0.06951841, 89
HID = 16


def righe():
    """(chiave, img, etichetta 288x512 con 1/0/255, gruppo) per giro 11/12 corretto a mano, 700 del TRAIN, set stop."""
    import testa_stop as TS, stop_giro1112 as SG
    S = MS._S(); out = []
    for l in open(SG.OUT + "/stop.jsonl"):
        r = json.loads(l); rel = r["file"].split(os.sep, 1)[1]
        out.append(("giro/" + rel, SG.OUT + "/bordo/" + rel, ("giro", SG.OUT + "/lab/" + rel), "giro_" + r["tratto"]))
    rows, D, T = TS.righe_train()
    for r in rows:
        out.append(("train/" + r["file"], os.path.join(D, r["file"]), ("train", D, r), "train"))
    for r in MS.leggi_set():
        out.append(("set/" + r["img"], os.path.join(S.SET, r["img"]), ("set", os.path.join(S.SET, r["lab"])), "set:" + MS.gruppo_set(r)))
    return out


def etichetta(e):
    import testa_stop as TS
    if e[0] == "giro":
        return TS.stop_lab(cv2.imread(e[1], 0))
    if e[0] == "train":
        sys.path[:0] = [TS.MP]; import metriche
        return TS.stop_lab(metriche.leggi_lab(e[1], e[2]))
    return cv2.imread(e[1], 0)


def nome_cache(k):
    return C + k.replace("/", "__")[:-4] + ".npz"


def cache():
    import testa_stop as TS
    os.makedirs(C, exist_ok=True); s = TS.sess_feat(); nin = s.get_inputs()[0].name; n = 0
    for k, img, e, g in righe():
        f = nome_cache(k)
        if os.path.exists(f):
            continue
        _, x = s.run(None, {nin: cv2.imread(img, 0).astype(np.float32)[None, None]})
        q = np.clip(np.round(x[0] / SCALA) + ZERO, 0, 255).astype(np.uint8)
        np.savez(f, q=q, y=etichetta(e)); n += 1
    print("cache: nuovi", n, flush=True)


def allena_una(nome, R, epoche=8):
    import torch
    torch.set_num_threads(3); torch.manual_seed(0)
    tieni = MS.fuori(nome); R = [r for r in R if tieni(r[3])]
    # media e scarto per canale da un campione
    camp = [np.load(nome_cache(r[0]))["q"] for r in R[:: max(1, len(R) // 200)]]
    A = (np.stack(camp).astype(np.float32) - ZERO) * SCALA
    mu = A.mean((0, 2, 3)); sd = A.std((0, 2, 3)) + 1e-3
    npos = sum(int((np.load(nome_cache(r[0]))["y"] == 1).sum()) for r in R[:: max(1, len(R) // 200)])
    nneg = sum(int((np.load(nome_cache(r[0]))["y"] == 0).sum()) for r in R[:: max(1, len(R) // 200)])
    pw = torch.tensor(min(10.0, nneg / max(npos, 1)))
    net = torch.nn.Sequential(torch.nn.Conv2d(93, HID, 1), torch.nn.ReLU(), torch.nn.Conv2d(HID, HID, 3, padding=1), torch.nn.ReLU(),
                              torch.nn.Conv2d(HID, 1, 1))
    opt = torch.optim.Adam(net.parameters(), 3e-3, weight_decay=1e-4)
    MU, SD = torch.tensor(mu)[None, :, None, None], torch.tensor(sd)[None, :, None, None]
    rng = np.random.RandomState(0)
    for ep in range(epoche):
        perm = rng.permutation(len(R)); tot = 0.0
        for i in range(0, len(perm), 8):
            b = [np.load(nome_cache(R[j][0])) for j in perm[i:i + 8]]
            x = (torch.tensor(np.stack([z["q"] for z in b]).astype(np.float32)) - ZERO) * SCALA
            y = torch.tensor(np.stack([z["y"] for z in b]).astype(np.float32))[:, None]
            lo = torch.nn.functional.interpolate(net((x - MU) / SD), size=(288, 512), mode="bilinear", align_corners=False)
            v = (y != 255).float(); yy = torch.where(y == 1, 1.0, 0.0)
            l = (torch.nn.functional.binary_cross_entropy_with_logits(lo, yy, pos_weight=pw, reduction="none") * v).sum() / v.sum().clamp(min=1)
            opt.zero_grad(); l.backward(); opt.step(); tot += float(l)
        print(nome, "epoca", ep, "perdita", round(tot / max(1, len(perm) // 8), 4), flush=True)
    W1 = net[0].weight.detach().numpy(); b1 = net[0].bias.detach().numpy()
    W1n = (W1 / sd[None, :, None, None]).astype(np.float32); b1n = (b1 - (W1[:, :, 0, 0] * (mu / sd)[None]).sum(1)).astype(np.float32)
    esporta(OUT + f"ctx_testa_{nome}.onnx", W1n, b1n, net[2].weight.detach().numpy(), net[2].bias.detach().numpy(),
            net[4].weight.detach().numpy(), net[4].bias.detach().numpy())
    return sorted({r[3][4:] if r[3].startswith("set:") else r[3] for r in R}), len(R)


def esporta(out, W1, b1, W2, b2, W3, b3):
    import onnx
    from onnx import helper, numpy_helper, TensorProto
    import testa_stop as TS
    m = onnx.load(TS.IN_USO); g = m.graph
    for nm, a in (("cx_w1", W1), ("cx_b1", b1), ("cx_w2", W2), ("cx_b2", b2), ("cx_w3", W3), ("cx_b3", b3)):
        g.initializer.append(numpy_helper.from_array(np.ascontiguousarray(a, np.float32), nm))
    g.initializer.append(numpy_helper.from_array(np.array([1, 1, 288, 512], np.int64), "cx_sz"))
    g.node.extend([helper.make_node("Conv", [TS.FEAT, "cx_w1", "cx_b1"], ["cx_h1"]), helper.make_node("Relu", ["cx_h1"], ["cx_r1"]),
                   helper.make_node("Conv", ["cx_r1", "cx_w2", "cx_b2"], ["cx_h2"], pads=[1, 1, 1, 1]), helper.make_node("Relu", ["cx_h2"], ["cx_r2"]),
                   helper.make_node("Conv", ["cx_r2", "cx_w3", "cx_b3"], ["cx_l"]), helper.make_node("Sigmoid", ["cx_l"], ["cx_s"]),
                   helper.make_node("Resize", ["cx_s", "", "", "cx_sz"], ["stop_p"], mode="linear")])
    g.output.append(helper.make_tensor_value_info("stop_p", TensorProto.FLOAT, [1, 1, 288, 512])); onnx.save(m, out); print("ONNX", out, flush=True)


def allena():
    R = righe(); info = {}
    for nome in ("banco",) + tuple("lodo_" + d for d in MS.GIORNI_LODO):
        gr, n = allena_una(nome, R); info[nome] = dict(fotogrammi=n, gruppi_allenamento=gr)
    json.dump(info, open(OUT + "ctx_teste.json", "w"), indent=1)


if __name__ == "__main__":
    os.nice(5)
    c = sys.argv[1]
    if c in ("cache", "tutto"):
        cache()
    if c in ("allena", "tutto"):
        allena()
