#!/usr/bin/env python3
"""test_pavimento.py -- il pavimento: costanti = P delle regole (entrambe le versioni); combina() mai sotto; bici ferma = niente; il pavimento
scatta su un ostacolo vero e NON su un muro che sfiora il bordo; un decisore 'cattivo' (sempre niente) finisce comunque sopra il pavimento.
Uso: ~/.asmile_depth_venv/bin/python decisore/test_pavimento.py"""
import glob, gzip, os, pickle, sys
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import pavimento as PV, versioni as VV, dataset as D   # noqa: E401,E402

ST = [os.path.join(D.ST_DIR, s + ".pkl.gz") for s in D.sessioni() if D.giorno(s) not in D.banco_intatto()]      # MAI il banco intatto


def test_costanti():
    for nome, V in VV.tutte().items():
        P = V.R.P
        for k, mio in (("T_LAT", PV.T_LAT), ("T_LAT_IN_FRENATA", PV.T_LAT_IN_FRENATA), ("C_FERMI", PV.C_FERMI), ("A_PICCO", PV.A_PICCO), ("A_RALLENTA", PV.A_RALLENTA),
                       ("MARGINE_DURO", PV.MARGINE_DURO), ("V_STERZO_MIN", PV.V_STERZO_MIN), ("MEZZO_BICI", PV.MEZZO_BICI)):
            assert abs(P[k] - mio) < 1e-9, (nome, k, P[k], mio)
        assert abs(V.R.spazio_frenata(2.0) - PV.spazio_frenata(2.0)) < 1e-9
        assert V.R.GRAVITA == PV.GRAV
    print("costanti OK: pavimento.py = P di regole_asmile (1.2.16 e 1.2.21)")


def _st(v=3.0, **o):
    ogg = dict(id=1, classe="muri", cat="struttura", d=4.0, xr0=-0.3, xr1=0.3, h_top=1.0, n=5, eta_s=1.0, vp=0.0, vp_sig=0.1, zona="dentro", da_lato=False)
    ogg.update(o)
    ogg.setdefault("d_primo", ogg["d"] + v * ogg["eta_s"])                  # distanza coerente con la ruota
    return dict(v=v, k=0.0, ferma=False, oggetti=[ogg], margini=(None, None))


def test_muri_spenti():
    # 24/12 sera: muri fuori dal pavimento finche' la percezione delle distanze non e' corretta (pavimento.py MURI_PAVIMENTO)
    assert PV.MURI_PAVIMENTO is False
    assert PV.pavimento(_st(3.0, d=4.0))["azione"] == "niente"
    print("muri spenti OK: una struttura davanti la giudicano le regole")


def test_scatta_e_non_scatta():
    PV.MURI_PAVIMENTO = True                    # la geometria si prova coi muri accesi, come sara' a percezione corretta
    assert PV.pavimento(_st(3.0, d=4.0))["azione"] == "emergenza"          # 3 m/s, ostacolo a 4 m al centro: non basta nemmeno la frenata piena
    assert PV.pavimento(_st(3.0, d=8.0, cat="statico"))["azione"] == "frena_dolce"   # a 3 m/s dentro lo spazio di frenata (8,7 m) ma si ferma ancora con la dolce
    assert PV.pavimento(_st(3.0, d=8.0))["azione"] == "niente"              # un muro a 8 m no: per le strutture il pavimento scatta solo da vicino (~4,7 m)
    assert PV.pavimento(_st(3.0, d=12.0))["azione"] == "niente"             # fuori dallo spazio di frenata
    assert PV.pavimento(_st(3.0, d=4.0, xr0=-0.62, xr1=-0.30))["azione"] == "niente"   # muro sul bordo (copre poco la sagoma): lo giudicano le regole
    assert PV.pavimento(_st(3.0, d=4.0, n=1))["azione"] == "niente"         # misura non confermata
    assert PV.pavimento(_st(3.0, d=4.0, cat="vetro"))["azione"] == "niente"
    assert PV.pavimento(dict(_st(3.0, d=4.0), ferma=True))["azione"] == "niente"
    assert PV.pavimento(_st(3.0, d=4.0, zona="lato", da_lato=True))["azione"] == "niente"            # muro di lato: niente frenata (Daniele)
    assert PV.pavimento(_st(3.0, d=4.0, xr0=0.1, xr1=0.9))["azione"] == "niente"                      # centro fuori asse
    assert PV.pavimento(_st(3.0, d=4.0, d_primo=4.2))["azione"] == "niente"                           # D082.11: la distanza non cala come la ruota (misura sbagliata)
    assert PV.pavimento(_st(3.0, d=4.0, d_primo=20.0))["azione"] == "niente"                          # idem, cala troppo
    p1 = _st(2.0, d=5.0, cat="vulnerabile", classe="persona", n=1, eta_s=0.0); p2 = _st(2.0, d=5.0, cat="vulnerabile", classe="persona", n=2, eta_s=0.2)
    assert PV.pavimento(p1)["azione"] == "rallenta" and PV.pavimento(p2)["azione"] in ("frena_dolce", "emergenza")   # persona appena comparsa
    assert PV.pavimento(_st(2.0, d=5.0, n=1, eta_s=0.0))["azione"] == "niente"                        # un muro appena comparso no (sfarfallio)
    PV.MURI_PAVIMENTO = False
    print("scatta/non scatta OK")


def test_cattivo_resta_sopra():
    n = 0
    for f in ST[:6]:
        for r in pickle.load(gzip.open(f, "rb"))["recs"]:
            st = r["st"]
            pav = PV.pavimento(st)
            for prop in (dict(azione="niente", decel=0.0), dict(azione="allerta", decel=0.0), dict(azione="rallenta", decel=0.5),
                         dict(azione="frena_dolce", decel=0.1), dict(azione="sterzo_correzione", decel=0.0, sterzo_lato="sx")):
                fin = PV.combina(prop, pav, st)
                assert not PV.sotto_pavimento(fin["azione"], fin["decel"], pav), (prop, pav, fin)
                if pav.get("ferma"):
                    assert fin["azione"] == "niente"
                n += 1
    print(f"decisore cattivo OK: {n} combinazioni, mai sotto il pavimento dopo combina()")


def test_controllo_negativo():
    """senza combina() il decisore cattivo STA sotto: il test sopra non e' vuoto."""
    sotto = 0
    for f in ST:                                # con i muri spenti un giro puo' non avere scatti: si cerca nei giri finche' ce n'e'
        for r in pickle.load(gzip.open(f, "rb"))["recs"]:
            pav = PV.pavimento(r["st"])
            sotto += PV.sotto_pavimento("niente", 0.0, pav)
        if sotto:
            break
    assert sotto > 0
    print(f"controllo negativo OK: 'sempre niente' senza combina() sta sotto il pavimento in {sotto} passi")


def test_sterzo():
    s = dict(_st(3.0, d=4.0, xr0=0.2, xr1=1.0), margini=(None, 0.05))
    assert not PV.sterzo_permesso(s, "dx")                                  # margine dx sotto MARGINE_DURO
    assert not PV.sterzo_permesso(dict(_st(0.5), v=0.5), "sx")              # sotto V_STERZO_MIN
    print("sterzo OK")


if __name__ == "__main__":
    test_costanti(); test_muri_spenti(); test_scatta_e_non_scatta(); test_cattivo_resta_sopra(); test_controllo_negativo(); test_sterzo(); print("TUTTO OK")
