#!/usr/bin/env python3
"""riallena_testa.py — RIALLENAMENTO AUTOMATICO della testa stop (D021: Asmile in uso CONGELATO, 61 classi identiche, piccola
testa separata solo per lo stop) quando il set stop del maestro cresce. Daniele 14/12: «tu maestro devi fare tutto da solo».

Quando: ogni volta che nel set (set_stop/indice.jsonl, scritto da stop_maestro.py) ci sono >= SOGLIA_EVENTI eventi stop POSITIVI
nuovi (sessione+evento mai usati in un allenamento) oppure >= SOGLIA_NEG fotogrammi negativi nuovi. Lo chiama maestro_logger.py
dopo il modulo stop; da solo: `riallena_testa.py [--forza]`. Un lavoro pesante alla volta: prende il lucchetto del maestro
(coda_maestro/.lock, lo stesso di SAM 3) e gira con 3 thread e nice.

Dati: (1) i 506 fotogrammi del giro 11/12 corretti a mano (gruppi giro_<tratto>); (2) 700 fotogrammi del TRAIN del dataset (cordoli,
tombini, frecce, zebrature, scritte = 0; stop = 1); (3) il SET del maestro: positivi (1 = stop) e negativi difficili (0) con la
provenienza, gruppo = set_<unita>_<sessione>.
Split per TRATTO / blocco di 60 s, mai per fotogramma (piega_riga): piega 1 allena sui tratti B,D,F + blocchi pari, misura su
A,C,E,G + blocchi dispari; piega 2 il contrario. Le righe del set che cadono nei tratti del giro 11/12 seguono il loro tratto (niente
fuga dal set verso il giro tenuto fuori).

CANCELLO (deciso prima, D021 + Daniele 14/12): la candidata entra come candidata SOLO SE, alla stessa soglia,
  a) prende PIU' stop di Asmile in uso sui tratti tenuti fuori (10 stop veri 11/12 + eventi positivi delle sessioni tenute fuori), e
  b) NON aumenta i falsi stop davanti: fotogrammi con >= 150 px di stop falso nel corridoio sul BANCO FISSO (658) <= in uso, e
     sui fotogrammi NEGATIVI delle sessioni tenute fuori <= in uso.
Si provano le soglie 0,90 / 0,95 / 0,98 / 0,99 / 0,995: vince la piu' bassa che rispetta (b) e poi deve valere (a).
La candidata NON va mai sul Pi da sola: si scrive in testa_stop/candidate/<data>/ con il rapporto e una riga IN PROVA in
training/virtuale/V1_2_CANDIDATI.md; entra in una versione solo col rigioco e la firma di Daniele.
"""
import fcntl, hashlib, json, os, sys, time
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import stop_maestro as S
BS = os.path.join(S.ASM, "agents", "ricerche", "bordo_snello"); sys.path.insert(0, BS)
SOGLIA_EVENTI = int(os.environ.get("STOP_SOGLIA_EVENTI", "15"))
SOGLIA_NEG = int(os.environ.get("STOP_SOGLIA_NEG", "300"))
SOGLIE = (0.90, 0.95, 0.98, 0.99, 0.995)
STATO = os.path.join(S.SET, "riallena_stato.json")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/testa_stop/candidate/")
LOCK = os.path.join(S.ASM, "training", "perception_pipeline", "coda_maestro", ".lock")


GIRO_MANO = ("asmile-001", "session_20261211_143045")                           # il giro dei 506 fotogrammi corretti a mano


def piega_riga(unita, sess, t):
    """piega di una riga del set: 0 = la allena la piega 1 (che misura sulla 1), 1 = il contrario. Le righe del giro 11/12 seguono i
    TRATTI corretti a mano (B,D,F -> 0; A,C,E,G -> 1), cosi' il giro tenuto fuori non entra mai nell'allenamento della sua piega;
    le altre per blocchi di 60 s della sessione (mai per fotogramma)."""
    if (unita, sess) == GIRO_MANO:
        import stop_giro1112 as SG
        for k, (a, b) in SG.TRATTI.items():
            if a - 12 <= t <= b + 2:                                              # anche il senno di poi (fino a 10 s prima)
                return 0 if k in "BDF" else 1
    return int(hashlib.md5(f"{unita}/{sess}/{int(t) // 60}".encode()).hexdigest(), 16) % 2


def leggi_set():
    p = os.path.join(S.SET, "indice.jsonl")
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


def nuovi(R, stato):
    usati = set(stato.get("usati", []))
    ev = {f"{r['unita']}/{r['sessione']}/{r['provenienza'].get('t0')}" for r in R if r["tipo"] == "positivo"}
    neg = {f"{r['unita']}/{r['sessione']}/{r['t']}" for r in R if r["tipo"] == "negativo"}
    return ev - usati, neg - usati, ev | neg


def feat_set(R, k=600):
    """feature (Concat_4 di Asmile in uso, come testa_stop) sui pixel del set: 1 = tutti, 0 = fino a k campionati."""
    import testa_stop as TS
    s = TS.sess_feat(); nin = s.get_inputs()[0].name; X, Y, G = [], [], []
    rng = np.random.RandomState(0)
    for r in R:
        img = cv2.imread(os.path.join(S.SET, r["img"]), 0); lab = cv2.imread(os.path.join(S.SET, r["lab"]), 0)
        if img is None or lab is None:
            continue
        _, f = s.run(None, {nin: img.astype(np.float32)[None, None]}); f = f[0]
        y = cv2.resize(lab, (f.shape[2], f.shape[1]), interpolation=cv2.INTER_NEAREST)
        pos = np.argwhere(y == 1); neg = np.argwhere(y == 0)
        if len(neg) > k:
            neg = neg[rng.choice(len(neg), k, replace=False)]
        g = f"set{piega_riga(r['unita'], r['sessione'], r['t'])}_{r['unita']}_{r['sessione']}"
        for q in (pos, neg):
            if len(q):
                X.append(f[:, q[:, 0], q[:, 1]].T.astype(np.float16)); Y.append(y[q[:, 0], q[:, 1]]); G.extend([g] * len(q))
    if not X:
        return None
    return np.concatenate(X), np.concatenate(Y), np.array(G)


def allena(X, Y, G, tieni, out, epoche=8):
    import torch
    torch.set_num_threads(3)
    m = np.array([tieni(g) for g in G]); Xt, Yt = torch.tensor(X[m].astype(np.float32)), torch.tensor(Y[m].astype(np.float32))
    mu, sd = Xt.mean(0), Xt.std(0) + 1e-3
    torch.manual_seed(0)
    net = torch.nn.Sequential(torch.nn.Linear(Xt.shape[1], 16), torch.nn.ReLU(), torch.nn.Linear(16, 1))
    opt = torch.optim.Adam(net.parameters(), 3e-3, weight_decay=1e-4)
    pw = torch.tensor(min(10.0, float((Yt == 0).sum() / max((Yt == 1).sum(), 1))))
    for e in range(epoche):
        perm = torch.randperm(len(Yt))
        for i in range(0, len(Yt), 8192):
            b = perm[i:i + 8192]
            l = torch.nn.functional.binary_cross_entropy_with_logits(net((Xt[b] - mu) / sd)[:, 0], Yt[b], pos_weight=pw)
            opt.zero_grad(); l.backward(); opt.step()
    torch.save(dict(net=net.state_dict(), mu=mu, sd=sd, C=Xt.shape[1]), out)
    return int(m.sum()), int(Yt.sum())


def stop_px(o, soglia, testa=True):
    c = o[0].reshape(288, 512); st = np.isin(c, (33, 11))
    if testa and len(o) > 1:
        st = st | (o[1][0, 0] > soglia)
    return st


def misura_set(onnx_p, R, soglia, testa=True):
    """sulle sessioni TENUTE FUORI: eventi positivi presi (>= 1 fotogramma con >= 30% dei pixel 1 visti) e fotogrammi negativi
    con >= 150 px di stop nel corridoio."""
    s = S.ort_sess(onnx_p, 3); ev = {}; fneg = 0; nneg = 0
    for r in R:
        img = cv2.imread(os.path.join(S.SET, r["img"]), 0); lab = cv2.imread(os.path.join(S.SET, r["lab"]), 0)
        st = stop_px(s.run(None, {"gray": img.astype(np.float32)[None, None]}), soglia, testa)
        if r["tipo"] == "positivo":
            k = f"{r['unita']}/{r['sessione']}/{r['provenienza'].get('t0')}"; g = lab == 1
            ev[k] = ev.get(k, False) or (g.sum() >= 30 and (st & g).sum() >= 0.3 * g.sum())
        else:
            nneg += 1; fneg += int((st & S.COR & (lab != 1)).sum()) >= 150
    return sum(ev.values()), len(ev), fneg, nneg


def main(forza=False):
    R = leggi_set(); stato = json.load(open(STATO)) if os.path.exists(STATO) else {}
    ev_n, neg_n, tutti = nuovi(R, stato)
    print("set:", len(R), "fotogrammi; eventi positivi nuovi", len(ev_n), "negativi nuovi", len(neg_n), flush=True)
    if not forza and len(ev_n) < SOGLIA_EVENTI and len(neg_n) < SOGLIA_NEG:
        print("niente riallenamento: soglie", SOGLIA_EVENTI, "eventi /", SOGLIA_NEG, "negativi"); return None
    lk = open(LOCK, "w")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("il maestro sta lavorando (lucchetto): riprovo al prossimo giro"); return None
    import testa_stop as TS, testa_stop_valuta as TV
    data = time.strftime("%Y%m%d_%H%M"); D = os.path.join(OUT, data); os.makedirs(D, exist_ok=True)
    # 1) feature: giro 11/12 + train (gia' in feat.npz di testa_stop) + set del maestro
    z = np.load(TS.O + "feat.npz"); X0, Y0, G0 = z["X"], z["Y"], z["G"]
    fs = feat_set(R)
    X, Y, G = (np.concatenate([X0, fs[0]]), np.concatenate([Y0, fs[1]]), np.concatenate([G0, fs[2]])) if fs else (X0, Y0, G0)
    sess_set = sorted({g[5:] for g in set(G) if g.startswith("set")})
    def piega(g):          # 0 / 1 per i gruppi del giro e del set; train sempre dentro
        if g == "train":
            return None
        if g.startswith("giro_"):
            return 0 if g[-1] in "BDF" else 1
        return int(g[3])
    # 2) tre teste: p1 (allena piega 0), p2 (allena piega 1), tutti
    pt = {}
    for nome, tieni in (("p1", lambda g: piega(g) in (None, 0)), ("p2", lambda g: piega(g) in (None, 1)), ("tutti", lambda g: True)):
        pt[nome] = os.path.join(D, f"testa_{nome}.pt"); n, pos = allena(X, Y, G, tieni, pt[nome])
        TS.onnx_testa(pt[nome], os.path.join(D, f"testa_{nome}.onnx")); print(nome, "pixel", n, "positivi", pos, flush=True)
    # 3) misure, per soglia: giro 11/12 fuori (stop veri), set fuori (eventi e negativi), banco fisso (con la testa 'tutti')
    R1 = [r for r in R if piega_riga(r["unita"], r["sessione"], r["t"]) == 1]; R0 = [r for r in R if piega_riga(r["unita"], r["sessione"], r["t"]) == 0]
    ris = dict(data=data, set_fotogrammi=len(R), eventi_nuovi=len(ev_n), negativi_nuovi=len(neg_n), sessioni_set=sess_set, soglie={})
    TV.SOGLIA = 0.5
    ref_g = TV.giro(TS.IN_USO, "ACEG")[0] + TV.giro(TS.IN_USO, "BDF")[0]
    ref_set = [misura_set(TS.IN_USO, R1, 1.0, False), misura_set(TS.IN_USO, R0, 1.0, False)]
    ref_f, _ = TV.fisso(TS.IN_USO)
    ris["in_uso"] = dict(giro_presi=sum(x[3] for x in ref_g if x[0] != "14:44:58"), set_presi=sum(x[0] for x in ref_set),
                         set_eventi=sum(x[1] for x in ref_set), set_neg_falsi=sum(x[2] for x in ref_set), set_neg=sum(x[3] for x in ref_set),
                         fisso_falsi_corridoio=ref_f["fotogrammi_stop_falso_corridoio"])
    print("in uso", ris["in_uso"], flush=True)
    scelta = None
    for so in SOGLIE:
        TV.SOGLIA = so
        g = TV.giro(os.path.join(D, "testa_p1.onnx"), "ACEG")[0] + TV.giro(os.path.join(D, "testa_p2.onnx"), "BDF")[0]
        st = [misura_set(os.path.join(D, "testa_p1.onnx"), R1, so), misura_set(os.path.join(D, "testa_p2.onnx"), R0, so)]
        f, _ = TV.fisso(os.path.join(D, "testa_tutti.onnx"))
        m = dict(giro_presi=sum(x[3] for x in g if x[0] != "14:44:58"), zebratura_presa=any(x[3] for x in g if x[0] == "14:44:58"),
                 set_presi=sum(x[0] for x in st), set_neg_falsi=sum(x[2] for x in st), fisso_falsi_corridoio=f["fotogrammi_stop_falso_corridoio"],
                 fisso_iou=f["iou"])
        b_ok = m["fisso_falsi_corridoio"] <= ris["in_uso"]["fisso_falsi_corridoio"] and m["set_neg_falsi"] <= ris["in_uso"]["set_neg_falsi"] \
            and not m["zebratura_presa"]
        a_ok = m["giro_presi"] + m["set_presi"] > ris["in_uso"]["giro_presi"] + ris["in_uso"]["set_presi"]
        m.update(falsi_non_aumentano=b_ok, prende_di_piu=a_ok); ris["soglie"][str(so)] = m; print(so, m, flush=True)
        if b_ok and scelta is None:
            scelta = (so, a_ok)
    passa = bool(scelta and scelta[1])
    # D071 (22/12): questo cancello misura il banco 11/12 per TRATTO (la piega allena su B,D,F e misura A,C,E,G dello stesso giro):
    # e' ottimista (6/10 per tratto = 3/10 per giro). Da qui NON scrive piu' candidate: una testa e' candidata solo se passa
    # giudica_d071.giudica_stop con le misure per giro di training/segmentation/piano_visione_20261222/misura_stop.py.
    if passa:
        ris["nota_d071"] = "passava il vecchio cancello per tratto: rimisurare con misura_stop.py + giudica_stop prima di proporla"
    passa = False
    ris["verdetto"] = ("CANDIDATA (soglia %s): prende piu' stop senza piu' falsi davanti — NON va sul Pi da sola, si propone per la "
                       "versione successiva" % scelta[0]) if passa else "NON PASSA il cancello: resta Asmile in uso"
    json.dump(ris, open(os.path.join(D, "rapporto.json"), "w"), indent=1, default=float)
    stato["usati"] = sorted(set(stato.get("usati", [])) | tutti); stato["ultimo"] = dict(data=data, verdetto=ris["verdetto"], dir=D)
    stato.setdefault("storia", []).append(stato["ultimo"]); json.dump(stato, open(STATO, "w"), indent=1)
    if passa:
        cand = os.path.join(S.ASM, "training", "virtuale", "V1_2_CANDIDATI.md"); testo = open(cand).read()
        if "## Candidate automatiche della testa stop" not in testo:
            testo = testo.rstrip("\n") + ("\n\n## Candidate automatiche della testa stop (riallena_testa.py, D021)\n\n"
                                         "| data | verdetto e numeri | stato | manca | file |\n|---|---|---|---|---|\n")
        rel = D.replace(os.path.expanduser("~"), "~")
        testo += (f"| {data} | {ris['verdetto']}; giro fuori {ris['soglie'][str(scelta[0])]['giro_presi']} vs {ris['in_uso']['giro_presi']} in uso, "
                  f"fisso falsi davanti {ris['soglie'][str(scelta[0])]['fisso_falsi_corridoio']} vs {ris['in_uso']['fisso_falsi_corridoio']}; "
                  f"{rel}/rapporto.json | IN PROVA | rigioco + firma di Daniele | training/perception_pipeline/stop/riallena_testa.py |\n")
        open(cand, "w").write(testo)
    print(ris["verdetto"]); lk.close()
    return ris


if __name__ == "__main__":
    main("--forza" in sys.argv)
