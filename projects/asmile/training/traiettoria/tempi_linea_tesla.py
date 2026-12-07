#!/usr/bin/env python3
"""tempi_linea_tesla.py — due controlli della linea Tesla (Daniele 05/12):
 1. CURVATURA DI ADESSO: quanto la curvatura stimata a ogni lettura coincide con quella vera di quell'istante (imbardata/v centrata
    su +-0,1 s, non causale = verita'), sul file di prova 03/12 pomeriggio, v >= 1 m/s: linea Tesla (tabella sterzo, 20 ms),
    geometria config (tan 0,55, centro della calib), giroscopio 20/80 ms, corridoio di oggi. E' il "dove stiamo andando ADESSO".
 2. TEMPO DI CALCOLO per aggiornamento su UN core (OMP/BLAS a 1 thread, cv2 1 thread): update() di ogni riga + percorso + poligono
    per ogni fotogramma; visione (vo_due_fotogrammi) se il CSV c'e' (colonna ms_calcolo). Il Pi 5 (Cortex-A76 2,4 GHz) e' piu'
    lento del Mac: fattore NON VERIFICATO (stima 2-4x), nessuna misura sul Pi (vietato toccarlo).
Uso: OMP_NUM_THREADS=1 nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/tempi_linea_tesla.py
"""
import csv, glob, json, math, os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1"); os.environ.setdefault("VECLIB_MAXIMUM_THREADS", "1")
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
import prove_corridoio as PC                                                  # noqa: E402
from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, tabella_misurata   # noqa: E402
from corridoio import Corridoio                                               # noqa: E402

PROVA = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors", "sensors_20261203_165633.csv")


def k_vera(D):
    t = D["t"]; c = np.concatenate([[0], np.cumsum(np.radians(D["yaw"]))]); cv = np.concatenate([[0], np.cumsum(D["v"])])
    j0 = np.searchsorted(t, t - 0.1); j1 = np.searchsorted(t, t + 0.1); n = np.maximum(j1 - j0, 1)
    return ((c[j1] - c[j0]) / n) / np.maximum((cv[j1] - cv[j0]) / n, 0.1)


def main():
    tab = tabella_misurata(); D = PC.prepara(PC.carica(PROVA)); kv = k_vera(D); m = D["v"] >= 1.0
    CAL = D["cal"]                                           # calib sterzo dell'epoca del file (07/12)
    inf = float("inf")
    V = {"linea_tesla_tabella_20ms": dict(PARAMETRI, fonte="sterzo", finestra_s=0.02, clotoide=False, tabella_gradi_k=tab, centro_scostamento_gradi="epoca"),
         "linea_tesla_tabella_80ms": dict(PARAMETRI, fonte="sterzo", finestra_s=0.08, clotoide=False, tabella_gradi_k=tab, centro_scostamento_gradi="epoca"),
         "geometria_config_tan055_centro4112": dict(PARAMETRI, fonte="sterzo", finestra_s=0.02, clotoide=False),
         "giroscopio_20ms": dict(PARAMETRI, fonte="imu", finestra_s=0.02, clotoide=False),
         "giroscopio_80ms": dict(PARAMETRI, fonte="imu", finestra_s=0.08, clotoide=False)}
    out = {"curvatura_adesso_1_m": {}, "tempi_ms": {}}
    for nome, par in V.items():
        c = CorridoioDueLetture(CAL, params=par); K = np.empty(len(D["t"])); t0 = time.perf_counter()
        for i in range(len(D["t"])):
            c.update(D["t"][i], D["st"][i], D["cum"][i], D["gz"][i]); K[i] = c.k0
        us = (time.perf_counter() - t0) / len(D["t"]) * 1e6
        e = np.abs(K[m] - kv[m]); lat5 = e * 25 / 2 * 100        # errore laterale a 5 m che produce: k*z^2/2
        out["curvatura_adesso_1_m"][nome] = dict(mediana=round(float(np.median(e)), 4), p90=round(float(np.percentile(e, 90)), 4),
                                                 equivale_cm_a_5m_mediana=round(float(np.median(lat5)), 1), us_per_update=round(us, 1))
        print(nome, out["curvatura_adesso_1_m"][nome], flush=True)
    ca = Corridoio("asmile-001", calib=CAL); K = np.empty(len(D["t"])); t0 = time.perf_counter()
    for i in range(len(D["t"])):
        ca.update(D["t"][i], D["st"][i], D["v"][i], D["gz"][i]); K[i] = ca.k
    us = (time.perf_counter() - t0) / len(D["t"]) * 1e6; e = np.abs(K[m] - kv[m])
    out["curvatura_adesso_1_m"]["corridoio_py_oggi"] = dict(mediana=round(float(np.median(e)), 4), p90=round(float(np.percentile(e, 90)), 4),
                                                         equivale_cm_a_5m_mediana=round(float(np.median(e * 12.5 * 100)), 1), us_per_update=round(us, 1))
    print("corridoio_py_oggi", out["curvatura_adesso_1_m"]["corridoio_py_oggi"], flush=True)
    # tempo per fotogramma: 4 update (66 ms di sensori) + percorso 15 m + poligono
    c = CorridoioDueLetture(CAL, params=V["linea_tesla_tabella_20ms"]); K3 = np.eye(3); K3[0, 0] = K3[1, 1] = 800; K3[0, 2] = 640; K3[1, 2] = 400
    idx = np.where(m)[0][:3000]; tt = []
    for i in idx:
        t0 = time.perf_counter()
        for q in range(i - 3, i + 1):
            c.update(D["t"][q], D["st"][q], D["cum"][q], D["gz"][q])
        c.percorso(15.0); c.poligono_immagine(K3, 0.0)
        tt.append((time.perf_counter() - t0) * 1000)
    out["tempi_ms"]["linea_tesla_per_fotogramma_mac_1core"] = dict(mediana=round(float(np.median(tt)), 3), p99=round(float(np.percentile(tt, 99)), 3))
    vo = []
    for f in glob.glob(os.path.join(ASM, "asmile-loggers", "_corridoio_realtime", "vo_*.csv")):
        vo += [float(r["ms_calcolo"]) for r in csv.DictReader(open(f))]
    if vo:
        out["tempi_ms"]["visione_due_fotogrammi_mac_1core"] = dict(mediana=round(float(np.median(vo)), 2), p99=round(float(np.percentile(vo, 99)), 2), n=len(vo))
    out["tempi_ms"]["_pi5"] = "NON VERIFICATO: stima 2-4x il Mac a un core; nessuna misura sul Pi"
    print(out["tempi_ms"], flush=True)
    json.dump(out, open(os.path.join(HERE, "tempi_linea_tesla.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
