#!/usr/bin/env python3
"""calib_sessione.py — logger02: calibrazione per SESSIONE dal solo video (autocalibrazione sul giro, nessun metro, nessun tabellone).
Parte da una calibrazione di BASE della stessa unita' (lente K/dist e |T| dal tabellone, mai di un'altra unita') e stima la piccola
rotazione residua della camera B (pitch e roll) dalle corrispondenze SIFT naturali su tutta l'immagine (modello e robustezza in
diagnosi_analisi.py). Scrive un json nuovo CON LA DATA (mai sovrascrive): R' = Q R, T' = Q T, Q = rotazione sulla B.
  Q_x = -pitch_px/f   Q_z = +roll_px/f   (segni verificati il 21/12 spostando la B di 0,5 px e rimisurando)
YAW: NON si tocca. Il dy non vede lo yaw (sposta solo la disparita'): resta quello della base (tabellone + marker 07/12).
Uso:
  calib_sessione.py --base calib_logger02.20261207_rimontaggio.json --npz estratto_con_la_base.npz --out calib_logger02.<data>_<sessione>.json
        [--solo-prima-meta]   fit solo sulla prima meta' (per tempo) delle coppie: la seconda resta per la verifica
"""
import argparse, json, os, sys, datetime
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from diagnosi_analisi import fit

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--npz", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--solo-prima-meta", action="store_true"); ap.add_argument("--sessione", default=""); ap.add_argument("--nota", default="")
    a = ap.parse_args()
    if os.path.exists(a.out):
        sys.exit("esiste gia': mai sovrascrivere una calibrazione")
    c = json.load(open(a.base))
    # controllo nel codice: solo calibrazioni di logger02 (mai di #001 o di un altro logger)
    if "logger02" not in os.path.basename(a.base) or "logger02" not in str(c.get("camera_hw", "") + c.get("valid_for", "") + c.get("version", "") + os.path.basename(a.base)):
        sys.exit("RIFIUTO: --base deve essere una calibrazione di logger02 (nome file calib_logger02.*)")
    if any(k in os.path.basename(a.base) for k in ("asmile-001", "asmile-logger", "logger001", "logger03", "logger04")):
        sys.exit("RIFIUTO: base di un'altra unita'")
    z = np.load(a.npz); n = z["n"]; off = np.r_[0, np.cumsum(n)]; t = z["t"]
    sel = np.arange(len(n)) if not a.solo_prima_meta else np.where(t < (t[0] + t[-1]) / 2)[0]
    m = np.vstack([z["m"][off[i]:off[i + 1]] for i in sel]); f = float(z["f"])
    p, r, s = fit(m, f, float(z["cx"]), float(z["cy"]), cols=(0, 2))
    q = np.array([-p[0] / f, 0.0, p[1] / f])
    c = json.load(open(a.base))
    Q = cv2.Rodrigues(q.reshape(3, 1))[0]
    R, T = np.array(c["R"], float), np.array(c["T"], float).reshape(3, 1)
    nw = dict(c); nw["R"] = (Q @ R).tolist(); nw["T"] = (Q @ T).ravel().tolist()
    nw["baseline_mm"] = float(np.linalg.norm(Q @ T) * 1000)
    nw["version"] = os.path.basename(a.out).replace("calib_logger02.", "").replace(".json", "")
    nw["timestamp"] = datetime.datetime.now().isoformat(timespec="seconds")
    nw["valid_for"] = (f"SOLO logger02, sessione {a.sessione}: correzione pitch/roll della B stimata dal video di quella sessione. "
                       "Mai fallback su altre unita'. Lente e |T| invariati rispetto alla base; yaw invariato (non misurabile dal dy).")
    nw["sessione_autocalib"] = dict(base=os.path.basename(a.base), sessione=a.sessione, coppie_fit=int(len(sel)), corrispondenze_fit=int(len(m)),
                                    pitch_px=float(p[0]), roll_px=float(p[1]), q_rotvec_rad=q.tolist(), q_gradi=np.degrees(q).tolist(),
                                    sigma_px=float(s), solo_prima_meta=bool(a.solo_prima_meta), nota=a.nota)
    json.dump(nw, open(a.out, "w"), indent=1)
    print(f"{a.out}: coppie {len(sel)} pitch {p[0]:+.3f} px roll {p[1]:+.3f} px -> Q gradi {np.degrees(q).round(4).tolist()}")

main()
