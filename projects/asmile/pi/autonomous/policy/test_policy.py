#!/usr/bin/env python3
"""test_policy.py — regole pure + state machine (voce 01/12). Gira con pytest o da solo:
   python3 pi/autonomous/policy/test_policy.py"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from policy import regole as R            # noqa: E402
from policy.parametri import carica       # noqa: E402
from policy.mondo import Mondo            # noqa: E402
from policy.stati import Policy           # noqa: E402

P = carica()


def ob(d, x0=-0.3, x1=0.3, h=1.5, classe="wall", fonte="stereo", **k):
    return dict(d=d, xr0=x0, xr1=x1, h=h, classe=classe, fonte=fonte, **k)


def gira(scena_di_t, v_di_t, durata=8.0, dt=0.1, conf=1.0):
    m, p, out = Mondo(P), Policy(P), []
    for i in range(int(durata / dt)):
        t = i * dt
        out.append(p.passo(t, m.aggiorna(t, v_di_t(t), scena_di_t(t), conf_zona=conf)))
    return out


# ---------- regole pure
def test_isteresi():
    a = R.isteresi(False, 1.5, 1.6, 1.85)
    assert a and R.isteresi(a, 1.7, 1.6, 1.85) and not R.isteresi(a, 1.9, 1.6, 1.85)


def test_rate():
    assert abs(R.limita_rate(0.0, 10.0, 2.0, 2.0, 0.5) - 1.0) < 1e-9
    assert R.limita_rate(5.0, 0.0, 1.0, float("inf"), 0.1) == 0.0


def test_alto_basso():
    assert R.categoria("wall", "stereo", 0.2, P) == "statico_alto"
    assert R.categoria("curb", "sfondo", 0.15, P) == "statico_basso"
    assert R.categoria(None, "stereo", 0.2, P) == "statico_basso"      # senza nome, basso
    assert R.categoria(None, "stereo", 1.2, P) == "statico_alto"       # senza nome, alto (auto parcheggiata, cancello)
    assert R.categoria("person", "cose", 1.7, P) == "vulnerabile"
    assert R.categoria("stop line", "stop", 0.0, P) == "segnaletica"


def test_previsione_taglio():
    o = dict(d=4.0, xr0=2.0, xr1=2.4, vx=-1.5, vc=None, cat="vulnerabile")
    c, tc, _ = R.collisione_prevista(o, 2.0, 0.65, P)
    assert c and tc <= 2.0
    o2 = dict(o, vx=0.0)
    assert not R.collisione_prevista(o2, 2.0, 0.65, P)[0]


def test_corridoio():
    ogg = [dict(d=2.5, xr0=-1.5, xr1=-0.8, cat="statico_alto"), dict(d=3.0, xr0=0.9, xr1=1.5, cat="statico_alto")]
    larg, msx, mdx = R.corridoio_libero(ogg, P)
    assert abs(larg - 1.7) < 1e-6 and abs(msx - 0.25) < 1e-6 and abs(mdx - 0.35) < 1e-6
    assert R.bias_margini(msx, mdx, P) > 0                              # muro piu' vicino a sinistra -> verso destra


def test_scanso_basso_si_alto_no():
    sasso = dict(d=4.0, xr0=-0.2, xr1=0.2, cat="statico_basso")
    assert R.scanso(sasso, [sasso], 0.65, P) is not None
    muro = dict(d=4.0, xr0=-2.0, xr1=2.0, cat="statico_alto")
    assert R.scanso(muro, [muro], 0.65, P) is None
    persona = dict(d=4.0, xr0=-0.2, xr1=0.2, cat="vulnerabile")
    assert R.scanso(persona, [persona], 0.65, P) is None


# ---------- state machine
def test_strada_libera_normale():
    out = gira(lambda t: [], lambda t: 3.0)
    assert all(o["stato"] == "NORMAL_CRUISE" for o in out)


def test_muro_emergenza_e_mai_rilascio_finche_ce():
    out = gira(lambda t: [ob(6.0 - 2.5 * t)] if 6.0 - 2.5 * t > 0.3 else [ob(0.3)], lambda t: 2.5, durata=3.0)
    st = [o["stato"] for o in out]
    assert "EMERGENCY_BRAKE" in st
    i = st.index("EMERGENCY_BRAKE")
    assert all(s == "EMERGENCY_BRAKE" for s in st[i:])


def test_regola_ferrea_a_passo_lentissimo():
    # 0,05 m/s (0,18 km/h): ostacolo a 1,0 m -> si frena (YIELDING, v_obiettivo 0); a 0,5 m -> EMERGENZA
    out = gira(lambda t: [ob(1.0)], lambda t: 0.05, durata=1.0)
    assert out[-1]["stato"] in ("YIELDING", "EMERGENCY_BRAKE") and out[-1]["v_obiettivo"] == 0.0
    out = gira(lambda t: [ob(0.5)], lambda t: 0.05, durata=1.0)
    assert out[-1]["stato"] == "EMERGENCY_BRAKE"


def test_fantasma_un_fotogramma_non_frena():
    out = gira(lambda t: [ob(3.0)] if abs(t - 1.0) < 0.05 else [], lambda t: 2.5, durata=2.0)
    assert all(o["stato"] not in ("EMERGENCY_BRAKE", "YIELDING") for o in out)


def test_isteresi_niente_ping_pong():
    # larghezza che oscilla 1.55/1.75 (fra entra 1.60 ed esce 1.85): dopo la prima entrata resta CAUTIOUS
    out = gira(lambda t: [ob(3.0, -3.0, -w_ / 2) for w_ in [1.55 if int(t * 10) % 2 else 1.75]] +
               [ob(3.0, w_ / 2, 3.0) for w_ in [1.55 if int(t * 10) % 2 else 1.75]], lambda t: 1.5, durata=4.0)
    st = [o["stato"] for o in out[3:]]
    cambi = sum(a != b for a, b in zip(st, st[1:]))
    assert cambi <= 1, st


def test_sasso_si_scansa():
    out = gira(lambda t: [ob(7.0 - 1.5 * t, -0.15, 0.15, h=0.15, classe=None)], lambda t: 1.5, durata=2.0)
    assert "AVOIDING" in [o["stato"] for o in out]
    assert any(abs(o["sterzo_bias_deg"]) > 0 for o in out)


def test_auto_parcheggiata_strada_stretta_ci_si_ferma():
    out = gira(lambda t: [ob(7.0 - 1.5 * t, -0.6, 0.6, h=1.4, classe="car"),
                          ob(7.0 - 1.5 * t, 0.9, 2.0, h=1.5, classe="wall")], lambda t: 1.5, durata=3.0)
    st = [o["stato"] for o in out]
    assert "AVOIDING" not in st and ("YIELDING" in st or "EMERGENCY_BRAKE" in st)


def test_persona_che_attraversa_yield():
    out = gira(lambda t: [ob(6.0 - 2.0 * t, 2.5 - 1.2 * t, 2.9 - 1.2 * t, h=1.7, classe="person")], lambda t: 2.0, durata=2.0)
    assert any(o["stato"] in ("YIELDING", "EMERGENCY_BRAKE") for o in out)


def test_stop_line_ferma_poi_riparte():
    def v(t):
        return 2.0 if t < 2.0 else (0.0 if t < 5.0 else 1.0)
    out = gira(lambda t: [dict(d=max(0.5, 5.0 - 2.0 * min(t, 2.0)), xr0=-0.3, xr1=0.3, h=0.0, classe="stop line", fonte="stop")],
               v, durata=9.0)
    s = [o["stato"] for o in out]
    assert "YIELDING" in s and "stop_rispettato" in sum((o["regole"] for o in out), [])
    assert s[-1] in ("NORMAL_CRUISE", "RECOVERY", "CAUTIOUS")


def test_bassa_confidenza_piu_prudente():
    a = gira(lambda t: [], lambda t: 3.0, conf=1.0)[-1]
    b = gira(lambda t: [], lambda t: 3.0, conf=0.3)[-1]
    assert b["v_max"] < a["v_max"] and b["stato"] == "CAUTIOUS"


def test_bloccato_dopo_attesa():
    out = gira(lambda t: [ob(1.2, -0.3, 0.3, h=1.7, classe="person")], lambda t: 0.0, durata=8.0)
    assert out[-1]["stato"] == "BLOCKED" and out[-1]["segnala"]


def test_rate_sterzo():
    out = gira(lambda t: [ob(7.0 - 1.5 * t, -0.15, 0.15, h=0.15, classe=None)], lambda t: 1.5, durata=2.0)
    s = [o["sterzo_bias_deg"] for o in out]
    assert max(abs(b - a) for a, b in zip(s, s[1:])) <= P["rate"]["sterzo_dps"] * 0.1 + 1e-6


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_"):
            f(); n += 1; print("ok", k)
    print(f"{n} test verdi")
