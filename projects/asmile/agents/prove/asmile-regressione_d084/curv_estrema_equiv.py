"""D084.2 - EQUIVALENZA FUNZIONE PER FUNZIONE, prima/dopo, su fotogrammi veri e su immagini a caso (per i rami che i giri non toccano):
celle, spazio libero, strada ai lati, incrocio, fondo, fine strada, strisce pedonali, stop dalle classi, scena cambiata, percentili/mediana.
Si confrontano al bit (np.array_equal / ==) la versione di rilascio (--prima) e quella nuova (--dopo, radice montata con monta_dopo.py).
Uso: ~/.asmile_depth_venv/bin/python test_equivalenze.py --prima <albero> --dopo <radice dopo> [--giri a.npz ...] [--n 150]"""
import argparse, glob, importlib.util, os, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--prima", required=True); ap.add_argument("--dopo", required=True); ap.add_argument("--n", type=int, default=150)
ap.add_argument("--giri", nargs="*", default=sorted(glob.glob(os.path.expanduser("~/.asmile_seg_models/pi/runs/d084_regole/session_*.npz"))))
a = ap.parse_args()
P0, P1 = (os.path.abspath(os.path.expanduser(x)) for x in (a.prima, a.dopo))
for p in (os.path.join(P1, "training", "virtuale"), os.path.join(P1, "logger", "depth")):
    sys.path.insert(0, p)
import asmile_v1_ombra                      # noqa: E402,F401  (mette nel path tutto il resto, dalla radice DOPO)


def carica(nome, radice):
    spec = importlib.util.spec_from_file_location(nome, os.path.join(radice, "training", "virtuale", "asmile_nuovo.py"))
    m = importlib.util.module_from_spec(spec); sys.modules[nome] = m; spec.loader.exec_module(m); return m


A1 = carica("an_dopo", P1); A0 = carica("an_prima", P0)           # prima il DOPO: i moduli fratelli (ferma_asmile, ...) si caricano dalla sua radice
mont = os.path.join(P1, "config", "montaggio_camera_001.json")
R0, R1 = A0.OggettiRicchi(700.0, 640.0, 400.0, mont), A1.OggettiRicchi(700.0, 640.0, 400.0, mont)
import maestro_video as M               # noqa: E402
rs = np.random.RandomState(1)
ZG = A1.ZG; ok = dict(); tot = dict(); mal = []


def conf(nome, x, y):
    tot[nome] = tot.get(nome, 0) + 1
    if isinstance(x, np.ndarray) and x.dtype.kind == 'f':
        uguale = np.array_equal(x, y, equal_nan=True)
        ok[nome] = ok.get(nome, 0) + int(uguale)
        if not uguale and len(mal) < 10:
            mal.append((nome, str(x)[:160], str(y)[:160]))
        return
    if np.array_equal(np.asarray(x, dtype=object) if isinstance(x, (list, tuple)) else x, np.asarray(y, dtype=object) if isinstance(y, (list, tuple)) else y) if isinstance(x, np.ndarray) else (x == y):
        ok[nome] = ok.get(nome, 0) + 1
    elif len(mal) < 10:
        mal.append((nome, str(x)[:160], str(y)[:160]))


def frames():
    for g in a.giri:
        D = np.load(g); n = len(D["t_ms"]); idx = np.linspace(0, n - 1, min(a.n, n)).astype(int)
        for i in idx:
            yield D["classi"][i], D["z"][i]
    for _ in range(a.n):                   # immagini a caso: blocchi di classi vere sparse (rami strani)
        c = np.zeros((288, 512), np.uint8)
        for _ in range(60):
            y, x, h, w = rs.randint(0, 288), rs.randint(0, 512), rs.randint(4, 80), rs.randint(4, 120)
            c[y:y + h, x:x + w] = rs.choice([0, 1, 2, 3, 4, 5, 6, 8, 10, 12, 20, 30, 40, 50])
        yield c, (rs.rand(36, 64) * 14 + 0.5).astype(np.float32)


for classi, Z in frames():
    k = rs.uniform(-0.5, 0.5) if rs.rand() < 0.7 else 0.0
    xcor = (0.5 * k * ZG * ZG).astype(np.float64) + rs.uniform(-0.2, 0.2) * (rs.rand() < 0.3)
    R1.nuovo_fotogramma(); R0._cel_cache = None
    conf("celle", R0.o.celle(classi), R1.celle_v(classi))
    cv = M.CorVero(np.asarray(xcor, float), A0.MUSO)
    conf("spazio_libero (CorVero, regole v1)", R0.o.spazio_libero(classi, cv), R1.spazio_libero_v(classi, cv))
    conf("strut", R0.o.is_strut[classi].astype(np.float32).shape == classi.shape, True)
    import cv2
    q0 = cv2.resize(R0.o.is_strut[classi].astype(np.float32), (64, 36), interpolation=cv2.INTER_AREA) >= 0.5
    q1 = R1.a_celle(R1.gather(classi, R1.o.t255_strut)) >= R1._A[R1._soglia_meta]
    conf("strut", q0, q1)
    conf("strada_lati", A0.strada_lati(R0, classi, xcor), A1.strada_lati(R1, classi, xcor))
    conf("fondo", A0.fondo(R0, classi, xcor), A1.fondo(R1, classi, xcor))
    conf("fine_strada", A0.fine_strada(R0, classi, xcor), A1.fine_strada(R1, classi, xcor))
    conf("fine_strada(z_max=8)", A0.fine_strada(R0, classi, xcor, 8.0), A1.fine_strada(R1, classi, xcor, 8.0))
    for d in (2.0, 4.5, 7.0, 10.0, 13.0):
        conf("incrocio", A0.incrocio(R0, classi, d, xcor), A1.incrocio(R1, classi, d, xcor))
        conf("strisce_pedonali", A0.strisce_pedonali(R0, classi, d, xcor), A1.strisce_pedonali(R1, classi, d, xcor))
    conf("stop_classi", A0.stop_classi(R0, classi, Z, xcor), A1.stop_classi(R1, classi, Z, xcor))
    conf("cartello_stop_visto", A0.cartello_stop_visto(R0, classi), A1.cartello_stop_visto(R1, classi))
    conf("cartello_plausibile", R0.cartello_plausibile(classi, Z), R1.cartello_plausibile(classi, Z))
    conf("riga_trasversale", R0.riga_trasversale(classi, Z, xcor, None), R1.riga_trasversale(classi, Z, xcor, None))
    conf("riga_nel_percorso", R0.riga_trasversale(classi, Z, xcor, 0.02), R1.riga_trasversale(classi, Z, xcor, 0.02))
    conf("linea_stop_terra", R0.linea_stop_terra(classi, Z, xcor), R1.linea_stop_terra(classi, Z, xcor))
# ---- percorso di avoid vecchio (piccolino/oggetti.py: gira a 15 Hz anche se non comanda): misura/celle/basi/spazio_libero con un Corridoio VERO
import json
def carica_og(nome, radice):
    sp = importlib.util.spec_from_file_location(nome, os.path.join(radice, "pi", "autonomous", "piccolino", "oggetti.py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
O1 = carica_og("og_dopo", P1); O0 = carica_og("og_prima", P0)
from corridoio import Corridoio         # noqa: E402
lim = json.load(open(os.path.join(P1, "fleet", "001", "data", "steering_limits_asmile-001.json")))
og0 = O0.Oggetti(700.0, 640.0, 400.0, montaggio_path=mont); og1 = O1.Oggetti(700.0, 640.0, 400.0, montaggio_path=mont)
cor = Corridoio("asmile-001", calib=lim)
rs2 = np.random.RandomState(7)
t_c = 0.0
for classi, Z in frames():
    t_c += 0.2; cor.update(t_c, int(rs2.randint(1000, 14000)), float(rs2.uniform(0.0, 6.0)), float(rs2.uniform(-25, 25)))
    conf("avoid: celle", og0.celle(classi), og1.celle(classi))
    conf("avoid: basi", og0.basi(classi), og1.basi(classi))
    cor._cache = None; l0 = og0.spazio_libero(classi, cor); cor._cache = None; l1 = og1.spazio_libero(classi, cor)       # stessa cache del corridoio per entrambi
    conf("avoid: spazio_libero (invariato)", l0, l1)
    cor._cache = None; b0 = og0.misura(classi, Z, cor); cor._cache = None; b1 = og1.misura(classi, Z, cor)
    conf("avoid: misura (lista di oggetti)", b0, b1)
    conf("avoid: misura scarti", og0.scarti, og1.scarti)
# scena cambiata: coppie di fotogrammi consecutivi
import ferma_asmile as FA               # noqa: E402
sp = importlib.util.spec_from_file_location("fa_prima", os.path.join(P0, "training", "virtuale", "ferma_asmile.py")); FA0 = importlib.util.module_from_spec(sp); sp.loader.exec_module(FA0)
mob = FA.ids_mobili(os.path.join(P1, "training", "segmentation", "modello_pi", "classi_pi.json"))
for g in a.giri:
    D = np.load(g); S = FA.ScenaCambiata(mob); prec = None
    for i in range(min(a.n, len(D["t_ms"]))):
        c = D["classi"][i]
        conf("scena_cambiata", FA0.scena_cambiata(prec, c, mob), S.passo(c)); prec = c
# percentili: gia' verificati all'import (STAT_VELOCE); qui lo si rende visibile
conf("STAT_VELOCE (percentili/mediana == numpy)", bool(A1.STAT_VELOCE), True)
conf("rapido (cv2 INTER_AREA == soglia sulla media)", bool(R1.rapido), True)
print("%-48s %8s %8s" % ("funzione", "uguali", "totale"))
for n in tot:
    print("%-48s %8d %8d%s" % (n, ok.get(n, 0), tot[n], "" if ok.get(n, 0) == tot[n] else "   <-- DIFFERENZE"))
for m in mal:
    print("   DIFF", m)
sys.exit(0 if all(ok.get(n, 0) == tot[n] for n in tot) else 1)
