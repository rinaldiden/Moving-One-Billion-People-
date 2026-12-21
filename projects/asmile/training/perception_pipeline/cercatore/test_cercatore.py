#!/usr/bin/env python3
"""test_cercatore.py — il cercatore deve TROVARE l'albero del giro 21/12 10:03 (~386 s) e NON riproporre la strada come nuova.

Uso: ~/.asmile_depth_venv/bin/python -m pytest training/perception_pipeline/cercatore/test_cercatore.py -q
     (o direttamente: python test_cercatore.py). I test sul giro vero si saltano se i dati (locali, mai su git) non ci sono.
"""
import json, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import cercatore as C          # noqa: E402
import validate as V           # noqa: E402

SESS = "session_20261221_100308"
OUT = os.path.join(C.OUT, SESS)


def _salta(msg):
    try:
        import pytest
        pytest.skip(msg)
    except ImportError:
        print("SALTATO:", msg)
        raise _Saltato()


class _Saltato(Exception):
    pass


# ------------------------------------------------------------------ casi costruiti (girano sempre)
def test_strada_molto_bene_e_cella_scarsa_no():
    assert C.stato_cella(1000, 980, 0.9, 43)[0] == "molto_bene"
    assert C.stato_cella(100, 60, 0.0, 43)[0] != "molto_bene"
    assert C.stato_cella(10, 10, 1.0, 43)[0] != "molto_bene"            # pochi dati: mai molto bene
    assert C.stato_cella(1000, 980, 0.1, 0)[0] != "molto_bene"           # persona: conta anche il caso peggiore


def test_equivalenze():
    assert C.GR[49] == C.GR[50]                                          # edifici = muri
    assert C.GR[43] == C.GR[44] == C.GR[54]                              # strada = strisce = linee
    assert C.GR[45] != C.GR[43] and C.GR[46] != C.GR[45]                 # marciapiede != strada, cordolo != marciapiede


def test_S_oggetto_dentro_libero():
    rec = [dict(cosa="campione", t_ms=1000 + 200 * k, motivo="libero", a_voluta=None,
                oggetti=[dict(classe="ostacolo", zona="dentro", d=2.0 - 0.3 * k, xr0=-0.2, xr1=0.2, h=1.5, fonte="sfondo")])
           for k in range(5)]
    T = list(range(0, 3000, 20)); Vv = [3.5] * len(T)
    c = C.rileva_S("finta", rec, 0, T, Vv, [])
    assert len(c) == 1 and c[0]["tipo"] == "S" and c[0]["livello"] == "P1" and c[0]["d_min_m"] < 1.0


def test_validate_rifiuta_t_wall_e_percorsi():
    soglie = C.SOGLIE; ok = set(C.CLASSI)
    buona = dict(id="seg_x", stato="nuovo", prove=[dict(sessione="s", fotogramma=1, t_video_s=1.0)], storia=[])
    assert V.controlla([buona], soglie, ok) == []
    assert V.controlla([dict(buona, t_wall=123.0)], soglie, ok)
    assert V.controlla([dict(buona, prove=[dict(sessione="s", fotogramma=1, t_video_s=1.0, nota="/Users/x/f.jpg")])], soglie, ok)
    assert V.controlla([dict(buona, stato="molto_bene", misura=dict(n=5, ok=5, wilson_basso=0.95, versione_asmile="a",
                                                                    sessioni=["s"]))], soglie, ok)


# ------------------------------------------------------------------ giro vero 21/12 10:03 (banco)
def test_albero_10_03():
    reg = C.registro_di(SESS)
    if not reg:
        _salta("registro di bordo del 10:03 non sul Mac")
    rec, _, scarto = C.leggi_registro(reg)
    tL, tR, t0 = C.tempi_sessione(SESS)
    T, Vv = C.velocita_sessione(SESS, tL[0], tL[-1], scarto)
    c = C.rileva_S(SESS, rec, t0, T, Vv, [])
    albero = [x for x in c if x["tipo"] == "S" and x["t_inizio_s"] - 3 <= 386 <= x["t_fine_s"] + 3]
    assert albero, f"il cercatore NON trova l'albero del 10:03 a ~386 s (S trovati: {[x['t_s'] for x in c if x['tipo'] == 'S']})"
    assert albero[0]["livello"] == "P1", albero[0]
    assert albero[0]["d_min_m"] < 1.0


def test_sensori_aggancio_11_34():
    """i sensori del giro 11:34 stanno in un file col nome a DATA FINTA (orologio finto all'avvio): si agganciano per t_ms+wall."""
    s = "session_20261221_113424"
    reg = C.registro_di(s)
    if not reg or not os.path.isdir(os.path.join(C.LOGS, "asmile-001", s)):
        _salta("giro 11:34 non sul Mac")
    _, _, scarto = C.leggi_registro(reg)
    tL, tR, t0 = C.tempi_sessione(s)
    T, Vv = C.velocita_sessione(s, tL[0], tL[-1], scarto)
    assert len(T) > 1000, "velocita' dell'11:34 non trovata: i sensori vanno agganciati per t_ms + wall, mai per nome/data"
    assert 1.0 < max(v for v in Vv if v == v) < 8.0


def test_pochi_P1_e_dubbio_strisce_10_03():
    p = os.path.join(OUT, "elenco.jsonl")
    if not os.path.exists(p):
        _salta("elenco del 10:03 non ancora calcolato")
    righe = [json.loads(l) for l in open(p)]
    p1 = [r for r in righe if r["livello"] == "P1"]
    assert len(p1) < 15, f"{len(p1)} righe P1 (la Fonderia ne chiede < 15)"
    strisce = [r for r in righe if r.get("strisce")]
    assert any(abs(r["t_s"] - 883) < 3 for r in strisce) and any(abs(r["t_s"] - 1047) < 3 for r in strisce), strisce
    assert not any(abs(r["t_s"] - 1284.5) < 2 for r in strisce), "la canalina a 1284 s non e' una zebra"


def test_strada_mai_nuova_10_03():
    p = os.path.join(OUT, "elenco.jsonl"); pc = os.path.join(OUT, "celle.json")
    if not os.path.exists(p):
        _salta("elenco del 10:03 non ancora calcolato (cercatore.py session_20261221_100308)")
    righe = [json.loads(l) for l in open(p)]
    strada = [r for r in righe if r.get("cls") == 43 and r.get("segmento_nuovo", True)]
    assert not strada, f"la strada e' riproposta come segmento nuovo: {[(r['tipo'], r['t_s']) for r in strada[:5]]}"
    celle = {(c["classe_idx"], c["zona"]): c for c in json.load(open(pc))}
    assert celle[(43, "Z1")]["stato"] == "molto_bene", celle[(43, "Z1")]
    lontano = [r for r in righe if r.get("cls") in (51, 49, 50) and r["livello"] in ("P1", "P2") and r["tipo"] not in ("S", "S2")]
    assert not lontano, f"cielo/edifici/muri riproposti: {lontano[:3]}"


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            try:
                f(); print("ok", k); n += 1
            except _Saltato:
                pass
    print(n, "test ok")
