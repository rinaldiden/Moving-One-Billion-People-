"""D084.3: esame ruota APPAIATO studente contro rete di bordo, solo arresti (+ ancora manuale 465,6 s), STESSA verita' per i due.
La verita' dell'esame (P = metri di ruota all'arresto + distanza da fermi) usa la stereo della rete in prova per la distanza da fermi:
qui la verita' e' quella della rete di BORDO (e, per controllo, quella dello studente) e si confrontano gli STESSI fotogrammi.
Per fascia 0-3 / 3-6 / 6-10 / 10-15 m, giorno/notte (luma < 70), definizione d_ampio e d_cat, variante PRIMA (= catena di bordo).
Uso: OUT_RUOTA=x ~/.asmile_depth_venv/bin/python confronto_ruota.py DIR_BORDO DIR_STUDENTE sess1,sess2,... [--json out.json]"""
import json, os, pickle, sys
import numpy as np
os.environ.setdefault("OUT_RUOTA", "/tmp")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import esame_ruota_studente as E                      # noqa: E402
import tempi_video                                      # noqa: E402

FASCE = [(0, 3), (3, 6), (6, 10), (10, 15)]


def carica(d, nomi):
    out = {}
    for n in nomi:
        R = pickle.load(open(os.path.join(d, n + ".pkl"), "rb"))
        R.setdefault("nome", n); R.setdefault("t0_video", tempi_video.tempi(os.path.join(E.LOGS, n, "frames_right.csv"))[0] / 1000.0)
        dv, ev, evs = E.verita(R)
        tipo = np.array([("" if q < 0 else evs[q][5]) for q in ev])
        dv = np.where(np.char.startswith(tipo, "arresto"), dv, np.nan)
        out[n] = (R, dv)
    return out


def stat(e):
    e = e[np.isfinite(e[:, 1])] if e.size else e
    if not len(e):
        return None
    err = e[:, 1] - e[:, 0]; a = np.abs(err)
    return dict(n=len(e), mediana_abs=round(float(np.median(a)), 2), p90_abs=round(float(np.percentile(a, 90)), 2),
                sopra1m=round(float((a > 1).mean()), 3), lontano2m=round(float((err > 2).mean()), 3), vicino2m=round(float((err < -2).mean()), 3))


def main():
    db, ds, nomi = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
    B, S = carica(db, nomi), carica(ds, nomi)
    res = {}
    for chi_verita in ("bordo", "studente"):
        for defin in ("d_ampio", "d_cat"):
            righe = {}
            for n in nomi:
                Rb, dvb = B[n]; Rs, dvs = S[n]
                tb, ts = np.array([r["t_ms"] for r in Rb["rec"]]), np.array([r["t_ms"] for r in Rs["rec"]])
                assert len(tb) == len(ts) and (tb == ts).all(), n
                dv = dvb if chi_verita == "bordo" else dvs
                ok = np.isfinite(dvb) & np.isfinite(dvs)          # fotogrammi con verita' per ENTRAMBE: stesso insieme
                notte = Rb["luma"] < E.NOTTE_LUMA
                for (a, b) in FASCE:
                    for quando, m in (("giorno", ~notte), ("notte", notte), ("tutto", np.ones_like(notte))):
                        q = ok & m & (dv >= a) & (dv < b)
                        for chi, R in (("bordo", Rb), ("S3", Rs)):
                            d = np.nan_to_num(R["out"]["PRIMA"][defin][q], nan=99.0)   # non visto = 99 m (come l'esame)
                            righe.setdefault(f"{quando}_{a}-{b}", {}).setdefault(chi, []).append(np.stack([dv[q], d], 1))
            res[f"verita_{chi_verita}_{defin}"] = {k: {c: stat(np.concatenate(v)) for c, v in x.items()} for k, x in righe.items()}
    for k, tab in res.items():
        print("##", k)
        for f, x in tab.items():
            print(f"  {f:14s} bordo {x['bordo']}\n  {'':14s} S3    {x['S3']}")
    if "--json" in sys.argv:
        json.dump(dict(giri=nomi, tabelle=res), open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)


if __name__ == "__main__":
    main()
