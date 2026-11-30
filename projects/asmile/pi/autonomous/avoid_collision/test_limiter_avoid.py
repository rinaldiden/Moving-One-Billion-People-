"""avoid_collision -> speed_limiter_v3 (livello 2) a anello chiuso con la bici simulata del limiter.
Dalla cartella projects/asmile:  /usr/bin/python3 -m pytest pi/autonomous/avoid_collision -q"""
import copy
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from speed_limiter_v3.scenari import nuovo          # noqa: E402
from speed_limiter_v3.controllo import carica_soglie  # noqa: E402

CFG = carica_soglie()


def giro(msg_fn, v0_kmh=6.0, durata_s=8.0, cfg=None):
    """bici in piano a v0 (sotto la zona del limiter: da solo NON frenerebbe). msg_fn(t, v) -> messaggio avoid o None."""
    cfg, servo, ctl, b = nuovo(cfg or CFG, v0_kmh=v0_kmh, pendenza_ms2=0.04, resistenza=0.02)
    out = []
    for _ in range(int(durata_s / 0.02)):
        servo.t = b.t
        c = b.campione()
        m = msg_fn(b.t, b.v)
        if m is not None:
            c.avoid = dict(m, t_mono=b.t)
        r = ctl.passo(c)
        r["v_vera"] = b.v
        r["ang_servo"] = servo.angolo
        out.append(r)
        b.passo(0.02, servo.angolo)
    return out


EMERG = dict(livello="emergenza", d=4.0, v_obiettivo=0.0, a_voluta=1.5, comanda=True)


def test_senza_avoid_il_limiter_non_frena_a_6_kmh():
    r = giro(lambda t, v: None)
    assert max(x["angolo"] for x in r) == 0.0 and r[-1]["v_vera"] > 1.4


def test_emergenza_che_comanda_prende_il_freno_e_ferma():
    r = giro(lambda t, v: EMERG if t > 1.0 else dict(livello=None, comanda=True))
    assert any(x["av_applicato"] for x in r)
    assert max(x["angolo"] for x in r) <= 50.0
    assert min(x["v_vera"] for x in r) < 0.5               # si ferma (sotto la banda di 0,5 km/h + stima)


def test_rampa_come_officina_veloce_a_25_poi_lenta():
    r = giro(lambda t, v: EMERG if t > 1.0 else None)
    ang = [x["angolo"] for x in r]
    salite = [(b - a) / 0.02 for a, b in zip(ang, ang[1:])]
    sotto25 = [s for s, a in zip(salite, ang) if a < 24.0 and s > 0]
    sopra25 = [s for s, a in zip(salite, ang) if a > 26.0 and s > 0]
    assert max(sotto25) <= 50.0 + 1e-6 and (not sopra25 or max(sopra25) <= 16.7 + 1e-6)


def test_in_ombra_non_tocca_il_freno_ma_lo_registra():
    r = giro(lambda t, v: dict(EMERG, comanda=False) if t > 1.0 else None)
    assert max(x["angolo"] for x in r) == 0.0
    assert any(x["av_req"] == "emergenza" and x["av_target"] for x in r)


def test_ridondanza_avoid_muto_mentre_comandava_frena_a_passo_d_uomo():
    # comanda (libero) fino a 2 s, poi muore: la bici a 6 km/h (1.67 m/s) e' sopra 1.5 m/s -> frena da solo
    r = giro(lambda t, v: dict(livello=None, comanda=True) if t < 2.0 else None, durata_s=10.0)
    assert any(x["av_req"] == "visione_persa" and x["av_applicato"] for x in r)
    assert r[-1]["v_vera"] <= CFG["avoid_collision"]["visione_persa_v_max_ms"] + 0.25


def test_ridondanza_non_scatta_se_avoid_era_solo_in_ombra():
    r = giro(lambda t, v: dict(livello=None, comanda=False) if t < 2.0 else None, durata_s=6.0)
    assert not any(x["av_applicato"] for x in r) and max(x["angolo"] for x in r) == 0.0


def test_sezione_assente_avoid_ignorato():
    c = copy.deepcopy(CFG); del c["avoid_collision"]
    r = giro(lambda t, v: EMERG, cfg=c)
    assert max(x["angolo"] for x in r) == 0.0


def test_messaggio_vecchio_ignorato():
    cfg, servo, ctl, b = nuovo(CFG, v0_kmh=6.0, pendenza_ms2=0.04)
    for _ in range(200):
        c = b.campione(); c.avoid = dict(EMERG, t_mono=b.t - 2.0)
        r = ctl.passo(c); b.passo(0.02, servo.angolo)
    assert not r["av_vivo"] and max(0.0, r["angolo"]) == 0.0
