#!/usr/bin/env python3
"""confronto_freni_v128c.py — (16/12 sera, solo Mac) prima/dopo delle FRENATE fra due rigiochi (rigioca_v1_2_8.py) dello stesso giro.

Episodio di freno = decisioni frena_dolce / stop_linea / emergenza consecutive (buco <= 0,4 s) con v >= 0,5 m/s; rallenta a parte.
Per ogni giro: episodi solo prima (TOLTI), solo dopo (NUOVI), e per regola; i TOLTI con la distanza dell'oggetto, cosi' si vede se una
frenata vera (persona, veicolo, paletto, stop, muro vicino) e' sparita. Esce con stampa e _maestro_v1_2_8/confronto_freni_<a>_<b>.json.
Uso: python3 training/virtuale/confronto_freni_v128c.py v128b_base v128c g1637 g1642 g1612b g1612a g1412c
"""
import json, os, sys

ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
D = os.path.join(ASM, "asmile-loggers", "_maestro_v1_2_8")
FRENI = ("frena_dolce", "stop_linea", "emergenza")


def episodi(serie, azioni):
    eps, cur = [], None
    for x in serie:
        if x["az"] in azioni and (x.get("v") or 0) >= 0.5:
            if cur and x["t"] - cur["t1"] <= 0.4:
                cur["t1"] = x["t"]; cur["regole"].add(x["reg"]); cur["n"] += 1; cur["emerg"] |= x["az"] == "emergenza"
            else:
                cur = dict(t0=x["t"], t1=x["t"], regole={x["reg"]}, mot=x["mot"][:120], n=1, v=x["v"], emerg=x["az"] == "emergenza")
                eps.append(cur)
    return eps


def sovrapposto(e, lista):
    return any(f["t0"] - 0.3 <= e["t1"] and e["t0"] <= f["t1"] + 0.3 for f in lista)


def main():
    a, b, giri = sys.argv[1], sys.argv[2], sys.argv[3:]
    out = {}
    for g in giri:
        sa = json.load(open(os.path.join(D, f"rigioco_{g}_{a}.json")))["serie"]
        sb = json.load(open(os.path.join(D, f"rigioco_{g}_{b}.json")))["serie"]
        ea, eb = episodi(sa, FRENI), episodi(sb, FRENI)
        ra, rb = episodi(sa, ("rallenta",)), episodi(sb, ("rallenta",))
        tolti = [e for e in ea if not sovrapposto(e, eb)]
        nuovi = [e for e in eb if not sovrapposto(e, ea)]
        sec_a = sum(e["t1"] - e["t0"] + 0.2 for e in ea); sec_b = sum(e["t1"] - e["t0"] + 0.2 for e in eb)
        em_a = sum(e["emerg"] for e in ea); em_b = sum(e["emerg"] for e in eb)
        print(f"== {g}: frenate {len(ea)} -> {len(eb)} ({sec_a:.1f} s -> {sec_b:.1f} s di freno chiesto), emergenze {em_a} -> {em_b}, "
              f"rallenta {len(ra)} -> {len(rb)}; tolte {len(tolti)}, nuove {len(nuovi)}")
        for e in tolti:
            print(f"   TOLTA t {e['t0']:.1f} {e['t1'] - e['t0'] + 0.2:.1f} s v {e['v'] * 3.6:.1f} km/h {sorted(e['regole'])} | {e['mot']}")
        for e in nuovi:
            print(f"   NUOVA t {e['t0']:.1f} {e['t1'] - e['t0'] + 0.2:.1f} s v {e['v'] * 3.6:.1f} km/h {sorted(e['regole'])} | {e['mot']}")
        out[g] = dict(frenate=[len(ea), len(eb)], secondi=[round(sec_a, 1), round(sec_b, 1)], emergenze=[em_a, em_b], rallenta=[len(ra), len(rb)],
                      tolte=[dict(e, regole=sorted(e["regole"])) for e in tolti], nuove=[dict(e, regole=sorted(e["regole"])) for e in nuovi])
    json.dump(out, open(os.path.join(D, f"confronto_freni_{a}_{b}.json"), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
