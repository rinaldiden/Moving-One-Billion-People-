#!/usr/bin/env python3
"""diagnosi_e2e.py — prova DAL VERO (rimappa e SIFT rifatti, non il solo modello): per un giro
  1. fit di pitch/roll della B sulla PRIMA meta' (per tempo) delle coppie gia' estratte con la calibrazione di base,
  2. scrive la calibrazione nuova con la data (calib_sessione.py),
  3. rimisura la SECONDA meta' (mai usata) rettificando con la calibrazione nuova,
  4. confronta, sulle stesse coppie, base contro nuova: |mediana dy| per coppia, zone 6x4 su tutta l'immagine, e per quadranti (angoli).
Uso: python3 logger02/diagnosi_e2e.py --base J --npz estratto_base.npz --a SESS_A --b SESS_B --out-dir DIR [--json-out nome.json]"""
import argparse, json, os, subprocess, sys
import numpy as np
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
from diagnosi_prova_correzione import carica, metriche

def main():
    ap = argparse.ArgumentParser()
    for k in ("--base", "--npz", "--a", "--b", "--out-dir"): ap.add_argument(k, required=True)
    ap.add_argument("--passo", default="1.5"); a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    nuova = os.path.join(a.out_dir, f"prova_{a.a}.json")
    if os.path.exists(nuova): os.remove(nuova)
    subprocess.run([sys.executable, os.path.join(QUI, "calib_sessione.py"), "--base", a.base, "--npz", a.npz, "--out", nuova,
                    "--solo-prima-meta", "--sessione", a.a], check=True)
    D = carica(a.npz); t = D["t"]; mid = (t[0] + t[-1]) / 2
    t_start_rel = mid - t[0]
    npz2 = os.path.join(a.out_dir, f"seconda_meta_{a.a}.npz")
    subprocess.run(["nice", "-n", "15", sys.executable, os.path.join(QUI, "diagnosi_estrai.py"), "--calib", nuova, "--a", a.a, "--b", a.b,
                    "--out", npz2, "--passo", a.passo, "--da-s", str(t_start_rel)], check=True, stdout=subprocess.DEVNULL)
    N = carica(npz2)
    base_ms = [D["M"][i] for i in range(len(t)) if t[i] >= mid]
    r_base = metriche(base_ms, [m[:, 2].astype(float) for m in base_ms])
    r_new = metriche(N["M"], [m[:, 2].astype(float) for m in N["M"]])
    for lab, r in (("base (rimontaggio)", r_base), ("nuova (fit prima meta')", r_new)):
        print(f"{a.a} {lab:24s} coppie {r['n_coppie']:3d} | |med dy| per coppia p50 {r['coppia_abs_p50']:.2f} p95 {r['coppia_abs_p95']:.2f} max {r['coppia_abs_max']:.2f} | zone 6x4 max|med| {r['zona_max']:.2f} ({r['zone_valide']}/24) | singole |dy| p50 {r['corr_p50']:.2f} p95 {r['corr_p95']:.2f}")
    out = {k: {kk: vv for kk, vv in v.items() if kk != "Z"} for k, v in (("base", r_base), ("nuova", r_new))}
    json.dump(out, open(os.path.join(a.out_dir, f"e2e_{a.a}.json"), "w"), indent=1)
if __name__ == "__main__":
    main()
