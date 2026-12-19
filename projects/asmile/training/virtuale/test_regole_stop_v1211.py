#!/usr/bin/env python3
"""test_regole_stop_v1211.py — (19/12 sera) prove a tavolino del lavoro STOP v1.2.11: «lo STOP va preso a ~10 m» (Daniele 19/12).
Linea di STOP confermata (viste >= 2) entro 12 m e decel necessaria sotto 0,68 -> rallenta dolce 0,30 (regola L1); da 0,68 la frenata L1
di sempre. Numeri dei giri: notte 152 s (11 km/h), piazza 309 s (8,6 km/h), giorno 16:42 (7,6 km/h).
Uso: python3 -m pytest -q test_regole_stop_v1211.py   oppure   python3 test_regole_stop_v1211.py
"""
import os, subprocess, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import regole_asmile as RA  # noqa: E402
from test_regole_v127 import stato  # noqa: E402


def linea(d, viste=2, ignora=False):
    return dict(d=d, viste=viste, ignora=ignora, da="linea a terra")


def con_linea(L, v, **k):
    st = stato([], v=v, **k)
    st["linea_stop"] = L
    return st


def _con(env, codice):
    r = subprocess.run([sys.executable, "-c", codice], cwd=QUI, env=dict(os.environ, **env), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    return r.stdout.strip()


def test_stop_rallenta_a_11_m_di_notte():
    """notte 152 s: linea confermata a 11,4 m a 11 km/h: decel necessaria 0,34 < 0,68 -> rallenta dolce 0,30 (prima: niente)."""
    d = RA.decidi(con_linea(linea(11.4), v=3.05))
    assert d["azione"] == "rallenta" and d["regola"] == "L1" and d["decel"] == RA.P["STOP_RALL_A"] == 0.30, d


def test_stop_frenata_L1_invariata_da_068():
    """la frenata L1 parte come prima (A_INIZIO 0,68 di Daniele non cambia): piazza 5,6 m a 2,4 m/s -> stop_linea 0,69."""
    assert RA.P["A_INIZIO"] == 0.68
    d = RA.decidi(con_linea(linea(5.6), v=2.4))
    assert d["azione"] == "stop_linea" and d["regola"] == "L1" and abs(d["decel"] - 0.69) <= 0.02, d


def test_stop_oltre_12_m_niente():
    d = RA.decidi(con_linea(linea(13.0), v=4.17))
    assert d["azione"] != "rallenta" or d["regola"] != "L1", d


def test_stop_lento_lontano_niente():
    """7,2 km/h a 12 m: decel necessaria 0,19 < 0,20 -> niente (ci si ferma prima della linea anche senza: niente fermo lontano)."""
    d = RA.decidi(con_linea(linea(12.0), v=2.0))
    assert d["regola"] != "L1", d


def test_stop_gia_frenando_tiene_il_rallenta():
    """pinza gia' in contatto (frenando): il rallenta resta fino a decel necessaria 0,10 (niente apri-e-richiudi)."""
    st = con_linea(linea(12.0), v=2.1)
    st["frenando"] = True
    d = RA.decidi(st)
    assert d["azione"] == "rallenta" and d["regola"] == "L1", d


def test_stop_stesse_condizioni_della_L1():
    """linea non confermata (viste < 2) o ignorata (fermi davanti da 2 s) o bici quasi ferma -> niente rallenta."""
    for L, v in ((linea(10.0, viste=1), 3.0), (linea(10.0, ignora=True), 3.0), (linea(10.0), 0.25)):
        d = RA.decidi(con_linea(L, v=v))
        assert d["regola"] != "L1", (L, v, d)


def test_stop_spento_e_v1210_come_prima():
    cod = ("import regole_asmile as RA, test_regole_stop_v1211 as T; "
           "print(RA.decidi(T.con_linea(T.linea(11.4), v=3.05))['azione'])")
    assert _con(dict(ASMILE_STOP_RALL="0"), cod) == "niente"
    assert _con(dict(ASMILE_REGOLE="v1210"), cod) == "niente"


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_"):
            f(); n += 1
    print(f"{n} prove OK")
