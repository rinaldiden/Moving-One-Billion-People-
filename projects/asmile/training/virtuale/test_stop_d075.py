#!/usr/bin/env python3
"""test_stop_d075.py — (22/12 sera) STOP del giro #001 22/12 16:00 (session_20261222_160043), risposte di Daniele:
  D075.5 linea all'uscita del parcheggio (152-154 s) «sì, stop: dovevi fermarti»: presa in curva, la v1.2.12 la scartava;
  D075.6 157-162 s «sbagliata: qui non c'è stop»: specchio tondo letto «cartello stop» + riga di bordo strada = L1 falsa.
Fotogrammi VERI della catena di bordo (segmentazione in uso + distanza stereo, rigiocati sul Mac col programma di bordo v1.2.12):
prove_stop_d075/fotogrammi_1222.npz (classi 288x512, Z 36x64, corridoio, v ruota, k misurata; niente immagini).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/test_stop_d075.py
"""
import os, sys
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import asmile_nuovo as AN  # noqa: E402
from stereo_common import Calib  # noqa: E402  (logger/depth, messo nel path da rigioca_corridoio_v5)

ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
F = np.load(os.path.join(QUI, "prove_stop_d075", "fotogrammi_1222.npz"))
_R = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")).rectify()
MONT = os.path.join(ASM, "config", "montaggio_camera_001.json")
OR = AN.OggettiRicchi(_R["focal_px"], _R["P1"][0, 2], _R["P1"][1, 2], MONT)


def fot(tv):
    i = int(np.argmin(np.abs(F["tv"] - tv)))
    assert abs(F["tv"][i] - tv) < 0.05, F["tv"]
    return F["classi"][i], F["Z"][i].astype(np.float32), F["xc"][i], float(F["k"][i]), float(F["v"][i])


def test_riga_uscita_in_curva_presa():
    """152,5 e 153,1 s: la linea di stop vista di sbieco uscendo in curva (k +0,06): nel riferimento dell'arco e' trasversale (12-22 gradi)
    e la si prende; misurata sull'asse della camera (v1.2.12) era 'profonda/fuori' -> nessuna riga."""
    for tv, d in ((152.52, 5.9), (153.12, 3.3)):
        cl, Z, xc, k, _ = fot(tv)
        r = OR.riga_trasversale(cl, Z, xc, k=k)
        assert r is not None and abs(r["d"] - d) < 0.4 and abs(r["angolo"]) <= AN.RIGA_ANG_MAX, (tv, r)
        assert OR.riga_trasversale(cl, Z, xc) is None, tv          # come la v1.2.12 (senza curvatura)


def test_riga_di_bordo_storta_no():
    """160,5 s: la riga di bordo alla base del muro, girando a sinistra: 60-70 gradi dall'arco -> non e' una riga di stop."""
    cl, Z, xc, k, _ = fot(160.52)
    assert OR.riga_trasversale(cl, Z, xc, k=k) is None


def test_specchio_non_e_un_cartello_stop():
    """156,7 s: il tondo sul palo (specchio) letto «cartello stop»: largo e basso (alto/largo ~0,4), non un ottagono."""
    cl, Z, *_ = fot(156.72)
    m = OR.cartello_misura(cl, Z)
    assert m is not None and m["alto_largo"] < AN.CART_ALTO_LARGO, m
    assert OR.cartello_plausibile(cl, Z) is False


def _catena(attiva):
    AN.STOP_D075 = attiva
    try:
        C = AN.CatenaV1(_R["focal_px"], _R["P1"][0, 2], _R["P1"][1, 2], MONT)
        dec = None
        for i in np.argsort(F["tv"]):
            tv = float(F["tv"][i])
            if tv > 153.4:
                break
            cl, Z, xc, k, v = fot(tv)
            dec = C.fotogramma(tv, v, 0.0, 0.0, cl, Z, xc, (k, 0.0, v, 0.0))
        return dec, C
    finally:
        AN.STOP_D075 = True


def test_linea_confermata_in_curva_in_1_s():
    """D075.5: 3 viste della linea ferma nel mondo in 0,8 s (5,9 m -> 3,3 m) bastano: la vista lontana (>= 3,5 m) conta anche se la
    conferma arriva da vicino. v1.2.12: «mai vista da lontano» e nessuna L1."""
    dec, C = _catena(True)
    assert dec["regola"] == "L1" and dec["azione"] in ("stop_linea", "rallenta"), dec
    dec0, C0 = _catena(False)
    assert dec0["regola"] != "L1", dec0


if __name__ == "__main__":
    n = 0
    for k_, f in sorted(globals().items()):
        if k_.startswith("test_") and callable(f):
            f(); n += 1; print("ok", k_)
    print(f"{n} test verdi")
