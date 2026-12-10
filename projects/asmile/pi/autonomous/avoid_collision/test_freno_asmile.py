"""FRENO DI ASMILE (10/12): richieste di Asmile prioritarie, interruttore unico /data/asmile_comanda_ok, limite di velocita'
secondario a 20 km/h con il suo file d'ombra, e il registro di chi ha vinto. Anello chiuso con la bici simulata del limiter.
Dalla cartella projects/asmile:  /usr/bin/python3 -m pytest pi/autonomous/avoid_collision/test_freno_asmile.py -q"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from speed_limiter_v3.scenari import nuovo          # noqa: E402
from speed_limiter_v3.controllo import carica_soglie  # noqa: E402

CFG = carica_soglie()


def richiesta_v1(dec, v):
    """COPIA IDENTICA di asmile/guida.py richiesta_v1 di Asmile v1.2.1 (~/asmile_rilasci/asmile-v1.2.1, oggi sul Pi #001; nel repo
    guida.py non ce l'ha ancora). Se cambia in Asmile, va cambiata qui."""
    az = dec.get("azione")
    a = dec.get("decel") or 0.0
    if az == "emergenza":
        return dict(livello="emergenza", v_obiettivo=0.0, a_voluta=max(a, 1.5), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    if az in ("frena_dolce", "stop_linea"):
        return dict(livello="frenata", v_obiettivo=0.0, a_voluta=max(a, 0.5), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    if az == "rallenta":
        return dict(livello="frenata", v_obiettivo=max(0.0, v - 1.4), a_voluta=max(a, 0.3), motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))
    return dict(livello=None, v_obiettivo=None, a_voluta=None, motivo_v1=dec.get("motivo"), regola_v1=dec.get("regola"))


def msg_asmile(azione, v, seq=1, decel=None):
    """messaggio come lo scrive Asmile v1.2.1 (guida.py: msg base + richiesta_v1)."""
    m = dict(seq=seq, t_ms=123456 + seq, f=seq, comanda=True, v=round(v, 3), ritardo_s=0.15, d=3.0, motivo="prova",
             cieco=False, fonte="asmile_v1_2", chi="asmile")
    m.update(richiesta_v1(dict(azione=azione, decel=decel, motivo="prova", regola="T"), v))
    return m


def giro(msg_fn, tmp_path, v0_kmh=12.0, durata_s=8.0, pend=0.04, comanda_ok=True, limite_ombra=False, togli_ok_a=None):
    ok, lo = tmp_path / "asmile_comanda_ok", tmp_path / "limite_velocita_ombra"
    if comanda_ok:
        ok.write_text("prova")
    if limite_ombra:
        lo.write_text("prova")
    cfg, servo, ctl, b = nuovo(CFG, v0_kmh=v0_kmh, pendenza_ms2=pend, resistenza=0.02)
    ctl.file_comanda_ok, ctl.file_limite_ombra = str(ok), str(lo)
    out, seq = [], 0
    for _ in range(int(durata_s / 0.02)):
        if togli_ok_a is not None and b.t >= togli_ok_a and ok.exists():
            ok.unlink()
        servo.t = b.t
        c = b.campione()
        m = msg_fn(b.t, b.v, seq)
        seq += 1
        if m is not None:
            c.avoid = dict(m, t_mono=b.t)
        r = ctl.passo(c)
        r["v_vera"], r["ang_servo"] = b.v, servo.angolo
        out.append(r)
        b.passo(0.02, servo.angolo)
    return out


def test_formato_asmile_emergenza():
    m = msg_asmile("emergenza", 3.0)
    assert m["livello"] == "emergenza" and m["v_obiettivo"] == 0.0 and m["a_voluta"] >= 1.5 and m["comanda"] is True


def test_emergenza_di_asmile_frena_fino_a_fermo_e_vince(tmp_path):
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if t > 1.0 else msg_asmile(None, v, s), tmp_path)
    assert max(x["angolo"] for x in r) <= 50.0
    assert min(x["v_vera"] for x in r) < 0.1                       # regola ferrea: fino a 0,1 km/h
    on = [x for x in r if x["av_applicato"]]
    assert on and all(x["vince"] in ("asmile", "anti_impuntata") for x in on)
    # prepara: a 25 gradi in ~0,5 s (50 gradi/s), poi chiude a 16,7 gradi/s: come la VALIDA 25/11
    t25 = next(x["t"] for x in r if x["angolo"] >= 24.9)
    assert t25 - 1.0 <= 0.62
    # per allinearsi al registro di Asmile: seq, t_ms, v_obiettivo, a_voluta, regola nel registro del limiter
    assert all(x["av_seq"] is not None and x["av_t_ms"] is not None and x["av_regola"] == "T" for x in on)


def test_senza_interruttore_asmile_non_frena(tmp_path):
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if t > 1.0 else None, tmp_path, comanda_ok=False)
    assert max(x["angolo"] for x in r) == 0.0
    assert any(x["av_req"] == "emergenza" for x in r)               # registrata (cosa avrebbe fatto)
    assert not any(x["av_applicato"] for x in r) and all(x["av_comanda_ok"] is False for x in r if x["av_vivo"])


def test_togliere_interruttore_a_meta_rilascia(tmp_path):
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if t > 1.0 else None, tmp_path, v0_kmh=12.0, pend=0.04,
             togli_ok_a=1.6, durata_s=6.0)
    a16 = max(x["angolo"] for x in r if x["t"] < 1.6)
    assert a16 >= 24.0
    dopo = [x for x in r if x["t"] >= 1.6 + 0.5 + 0.04]             # file riletto entro 0,5 s
    assert not any(x["av_applicato"] for x in dopo)
    assert r[-1]["angolo"] == 0.0


def test_ridondanza_non_scatta_se_interruttore_tolto(tmp_path):
    r = giro(lambda t, v, s: msg_asmile(None, v, s) if t < 2.0 else None, tmp_path, v0_kmh=8.0, comanda_ok=False, durata_s=6.0)
    assert not any(x["av_applicato"] for x in r) and max(x["angolo"] for x in r) == 0.0


def test_limite_20_non_frena_a_15(tmp_path):
    r = giro(lambda t, v, s: None, tmp_path, v0_kmh=15.0, pend=0.0, durata_s=6.0)
    assert max(x["angolo"] for x in r) == 0.0 and all(x["vince"] == "nessuno" for x in r)


def test_limite_20_in_discesa_tiene_attorno_a_20(tmp_path):
    r = giro(lambda t, v, s: None, tmp_path, v0_kmh=17.0, pend=0.6, durata_s=60.0)
    assert any(x["vince"] == "limite" for x in r)
    v_fine = [x["v_vera"] * 3.6 for x in r if x["t"] > 30.0]
    assert max(v_fine) <= 21.5, max(v_fine)
    assert max(x["angolo"] for x in r) <= 50.0


def test_limite_in_ombra_calcola_ma_non_frena(tmp_path):
    r = giro(lambda t, v, s: None, tmp_path, v0_kmh=17.0, pend=0.6, durata_s=30.0, limite_ombra=True)
    assert max(x["angolo"] for x in r) == 0.0
    assert any(x["lim_target"] > 0 for x in r) and all(x["lim_ombra"] for x in r)


def test_limite_in_ombra_asmile_frena_lo_stesso(tmp_path):
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if t > 1.0 else None, tmp_path, limite_ombra=True)
    assert max(x["angolo"] for x in r) >= 25.0 and min(x["v_vera"] for x in r) < 0.1


def test_asmile_e_limite_insieme_vince_il_piu_forte(tmp_path):
    # sopra i 20 in discesa e Asmile chiede emergenza: target = max, registro dice asmile quando il suo target e' il piu' alto
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if t > 8.0 else None, tmp_path, v0_kmh=21.0, pend=0.6, durata_s=16.0)
    prima = [x for x in r if 3.0 < x["t"] < 8.0]
    assert any(x["vince"] == "limite" for x in prima)
    assert any(x["vince"] == "asmile" for x in r if x["t"] > 8.0)
    assert min(x["v_vera"] for x in r if x["t"] > 8.0) < 0.1


def _buco(t0, durata):
    """emergenza da t=1, poi Asmile tace per `durata` s da t0 (lento/muto), poi torna."""
    return lambda t, v, s: None if t0 <= t < t0 + durata else (msg_asmile("emergenza", v, s) if t > 1.0 else None)


def test_asmile_muto_0_6_s_a_meta_frenata_tiene_l_angolo(tmp_path):
    """asmile-sicurezza 10/12: un buco di 0,6 s (> battito 0,5) a meta' frenata NON deve rilasciare."""
    r = giro(_buco(1.8, 0.6), tmp_path, v0_kmh=20.0, durata_s=10.0)
    a0 = next(x["angolo"] for x in r if x["t"] >= 1.8)
    nel_buco = [x for x in r if 1.8 <= x["t"] < 2.4]
    assert a0 >= 24.0
    assert min(x["angolo"] for x in nel_buco) >= a0 - 1e-6           # tenuto: niente rilascio
    assert all(x["av_applicato"] for x in nel_buco)
    assert any(x["av_req"] == "muto_tieni" for x in nel_buco)
    assert min(x["v_vera"] for x in r) < 0.1                         # poi Asmile torna e la frenata finisce


def test_asmile_muto_1_2_s_a_meta_frenata_tiene_poi_visione_persa(tmp_path):
    r = giro(_buco(1.8, 1.2), tmp_path, v0_kmh=20.0, durata_s=10.0)
    a0 = next(x["angolo"] for x in r if x["t"] >= 1.8)
    tenuta = [x for x in r if 1.8 <= x["t"] < 2.78]                  # battito 0,5 + visione_persa_dopo 0,5 (meno un ciclo)
    dopo = [x for x in r if 2.82 <= x["t"] < 3.0]
    assert min(x["angolo"] for x in tenuta) >= a0 - 1e-6
    assert all(x["av_applicato"] for x in tenuta + dopo)
    assert all(x["av_req"] in ("visione_persa", "muto_continua_emergenza") for x in dopo)
    assert min(x["angolo"] for x in r if 1.8 <= x["t"] < 3.0) >= 24.0  # mai rilasciato durante il buco
    assert min(x["v_vera"] for x in r) < 0.1


def test_asmile_muto_sotto_passo_d_uomo_continua_l_ultima_richiesta(tmp_path):
    """bici gia' sotto visione_persa_v_max (1,5 m/s) quando Asmile tace a meta' emergenza: continua fino a fermo."""
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if 1.0 < t < 1.6 else None, tmp_path, v0_kmh=5.0, durata_s=8.0)
    assert any(x["av_req"] == "muto_continua_emergenza" and x["av_applicato"] for x in r)
    assert min(x["v_vera"] for x in r) < 0.1


def test_muto_e_interruttore_tolto_rilascia(tmp_path):
    r = giro(lambda t, v, s: msg_asmile("emergenza", v, s) if 1.0 < t < 1.8 else None, tmp_path, v0_kmh=12.0,
             togli_ok_a=1.9, durata_s=6.0)
    assert not any(x["av_applicato"] for x in r if x["t"] >= 1.9 + 0.5 + 0.04)
    assert r[-1]["angolo"] == 0.0
