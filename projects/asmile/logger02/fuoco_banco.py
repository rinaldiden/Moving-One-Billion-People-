#!/usr/bin/env python3
"""fuoco_banco.py — messa a fuoco delle camere A BANCO, PRIMA di montarle, con verdetto automatico (Daniele 06/12).

Daniele: "Prepara anche uno schema semplice e veloce per mettere a fuoco le cam prima di montarle, un sistema di
controllo automatico di messa a fuoco per quello che ci interessa." Schema: agents/protocolli/fuoco_camere_banco.md.

Quello che ci interessa: nitido da ~1 m (tabellone di calibrazione) fino a 20+ m (corridoio 1,30 m a 15 m).
OV9281 (pixel 3 µm) con lente ~3,3 mm (1113 px): a fuoco a 3 m si sta sotto ~1,3 px di sfocatura da 1 m all'infinito
(conti nello schema). Quindi: si mette a fuoco su una MIRA a 3 m, poi si verifica tutta l'immagine su una scena lontana.

Misura = larghezza 10-90% dei bordi netti in px (larghezza_bordi.py: più bassa = più nitida; a fuoco 1,5-2,5 px).
Niente streaming lungo (Daniele 24/11: fa cadere logger02): ogni misura è UNA foto breve.

Uso:
  fuoco_banco.py --crea-mira mira_fuoco_A4.png             # stampa al 100% su A4, incolla su cartone rigido
  fuoco_banco.py --foto a.jpg --nome cam_0007               # fase 1 su una foto: mira a 3 m al centro
  fuoco_banco.py --url http://<scheda>:81/stream --nome cam_0007 --giro   # gira la ghiera: una foto ogni ~2 s
  fuoco_banco.py --foto scena.jpg --nome cam_0007 --lontano # fase 2: scena >= 15 m, tutte le 9 zone
Ogni verdetto finale si aggiunge a logger02/fuoco_registro.csv (camera, data, numeri, esito): per la flotta.
"""
import argparse, csv, datetime, os, sys, time
import cv2
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
from larghezza_bordi import larghezze  # noqa: E402

REGISTRO = os.path.join(QUI, "fuoco_registro.csv")
F_PX = 1113.0              # focale OV9281 1280x800 (calibrazioni logger02)
DIST_MIRA_M = 3.0
MARKER_MM = 80.0           # marker ArUco al centro della mira (DICT_4X4_50 ID 7): 30 px a 3 m, si legge anche sfocato
SOGLIE = dict(               # larghezza 10-90% in px
    centro_verde=2.2, centro_giallo=2.6,     # mira a 3 m
    zona_verde=2.6, zona_giallo=3.0,         # scena lontana, ogni zona
    disuniforme=1.30,                        # zona peggiore / centro: oltre = lente o sensore storti
)
ZONE = ["alto-sx", "alto-centro", "alto-dx", "mezzo-sx", "centro", "mezzo-dx", "basso-sx", "basso-centro", "basso-dx"]


# ------------------------------------------------------------------------------------------------ mira
def crea_mira(path, dpi=300):
    mm = lambda v: int(round(v / 25.4 * dpi))
    Wm, Hm = 297, 210                                      # A4 orizzontale
    img = np.full((mm(Hm), mm(Wm)), 255, np.uint8)
    cx, cy = mm(Wm / 2), mm(Hm / 2)
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    s = mm(MARKER_MM)
    img[cy - s // 2:cy - s // 2 + s, cx - s // 2:cx - s // 2 + s] = cv2.aruco.generateImageMarker(d, 7, s)
    # 4 quadrati neri da 50 mm ruotati di 5 gradi (bordi obliqui: la misura non dipende dalla griglia dei pixel)
    for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        q = mm(50)
        c = (cx + dx * mm(88), cy + dy * mm(58))
        box = cv2.boxPoints(((float(c[0]), float(c[1])), (q, q), 5.0)).astype(np.int32)
        cv2.fillConvexPoly(img, box, 0)
    cv2.putText(img, "Asmile - mira fuoco - a 3,0 m dalla lente - stampa al 100%", (mm(10), mm(Hm - 8)),
                cv2.FONT_HERSHEY_SIMPLEX, 2.0, 0, 4)
    cv2.imwrite(path, img)
    print(f"mira -> {path}  (A4 orizzontale, {dpi} dpi; marker centrale {MARKER_MM:.0f} mm da controllare col righello)")


# ------------------------------------------------------------------------------------------------ misure
def leggi(args):
    if args.foto:
        im = cv2.imread(args.foto, cv2.IMREAD_GRAYSCALE)
        if im is None:
            sys.exit(f"non leggo {args.foto}")
        return im
    sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth", "calib_rock", "logger02_v2"))
    import foto_metro as F                                  # una lettura breve, mai streaming lungo
    return _gray(F.grab(args.url, 1.2))


def _gray(im):
    return im if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def trova_mira(im):
    d = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), cv2.aruco.DetectorParameters())
    c, ids, _ = d.detectMarkers(im)
    if ids is None or 7 not in ids.ravel():
        return None
    m = c[list(ids.ravel()).index(7)].reshape(4, 2)
    lato = float(np.mean([np.linalg.norm(m[k] - m[(k + 1) % 4]) for k in range(4)]))
    return dict(centro=m.mean(0), lato_px=lato, dist_m=F_PX * MARKER_MM / 1000.0 / lato)


def misura_mira(im):
    mi = trova_mira(im)
    if mi is None:
        # molto sfocata: il marker non si legge più. Si misura il centro dell'immagine (dove deve stare la mira),
        # così il numero guida comunque la ghiera nel verso giusto; la distanza resta da controllare a metro.
        h, w = im.shape
        r = larghezze(im[int(0.38 * h):int(0.62 * h), int(0.4 * w):int(0.6 * w)])
        if len(r) < 20:
            return None, "mira non trovata (ID 7) e pochi bordi al centro: centrala, luce buona, niente riflessi"
        return dict(centro=np.array([w / 2, h / 2]), lato_px=float("nan"), dist_m=float("nan"),
                    larghezza_px=float(np.median(r[:, 2])), n_bordi=int(len(r)), sfocata=True), None
    # quadrati fino a 115 mm in orizzontale e 85 mm in verticale dal centro: 1,6 x 1,25 lati del marker (80 mm)
    L = mi["lato_px"]
    x0, x1 = int(mi["centro"][0] - 1.6 * L), int(mi["centro"][0] + 1.6 * L)
    y0, y1 = int(mi["centro"][1] - 1.25 * L), int(mi["centro"][1] + 1.25 * L)
    h, w = im.shape
    roi = im[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
    r = larghezze(roi)
    if len(r) < 20:
        return None, f"pochi bordi sulla mira ({len(r)}): troppo buio o mira troppo lontana"
    mi["larghezza_px"] = float(np.median(r[:, 2]))
    mi["n_bordi"] = int(len(r))
    return mi, None


def misura_zone(im):
    r = larghezze(im, n_max=6000)
    h, w = im.shape
    out = []
    for z in range(9):
        i, j = z % 3, z // 3
        m = (r[:, 0] // (w / 3) == i) & (r[:, 1] // (h / 3) == j) if len(r) else np.zeros(0, bool)
        out.append(float(np.median(r[m, 2])) if m.sum() > 10 else None)
    return out


def colore(v, verde, giallo):
    return "VERDE" if v <= verde else ("GIALLO" if v <= giallo else "ROSSO")


def registra(nome, fase, valori, esito, nota=""):
    nuovo = not os.path.exists(REGISTRO)
    with open(REGISTRO, "a", newline="") as f:
        wr = csv.writer(f)
        if nuovo:
            wr.writerow(["data", "camera", "fase", "valori_px", "esito", "nota"])
        wr.writerow([datetime.datetime.now().isoformat(timespec="seconds"), nome, fase, valori, esito, nota])


# ------------------------------------------------------------------------------------------------ fasi
def fase_mira(im, nome, salva=True):
    mi, err = misura_mira(im)
    if err:
        print("!! " + err)
        return None
    es = colore(mi["larghezza_px"], SOGLIE["centro_verde"], SOGLIE["centro_giallo"])
    dist_ok = bool(abs(mi["dist_m"] / DIST_MIRA_M - 1) <= 0.10)   # NaN (molto sfocata) = non verificata
    print(f"MIRA  larghezza {mi['larghezza_px']:.2f} px  ({mi['n_bordi']} bordi)  distanza {mi['dist_m']:.2f} m"
          f"{'' if dist_ok else '  !! deve stare a 3,0 m (+-0,3)'}  -> {es}")
    if salva:
        registra(nome, "mira_3m", f"{mi['larghezza_px']:.2f}", es if dist_ok else "ROSSO", f"distanza {mi['dist_m']:.2f} m")
    return mi["larghezza_px"]


def fase_lontano(im, nome):
    z = misura_zone(im)
    vals = [v for v in z if v is not None]
    if len(vals) < 7:
        print(f"!! scena con pochi bordi netti ({len(vals)}/9 zone): inquadra palazzi/finestre/pali a 15 m o più")
        return
    c = z[4] if z[4] is not None else float(np.median(vals))
    peggio = max(vals)
    es = colore(peggio, SOGLIE["zona_verde"], SOGLIE["zona_giallo"])
    uni = peggio / c
    if uni > SOGLIE["disuniforme"] and es == "VERDE":
        es = "GIALLO"
    for r in range(3):
        print("   " + "   ".join(f"{ZONE[3 * r + k]:12s} {'  -- ' if z[3 * r + k] is None else f'{z[3 * r + k]:.2f}'}" for k in range(3)))
    print(f"LONTANO  peggior zona {peggio:.2f} px, centro {c:.2f}, peggio/centro {uni:.2f} -> {es}"
          + ("  (lente o sensore storti: un lato più morbido)" if uni > SOGLIE["disuniforme"] else ""))
    registra(nome, "lontano", " ".join("-" if v is None else f"{v:.2f}" for v in z), es, f"peggio/centro {uni:.2f}")


def giro(args):
    """Ghiera: una foto breve ogni ~2 s, numero grande, freccia meglio/peggio, si tiene il minimo."""
    best, storia = 99.0, []
    print("GIRO: gira la ghiera di poco (1/8 di giro) fra una foto e l'altra. Numero più BASSO = più nitido. Ctrl-C per finire.\n")
    try:
        while True:
            im = leggi(args)
            mi, err = misura_mira(im)
            if err:
                print("   " + err); time.sleep(1); continue
            v = mi["larghezza_px"]; storia.append(v)
            freccia = "" if len(storia) < 2 else ("  meglio ↓" if v < storia[-2] - 0.05 else ("  PEGGIO ↑ torna indietro" if v > storia[-2] + 0.05 else "  uguale"))
            best = min(best, v)
            es = colore(v, SOGLIE["centro_verde"], SOGLIE["centro_giallo"])
            print(f"   {v:5.2f} px  [{es:6s}]  migliore {best:.2f}{freccia}   (mira a {mi['dist_m']:.2f} m)")
            time.sleep(0.8)
    except KeyboardInterrupt:
        pass
    if storia:
        print(f"\nfine giro: ultima {storia[-1]:.2f} px, migliore {best:.2f} px. Se l'ultima è entro 0,15 dalla migliore: blocca la ghiera.")
        registra(args.nome, "giro_mira_3m", f"ultima {storia[-1]:.2f} migliore {best:.2f}",
                 colore(storia[-1], SOGLIE["centro_verde"], SOGLIE["centro_giallo"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--crea-mira"); ap.add_argument("--foto"); ap.add_argument("--url")
    ap.add_argument("--nome", default="senza_nome", help="codice della camera (etichetta sul modulo)")
    ap.add_argument("--giro", action="store_true"); ap.add_argument("--lontano", action="store_true")
    a = ap.parse_args()
    if a.crea_mira:
        return crea_mira(a.crea_mira)
    if not (a.foto or a.url):
        ap.error("serve --foto o --url")
    if a.giro:
        if not a.url:
            ap.error("--giro vuole --url")
        return giro(a)
    im = leggi(a)
    fase_lontano(im, a.nome) if a.lontano else fase_mira(im, a.nome)


if __name__ == "__main__":
    main()
