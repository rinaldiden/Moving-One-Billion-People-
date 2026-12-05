#!/usr/bin/env python3
"""prepara_negativi_correzioni.py — punto D delle correzioni di Daniele (05/12, video 03/12 11:42): i FALSI della segmentazione di
Asmile come ESEMPI NEGATIVI per la copia veloce (copia_veloce.py), SENZA toccare Asmile in uso e senza allenare niente.
  - verificati da Daniele: #16 persona a 0,7 m a terra (f5214), #17 veicolo a 0,6 m a terra (f5276), #20 muretto = animale (f5778),
    #21 persona a 1,1 m (f6065);
  - trovati dai filtri deterministici (regole_asmile.py: F3 largo finto, F7 animale-muretto, F8 persona a terra) sui tre giri:
    DA VERIFICARE (non sono stati guardati da Daniele).
Per ognuno: sessione, fotogramma (indice del video destro), classe sbagliata, distanza e lato, punto (u, v) nel ritaglio 512x288 dove
cade l'oggetto (piano strada col montaggio di #001), etichetta giusta proposta. ATTENZIONE: il giro 114254 e' ESCLUSO dal train della
copia (e' il suo test): per usarli come negativi va tolto dal test o si cercano casi uguali nei giri di train.
Uscita: training/segmentation/copia_veloce/negativi_correzioni_114254.json
Uso: ~/.asmile_depth_venv/bin/python training/segmentation/copia_veloce/prepara_negativi_correzioni.py
"""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
import rigioca_corridoio_v5 as V5          # noqa: E402
from montaggio import montaggio            # noqa: E402

VERIFICATI = {5214: ("#16", "persona", "strada (pave')"), 5276: ("#17", "veicolo", "strada (sasso a terra)"),
              5778: ("#20", "animale", "muri (muretto basso)"), 6065: ("#21", "persona", "strada")}
GIUSTA = {"F3": "strada / sfondo (distanza stereo finta: riflesso, luce)", "F7": "muri (muretto)", "F8": "strada (persona finta a terra)"}


def main():
    out = []
    for sess in ("session_20261203_114254", "session_20261203_171330", "session_20261203_173452"):
        testa, fot, *_ = V5.leggi(sess)
        nv = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_finale.json")))
        import numpy as np
        R0 = np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz")); f, cx, cy = float(R0["f"]), float(R0["cx"]), float(R0["cy"])
        h_cam, pitch, _ = montaggio("asmile-001", os.path.join(ASM, testa["montaggio"]))
        sc = 512 / 1152.0

        def uv(X, Z):
            ang = math.atan2(h_cam, Z) - math.radians(pitch)
            return round((cx + f * X / Z - 64) * sc), round((cy + f * math.tan(ang) - 152) * sc)
        for r, vi in zip(fot, nv["viste"]):
            ver = None
            if sess.endswith("114254"):
                k = min(VERIFICATI, key=lambda F: abs(F - r["frame"]))
                ver = VERIFICATI[k] if abs(k - r["frame"]) <= 3 else None     # il maestro gira a 5 Hz: fotogramma piu' vicino
            for o in vi:
                if o.get("stop") or o.get("varco"):
                    continue
                auto = (not o["tenuto"]) and o["perche"] in ("F3", "F7", "F8") and o["classe"] in ("persona", "veicolo", "animale", "bici") and o["d"] < 5
                vero = bool(ver) and o["classe"] == ver[1] and (o["d"] < 2.0 or ver[0] == "#20")
                if not (auto or vero):
                    continue
                if auto and not vero and (r["frame"] // 3) % 5:
                    continue                                   # automatici: uno ogni 5 fotogrammi del maestro (file piccolo)
                out.append(dict(sessione=sess, frame=r["frame"], t_ms=r["t_ms"], classe_sbagliata=o["classe"], d=o["d"], x=o["x"],
                                punto_512x288=[min(max(q, 0), m) for q, m in zip(uv(o["x"], max(o["d"] + V5.MUSO, 0.6)), (511, 287))], filtro=o["perche"] if not o["tenuto"] else None,
                                etichetta_giusta=ver[2] if vero else GIUSTA.get(o["perche"]),
                                verificato_da_daniele=ver[0] if vero else None))
    json.dump(dict(_nota=__doc__.split("Uscita")[0].strip(), n=len(out), n_verificati=sum(1 for q in out if q["verificato_da_daniele"]), casi=out),
              open(os.path.join(HERE, "negativi_correzioni_114254.json"), "w"), indent=1, ensure_ascii=False)
    print(len(out), "casi,", sum(1 for q in out if q["verificato_da_daniele"]), "verificati da Daniele")


if __name__ == "__main__":
    main()
