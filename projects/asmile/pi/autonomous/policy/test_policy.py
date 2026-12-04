#!/usr/bin/env python3
"""test_policy.py — regole pure + state machine ridotta al freno (02/12). Gira con pytest o da solo:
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
    assert abs(larg - 1.7) < 1e-6 and abs(msx - 0.15) < 1e-6 and abs(mdx - 0.25) < 1e-6   # corridoio 1,30 (04/12)
    assert R.bias_margini(msx, mdx, P) > 0                              # muro piu' vicino a sinistra -> verso destra


def test_scanso_basso_si_alto_no():
    sasso = dict(d=4.0, xr0=-0.2, xr1=0.2, cat="statico_basso")
    assert R.scanso(sasso, [sasso], 0.65, P) is not None
    muro = dict(d=4.0, xr0=-2.0, xr1=2.0, cat="statico_alto")
    assert R.scanso(muro, [muro], 0.65, P) is None
    persona = dict(d=4.0, xr0=-0.2, xr1=0.2, cat="vulnerabile")
    assert R.scanso(persona, [persona], 0.65, P) is None


# ---------- state machine (ridotta al freno, 02/12: NORMALE, CAUTO, STOP, EMERGENZA)
def avvicina(d0, v):
    """muro FERMO a d0 con la bici che va a v: la distanza cala davvero."""
    return lambda t: [ob(max(0.3, d0 - v * t))]


def test_strada_libera_normale():
    out = gira(lambda t: [], lambda t: 3.0)
    assert all(o["stato"] == "NORMALE" for o in out)


def test_muro_emergenza_e_mai_rilascio_finche_ce():
    out = gira(avvicina(6.0, 2.5), lambda t: 2.5, durata=3.0)
    st = [o["stato"] for o in out]
    assert "EMERGENZA" in st
    i = st.index("EMERGENZA")
    assert all(s == "EMERGENZA" for s in st[i:])


def test_regola_ferrea_a_passo_lentissimo():
    # 0,05 m/s (0,18 km/h) verso un muro: a 1,0 m si frena (STOP o EMERGENZA, v_obiettivo 0); a 0,5 m EMERGENZA
    out = gira(avvicina(1.0, 0.05), lambda t: 0.05, durata=1.5)
    assert out[-1]["stato"] in ("STOP", "EMERGENZA") and out[-1]["v_obiettivo"] == 0.0
    out = gira(avvicina(0.55, 0.05), lambda t: 0.05, durata=1.5)
    assert out[-1]["stato"] == "EMERGENZA"


def test_muro_in_curva_per_un_attimo_non_frena():
    # Daniele 02/12: il muro entra nel corridoio per 0,3 s (curva) -> niente STOP/EMERGENZA
    out = gira(lambda t: [ob(2.5 - 2.0 * (t - 1.0))] if 1.0 <= t < 1.3 else [], lambda t: 2.0, durata=3.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out)


def test_muro_che_non_si_avvicina_non_frena():
    # muro fermo a 2 m visto sempre ma la distanza non cala (bici ferma o che lo costeggia): niente frenata
    out = gira(lambda t: [ob(2.0)], lambda t: 1.0, durata=3.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out)


def test_persona_ferma_davanti_frena_anche_se_non_si_avvicina_lei():
    # una persona (non un muro) conta appena confermata: la stereo la vede a 2 m, la bici va a 2 m/s
    out = gira(lambda t: [ob(max(0.3, 3.0 - 2.0 * t), h=1.7, classe="person")], lambda t: 2.0, durata=1.5)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_fantasma_un_fotogramma_non_frena():
    out = gira(lambda t: [ob(3.0, classe="person", h=1.7)] if abs(t - 1.0) < 0.05 else [], lambda t: 2.5, durata=2.0)
    assert all(o["stato"] not in ("EMERGENZA", "STOP") for o in out)


def test_persona_a_lato_margine_piu_largo():
    # regola 3: un palo a 0,80 m dal centro non e' "dentro" (mezzo corridoio 0,65), una persona si' (0,65 + 0,30)
    palo = gira(lambda t: [ob(max(0.3, 6.0 - 2.0 * t), 0.80, 0.90, h=1.5, classe="pole")], lambda t: 2.0, durata=2.5)
    pers = gira(lambda t: [ob(max(0.3, 6.0 - 2.0 * t), 0.80, 0.90, h=1.7, classe="person")], lambda t: 2.0, durata=2.5)
    assert all(o["stato"] not in ("STOP", "EMERGENZA") for o in palo)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in pers)


def test_persona_che_attraversa_stop():
    out = gira(lambda t: [ob(6.0 - 2.0 * t, 2.5 - 1.2 * t, 2.9 - 1.2 * t, h=1.7, classe="person")], lambda t: 2.0, durata=2.0)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_bassa_confidenza_rallenta_non_ferma():
    a = gira(lambda t: [], lambda t: 3.0, conf=1.0)[-1]
    b = gira(lambda t: [], lambda t: 3.0, conf=0.3)[-1]
    assert b["v_max"] < a["v_max"] and b["stato"] == "CAUTO" and b["v_obiettivo"] > 0


def test_fermo_davanti_tiene():
    def v(t):
        return max(0.0, 2.0 - 2.0 * t)
    out = gira(lambda t: [ob(1.5, h=1.7, classe="person")], v, durata=4.0)
    assert out[-1]["stato"] in ("STOP", "EMERGENZA") and out[-1]["v_obiettivo"] == 0.0


def test_stop_line_solo_registrata():
    out = gira(lambda t: [dict(d=max(0.5, 5.0 - 2.0 * t), xr0=-0.3, xr1=0.3, h=0.0, classe="stop line", fonte="stop")],
               lambda t: 2.0, durata=2.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out) and any("stop_line" in o["ombra"] for o in out)


def test_fermo_in_emergenza_un_fotogramma_vuoto_non_riparte():
    # redteam 02/12: fermi in EMERGENZA davanti al muro, la stereo perde l'ostacolo per un fotogramma -> si resta fermi
    def scena(t):
        if t < 2.2:
            return [ob(max(0.6, 2.0 - 1.0 * t))]
        return [] if abs(t - 3.0) < 0.05 else [ob(0.6)]
    out = gira(scena, lambda t: max(0.0, 1.0 - 1.0 * t), durata=5.0)
    st = [o["stato"] for o in out]
    i = next(k for k, s_ in enumerate(st) if s_ in ("STOP", "EMERGENZA"))
    assert all(s_ in ("STOP", "EMERGENZA") for s_ in st[i:]), st[i:]


# ---------- REGOLA Daniele 04/12 (R3 generalizzata): va come noi o si allontana -> ALLERTA, nessuna azione
def ciclista(d_di_t, x0=-0.3, x1=0.3):
    return lambda t: [ob(d_di_t(t), x0, x1, h=1.6, classe="bicycle")]


def test_ciclista_davanti_alla_nostra_velocita_allerta():
    # lo raggiungiamo da 12 m (vc 1,5 m/s) e poi resta a 6 m (vc ~0): prima con max(v, vc) era STOP (spazio frenata 8,7 m)
    out = gira(ciclista(lambda t: max(6.0, 12.0 - 1.5 * t)), lambda t: 3.0, durata=8.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out), [o["motivo"] for o in out if o["stato"] in ("STOP", "EMERGENZA")]
    assert out[-1]["allerta"] and "allerta_moto_concorde" in out[-1]["ombra"]


def test_ciclista_che_si_allontana_allerta():
    out = gira(ciclista(lambda t: 6.0 + 0.5 * t), lambda t: 3.0, durata=5.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out[25:])    # dopo traccia giovane (0,5 s) + rilascio (1 s)
    assert out[-1]["allerta"]


def test_ciclista_che_frena_si_agisce():
    # raggiunto da 12 m, a 6 m come noi fino a 4 s, poi si ferma di colpo: la distanza cala alla nostra velocita' -> si agisce
    out = gira(ciclista(lambda t: max(6.0, 12.0 - 1.5 * t) if t < 4.0 else max(0.3, 6.0 - 3.0 * (t - 4.0))), lambda t: 3.0, durata=6.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out[:40])
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out[40:])


def test_ciclista_troppo_vicino_rete():
    # va come noi ma a 1,5 m (< gap minimo 2 m, regola del secondo 3 m a 3 m/s): rete di sicurezza -> si agisce
    out = gira(ciclista(lambda t: 1.5), lambda t: 3.0, durata=3.0)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_ciclista_che_viene_contro_si_agisce():
    out = gira(ciclista(lambda t: max(0.3, 14.0 - 6.0 * t)), lambda t: 3.0, durata=2.5)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_muro_fermo_come_prima_anche_dietro_un_ciclista():
    # muro FERMO a 8 m che si avvicina dietro un ciclista che va come noi a 4 m: il muro non viene nascosto dal ciclista
    out = gira(lambda t: [ob(4.0, -0.3, 0.3, h=1.6, classe="bicycle"), ob(max(0.3, 9.0 - 3.0 * t), -1.0, 1.0)],
               lambda t: 3.0, durata=3.0)
    assert any(o["stato"] in ("STOP", "EMERGENZA") and "statico" in o["motivo"] for o in out)


def _ciclista_che_rallenta(a_ob):
    # raggiunto da 12 m, a 6 m come noi (3 m/s) fino a 4 s, poi rallenta a a_ob (m/s2) fino a fermarsi
    def d(t):
        if t < 4.0:
            return max(6.0, 12.0 - 1.5 * t)
        tau = min(t - 4.0, 3.0 / a_ob)                    # lui rallenta finche' si ferma, noi restiamo a 3 m/s
        return max(0.3, 6.0 - 0.5 * a_ob * tau * tau - 3.0 * max(0.0, t - 4.0 - 3.0 / a_ob))
    return gira(ciclista(d), lambda t: 3.0, durata=7.0)


def primo_intervento(out):
    return next((o["stato"] for o in out if o["stato"] in ("STOP", "EMERGENZA")), None)


def test_ciclista_rallenta_piano_frenata_dolce():
    # Daniele 04/12: frenata dritta DOLCE se chi ci precede decelera poco (0,9 m/s2 >= dec_dolce 0,8)
    out = _ciclista_che_rallenta(0.9)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out[:40])
    assert primo_intervento(out[40:]) == "STOP", [o["motivo"] for o in out[40:55]]


def test_ciclista_inchioda_emergenza():
    out = _ciclista_che_rallenta(3.0)
    assert primo_intervento(out[40:]) == "EMERGENZA", [o["motivo"] for o in out[40:55]]


def test_traccia_giovane_come_prima():
    # v_chiusura: traccia di 0,3 s (< eta_min_s 0,5) o senza vc -> v_rel = max(v, vc), nessuna allerta
    o = dict(d=6.0, cat="bici", vc=0.0, eta_s=0.3)
    assert R.v_chiusura(o, 3.0, P) == (3.0, False)
    assert R.v_chiusura(dict(o, eta_s=1.0, vc=None), 3.0, P) == (3.0, False)
    assert R.v_chiusura(dict(o, eta_s=1.0), 3.0, P) == (0.0, True)
    assert R.v_chiusura(dict(o, eta_s=1.0, cat="statico_alto"), 3.0, P) == (3.0, False)   # fermi: come prima
    # traccia non credibile: "persona che si allontana" a 3 + 2,7 = 5,7 m/s -> logica di sempre (rigioco 04/12, 07:57 giro 17:13)
    assert R.v_chiusura(dict(o, eta_s=1.0, cat="vulnerabile", vc=-2.7), 3.0, P) == (3.0, False)


def test_niente_sterzo():
    out = gira(lambda t: [ob(7.0 - 1.5 * t, -0.15, 0.15, h=0.15, classe=None)], lambda t: 1.5, durata=2.0)
    assert all(o["sterzo_bias_deg"] == 0.0 for o in out)


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_"):
            f(); n += 1; print("ok", k)
    print(f"{n} test verdi")
