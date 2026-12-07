#!/usr/bin/env python3
"""misura_linea_tesla.py — Daniele 05/12: "facciamo uguale alla Tesla: in tempo reale con l'encoder sterzo dove curviamo".
La LINEA TESLA di #001 = solo encoder sterzo (+ ruota per la velocita'), relazione encoder -> curvatura MISURATA sui giri
(sterzo_curvatura_001.json: tabella GRADI di colonna -> k; dritto vero dall'epoca sterzo, 13/11-04/12 = +55 passi = +1,208 gradi), ricalcolata a ogni lettura (finestra 20 o 80 ms).
Confronto con il corridoio di oggi (pi/autonomous/corridoio.py) sugli stessi campioni (misura_due_letture.py: verita' = percorso
vero da ruota + giroscopio, ogni 0,2 s con ruota >= 0,8 m/s, dritto/curva/entrata/uscita, held-out = 03/12 pomeriggio).
Taratura di L (ritorno al dritto) e t_clotoide SOLO sui file di train.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/misura_linea_tesla.py
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import misura_due_letture as M                                      # noqa: E402
from corridoio_due_letture import PARAMETRI, linea_tesla      # noqa: E402

INF = float("inf")


def main():
    t0 = time.time()
    FF = [M.prepara_file(f) for f in M.file_giri()]
    for F in FF:
        F["vis"] = None
    train = [F for F in FF if F["f"] != M.PROVA_FILE]
    base = linea_tesla(dict(PARAMETRI, fonte="sterzo"))          # tabella in gradi + dritto vero dall'epoca di ogni giro (07/12)
    # griglia L x t_clotoide (sterzo misurato, finestra 80 ms) sui file di train
    st = {fin: [M.corri(F["D"], dict(base, finestra_s=fin, clotoide=True), F["idx"]) for F in train] for fin in (0.02, 0.08)}
    Xv = np.concatenate([F["Xv"] for F in train]); Pv = np.concatenate([F["Pv"] for F in train]); grid = []
    for fin in (0.02, 0.08):
        for tcl in (0.0, 0.15, 0.3, 0.6):
            for L in (INF, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0):
                Xs, Ps = [], []
                for (k0, dk, v, _) in st[fin]:
                    X, P = M.previsione(k0, dk * (tcl > 0), v, np.maximum(v, 0.5) * tcl, L); Xs.append(X); Ps.append(P)
                r = M.errori(np.concatenate(Xs), np.concatenate(Ps), Xv, Pv)
                grid.append(dict(finestra_s=fin, t_clotoide_s=tcl, L=L, punteggio=round(M.punteggio(r), 2), **r))
                print(f"  fin {fin} tcl {tcl} L {L}: 5m {r['lat_5m_cm']} 10m {r['lat_10m_cm']} 2s {r['pos_2s_m']}", flush=True)
    bestL = min([g for g in grid if g["t_clotoide_s"] == 0 and g["finestra_s"] == 0.02], key=lambda g: g["punteggio"])["L"]
    bestC = min([g for g in grid if g["t_clotoide_s"] > 0], key=lambda g: g["punteggio"])
    print(f"scelti su train: L arco {bestL}; clotoide {bestC['finestra_s']} s, tcl {bestC['t_clotoide_s']}, L {bestC['L']}", flush=True)
    V = {
        "T1_tesla_arco_puro_20ms": dict(base, finestra_s=0.02, clotoide=False, L_decadimento_m=INF),
        "T2_tesla_clotoide_20ms": dict(base, finestra_s=0.02, clotoide=True, t_clotoide_s=0.3, L_decadimento_m=INF),
        "T2b_tesla_clotoide_80ms": dict(base, finestra_s=0.08, clotoide=True, t_clotoide_s=0.3, L_decadimento_m=INF),
        "T3_tesla_arco_ritorno_L_20ms": dict(base, finestra_s=0.02, clotoide=False, L_decadimento_m=bestL),
        "T4_tesla_clotoide_ritorno_migliore": dict(base, finestra_s=bestC["finestra_s"], clotoide=True, t_clotoide_s=bestC["t_clotoide_s"], L_decadimento_m=bestC["L"]),
        "T5_geometria_config_tan055_centro4112_arco": dict(PARAMETRI, fonte="sterzo", finestra_s=0.02, clotoide=False, L_decadimento_m=INF),
        "T6_tesla_arco_ritorno_L2.5_20ms (prior di oggi)": dict(base, finestra_s=0.02, clotoide=False, L_decadimento_m=2.5),
    }
    racc = {k: dict(X=[], P=[], Xv=[], Pv=[], sit=[], pr=[]) for k in ["attuale_corridoio_py"] + list(V)}
    for F in FF:
        res = {"attuale_corridoio_py": M.attuale_file(F)}
        for k, par in V.items():
            X, P, _ = M.valuta_file(F, par); res[k] = (X, P)
        for k, (X, P) in res.items():
            c = racc[k]; c["X"].append(X); c["P"].append(P); c["Xv"].append(F["Xv"]); c["Pv"].append(F["Pv"]); c["sit"].append(F["sit"])
            c["pr"].append(np.full(len(X), F["f"] == M.PROVA_FILE))
        print(f"  misurato {F['f']} ({time.time() - t0:.0f} s)", flush=True)
    out = {}
    for k, c in racc.items():
        X, P, Xv_, Pv_ = (np.concatenate(c[q]) for q in ("X", "P", "Xv", "Pv")); sit = np.concatenate(c["sit"]); pr = np.concatenate(c["pr"])
        out[k] = {"tutti": M.errori(X, P, Xv_, Pv_), "train": M.errori(X, P, Xv_, Pv_, ~pr), "prova_165633": M.errori(X, P, Xv_, Pv_, pr)}
        for s in M.SIT:
            out[k][s] = M.errori(X, P, Xv_, Pv_, sit == s)
    nsit = {s: int((np.concatenate(racc["attuale_corridoio_py"]["sit"]) == s).sum()) for s in M.SIT}
    prova = [F for F in FF if F["f"] == M.PROVA_FILE]
    stessi = M.stessi_fotogrammi_v5(prova[0], V) if prova else None
    fix = lambda g: {q: ("inf" if isinstance(w, float) and not np.isfinite(w) else w) for q, w in g.items()}
    J = dict(_nota="misura_linea_tesla.py 05/12. Errori laterali [mediana, p90, n] cm; posizioni [mediana 2D, p90 2D, mediana laterale, p90 laterale, n] m.",
             tabella_gradi_k=base["tabella_gradi_k"], centro_scostamento_gradi="epoca (config/epoche_sterzo_001.json dritto_vero_deg)", n_situazioni=nsit, griglia=[fix(g) for g in grid],
             varianti={k: fix({q: w for q, w in v.items() if q != "tabella_gradi_k"}) for k, v in V.items()}, risultati=out,
             stessi_fotogrammi_tempo_v5=stessi, minuti=round((time.time() - t0) / 60, 1))
    json.dump(J, open(os.path.join(HERE, "risultati_linea_tesla.json"), "w"), indent=1)
    print(f"FATTO {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
