#!/usr/bin/env python3
"""test della PROPOSTA corridoio_due_letture.py (linea Tesla di #001). Uso: ~/.asmile_depth_venv/bin/python -m pytest -q test_corridoio_due_letture.py
(oppure direttamente: python test_corridoio_due_letture.py)"""
import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from corridoio_due_letture import CorridoioDueLetture, PARAMETRI, carica_calib, tabella_misurata   # noqa: E402

CAL = carica_calib(); TAB, CS = tabella_misurata()
MPC = PARAMETRI["m_per_count_ruota"]


def corri(c, raw, v=2.0, gz=None, n=50, dt=0.02, bias=None):
    cum = 0.0
    for i in range(n):
        cum += v * dt / MPC
        c.update(i * dt, raw, cum, c.bias if gz is None else gz)
    return c


def test_unita_sbagliata():
    try:
        CorridoioDueLetture(dict(CAL, unit="asmile2")); assert False
    except ValueError:
        pass


def test_dritto():
    c = corri(CorridoioDueLetture(CAL, params=dict(fonte="sterzo", tabella_passi_k=TAB, centro_scostamento_passi=CS, clotoide=False)),
              CAL["encoder_center_raw"] + CS)
    assert abs(c.k0) < 1e-3 and abs(c.v - 2.0) < 0.05
    assert np.all(np.abs(c.x_percorso(np.array([5.0, 10.0]))) < 0.02)


def test_tabella_monotona_e_segno():
    q = [t[0] for t in TAB]; k = [t[1] for t in TAB]
    assert all(np.diff(q) > 0) and all(np.diff(k) > 0)            # piu' passi a destra = piu' curva a destra
    assert -100 < CS < 150


def test_arco_raggio():
    c = CorridoioDueLetture(CAL, params=dict(fonte="sterzo", tabella_passi_k=TAB, centro_scostamento_passi=CS, clotoide=False))
    raw = CAL["encoder_center_raw"] + CS + 633                    # tabella: ~0,148 1/m a destra
    corri(c, raw)
    assert abs(c.k0 - 0.1478) < 0.002
    R = 1 / c.k0; z = 4.0; x_atteso = R - math.sqrt(R * R - z * z)
    assert abs(float(c.x_percorso(np.array([z]))[0]) - x_atteso) < 0.03 and x_atteso > 0


def test_solo_finestra():
    """la stima dipende solo dalle letture dentro la finestra: storia diversa prima, stesso risultato."""
    p = dict(fonte="sterzo", tabella_passi_k=TAB, centro_scostamento_passi=CS, clotoide=True, finestra_s=0.08)
    a = CorridoioDueLetture(CAL, params=p); b = CorridoioDueLetture(CAL, params=p)
    c0 = CAL["encoder_center_raw"] + CS; cum = 0.0
    for i in range(100):
        cum += 2.0 * 0.02 / MPC; t = i * 0.02
        ra = c0 + (300 if i < 80 else 100 + i); rb = c0 - (500 if i < 80 else -100 - i)   # storie opposte fino a 0,4 s prima
        rb = ra if i >= 80 else rb
        a.update(t, ra, cum, a.bias); b.update(t, rb, cum, b.bias)
    assert abs(a.k0 - b.k0) < 1e-9 and abs(a.dk - b.dk) < 1e-9


def test_clotoide_verso():
    p = dict(fonte="sterzo", tabella_passi_k=TAB, centro_scostamento_passi=CS, clotoide=True, finestra_s=0.08, t_clotoide_s=0.6)
    c = CorridoioDueLetture(CAL, params=p); c0 = CAL["encoder_center_raw"] + CS; cum = 0.0
    for i in range(20):                                           # sterzo che va a destra
        cum += 2.0 * 0.02 / MPC; c.update(i * 0.02, c0 + 20 * i, cum, c.bias)
    assert c.dk > 0 and c.curvatura_lungo(np.array([1.0]))[0] > c.k0


def test_giroscopio_e_poligono():
    c = CorridoioDueLetture(CAL, params=dict(fonte="imu", clotoide=False))
    corri(c, CAL["encoder_center_raw"], v=3.0, gz=c.bias - 10.0)   # gz negativo = destra, 10 dps a 3 m/s
    assert abs(c.k0 - math.radians(10) / 3.0) < 0.005
    K = np.array([[800, 0, 640], [0, 800, 400], [0, 0, 1.0]])
    assert len(c.poligono_immagine(K, 0.0)) > 10


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("ok", n)
