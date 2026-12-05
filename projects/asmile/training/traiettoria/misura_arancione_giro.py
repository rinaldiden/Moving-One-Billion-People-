#!/usr/bin/env python3
"""misura_arancione_giro.py — Daniele 05/12: "con l'arancione siamo ottimi? falla girare anche su un altro video".
Errore del corridoio ARANCIONE (linea Tesla T4 di risultati_linea_tesla.json: tabella encoder sterzo -> curvatura misurata,
centro +55 passi, clotoide dalla derivata dello sterzo fra due letture, ritorno al dritto L 1,5 m) contro il percorso VERO poi
fatto (ruota + giroscopio), SOLO dentro il tempo del video di ogni giro, accanto al corridoio di bordo di oggi
(pi/autonomous/corridoio.py) e alla linea Tesla pura VERDE (T1, arco senza ritorno). Stessi campioni e stesse misure di
misura_due_letture.py (ogni 0,2 s con ruota >= 0,8 m/s; laterale a 5/10 m; posizione fra 1/2/3 s; dritto/curva/entrata/uscita).
ATTENZIONE held-out: la tabella sterzo->curvatura (sterzo_curvatura_001.json) e L/t_clotoide di T4 sono stati tarati sui file di
train, che comprendono anche sensors_20261030_180026_1cbf2c58.csv (= giro 03/12 mattina 114254). Solo 165633 (171330+173452) e'
tenuto da parte. Scritto nel json.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/misura_arancione_giro.py
"""
import csv, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import misura_due_letture as M                                      # noqa: E402
from corridoio_due_letture import PARAMETRI, tabella_misurata      # noqa: E402

INV = os.path.join(ASM, "training", "segmentation", "dataset_corridoio", "inventario_sessioni.csv")
GIRI = ["session_20261203_114254", "session_20261203_171330", "session_20261203_173452"]
TENUTO_DA_PARTE = {"session_20261203_114254": False, "session_20261203_171330": True, "session_20261203_173452": True}
OUT = os.path.join(HERE, "risultati_arancione_giri.json")


def parametri():
    RIS = json.load(open(os.path.join(HERE, "risultati_linea_tesla.json"))); tab, cs = tabella_misurata()
    fix = lambda v: {k: (float("inf") if w == "inf" else w) for k, w in v.items()}
    ara = dict(PARAMETRI, **fix(RIS["varianti"]["T4_tesla_clotoide_ritorno_migliore"])); ara.update(tabella_passi_k=tab, centro_scostamento_passi=cs)
    ver = dict(PARAMETRI, **fix(RIS["varianti"]["T1_tesla_arco_puro_20ms"])); ver.update(tabella_passi_k=tab, centro_scostamento_passi=cs)
    return {"ARANCIONE_T4": ara, "VERDE_T1_arco_puro": ver}


def finestra_video(sd):
    t = []
    for x in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))):
        try:
            t.append(int(x["t_ms"]))
        except (TypeError, ValueError):
            break
    return t[0] / 1000.0, t[-1] / 1000.0


def main():
    t0 = time.time(); inv = {r["sessione"]: r for r in csv.DictReader(open(INV))}; V = parametri(); cache = {}; out = {}
    for sess in GIRI:
        r = inv[sess]; f = os.path.join(ASM, r["sensori"])
        if f not in cache:
            cache[f] = M.prepara_file(f)
        F0 = cache[f]; a, b = finestra_video(os.path.join(ASM, r["dir"]))
        ts = F0["D"]["t"][F0["idx"]]; m = (ts >= a) & (ts <= b)
        F = dict(F0, idx=F0["idx"][m], Xv=F0["Xv"][m], Pv=F0["Pv"][m], sit=F0["sit"][m])
        res = {"oggi_corridoio_py": M.attuale_file(F)}
        for k, par in V.items():
            X, P, _ = M.valuta_file(F, par); res[k] = (X, P)
        o = dict(sensori=os.path.basename(f), tenuto_da_parte=TENUTO_DA_PARTE[sess], n_campioni=int(m.sum()),
                 n_situazioni={s: int((F["sit"] == s).sum()) for s in M.SIT}, previsori={})
        for k, (X, P) in res.items():
            o["previsori"][k] = {"tutti": M.errori(X, P, F["Xv"], F["Pv"])}
            for s in M.SIT:
                if (F["sit"] == s).any():
                    o["previsori"][k][s] = M.errori(X, P, F["Xv"], F["Pv"], F["sit"] == s)
        out[sess] = o
        print(f"{sess}: {m.sum()} campioni in moto nel video ({time.time() - t0:.0f} s)", flush=True)
        for k in res:
            e = o["previsori"][k]["tutti"]; print(f"   {k:22s} 5m {e['lat_5m_cm']} 10m {e['lat_10m_cm']} 1s {e['pos_1s_m']} 2s {e['pos_2s_m']} 3s {e['pos_3s_m']}")
    J = dict(_nota="misura_arancione_giro.py 05/12. Laterale [mediana, p90, n] cm; pos_Xs [mediana 2D, p90 2D, mediana laterale, p90 laterale, n] m. "
                   "Solo campioni dentro il tempo del video. ARANCIONE = T4 di risultati_linea_tesla.json. 114254: sensori nel train della "
                   "tabella sterzo->curvatura e di L/t_clotoide (NON tenuto da parte); 171330/173452 tenuti da parte.",
             giri=out, minuti=round((time.time() - t0) / 60, 1))
    json.dump(J, open(OUT, "w"), indent=1)
    print(f"FATTO -> {OUT}")


if __name__ == "__main__":
    main()
