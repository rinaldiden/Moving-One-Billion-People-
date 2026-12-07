#!/usr/bin/env python3
"""controllo_fuoco.py — messa a fuoco delle camere OV9281 PRIMA di montarle, con controllo automatico (Daniele 07/12).

Cosa ci interessa: tutto nitido da ~1 m all'infinito (ostacoli, persone, strada fino a 20+ m). Con lente M12 ~3,3 mm
(campo 60° su 1280 px da 3 µm) a f/2 e tolleranza 2 px, l'iperfocale e' ~0,9 m: a fuoco su un bersaglio a 2 m si e'
nitidi da ~0,6 m all'infinito. Quindi si mette a fuoco su un bersaglio a 2,0 m e si CONTROLLA su una scena lontana.

Misura: larghezza 10-90% dei bordi netti in pixel (larghezza_bordi.larghezze), per zona 3x3. Piu' bassa = piu' nitida.
Una foto per volta (una lettura breve dello stream, mai streaming lungo: faceva cadere le schede, 24/11).

Uso:
  controllo_fuoco.py giro A [host]       ogni ~3 s una foto: numero, freccia meglio/peggio, migliore visto. Si gira piano
                                         la ghiera finche' il numero non scende piu', poi si torna al minimo e si blocca.
  controllo_fuoco.py esame A [host]      verdetto su 3 foto: PASSA se centro <= 2,2 px e ogni zona con bordi <= 2,8 px
  controllo_fuoco.py esame foto.jpg ...  stesso verdetto su foto gia' fatte (es. scena lontana dopo il montaggio)
Bersaglio: il tabellone ChArUco (o qualunque stampa a righe nette) a 2,0 m, dritto, ben illuminato, che riempia il centro;
per il controllo lontano una scena con bordi netti a 10-20 m (case, pali, segnali).
"""
import os, sys, time
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
from larghezza_bordi import larghezze  # noqa: E402

SOGLIA_CENTRO = 2.2
SOGLIA_ZONA = 2.8
ZONE = [(r, c) for r in ("alto", "centro", "basso") for c in ("sx", "centro", "dx")]


def per_zona(im):
    r = larghezze(im)
    h, w = im.shape
    out = {}
    for j, rn in enumerate(("alto", "centro", "basso")):
        for i, cn in enumerate(("sx", "centro", "dx")):
            m = (r[:, 0] // (w / 3) == i) & (r[:, 1] // (h / 3) == j) if len(r) else np.zeros(0, bool)
            out[(rn, cn)] = float(np.median(r[m, 2])) if m.sum() > 10 else None
    return out, (float(np.median(r[:, 2])) if len(r) else None)


def foto(cam, host):
    sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth", "calib_rock", "logger02_v2"))
    import foto_metro as F
    url = f"http://{host}:81/stream" if cam == "A" else f"http://{host}:82/b/stream"
    return F.grab(url, 1.5)


def host_di(argv):
    if len(argv) > 3:
        return argv[3]
    from flotta import ip_a, serve
    return serve(ip_a())


def verdetto(zone):
    c = zone[("centro", "centro")]
    vals = [v for v in zone.values() if v is not None]
    brutte = [f"{r}-{k} {v:.2f}" for (r, k), v in zone.items() if v is not None and v > SOGLIA_ZONA]
    ok = c is not None and c <= SOGLIA_CENTRO and not brutte and len(vals) >= 5
    motivo = ("centro %s px" % ("%.2f" % c if c else "senza bordi")) + (", zone morbide: " + ", ".join(brutte) if brutte else "")
    return ok, motivo


def stampa(zone):
    for rn in ("alto", "centro", "basso"):
        print("   %-6s " % rn + "  ".join("%s %s" % (cn, "%.2f" % zone[(rn, cn)] if zone[(rn, cn)] else " -- ")
                                       for cn in ("sx", "centro", "dx")))


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("giro", "esame"):
        sys.exit(__doc__)
    if sys.argv[1] == "giro":
        cam, host = sys.argv[2], host_di(sys.argv)
        print(f"FUOCO camera {cam}: bersaglio a 2,0 m. Numero piu' BASSO = piu' nitido. Gira piano, fermati al minimo.")
        best, prec = 99.0, None
        try:
            while True:
                z, tot = per_zona(foto(cam, host))
                c = z[("centro", "centro")] or tot
                if c is None:
                    print("  nessun bordo: bersaglio inquadrato e illuminato?"); time.sleep(3); continue
                best = min(best, c)
                fr = "" if prec is None else ("  meglio" if c < prec - 0.05 else ("  PEGGIO: torna indietro" if c > prec + 0.05 else "  uguale"))
                print(f"  centro {c:.2f} px   (migliore {best:.2f}){fr}" + ("   <- A FUOCO" if c <= SOGLIA_CENTRO else ""))
                prec = c
                time.sleep(3)
        except KeyboardInterrupt:
            print(f"\nmigliore visto {best:.2f} px: blocca la ghiera li', poi 'controllo_fuoco.py esame {cam}'")
        return
    srcs = sys.argv[2:]
    if srcs and srcs[0] in ("A", "B"):
        cam, host = srcs[0], host_di(sys.argv)
        imgs = [(f"{cam} foto {k + 1}", foto(cam, host)) for k in range(3)]
    else:
        imgs = [(os.path.basename(f), cv2.imread(f, 0)) for f in srcs]
    tutti = []
    for nome, im in imgs:
        z, _ = per_zona(im)
        ok, motivo = verdetto(z)
        tutti.append(ok)
        print(f"{nome}: {'PASSA' if ok else 'NON PASSA'} ({motivo})")
        stampa(z)
    print("ESAME:", "PASSA" if all(tutti) else "NON PASSA: rifai il giro di messa a fuoco")
    sys.exit(0 if all(tutti) else 1)


if __name__ == "__main__":
    main()
