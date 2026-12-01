#!/usr/bin/env python3
"""genera_sintetico.py — fotogrammi SINTETICI di #001 (camera_001.py) per il banco e, solo dopo l'ok di Daniele, per il
training: scene di corridoio con quello che si vede di rado e conviene allenare (persona, auto, cancello chiuso, cordolo,
sasso, paletto, passaggi stretti), luce e rumore variabili. Stesso preprocessing del reale (regola d'oro): ritaglio
1152x648 da y0=152 centrato -> 512x288, etichette nell'indice classi_pi.json, distanza vera 256x144 come estrai_distanza.
Controllo: la stereo SGBM di avoid sul sintetico deve ridare la distanza vera (errore mediano relativo, per fascia).
Uscita: ~/.asmile_seg_models/pi/sintetico/{img,lab,dist}/sNNNNN.png + controllo.json
Uso: ~/.asmile_depth_venv/bin/python genera_sintetico.py [--n 200]
"""
import argparse, json, os, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "pi", "autonomous")); sys.path.insert(0, os.path.join(ASM, "logger", "depth"))
import camera_001 as C   # noqa: E402
from avoid_collision.percezione import Percezione, carica_config   # noqa: E402

OUT = os.path.expanduser("~/.asmile_seg_models/pi/sintetico")
X0, Y0, CW, CH = 64, 152, 1152, 648
DIM = dict(auto=(1.7, 1.5, 4.0, 0.45), persona=(0.5, 1.7, 0.3, 0.55), cancello=(3.0, 1.6, 0.08, 0.35), cordolo=(0.15, 0.12, 6.0, 0.6),
           sasso=(0.35, 0.25, 0.35, 0.5), paletto=(0.12, 0.9, 0.12, 0.3))


def scena(rng):
    larg = rng.uniform(1.4, 6.0)
    sc = dict(muro_sx=-larg / 2 - rng.uniform(0, 1.5) if rng.random() < 0.8 else None,
              muro_dx=larg / 2 + rng.uniform(0, 1.5) if rng.random() < 0.8 else None,
              luce=rng.uniform(0.45, 1.3), rumore=rng.uniform(0.005, 0.03), oggetti=[],
              marciapiede_da=larg / 2 - 0.6 if rng.random() < 0.4 else None)
    for _ in range(rng.integers(1, 4)):
        tipo = rng.choice(list(DIM), p=[0.2, 0.25, 0.1, 0.15, 0.15, 0.15])
        w, h, l, alb = DIM[tipo]
        z0 = rng.uniform(1.5, 14.0); xc = rng.uniform(-larg / 2, larg / 2)
        if tipo == "cancello":
            xc, w = 0.0, larg
        sc["oggetti"].append(dict(tipo=str(tipo), x0=xc - w / 2, x1=xc + w / 2, z0=z0, z1=z0 + l, h=h, albedo=alb * rng.uniform(0.7, 1.3)))
    return sc


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=200); a = ap.parse_args()
    cam = C.calib(); rng = np.random.default_rng(7)
    cfg = carica_config("asmile-001"); per = Percezione(cfg, cam["f"], cam["cx"], cam["B"], fattore=0.5, cy_full=cam["cy"])
    for k in ("img", "lab", "dist"):
        os.makedirs(os.path.join(OUT, k), exist_ok=True)
    err = {"0.5-2": [], "2-5": [], "5-10": [], "10-15": []}; validi = []
    for i in range(a.n):
        sc = scena(rng)
        L, R, z, cls = C.coppia(sc, cam, seme=i)
        n = f"s{i:05d}.png"
        cv2.imwrite(os.path.join(OUT, "img", n), cv2.resize(L[Y0:Y0 + CH, X0:X0 + CW], (512, 288), interpolation=cv2.INTER_AREA))
        cv2.imwrite(os.path.join(OUT, "lab", n), cv2.resize(cls[Y0:Y0 + CH, X0:X0 + CW], (512, 288), interpolation=cv2.INTER_NEAREST))
        zc = z[Y0:Y0 + CH, X0:X0 + CW]; zc = np.where((zc >= 0.5) & (zc <= 15), zc, 0)
        cv2.imwrite(os.path.join(OUT, "dist", n), np.round(cv2.resize(zc, (256, 144), interpolation=cv2.INTER_NEAREST) * 1000).astype(np.uint16))
        if i < 60:                                     # controllo stereo sul sintetico (stessa SGBM di avoid)
            Lh = cv2.resize(L, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA); Rh = cv2.resize(R, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            dL = per.disparita_ridotta(Lh, Rh); m = per.valida & (dL > 1.0)
            zs = per.fh * cam["B"] / np.maximum(dL, 1e-3); zv = cv2.resize(z, (Lh.shape[1], Lh.shape[0]), interpolation=cv2.INTER_NEAREST)
            m &= zv > 0; validi.append(float(m.mean()))
            for kk, (lo, hi) in {"0.5-2": (0.5, 2), "2-5": (2, 5), "5-10": (5, 10), "10-15": (10, 15)}.items():
                s = m & (zv >= lo) & (zv < hi)
                if s.sum() > 50:
                    err[kk].append(float(np.median(np.abs(zs[s] - zv[s]) / zv[s])))
    rep = dict(n=a.n, camera=cam, stereo_su_sintetico=dict(pixel_validi=round(float(np.mean(validi)), 3),
               errore_rel_mediano={k: (round(float(np.median(v)), 4) if v else None) for k, v in err.items()}),
               nota="il sintetico NON entra nel training del modello in uso senza l'ok di Daniele (deve prima vedere i fotogrammi)")
    json.dump(rep, open(os.path.join(OUT, "controllo.json"), "w"), indent=1, default=float)
    print(json.dumps(rep["stereo_su_sintetico"]))


if __name__ == "__main__":
    main()
