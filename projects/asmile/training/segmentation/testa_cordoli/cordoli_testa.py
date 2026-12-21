#!/usr/bin/env python3
"""cordoli_testa.py — D056: TESTA separata per i cordoli (metodo della testa stop, feedback_testa_separata_per_segmento).
Asmile in uso (s4m_s0 int8 nhwc_rs, quello di #001) CONGELATO: le 61 classi restano identiche per costruzione; si aggiunge solo
un'uscita 'cordolo_p' da una testa piccola sulle feature gia' calcolate ('/net/Concat_4', 1/4) -> conv1x1 C->16, ReLU, 16->1.
Etichette: cordoli_geo.etichetta (candidati confermati dal gradino misurato con le due camere), dalla cache di cordoli_estrai.py.

Split per SESSIONE/TRATTO, mai per fotogramma:
  BANCO FISSO = parchetto del 21/12 (session_20261221_100308, t_video 430-660 s): mai in allenamento.
  FUORI       = session_20261216_170033 (giorno, citta') e session_20261219_180454 (notte): mai in allenamento.
  ALLENA      = tutte le altre sessioni #001 dal 02/12 (calib_asmile-001 valida) + 21/12 fuori dal parchetto (con 20 s di stacco).
Passi:  set (etichette + feature campionate) | allena [--epoche 8] | valuta [--soglie ...] | onnx | tutto
Pesante? No: CPU, 3 thread, nice 10 (la GPU resta a SAM 3).
"""
import argparse, glob, json, os, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import cordoli_geo as G
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
BASE = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/set_cordoli/")
CACHE = BASE + "cache/"
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/testa_cordoli/")
IN_USO = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_s4m_s0_int8_nhwc_rs.onnx")
FEAT = "/net/Concat_4_output_0_DequantizeLinear_Output"
PARCO = ("session_20261221_100308", 430.0, 660.0)
FUORI = ("session_20261216_170033", "session_20261219_180454")
# 2o giro 21/12: soglia scelta su dati di CONTROLLO separati (mai negli esami, mai in allenamento)
CONTROLLO = ("session_20261216_102929", "session_20261214_181315")
GIRO_OGGI = ("session_20261221_100308", "session_20261221_113424")        # banco di Daniele: pesano di piu' in allenamento
COR = np.zeros((288, 512), np.uint8); cv2.fillPoly(COR, [np.array([[96, 287], [416, 287], [296, 150], [216, 150]], np.int32)], 1); COR = COR > 0


def gruppo(sess, t):
    if sess == PARCO[0] and PARCO[1] <= t <= PARCO[2]:
        return "parco"
    if sess == PARCO[0] and PARCO[1] - 20 <= t <= PARCO[2] + 20:
        return "stacco"
    if sess in FUORI:
        return "fuori"
    if sess in CONTROLLO:
        return "controllo"
    return "allena"


def sess_feat(th=3):
    import onnx, onnxruntime as ort
    from onnx import helper, TensorProto
    p = OUT + "in_uso_con_feat.onnx"
    if not os.path.exists(p):
        os.makedirs(OUT, exist_ok=True)
        m = onnx.load(IN_USO); m.graph.output.append(helper.make_tensor_value_info(FEAT, TensorProto.FLOAT, None)); onnx.save(m, p)
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def fai_set(k_neg=500, feat=False):
    """etichette per ogni fotogramma in cache (salvate in set_cordoli/lab/<sess>/fNNNNNN.png + indice.jsonl con provenienza) e
    feature campionate per allenare: tutti i positivi, tutti i negativi difficili (fino a 400), k_neg negativi a caso."""
    os.nice(10)
    s = sess_feat(); nin = s.get_inputs()[0].name
    rng = np.random.RandomState(0); X, Y, Gr, W = [], [], [], []
    ind = open(BASE + "indice.jsonl", "w"); tot = dict(fotogrammi=0, senza_piano=0, con_cordolo=0, px1=0)
    for sd in sorted(glob.glob(CACHE + "session_*")):
        sess = os.path.basename(sd); os.makedirs(BASE + "lab/" + sess, exist_ok=True)
        for p in sorted(glob.glob(sd + "/f*.npz")):
            z = np.load(p); t = float(z["t_video"]); g = gruppo(sess, t)
            if g == "stacco":
                continue
            lab, info = G.etichetta(z)
            tot["fotogrammi"] += 1
            if lab is None:
                tot["senza_piano"] += 1; continue
            fr = os.path.basename(p)[:-4]
            cv2.imwrite(f"{BASE}lab/{sess}/{fr}.png", lab)
            n1 = int((lab == 1).sum()); tot["px1"] += n1; tot["con_cordolo"] += n1 > 0
            ind.write(json.dumps(dict(unita="asmile-001", sessione=sess, f=fr, t=round(t, 2), gruppo=g, px_cordolo=n1,
                                      px_neg_diff=info["px_neg_diff"], piano=info["piano"],
                                      pezzi=[q for q in info["pezzi"] if q["ok"]],
                                      provenienza="candidati (Asmile in uso/maestro/confine/stereo) + gradino stereo 5-40 cm, pezzi >= 1 m")) + "\n")
            if g != "allena" or not feat:
                continue
            _, f = s.run(None, {nin: z["rif"].astype(np.float32)[None, None]}); f = f[0]
            hh, ww = f.shape[1:]
            y = cv2.resize(lab, (ww, hh), interpolation=cv2.INTER_NEAREST)
            # negativi difficili alla risoluzione delle feature: Asmile in uso dice cordolo ma l'etichetta e' 0
            cu = cv2.resize((z["classi"] == 46).astype(np.uint8), (ww, hh), interpolation=cv2.INTER_NEAREST) > 0
            pos = np.argwhere(y == 1); dif = np.argwhere((y == 0) & cu); neg = np.argwhere(y == 0)
            if len(dif) > 400:
                dif = dif[rng.choice(len(dif), 400, replace=False)]
            if len(neg) > k_neg:
                neg = neg[rng.choice(len(neg), k_neg, replace=False)]
            for q, peso in ((pos, 1.0), (dif, 2.0), (neg, 1.0)):
                if len(q):
                    X.append(f[:, q[:, 0], q[:, 1]].T.astype(np.float16)); Y.append(y[q[:, 0], q[:, 1]]); W.append(np.full(len(q), peso, np.float32))
                    Gr.extend([sess] * len(q))
    ind.close()
    if not feat:
        json.dump(tot, open(BASE + "set_stato.json", "w"), indent=1); print("set", tot); return
    X = np.concatenate(X); Y = (np.concatenate(Y) == 1).astype(np.uint8); W = np.concatenate(W)
    np.savez(BASE + "feat.npz", X=X, Y=Y, W=W, G=np.array(Gr))
    tot.update(pixel=len(Y), pixel_pos=int(Y.sum())); json.dump(tot, open(BASE + "set_stato.json", "w"), indent=1)
    print("set", tot)


def allena(epoche=8, nasc=16, out=None, pw_max=10.0):
    import torch
    torch.set_num_threads(3); os.nice(10)
    z = np.load(BASE + "feat.npz"); X = torch.tensor(z["X"].astype(np.float32)); Y = torch.tensor(z["Y"].astype(np.float32)); W = torch.tensor(z["W"])
    mu, sd = X.mean(0), X.std(0) + 1e-3
    torch.manual_seed(0)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], nasc), torch.nn.ReLU(), torch.nn.Linear(nasc, 1))
    opt = torch.optim.Adam(net.parameters(), 3e-3, weight_decay=1e-4)
    pw = torch.tensor(min(pw_max, float((Y == 0).sum() / max((Y == 1).sum(), 1))))
    for e in range(epoche):
        perm = torch.randperm(len(Y)); tl = 0
        for i in range(0, len(Y), 8192):
            b = perm[i:i + 8192]
            l = (torch.nn.functional.binary_cross_entropy_with_logits(net((X[b] - mu) / sd)[:, 0], Y[b], pos_weight=pw, reduction="none") * W[b]).mean()
            opt.zero_grad(); l.backward(); opt.step(); tl += float(l) * len(b)
        print("epoca", e, round(tl / len(Y), 4), flush=True)
    out = out or OUT + "testa_cordoli.pt"
    torch.save(dict(net=net.state_dict(), mu=mu, sd=sd, C=X.shape[1]), out); print("allenata", out, "pixel", len(Y), "pos", int(Y.sum()))
    return out


def onnx_testa(pt=None, out=None):
    """in uso + testa: uscite 'classi' (IDENTICA, nessun nodo toccato) e 'cordolo_p' (probabilita' 288x512)."""
    import torch, onnx
    from onnx import helper, numpy_helper, TensorProto
    pt = pt or OUT + "testa_cordoli.pt"; out = out or OUT + "asmile_seg_s4m_s0_int8_nhwc_rs_testacordoli.onnx"
    d = torch.load(pt); W1 = d["net"]["0.weight"].numpy(); b1 = d["net"]["0.bias"].numpy()
    W2 = d["net"]["2.weight"].numpy(); b2 = d["net"]["2.bias"].numpy(); mu = d["mu"].numpy(); sd = d["sd"].numpy()
    W1n = (W1 / sd[None]).astype(np.float32); b1n = (b1 - (W1 * (mu / sd)[None]).sum(1)).astype(np.float32)
    m = onnx.load(IN_USO); g = m.graph
    g.initializer.extend([numpy_helper.from_array(W1n[:, :, None, None], "tc_w1"), numpy_helper.from_array(b1n, "tc_b1"),
                          numpy_helper.from_array(W2[:, :, None, None].astype(np.float32), "tc_w2"),
                          numpy_helper.from_array(b2.astype(np.float32), "tc_b2"),
                          numpy_helper.from_array(np.array([1, 1, 288, 512], np.int64), "tc_size")])
    g.node.extend([helper.make_node("Conv", [FEAT, "tc_w1", "tc_b1"], ["tc_h"]), helper.make_node("Relu", ["tc_h"], ["tc_hr"]),
                   helper.make_node("Conv", ["tc_hr", "tc_w2", "tc_b2"], ["tc_l"]), helper.make_node("Sigmoid", ["tc_l"], ["tc_s"]),
                   helper.make_node("Resize", ["tc_s", "", "", "tc_size"], ["cordolo_p"], mode="linear")])
    g.output.append(helper.make_tensor_value_info("cordolo_p", TensorProto.FLOAT, [1, 1, 288, 512]))
    onnx.save(m, out); print("ONNX", out); return out


def valuta(onnx_p=None, soglie=(0.7, 0.9, 0.95, 0.98), gruppi=("parco", "fuori"), salva=None):
    """per gruppo tenuto fuori: recall / precisione / IoU del cordolo sui pixel etichettati (255 esclusi), maestro grezzo
    (sfondo 'cordolo'), Asmile in uso (classe 46), testa (p > soglia), in uso OR testa; e fotogrammi con >= 150 px di cordolo
    FALSO nel corridoio davanti (etichetta 0)."""
    import onnxruntime as ort
    os.nice(10)
    onnx_p = onnx_p or OUT + "asmile_seg_s4m_s0_int8_nhwc_rs_testacordoli.onnx"
    so = ort.SessionOptions(); so.intra_op_num_threads = 3; s = ort.InferenceSession(onnx_p, so, providers=["CPUExecutionProvider"])
    R = [json.loads(l) for l in open(BASE + "indice.jsonl")]
    ris = {}
    for gname in gruppi:
        acc = {}
        def add(k, pred, lab):
            a = acc.setdefault(k, dict(tp=0, fp=0, fn=0, fp_cor=0, fantasmi=0, n=0, pezzi=0, pezzi_visti=0, tm=0, fm=0, nm=0))
            # quanto si avvicina al MAESTRO: IoU contro (maestro 'cordolo' E stereo) sui pixel etichettati (Daniele 21/12)
            Tm = (m2_ == 3) & (lab == 1); ok_ = lab != 255
            a["tm"] += int((pred & Tm).sum()); a["fm"] += int((pred & ~Tm & ok_).sum()); a["nm"] += int((~pred & Tm).sum())
            # FANTASMA: cordolo visto nel corridoio davanti lontano (> ~15 px, ~0,3-0,6 m) da ogni cordolo confermato: una
            # fascia un po' piu' larga attorno a un cordolo vero non e' un cordolo inventato
            lontano = cv2.dilate((lab == 1).astype(np.uint8), np.ones((31, 31), np.uint8)) == 0
            a["fantasmi"] += int((pred & (lab == 0) & COR & lontano).sum() >= 150)
            nk, L = cv2.connectedComponents((lab == 1).astype(np.uint8), connectivity=8)
            pd = cv2.dilate(pred.astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
            for i in range(1, nk):
                mm = L == i
                if mm.sum() >= 30:
                    a["pezzi"] += 1; a["pezzi_visti"] += int((pd & mm).sum() >= 0.3 * mm.sum())
            m = lab != 255; a["tp"] += int((pred & (lab == 1)).sum()); a["fp"] += int((pred & (lab == 0)).sum()); a["fn"] += int((~pred & (lab == 1)).sum())
            a["fp_cor"] += int((pred & (lab == 0) & COR).sum() >= 150); a["n"] += 1
        for r in R:
            if r["gruppo"] != gname:
                continue
            z = np.load(f"{CACHE}{r['sessione']}/{r['f']}.npz")
            m2_ = z["m2f"]
            if (m2_ == 255).mean() > 0.95:
                continue                                                         # solo i fotogrammi col maestro: confronto alla pari
            lab = cv2.imread(f"{BASE}lab/{r['sessione']}/{r['f']}.png", 0)
            o = s.run(None, {"gray": z["rif"].astype(np.float32)[None, None]})
            cl = o[0].reshape(288, 512); p = o[1].reshape(288, 512)
            assert (cl == z["classi"]).mean() > 0.999, "le 61 classi devono restare identiche"
            add("maestro", z["m2f"] == 3, lab); add("in_uso", cl == 46, lab)
            for so_ in soglie:
                add(f"testa_{so_}", p > so_, lab)
        for k, a in acc.items():
            a["recall"] = round(a["tp"] / max(a["tp"] + a["fn"], 1), 3); a["precisione"] = round(a["tp"] / max(a["tp"] + a["fp"], 1), 3)
            a["iou"] = round(a["tp"] / max(a["tp"] + a["fp"] + a["fn"], 1), 3)
            a["pezzi_recall"] = round(a["pezzi_visti"] / max(a["pezzi"], 1), 3)
            a["iou_maestro"] = round(a["tm"] / max(a["tm"] + a["fm"] + a["nm"], 1), 3)
        ris[gname] = acc
        print(gname, json.dumps({k: {x: a[x] for x in ("recall", "precisione", "iou", "iou_maestro", "pezzi_recall", "fp_cor", "fantasmi", "n")} for k, a in acc.items()}, indent=0), flush=True)
    if salva:
        json.dump(ris, open(salva, "w"), indent=1)
    return ris


# ------------------------------------------------------------------------------------------------ testa con CONTESTO (v2)
# 21/12: la testa 1x1 (come la testa stop) non basta per una linea sottile: fuori allenamento al massimo IoU 0,27 contro 0,40-0,49
# di Asmile in uso. La v2 guarda un intorno: conv1x1 93->32, ReLU, conv3x3 32->16, ReLU, conv3x3 16->1 (~70 M MAC, ~3% della rete),
# allenata sulle MAPPE di feature intere (righe sotto l'orizzonte), etichetta ridotta a 1/4 (1 se c'e' un pixel cordolo nella cella,
# 255 se la cella e' tutta incerta).
R0 = 24                                                                     # righe 1/4 da cui si allena (sotto ~96 a 512: cielo fuori)


def feat_mappe(n_max=2200):
    os.nice(10)
    s = sess_feat(); nin = s.get_inputs()[0].name
    R = [json.loads(l) for l in open(BASE + "indice.jsonl")]
    R = [r for r in R if r["gruppo"] == "allena"]
    rng = np.random.RandomState(0)
    oggi = [r for r in R if r["sessione"] in GIRO_OGGI]; resto = [r for r in R if r["sessione"] not in GIRO_OGGI]
    pos = [r for r in resto if r["px_cordolo"] > 0]; neg = [r for r in resto if r["px_cordolo"] == 0]
    n_r = max(0, n_max - len(oggi))
    sel = oggi + list(rng.permutation(pos))[:int(n_r * 0.7)] + list(rng.permutation(neg))[:int(n_r * 0.3)]
    F = np.lib.format.open_memmap(BASE + "mappe_X.npy", "w+", np.float16, (len(sel), 93, 72 - R0, 128))
    Y = np.zeros((len(sel), 72 - R0, 128), np.uint8)
    for k, r in enumerate(sel):
        z = np.load(f"{CACHE}{r['sessione']}/{r['f']}.npz"); lab = cv2.imread(f"{BASE}lab/{r['sessione']}/{r['f']}.png", 0)
        _, f = s.run(None, {nin: z["rif"].astype(np.float32)[None, None]}); F[k] = f[0, :, R0:].astype(np.float16)
        L = lab.reshape(72, 4, 128, 4)
        y = np.where((L == 1).any((1, 3)), 1, np.where((L == 0).any((1, 3)), 0, 255)).astype(np.uint8)
        Y[k] = y[R0:]
    F.flush(); np.save(BASE + "mappe_Y.npy", Y); json.dump([dict(sessione=r["sessione"], f=r["f"]) for r in sel], open(BASE + "mappe_righe.json", "w"))
    print("mappe", F.shape, "celle cordolo", int((Y == 1).sum()))


def rete_conv():
    import torch.nn as nn
    return nn.Sequential(nn.Conv2d(93, 32, 1), nn.ReLU(), nn.Conv2d(32, 16, 3, padding=1), nn.ReLU(), nn.Conv2d(16, 1, 3, padding=1))


def lab_piena():
    """etichette a piena risoluzione (righe da R0*4) per la perdita sul 288x512 come a bordo (la testa a 1/4 con l'etichetta
    ridotta restava tiepida: p massima 0,53)."""
    righe = json.load(open(BASE + "mappe_righe.json"))
    Yf = np.zeros((len(righe), 288 - 4 * R0, 512), np.uint8)
    for k, r in enumerate(righe):
        Yf[k] = cv2.imread(f"{BASE}lab/{r['sessione']}/{r['f']}.png", 0)[4 * R0:]
    np.save(BASE + "mappe_Yf.npy", Yf); return Yf


def allena_conv(epoche=12, pw=2.0, out=None):
    import torch
    torch.set_num_threads(4); os.nice(10)
    F = np.load(BASE + "mappe_X.npy", mmap_mode="r")
    Y = np.load(BASE + "mappe_Yf.npy") if os.path.exists(BASE + "mappe_Yf.npy") else lab_piena()
    n = len(Y); sub = F[np.random.RandomState(1).choice(n, min(300, n), replace=False)].astype(np.float32)
    mu = torch.tensor(sub.mean((0, 2, 3))); sd = torch.tensor(sub.std((0, 2, 3)) + 1e-3)
    torch.manual_seed(0); net = rete_conv(); opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epoche * ((n + 31) // 32))
    for e in range(epoche):
        perm = np.random.RandomState(e).permutation(n); tl = 0
        for i in range(0, n, 32):
            b = np.sort(perm[i:i + 32])
            x = (torch.tensor(F[b].astype(np.float32)) - mu[None, :, None, None]) / sd[None, :, None, None]
            if np.random.rand() < 0.5:
                x = torch.flip(x, [3]); yb = torch.tensor(Y[b][:, :, ::-1].copy())
            else:
                yb = torch.tensor(Y[b])
            lo = torch.nn.functional.interpolate(net(x), size=yb.shape[1:], mode="bilinear", align_corners=False)[:, 0]; m = yb != 255
            l = torch.nn.functional.binary_cross_entropy_with_logits(lo[m], (yb[m] == 1).float(), pos_weight=torch.tensor(pw))
            opt.zero_grad(); l.backward(); opt.step(); sched.step(); tl += float(l)
        print("epoca", e, round(tl / ((n + 31) // 32), 4), flush=True)
    out = out or OUT + "testa_cordoli_conv.pt"
    torch.save(dict(net=net.state_dict(), mu=mu, sd=sd), out); print("allenata", out); return out


def onnx_conv(pt=None, out=None):
    """in uso + testa con contesto: 'classi' IDENTICA + 'cordolo_p' 288x512. La normalizzazione entra nel primo conv."""
    import torch, onnx
    from onnx import helper, numpy_helper, TensorProto
    pt = pt or OUT + "testa_cordoli_conv.pt"; out = out or OUT + "asmile_seg_s4m_s0_int8_nhwc_rs_testacordoli_conv.onnx"
    d = torch.load(pt); sd_ = d["net"]; mu = d["mu"].numpy(); sd = d["sd"].numpy()
    W1 = sd_["0.weight"].numpy(); b1 = sd_["0.bias"].numpy()
    W1n = (W1 / sd[None, :, None, None]).astype(np.float32); b1n = (b1 - (W1[:, :, 0, 0] * (mu / sd)[None]).sum(1)).astype(np.float32)
    m = onnx.load(IN_USO); g = m.graph
    ini = [("tc_w1", W1n), ("tc_b1", b1n), ("tc_w2", sd_["2.weight"].numpy()), ("tc_b2", sd_["2.bias"].numpy()),
           ("tc_w3", sd_["4.weight"].numpy()), ("tc_b3", sd_["4.bias"].numpy()), ("tc_size", np.array([1, 1, 288, 512], np.int64))]
    g.initializer.extend([numpy_helper.from_array(v if v.dtype == np.int64 else v.astype(np.float32), k) for k, v in ini])
    g.node.extend([helper.make_node("Conv", [FEAT, "tc_w1", "tc_b1"], ["tc_h1"]), helper.make_node("Relu", ["tc_h1"], ["tc_r1"]),
                   helper.make_node("Conv", ["tc_r1", "tc_w2", "tc_b2"], ["tc_h2"], pads=[1, 1, 1, 1]), helper.make_node("Relu", ["tc_h2"], ["tc_r2"]),
                   helper.make_node("Conv", ["tc_r2", "tc_w3", "tc_b3"], ["tc_l"], pads=[1, 1, 1, 1]),
                   helper.make_node("Resize", ["tc_l", "", "", "tc_size"], ["tc_lu"], mode="linear"),
                   helper.make_node("Sigmoid", ["tc_lu"], ["cordolo_p"])])
    g.output.append(helper.make_tensor_value_info("cordolo_p", TensorProto.FLOAT, [1, 1, 288, 512]))
    onnx.save(m, out); print("ONNX", out); return out


# ------------------------------------------------------------------------------------------------ testa v3: anche l'IMMAGINE a 1/2
# 21/12 2o giro (Daniele: lo studente deve vedere la fascia del cordolo come il maestro). Le feature di Asmile arrivano al
# massimo a 1/4 (72x128): un cordolino lontano e' 1-3 celle. La v3 aggiunge un ramo piccolo sull'immagine a META' risoluzione
# (144x256), solo sotto la riga 96 (il cordolo sta sempre sotto l'orizzonte): conv3x3 1->8, 8->8; il ramo delle feature (v2)
# ricampionato a 1/2 si unisce (16+8) -> conv3x3 24->8 -> conv1x1 8->1 -> 288x512. ~110 M MAC (~4-5% della rete).
V0 = 96                                                                     # riga 512x288 da cui lavora la testa (= R0 * 4)


def salva_img():
    righe = json.load(open(BASE + "mappe_righe.json"))
    I = np.zeros((len(righe), 288 - V0, 512), np.uint8)
    for k, r in enumerate(righe):
        I[k] = np.load(f"{CACHE}{r['sessione']}/{r['f']}.npz")["rif"][V0:]
    np.save(BASE + "mappe_I.npy", I); return I


def rete_v3():
    import torch, torch.nn as nn
    class R(nn.Module):
        def __init__(s):
            super().__init__()
            s.f1 = nn.Conv2d(93, 32, 1); s.f2 = nn.Conv2d(32, 16, 3, padding=1)
            s.i1 = nn.Conv2d(1, 8, 3, padding=1); s.i2 = nn.Conv2d(8, 8, 3, padding=1)
            s.u1 = nn.Conv2d(24, 8, 3, padding=1); s.u2 = nn.Conv2d(8, 1, 1)
        def forward(s, f, img):
            F_ = lambda t: torch.nn.functional.leaky_relu(t, 0.1)       # 21/12: con ReLU la v3 moriva (p massima 0,498 = logit <= 0)                                             # f: (B,93,48,128) normalizzate; img: (B,1,192,512) 0..255
            a = F_(s.f2(F_(s.f1(f))))
            a = torch.nn.functional.interpolate(a, scale_factor=2, mode="bilinear", align_corners=False)
            x = torch.nn.functional.avg_pool2d(img / 255.0 - 0.5, 2)
            b = F_(s.i2(F_(s.i1(x))))
            return s.u2(F_(s.u1(torch.cat([a, b], 1))))          # logit (B,1,96,256)
    return R()


def allena_v3(epoche=14, pw=3.0, out=None, seme=0, peso_oggi=2.0):
    import torch
    torch.set_num_threads(4); os.nice(10)
    F = np.load(BASE + "mappe_X.npy", mmap_mode="r")
    Y = np.load(BASE + "mappe_Yf.npy") if os.path.exists(BASE + "mappe_Yf.npy") else lab_piena()
    I = np.load(BASE + "mappe_I.npy") if os.path.exists(BASE + "mappe_I.npy") else salva_img()
    righe = json.load(open(BASE + "mappe_righe.json"))
    w_r = np.array([peso_oggi if r["sessione"] in GIRO_OGGI else 1.0 for r in righe], np.float32)
    n = len(Y); sub = F[np.random.RandomState(1).choice(n, min(300, n), replace=False)].astype(np.float32)
    mu = torch.tensor(sub.mean((0, 2, 3))); sd = torch.tensor(sub.std((0, 2, 3)) + 1e-3)
    torch.manual_seed(seme); net = rete_v3(); opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-4)
    nb = (n + 31) // 32; sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epoche * nb)
    for e in range(epoche):
        perm = np.random.RandomState(100 * seme + e).permutation(n); tl = 0
        for i in range(0, n, 32):
            b = np.sort(perm[i:i + 32])
            f = (torch.tensor(F[b].astype(np.float32)) - mu[None, :, None, None]) / sd[None, :, None, None]
            im = torch.tensor(I[b].astype(np.float32))[:, None]; yb = torch.tensor(Y[b])
            if np.random.rand() < 0.5:
                f, im, yb = torch.flip(f, [3]), torch.flip(im, [3]), torch.flip(yb, [2])
            if np.random.rand() < 0.5:                                       # luce diversa (giorno/notte)
                im = (im * float(np.random.uniform(0.6, 1.4)) + float(np.random.uniform(-20, 20))).clamp(0, 255)
            lo = torch.nn.functional.interpolate(net(f, im), size=yb.shape[1:], mode="bilinear", align_corners=False)[:, 0]
            m = yb != 255; wb = torch.tensor(w_r[b])[:, None, None].expand_as(yb)
            l = (torch.nn.functional.binary_cross_entropy_with_logits(lo[m], (yb[m] == 1).float(), pos_weight=torch.tensor(pw), reduction="none") * wb[m]).mean()
            opt.zero_grad(); l.backward(); opt.step(); sched.step(); tl += float(l)
        print("epoca", e, round(tl / nb, 4), flush=True)
    out = out or OUT + f"testa_cordoli_v3_s{seme}.pt"
    torch.save(dict(net=net.state_dict(), mu=mu, sd=sd), out); print("allenata", out); return out


def onnx_v3(pt, out):
    """in uso + testa v3: 'classi' IDENTICA + 'cordolo_p' 1x1x288x512 (righe sopra V0 = 0)."""
    import torch, onnx
    from onnx import helper, numpy_helper, TensorProto
    d = torch.load(pt); w = {k: v.numpy() for k, v in d["net"].items()}; mu = d["mu"].numpy(); sd = d["sd"].numpy()
    W1 = w["f1.weight"]; W1n = (W1 / sd[None, :, None, None]).astype(np.float32); b1n = (w["f1.bias"] - (W1[:, :, 0, 0] * (mu / sd)[None]).sum(1)).astype(np.float32)
    m = onnx.load(IN_USO); g = m.graph; gin = g.input[0].name
    I = lambda n, a: numpy_helper.from_array(np.asarray(a), n)
    g.initializer.extend([I("t3_f1w", W1n), I("t3_f1b", b1n), I("t3_f2w", w["f2.weight"]), I("t3_f2b", w["f2.bias"]),
                          I("t3_i1w", (w["i1.weight"] / 255.0).astype(np.float32)), I("t3_i1b", (w["i1.bias"] - 0.5 * w["i1.weight"].sum((1, 2, 3))).astype(np.float32)),
                          I("t3_i2w", w["i2.weight"]), I("t3_i2b", w["i2.bias"]), I("t3_u1w", w["u1.weight"]), I("t3_u1b", w["u1.bias"]),
                          I("t3_u2w", w["u2.weight"]), I("t3_u2b", w["u2.bias"]),
                          I("t3_s0", np.array([R0], np.int64)), I("t3_s1", np.array([72], np.int64)), I("t3_ax", np.array([2], np.int64)),
                          I("t3_v0", np.array([V0], np.int64)), I("t3_v1", np.array([288], np.int64)),
                          I("t3_sz2", np.array([1, 16, 96, 256], np.int64)), I("t3_szf", np.array([1, 1, 288 - V0, 512], np.int64)),
                          I("t3_pad", np.array([0, 0, V0, 0, 0, 0, 0, 0], np.int64)), I("t3_padv", np.array(-30.0, np.float32))])
    N = helper.make_node
    g.node.extend([
        N("Slice", [FEAT, "t3_s0", "t3_s1", "t3_ax"], ["t3_fs"]),
        N("Conv", ["t3_fs", "t3_f1w", "t3_f1b"], ["t3_a1"]), N("LeakyRelu", ["t3_a1"], ["t3_a1r"], alpha=0.1),
        N("Conv", ["t3_a1r", "t3_f2w", "t3_f2b"], ["t3_a2"], pads=[1, 1, 1, 1]), N("LeakyRelu", ["t3_a2"], ["t3_a2r"], alpha=0.1),
        N("Resize", ["t3_a2r", "", "", "t3_sz2"], ["t3_au"], mode="linear"),
        N("Slice", [gin, "t3_v0", "t3_v1", "t3_ax"], ["t3_gs"]),
        N("AveragePool", ["t3_gs"], ["t3_gp"], kernel_shape=[2, 2], strides=[2, 2]),
        N("Conv", ["t3_gp", "t3_i1w", "t3_i1b"], ["t3_b1"], pads=[1, 1, 1, 1]), N("LeakyRelu", ["t3_b1"], ["t3_b1r"], alpha=0.1),
        N("Conv", ["t3_b1r", "t3_i2w", "t3_i2b"], ["t3_b2"], pads=[1, 1, 1, 1]), N("LeakyRelu", ["t3_b2"], ["t3_b2r"], alpha=0.1),
        N("Concat", ["t3_au", "t3_b2r"], ["t3_c"], axis=1),
        N("Conv", ["t3_c", "t3_u1w", "t3_u1b"], ["t3_u1"], pads=[1, 1, 1, 1]), N("LeakyRelu", ["t3_u1"], ["t3_u1r"], alpha=0.1),
        N("Conv", ["t3_u1r", "t3_u2w", "t3_u2b"], ["t3_l"]),
        N("Resize", ["t3_l", "", "", "t3_szf"], ["t3_lf"], mode="linear"),
        N("Pad", ["t3_lf", "t3_pad", "t3_padv"], ["t3_lp"]),
        N("Sigmoid", ["t3_lp"], ["cordolo_p"])])
    g.output.append(helper.make_tensor_value_info("cordolo_p", TensorProto.FLOAT, [1, 1, 288, 512]))
    onnx.save(m, out); print("ONNX", out); return out


def scegli_soglia(onnx_p, soglie=(0.3, 0.4, 0.5, 0.6, 0.7)):
    """soglia sui dati di CONTROLLO (mai esami): la piu' bassa con fantasmi <= Asmile in uso; a parita', piu' pezzi visti."""
    r = valuta(onnx_p, soglie=soglie, gruppi=("controllo",))["controllo"]
    lim = r["in_uso"]["fantasmi"]; ok = [x for x in soglie if r[f"testa_{x}"]["fantasmi"] <= lim]
    so = max(ok, key=lambda x: (r[f"testa_{x}"]["pezzi_recall"], -x)) if ok else max(soglie)
    print("soglia scelta sul controllo:", so, "(fantasmi in uso", lim, ")"); return so, r


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("passo"); ap.add_argument("--epoche", type=int, default=8); ap.add_argument("--pw", type=float, default=10.0)
    a = ap.parse_args()
    if a.passo in ("set", "tutto"):
        fai_set()
    if a.passo in ("allena", "tutto"):
        allena(a.epoche, pw_max=a.pw)
    if a.passo in ("onnx", "tutto"):
        onnx_testa()
    if a.passo in ("valuta", "tutto"):
        valuta(salva=OUT + "valuta.json")
    if a.passo in ("mappe", "conv"):
        if a.passo == "mappe" or not os.path.exists(BASE + "mappe_Y.npy"):
            feat_mappe()
    if a.passo in ("conv", "allena_conv"):
        allena_conv(a.epoche, pw=a.pw); p = onnx_conv(); valuta(p, salva=OUT + "valuta_conv.json")
