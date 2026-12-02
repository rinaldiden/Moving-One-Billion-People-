#!/usr/bin/env python3
"""bc_freno.py — BEHAVIORAL CLONING del freno dalla segmentazione del piccolino (piano 02/12 punto 8; sterzo dopo, L3).

Domanda: da quello che VEDE il piccolino (e dalla velocita') si prevede quando DANIELE comincia a frenare? Se no, alla
percezione manca qualcosa per frenare come lui. Non comanda niente: e' un banco per la percezione e un candidato da
mettere in ombra accanto alla policy.
Dati: fotogrammi #001 del dataset corridoio (manifest: normali, esempi difficili, extra stop) con t_ms e velocita';
frenate di Daniele da training/set_manovre/manovre_001.csv (frenata/umano e frenata/stop_umano; NON limiter).
Etichetta per fotogramma: 1 = una frenata di Daniele INIZIA entro ANTICIPO_S; 0 = nessun inizio entro +-MARGINE_S; i
fotogrammi dentro una frenata in corso o a meta' strada non contano. Ingressi (14): per 3 fasce del corridoio 1,30 m
(1,5-3, 3-5, 5-8 m) la frazione di pixel di PERICOLO (cose delle macro di avoid), OSTACOLO FERMO (muri/edifici/...),
GUIDABILE (strada, marciapiede, strisce, linee) e LINEA DI STOP, dalla segmentazione del modello in uso; + v, v^2.
Split per sessione: prova = sessioni prova+val di split.json (mai viste). Modelli: regressione logistica e MLP piccolo
(torch), contro la regola "pericolo nel corridoio sotto 3 m" (>= 2% della fascia).
Uscita: agents/rapporti/bc_freno_<data>.md + training/freno/bc_freno_001.pt (MLP) + json.
Uso: ~/.asmile_depth_venv/bin/python training/freno/bc_freno.py
"""
import csv, datetime, json, math, os, sys
import numpy as np, cv2, torch

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
MOD = os.path.join(ASM, "training", "segmentation", "modello_pi"); DC = os.path.join(ASM, "training", "segmentation", "dataset_corridoio")
sys.path.insert(0, MOD); sys.path.insert(0, DC)
import train as T                      # noqa: E402
import cancello_sam3 as CS             # noqa: E402
import aggiungi_difficili as AD        # noqa: E402
from reti import RETI                  # noqa: E402

ANTICIPO_S, MARGINE_S = 1.0, 3.0
FASCE = ((1.5, 3.0), (3.0, 5.0), (5.0, 8.0))
MACRO = json.load(open(os.path.join(MOD, "macro_avoid.json")))
SFONDO = {v["id"] for v in T.CL if v["chiave"].startswith("sfondo:")}
OST_FERMO = sorted({c for c in MACRO["mappa"]["ostacolo"]} & SFONDO)
GUIDABILE = sorted({c for k in ("strada", "marciapiede_cordolo", "linee", "strisce") for c in MACRO["mappa"][k]})
STOP = sorted(MACRO["mappa"]["linea_stop"])


def fasce(f, cx, cy, x0):
    """maschere 512x288 delle 3 fasce del corridoio 1,30 m per un ritaglio che parte da x0."""
    cw, ch, y0 = CS.CROP; sc = CS.W_IN / cw; p = math.radians(CS.PITCH_DEG)
    out = [np.zeros((CS.H_IN, CS.W_IN), bool) for _ in FASCE]
    for r in range(CS.H_IN):
        ang = math.atan2(y0 + (r + 0.5) / sc - cy, f) + p
        if ang <= 1e-3:
            continue
        z = CS.H_CAM / math.tan(ang)
        for k, (a, b) in enumerate(FASCE):
            if a <= z < b:
                du = f * CS.MEZZA_M / z
                out[k][r, int(max(0, (cx - du - x0) * sc)):int(min(CS.W_IN, (cx + du - x0) * sc) + 1)] = True
    return out


def auc(y, s):
    o = np.argsort(s); y = np.asarray(y)[o]; n1 = y.sum(); n0 = len(y) - n1
    rk = np.arange(1, len(y) + 1)
    return float((rk[y == 1].sum() - n1 * (n1 + 1) / 2) / max(1, n1 * n0))


def fp_a_richiamo(y, s, rich=0.8):
    y = np.asarray(y); s = np.asarray(s); pos = np.sort(s[y == 1])[::-1]
    if not len(pos):
        return None
    th = pos[min(len(pos) - 1, int(math.ceil(rich * len(pos))) - 1)]
    return float((s[y == 0] >= th).mean())


def main():
    sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
    from stereo_common import Calib
    R = Calib.load(CS.CALIB_001).rectify(); f, cx, cy = R["focal_px"], float(R["P1"][0, 2]), float(R["P1"][1, 2])
    ses = AD.sessioni()
    fren = {}
    for r in csv.DictReader(open(AD.MANOVRE)):
        if r["tipo"] != "frenata" or r["classe"] not in ("umano", "stop_umano"):
            continue
        t_ms = int(float(r["t_ms"]))
        if r["sessione_video"] and r["sessione_video"] in ses:
            s = r["sessione_video"]
        else:
            s, _ = AD.trova(ses, t_ms, sensori=os.path.basename(r["file_sensori"]))
        if s:
            fren.setdefault(s, []).append((t_ms, float(r["durata_s"] or 1.0)))
    man = [r for r in csv.DictReader(open(AD.C.MANIFEST)) if r["unita"] == "asmile-001" and r["sessione"] in fren]
    righe = []
    for r in man:
        t = int(r["t_ms"]); ev = fren[r["sessione"]]
        if any(s0 <= t <= s0 + d * 1000 for s0, d in ev):
            continue
        if any(t < s0 <= t + ANTICIPO_S * 1000 for s0, d in ev):
            righe.append((r, 1))
        elif not any(abs(s0 - t) <= MARGINE_S * 1000 for s0, d in ev):
            righe.append((r, 0))
    run = open(CS.IN_USO).read().strip()
    net = RETI["ddrnet23slim"](T.NC); net.load_state_dict(torch.load(os.path.join(run, "migliore.pt"), map_location="cpu", weights_only=False)["modello"])
    net.eval(); torch.set_num_threads(4)
    cache_f = {}; X, Y, S = [], [], []
    for r, y in righe:
        img = cv2.imread(os.path.join(T.D, r["file"]), 0)
        if img is None:
            continue
        x0 = int(r["crop"].split(",")[0])
        if x0 not in cache_f:
            cache_f[x0] = fasce(f, cx, cy, x0)
        with torch.no_grad():
            o = net(torch.from_numpy(img.astype(np.float32))[None, None])
            pr = torch.nn.functional.interpolate(o, size=img.shape, mode="bilinear", align_corners=False).argmax(1)[0].numpy()
        v = float(r["v_ms"] or 0); feat = []
        for m in cache_f[x0]:
            n = max(1, int(m.sum())); z = pr[m]
            feat += [np.isin(z, CS.PERICOLO_IDS).sum() / n, np.isin(z, OST_FERMO).sum() / n, np.isin(z, GUIDABILE).sum() / n, np.isin(z, STOP).sum() / n]
        X.append(feat + [v, v * v]); Y.append(y); S.append(r["sessione"])
    X, Y = np.array(X, np.float32), np.array(Y, np.float32)
    sp = json.load(open(T.SPLIT)); prova = set(sp["prova"]) | set(sp["val"])
    te = np.array([s in prova for s in S]); tr = ~te
    mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
    Xn = (X - mu) / sd
    ris = {}
    # varianti (02/12): la velocita' da sola e' un confondente (si frena quando si va forte): solo v, e percezione A PARITA'
    # di velocita' (AUC dentro fasce di v, media pesata)
    def allena(Xa, epoche=600, nasc=0):
        torch.manual_seed(0)
        m = torch.nn.Linear(Xa.shape[1], 1) if nasc == 0 else torch.nn.Sequential(torch.nn.Linear(Xa.shape[1], nasc), torch.nn.ReLU(), torch.nn.Linear(nasc, 1))
        o = torch.optim.Adam(m.parameters(), lr=3e-3, weight_decay=1e-3)
        xt, yt = torch.from_numpy(Xa[tr]), torch.from_numpy(Y[tr]); pw = torch.tensor((1 - Y[tr].mean()) / max(Y[tr].mean(), 1e-3))
        for _ in range(epoche):
            o.zero_grad(); torch.nn.functional.binary_cross_entropy_with_logits(m(xt)[:, 0], yt, pos_weight=pw).backward(); o.step()
        with torch.no_grad():
            return m(torch.from_numpy(Xa[te]))[:, 0].numpy()
    ris["logistica_solo_v"] = dict(auc=round(auc(Y[te], allena(Xn[:, 12:])), 3))
    s_p = allena(Xn[:, :12])
    vt = X[te][:, 12]; bins = np.quantile(vt, [0, 0.25, 0.5, 0.75, 1.0]); aucs, pesi = [], []
    for a_, b_ in zip(bins, bins[1:]):
        m = (vt >= a_) & (vt <= b_)
        if Y[te][m].sum() >= 5 and (1 - Y[te][m]).sum() >= 5:
            aucs.append(auc(Y[te][m], s_p[m])); pesi.append(m.sum())
    ris["solo_percezione_a_parita_di_v"] = dict(auc=round(float(np.average(aucs, weights=pesi)), 3) if aucs else None,
                                                 nota="AUC dentro 4 fasce di velocita' (quartili), media pesata")
    for nome, net_bc in (("logistica", torch.nn.Linear(X.shape[1], 1)),
                         ("mlp", torch.nn.Sequential(torch.nn.Linear(X.shape[1], 32), torch.nn.ReLU(), torch.nn.Linear(32, 16), torch.nn.ReLU(), torch.nn.Linear(16, 1)))):
        torch.manual_seed(0)
        opt = torch.optim.Adam(net_bc.parameters(), lr=3e-3, weight_decay=1e-4)
        xt, yt = torch.from_numpy(Xn[tr]), torch.from_numpy(Y[tr])
        pw = torch.tensor((1 - Y[tr].mean()) / max(Y[tr].mean(), 1e-3))
        for ep in range(600):
            opt.zero_grad(); l = torch.nn.functional.binary_cross_entropy_with_logits(net_bc(xt)[:, 0], yt, pos_weight=pw); l.backward(); opt.step()
        with torch.no_grad():
            s_te = net_bc(torch.from_numpy(Xn[te]))[:, 0].numpy()
        ris[nome] = dict(auc=round(auc(Y[te], s_te), 3), falsi_allarmi_a_richiamo_80=fp_a_richiamo(Y[te], s_te))
        if nome == "mlp":
            torch.save(dict(modello=net_bc.state_dict(), mu=mu, sd=sd, ingressi="3 fasce x (pericolo, ostacolo fermo, guidabile, linea stop) + v, v^2",
                            run_percezione=run), os.path.join(HERE, "bc_freno_001.pt"))
    regola = np.maximum(X[te][:, 0], X[te][:, 4])   # pericolo nelle fasce 1,5-3 e 3-5 m
    ris["regola_pericolo_sotto_5m"] = dict(auc=round(auc(Y[te], regola), 3), falsi_allarmi_a_richiamo_80=fp_a_richiamo(Y[te], regola))
    ris["solo_velocita"] = dict(auc=round(auc(Y[te], X[te][:, 12]), 3))
    info = dict(fotogrammi=len(Y), positivi=int(Y.sum()), train=int(tr.sum()), prova=int(te.sum()), positivi_prova=int(Y[te].sum()),
                sessioni_con_frenate=len(fren), frenate=sum(len(v) for v in fren.values()), percezione=run, risultati=ris)
    oggi = datetime.date.today().strftime("%Y%m%d")
    json.dump(info, open(os.path.join(HERE, f"bc_freno_{oggi}.json"), "w"), indent=1)
    md = [f"# Behavioral cloning del freno dalla segmentazione — {oggi}", "",
          f"Fotogrammi {len(Y)} ({int(Y.sum())} prima di una frenata di Daniele entro {ANTICIPO_S} s), {len(fren)} sessioni, "
          f"{info['frenate']} frenate (umano + stop_umano). Prova = sessioni mai viste ({int(te.sum())} fotogrammi, {int(Y[te].sum())} positivi).", "",
          "| modello | AUC | falsi allarmi a richiamo 80% |", "|---|---|---|"]
    for k, v in ris.items():
        md.append(f"| {k} | {v['auc']} | {v.get('falsi_allarmi_a_richiamo_80')} |")
    md += ["", "AUC 0,5 = a caso, 1 = perfetto. 'falsi allarmi' = frazione di fotogrammi normali che superano la soglia che prende l'80% delle frenate.",
           "Non comanda niente; il modello mlp e' in training/freno/bc_freno_001.pt per l'ombra."]
    open(os.path.join(ASM, "agents", "rapporti", f"bc_freno_{oggi}.md"), "w").write("\n".join(md) + "\n")
    print(json.dumps(info, indent=1))


if __name__ == "__main__":
    main()
