#!/usr/bin/env python3
"""coppie_pseudo.py — asmile-bordo-snello 10/12, visione fusa A2: la SECONDA immagine (camera sinistra rettificata, stesso ritaglio
della segmentazione) per i fotogrammi che il maestro M3 ha etichettato nei giri 02/12 tornati da TeraBox (113802, 115849, 144304,
154213: mai prova/val/test vero/rigioco). Coppie per orario di scatto (coppie_stereo.zip_coppie, come a bordo e come
coppie_test_vero.py); x0 del ritaglio ritrovato confrontando con l'hr (il ritaglio della segmentazione segue il corridoio).
Niente SGBM: la distanza la calcola la stereo di bordo (fine4_v3d) dentro la rete fusa. Scrive solo nella mia cartella.
Uso: coppie_pseudo.py [--tag M3]"""
import argparse, json, os, sys, time
import numpy as np, cv2

QUI = os.path.dirname(os.path.abspath(__file__))
_argv = sys.argv; sys.argv = sys.argv[:1]
import coppie_test_vero as CTV  # noqa: E402  (ED, ESP, CS, epoca_sessione)
sys.argv = _argv
ED, ESP, CS = CTV.ED, CTV.ESP, CTV.CS
GIRI = ["session_20261202_113802", "session_20261202_115849", "session_20261202_144304", "session_20261202_154213"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="M3"); a = ap.parse_args()
    P = os.path.expanduser(f"~/.asmile_seg_models/pi/bordo_snello/maestro/pseudo_{a.tag}")
    OUT = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/fusa_dati/train_0212")
    rows = [json.loads(l) for l in open(os.path.join(P, "extra.jsonl"))]
    per = {}
    for r in rows:
        if r["sessione"] in GIRI:
            per.setdefault(r["sessione"], {})[r["frame"]] = r
    out = []
    for n, fr in sorted(per.items()):
        r_, l_ = ED.video(n, "right"), ED.video(n, "left")
        ep = CTV.epoca_sessione(os.path.join(ED.LOG, n))
        if not r_ or not l_ or ep is None or ep["dy"] is None or abs(ep["dy"]) > 2.0:
            print(n, "saltata (video o epoca)", flush=True); continue
        R = ED.Calib.load(ep["calib"]).rectify()
        for c in ("img", "imgB"):
            os.makedirs(os.path.join(OUT, c, n), exist_ok=True)
        ultimo, t0, scarti = max(fr), time.time(), []
        for i, (gR, gL) in enumerate(CS.zip_coppie(r_, l_)):
            if i > ultimo:
                break
            if gL is None or i not in fr:
                continue
            sub = fr[i]["file"].split(os.sep, 1)[1]                       # asmile-001/<sess>/f.png
            hr = cv2.imread(os.path.join(CTV.ED.ASM, "asmile-loggers", "_dataset_corridoio", "hr", sub[:-4] + ".jpg"), 0)
            if hr is None:
                continue
            L = cv2.remap(gR, R["m1x"], R["m1y"], cv2.INTER_LINEAR); Rr = cv2.remap(gL, R["m2x"], R["m2y"], cv2.INTER_LINEAR)
            Y = ESP.Y0; hs = hr[::4, ::4].astype(np.int16)
            x0 = min(range(0, L.shape[1] - ESP.CW + 1), key=lambda x: float(np.abs(L[Y:Y + ESP.CH:4, x:x + ESP.CW:4].astype(np.int16) - hs).mean()))
            a_ = cv2.resize(L[Y:Y + ESP.CH, x0:x0 + ESP.CW], (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA)
            sc = float(np.abs(a_.astype(np.int16) - cv2.resize(hr, (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA).astype(np.int16)).mean())
            scarti.append(sc)
            if sc > 3.0:                                                  # ritaglio non ritrovato: fuori
                continue
            f = f"f{i:06d}.png"
            cv2.imwrite(os.path.join(OUT, "img", n, f), a_)
            cv2.imwrite(os.path.join(OUT, "imgB", n, f), cv2.resize(Rr[Y:Y + ESP.CH, x0:x0 + ESP.CW], (ESP.WO, ESP.HO), interpolation=cv2.INTER_AREA))
            out.append(dict(file=os.path.join(n, f), sessione=n, frame=i, lab=os.path.join(P, "lab", sub), x0=x0, scarto=round(sc, 2)))
        s = np.array(scarti) if scarti else np.zeros(1)
        print(f"{n}: {len([o for o in out if o['sessione'] == n])}/{len(fr)} coppie, scarto medio {s.mean():.2f} in {(time.time() - t0) / 60:.1f} min", flush=True)
    with open(os.path.join(OUT, "indice.jsonl"), "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print("scritte", len(out))


if __name__ == "__main__":
    main()
