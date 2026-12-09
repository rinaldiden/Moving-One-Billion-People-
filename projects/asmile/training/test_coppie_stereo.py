#!/usr/bin/env python3
"""test_coppie_stereo.py — test dell'abbinamento per orario di scatto (09/12).
1) sintetico: destra partita 1 fotogramma prima + un fotogramma perso -> sfasamento giusto per tratto, coppie oltre 5 ms scartate;
2) uguale a camere.Replay (finestra k-3..k+3) dove il Replay trova la coppia;
3) sessione vera sfasata 03/12 173452 (CSV): sinistro k = destro k+1 quasi ovunque;
4) se il video c'e': sul fotogramma 1500 la coppia per orario ha scarto verticale (rettificato) minore di quella per indice.
Uso: ~/.asmile_depth_venv/bin/python -m pytest training/test_coppie_stereo.py   (oppure python training/test_coppie_stereo.py)"""
import os, sys
import numpy as np
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import coppie_stereo as CS

DT = 66_666_667
SFASATA = "session_20261203_173452"


def _sintetico():
    tsL = np.arange(100, dtype=np.int64) * DT + 10_000_000_000
    tsR = np.concatenate([[tsL[0] - DT], tsL + 30_000])        # la destra ha un fotogramma in piu' all'inizio
    tsR = np.delete(tsR, 51)                                    # e ne perde uno a meta' (il destro di k=50)
    return tsL, tsR


def test_sintetico_sfasamento_e_scarto():
    tsL, tsR = _sintetico()
    jR, dts = CS.abbina(tsL, tsR)
    assert jR[0] == 1 and jR[49] == 50                          # primo tratto: sinistro k = destro k+1
    assert jR[50] == -1                                         # destro perso: il piu' vicino e' a 66 ms -> scartata
    assert jR[51] == 51 and jR[99] == 99                        # dopo la perdita: indici di nuovo uguali
    assert np.all(dts[jR >= 0] < CS.SYNC_MAX_NS)


def test_uguale_al_replay():
    tsL, tsR = _sintetico()
    jR, dts = CS.abbina(tsL, tsR)
    for k in range(len(tsL)):                                   # logica di pi/autonomous/asmile/camere.py Replay
        a = max(0, k - 3); w = tsR[a:k + 4]
        j = int(np.argmin(np.abs(w - tsL[k]))) + a
        ok = abs(tsR[j] - tsL[k]) <= CS.SYNC_MAX_NS
        assert (jR[k] == j) if ok else (jR[k] == -1)


def test_mappa_destro_inversa():
    tsL, tsR = _sintetico()
    jL, _ = CS.abbina(tsR, tsL)
    assert jL[0] == -1 and jL[1] == 0 and jL[50] == 49


def test_sessione_vera_sfasata():
    try:
        c = CS.Coppie(SFASATA)
    except FileNotFoundError:
        import pytest; pytest.skip("CSV della sessione non sul Mac")
    off = c.sfasamento()
    v = ~np.isnan(off)
    assert np.mean(off[v] == 1) > 0.99                          # 03/12 173452: tutta sfasata di 1
    assert np.median(c.dts[c.valide]) < 100_000                 # scatti sincronizzati (< 0,1 ms)
    m = CS.mappa_destro(SFASATA)
    assert m[1500] == 1499                                      # destro 1500 va col sinistro 1499, non 1500


def test_video_coppia_per_orario_migliore():
    if CS.video_sessione(SFASATA) is None:
        import pytest; pytest.skip("video non sul Mac")
    import cv2
    sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
    from stereo_common import Calib
    from coppie_stereo_verifica_video import dy_p90
    R = Calib.load(os.path.join(QUI, "..", "logger", "depth", "calib_asmile-001.json")).rectify()
    sift = cv2.SIFT_create(2000); bf = cv2.BFMatcher(cv2.NORM_L2)
    i = 1500
    (_, j, gR, gL), = list(CS.coppie_destro(SFASATA, voglio=[i]))
    assert j == i - 1
    # per indice: sinistro i
    vR, vL = CS.video_sessione(SFASATA)[1], CS.video_sessione(SFASATA)[0]
    gen = CS._scorri(vR, vL, np.arange(i + 1), {i})
    (_, _, _, gL_idx), = list(gen)
    rect = lambda g, a: cv2.remap(g, R[a + "x"], R[a + "y"], cv2.INTER_LINEAR)
    dy_ora, _ = dy_p90(rect(gR, "m1"), rect(gL, "m2"), sift, bf)
    dy_ind, _ = dy_p90(rect(gR, "m1"), rect(gL_idx, "m2"), sift, bf)
    assert dy_ora is not None and dy_ind is not None and dy_ora < dy_ind, (dy_ora, dy_ind)


def test_zip_coppie_come_coppie_destro():
    vv = CS.video_sessione(SFASATA)
    if vv is None:
        import pytest; pytest.skip("video non sul Mac")
    vL, vR = vv
    a = None
    for i, (gR, gL) in enumerate(CS.zip_coppie(vR, vL)):
        if i == 1500:
            a = (gR, gL); break
    (_, j, gR2, gL2), = list(CS.coppie_destro(SFASATA, voglio=[1500], controlla=False))
    assert a[1] is not None and np.array_equal(a[0], gR2) and np.array_equal(a[1], gL2)


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
