#!/usr/bin/env python3
"""misura_corridoio_curva.py — corridoio NUOVO (corridoio_curva.py: primi metri diretti sull'encoder, soglia curva, uscita) contro
ARANCIONE T4 e corridoio di bordo di oggi, sul percorso VERO poi fatto (ruota + giroscopio), stessi campioni e misure di
misura_due_letture.py (ogni 0,2 s con ruota >= 0,8 m/s; errore laterale a 5/10 m; posizione fra 1/2/3 s; dritto/curva(=meta')/
entrata/uscita).
TARATURA (griglia S_diretto x K_soglia x L_curva) SOLO sui file di train (tutti tranne sensors_20261203_165633 = giri della sera
171330 + 173452). ATTENZIONE: il giro 114254 (sensors_20261030_180026_1cbf2c58) e' nel train, come per la tabella sterzo->curvatura.
Uscita: training/traiettoria/risultati_corridoio_curva.json
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/misura_corridoio_curva.py
"""
import json, os, sys, time, csv
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import misura_due_letture as M                                     # noqa: E402
import misura_arancione_giro as MA                                 # noqa: E402
import corridoio_curva as CC                                       # noqa: E402
import prove_corridoio as PC                                       # noqa: E402

OUT = os.path.join(HERE, "risultati_corridoio_curva.json")


def prev(k0, dk, v, par):
    X, z, x, s = CC.x_su_griglia(k0, dk, v, par, PC.ZG)
    P = np.zeros((len(k0), len(M.HS), 2))
    for q, h in enumerate(M.HS):
        sh = v * h
        P[:, q, 0] = [np.interp(sh[r], s, x[r]) for r in range(len(k0))]
        P[:, q, 1] = [np.interp(sh[r], s, z[r]) for r in range(len(k0))]
    return X, P


def lat_veloce(k0, dk, v, par):
    """solo x a 5 e 10 m, vettoriale (per la griglia)."""
    z, x, s = CC.percorso(k0, dk, v, par)
    zm = np.maximum.accumulate(z, 1); out = []
    for Z in (PC.ZG[M.IZ5], PC.ZG[M.IZ10]):
        j = np.argmax(zm >= Z, 1); ok = zm[:, -1] >= Z; j = np.clip(j, 1, z.shape[1] - 1); r = np.arange(len(j))
        z0, z1, x0, x1 = zm[r, j - 1], zm[r, j], x[r, j - 1], x[r, j]
        xx = x0 + (x1 - x0) * (Z - z0) / np.maximum(z1 - z0, 1e-6)
        out.append(np.where(ok, xx, x[:, -1]))
    return out


def err_veloce(L5, L10, Xv, m):
    e5 = np.abs(L5 - Xv[:, M.IZ5])[m & np.isfinite(Xv[:, M.IZ5])] * 100; e10 = np.abs(L10 - Xv[:, M.IZ10])[m & np.isfinite(Xv[:, M.IZ10])] * 100
    if not len(e5) or not len(e10):
        return None
    return {"lat_5m_cm": [round(float(np.median(e5)), 1), round(float(np.percentile(e5, 90)), 1), len(e5)],
            "lat_10m_cm": [round(float(np.median(e10)), 1), round(float(np.percentile(e10, 90)), 1), len(e10)]}


def main():
    t0 = time.time(); V = MA.parametri(); par_t4 = V["ARANCIONE_T4"]
    files = M.file_giri(); FF = []
    for f in files:
        F = M.prepara_file(f); k0, dk, v, _ = M.corri(F["D"], par_t4, F["idx"]); F.update(k0=k0, dk=dk, v=v); FF.append(F)
        print(f"  {F['f']}: {len(F['idx'])} campioni ({time.time() - t0:.0f} s)", flush=True)
    train = [F for F in FF if F["f"] != M.PROVA_FILE]
    cat = lambda L, k: np.concatenate([F[k] for F in L])
    Xv, Pv = cat(train, "Xv"), cat(train, "Pv")
    grid = []
    for sd in (0.0, 2.0, 3.0, 4.0, 6.0):
        for ks in (0.03, 0.05, 0.08, 0.12):
            for Lc in (1.5, 3.0, 6.0, 10.0, float("inf")):
                for usc in (False, True):
                    par = dict(CC.T4, S_diretto_m=sd, K_soglia=ks, L_curva_m=Lc, uscita_ferma_a_zero=usc)
                    L5, L10 = lat_veloce(cat(train, "k0"), cat(train, "dk"), cat(train, "v"), par); sit = cat(train, "sit")
                    e = err_veloce(L5, L10, Xv, np.ones(len(sit), bool))
                    ec = {s_: err_veloce(L5, L10, Xv, sit == s_) for s_ in ("curva", "uscita", "entrata", "dritto")}
                    grid.append(dict(S_diretto_m=sd, K_soglia=ks, L_curva_m=Lc if np.isfinite(Lc) else "inf", uscita_ferma_a_zero=usc,
                                     punteggio=round(M.punteggio(e), 2), tutti=e, **ec))
    best = min(grid, key=lambda g: g["punteggio"])
    t4 = next(g for g in grid if g["S_diretto_m"] == 0 and g["L_curva_m"] == 1.5 and not g["uscita_ferma_a_zero"] and g["K_soglia"] == 0.03)
    print("T4 train:", t4["punteggio"], t4["tutti"]["lat_5m_cm"], t4["tutti"]["lat_10m_cm"])
    print("MIGLIORE train:", {k: best[k] for k in ("S_diretto_m", "K_soglia", "L_curva_m", "uscita_ferma_a_zero", "punteggio")},
          best["tutti"]["lat_5m_cm"], best["tutti"]["lat_10m_cm"])
    fix = lambda g: dict(CC.T4, S_diretto_m=g["S_diretto_m"], K_soglia=g["K_soglia"], uscita_ferma_a_zero=g["uscita_ferma_a_zero"],
                         L_curva_m=float("inf") if g["L_curva_m"] == "inf" else g["L_curva_m"])
    par_new = fix(best)
    # sui tre giri, solo dentro il tempo del video (come misura_arancione_giro.py)
    inv = {r["sessione"]: r for r in csv.DictReader(open(MA.INV))}; giri = {}
    byf = {F["f"]: F for F in FF}
    for sess in MA.GIRI:
        r = inv[sess]; F0 = byf[os.path.basename(r["sensori"])]; a, b = MA.finestra_video(os.path.join(MA.ASM, r["dir"]))
        ts = F0["D"]["t"][F0["idx"]]; m = (ts >= a) & (ts <= b)
        F = dict(F0, idx=F0["idx"][m], Xv=F0["Xv"][m], Pv=F0["Pv"][m], sit=F0["sit"][m])
        res = {"bordo_oggi": M.attuale_file(F), "ARANCIONE_T4": prev(F0["k0"][m], F0["dk"][m], F0["v"][m], CC.T4),
               "NUOVO": prev(F0["k0"][m], F0["dk"][m], F0["v"][m], par_new)}
        o = dict(tenuto_da_parte=MA.TENUTO_DA_PARTE[sess], n=int(m.sum()), previsori={})
        for k, (X, P) in res.items():
            o["previsori"][k] = {"tutti": M.errori(X, P, F["Xv"], F["Pv"])}
            for s_ in M.SIT:
                if (F["sit"] == s_).any():
                    o["previsori"][k][s_] = M.errori(X, P, F["Xv"], F["Pv"], F["sit"] == s_)
        giri[sess] = o
        for k in res:
            e = o["previsori"][k]
            print(f"{sess} {k:13s} 5m {e['tutti']['lat_5m_cm']} 10m {e['tutti']['lat_10m_cm']} | curva10 {e.get('curva', {}).get('lat_10m_cm')} uscita10 {e.get('uscita', {}).get('lat_10m_cm')} entrata10 {e.get('entrata', {}).get('lat_10m_cm')}")
    J = dict(_nota="misura_corridoio_curva.py 05/12. Laterale [mediana, p90, n] cm. Griglia sui file di train (114254 compreso, 165633 escluso). "
                   "Giri: solo campioni dentro il tempo del video. 'curva' = meta' curva.",
             scelta=dict(par_new, L_curva_m=par_new["L_curva_m"] if np.isfinite(par_new["L_curva_m"]) else "inf"),
             T4_train=t4, migliore_train=best, griglia=grid, giri=giri, minuti=round((time.time() - t0) / 60, 1))
    json.dump(J, open(OUT, "w"), indent=1)
    print(f"FATTO {J['minuti']} min -> {OUT}")


if __name__ == "__main__":
    main()
