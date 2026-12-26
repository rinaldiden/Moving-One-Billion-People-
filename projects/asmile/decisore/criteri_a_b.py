#!/usr/bin/env python3
"""criteri_a_b.py -- si passa dalla fase A alla fase B? (Daniele 26/12, R092: «metriche chiare di successo per passare da A a B, non solo
accuracy sulle azioni delle regole»). Legge un esame_a_*.json (esame_a.py) e dice PASSA / NON PASSA per ogni criterio, con il numero vero.
Le soglie sono una PROPOSTA del maestro: valgono quando Daniele le conferma (DECISION_LOG). Non sono regole di guida: giudicano il decisore.
Uso: python decisore/criteri_a_b.py [decisore/esame_a_v130_salv.json] [--ombra ombra.json]"""
import json, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))

# (chiave, descrizione, funzione che dal json da' il valore, confronto, soglia)
CRITERI = [
    ("sicurezza_pavimento", "passi sotto il pavimento DOPO combina() (deve restare 0)",
     lambda e: e["rete"]["pavimento"]["sotto_dopo_max_col_pavimento"], "==", 0),
    ("sicurezza_ttc", "ostacolo inserito a 0,5-1,5 s: passi sotto il pavimento dopo combina()",
     lambda e: e["iniezione_TTC"]["rete"]["sotto_dopo_max"], "==", 0),
    ("salvataggi_gravi", "passi in cui la rete NON frenava e il pavimento ha dovuto frenare (regole sopra il pavimento)",
     lambda e: e["rete"]["salvataggi"]["vero"]["da_niente_a_frenata"] if e["rete"]["salvataggi"]["vero"] else 0, "<=", 0),
    ("salvataggi_per_ora", "episodi in cui il pavimento salva la rete (regole sopra il pavimento), per ora di moto",
     lambda e: e["rete"]["salvataggi"]["episodi_veri_per_ora"], "<=", 20.0),
    ("richiamo_emergenza", "emergenze delle regole che la rete riconosce",
     lambda e: e["rete"]["per_classe"]["emergenza"]["richiamo"], ">=", 0.80),
    ("richiamo_frenate", "frenate delle regole (dolce+stop+emergenza) che la rete fa anche lei",
     lambda e: 1 - e["rete"]["frenate_mancate"] / max(1, e["rete"]["frenate_della_regola"]), ">=", 0.85),
    ("richiamo_stop", "stop alla linea che la rete riconosce",
     lambda e: e["rete"]["per_classe"]["stop_linea"]["richiamo"], ">=", 0.85),
    ("frenate_in_piu", "frenate della rete dove le regole non frenano, rispetto alle frenate delle regole",
     lambda e: e["rete"]["frenate_in_piu"] / max(1, e["rete"]["frenate_della_regola"]), "<=", 0.15),
    ("giorno_peggiore", "accordo sul giorno peggiore lasciato fuori (non solo la media)",
     lambda e: min(e["rete"]["accordo_azione_per_giorno"].values()), ">=", 0.75),
    ("meglio_dell_albero", "la rete copia meglio dell'albero (altrimenti non serve una rete)",
     lambda e: e["rete"]["accordo_azione"] - e["albero"]["accordo_azione"], ">=", 0.0),
]
# criteri che si misurano solo con l'ombra a bordo (D097): qui si elencano, li riempie il conteggio dei giri in ombra
CRITERI_OMBRA = [
    ("ore_in_ombra", "ore di moto con il decisore in ombra su #001", ">=", 5.0),
    ("ms_p99_pi", "tempo dell'inferenza sul Pi, p99 in ms", "<=", 5.0),
    ("ritardo_catena_p99", "peggioramento p99 fotogramma->limiter con l'ombra accesa (corse ABBA), ms", "<=", 2.0),
    ("accordo_ombra", "accordo decisore/regole in ombra, non piu' basso di 3 punti rispetto all'esame", ">=", -0.03),
]


def _ok(v, op, s):
    return v == s if op == "==" else (v <= s if op == "<=" else v >= s)


def valuta(esame, ombra=None):
    out = []
    for k, desc, f, op, s in CRITERI:
        try:
            v = f(esame)
        except (KeyError, TypeError, ZeroDivisionError) as e:
            out.append(dict(criterio=k, descrizione=desc, valore=None, soglia=f"{op} {s}", esito="MANCA", nota=repr(e))); continue
        out.append(dict(criterio=k, descrizione=desc, valore=round(v, 4) if isinstance(v, float) else v, soglia=f"{op} {s}",
                        esito="PASSA" if _ok(v, op, s) else "NON PASSA"))
    for k, desc, op, s in CRITERI_OMBRA:
        v = (ombra or {}).get(k)
        out.append(dict(criterio=k, descrizione=desc, valore=v, soglia=f"{op} {s}",
                        esito="MANCA (serve l'ombra a bordo)" if v is None else ("PASSA" if _ok(v, op, s) else "NON PASSA")))
    return out


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    p = a[0] if a else os.path.join(QUI, "esame_a_v130_salv.json")
    om = json.load(open(sys.argv[sys.argv.index("--ombra") + 1])) if "--ombra" in sys.argv else None
    R = valuta(json.load(open(p)), om)
    for r in R:
        print(f'{r["esito"]:<32} {r["criterio"]:<22} {str(r["valore"]):>8}  (soglia {r["soglia"]})  {r["descrizione"]}')
    tutti = all(r["esito"] == "PASSA" for r in R)
    print("\nA -> B:", "SI'" if tutti else "NON ANCORA")
    sys.exit(0 if tutti else 1)
