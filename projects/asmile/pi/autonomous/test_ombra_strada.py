"""test_ombra_strada.py — v1.2.11 (D053): l'ombra dello sterzo dalla strada vista e' SOLO ombra.
  - non scrive mai sul canale dello sterzo (ne' socket, ne' asmile.sterzo.Canale), non importa freno/sterzo;
  - un'eccezione dentro l'ombra non arriva mai al ciclo di Asmile;
  - su una strada disegnata: dritta -> ~0 gradi, curva a destra -> verso dx, a sinistra -> verso sx;
  - costo: sotto 2 ms per fotogramma (sul Mac).
Uso: cd pi/autonomous && python -m pytest test_ombra_strada.py
"""
import ast
import math
import os
import socket
import time

import numpy as np
import pytest

from asmile import ombra_strada as OS

HERE = os.path.dirname(os.path.abspath(__file__))
F, CX, CY, H, PITCH = 1392.97, 660.56, 407.67, 0.821, -0.79
STRADA, MURO = 43, 50


def ombra():
    return OS.OmbraStrada(F, CX, CY, H, PITCH)


def strada(curv=0.0, larga=3.0, centro=0.0):
    """classi 288x512 di una strada piana di larghezza 'larga' con curvatura curv (1/m, + = destra) vista dalla camera."""
    cl = np.full((288, 512), MURO, np.uint8)
    o = ombra()
    cw, ch, y0 = OS.CROP; x0 = (1280 - cw) // 2; sc = 512 / cw
    vr = y0 + (np.arange(288) + 0.5) / sc
    ar = np.arctan2(vr - CY, F) + math.radians(PITCH)
    for r in range(288):
        if ar[r] <= 1e-3:
            continue
        z = H / math.tan(ar[r])
        if z > 30:
            continue
        xc = centro + 0.5 * curv * z * z
        for xs, xe in [(xc - larga / 2, xc + larga / 2)]:
            ua, ub = CX + F * xs / z, CX + F * xe / z
            ca, cb = int(max(0, (ua - x0) * sc)), int(min(511, (ub - x0) * sc))
            if cb > ca:
                cl[r, ca:cb + 1] = STRADA
    del o
    return cl


def gira(cl, n=6, v=4.0):
    o = ombra(); out = None
    for i in range(n):
        out = o.passo(cl, 10.0 + i / 3.0, v)
    return out


def test_dritta_vicino_a_zero():
    r = gira(strada(0.0))
    assert r["gradi"] is not None and abs(r["gradi"]) < 1.5, r


def test_curva_destra_e_sinistra():
    rd = gira(strada(0.05)); rs = gira(strada(-0.05))
    assert rd["verso"] == "dx" and rd["gradi"] > 3, rd
    assert rs["verso"] == "sx" and rs["gradi"] < -3, rs
    assert abs(rd["gradi"] + rs["gradi"]) < 2.0


def test_niente_strada_niente_angolo():
    r = gira(np.full((288, 512), MURO, np.uint8))
    assert r["gradi"] is None and r["confidenza"] == 0.0


def test_eccezione_non_esce():
    o = ombra()
    r = o.passo(np.zeros((3, 3), np.uint8), 1.0, 3.0)          # classi rotte: errore nel dict, nessuna eccezione
    assert r["gradi"] is None and r["da"] in ("errore", "strada non vista")
    r = o.passo("non un array", 2.0, 3.0)
    assert r["da"] == "errore" and o.errori >= 1

    class Rotta:
        errori = 0

        def passo(self, *a):
            raise RuntimeError("guasto dentro l'ombra")
    rr = Rotta()
    assert OS.passo_sicuro(rr, None, 1.0, 1.0) is None and rr.errori == 1
    assert OS.passo_sicuro(None, None, 1.0, 1.0) is None


def test_stesse_classi_non_ricalcola():
    o = ombra(); cl = strada(0.02)
    a = o.passo(cl, 5.0, 4.0); b = o.passo(cl, 5.0, 4.0)
    assert a is b and o.n == 1


def test_non_scrive_sul_canale_sterzo(monkeypatch):
    inviati = []
    monkeypatch.setattr(socket.socket, "sendto", lambda self, *a: inviati.append(a))
    import asmile.sterzo as ST
    monkeypatch.setattr(ST.Canale, "invia", lambda self, d: inviati.append(d))
    o = ombra()
    for i, c in enumerate((0.0, 0.05, -0.05, 0.1)):
        o.passo(strada(c), float(i), 4.0)
    assert inviati == []


def test_sorgente_senza_sterzo_ne_freno():
    src = open(os.path.join(HERE, "asmile", "ombra_strada.py")).read()
    t = ast.parse(src)
    importati = set()
    for n in ast.walk(t):
        if isinstance(n, ast.Import):
            importati |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            importati.add(n.module or "")
    assert importati <= {"math", "time", "numpy", "montaggio"}, importati
    for vietato in ("socket", "Canale", "sendto", "invia(", "limiter", "gz", "imu_", "enc_steer", "steer_raw"):
        assert vietato not in src, vietato


def test_costo_sotto_2_ms():
    o = ombra(); cl = [strada(c) for c in (0.0, 0.03, -0.04, 0.08)]
    ms = []
    for i in range(200):
        t0 = time.perf_counter(); o.passo(cl[i % 4], float(i), 4.0); ms.append((time.perf_counter() - t0) * 1000)
    assert float(np.percentile(ms, 99)) < 2.0, np.percentile(ms, 99)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
