#!/usr/bin/env python3
"""test della PROPOSTA corridoio_due_letture.py (linea Tesla di #001). Uso: ~/.asmile_depth_venv/bin/python -m pytest -q test_corridoio_due_letture.py
(oppure direttamente: python test_corridoio_due_letture.py)
07/12: ogni prova gira su DUE epoche dell'encoder sterzo: 13/11-04/12 (centro 4112, sale verso DX, dritto vero +55 passi) e dal
07/12 (centro 2440, sale verso SX, dritto vero da rimisurare = 0). Stesso angolo di colonna = stessa curvatura, qualunque verso."""
import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, carica_calib, tabella_misurata, linea_tesla   # noqa: E402
import sterzo_calib as SC   # noqa: E402  (corridoio_due_letture mette pi/steering nel path)

CAL_VECCHIA = carica_calib(quando="2026-11-25T10:00")      # epoca 13/11-04/12
CAL_NUOVA = carica_calib(quando="2026-12-07T13:00")         # epoca dal 07/12 (09/12: l'ultima, encoder sulla 1:5, e' ancora da segnare)
EPOCHE = (CAL_VECCHIA, CAL_NUOVA)
TAB = tabella_misurata()
MPC = PARAMETRI["m_per_count_ruota"]


def raw(cal, gradi_dal_dritto):
    """raw encoder per un angolo di colonna dal dritto VERO (+ destra) nell'epoca della calib."""
    return SC.raw_da_gradi(gradi_dal_dritto + SC.dritto_vero_deg(cal)[0], cal)


def tesla(**kw):
    return linea_tesla(dict(dict(fonte="sterzo", clotoide=False), **kw))


def corri(c, r, v=2.0, gz=None, n=50, dt=0.02):
    cum = 0.0
    for i in range(n):
        cum += v * dt / MPC
        c.update(i * dt, r, cum, c.bias if gz is None else gz)
    return c


def test_epoche_giuste():
    assert CAL_VECCHIA["encoder_center_raw"] == 4112 and SC.verso(CAL_VECCHIA) == 1
    assert CAL_NUOVA["encoder_center_raw"] == 2440 and SC.verso(CAL_NUOVA) == -1
    assert abs(SC.dritto_vero_deg(CAL_VECCHIA)[0] - 55 * 0.02197) < 1e-9 and SC.dritto_vero_deg(CAL_NUOVA) == (0.0, False)


def test_unita_sbagliata():
    for cal in EPOCHE:
        try:
            CorridoioDueLetture(dict(cal, unit="asmile2")); assert False
        except ValueError:
            pass


def test_verso_mancante_rifiuta():
    try:
        CorridoioDueLetture(dict(CAL_NUOVA, encoder_pos_increases_to="")); assert False
    except ValueError:
        pass


def test_chiavi_vecchie_in_passi_rifiutate():
    try:
        CorridoioDueLetture(CAL_NUOVA, params=dict(tabella_passi_k=[[0, 0], [1, 1]])); assert False
    except ValueError:
        pass


def test_dritto():
    for cal in EPOCHE:
        c = corri(CorridoioDueLetture(cal, params=tesla()), raw(cal, 0.0))
        assert abs(c.k0) < 1e-3 and abs(c.v - 2.0) < 0.05
        assert np.all(np.abs(c.x_percorso(np.array([5.0, 10.0]))) < 0.02)


def test_tabella_monotona_e_segno():
    q = [t[0] for t in TAB]; k = [t[1] for t in TAB]
    assert all(np.diff(q) > 0) and all(np.diff(k) > 0)            # piu' gradi a destra = piu' curva a destra
    assert abs(q[0] + 2100 * 0.02197) < 1e-6 and abs(q[-1] - 2100 * 0.02197) < 1e-6


def test_arco_raggio():
    for cal in EPOCHE:
        c = CorridoioDueLetture(cal, params=tesla())
        corri(c, raw(cal, 633 * 0.02197))                         # tabella: ~0,148 1/m a destra
        assert abs(c.k0 - 0.1478) < 0.002, (cal["epoca"], c.k0)
        R = 1 / c.k0; z = 4.0; x_atteso = R - math.sqrt(R * R - z * z)
        assert abs(float(c.x_percorso(np.array([z]))[0]) - x_atteso) < 0.03 and x_atteso > 0


def test_verso_invertito_destra_e_raw_che_scende():
    """dal 07/12 sterzare a DESTRA vuol dire encoder che SCENDE: raw sotto il centro -> curva a destra (k > 0)."""
    c = corri(CorridoioDueLetture(CAL_NUOVA, params=tesla()), CAL_NUOVA["encoder_center_raw"] - 633)
    assert c.k0 > 0.14
    c = corri(CorridoioDueLetture(CAL_NUOVA, params=tesla()), CAL_NUOVA["encoder_center_raw"] + 633)
    assert c.k0 < -0.1
    c = corri(CorridoioDueLetture(CAL_VECCHIA, params=tesla()), CAL_VECCHIA["encoder_center_raw"] + 55 + 633)
    assert c.k0 > 0.14                                            # epoca vecchia: destra = encoder che SALE


def test_solo_finestra():
    """la stima dipende solo dalle letture dentro la finestra: storia diversa prima, stesso risultato."""
    for cal in EPOCHE:
        p = tesla(clotoide=True, finestra_s=0.08)
        a = CorridoioDueLetture(cal, params=p); b = CorridoioDueLetture(cal, params=p)
        c0 = raw(cal, 0.0); cum = 0.0
        for i in range(100):
            cum += 2.0 * 0.02 / MPC; t = i * 0.02
            ra = c0 + (300 if i < 80 else 100 + i); rb = c0 - (500 if i < 80 else -100 - i)   # storie opposte fino a 0,4 s prima
            rb = ra if i >= 80 else rb
            a.update(t, ra, cum, a.bias); b.update(t, rb, cum, b.bias)
        assert abs(a.k0 - b.k0) < 1e-9 and abs(a.dk - b.dk) < 1e-9


def test_clotoide_verso():
    for cal in EPOCHE:
        p = tesla(clotoide=True, finestra_s=0.08, t_clotoide_s=0.6)
        c = CorridoioDueLetture(cal, params=p); cum = 0.0
        for i in range(20):                                       # sterzo che va a DESTRA (in gradi), qualunque verso dell'encoder
            cum += 2.0 * 0.02 / MPC; c.update(i * 0.02, raw(cal, 20 * i * 0.02197), cum, c.bias)
        assert c.dk > 0 and c.curvatura_lungo(np.array([1.0]))[0] > c.k0, cal["epoca"]


def test_giroscopio_e_poligono():
    c = CorridoioDueLetture(CAL_NUOVA, params=dict(fonte="imu", clotoide=False))
    corri(c, CAL_NUOVA["encoder_center_raw"], v=3.0, gz=c.bias - 10.0)   # gz negativo = destra, 10 dps a 3 m/s
    assert abs(c.k0 - math.radians(10) / 3.0) < 0.005
    K = np.array([[800, 0, 640], [0, 800, 400], [0, 0, 1.0]])
    assert len(c.poligono_immagine(K, 0.0)) > 10


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
