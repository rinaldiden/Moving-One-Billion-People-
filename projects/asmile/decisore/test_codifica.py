#!/usr/bin/env python3
"""test_codifica.py -- (1) ogni campo che decidi()/dopo()/guida LEGGONO (spia sui dati veri, entrambe le versioni) finisce nel tensore o e'
dichiarato escluso con motivo; (2) forma/finitezza/determinismo; (3) ordine degli oggetti in ingresso non conta; (4) solo numpy+math.
Uso: ~/.asmile_depth_venv/bin/python decisore/test_codifica.py   (esce != 0 se fallisce)"""
import collections, copy, glob, gzip, os, pickle, random, sys
import numpy as np
QUI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, QUI)
import codifica as C                       # noqa: E402
import versioni as VV                      # noqa: E402

import dataset as D                    # noqa: E402
ST = [os.path.join(D.ST_DIR, x + ".pkl.gz") for x in D.sessioni() if D.giorno(x) not in D.banco_intatto()]      # MAI il banco intatto


class SD(dict):
    """dizionario spia: registra ogni chiave letta (path, chiave)."""
    def __init__(s, d, path, R):
        super().__init__(); s.path, s.R = path, R
        for k, v in d.items():
            dict.__setitem__(s, k, wrap(v, path + "." + str(k) if path == "st" else path, R))
    def __getitem__(s, k):
        s.R[(s.path, k)] += 1; return dict.__getitem__(s, k)
    def get(s, k, d=None):
        s.R[(s.path, k)] += 1; return dict.get(s, k, d)


def wrap(x, path, R):
    if isinstance(x, dict):
        return SD(x, path, R)
    if isinstance(x, list):
        return [wrap(v, path + "[]", R) for v in x]
    if isinstance(x, tuple):
        return tuple(wrap(v, path + "[]", R) for v in x)
    return x


VERS = tuple(os.environ.get("ASMILE_DECISORE_VERS", "v130").split(","))     # regole con cui leggere (st130 -> v130)


def letture(nome, files, passo=1):
    V = VV.tutte(VERS)[nome]; R = collections.Counter(); mem = V.memoria()
    for f in files:
        for i, r in enumerate(pickle.load(gzip.open(f, "rb"))["recs"]):
            if i % passo:
                V.decidi_dopo(copy.deepcopy(r["st"]), mem); continue        # la memoria avanza comunque
            st = r["st"]; s = SD({k: v for k, v in st.items() if k != "oggetti"}, "st", R)
            dict.__setitem__(s, "oggetti", [SD(o, "o", R) for o in st["oggetti"]])
            V.decidi_dopo(s, mem)
    return R


def test_copertura():
    assert ST, "nessun st estratto: lanciare estrai_st.py"
    mancanti = []
    for nome in VV.tutte(VERS):
        R = letture(nome, ST[:4])
        for (path, k), n in R.items():
            if path == "st":
                ok = k in C.COPERTI_ST or k in C.ESCLUSI_ST
            elif path == "o":
                ok = k in C.COPERTI_O or k in C.ESCLUSI_O
            elif path == "st.lontani[]":
                ok = k in C.COPERTI_O or k in C.ESCLUSI_O
            elif path in C.COPERTI_NIDI:
                ok = k in C.COPERTI_NIDI[path] or k in C.ESCLUSI_NIDI.get(path, {})
            elif path == "st.c6_n":
                ok = True                                        # dizionario id -> n: coperto da oggetto.c6_n
            else:
                ok = False
            if not ok:
                mancanti.append((nome, path, k, n))
    assert not mancanti, f"campi letti dalle regole e NON nel tensore ne' dichiarati esclusi: {mancanti}"
    # ogni esclusione ha un motivo scritto
    for d in (C.ESCLUSI_O, C.ESCLUSI_ST):
        assert all(isinstance(m, str) and len(m) > 10 for m in d.values())
    for d in C.ESCLUSI_NIDI.values():
        assert all(isinstance(m, str) and len(m) > 10 for m in d.values())
    # i campi coperti che citano un nome di tensore esistono davvero
    nomi_o, nomi_g = set(C.OGG_NOMI), set(C.GLOB_NOMI)
    import fnmatch
    for k, v in C.COPERTI_O.items():
        pat = v.split(",")[0].split(" ")[0].strip().replace("oggetto.", "")
        if pat.endswith("*") or "*" in pat:
            pass
        else:
            pat = pat + "*"
        assert any(fnmatch.fnmatch(n, pat) for n in nomi_o | nomi_g), (k, v)
    print("copertura OK: letture di entrambe le versioni tutte nel tensore o escluse con motivo")


def test_forma_e_finitezza():
    rec = pickle.load(gzip.open(ST[0], "rb"))["recs"]
    for r in rec[:600]:
        o, g = C.codifica_passo(r["st"])
        assert o.shape == (C.N_OGG, C.F_OGG) and g.shape == (C.G_GLOB,) and o.dtype == np.float32
        assert np.isfinite(o).all() and np.isfinite(g).all() and np.abs(o).max() <= 5 and np.abs(g).max() <= 5
    o2, g2 = C.codifica_passo(rec[100]["st"]); o1, g1 = C.codifica_passo(copy.deepcopy(rec[100]["st"]))
    assert (o1 == o2).all() and (g1 == g2).all()
    so, sg = C.codifica_sequenza([r["st"] for r in rec[:3]])
    assert so.shape == (C.STORIA, C.N_OGG, C.F_OGG) and sg.shape == (C.STORIA, C.G_GLOB)
    assert (so[0] == so[1]).all() and (so[1] == so[2]).all()            # i passi mancanti ripetono il primo
    print(f"forma OK: ogg {C.N_OGG}x{C.F_OGG}, glob {C.G_GLOB}, sequenza {C.STORIA} passi")


def test_ordine_non_conta():
    rec = pickle.load(gzip.open(ST[0], "rb"))["recs"]
    rnd = random.Random(1); n = 0
    for r in rec:
        if len(r["st"]["oggetti"]) < 3:
            continue
        a = C.codifica_passo(r["st"])
        s2 = copy.deepcopy(r["st"]); rnd.shuffle(s2["oggetti"])
        b = C.codifica_passo(s2)
        assert (a[0] == b[0]).all() and (a[1] == b[1]).all(); n += 1
        if n > 200:
            break
    print(f"ordine OK: {n} passi con >=3 oggetti rimescolati danno lo stesso tensore")


def test_solo_numpy():
    src = open(os.path.join(QUI, "codifica.py")).read()
    import re
    imp = set(re.findall(r"^(?:import|from)\s+([a-zA-Z_]+)", src, re.M))
    assert imp <= {"math", "numpy"}, imp
    src = open(os.path.join(QUI, "pavimento.py")).read()
    imp = set(re.findall(r"^(?:import|from)\s+([a-zA-Z_]+)", src, re.M))
    assert imp <= {"math", "numpy"}, imp
    print("dipendenze OK: codifica.py e pavimento.py importano solo math/numpy")


FIRMA_1_0_0 = "1d2fdbd0e47c"


def test_firma_stabile():
    """la riga `st` di bordo (v1.3.1) usa questo tensore: nomi/scale non devono cambiare senza cambiare VERSIONE."""
    assert C.VERSIONE == "1.0.0" and C.firma() == FIRMA_1_0_0, (C.VERSIONE, C.firma())
    import subprocess
    out = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, %r); import codifica; "
                          "print('torch' in sys.modules, codifica.firma())" % QUI], capture_output=True, text=True).stdout.split()
    assert out == ["False", FIRMA_1_0_0], out                     # gira senza torch (bordo)
    print(f"firma OK: codifica {C.VERSIONE} firma {C.firma()}, senza torch")


if __name__ == "__main__":
    test_firma_stabile(); test_solo_numpy(); test_forma_e_finitezza(); test_ordine_non_conta(); test_copertura()
    print("TUTTO OK")
