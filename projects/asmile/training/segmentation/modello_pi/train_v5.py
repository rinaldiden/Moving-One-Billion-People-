#!/usr/bin/env python3
"""train_v5.py — allena le due teste v5 (corridoio lungo + frenata vera) sulla base CONGELATA (round4 c1), dalla cache delle
feature di teste_v5.py feature: la segmentazione non cambia, e ogni epoca costa secondi (niente passata della base).

Divisione per SESSIONE (split_v5.json): train / val (scelta dell'epoca e della soglia freno) / prova (mai toccata qui).
Perdite: SmoothL1 su x(z) dove c'e' il percorso vero, SmoothL1 sulle posizioni a 1/2/3/5 s, SmoothL1 su decelerazione di picco
e media (solo fotogrammi freno_ok: niente frenate di prova ne' limiter), BCE pesata su 'frenata di Daniele entro 2 s'.
Si tengono DUE migliori sulla validazione: corridoio.pt (errore laterale 5+10 m + posizione 2+3 s) e freno.pt (frenate prese
meno falsi allarmi). La soglia freno (dai quantili delle probabilita') e' quella che sulla validazione prende piu' frenate con <= 1 falso
allarme al minuto.
Varianti: 'i' = immagine + velocita' ruota; 'ik' = anche la curvatura del corridoio di bordo (sterzo + giroscopio).
Il corridoio esce come correzione della previsione semplice di bordo (prior); aumento: meta' dei lotti con l'immagine
SPECCHIATA (x, posizione laterale e curvatura col segno cambiato), il freno resta uguale.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python train_v5.py [--variante i|ik] [--epoche 40] [--batch 64]
"""
import argparse, json, os, random, sys, time
import numpy as np
import torch
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import teste_v5 as T5  # noqa: E402

RUNS = os.path.expanduser("~/.asmile_seg_models/pi/runs")


def carica(specchio=False):
    righe = [json.loads(l) for l in open(T5.ETICHETTE)]
    idx = json.load(open(T5.FEAT_IDX))
    assert idx["file"] == [r["file"] for r in righe], "cache feature non allineata alle etichette: rifai teste_v5.py feature"
    if specchio:
        return righe, np.load(T5.FEAT, mmap_mode="r"), np.load(T5.FEAT_FLIP, mmap_mode="r")
    return righe, np.load(T5.FEAT, mmap_mode="r")


def extra(righe, ii, variante, segno=1.0):
    v = np.array([[righe[i]["v"] / 5.0] for i in ii], np.float32)
    if variante == "ik":
        v = np.concatenate([v, np.array([[segno * righe[i]["k"] * 10.0] for i in ii], np.float32)], 1)
    return v


def prior(righe, ii, variante, segno=1.0):
    """previsione semplice senza rete (si fa anche a bordo): posizione dritta a velocita' costante; x(z) = 0 ('i') o il
    corridoio di bordo con L 2,5 m ('ik'). La testa ne impara la correzione."""
    import valuta_v5 as V
    X = np.zeros((len(ii), T5.NZ), np.float32); P = np.zeros((len(ii), 4, 2), np.float32)
    for n, i in enumerate(ii):
        r = righe[i]
        for j, h in enumerate((1, 2, 3, 5)):
            P[n, j] = V.arco(segno * r["k"], V.L_BORDO, r["v"] * h) if variante == "ik" else (0.0, r["v"] * h)
        if variante == "ik":
            X[n] = V.x_su_z(segno * r["k"], V.L_BORDO)
    return X, P


def bersagli(righe, ii, segno=1.0):
    X = segno * np.array([[np.nan if x is None else x for x in righe[i]["x"]] for i in ii], np.float32)
    P = np.array([[[np.nan, np.nan] if p is None else [segno * p[0], p[1]] for p in righe[i]["tempo"]] for i in ii], np.float32)
    ok = np.array([righe[i]["freno_ok"] for i in ii])
    Dc = np.array([[righe[i]["dec_picco"] or 0, righe[i]["dec_media"] or 0] for i in ii], np.float32)
    Y = np.array([righe[i]["frenata_entro2"] for i in ii], np.float32)
    return X, P, ok, Dc, Y


@torch.no_grad()
def predici(ck, feat, righe, ii, dev, net=None):
    if net is None:
        sd = torch.load(ck, map_location="cpu", weights_only=False)
        net = T5.TesteV5(n_extra=sd["n_extra"]).to(dev); net.load_state_dict(sd["modello"]); variante = sd["variante"]
    else:
        variante = net.variante
    net.eval(); out = [[], [], [], []]
    for s in range(0, len(ii), 256):
        b = ii[s:s + 256]
        f = torch.from_numpy(np.asarray(feat[b], np.float32)).to(dev); e = torch.from_numpy(extra(righe, b, variante)).to(dev)
        for k, y in enumerate(net(f, e)):
            out[k].append(y.cpu().numpy())
    X, P, D, L = (np.concatenate(o) for o in out)
    X0, P0 = prior(righe, ii, variante)
    return X + X0, P + P0, D, 1 / (1 + np.exp(-L))


def punteggio_corridoio(X, P, righe, ii):
    import valuta_v5 as V
    e = V.errori_corridoio(X, P, [righe[i] for i in ii])
    sc = sum(e[k]["mediana"] / 100 + 0.25 * e[k]["p90"] / 100 for k in ("laterale_5m_cm", "laterale_10m_cm"))
    return sc + sum(e[k]["mediana"] + 0.25 * e[k]["p90"] for k in ("posizione_2s_m", "posizione_3s_m")), e


def soglia_val(prob, righe, ii):
    """la soglia che prende piu' frenate di Daniele con <= 1 falso allarme al minuto (a parita', meno falsi)."""
    import valuta_v5 as V
    rv = [righe[i] for i in ii]; ev = V.eventi_daniele(rv); best = None
    for s in sorted(set(np.round(np.quantile(prob, np.linspace(0.5, 0.995, 40)), 4))):     # soglie dai quantili (le prob saturano)
        m = V.valuta_frenate(rv, prob, s, ev)
        key = (m["falsi_allarmi_al_minuto"] <= 1.0, m["frazione_prevista"], -m["falsi_allarmi_al_minuto"])
        if best is None or key > best[0]:
            best = (key, float(s), m)
    return best[1], best[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variante", default="i", choices=["i", "ik"]); ap.add_argument("--epoche", type=int, default=25)
    ap.add_argument("--batch", type=int, default=64); ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--wd", type=float, default=5e-2); ap.add_argument("--seme", type=int, default=0)
    ap.add_argument("--senza-specchio", action="store_true", help="niente aumento con l'immagine specchiata")
    a = ap.parse_args()
    torch.manual_seed(a.seme); random.seed(a.seme); np.random.seed(a.seme)
    righe, feat_mm, feat_sp = carica(specchio=True)
    sp = json.load(open(T5.SPLIT))
    va = [i for i, r in enumerate(righe) if r["sessione"] in sp["val"]]
    te = [i for i, r in enumerate(righe) if r["sessione"] in sp["prova"]]
    tr = [i for i, r in enumerate(righe) if r["sessione"] not in sp["val"] and r["sessione"] not in sp["prova"]]
    print(f"fotogrammi: train {len(tr)} ({len({righe[i]['sessione'] for i in tr})} sessioni), val {len(va)}, prova {len(te)} (non usata qui)", flush=True)
    t0 = time.time()
    feat = np.asarray(feat_mm[tr], np.float16)                  # ~0,55 GB in RAM (fp16), solo train
    fsp = None if a.senza_specchio else np.asarray(feat_sp[tr], np.float16)
    print(f"feature train in RAM in {time.time() - t0:.0f} s (specchio: {fsp is not None})", flush=True)
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    net = T5.TesteV5(n_extra=1 if a.variante == "i" else 2).to(dev); net.variante = a.variante
    X, P, OK, DC, Y = bersagli(righe, tr); E = extra(righe, tr, a.variante); X0, P0 = prior(righe, tr, a.variante)
    Xs, Ps, _, _, _ = bersagli(righe, tr, -1.0); Es = extra(righe, tr, a.variante, -1.0); X0s, P0s = prior(righe, tr, a.variante, -1.0)
    media_train = DC[OK].mean(0).tolist()
    pw = torch.tensor(float((Y[OK] == 0).sum() / max(1, (Y[OK] == 1).sum())), device=dev)
    opt = torch.optim.AdamW(net.parameters(), lr=a.lr, weight_decay=a.wd)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, a.lr, total_steps=a.epoche * (len(tr) // a.batch), pct_start=0.1)
    od = os.path.join(RUNS, f"v5_{a.variante}"); os.makedirs(od, exist_ok=True)
    best_c = best_f = None; storia = []
    for ep in range(1, a.epoche + 1):
        net.train(); perm = np.random.permutation(len(tr)); tl = 0
        for s in range(0, len(perm) - a.batch + 1, a.batch):
            b = np.sort(perm[s:s + a.batch])
            sp_ = fsp is not None and random.random() < 0.5            # meta' dei lotti specchiati
            f = torch.from_numpy((fsp if sp_ else feat)[b].astype(np.float32)).to(dev)
            e = torch.from_numpy((Es if sp_ else E)[b]).to(dev)
            x, p, x0, p0 = (torch.from_numpy(v[b]).to(dev) for v in ((Xs, Ps, X0s, P0s) if sp_ else (X, P, X0, P0)))
            ok, dc, y = (torch.from_numpy(v[b]).to(dev) for v in (OK, DC, Y))
            xp, pp, dp, lp = net(f, e); xp = xp + x0; pp = pp + p0
            mx = torch.isfinite(x); mp = torch.isfinite(p)
            l_x = F.smooth_l1_loss(xp[mx], x[mx], beta=0.3) if mx.any() else xp.sum() * 0
            l_p = F.smooth_l1_loss(pp[mp], p[mp], beta=0.5) if mp.any() else pp.sum() * 0
            if ok.any():
                l_d = F.smooth_l1_loss(dp[ok], dc[ok], beta=0.3)
                l_b = F.binary_cross_entropy_with_logits(lp[ok], y[ok], pos_weight=pw)
            else:
                l_d = l_b = dp.sum() * 0
            loss = l_x + 0.5 * l_p + l_d + 0.5 * l_b
            opt.zero_grad(set_to_none=True); loss.backward(); opt.step(); sched.step(); tl += float(loss.detach())
        Xv, Pv, Dv, Bv = predici(None, feat_mm, righe, va, dev, net)
        sc, ec = punteggio_corridoio(Xv, Pv, righe, va)
        so, mf = soglia_val(Bv, righe, va)
        sf = mf["frazione_prevista"] - 0.1 * mf["falsi_allarmi_al_minuto"]
        storia.append(dict(ep=ep, loss=round(tl / (len(perm) // a.batch), 4), corridoio=ec, freno=mf))
        print(f"ep {ep}/{a.epoche} loss {tl / (len(perm) // a.batch):.3f} | val corr 5m {ec['laterale_5m_cm']['mediana']} cm "
              f"10m {ec['laterale_10m_cm']['mediana']} cm pos2s {ec['posizione_2s_m']['mediana']} pos3s {ec['posizione_3s_m']['mediana']} m"
              f" | freno prese {mf['previste']}/{mf['con_fotogrammi_nei_2s_prima']} falsi/min {mf['falsi_allarmi_al_minuto']} (s {so:.2f})"
              f" {(time.time() - t0) / 60:.1f} min", flush=True)
        stato = {"modello": net.state_dict(), "n_extra": 1 if a.variante == "i" else 2, "variante": a.variante, "ep": ep, "base": T5.BASE_PT}
        if best_c is None or sc < best_c[0]:
            best_c = (sc, ep); torch.save(stato, os.path.join(od, "corridoio.pt"))
        if best_f is None or sf > best_f[0]:
            best_f = (sf, ep, so, mf); torch.save(stato, os.path.join(od, "freno.pt"))
    json.dump(dict(variante=a.variante, epoche=a.epoche, epoca_corridoio=best_c[1], epoca_freno=best_f[1], soglia_val=best_f[2],
                   freno_val=best_f[3], media_train=media_train, n=dict(train=len(tr), val=len(va), prova=len(te)),
                   minuti=round((time.time() - t0) / 60, 1), storia=storia), open(os.path.join(od, "risultati.json"), "w"), indent=1)
    print(f"FATTO in {(time.time() - t0) / 60:.1f} min: corridoio ep {best_c[1]}, freno ep {best_f[1]} soglia {best_f[2]:.2f} -> {od}", flush=True)


if __name__ == "__main__":
    main()
