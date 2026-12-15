#!/usr/bin/env python3
"""confronta_v1_2_7.py — (15/12, solo Mac) prima/dopo delle regole v1.2.7 sui rigiochi di rigioca_v1_2_7.py.
Episodi di frenata (frena_dolce / stop_linea / emergenza, fotogrammi a <= 0,45 s, in moto: v >= 0,5 m/s in almeno un fotogramma),
per regola e per tratto (curva, vicolo, rettilineo): tolti (c'erano con la v1.2.6 e non ci sono piu'), nuovi, tenuti; emergenze nuove;
secondi di freno in moto. Uso: python training/virtuale/confronta_v1_2_7.py g1412 [--prima v126 --dopo v127] [--elenco]
"""
import argparse, json, os
from collections import Counter

QUI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(QUI, "..", "..", "asmile-loggers", "_maestro_v1_2_7")
FRENI = ("frena_dolce", "stop_linea", "emergenza")


def episodi(ser):
    ep, cur = [], None
    for x in ser:
        if x["az"] in FRENI:
            if cur is not None and x["t"] - cur["t1"] <= 0.45:
                cur["t1"] = x["t"]; cur["righe"].append(x)
            else:
                cur = dict(t0=x["t"], t1=x["t"], righe=[x]); ep.append(cur)
        else:
            cur = None
    out = []
    for e in ep:
        r = e["righe"]
        if max(q["v"] for q in r) < 0.5:
            continue
        e["regole"] = Counter(q["reg"] for q in r)
        e["regola"] = r[0]["reg"]
        e["emergenza"] = any(q["az"] == "emergenza" for q in r)
        e["tratto"] = Counter(q["tratto"] for q in r).most_common(1)[0][0]
        e["v0"] = r[0]["v"]; e["motivo"] = r[0]["mot"]; e["tenuta"] = sum(q["ten"] for q in r)
        e["durata"] = round(e["t1"] - e["t0"] + 0.2, 2)
        out.append(e)
    return out


def sovrapposti(e, lista, marg=0.5):
    return [q for q in lista if q["t0"] <= e["t1"] + marg and q["t1"] >= e["t0"] - marg]


def confronta(giro, prima="v126", dopo="v127"):
    A = json.load(open(os.path.join(OUT, f"rigioco_{giro}_{prima}.json")))["serie"]
    B = json.load(open(os.path.join(OUT, f"rigioco_{giro}_{dopo}.json")))["serie"]
    ea, eb = episodi(A), episodi(B)
    tolti = [e for e in ea if not sovrapposti(e, eb)]
    nuovi = [e for e in eb if not sovrapposti(e, ea)]
    em_nuove = [e for e in eb if e["emergenza"] and not any(q["emergenza"] for q in sovrapposti(e, ea))]
    em_tolte = [e for e in ea if e["emergenza"] and not any(q["emergenza"] for q in sovrapposti(e, eb))]
    sec = lambda ser: round(sum(0.2 for x in ser if x["az"] in FRENI and x["v"] >= 0.5), 1)
    return dict(giro=giro, n_prima=len(ea), n_dopo=len(eb), tolti=tolti, nuovi=nuovi, em_nuove=em_nuove, em_tolte=em_tolte,
                sec_prima=sec(A), sec_dopo=sec(B), A=A, B=B, ea=ea, eb=eb)


GRAV = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}
ANALISI = {"g1112": "_maestro_giro_1112", "g1412": "_maestro_giro_1412", "g1412b": "_maestro_giro_1412b", "g1412c": "_maestro_giro_1412c"}


def frenate_daniele(giro):
    """istanti in cui ha frenato Daniele (interventi_freno_daniele, fermate con daniele_frena, perse/frenate_daniele_basse del 1412c)."""
    d = ANALISI.get(giro)
    if d is None:
        return []
    a = json.load(open(os.path.join(OUT, "..", d, "analisi.json")))
    ev = [(e["t0"], f"Daniele frena {e.get('v0')} km/h dec {e.get('dec_picco')}") for e in a.get("interventi_freno_daniele", [])]
    ev += [(e["t"], "fermata (Daniele frena)") for e in a.get("fermate", []) if e.get("daniele_frena")]
    ev += [(e["t0"], f"frenata Daniele dec {e.get('dec')}") for e in a.get("frenate_daniele_basse", [])]
    ev.sort()
    out = []
    for t, m in ev:                                       # una per evento (entro 1,5 s)
        if out and t - out[-1][0] < 1.5:
            continue
        out.append((t, m))
    return out


def stato(ser, t, prima=2.5, dopo=0.3):
    w = [x for x in ser if t - prima <= x["t"] <= t + dopo]
    if not w:
        return "-"
    x = max(w, key=lambda q: (GRAV[q["az"]], -q["t"]))
    return f"{x['az']}[{x['reg']}] {x['t'] - t:+.1f}s"


def riga(e):
    return (f"{e['t0']:.1f}-{e['t1']:.1f} {e['durata']:.1f}s v{e['v0']:.1f} {e['tratto']:<10} {dict(e['regole'])} "
            f"{'EMERG ' if e['emergenza'] else ''}| {e['motivo'][:150]}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("giro"); ap.add_argument("--prima", default="v126"); ap.add_argument("--dopo", default="v127")
    ap.add_argument("--elenco", action="store_true")
    a = ap.parse_args()
    c = confronta(a.giro, a.prima, a.dopo)
    print(f"{a.giro}: episodi {c['n_prima']} -> {c['n_dopo']}; tolti {len(c['tolti'])}, nuovi {len(c['nuovi'])}; emergenze nuove "
          f"{len(c['em_nuove'])}, tolte {len(c['em_tolte'])}; secondi di freno in moto {c['sec_prima']} -> {c['sec_dopo']}")
    print("  nuovi per regola:", dict(Counter(e["regola"] for e in c["nuovi"])), "per tratto:", dict(Counter(e["tratto"] for e in c["nuovi"])))
    print("  tolti per regola:", dict(Counter(e["regola"] for e in c["tolti"])), "per tratto:", dict(Counter(e["tratto"] for e in c["tolti"])))
    print("  frenate di Daniele (Asmile nei 2,5 s prima): v1.2.6 | v1.2.7")
    for t, m in frenate_daniele(a.giro):
        print(f"    {t:.1f} {m:<40} {stato(c['A'], t):<30} | {stato(c['B'], t)}")
    if a.elenco:
        for nome in ("tolti", "nuovi", "em_nuove", "em_tolte"):
            print(f"-- {nome}")
            for e in c[nome]:
                print("   ", riga(e))


if __name__ == "__main__":
    main()
