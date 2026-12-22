#!/usr/bin/env python3
"""metro_d071.py — MISURE del fronte cordolo per giudica_d071.giudica_cordolo() (D071, scaletta visione 22/12, Fase 0).
Stesso metro congelato di visione_passi12_20261222/passo1_metro.py (celle lato sx/dx x fasce di 0,5 m fra 1,5 e 6 m sul piano
della cache, bordo = 5o percentile di |x|, errore = |rete - rif| entro 1 m, preso = errore <= 30 cm, tratti = fotogrammi con
cordolo nel riferimento staccati da > 3 s per sessione, bootstrap per TRATTO 2000 volte, inventati = fotogrammi con una cella della
rete dove il riferimento non ha cella e >= 50% dei suoi pixel sono 'sicuro non cordolo').
In piu' (solo informazione): le stesse celle fra 6 e 12 m (l'etichetta nuova arriva a 12 m).

Fotogrammi d'esame CONGELATI (esame_d071.json, scritto la prima volta e poi solo letto): dal set della rete intera i gruppi
esame_parco (21/12 430-660 s) ed esame (16/12 17:00, 19/12 notte), uno ogni due in ordine di tempo per sessione (la stereo fine
costa ~27 s a fotogramma su CPU: 534 invece di 1 068).
Riferimenti:
  fine_senza_uso  = etichetta_d071.py (FoundationStereo, zmax 12 m, senza le classi di Asmile in uso fra i candidati): QUELLO CHE DECIDE
  senza_uso       = stessa ricetta con la stereo di bordo 72x128 (solo per la prova del giudice e come informazione)
Uso:
  metro_d071.py --cand <onnx> [--nome x] [--rif fine_senza_uso] [--valuta valuta_rete.json] [--seme2 <misure.json dell'altro seme>]
                [--ms] --out misure.json
  -> misure.json = il dizionario per giudica_cordolo(); con --giudica stampa anche il verdetto."""
import argparse, json, os, sys, time
import numpy as np, cv2, onnxruntime as ort
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [QUI, os.path.join(ASM, "training", "segmentation", "testa_cordoli")]
import cordoli_testa as T
import cordoli_geo as G
import giudica_d071 as J
RI = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rete_intera/")
D71 = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071/")
ESAME_J = os.path.join(QUI, "esame_d071.json")
FASCE = {"vicino": np.arange(1.5, 6.01, 0.5), "lontano": np.arange(6.0, 12.01, 0.5)}


def esame():
    if os.path.exists(ESAME_J):
        return json.load(open(ESAME_J))
    R = [json.loads(l) for l in open(RI + "set.jsonl")]
    R = [r for r in R if r["insieme"] in ("esame_parco", "esame")]
    out = []
    for s in sorted({r["sessione"] for r in R}):
        for g in ("esame_parco", "esame"):
            rr = sorted([r for r in R if r["sessione"] == s and r["insieme"] == g], key=lambda r: r["t"])
            out += [dict(sessione=s, frame=r["frame"], t=r["t"], gruppo=("parchetto" if g == "esame_parco" else s)) for r in rr[::2]]
    json.dump(out, open(ESAME_J, "w"), indent=0)
    return out


def suolo(z):
    n, d, f, cx, cy = np.asarray(z["n"], float), float(z["d"]), float(z["f"]), float(z["cx"]), float(z["cy"])
    vv, uu = np.mgrid[0:288, 0:512].astype(np.float64)
    rx, ry = (uu - cx) / f, (vv - cy) / f; den = n[0] * rx + n[1] * ry + n[2]
    t = np.where(den > 1e-4, d / np.maximum(den, 1e-4), np.nan)
    return t * rx, t


def celle(mask, X, Zf, ZB):
    NB = len(ZB) - 1
    m = mask & np.isfinite(Zf) & (Zf >= ZB[0]) & (Zf < ZB[-1]) & (np.abs(X) <= 4)
    if not m.any():
        return {}, None
    x, zz = X[m], Zf[m]; b = np.minimum(((zz - ZB[0]) / 0.5).astype(int), NB - 1); lato = (x >= 0).astype(int)
    out = {}
    for l in (0, 1):
        for k in range(NB):
            s = (lato == l) & (b == k)
            if s.sum() >= 5:
                out[(l, k)] = float(np.percentile(np.abs(x[s]), 5))
    return out, (m, lato, b)


def confronta(pm, lc, X, Zf, ZB):
    cr, _ = celle(lc == 1, X, Zf, ZB); cm, info = celle(pm, X, Zf, ZB)
    presi = 0; err = []
    for c, xr in cr.items():
        if c in cm and abs(cm[c] - xr) <= 1.0:
            e = abs(cm[c] - xr); err.append(e); presi += int(e <= 0.30)
    inv = 0
    if info is not None:
        m, lato, b = info; lv = lc[m]
        for c in cm:
            if c not in cr:
                s_ = (lato == c[0]) & (b == c[1])
                if (lv[s_] == 0).mean() >= 0.5:
                    inv = 1; break
    return len(cr), presi, err, inv


def cose_maestro(z, r):
    sys.path.insert(0, os.path.join(ASM, "training", "segmentation", "rete_intera_20261221")); import prepara_set as PS
    zz = dict(z); zz["_frame"] = r["frame"]; m = PS.maschera_cose(zz, r["sessione"])
    c = z["cose"] > 0
    return c if m is None else (c | m)


def riferimento(r, z, rif):
    if rif == "fine_senza_uso":
        p = f"{D71}lab_fine/{r['sessione']}/f{r['frame']:06d}.png"
        if not os.path.exists(p):
            return None
        lab = cv2.imread(p, 0)
        # 22/12 ~09:25, prima di ogni esame di candidate: a occhio (144304 t371, t165) la ricetta senza Asmile in uso mette 'cordolo'
        # sui piedi di una Persona e sotto un'auto. Come nel set (prepara_set.etichetta61: il cordolo mai sopra una cosa del maestro),
        # dove il maestro vede una cosa il cordolo diventa ignora.
        cose = cose_maestro(z, r)
        if cose is not None:
            lab = lab.copy(); lab[(lab == 1) & cose] = 255
        return lab
    if rif == "senza_uso":
        zs = dict(z); zs["classi"] = np.full_like(z["classi"], 255); lab, _ = G.etichetta(zs); return lab
    raise ValueError(rif)


def sess(p, th=4):
    so = ort.SessionOptions(); so.intra_op_num_threads = th
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def ms_rel(cand):
    """come stop_ms.py: 1 thread, 20 di riscaldamento + 200 giri, alternati due volte."""
    import glob
    x = np.load(sorted(glob.glob(T.CACHE + "session_20261221_100308/*.npz"))[100])["rif"].astype(np.float32)[None, None]
    t = {}
    for _ in range(2):
        for k, p in (("nuova", cand), ("in_uso", T.IN_USO)):
            so = ort.SessionOptions(); so.intra_op_num_threads = 1; so.inter_op_num_threads = 1
            s = ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])
            for _ in range(20):
                s.run(None, {"gray": x})
            for _ in range(200):
                a = time.perf_counter(); s.run(None, {"gray": x}); t.setdefault(k, []).append((time.perf_counter() - a) * 1000)
    q = {k: (float(np.percentile(v, 50)), float(np.percentile(v, 99))) for k, v in t.items()}
    return q["nuova"][0] / q["in_uso"][0], q["nuova"][1] / q["in_uso"][1], {k: [round(a, 2), round(b, 2)] for k, (a, b) in q.items()}


def righe_metro(cand, rif):
    E = esame()
    po = os.path.join(QUI, "esame_occhio.json")                              # K0bis: gruppi esclusi dopo il controllo a occhio
    if rif == J.CORD_RIF and os.path.exists(po):
        esc = set(json.load(open(po)).get("esclusi", [])); E = [r for r in E if r["gruppo"] not in esc]
    S = {"cand": sess(cand), "in_uso": sess(T.IN_USO)}
    out = []; manca = 0
    for n_, r in enumerate(E):
        z = np.load(f"{T.CACHE}{r['sessione']}/f{r['frame']:06d}.npz")
        lc = riferimento(r, z, rif)
        if lc is None:
            manca += 1; continue
        X, Zf = suolo(z)
        x = z["rif"].astype(np.float32)[None, None]
        riga = dict(sess=r["sessione"], t=r["t"], gruppo=r["gruppo"], m={})
        for k, s in S.items():
            pm = s.run(None, {"gray": x})[0].reshape(288, 512) == 46
            for fa, ZB in FASCE.items():
                nr, presi, err, inv = confronta(pm, lc, X, Zf, ZB)
                riga.setdefault("ref", {})[fa] = nr
                riga["m"].setdefault(k, {})[fa] = dict(presi=presi, err=err, inv=inv)
        out.append(riga)
        if n_ % 100 == 0:
            print(n_, "/", len(E), flush=True)
    return out, manca, len(E)


def tratti(righe, fa="vicino"):
    tr = []; ult = {}
    for x in sorted(righe, key=lambda x: (x["sess"], x["t"])):
        if x["ref"][fa] == 0:
            continue
        if x["sess"] not in ult or x["t"] - ult[x["sess"]][0] > 3:
            tr.append([]); ult[x["sess"]] = [x["t"], len(tr) - 1]
        ult[x["sess"]][0] = x["t"]; tr[ult[x["sess"]][1]].append(x)
    return tr


def misure(righe, rif, nome):
    tr = tratti(righe)
    rec = lambda k, fa="vicino", tt=tr: np.array([sum(x["m"][k][fa]["presi"] for x in t) / max(sum(x["ref"][fa] for x in t), 1) for t in tt])
    rc, ru = rec("cand"), rec("in_uso")
    rng = np.random.RandomState(0); idx = [rng.randint(0, len(tr), len(tr)) for _ in range(2000)] if len(tr) > 1 else []
    bs = [float(rc[i].mean() - ru[i].mean()) for i in idx]
    errs = {k: [[e for x in t for e in x["m"][k]["vicino"]["err"]] for t in tr] for k in ("cand", "in_uso")}
    p90 = lambda L: float(np.percentile(L, 90)) * 100 if L else None
    flat = {k: [e for t in v for e in t] for k, v in errs.items()}
    bp = []
    for i in idx[:1000]:
        a = [e for j in i for e in errs["cand"][j]]; b = [e for j in i for e in errs["in_uso"][j]]
        if a and b:
            bp.append(p90(a) - p90(b))
    q = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)] if v else None
    trl = tratti(righe, "lontano")
    info = dict(recall_6_12m=dict(cand=round(float(rec("cand", "lontano", trl).mean()), 3) if trl else None,
                                  in_uso=round(float(rec("in_uso", "lontano", trl).mean()), 3) if trl else None, n_tratti=len(trl)),
                per_gruppo={g: dict(n_tratti=len(tg), cand=round(float(rec("cand", tt=tg).mean()), 3), in_uso=round(float(rec("in_uso", tt=tg).mean()), 3))
                            for g in sorted({x["gruppo"] for x in righe}) for tg in [[t for t in tr if t[0]["gruppo"] == g]] if tg},
                errore_mediano_cm=dict(cand=round(100 * float(np.median(flat["cand"])), 1) if flat["cand"] else None,
                                       in_uso=round(100 * float(np.median(flat["in_uso"])), 1) if flat["in_uso"] else None))
    return dict(nome=nome, rif=rif, n_tratti=len(tr), n_fotogrammi=len(righe),
                recall=round(float(rc.mean()), 4) if len(rc) else None, recall_uso=round(float(ru.mean()), 4) if len(ru) else None,
                diff_recall=round(float(rc.mean() - ru.mean()), 4) if len(rc) else None, diff_ic95=q(bs),
                p90_cm=round(p90(flat["cand"]), 1) if flat["cand"] else None, p90_uso_cm=round(p90(flat["in_uso"]), 1) if flat["in_uso"] else None,
                p90_diff_ic95=q(bp), inventati=int(sum(x["m"]["cand"]["vicino"]["inv"] for x in righe)),
                inventati_uso=int(sum(x["m"]["in_uso"]["vicino"]["inv"] for x in righe)), info=info)


def protette(valuta):
    V = json.load(open(valuta)); out = {}; info = {}
    for g, v in V.items():
        if g == "controllo" or "differenze" not in v:
            continue
        out[g] = {n: dict(nuova=v["nuova"]["sicurezza"].get(n), in_uso=v["in_uso"]["sicurezza"].get(n),
                          ic95=v["differenze"]["sicurezza"].get(n)) for n in J.CORD_PROTETTE}
        info[g] = v["nuova"]["cordolo"]["iou_maestro"], v["in_uso"]["cordolo"]["iou_maestro"]
    return out, info


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--cand", required=True); ap.add_argument("--nome", default="")
    ap.add_argument("--rif", default=J.CORD_RIF); ap.add_argument("--valuta"); ap.add_argument("--seme2"); ap.add_argument("--ms", action="store_true")
    ap.add_argument("--out", required=True); ap.add_argument("--giudica", action="store_true")
    a = ap.parse_args()
    righe, manca, tot = righe_metro(a.cand, a.rif)
    m = misure(righe, a.rif, a.nome or os.path.basename(a.cand)); m["info"]["fotogrammi_senza_riferimento"] = [manca, tot]
    if a.valuta:
        m["protette"], iou = protette(a.valuta); m["info"]["iou_cordolo_maestro_vecchio_metro"] = iou
    if a.seme2:
        s2 = json.load(open(a.seme2)); m["diff_recall_seme2"] = s2.get("diff_recall"); m["protette_seme2"] = s2.get("protette")
    if a.ms:
        p50, p99, raw = ms_rel(a.cand); m["ms_rel_p50"], m["ms_rel_p99"] = round(p50, 4), round(p99, 4); m["info"]["ms_mac"] = raw
    json.dump(m, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: v for k, v in m.items() if k not in ("protette", "protette_seme2")}, ensure_ascii=False))
    if a.giudica:
        v = J.giudica_cordolo(m); json.dump(v, open(a.out.replace(".json", "_verdetto.json"), "w"), indent=1, ensure_ascii=False, default=str)
        print(v["verdetto"])
        for x in v["criteri"]:
            print(x["id"], "OK" if x["ok"] else "NO", x["valore"])


if __name__ == "__main__":
    main()
