#!/usr/bin/env python3
"""passo1_metro.py — Fonderia 22/12, piano aiengineer passo 1b/1c: i modelli GIA' SALVATI della notte (Asmile in uso, ri21 s0/s1,
ri21b s0/s1, P1, P2) rimisurati col METRO NUOVO del piano, sull'esame allargato (parchetto 21/12 + 16/12 17:00 + 19/12 notte).
Nessun allenamento. Metro scritto PRIMA di guardare i numeri (decisione asmile-bordo-snello 22/12):
  - vista dall'alto sul piano strada della cache (n, d del fotogramma): ogni pixel 'cordolo' (rete: classe 46; riferimento:
    etichetta cordolo = 1) portato sul piano -> (x laterale, z avanti);
  - celle = lato (sx x<0 / dx x>=0) x fasce di 0,5 m fra 1,5 e 6,0 m (9 fasce); una cella c'e' se ha >= 5 pixel con |x| <= 4 m;
    BORDO della cella = 5o percentile di |x| (il bordo piu' vicino alla bici);
  - ERRORE LATERALE = |x_rete - x_rif| sulle celle dove ci sono entrambe e distano <= 1 m; PRESO = errore <= 30 cm;
  - RECALL PER TRATTO = celle prese / celle del riferimento in quel tratto; tratti = fotogrammi con almeno una cella di
    riferimento, staccati da > 3 s, per sessione; si riporta la media sui tratti e l'intervallo al 95% della DIFFERENZA con
    Asmile in uso ricampionando i TRATTI (2000 volte), non i fotogrammi;
  - INVENTATI = fotogrammi con almeno una cella della rete dove il riferimento non ha cella e >= 50% dei suoi pixel sono 'sicuro
    non cordolo' (0) nell'etichetta.
Riferimenti: 'senza_uso' = stessa ricetta ma senza la rete in uso fra i candidati (aggiunto 22/12 dopo la prova a 40 fotogrammi,
prima dei numeri veri: l'etichetta 'net' prende i candidati anche dalla classe cordolo di Asmile in uso, quindi lo favorisce);
'net' = etichetta in uso (stereo di bordo 72x128 + maestro, set_cordoli/lab) su tutti i fotogrammi d'esame;
'full' = etichetta con FoundationStereo a 0,833 della piena risoluzione (passo1_etichetta.py) sui fotogrammi dove c'e'.
Criterio proposto dal piano (non decide qui: lo conferma Daniele): errore mediano <= 20 cm, recall per tratto >= in uso + 0,10
con IC95 sopra zero, inventati <= in uso.
Uso: passo1_metro.py   -> passo1_metro.json (qui) e copia locale"""
import json, os, sys
import numpy as np, cv2, onnxruntime as ort
cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "segmentation", "testa_cordoli"))
import cordoli_testa as T
import cordoli_geo as G
RI = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rete_intera/")
OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/visione_passi12/")
MODELLI = {"in_uso": T.IN_USO}
for k in ("ri21_s0", "ri21_s1", "ri21b_s0", "ri21b_s1", "p1_s0", "p2_s0"):
    MODELLI[k] = f"{RI}{k}/asmile_seg_ddrnet23slim_r4_512x288_61cl_{k}_int8_nhwc_rs.onnx"
ZB = np.arange(1.5, 6.01, 0.5); NB = len(ZB) - 1


def suolo(z):
    """per ogni pixel 288x512: (x, zf) sul piano n.X = d (y giu'), nan sopra l'orizzonte."""
    n, d, f, cx, cy = np.asarray(z["n"], float), float(z["d"]), float(z["f"]), float(z["cx"]), float(z["cy"])
    vv, uu = np.mgrid[0:288, 0:512].astype(np.float64)
    rx, ry = (uu - cx) / f, (vv - cy) / f; den = n[0] * rx + n[1] * ry + n[2]
    t = np.where(den > 1e-4, d / np.maximum(den, 1e-4), np.nan)
    return t * rx, t                                                        # x, z (rz = 1)


def celle(mask, X, Zf):
    """-> {(lato, fascia): (bordo |x|, pixel)}"""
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


def sess(p):
    so = ort.SessionOptions(); so.intra_op_num_threads = 4
    return ort.InferenceSession(p, so, providers=["CPUExecutionProvider"])


def main():
    R = [json.loads(l) for l in open(RI + "set.jsonl")]
    R = [r for r in R if r["insieme"] in ("esame_parco", "esame")]
    if os.environ.get("METRO_MAX"):                                         # solo per provare lo script
        R = R[::max(1, len(R) // int(os.environ["METRO_MAX"]))]
    S = {k: sess(p) for k, p in MODELLI.items() if os.path.exists(p)}
    print("modelli:", list(S), "fotogrammi:", len(R), flush=True)
    righe = []                                                              # una per (fotogramma, riferimento)
    for n_, r in enumerate(R):
        z = np.load(f"{T.CACHE}{r['sessione']}/f{r['frame']:06d}.npz")
        X, Zf = suolo(z)
        gruppo = "parchetto" if r["insieme"] == "esame_parco" else r["sessione"]
        rifs = {"net": cv2.imread(f"{T.BASE}lab/{r['sessione']}/f{r['frame']:06d}.png", 0)}
        # etichetta SENZA Asmile in uso fra i candidati (cordoli_geo usa anche la classe cordolo e il confine strada|salito della
        # rete in uso: l'etichetta 'net' favorisce in uso per costruzione). Stessa ricetta, classi della rete = ignote.
        zs = dict(z); zs["classi"] = np.full_like(z["classi"], 255); rifs["senza_uso"], _ = G.etichetta(zs)
        pf = f"{OUT}lab_full/{r['sessione']}/f{r['frame']:06d}.png"
        if os.path.exists(pf):
            rifs["full"] = cv2.imread(pf, 0)
            rifs["net_stessi"] = rifs["net"]                                   # stessa etichetta in uso, sugli stessi fotogrammi di 'full'
        preds = {k: s.run(None, {"gray": z["rif"].astype(np.float32)[None, None]})[0].reshape(288, 512) == 46 for k, s in S.items()}
        for rn, lc in rifs.items():
            if lc is None:
                continue
            cr, _ = celle(lc == 1, X, Zf)
            riga = dict(gruppo=gruppo, sess=r["sessione"], t=r["t"], rif=rn, ref=len(cr), m={})
            for k, pm in preds.items():
                cm, info = celle(pm, X, Zf)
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
                riga["m"][k] = dict(presi=presi, err=err, inv=inv)
            righe.append(riga)
        if n_ % 200 == 0:
            print(n_, "/", len(R), flush=True)
    res = {}
    for rn in ("net", "senza_uso", "full", "net_stessi"):
        rr = [x for x in righe if x["rif"] == rn]
        if not rr:
            continue
        res[rn] = {}
        for g in ("parchetto", "session_20261216_170033", "session_20261219_180454", "tutti"):
            gg = [x for x in rr if g == "tutti" or x["gruppo"] == g]
            # tratti
            tr = []; ult = {}
            for x in sorted(gg, key=lambda x: (x["sess"], x["t"])):
                if x["ref"] == 0:
                    continue
                if x["sess"] not in ult or x["t"] - ult[x["sess"]][0] > 3:
                    tr.append([]); ult[x["sess"]] = [x["t"], len(tr) - 1]
                ult[x["sess"]][0] = x["t"]; tr[ult[x["sess"]][1]].append(x)
            def per_tratto(k):
                return np.array([sum(x["m"][k]["presi"] for x in t) / max(sum(x["ref"] for x in t), 1) for t in tr])
            base = per_tratto("in_uso") if "in_uso" in S else None
            rng = np.random.RandomState(0); idx = [rng.randint(0, len(tr), len(tr)) for _ in range(2000)] if tr else []
            out = dict(n_fotogrammi=len(gg), n_tratti=len(tr), celle_rif=int(sum(x["ref"] for x in gg)), modelli={})
            for k in S:
                rt = per_tratto(k); errs = [e for x in gg for e in x["m"][k]["err"]]
                d = dict(recall_tratto=round(float(rt.mean()), 3) if len(rt) else None,
                         celle_prese=round(sum(x["m"][k]["presi"] for x in gg) / max(out["celle_rif"], 1), 3),
                         errore_mediano_cm=(round(100 * float(np.median(errs)), 1) if errs else None),
                         errore_p90_cm=(round(100 * float(np.percentile(errs, 90)), 1) if errs else None),
                         inventati=int(sum(x["m"][k]["inv"] for x in gg)))
                if base is not None and k != "in_uso" and len(tr) > 1:
                    bs = [float(rt[i].mean() - base[i].mean()) for i in idx]
                    d["diff_recall_ic95"] = [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
                    d["diff_recall"] = round(float(rt.mean() - base.mean()), 3)
                out["modelli"][k] = d
            res[rn][g] = out
            print(rn, g, json.dumps(out), flush=True)
    if os.environ.get("METRO_MAX"):
        return
    json.dump(res, open(os.path.join(QUI, "passo1_metro.json"), "w"), indent=1)
    os.makedirs(OUT, exist_ok=True); json.dump(res, open(OUT + "passo1_metro.json", "w"), indent=1)


if __name__ == "__main__":
    main()
