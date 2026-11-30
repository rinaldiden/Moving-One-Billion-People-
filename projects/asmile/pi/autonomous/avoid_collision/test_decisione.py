"""test della decisione di avoid_collision (casi sintetici, senza camera). python3 -m pytest pi/autonomous/avoid_collision"""
import os, sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from avoid_collision.decisione import Decisore, profili, spazio
from avoid_collision.percezione import carica_config

CFG, P = carica_config(), profili()


def blob(d, x0=-0.2, x1=0.2):
    return dict(d=d, xr0=x0, xr1=x1, xs0=x0, xs1=x1)


def corsa(dist, v=2.78, dt=0.2, lato=None, avvicinamento=False):
    """avvicinamento=False: questi test guardano conferma, scala e rilascio (la variante ha il suo test sotto)."""
    D = Decisore(CFG, P, 0.55, avvicinamento=avvicinamento); out = []
    for i, d in enumerate(dist):
        b = [] if d is None else [blob(d) if lato is None else blob(d, *lato)]
        out.append(D.passo(i * dt, v, b, False))
    return out


def test_spazi_crescono_con_la_velocita():
    assert spazio(4.17, P["frenata"]) > spazio(2.78, P["frenata"]) > spazio(1.39, P["frenata"])
    assert spazio(2.78, P["emergenza"]) < spazio(2.78, P["frenata"])


def test_ostacolo_che_si_avvicina_frenata_poi_emergenza():
    v = 2.78                                           # 10 km/h: frenata < 9.2 m, emergenza < 5.3 m
    r = corsa([12 - v * 0.2 * i for i in range(40)], v)
    liv = [x["livello"] for x in r]
    i_f = liv.index("frenata"); i_e = liv.index("emergenza")
    assert i_f < i_e
    assert r[i_f]["d"] < spazio(v, P["frenata"]) and r[i_e]["d"] < spazio(v, P["emergenza"])
    assert r[i_e]["a_voluta"] >= P["emergenza"]["a"] and r[i_e]["v_obiettivo"] == 0.0


def test_fantasma_isolato_non_frena():
    r = corsa([None, None, 3.0, None, None, None, 3.0, None, None])
    assert all(x["livello"] in (None, "pronto") for x in r)   # pronto = 25 gradi a vuoto, non frena


def test_ostacolo_di_lato_fuori_sagoma_non_frena_ma_stretto_si():
    lontano = corsa([3.0] * 6, lato=(1.0, 1.4))           # 45 cm dalla sagoma: libero
    assert all(x["livello"] is None for x in lontano)
    vicino = corsa([3.0] * 6, lato=(0.62, 1.0))           # 7 cm dalla sagoma: stretto
    assert vicino[-1]["livello"] == "stretto" and vicino[-1]["v_obiettivo"] == 1.25


def test_rilascio_solo_dopo_rilascio_s():
    v = 2.78
    r = corsa([4.0, 4.0, 4.0, 4.0] + [None] * 10, v)
    liv = [x["livello"] for x in r]
    assert liv[3] == "emergenza"
    tenuti = [l for l in liv[4:] if l == "emergenza"]
    assert len(tenuti) * 0.2 >= CFG["decisione"]["rilascio_s"] - 0.2 and liv[-1] is None


def test_cieco_non_frena_da_solo():
    D = Decisore(CFG, P, 0.55)
    assert D.passo(0, 3.0, [blob(2.0)], True)["livello"] is None


def test_avvicinamento_ostacolo_che_resta_frena_muro_evitato_no():
    v = 2.78
    resta = Decisore(CFG, P, 0.55, avvicinamento=True)
    liv = [resta.passo(i * 0.2, v, [blob(8 - v * 0.2 * i)], False)["livello"] for i in range(20)]
    assert "emergenza" in liv
    # muro che entra nel corridoio a 5 m e ne esce dopo 2 campioni perche' Daniele sterza
    evit = Decisore(CFG, P, 0.55, avvicinamento=True)
    seq = [[blob(5.0)], [blob(4.5)], [blob(4.0, 0.7, 1.2)], [blob(3.5, 0.9, 1.4)], [], []]
    assert all(evit.passo(i * 0.2, v, b, False)["livello"] in (None, "stretto", "pronto") for i, b in enumerate(seq))
    base = Decisore(CFG, P, 0.55, avvicinamento=False)
    assert any(base.passo(i * 0.2, v, b, False)["livello"] == "emergenza" for i, b in enumerate([[blob(5.0)], [blob(4.5)], [blob(4.0)]]))


def _prima_frenata(seq, v=2.78, dt=0.2, avv=True):
    D = Decisore(CFG, P, 0.55, avvicinamento=avv)
    for i, b in enumerate(seq):
        x = D.passo(i * dt, v, b, False)
        if x["livello"] in ("frenata", "emergenza"):
            return i, x
    return None, None


def test_fermo_o_in_movimento_stessa_regola_chi_arriva_prima_frena_prima():
    v = 2.78
    fermo = [[blob(14 - v * 0.2 * i)] for i in range(40)]
    incontro = [[dict(blob(14 - (v + 1.5) * 0.2 * i), fonte="cose", classe="person")] for i in range(40)]   # persona a 1,5 m/s verso di noi
    i_f, _ = _prima_frenata(fermo); i_p, xp = _prima_frenata(incontro)
    assert i_p is not None and i_f is not None and i_p < i_f          # chi viene verso di noi fa frenare prima
    assert xp["v_rel"] > v


def test_oggetto_che_attraversa_da_destra_fa_frenare():
    v = 2.78
    seq = [[dict(d=6 - v * 0.2 * i, xr0=1.6 - 0.25 * i, xr1=2.0 - 0.25 * i, xs0=0, xs1=0, fonte="cose", classe="cat")] for i in range(20)]
    i, x = _prima_frenata(seq, avv=False)
    assert i is not None and x["livello"] in ("frenata", "emergenza")


def test_stop_alla_linea_poi_si_riparte():
    D = Decisore(CFG, P, 0.55, avvicinamento=False)
    linea = lambda d: [dict(d=d, xr0=-0.3, xr1=0.3, xs0=-0.3, xs1=0.3, fonte="stop", classe="stop line")]
    for i in range(5):
        D.passo(i * 0.2, 2.0, linea(3.0 - 0.4 * i), False)
    D.passo(1.2, 0.1, linea(1.0), False)                               # fermi davanti alla linea
    r = D.passo(3.0, 1.2, linea(0.8), False)                           # si riparte: la linea non blocca piu'
    assert r["livello"] is None or r["classe"] != "stop line"
