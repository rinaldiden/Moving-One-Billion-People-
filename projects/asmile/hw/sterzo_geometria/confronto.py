#!/usr/bin/env python3
"""Confronto configurazioni (R194/R195). Lancio: ~/.asmile_depth_venv/bin/python confronto.py [--cerca]
--cerca: griglia (lenta, ~2 min) per l'incidenza positiva che si avvicina di piu' a oggi, con e senza limiti costruttivi."""
import sys, itertools
from cinematica import *

D, F = FORO_DIETRO, FORO_DAVANTI
CONFIG = [
    ("1 #001 OGGI: tacca -1 (-12), foro dietro", OGGI),
    ("2 confronto: -6 gradi, foro dietro", replace(OGGI, tau=-6)),
    ("3 tacca -1, foro DAVANTI (inguidabile)", replace(OGGI, e=F)),
    ("4 specchio puro: tacca +1, foro davanti", replace(OGGI, tau=12, e=F)),
    ("5 tacca +2 (+24), foro davanti", replace(OGGI, tau=24, e=F)),
    ("6 tacca +3 (+36), foro davanti", replace(OGGI, tau=36, e=F)),
    ("7 tacca +2, foro davanti, KPI 15 (parte nuova)", replace(OGGI, tau=24, sigma=15, e=F)),
    ("8 +22, KPI 15, fuso a 40 dalla ruota, ruota +80 (nuovo)", replace(OGGI, tau=22, sigma=15, e=80, s=40)),
    ("9 #001 oggi con tutto l'avantreno 95 mm avanti", replace(OGGI, L_ass=OGGI.L_ass + 95)),
]
COL = [("trail0", "avanc."), ("scrub0", "br.terra"), ("px0", "impr."), ("rollio_dentro", "rollio"), ("camber_int", "cmb int"),
       ("camber_est", "cmb est"), ("K_stat", "K stat"), ("K_din", "K din"), ("K_tot", "K tot"), ("limite_frenata_g", "lim g")]

def tabella():
    print("| config | " + " | ".join(c[1] for c in COL) + " | ritorna |")
    print("|---|" + "---|" * (len(COL) + 1))
    for nome, p in CONFIG:
        s = sintesi(p)
        print(f"| {nome} | " + " | ".join(f"{s[k]:.2f}" if k in ("rollio_dentro", "limite_frenata_g") else f"{s[k]:.0f}" for k, _ in COL)
              + f" | {'si' if s['ritorna'] else 'NO'} |")

def _val(a):
    tau, sig, e, s = a
    p = replace(OGGI, tau=tau, sigma=sig, e=e, s=s)
    return a, sintesi(p)

def _griglia(taus, sigs, es, ss, pool):
    return pool.map(_val, list(itertools.product(taus, sigs, es, ss)), chunksize=40)

def cerca():
    """Tre ricerche. Griglia grossa (incidenza 2 gradi, KPI 3, offset 10 mm, fuso 10 mm) + affinamento locale
    (1 gradi, 1, 5, 5) attorno ai 3 migliori. Limiti: KPI <= 15 (regola pratica dei trike: 14-15 gradi, oltre lo sterzo
    diventa pesante, doppio/conoscenza 2cv-avantreno.md §6); fuso >= 40 mm dal piano ruota (gomma 60 mm: meta' 30 + 10 mm di
    gioco per pneumatico e mozzo; con meno l'asse passa dentro la gomma).
    Obiettivi: A) somiglia a oggi (min fra rollio e ritorno, relativi a oggi); B) rollio MASSIMO con ritorno > 0,
    avancorsa >= 15 mm, ruota davanti all'asse."""
    from multiprocessing import Pool
    o = sintesi(OGGI)
    print(f"oggi: rollio {o['rollio_dentro']:.2f} gradi, ritorno {o['K_tot']:.1f} N m/rad, avancorsa {o['trail0']:.1f} mm")
    score = lambda r: min(r['rollio_dentro'] / o['rollio_dentro'], r['K_tot'] / o['K_tot'])
    def stabile(r): return r['ritorna'] and r['K_tot'] > 0 and r['px0'] > 0
    def okB(r): return stabile(r) and r['trail0'] >= 15
    with Pool() as pool:
        for nome, kmax, smin in [("con limiti costruttivi (KPI<=15, fuso>=40 mm)", 15, 40), ("senza limiti (KPI<=24, fuso>=20 mm)", 24, 20)]:
            sigs = range(0, kmax + 1, 3 if kmax <= 15 else 4)
            griglia = _griglia(range(2, 37, 2), sigs, range(0, 111, 10), range(smin, 101, 10 if smin >= 40 else 20), pool)
            for etich, ok, obj in [("A somiglia a oggi (score 1 = uguale)", stabile, score),
                                   ("B rollio massimo con ritorno>0 e avancorsa>=15", okB, lambda r: r['rollio_dentro'])]:
                res = sorted([(obj(r), a, r) for a, r in griglia if ok(r)], key=lambda x: -x[0])
                fine = []
                for _, (t0, s0_, e0, ss0), _r in res[:3]:
                    fine += _griglia([t0 + d for d in (-1, 0, 1)], [min(kmax, max(0, s0_ + d)) for d in (-1, 0, 1)],
                                     [e0 + d for d in (-5, 0, 5)], [max(smin, ss0 + d) for d in (-5, 0, 5)], pool)
                res = sorted([(obj(r), a, r) for a, r in dict(griglia + fine).items() if ok(r)], key=lambda x: -x[0])
                print(f"\n{nome} - {etich}: {len(res)} config ammesse; migliori:")
                for v, (t, sg, e, s), r in res[:3]:
                    print(f"  {v:.2f}  incid {t} KPI {sg} ruota {e} fuso {s}: rollio {r['rollio_dentro']:.2f} ritorno {r['K_tot']:.0f} "
                          f"avanc {r['trail0']:.0f} br.terra {r['scrub0']:.0f} camp {r['camber_int']:.1f}/{r['camber_est']:.1f} lim {r['limite_frenata_g']:.2f}")

def sensibilita_impuntata():
    """Limite di impuntata (g) = (passo - xc)/h al variare del baricentro (stime, non misurate), oggi e con avantreno +95."""
    print("\nImpuntata: limite in g, oggi / avantreno +95 mm (xc = distanza baricentro-impronta posteriore, h = altezza)")
    print("| h \\ xc | " + " | ".join(str(x) for x in (461, 700, 800, 850, 900)) + " |")
    print("|---|---|---|---|---|---|")
    for h in (600, 730, 850):
        riga = []
        for xc in (461, 700, 800, 850, 900):
            a = impuntata(replace(OGGI, xc=xc, h=h))['limite_g']; b = impuntata(replace(OGGI, xc=xc, h=h, L_ass=OGGI.L_ass + 95))['limite_g']
            riga.append(f"{a:.2f} / {b:.2f}")
        print(f"| {h} | " + " | ".join(riga) + " |")

if __name__ == "__main__":
    tabella()
    sensibilita_impuntata()
    if "--cerca" in sys.argv:
        cerca()
