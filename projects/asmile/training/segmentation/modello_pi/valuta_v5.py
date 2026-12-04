#!/usr/bin/env python3
"""valuta_v5.py — misura le teste v5 sulla PROVA (03/12 pomeriggio, sessioni 171330 e 173452, mai viste) con le baseline.

Corridoio lungo: errore laterale |x_previsto - x_vero| a 5 m e 10 m (mediana e p90, cm) e errore di posizione [x, z] a 2 s e
3 s (m), contro:
  - DRITTO: x = 0, posizione = (0, v*t);
  - CURVATURA COSTANTE ATTUALE: la curvatura del corridoio di bordo (corridoio.py rigiocato sui sensori, causale, come in
    training/traiettoria/prove_corridoio.py k_attuale) tenuta costante (L infinito), posizione sull'arco a v*t;
  - ATTUALE DI BORDO: stessa curvatura che decade con L = 2,5 m (corridoio_001.json), come gira oggi su #001.
Frenata vera: per ogni frenata di Daniele nella prova (manovre_001.csv, tipo frenata, chi Daniele) e' PREVISTA se almeno un
fotogramma fra 2 s prima dell'inizio e l'inizio ha probabilita' sopra soglia (soglia scelta sulla VALIDAZIONE, train_v5.py).
Falsi allarmi = episodi di fotogrammi sopra soglia (uniti se distano <= 1 s) senza una frenata di Daniele che comincia entro
2 s e fuori da una frenata in corso, per minuto in moto (minuti coperti dai fotogrammi del dataset, che e' gia' solo in moto).
Uso: ~/.asmile_depth_venv/bin/python valuta_v5.py [--run ~/.asmile_seg_models/pi/runs/v5_i] [--json risultati_v5.json]
"""
import argparse, csv, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import teste_v5 as T5  # noqa: E402

Z5, Z10 = 9, 19                         # indici di 5 m e 10 m in z = 0,5..15
L_BORDO = 2.5


def arco(K, L, s, ds=0.1):
    """(x, z) dopo s metri sul percorso di curvatura K*exp(-s/L) (L = inf: costante). Come corridoio.py percorso()."""
    n = max(1, int(np.ceil(s / ds))); ss = (np.arange(n) + 0.5) * (s / n)
    psi = np.cumsum(K * (np.exp(-ss / L) if np.isfinite(L) else np.ones(n))) * (s / n)
    return float(np.sum(np.sin(psi)) * s / n), float(np.sum(np.cos(psi)) * s / n)


def x_su_z(K, L):
    import prove_corridoio as PC
    return PC.percorso_k(K, L)


def errori_corridoio(X, P, righe):
    """X (n,30) previsto, P (n,4,2) posizioni previste -> statistiche sulla prova."""
    out = {}
    for nome, iz in (("5m", Z5), ("10m", Z10)):
        e = [abs(X[i, iz] - r["x"][iz]) * 100 for i, r in enumerate(righe) if r["x"][iz] is not None]
        out[f"laterale_{nome}_cm"] = dict(mediana=round(float(np.median(e)), 1), p90=round(float(np.percentile(e, 90)), 1), n=len(e))
    for nome, ih in (("2s", 1), ("3s", 2)):
        e = [float(np.hypot(*(P[i, ih] - np.array(r["tempo"][ih])))) for i, r in enumerate(righe) if r["tempo"][ih] is not None]
        el = [abs(float(P[i, ih, 0] - r["tempo"][ih][0])) for i, r in enumerate(righe) if r["tempo"][ih] is not None]
        out[f"posizione_{nome}_m"] = dict(mediana=round(float(np.median(e)), 2), p90=round(float(np.percentile(e, 90)), 2),
                                          solo_laterale_mediana=round(float(np.median(el)), 2), n=len(e))
    return out


def baseline(righe):
    out = {}
    for nome, L in (("dritto", None), ("curvatura_costante_attuale", np.inf), ("attuale_di_bordo_L2.5", L_BORDO)):
        X = np.zeros((len(righe), T5.NZ)); P = np.zeros((len(righe), 4, 2))
        for i, r in enumerate(righe):
            for j, h in enumerate((1, 2, 3, 5)):
                s = r["v"] * h
                P[i, j] = (0.0, s) if L is None else arco(r["k"], L, s)
            if L is not None:
                X[i] = x_su_z(r["k"], L)
        out[nome] = errori_corridoio(X, P, righe)
    return out


# ------------------------------------------------------------------------------------------------------------- frenate
def eventi_daniele(righe):
    """frenate di Daniele (inizio, fine) per file sensori, solo dentro l'arco di tempo delle sessioni in esame; senza le
    frenate di prova (le stesse finestre tolte dal freno in teste_v5.prepara)."""
    span = {}
    for r in righe:
        a, b = span.get(r["sessione"], (1e18, -1e18)); span[r["sessione"]] = (min(a, r["t_ms"] / 1000), max(b, r["t_ms"] / 1000))
    sens = {r["sessione"]: r["sensori"] for r in righe}
    ev = []
    for m in csv.DictReader(open(T5.MANOVRE)):
        if m["tipo"] != "frenata" or m["chi"] != "Daniele":
            continue
        f = int(m["t_ms"]) / 1000
        for s, (a, b) in span.items():
            if os.path.basename(m["file_sensori"]) == sens[s] and a <= f <= b + T5.H_PREAVVISO:
                ev.append(dict(sessione=s, inizio=f, fine=f + float(m["durata_s"] or 2), v0=float(m["v0_kmh"]), classe=m["classe"]))
    escl = {(r["sessione"], round(r["t_ms"] / 1000, 2)) for r in righe if r.get("escluso_prova")}
    return [e for e in ev if not any(s == e["sessione"] and abs(t - e["inizio"]) < 3 for s, t in escl)]


def valuta_frenate(righe, prob, soglia, ev=None):
    ev = eventi_daniele(righe) if ev is None else ev
    ts = np.array([r["t_ms"] / 1000 for r in righe]); ss = np.array([r["sessione"] for r in righe])
    pos = prob > soglia
    presi = con_fotogrammi = 0
    for e in ev:
        w = (ss == e["sessione"]) & (ts >= e["inizio"] - T5.H_PREAVVISO) & (ts <= e["inizio"])
        con_fotogrammi += bool(w.any()); presi += bool((w & pos).any()); e["presa"] = bool((w & pos).any())
    falsi, minuti = 0, 0.0
    for s in sorted(set(ss)):
        idx = np.where(ss == s)[0]; idx = idx[np.argsort(ts[idx])]
        g = np.diff(ts[idx]); minuti += float(g[g <= 1.0].sum() + 0.5) / 60
        evs = [e for e in ev if e["sessione"] == s]
        ultimo = -1e9
        for i in idx:
            if not pos[i] or not np.isfinite(prob[i]):
                continue
            vero = any(ts[i] < e["inizio"] + 0.01 and e["inizio"] - ts[i] <= T5.H_PREAVVISO or e["inizio"] <= ts[i] <= e["fine"] for e in evs)
            if not vero and ts[i] - ultimo > 1.0:
                falsi += 1
            if not vero:
                ultimo = ts[i]
    return dict(frenate_daniele=len(ev), con_fotogrammi_nei_2s_prima=con_fotogrammi, previste=presi,
                frazione_prevista=round(presi / max(1, con_fotogrammi), 3), falsi_allarmi=falsi, minuti_in_moto=round(minuti, 1),
                falsi_allarmi_al_minuto=round(falsi / max(minuti, 1e-6), 2), soglia=round(float(soglia), 3))


def main():
    import torch
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=os.path.expanduser("~/.asmile_seg_models/pi/runs/v5_i"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    import train_v5 as TR
    righe, feat = TR.carica()
    sp = json.load(open(T5.SPLIT))
    te = [i for i, r in enumerate(righe) if r["sessione"] in sp["prova"]]
    ris = json.load(open(os.path.join(a.run, "risultati.json")))
    dev = torch.device("cpu")
    Xc, Pc, _, _ = TR.predici(os.path.join(a.run, "corridoio.pt"), feat, righe, te, dev)
    _, _, Db, Pb = TR.predici(os.path.join(a.run, "freno.pt"), feat, righe, te, dev)
    rt = [righe[i] for i in te]
    out = dict(variante=ris["variante"], base=T5.BASE_PT.replace(os.path.expanduser("~"), "~"), n=ris["n"],
               corridoio=dict(v5=errori_corridoio(Xc, Pc, rt), **baseline(rt)))
    ev = eventi_daniele(rt)
    out["frenata"] = dict(v5_soglia_da_val=valuta_frenate(rt, Pb, ris["soglia_val"], ev),
                          curva=[valuta_frenate(rt, Pb, s, ev) for s in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7)],
                          frenate_prova=[dict(inizio_s=round(e["inizio"], 2), v0_kmh=e["v0"], classe=e["classe"], presa=e["presa"]) for e in ev])
    ok = [j for j, r in enumerate(rt) if r["dec_picco"] is not None]
    mp = np.array([rt[j]["dec_picco"] for j in ok]); mm = np.array([rt[j]["dec_media"] for j in ok])
    out["frenata"]["decelerazione_mae_ms2"] = dict(picco_v5=round(float(np.abs(Db[ok, 0] - mp).mean()), 3),
                                                   picco_costante_train=round(float(np.abs(ris["media_train"][0] - mp).mean()), 3),
                                                   media_v5=round(float(np.abs(Db[ok, 1] - mm).mean()), 3),
                                                   media_costante_train=round(float(np.abs(ris["media_train"][1] - mm).mean()), 3))
    print(json.dumps(out, indent=1))
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
