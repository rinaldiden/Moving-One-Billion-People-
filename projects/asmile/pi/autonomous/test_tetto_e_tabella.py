"""Tetto unico 15 km/h e tabella di frenata emergenza (Daniele 23/12, vai 2.a). Test dal rapporto fonderia/messa_a_terra_20261223/sicurezza_15kmh.
Senza la correzione falliscono: tabella emergenza (15 km/h = 10,03 m contro 12,53 della formula a t=1,4), manca il tetto
unico, limiter a 20 e policy NORMALE a 99 m/s. Due test sono xfail dichiarati (non inventare numeri): portata stereo (P12 non misurata)
e modulo asmile_uscita (non richiesto in questo giro).
Solo lettura dei file. Nessun hardware."""
import json, math, os, pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
A = pathlib.Path(os.environ.get("ASMILE_DIR") or pathlib.Path(__file__).resolve().parents[2])  # questo file sta in pi/autonomous/
CFG = A / "config"
def J(n): return json.loads((CFG / n).read_text())

def spazio(kmh, t, a, c):
    v = kmh / 3.6
    return v * t + v * v / (2 * a) + c

def test_tabella_uguale_formula():
    s = J("soglie_attuazione_001.json")["profili_frenata"]
    for nome in ("frenata", "emergenza"):
        p = s[nome]
        for k, dichiarato in p["spazio_arresto_m_per_kmh"].items():
            atteso = spazio(float(k), p["t_latenza_s"], p["decel_ms2"], p["cuscinetto_m"])
            assert math.isclose(dichiarato, atteso, abs_tol=0.05), (nome, k, dichiarato, round(atteso, 2))

def test_un_solo_tetto_letto_da_limiter_e_policy():
    s = J("soglie_attuazione_001.json")
    assert "tetto_autonomo_kmh" in s, "manca il valore unico del tetto in soglie_attuazione_001.json"
    tetto = s["tetto_autonomo_kmh"]
    lim = J("soglie_speed_limiter_v3.json")
    assert lim["velocita"]["v_max_kmh"] <= tetto, ("limiter oltre il tetto", lim["velocita"]["v_max_kmh"], tetto)
    pol = J("policy_001.json")["stati"]["NORMALE"]["v_max_ms"]
    assert pol * 3.6 <= tetto + 0.01, ("policy NORMALE senza tetto", pol, tetto)

def test_limiter_derivato_dal_tetto():
    tetto = J("soglie_attuazione_001.json")["tetto_autonomo_kmh"]
    v = J("soglie_speed_limiter_v3.json")["velocita"]
    assert v["v_max_kmh"] == tetto and math.isclose(v["zona_inizio_kmh"], tetto - 1.5)
    r = J("soglie_speed_limiter_v3.json")["regolatore"]["v_obiettivo_kmh"]
    assert v["zona_inizio_kmh"] < r < v["v_max_kmh"]

def test_policy_carica_non_supera_il_tetto():
    from policy.parametri import carica
    tetto = J("soglie_attuazione_001.json")["tetto_autonomo_kmh"]
    P = carica("asmile-001")
    assert all(st["v_max_ms"] * 3.6 <= tetto + 0.01 for st in P["stati"].values())

@pytest.mark.xfail(strict=True, reason="P12 portata stereo 8/12/16 m NON misurata: nessun numero inventato")
def test_tetto_non_oltre_la_portata_di_frenata():
    s = J("soglie_attuazione_001.json")
    tetto = s["tetto_autonomo_kmh"]
    em = s["profili_frenata"]["emergenza"]
    portata = J("soglie_attuazione_001.json").get("portata_stereo_affidabile_m")
    assert portata is not None, "portata stereo affidabile non dichiarata (misura a 8/12/16 m)"
    serve = spazio(tetto + 0.5, em["t_latenza_s"], em["decel_ms2"], em["cuscinetto_m"]) + (tetto + 0.5) / 3.6 * 0.3
    assert portata >= serve, (portata, serve)

@pytest.mark.xfail(strict=True, reason="asmile_uscita non esiste: fuori dal vai 23/12 (tabella+tetto)")
def test_uscita_bloccata_se_limiter_non_attivo():
    # contratto: lo script/servizio di "uscita" legge lo stato ATTIVO/OMBRA e lo SCRIVE nel log; ombra o assente = uscita no
    import importlib
    m = importlib.import_module("asmile_uscita")  # nome proposto; fallisce finche' non esiste
    assert m.puo_uscire_da_solo(stato="ombra") is False
    assert m.puo_uscire_da_solo(stato=None) is False
    assert m.puo_uscire_da_solo(stato="attivo", battito_ok=False) is False
    assert m.puo_uscire_da_solo(stato="attivo", battito_ok=True) is True
