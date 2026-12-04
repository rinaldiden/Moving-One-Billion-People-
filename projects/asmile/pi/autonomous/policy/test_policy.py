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
    # lo raggiungiamo da 14 m (vc 1,5 m/s) e poi resta a 8 m (vc ~0): prima con max(v, vc) era STOP (spazio frenata 8,7 m).
    # 8 m > rete del leader a 3 m/s (spazio emergenza 7,9 - 3^2/(2*3) = 6,4 m)
    out = gira(ciclista(lambda t: max(8.0, 14.0 - 1.5 * t)), lambda t: 3.0, durata=8.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out), [o["motivo"] for o in out if o["stato"] in ("STOP", "EMERGENZA")]
    assert out[-1]["allerta"] and "allerta_moto_concorde" in out[-1]["ombra"]


def test_ciclista_che_si_allontana_allerta():
    out = gira(ciclista(lambda t: 8.0 + 0.5 * t), lambda t: 3.0, durata=5.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out[25:])    # dopo traccia giovane (0,5 s) + rilascio (1 s)
    assert out[-1]["allerta"]


def test_ciclista_che_frena_si_agisce():
    # raggiunto da 14 m, a 8 m come noi fino a 4 s, poi si ferma di colpo: la distanza cala alla nostra velocita' -> si agisce
    out = gira(ciclista(lambda t: max(8.0, 14.0 - 1.5 * t) if t < 4.0 else max(0.3, 8.0 - 3.0 * (t - 4.0))), lambda t: 3.0, durata=6.0)
    assert all(o["stato"] in ("NORMALE", "CAUTO") for o in out[:40])
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out[40:])


def test_ciclista_troppo_vicino_rete():
    # va come noi ma a 5 m (< rete del leader 6,4 m a 3 m/s: se inchioda non ci fermiamo in tempo) -> si agisce
    out = gira(ciclista(lambda t: max(5.0, 11.0 - 1.5 * t)), lambda t: 3.0, durata=6.0)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_ciclista_che_viene_contro_si_agisce():
    out = gira(ciclista(lambda t: max(0.3, 14.0 - 6.0 * t)), lambda t: 3.0, durata=2.5)
    assert any(o["stato"] in ("STOP", "EMERGENZA") for o in out)


def test_muro_fermo_come_prima_anche_dietro_un_ciclista():
    # muro FERMO che si avvicina dietro un ciclista che va come noi a 8 m: il muro non viene nascosto dal ciclista
    out = gira(lambda t: [ob(8.0, -0.3, 0.3, h=1.6, classe="bicycle"), ob(max(0.3, 9.0 - 3.0 * t), -1.0, 1.0)],
               lambda t: 3.0, durata=3.0)
    assert any(o["stato"] in ("STOP", "EMERGENZA") and "statico" in o["motivo"] for o in out)


def _ciclista_che_rallenta(a_ob):
    # raggiunto da 16 m, a 10 m come noi (3 m/s) fino a 4 s, poi rallenta a a_ob (m/s2) fino a fermarsi. A 10 m c'e' margine
    # (rete del leader 6,4 m, spazio di frenata 8,7 m): se rallenta piano la frenata dolce arriva prima della rete
    def d(t):
        if t < 4.0:
            return max(10.0, 16.0 - 1.5 * t)
        tau = min(t - 4.0, 3.0 / a_ob)                    # lui rallenta finche' si ferma, noi restiamo a 3 m/s
        return max(0.3, 10.0 - 0.5 * a_ob * tau * tau - 3.0 * max(0.0, t - 4.0 - 3.0 / a_ob))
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


def test_giovane_maturo_niente_rilascio_di_colpo():
    # redteam 04/12: ciclista visto la prima volta a 8 m alla nostra velocita': da giovane si frena come prima; quando la traccia
    # matura la frenata in corso NON si rilascia subito (coerenza_tenere_s 1,5 s + rilascio 1 s), poi allerta
    out = gira(ciclista(lambda t: 8.0), lambda t: 3.0, durata=7.0)
    assert out[5]["stato"] in ("STOP", "EMERGENZA")
    assert all(o["stato"] in ("STOP", "EMERGENZA") for o in out[5:20]), [(o["t"], o["stato"]) for o in out[5:20]]
    assert out[-1]["stato"] in ("NORMALE", "CAUTO") and out[-1]["allerta"]


def test_traccia_giovane_come_prima():
    # v_chiusura: traccia di 0,3 s (< eta_min_s 0,5) o senza vc -> v_rel = max(v, vc), nessuna allerta
    o = dict(d=8.0, cat="bici", vc=0.0, eta_s=0.3)
    assert R.v_chiusura(o, 3.0, P) == (3.0, False)
    assert R.v_chiusura(dict(o, eta_s=1.0, vc=None), 3.0, P) == (3.0, False)
    assert R.v_chiusura(dict(o, eta_s=1.0), 3.0, P) == (0.0, True)
    assert R.v_chiusura(dict(o, eta_s=1.0, cat="statico_alto"), 3.0, P) == (3.0, False)   # fermi: come prima
    # traccia non credibile: "persona che si allontana" a 3 + 2,7 = 5,7 m/s -> logica di sempre (rigioco 04/12, 07:57 giro 17:13)
    assert R.v_chiusura(dict(o, eta_s=1.0, cat="vulnerabile", vc=-2.7), 3.0, P) == (3.0, False)


# ---------- redteam 04/12: inseguimento con LATENZA di attuazione e rumore a 3 Hz (da scratchpad/sim.py del redteam)
import copy, random   # noqa: E402


def politica_vecchia():
    """la policy senza moto relativo ne' frenata dosata (come prima del 04/12) per il confronto 'non peggio della vecchia'."""
    Q = copy.deepcopy(P); M = Q["moto_relativo"]
    M["categorie"] = []; M["dec_dolce_ms2"] = M["dec_emergenza_ms2"] = 99.0
    return Q


def insegui(PP, v0, gap0, vL, aL, t_br, classe="person", hz=15, rumore=0.0, durata=16.0, seme=1):
    """bici a v0 dietro un oggetto a gap0 che va a vL e da t_br rallenta a aL. La frenata arriva dopo la latenza del profilo
    (t_latenza_s 1,2-1,4 s) con la decelerazione voluta. -> True se urta (distanza <= 0,3 m)."""
    random.seed(seme)
    m, p = Mondo(PP), Policy(PP)
    x_noi, x_lui, v, vl, dt, t, a_app, t_cmd = 0.0, gap0, v0, vL, 1.0 / hz, 0.0, 0.0, None
    while t < durata:
        if t >= t_br:
            vl = max(0.0, vl - aL * dt)
        x_lui += vl * dt; gap = x_lui - x_noi
        bl = [dict(d=gap - 0.3 + random.gauss(0, rumore), xr0=-0.3, xr1=0.3, h=1.7 if classe == "person" else 1.5, classe=classe)]
        out = p.passo(t, m.aggiorna(t, v, bl))
        prof = PP["profili"]["emergenza" if out["stato"] == "EMERGENZA" else "frenata"]
        if out["stato"] in ("STOP", "EMERGENZA"):
            t_cmd = t if t_cmd is None else t_cmd
            if t - t_cmd >= prof["t"]:
                a_app = max(a_app, out["a_voluta"])
        else:
            t_cmd, a_app = None, 0.0
        v = max(0.0, v - a_app * dt); x_noi += v * dt
        if x_lui - x_noi <= 0.3:
            return True
        t += dt
    return False


def segui_sim(aL, v0=3.0, gap0=14.0, t_br=5.0, durata=25.0, classe="bicycle"):
    """come insegui (latenza dei profili), ma riporta: primo stato d'intervento, distanza minima dalla punta (d), d finale,
    velocita' finale. Il leader va a v0 e da t_br rallenta a aL fino a fermarsi."""
    m, p = Mondo(P), Policy(P)
    x_noi, x_lui, v, vl, dt, t, a_app, t_cmd, primo, dmin = 0.0, gap0, v0, v0, 1.0 / 15, 0.0, 0.0, None, None, 99.0
    while t < durata:
        if t >= t_br:
            vl = max(0.0, vl - aL * dt)
        x_lui += vl * dt; d = x_lui - x_noi - 0.3
        out = p.passo(t, m.aggiorna(t, v, [dict(d=d, xr0=-0.3, xr1=0.3, h=1.5, classe=classe)]))
        if primo is None and t > 2.0 and out["stato"] in ("STOP", "EMERGENZA"):
            primo = out["stato"]
        prof = P["profili"]["emergenza" if out["stato"] == "EMERGENZA" else "frenata"]
        if out["stato"] in ("STOP", "EMERGENZA"):
            t_cmd = t if t_cmd is None else t_cmd
            if t - t_cmd >= prof["t"]:
                a_app = out["a_voluta"] if out["v_obiettivo"] < v else 0.0     # segue: frena solo se e' piu' veloce di lui
        else:
            t_cmd, a_app = None, 0.0
        v = max(0.0, v - a_app * dt); x_noi += v * dt
        dmin = min(dmin, x_lui - x_noi - 0.3)
        t += dt
    return primo, round(dmin, 2), round(x_lui - x_noi - 0.3, 2), round(v, 2)


def test_seguire_leader_che_rallenta_piano():
    # Daniele 04/12: "la frenata di chi ci precede anche bassa, basta che sia rallentamento: da dietro dobbiamo seguire;
    # min 3 m quando ci fermiamo". Leader a 14 m che rallenta a 0,3 m/s2 fino a fermarsi: lo seguiamo (STOP dosato), mai sotto 3 m
    primo, dmin, dfin, vfin = segui_sim(0.3)
    assert primo == "STOP" and dmin >= 3.0 and vfin == 0.0, (primo, dmin, dfin, vfin)


def test_leader_che_si_ferma_ci_fermiamo_a_3_m():
    primo, dmin, dfin, vfin = segui_sim(1.0)
    assert primo in ("STOP", "EMERGENZA") and dmin >= 3.0 and vfin == 0.0, (primo, dmin, dfin, vfin)


def test_leader_che_inchioda_emergenza():
    primo, dmin, dfin, vfin = segui_sim(4.0)
    assert primo == "EMERGENZA" and dmin > 0.0, (primo, dmin, dfin, vfin)


def test_inseguimento_leader_che_frena_zero_urti():
    # griglia del redteam: persona 1-2,5 m/s, bici 3-7, auto 5-8; distanza 1-2,5 s (+1 m); il leader frena a 1, 3, 6 m/s2
    urti = []
    for classe, vs in (("person", (1.0, 1.5, 2.5)), ("bicycle", (3.0, 5.0, 7.0)), ("car", (5.0, 8.0))):
        for v in vs:
            for gf in (1.0, 1.5, 2.5):
                for aL in (1.0, 3.0, 6.0):
                    if insegui(P, v, max(2.5, v * gf + 1), v, aL, 5.0, classe):
                        urti.append((classe, v, gf, aL))
    assert not urti, urti


def test_persona_ferma_rumore_3hz_non_peggio_della_vecchia():
    # oggetto FERMO, distanza rumorosa 1-1,5 m a 3 Hz: il vc falso non deve dare 'va come noi' (redteam: 6/40 e 12/40 urti)
    vecchia = politica_vecchia()
    for sigma in (1.0, 1.5):
        n = sum(insegui(P, 3.0, 16.0, 0.0, 0.0, 99.0, "person", hz=3, rumore=sigma, seme=s) for s in range(40))
        o = sum(insegui(vecchia, 3.0, 16.0, 0.0, 0.0, 99.0, "person", hz=3, rumore=sigma, seme=s) for s in range(40))
        assert n <= o, (sigma, n, o)


# ---------- Daniele 04/12 passaggi stretti: "rallenta e si centra. se non ci sta si ferma"
def varco(larg, centro=0.0, d=3.0):
    """due muri (fermi, a d m, nella zona 1,5-4 m) che lasciano un varco largo larg centrato a 'centro' (m, + = destra)."""
    return lambda t: [ob(d, -3.0, centro - larg / 2), ob(d, centro + larg / 2, 3.0)]


def test_varco_105_stop():
    out = gira(varco(1.05), lambda t: 2.0, durata=3.0)
    assert any(o["stato"] == "STOP" and "stretto della bici" in o["motivo"] for o in out)


def test_varco_120_rallenta_e_centra():
    out = gira(varco(1.20, centro=0.04), lambda t: 2.8, durata=3.0)
    assert all(o["stato"] not in ("STOP", "EMERGENZA") for o in out), [o["motivo"] for o in out if o["stato"] in ("STOP", "EMERGENZA")]
    assert out[-1]["stato"] == "CAUTO" and "passaggio_stretto" in out[-1]["motivo"] and out[-1]["v_max"] <= 2.2
    assert abs(out[-1]["sterzo_offset_m"] - 0.04) < 1e-6 and out[-1]["sterzo_bias_deg"] == 0.0     # solo registrato


def test_varco_140_normale():
    # >= 1,30 come sempre: niente STOP ne' 'passaggio stretto' (i muri alti a lato danno CAUTO 'angolo_cieco', regola 5 di sempre)
    out = gira(varco(1.40), lambda t: 2.8, durata=3.0)
    assert all(o["stato"] not in ("STOP", "EMERGENZA") and "passaggio_stretto" not in o["motivo"] for o in out)
    assert out[-1]["sterzo_offset_m"] is None


def passa_varco(larg, v0, durata=30.0):
    """redteam 04/12 (varco3): pareti lunghe 6 m (da 8 a 14 m) che lasciano un varco largo larg; la bici va a v0 (al massimo
    v_max della policy), frena a 1,1 m/s2 se STOP/EMERGENZA. -> (passata, stati visti)."""
    m, p = Mondo(P), Policy(P); v, x, stati = v0, 0.0, set()
    for i in range(int(durata * 15)):
        t = i / 15.0; bl = []
        if x < 14.0 and 14.0 - x > 0.5:
            dn = max(8.0 - x, 0.5)
            bl = [ob(dn, -3.0, -larg / 2, h=1.8), ob(dn, larg / 2, 3.0, h=1.8)]
        o = p.passo(t, m.aggiorna(t, v, bl)); stati.add(o["stato"])
        v = max(0.0, v - 1.1 / 15) if o["stato"] in ("STOP", "EMERGENZA") else min(v0, v + 0.5 / 15, o["v_max"])
        x += v / 15
        if x > 14.0:
            return True, stati
    return False, stati


def test_varco_lungo_si_passa_rallentando_105_stop():
    # Daniele 04/12 "rallenta e si centra. se non ci sta si ferma": pareti viste anche oltre 4 m e dentro il varco
    for larg in (1.15, 1.20, 1.28):
        for v0 in (1.0, 1.5, 2.0, 2.5):
            ok, st = passa_varco(larg, v0)
            assert ok and not st & {"STOP", "EMERGENZA"}, (larg, v0, st)
    ok, st = passa_varco(1.05, 2.0)
    assert not ok and "STOP" in st


def test_fermata_dietro_chi_si_ferma_almeno_3_m_con_rumore():
    # FIRMATO Daniele 04/12: min 3 m dalla punta quando ci fermiamo dietro chi si muove (rumore 0,1 m, latenza dei profili)
    peggio = 99.0
    for v, cl in ((1.5, "person"), (3.0, "bicycle"), (5.0, "bicycle")):
        for aL in (0.3, 1.0, 4.0):
            for seme in range(3):
                random.seed(seme)
                m, p = Mondo(P), Policy(P)
                xn, xl, vv, vl, t, a_app, tc = 0.0, v * 1.5 + 3.0, v, v, 0.0, 0.0, None
                while t < 30.0:
                    if t >= 4.0:
                        vl = max(0.0, vl - aL / 15)
                    xl += vl / 15
                    o = p.passo(t, m.aggiorna(t, vv, [dict(d=xl - xn - 0.3 + random.gauss(0, 0.1), xr0=-0.3, xr1=0.3, h=1.6, classe=cl)]))
                    if o["stato"] in ("STOP", "EMERGENZA"):
                        pr = P["profili"]["emergenza" if o["stato"] == "EMERGENZA" else "frenata"]
                        tc = t if tc is None else tc
                        if t - tc >= pr["t"]:
                            a_app = max(a_app, o["a_voluta"])
                        if 0.05 < vv <= o["v_obiettivo"] + 0.05 and o["v_obiettivo"] > 0.1:
                            a_app = 0.0
                    else:
                        tc, a_app = None, 0.0
                    vv = max(0.0, vv - a_app / 15); xn += vv / 15
                    peggio = min(peggio, xl - xn - 0.3); t += 1 / 15
    assert peggio >= 3.0, peggio


def test_persona_come_noi_al_bordo_dei_3_m_niente_sfarfallio():
    # redteam 04/12: persona a 1,5 m/s a 6,25 m, rumore 0,3 m: dopo l'avvio al massimo 1 ingresso in STOP/EMERGENZA per giro
    for seme in range(10):
        random.seed(seme)
        m, p, prima, entrate = Mondo(P), Policy(P), "NORMALE", 0
        for i in range(300):
            t = i / 15.0
            o = p.passo(t, m.aggiorna(t, 1.5, [dict(d=6.25 + random.gauss(0, 0.3), xr0=-0.3, xr1=0.3, h=1.6, classe="person")]))
            if t > 1.0 and o["stato"] in ("STOP", "EMERGENZA") and prima not in ("STOP", "EMERGENZA"):
                entrate += 1
            prima = o["stato"]
        assert entrate <= 1, (seme, entrate)


def test_niente_sterzo():
    out = gira(lambda t: [ob(7.0 - 1.5 * t, -0.15, 0.15, h=0.15, classe=None)], lambda t: 1.5, durata=2.0)
    assert all(o["sterzo_bias_deg"] == 0.0 for o in out)


if __name__ == "__main__":
    n = 0
    for k, f in sorted(globals().items()):
        if k.startswith("test_"):
            f(); n += 1; print("ok", k)
    print(f"{n} test verdi")
