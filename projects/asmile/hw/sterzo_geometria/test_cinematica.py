#!/usr/bin/env python3
"""Test della geometria (non e' un test di albero Pi: gira sul modello). Esce 1 se un caso fallisce o se i casi sono 0.
Lancio: ~/.asmile_depth_venv/bin/python test_cinematica.py"""
import math, os, sys, importlib.util
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cinematica import *

casi = 0
def ok(cond, msg):
    global casi
    casi += 1
    if not cond:
        print("FALLITO:", msg); sys.exit(1)

# 1) incidenza 0 e KPI 0: nessun rollio, nessuna alzata, a qualunque sterzo, offset e braccio a terra
for e, s in [(0, 60), (-60, 63), (45, 30)]:
    p = replace(OGGI, tau=0, sigma=0, e=e, s=s)
    for d in range(-30, 31, 5):
        st = pilota(p, d)
        ok(abs(st['rollio']) < 1e-9 and abs(st['alzata_media']) < 1e-9, f"tau=0 sigma=0 e={e} s={s} d={d}: rollio {st['rollio']}")

# 2) segno del rollio contro il segno dell'incidenza (KPI 0, braccio a terra positivo): neg -> dentro, pos -> fuori
for tau, segno in [(-6.5, +1), (-3, +1), (6.5, -1), (12, -1)]:
    st = pilota(replace(OGGI, tau=tau, sigma=0), 20)
    ok(st['rollio'] * segno > 0.05, f"tau={tau}: rollio {st['rollio']:.3f} atteso segno {segno:+d} (+ = verso l'interno)")
# primo ordine: rollio ~ tau*scrub/T*d: lineare in tau (raddoppio -> ~doppio)
a, b = pilota(replace(OGGI, tau=-3), 20)['rollio'], pilota(replace(OGGI, tau=-6), 20)['rollio']
ok(1.8 < b / a < 2.2, f"rollio lineare nell'incidenza: {b/a:.2f}")

# 3) simmetria sinistra/destra, per molti assetti
for p in [OGGI, replace(OGGI, tau=14, sigma=10, e=40, s=50), replace(OGGI, tau=-6.5, sigma=5, e=20, toe0=1.0, ack=0.4)]:
    for d in (5, 12, 25, 30):
        A, B = pilota(p, d), pilota(p, -d)
        ok(abs(A['rollio'] + B['rollio']) < 1e-9, "rollio dispari")
        ok(abs(A['V'] - B['V']) < 1e-9 and abs(A['beccheggio'] - B['beccheggio']) < 1e-9, "energia e beccheggio pari")
        ok(abs(A['L']['camber'] - B['R']['camber']) < 1e-9 and abs(A['R']['camber'] - B['L']['camber']) < 1e-9, "camber L(d)=R(-d)")
        ok(abs(A['L']['yaw'] + B['R']['yaw']) < 1e-9, "yaw L(d)=-R(-d)")
        ok(abs(coppia_totale(p, d) + coppia_totale(p, -d)) < 1e-6, "coppia dispari")

# 4) avancorsa da forcella di bici (rt=0, KPI 0, s=0): (R sin t - e)/cos t
for R, t, e in [(340, 18, 45), (266, -6.5, -60), (300, 10, 0)]:
    tr = Ruota(replace(OGGI, R=R, rt=0, tau=t, sigma=0, e=e, s=0, T=900)).stato(0)['trail']
    ok(abs(tr - (R * math.sin(math.radians(t)) - e) / math.cos(math.radians(t))) < 1e-6, f"avancorsa R={R} t={t} e={e}: {tr}")

# 5) confronto incrociato con il vecchio modello (avantreno_sim/geom.py, rt=0): stessa rotazione 3D
qui = os.path.dirname(os.path.abspath(__file__))
vecchio = os.path.join(qui, "..", "sterzo", "avantreno_sim", "geom.py")
ok(os.path.exists(vecchio), "manca geom.py del 24/12 per il confronto incrociato")
spec = importlib.util.spec_from_file_location("geom_vecchio", vecchio); gv = importlib.util.module_from_spec(spec); spec.loader.exec_module(gv)
for (tau, sg, e, s) in [(-6.5, 0, -60, 63), (18, 16, 45, 60), (15, 8, 30, 40), (0, 10, 0, 60)]:
    nuovo = Ruota(replace(OGGI, R=266, rt=0, tau=tau, sigma=sg, e=e, s=s, T=926))
    vec = gv.Ruota(R=266, tau=tau, sigma=sg, e=e, s=s, T=926)
    for d in (-25, -10, 0, 10, 25):
        n, v = nuovo.stato(d), vec.stato(d)
        for k in ('dh', 'camber', 'trail', 'scrub', 'px'):
            ok(abs(n[k] - v[k]) < 1e-6, f"vs geom.py {k} tau={tau} d={d}: {n[k]} vs {v[k]}")

# 6) KPI senza incidenza: sterzando il telaio SALE da entrambi i lati, senza rollio al primo ordine
st = pilota(replace(OGGI, tau=0, sigma=10, e=0, s=60), 25)
ok(st['L']['dh'] > 0 and st['R']['dh'] > 0, "KPI: alzata su entrambi i lati")

# 7) campanatura sterzando: con incidenza positiva le due ruote si piegano verso il centro curva (sx: +, dx: -);
#    con incidenza negativa (oggi) verso fuori curva; i due angoli sono diversi (Ackermann: interna sterza di piu')
c = pilota(replace(OGGI, tau=10, sigma=0), 30)
ok(c['L']['camber'] > 1 and c['R']['camber'] < -1, "tau>0: ruote verso il centro curva")
c = pilota(OGGI, 30)
ok(c['L']['camber'] < -1 and c['R']['camber'] > 1, "oggi: ruote verso fuori curva")
ok(abs(c['L']['camber']) > abs(c['R']['camber']) + 0.5, "interna piu' inclinata dell'esterna")
c0 = pilota(replace(OGGI, ack=0), 30)
ok(abs(c0['L']['camber'] + c0['R']['camber']) < 0.5 and abs(c0['di'] - c0['do']) < 1e-9, "Ackermann 0: stesso angolo, camber quasi uguali")

# 8) Ackermann ideale: cot(est) - cot(int) = T/passo ; int > est
for d in (5, 15, 30):
    di, do = ackermann_angoli(d, OGGI)
    cot = lambda x: 1 / math.tan(math.radians(x))
    ok(abs(cot(do) - cot(di) - OGGI.T / passo(OGGI)) < 1e-9 and di > do and abs((di + do) / 2 - d) < 1e-9, f"Ackermann {d}")

# 9) tarare l'instabilita': oggi = ritorno al centro; negativa + ruota DAVANTI (avancorsa negativa) = instabile
oggi = rigidezze(OGGI)
ok(oggi['tot'] > 0 and ritorna_al_centro(OGGI), f"oggi deve ritornare al centro: K={oggi['tot']}")
inguid = replace(OGGI, tau=-6.5, e=45)
ok(Ruota(inguid).stato(0)['trail'] < 0 and rigidezze(inguid)['tot'] < 0 and not ritorna_al_centro(inguid), "negativa + avancorsa e' instabile")
ok(rigidezze(replace(OGGI, tau=6.5, e=60))['tot'] < 0, "specchio puro (avancorsa negativa) instabile")
# l'instabilita' segue il segno dell'avancorsa: bici classica stabile
ok(rigidezze(replace(OGGI, tau=18, e=45))['tot'] > 0, "bici classica stabile")
# la rigidezza dinamica cresce col quadrato della velocita'
k1, k2 = rigidezze(replace(OGGI, v=2))['din'], rigidezze(replace(OGGI, v=4))['din']
ok(abs(k2 / k1 - 4) < 0.01, f"K_din ~ v^2: {k2/k1}")

# 10) impuntata: ruote avanti = b piu' grande = limite di frenata piu' alto; traslare tutto l'avantreno = +delta esatto
i0 = impuntata(OGGI)
ok(abs(i0['b'] - (OGGI.L_ass + Ruota(OGGI).stato(0)['px'] - OGGI.xc)) < 1e-9, "b = passo - xc")
tras = impuntata(replace(OGGI, L_ass=OGGI.L_ass + 95))
ok(abs(tras['b'] - i0['b'] - 95) < 1e-9 and tras['limite_g'] > i0['limite_g'], "traslazione dell'avantreno di 95 mm")
ok(impuntata(replace(OGGI, tau=6.5, e=60))['limite_g'] > i0['limite_g'], "ruota davanti all'asse: limite piu' alto")
# traslare tutto non cambia rollio ne' la rigidezza dinamica (a parte il passo nell'Ackermann)
s1, s2 = sintesi(OGGI), sintesi(replace(OGGI, L_ass=OGGI.L_ass + 95))
ok(abs(s1['trail0'] - s2['trail0']) < 1e-9 and abs(s1['rollio_dentro'] - s2['rollio_dentro']) < 0.1, "traslazione: stessa geometria del fuso")

# 11) energia/torsione: coppia statica dispari e piccola rispetto alla dinamica a 4 m/s
ok(abs(coppia_statica(OGGI, 0)) < 1e-6, "coppia statica a 0")

# 12) toe statico: convergenza simmetrica, non rompe la simmetria
p = replace(OGGI, toe0=1.0)
ok(abs(pilota(p, 0)['L']['yaw'] - 1.0 * -1) < 0.1 and abs(pilota(p, 0)['R']['yaw'] - 1.0) < 0.1 and abs(pilota(p, 0)['rollio']) < 1e-9, "toe-in: sx -1, dx +1 (la dx a sinistra)")

# 13) numeri del 3D (MISURE_3D.md, Fusion v96): #001 = tacca -1 (12 gradi), foro dietro -> avancorsa +6,4; foro davanti -> -116
ok(OGGI.tau == -12 and OGGI.e == FORO_DIETRO and OGGI.s == 68.1 and OGGI.T == 926.2 and OGGI.L_ass == 1150 and OGGI.R == 266, "default = misure 3D v96")
s0 = Ruota(OGGI).stato(0)
ok(abs(s0['trail'] - 6.4) < 0.1 and abs(s0['px'] + 60.2) < 0.1 and abs(s0['scrub'] - 68.1) < 1e-6, f"#001: avancorsa {s0['trail']:.2f} impronta {s0['px']:.2f}")
ok(abs(Ruota(replace(OGGI, e=FORO_DAVANTI)).stato(0)['trail'] + 116.2) < 0.3, "tacca -1 foro davanti = -116")
ok(abs(Ruota(replace(OGGI, tau=-6)).stato(0)['trail'] - 34.0) < 0.1, "confronto -6 gradi foro dietro = +34")
sp = Ruota(replace(OGGI, tau=12, e=FORO_DAVANTI)).stato(0)['trail']
ok(-8 < sp < 0, f"specchio puro: avancorsa leggermente negativa ({sp:.1f}; il 3D dice circa -6,4)")
# 14) #001 oggi: stabile ma debole, e solo sopra una velocita' (la gravita' destabilizza, la forza laterale ~ v^2)
ok(rigidezze(OGGI)['tot'] > 0 and rigidezze(replace(OGGI, v=1))['tot'] < 0, "oggi: ritorno solo oltre ~8 km/h")
ok(rigidezze(replace(OGGI, tau=-6))['tot'] > 3 * rigidezze(OGGI)['tot'], "-6 gradi: ritorno piu' forte")
# 15) tacche discrete a KPI 0: rollio verso dentro solo con incidenza negativa, a tutti i fori
for tau in (-36, -24, -12, -6, 6, 12, 24, 36):
    for e in (FORO_DIETRO, FORO_DAVANTI):
        r = pilota(replace(OGGI, tau=tau, e=e), 25)['rollio']
        ok((r > 0) == (tau < 0), f"tacca {tau} foro {e}: rollio {r:.2f}")
# 16) la forma sola dell'avancorsa: foro davanti + tacche positive riporta avancorsa positiva e piu' ritorno di oggi
t2 = replace(OGGI, tau=24, e=FORO_DAVANTI)
ok(Ruota(t2).stato(0)['trail'] > 40 and rigidezze(t2)['tot'] > rigidezze(OGGI)['tot'] and pilota(t2, 25)['rollio'] < 0, "+24 foro davanti: stabile, rollio verso fuori")

if casi == 0:
    print("0 casi: FALLITO"); sys.exit(1)
print(f"test_cinematica: {casi} casi OK")
