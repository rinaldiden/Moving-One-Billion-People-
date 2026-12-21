#!/usr/bin/env python3
"""test_regole_v1211.py — (19/12 sera) prove a tavolino del lavoro REGOLE v1.2.11 (punti 4, 12, 13, 15 del V1_2_11_DA_FARE).
Numeri finti che rifanno le situazioni del giro 19/12 18:05 (furgone 135 s, auto ferma 245 s, pilastro 336 s, precarica 47 %).
Uso: python3 -m pytest -q test_regole_v1211.py   oppure   python3 test_regole_v1211.py
"""
import os, subprocess, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import regole_asmile as RA  # noqa: E402
import tracce_asmile as TA  # noqa: E402
from test_regole_v127 import ogg, stato  # noqa: E402


def _con(regole, codice):
    """esegue codice in un processo a parte con ASMILE_REGOLE=regole -> stdout (strip)."""
    r = subprocess.run([sys.executable, "-c", codice], cwd=QUI, env=dict(os.environ, ASMILE_REGOLE=regole), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    return r.stdout.strip()


def veicolo(**k):
    o = ogg(classe="veicolo", cat="veicolo", d=10.0, xr0=-0.5, xr1=0.5, h_top=1.6, largo_fis=1.6, largo_tot=1.6, vp=0.0, vp_sig=0.5,
            eta_s=1.0, n=5, n_centro=4)
    o.update(k)
    return o


# ---------------------------------------------------------------------------------------------------------------- 4 / 12 veicolo fermo
def test_4_veicolo_fermo_al_centro_rallenta_da_lontano():
    """auto ferma 245 s: veicolo fermo al centro a 10 m a 8 km/h. v1.2.10: solo allerta (A1 lontano); v1.2.11: rallenta (O1)."""
    assert RA.V1211
    d = RA.decidi(stato([veicolo()], v=2.3))
    assert d["azione"] == "rallenta" and d["regola"] == "O1", d
    assert _con("v1210", "import regole_asmile as RA, test_regole_v1211 as T, test_regole_v127 as U; "
                         "print(RA.decidi(U.stato([T.veicolo()], v=2.3))['azione'])") == "allerta"


def test_4_veicolo_fermo_frena_se_serve_e_niente_se_lontano_lento():
    d = RA.decidi(stato([veicolo(d=9.0)], v=3.0))                     # per restare a 3 m serve > 0,68: frena dolce
    assert d["azione"] == "frena_dolce" and d["regola"] == "O1", d
    d = RA.decidi(stato([veicolo(d=12.0)], v=1.0))                    # lento e lontano: allerta
    assert d["azione"] == "allerta", d


def test_4_veicolo_traccia_giovane_resta_come_prima():
    """una traccia non confermata (2 misure, 0,3 s) non fa rallentare (F10/maturita' come sempre)."""
    d = RA.decidi(stato([veicolo(n=2, eta_s=0.3)], v=2.3))
    assert d["azione"] in ("niente", "allerta"), d


def test_12_b3_non_zittisce_il_veicolo_che_resta_nel_corridoio_curvo():
    """243-250 s: k +0,07 (si sta curvando), veicolo al centro del corridoio curvo da 3 fotogrammi: v1.2.10 'B3 allerta', v1.2.11 rallenta."""
    st = stato([veicolo(d=10.0)], v=2.3, k=0.07, k_max_1s=0.07)
    d = RA.decidi(st)
    assert d["azione"] == "rallenta" and d["regola"] == "O1", d
    # appena entrato (1 fotogramma al centro): resta il giudizio di B3 (la curva)
    d = RA.decidi(stato([veicolo(d=10.0, n_centro=1)], v=2.3, k=0.07, k_max_1s=0.07))
    assert d["regola"] == "B3", d


def test_12_d020_frena_solo_con_la_curva_vera():
    """D020 (dopo): un muro che resta nel corridoio curvo con k 0,08 (sotto K_CURVA) NON fa frenare (la seconda storia e' spenta:
    provata e tolta, +rallenta di giorno); con k 0,15 si' come la v1.2.10."""
    for k, atteso in ((0.08, False), (0.15, True)):
        mem = RA.memoria_nuova(); fr = False
        for i in range(8):
            t = 100.0 + 0.2 * i; d = 4.0 - 0.5 * i * 0.2 * 2.0
            o = ogg(classe="muri", cat="struttura", d=d, xr0=-0.3, xr1=0.3, xa0=-0.3, xa1=0.3, id=7)
            st = stato([o], v=2.0, k=k, k_max_1s=k, t=t)
            dec = RA.dopo(RA.decidi(st), st, mem)
            # v1.2.12 D067 (Daniele conferma «in curva il muro esce dal corridoio vero»): in curva oltre 5 km/h si RALLENTA e si frena
            # solo a contatto (<= 1 m o 1 s): la D020 qui reagisce col rallenta
            reagisce = ("frena_dolce", "rallenta") if getattr(RA, "V1212", False) else ("frena_dolce",)
            fr |= dec["azione"] in reagisce and dec["regola"] == "B3" and "RESTA" in dec["motivo"]
        assert fr == atteso, (k, fr)


def test_4_tracce_tengono_il_bordo_interno():
    """furgone 135 s: il pezzo 'dentro' del veicolo sparisce per 1-2 s; la traccia tiene il bordo destro piu' interno visto (x1t)."""
    T = TA.Tracce()
    bl = lambda x1: [dict(z=10.0, x=-1.5, x0c=-2.2, x1c=x1, cat="veicolo", classe="veicolo", zona="lato")]
    out = None
    for i, x1 in enumerate((-0.2, -0.3, -0.9, -1.0)):                 # il bordo destro "scappa" a sinistra di 0,7 m
        out = T.aggiorna(100.0 + 0.2 * i, 0.0, bl(x1), 0.3)
    assert out[0]["x1t"] >= -0.25, out[0]                             # fermi: il bordo tenuto resta quello piu' interno


# ---------------------------------------------------------------------------------------------------------------- 13 margine
def test_13_margine_di_intervento_piu_largo_minimo_duro_uguale():
    assert abs(RA.margine_min(2.0) - 0.36) < 1e-9 and abs(RA.margine_duro(2.0) - 0.26) < 1e-9
    assert RA.gradi_margine(0.0) == 4.0 and RA.gradi_margine(0.30) == 12.0 and RA.gradi_margine(1.0) == 12.0


def test_13_comincia_a_correggere_prima():
    """pilastro a destra a 0,33 m dal bordo bici a 2 m/s: v1.2.10 niente (minimo 0,26), v1.2.11 S8 a sinistra."""
    mg = (None, 0.33 - (RA.P["HW"] - RA.P["MEZZO_BICI"]))
    d = RA.decidi(stato([], v=2.0, margini=mg))
    assert d["regola"] == "S8" and d["sterzo_lato"] == "sx" and d["sterzo_gradi"] >= 4.0, d
    assert _con("v1210", "import regole_asmile as RA, test_regole_v127 as U; "
                         f"print(RA.decidi(U.stato([], v=2.0, margini={mg!r}))['sterzo_lato'])") == "None"


def test_13_mai_verso_il_muro_e_vie_strette_al_centro():
    """R1 14/12: muri da entrambi i lati -> centro fra i due; mai sterzare portando la bici sotto il minimo DURO dall'altro muro."""
    off = RA.P["HW"] - RA.P["MEZZO_BICI"]
    d = RA.decidi(stato([], v=2.0, margini=(0.20 - off, 0.10 - off)))      # 0,20 / 0,10 dal bordo bici: via stretta 1,40 m
    assert d["sterzo_lato"] is None, d                                    # spazio 0,30 < 2 x 0,26: niente sterzo (come la v1.2.10)
    d = RA.decidi(stato([], v=2.0, margini=(0.60 - off, 0.30 - off)))
    assert d["regola"] == "S8" and d["sterzo_lato"] == "sx", d           # centro fra i muri: verso il lato largo
    assert d["sterzo_m"] <= 0.5 * (0.60 - 0.30) + 1e-9, d                # non oltre il centro


# ---------------------------------------------------------------------------------------------------------------- 15 precarica
def test_15_precarica_solo_con_ostacolo_vicino_nel_tempo():
    o = ogg(d=5.0, xr0=-0.3, xr1=0.3, n_centro=2)
    assert RA.decidi(stato([o], v=2.5)).get("precarica")                        # al centro da 2 fotogrammi, ci arrivo in 2 s
    assert not RA.decidi(stato([dict(o, n_centro=1)], v=2.5)).get("precarica")  # appena visto al centro
    assert not RA.decidi(stato([dict(o, d=8.5)], v=2.5)).get("precarica")       # oltre 3 s (e oltre spazio di frenata + 1)
    bordo = ogg(d=4.0, xr0=0.4, xr1=0.9, n_centro=0)                            # sul bordo: v1.2.10 si', v1.2.11 no
    assert not RA.decidi(stato([bordo], v=2.5)).get("precarica")
    assert _con("v1210", "import regole_asmile as RA, test_regole_v127 as U; o=U.ogg(d=4.0, xr0=0.4, xr1=0.9, n_centro=0); "
                         "print(bool(RA.decidi(U.stato([o], v=2.5)).get('precarica')))") == "True"


def test_15_precarica_deg_20_sotto_il_morso():
    import json
    for base in (os.path.join(QUI, "..", ".."), os.path.join(QUI, "..", "..", "..")):
        p = os.path.join(base, "config", "soglie_speed_limiter_v3.json")
        if os.path.exists(p):
            assert json.load(open(p))["freno"]["precarica_deg"] == 20.0
            return


def test_4_veicolo_intero_unisce_i_pezzi():
    """asmile_nuovo.veicolo_intero (venv della visione, se c'e'): pezzo dentro + pezzo a lato alla stessa distanza = un veicolo."""
    py = os.path.expanduser("~/.asmile_depth_venv/bin/python")
    if not os.path.exists(py):
        return
    codice = ("import sys; sys.path[:0]=['../../pi/autonomous','../../training/traiettoria','../../logger/depth','../../pi/steering']; "
              "import asmile_nuovo as AN; "
              "b=lambda **k: dict(dict(z=9.0,d=8.7,x=0.0,xr0=0.0,xr1=0.0,x0c=0.0,x1c=0.0,h_top=1.5,alto_fis=1.4,largo_fis=0.5,largo_tot=0.5,"
              "tocca_fondo=False,tocca_cima=False,bordo=False,occlusione_ok=True,occl80_ok=True,celle=4,cat='veicolo',classe='veicolo',zona='lato'),**k); "
              "o=AN.veicolo_intero([b(xr0=-1.6,xr1=-0.7,zona='lato'), b(xr0=-0.6,xr1=0.2,d=9.0,zona='dentro'), b(cat='struttura',classe='muri',xr0=1,xr1=2)]); "
              "v=[q for q in o if q['cat']=='veicolo']; print(len(v), v[0]['xr0'], v[0]['xr1'], v[0]['zona'], v[0]['d'])")
    r = subprocess.run([py, "-c", codice], cwd=QUI, capture_output=True, text=True)
    if r.returncode != 0 and "No module named" in r.stderr:
        return                                                            # albero senza la visione (solo regole): salta
    assert r.returncode == 0, r.stderr[-600:]
    assert r.stdout.split()[-5:] == ["1", "-1.6", "0.2", "dentro", "8.7"], r.stdout


if __name__ == "__main__":
    n = ok = 0
    for nome, f in list(globals().items()):
        if nome.startswith("test_") and callable(f):
            n += 1
            try:
                f(); ok += 1; print("ok  ", nome)
            except AssertionError as e:
                print("KO  ", nome, "->", str(e)[:300])
    print(f"{ok}/{n} passate")
    sys.exit(0 if ok == n else 1)
