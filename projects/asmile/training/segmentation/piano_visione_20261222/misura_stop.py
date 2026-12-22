#!/usr/bin/env python3
"""misura_stop.py — fronte STOP della scaletta D071 (asmile-bordo-snello, 22/12). Misure per giudica_d071.giudica_stop.
Solo CPU (3 thread, nice), niente MPS, niente SAM 3. Pesi, feature e risultati in ~/.asmile_seg_models/pi/bordo_snello/d071_stop/.

Passi:
  feat      feature della testa (Concat_4 di Asmile in uso) sui fotogrammi del set stop (gruppo = 'unita/sessione'); il giro 11/12
            corretto a mano e i 700 del TRAIN vengono da testa_stop/feat.npz (gruppi 'giro_<tratto>' e 'train').
  allena    teste per GIRO: 'banco' (tutto TRANNE il giorno del banco #001 11/12 e i 506 fotogrammi corretti a mano) e una testa
            per ogni giorno #001 con GPS tenuto fuori (lodo_20261214 / 1216 / 1221: lascia-un-giorno-fuori). Stessa ricetta
            della testa gia' fatta (riallena_testa.allena: 1x1 C->16->1, 8 epoche, seme 0).
  uscite    fa girare ogni modello UNA volta sui suoi banchi e salva le probabilita' in forma rada (p > 0,5).
  valuta    filtro (filtro_stop.FiltroStop) su griglia di soglie; la soglia si SCEGLIE sui giorni tenuti fuori (lodo), mai sul banco;
            poi banco 11/12 + banco fisso una volta sola alla soglia scelta; tabella completa per informazione; giudizio.
  ms        ms Mac 1 thread p50/p99: in uso contro in uso + testa (int8 + testa fp32).
Uso: ~/.asmile_depth_venv/bin/python misura_stop.py feat|allena|uscite|valuta|ms|tutto [--senza-filtro]
"""
import json, os, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
BS = os.path.join(ASM, "agents", "ricerche", "bordo_snello"); STOPD = os.path.join(ASM, "training", "perception_pipeline", "stop")
sys.path[:0] = [BS, STOPD]
import filtro_stop as FS
import giudica_d071 as GD

OUT = os.path.expanduser(os.environ.get("D071_STOP_OUT", "~/.asmile_seg_models/pi/bordo_snello/d071_stop/"))
os.makedirs(OUT, exist_ok=True)
GIORNI_LODO = ("20261202", "20261214", "20261216", "20261219", "20261221")   # 22/12 Fase 2.2: + 02/12 e 19/12 (giri nuovi della Fase 1.2)
GIORNO_VERO = {"session_20261030_180037": "20261219"}        # cartelle con l'orologio finto di #001: giorno vero dai file


def giorno(sessione):
    return GIORNO_VERO.get(sessione, sessione.split("_")[1])
SOGLIE_A = (0.95, 0.98, 0.99, 0.995)
SOGLIE_B = (0.80, 0.85, 0.90, 0.95, 0.98, 0.99, 0.995)
P_MIN = 0.5
PREF = os.environ.get("D071_STOP_PREF", "")          # "" = testa 1x1 (ricetta di sempre); "ctx_" = testa col contesto 3x3 (Fase 3 A)
ZEBRA = (1922, "14:44:58")


def _S():
    import stop_maestro as S
    return S


# ------------------------------------------------------------------------------------------------ feature e teste
def leggi_set():
    S = _S()
    return [json.loads(l) for l in open(os.path.join(S.SET, "indice.jsonl"))]


def gruppo_set(r):
    return f"{r['unita']}/{r['sessione']}"


def feat():
    import testa_stop as TS
    S = _S(); R = leggi_set(); s = TS.sess_feat(); nin = s.get_inputs()[0].name
    rng = np.random.RandomState(0); X, Y, G = [], [], []
    for r in R:
        img = cv2.imread(os.path.join(S.SET, r["img"]), 0); lab = cv2.imread(os.path.join(S.SET, r["lab"]), 0)
        if img is None or lab is None:
            continue
        _, f = s.run(None, {nin: img.astype(np.float32)[None, None]}); f = f[0]
        y = cv2.resize(lab, (f.shape[2], f.shape[1]), interpolation=cv2.INTER_NEAREST)
        pos = np.argwhere(y == 1); neg = np.argwhere(y == 0)
        if len(neg) > 600:
            neg = neg[rng.choice(len(neg), 600, replace=False)]
        for q in (pos, neg):
            if len(q):
                X.append(f[:, q[:, 0], q[:, 1]].T.astype(np.float16)); Y.append(y[q[:, 0], q[:, 1]]); G.extend(["set:" + gruppo_set(r)] * len(q))
    np.savez(OUT + "feat_set.npz", X=np.concatenate(X), Y=np.concatenate(Y), G=np.array(G))
    print("feat set: pixel", sum(len(y) for y in Y), "fotogrammi", len(R), flush=True)


def fuori(nome):
    """funzione gruppo -> True se il gruppo ENTRA nell'allenamento della testa 'nome'."""
    if nome == "banco":
        return lambda g: not (g.startswith("giro_") or (g.startswith("set:asmile-001/") and "_" + GD.STOP_BANCO_GIORNO + "_" in g))
    gg = nome.split("_")[1]
    return lambda g: not (g.startswith("set:asmile-001/") and giorno(g.split("/", 1)[1]) == gg)


def allena():
    import riallena_testa as RT, testa_stop as TS
    z0 = np.load(TS.O + "feat.npz"); z1 = np.load(OUT + "feat_set.npz")
    X = np.concatenate([z0["X"], z1["X"]]); Y = np.concatenate([z0["Y"], z1["Y"]]); G = np.concatenate([z0["G"], z1["G"]])
    info = {}
    for nome in ("banco",) + tuple("lodo_" + d for d in GIORNI_LODO):
        tieni = fuori(nome); pt = OUT + f"testa_{nome}.pt"
        n, pos = RT.allena(X, Y, G, tieni, pt); TS.onnx_testa(pt, OUT + f"testa_{nome}.onnx")
        gr = sorted({g[4:] if g.startswith("set:") else g for g in set(G.tolist()) if tieni(g)})
        info[nome] = dict(pixel=n, positivi=pos, gruppi_allenamento=gr)
        print(nome, "pixel", n, "positivi", pos, "gruppi", len(gr), flush=True)
    json.dump(info, open(OUT + "teste.json", "w"), indent=1)


# ------------------------------------------------------------------------------------------------ banchi
def banco_1112():
    """i 506 fotogrammi del giro 11/12 (7 tratti) in ordine, con GPS del giro."""
    import stop_giro1112 as SG
    S = _S(); E = S.Esterne(S.registro_sensori_001("session_20261211_143045"))
    R = sorted([json.loads(l) for l in open(SG.OUT + "/stop.jsonl")], key=lambda r: r["t"])
    out = []
    for r in R:
        rel = r["file"].split(os.sep, 1)[1]
        out.append(dict(chiave="1112/" + rel, img=SG.OUT + "/bordo/" + rel, lab=SG.OUT + "/lab/" + rel, t=r["t"], tratto=r["tratto"],
                        seq=r["tratto"], gps=gps_a(E, r["t"])))
    return out


def gps_a(E, t):
    if not E.ok or not E.G:
        return None
    import bisect
    j = int(np.clip(bisect.bisect_left(E.gt, t), 0, len(E.G) - 1))
    js = [k for k in (j - 1, j) if 0 <= k < len(E.G)]
    k = min(js, key=lambda k: abs(E.G[k][0] - t)); g = E.G[k]
    return dict(lat=g[1], lon=g[2], hdop=g[3], eta_s=abs(g[0] - t))


def banco_fisso():
    """658 fotogrammi #001 del test fisso; i 2 precedenti (t-4, t-2 del video, img_prec) servono alla persistenza. Niente GPS."""
    import testa_stop_valuta as TV, testa_stop as TS
    sys.path[:0] = [TS.MP, os.path.join(TS.MP, "..", "copia_veloce")]
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.expanduser("~/.asmile_seg_models/pi/dati_round4"))
    os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(TS.MP, "split_round3.json"))
    import train as T, metriche
    D = os.environ["ASMILE_SEG_DATI"]; sp = json.load(open(os.environ["ASMILE_SEG_SPLIT"])); _, rr = T.carica_indice(0.05)
    te = [r for r in rr if r["sessione"] in sp["prova"] and r["unita"] == "asmile-001"]
    out = []
    for r in te:
        base = os.path.join(D, "img_prec", r["file"].split(os.sep, 1)[1][:-4])
        prec = [base + f"_p{p}.png" for p in (4, 2) if os.path.exists(base + f"_p{p}.png")]
        out.append(dict(chiave="fisso/" + r["file"], img=os.path.join(D, r["file"]), r=r, D=D, prec=prec))
    return out, metriche


def banco_lodo():
    """negativi e positivi del set stop dei giorni #001 con GPS (14, 16, 21/12), in ordine per sessione, col GPS."""
    S = _S(); R = [r for r in leggi_set() if r["unita"] == "asmile-001" and giorno(r["sessione"]) in GIORNI_LODO]
    E = {}; out = []
    for r in sorted(R, key=lambda r: (r["sessione"], r["t"])):
        if r["sessione"] not in E:
            E[r["sessione"]] = S.Esterne(S.registro_sensori_001(r["sessione"]))
        out.append(dict(chiave="set/" + r["img"], img=os.path.join(S.SET, r["img"]), lab=os.path.join(S.SET, r["lab"]), t=r["t"],
                        seq=r["sessione"], giorno=giorno(r["sessione"]), tipo=r["tipo"],
                        evento=f"{r['sessione']}/{r['provenienza'].get('t0')}", gps=gps_a(E[r["sessione"]], r["t"])))
    return out


# ------------------------------------------------------------------------------------------------ uscite rade
def sess(p, th=3):
    import onnxruntime as ort
    so = ort.SessionOptions(); so.intra_op_num_threads = th; so.inter_op_num_threads = 1
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def uscita(s, img):
    o = s.run(None, {"gray": img.astype(np.float32)[None, None]})
    c = o[0].reshape(288, 512); st = np.isin(c, (33, 11))
    rada = None
    if len(o) > 1:
        p = o[1][0, 0]; i = np.flatnonzero(p > P_MIN); rada = (i.astype(np.int32), p.ravel()[i].astype(np.float16))
    return dict(st=np.flatnonzero(st).astype(np.int32), cart=np.flatnonzero(c == 11).astype(np.int32), p=rada)


def uscite():
    import testa_stop as TS
    B1 = banco_1112(); BF, _ = banco_fisso(); BL = banco_lodo()
    mod = {"in_uso": TS.IN_USO, "banco": OUT + f"{PREF}testa_banco.onnx"}
    mod.update({"lodo_" + d: OUT + f"{PREF}testa_lodo_{d}.onnx" for d in GIORNI_LODO})
    if PREF and os.path.exists(OUT + "uscite_in_uso.npy"):
        mod.pop("in_uso")
    for nome, p in mod.items():
        s = sess(p); U = {}
        righe = (B1 + BF if nome in ("in_uso", "banco") else []) + ([x for x in BL if nome == "in_uso" or x["giorno"] == nome[5:]])
        for x in righe:
            U[x["chiave"]] = uscita(s, cv2.imread(x["img"], 0))
            for q in x.get("prec", []):
                U[x["chiave"] + "|" + q] = uscita(s, cv2.imread(q, 0))
        np.save(OUT + (f"uscite_{nome}.npy" if nome == "in_uso" else f"uscite_{PREF}{nome}.npy"), U, allow_pickle=True); print("uscite", nome, len(U), flush=True)


# ------------------------------------------------------------------------------------------------ valutazione col filtro
def maschera(u, filtro, gps, gr=None):
    st = np.zeros(288 * 512, bool); st[u["st"]] = True; classi = np.zeros(288 * 512, np.uint8); classi[u["st"]] = 33; classi[u["cart"]] = 11
    classi = classi.reshape(288, 512)
    if u["p"] is not None:
        idx, val = u["p"]
        def sp(so):
            m = np.zeros(288 * 512, bool); m[idx[val.astype(np.float32) > so]] = True; return m.reshape(288, 512)
    else:
        sp = None
    if filtro is None:
        m = st.reshape(288, 512)
        if sp is not None:
            m = m | sp(FS.SOGLIA_ALTA)
        return m, 0.0
    t0 = time.perf_counter(); m, _ = filtro.passo(classi, sp, gr, gps=gps); return m, time.perf_counter() - t0


def conf_filtro(cfg):
    if cfg is None:
        return None
    return FS.FiltroStop(mappa=MAPPA, soglia_alta=cfg["sa"], soglia_bassa=cfg["sb"], persistenza=cfg["pers"], usa_mappa=cfg["mappa"])


MAPPA = None
GR0 = np.zeros((288, 512), np.uint8)


def valuta_banco(U, B1, cfg):
    import stop_giro1112 as SG
    f = conf_filtro(cfg); fr = []; us = []; prev = None
    for x in B1:
        if f is not None and (prev is None or x["seq"] != prev["seq"] or x["t"] - prev["t"] > 0.6):
            f.azzera()
        prev = x
        m, dt = maschera(U[x["chiave"]], f, x["gps"], GR0); us.append(dt)
        lab = cv2.imread(x["lab"], 0); g = np.isin(lab, (33, 11)); v = lab != 255
        fr.append((x["t"], int(g.sum()), int((g & m).sum()), int((m & ~g & v & FS.COR).sum()), int((m & FS.COR).sum())))
    presi = []
    for ora, t, k, cosa in SG.CASI:
        w = [q for q in fr if t - 3 <= q[0] <= t + 1]
        if ora == ZEBRA[1]:
            zeb = sum(1 for q in w if q[4] >= 150) >= 2; continue
        ww = [q for q in w if q[1] >= 30]; n = sum(1 for q in ww if q[2] >= 0.3 * q[1]); presi.append((ora, n, len(ww), n >= 2))
    return dict(presi=sum(p[3] for p in presi), casi=presi, zebratura_presa=zeb, falsi_banco=sum(1 for q in fr if q[3] >= 150)), us


def valuta_fisso(U, BF, metriche, cfg):
    f = conf_filtro(cfg); n = 0; us = []
    for x in BF:
        if f is not None:
            f.azzera()
            for q in x["prec"]:
                maschera(U[x["chiave"] + "|" + q], f, None, GR0)
        m, dt = maschera(U[x["chiave"]], f, None, GR0); us.append(dt)
        lab = metriche.leggi_lab(x["D"], x["r"]); g = np.isin(lab, (33, 11)); v = lab != 255
        n += int((m & ~g & v & FS.COR).sum()) >= 150
    return n, us


def valuta_lodo(Us, BL, cfg):
    """Us: giorno -> uscite (in uso: lo stesso dizionario per tutti i giorni)."""
    f = conf_filtro(cfg); falsi = 0; nneg = 0; ev = {}; prev = None; us = []
    for x in BL:
        if f is not None and (prev is None or x["seq"] != prev["seq"] or x["t"] - prev["t"] > 0.6):
            f.azzera()
        prev = x
        m, dt = maschera(Us[x["giorno"]][x["chiave"]], f, x["gps"], GR0); us.append(dt)
        lab = cv2.imread(x["lab"], 0)
        if x["tipo"] == "positivo":
            g = lab == 1; ev[x["evento"]] = ev.get(x["evento"], False) or (g.sum() >= 30 and (g & m).sum() >= 0.3 * g.sum())
        else:
            nneg += 1; falsi += int((m & FS.COR & (lab != 1)).sum()) >= 150
    return dict(falsi=falsi, negativi=nneg, eventi_presi=int(sum(ev.values())), eventi=len(ev)), us


def ms():
    import testa_stop as TS
    x = np.random.RandomState(0).rand(1, 1, 288, 512).astype(np.float32) * 255
    S = {"in_uso": sess(TS.IN_USO, 1), "testa": sess(OUT + f"{PREF}testa_banco.onnx", 1)}; T = {k: [] for k in S}
    for b in range(10):
        for k, s in S.items():
            for _ in range(30):
                t = time.perf_counter(); s.run(None, {"gray": x}); T[k].append((time.perf_counter() - t) * 1000)
    r = {k: dict(p50=float(np.percentile(v[60:], 50)), p99=float(np.percentile(v[60:], 99))) for k, v in T.items()}
    r["rel_p50"] = r["testa"]["p50"] / r["in_uso"]["p50"]; r["rel_p99"] = r["testa"]["p99"] / r["in_uso"]["p99"]
    json.dump(r, open(OUT + f"{PREF}ms.json", "w"), indent=1); print("ms", r, flush=True)
    return r


def valuta(senza_filtro=False):
    global MAPPA
    MAPPA = FS.Mappa()
    B1 = banco_1112(); BF, metriche = banco_fisso(); BL = banco_lodo()
    Uin = np.load(OUT + "uscite_in_uso.npy", allow_pickle=True).item(); Ub = np.load(OUT + f"uscite_{PREF}banco.npy", allow_pickle=True).item()
    Ul = {d: np.load(OUT + f"uscite_{PREF}lodo_{d}.npy", allow_pickle=True).item() for d in GIORNI_LODO}
    teste = json.load(open(OUT + f"{PREF}teste.json")); M = json.load(open(OUT + f"{PREF}ms.json")) if os.path.exists(OUT + f"{PREF}ms.json") else ms()
    ris = dict(quando=time.strftime("%Y-%m-%d %H:%M"), regola_soglia="scelta sui giorni #001 tenuti fuori (lodo 14, 16, 21/12): massimo "
               "eventi presi con falsi <= in uso; a parita' meno falsi; poi banco 11/12 e banco fisso UNA volta")
    # in uso (com'e' a bordo, senza filtro)
    b, _ = valuta_banco(Uin, B1, None); fz, _ = valuta_fisso(Uin, BF, metriche, None)
    l, _ = valuta_lodo({d: Uin for d in GIORNI_LODO}, BL, None)
    ris["in_uso"] = dict(banco=b, falsi_fisso=fz, lodo=l); print("in uso", b["presi"], b["zebratura_presa"], fz, l, flush=True)
    # griglia: senza filtro (soglia unica) e col filtro (mappa+persistenza)
    cfgs = [dict(nome=f"testa {sa}", sa=sa, sb=sa, pers=False, mappa=False, solo_soglia=True) for sa in SOGLIE_A + (0.90,)]
    if not senza_filtro:
        cfgs += [dict(nome=f"filtro sa{sa} sb{sb} pers{int(p)}", sa=sa, sb=sb, pers=p, mappa=True) for sa in SOGLIE_A for sb in SOGLIE_B
                 if sb <= sa for p in (True, False)]
        cfgs += [dict(nome=f"persistenza sola {sa}", sa=sa, sb=sa, pers=True, mappa=False) for sa in SOGLIE_A + (0.90,)]
    tab = []
    for c in cfgs:
        l, usl = valuta_lodo(Ul, BL, c)
        tab.append(dict(cfg=c, lodo=l)); print("lodo", c["nome"], l, flush=True)
    ok = [t for t in tab if t["lodo"]["falsi"] <= ris["in_uso"]["lodo"]["falsi"]]
    scelta = max(ok, key=lambda t: (t["lodo"]["eventi_presi"], -t["lodo"]["falsi"])) if ok else None
    # banco e fisso: TUTTA la tabella si scrive (informazione), il giudizio solo sulla scelta
    for t in tab:
        b, usb = valuta_banco(Ub, B1, t["cfg"]); fz, usf = valuta_fisso(Ub, BF, metriche, t["cfg"])
        t.update(banco=b, falsi_fisso=fz, filtro_us_p50=float(np.percentile(usb + usf, 50) * 1e6), filtro_us_p99=float(np.percentile(usb + usf, 99) * 1e6))
        print("banco", t["cfg"]["nome"], b["presi"], b["zebratura_presa"], fz, flush=True)
    ris["tabella"] = tab; ris["scelta"] = scelta["cfg"] if scelta else None
    if scelta:
        c = scelta["cfg"]
        m = dict(nome=f"testa {PREF or '1x1 '}per giro + " + c["nome"], split="giro", sessioni_allenamento=teste["banco"]["gruppi_allenamento"],
                 soglia_scelta_su="set_lodo", presi=scelta["banco"]["presi"], zebratura_presa=scelta["banco"]["zebratura_presa"],
                 falsi_fisso=scelta["falsi_fisso"], usa_gps=bool(c.get("mappa")), falsi_gps=scelta["lodo"]["falsi"],
                 falsi_gps_in_uso=ris["in_uso"]["lodo"]["falsi"], ms_rel_p50=M["rel_p50"], ms_rel_p99=M["rel_p99"],
                 filtro_us_p99=scelta["filtro_us_p99"])
        ris["giudizio"] = GD.giudica_stop(m)
    else:
        ris["giudizio"] = dict(passa=False, verdetto="NON passa: nessuna soglia tiene i falsi dei giorni tenuti fuori <= in uso")
    ris["in_uso_giudizio"] = GD.giudica_stop(dict(nome="Asmile in uso", split="giro", sessioni_allenamento=[], soglia_scelta_su="prima",
                                                  presi=ris["in_uso"]["banco"]["presi"], zebratura_presa=ris["in_uso"]["banco"]["zebratura_presa"],
                                                  falsi_fisso=ris["in_uso"]["falsi_fisso"], usa_gps=False, ms_rel_p50=1.0, ms_rel_p99=1.0))
    nome = os.environ.get("D071_STOP_NOME", "valuta")
    json.dump(ris, open(OUT + f"{nome}.json", "w"), indent=1, default=str)
    print("SCELTA", ris["scelta"]); print("VERDETTO", ris["giudizio"]["verdetto"]); print("IN USO", ris["in_uso_giudizio"]["verdetto"])
    return ris


if __name__ == "__main__":
    os.nice(5)
    c = sys.argv[1]
    if c in ("feat", "tutto"):
        feat()
    if c in ("allena", "tutto"):
        allena()
    if c in ("uscite", "tutto"):
        uscite()
    if c in ("ms", "tutto"):
        ms()
    if c in ("valuta", "tutto"):
        valuta("--senza-filtro" in sys.argv)
