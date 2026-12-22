"""Dimensionamento riduttore sterzo v11 (22/12/2026), dopo il secondo giro dei controagenti sulla v10 (A2 VETO, B2 VETO).

Caso di progetto (Daniele 22/12: «No, dimensiono per 80 A»): il ciclista forza il manubrio contro il motore tenuto al
limite di corrente 80 A. La coppia alla ruota e' Kt x 80 x 10 / rendimento inverso ALLO SPUNTO. Con il CuAl e il grasso
l'attrito allo spunto arriva a mu 0,18 (A2): T2 di progetto = 90 Nm, non 75 come nella v10.
L'urto a fine corsa (26-85 Nm con battuta rigida) NON e' un caso di questa scatola: il tampone in elastomero sul giunto
di sterzo (<= 30 Nm) e il rallentamento software sono un'interfaccia OBBLIGATORIA (nota sul foglio d'assieme RV11-08).

Coppia vite-ruota invariata (z6/z60, mx 1,25, d1 13,1, a 44,05). Forze:
  rider contro motore (ruota trascina, retro-moto allo spunto): Fa1 = Ft2 = 2 T2 / d2; Ft1 = Fa2 = Ft2 tan(gamma - rho)
  motore che spinge (avanti): Ft1 = 2 Tm / d1; Ft2 = Ft1 / tan(gamma + rho)
  Fr = Ft2 tan(alpha_n) cos(rho) / cos(gamma -+ rho)
Tutti i numeri ricalcolati qui; ammissibili con la fonte o "STIMA". Uscita: tabella stampata + esito_v11.json.
"""
import json
import math
import os

d = math.radians
QUI = os.path.dirname(os.path.abspath(__file__))
MX, Z1, Z2, D1, AX = 1.25, 6, 60, 13.1, 20.0
D2 = Z2 * MX
A = (D1 + D2) / 2
G = math.atan(Z1 * MX / D1)
AN = math.atan(math.tan(d(AX)) * math.cos(G))
Q = D1 / MX
B2H = 2 * MX * math.sqrt(Q + 1)                 # larghezza portante della ruota 8,47 (A2: non 10)
SFT2 = math.pi * MX / 2 - 0.04 + 2 * 1.5625 * math.tan(d(AX))
YF, YG, YE = 2.9 * MX / SFT2, 1 / math.cos(G), 0.5
OUT = {}


def rho(mu):
    return math.atan(mu / math.cos(AN))


def eta(mu):
    r = rho(mu)
    return math.tan(G) / math.tan(G + r), math.tan(G - r) / math.tan(G)


def riga(k, val, nota=''):
    print('  %-58s %s %s' % (k, val, nota))


# ------------------------------------------------------------------ 1. carico di progetto
print('== 1. carico di progetto (80 A) ==')
T2 = {}
for kt in (0.0516, 0.068):
    for mu in (0.12, 0.15, 0.18):
        T2[(kt, mu)] = kt * 80 * 10 / eta(mu)[1]
        riga('Kt %.4f, spunto mu %.2f: eta_inv %.3f' % (kt, mu, eta(mu)[1]), '-> T2 %.1f Nm' % T2[(kt, mu)])
T2D = math.ceil(max(T2.values()))
TM = 0.068 * 80
riga('T2 di progetto', '%d Nm' % T2D, '(Kt 0,068, mu 0,18)')
OUT['T2_progetto'] = T2D


def forze_retro(T, mu=0.18):
    r = rho(mu)
    Ft2 = 2000 * T / D2
    Ft1 = Ft2 * math.tan(G - r)
    Fr = Ft2 * math.tan(AN) * math.cos(r) / math.cos(G - r)
    return Ft2, Ft1, Fr


def forze_avanti(Tm, mu=0.12):
    r = rho(mu)
    Ft1 = 2000 * Tm / D1
    Ft2 = Ft1 / math.tan(G + r)
    Fr = Ft2 * math.tan(AN) * math.cos(r) / math.cos(G + r)
    return Ft2, Ft1, Fr


CASI = {'continuo 14 Nm (avanti)': forze_avanti(14.0 / 10 / eta(0.12)[0]),
        'motore 80 A avanti': forze_avanti(TM),
        'ciclista contro motore %d Nm' % T2D: forze_retro(T2D),
        'fine corsa con tampone 30 Nm (avanti)': forze_avanti(30.0 / 10 / eta(0.12)[0])}
print('\n== 2. forze (Fa vite = Ft2, Fa ruota = Ft1) ==')
for k, (Ft2, Ft1, Fr) in CASI.items():
    riga(k, 'T2 %.1f Nm  Ft2 %.0f  Ft1 %.0f  Fr %.0f N' % (Ft2 * D2 / 2000, Ft2, Ft1, Fr))
OUT['forze'] = {k: [round(x) for x in f] for k, f in CASI.items()}

# ------------------------------------------------------------------ 3. denti CuAl10Fe5Ni5-C-GZ (CC333G)
# EN 1982 GZ: Rp0,2 >= 280, Rm >= 650 (Zollern ZGF datasheet 21210, Metal Center CC333G): A2 22/12 ha corretto Rm 750 -> 650.
# sigmaHlim 660, tauFlim 120: STIMA (tabella DIN 3996:2019 non consultata). Picco raro: taglio al piede contro 0,58 Rp.
RP, RM, E2 = 280.0, 650.0, 122000.0
print('\n== 3. denti CuAl10Fe5Ni5-C, b2H %.2f ==' % B2H)
den = {}
for T, lim_t, nome in ((14.0, 120.0, 'continuo'), (43.0, 0.58 * RP, 'avanti 80 A'), (T2D, 0.58 * RP, 'progetto')):
    Ft2 = 2000 * T / D2
    tf = Ft2 / (B2H * MX) * YE * YF * YG
    Ered = 2 / ((1 - 0.3 ** 2) / 210000 + (1 - 0.35 ** 2) / E2)
    sh = 4 / math.pi * math.sqrt(T * 1000 * Ered / A ** 3)
    den[nome] = dict(T=T, tauF=round(tf, 1), SF=round(lim_t / tf, 2), sigH=round(sh), SH=round(660 / sh, 2))
    riga('%s %.0f Nm' % (nome, T), 'tauF %.1f (amm %.0f) SF %.2f | sigmaH %.0f (660 stima) SH %.2f' % (tf, lim_t, lim_t / tf, sh, 660 / sh))
riga('soglia di snervamento Hertz CuAl ~1,67 Rp', '%.0f MPa' % (1.67 * RP), '-> a 90 Nm segni sul fianco possibili (A2)')
OUT['denti'] = den

# ------------------------------------------------------------------ 4. vite: freccia sull'albero a gradini vero
# x globale: mesh a 0; cuscinetti O (schiena contro schiena): 7000AC -36,3..-28,3, 7002AC 31,3..40,3.
# centri di pressione dei 25 gradi: a = B/2 + (d+D)/2 tan25 / 2 ~ verso l'esterno; uso il centro geometrico (conservativo
# per la freccia: l'O allarga la campata effettiva).
XA, XB = -32.3, 35.8
E_ACC = 210000.0


def diam(x):
    """(De, Di) della vite v11 alla x globale (foro motore Ø10 da x 22 a 47)."""
    if x < -18:
        De, Di = 10.0, 0.0
    elif x < 18:
        De, Di = 9.975, 0.0                        # nocciolo (i denti irrigidiscono: conservativo)
    elif x < 29.3:
        De, Di = 15.0, 0.0
    elif x < 31.3:
        De, Di = 18.0, 0.0
    else:
        De, Di = 15.0, 0.0
    if x > 22.0:
        Di = 10.0
    return De, Di


def freccia(P, Mc):
    """trave appoggiata in XA, XB, forza P e coppia Mc a x=0; freccia in x=0 per lavori virtuali (Mohr)."""
    L = XB - XA
    a = -XA
    Ra_P = P * (XB - 0) / L
    Ra_M = -Mc / L
    n = 4000
    dx = L / n
    s = 0.0
    for i in range(n):
        x = XA + (i + 0.5) * dx
        M = (Ra_P + Ra_M) * (x - XA) - (P * x if x > 0 else 0) + (Mc if x > 0 else 0)
        m = (XB / L) * (x - XA) - (x if x > 0 else 0)
        De, Di = diam(x)
        I = math.pi * (De ** 4 - Di ** 4) / 64
        s += M * m / (E_ACC * I) * dx
    return s


print('\n== 4. vite: freccia, campata %.1f (v10 64,7, v9 86,5) ==' % (XB - XA))
fr = {}
for k, (Ft2, Ft1, Fr) in CASI.items():
    P = math.hypot(Ft1, Fr)
    dl = freccia(P, Ft2 * D1 / 2)
    fr[k] = round(dl * 1000)
    riga(k, 'F radiale %.0f N -> freccia %.0f um' % (P, dl * 1000), '(DIN: 0,04 sqrt(m) = %.0f um)' % (40 * math.sqrt(MX)))
OUT['freccia_um'] = fr

# ------------------------------------------------------------------ 5. cuscinetti vite: 7002AC (+X) e 7000AC (-X) a O
# C0r: NSK 7002A5 3,25 kN, 7000A5 2,41 kN (25 gradi), Cr 7,55 / 6,50 kN (scheda NSK). X0 0,5 Y0 0,38. Generici 7002AC/7000AC
# hanno valori simili: chiedere la scheda del fornitore (rif. NSK).
print('\n== 5. cuscinetti vite (O, gioco 0,005-0,015 a freddo) ==')
C0 = {'7000AC': 2410.0, '7002AC': 3250.0}
CR = {'7000AC': 6500.0, '7002AC': 7550.0}
cv = {}
for k, (Ft2, Ft1, Fr) in CASI.items():
    P = math.hypot(Ft1, Fr)
    L = XB - XA
    Mc = Ft2 * D1 / 2
    Rb = P * (-XA) / L + Mc / L
    Ra = P - P * (-XA) / L + Mc / L
    for nome, Fr_b, Fr_o in (('7002AC', Rb, Ra), ('7000AC', Ra, Rb)):
        Fa = Ft2 + 0.68 * Fr_o * 0                    # gioco ~0: la spinta esterna va tutta sul cuscinetto caricato
        Fa = max(Fa, 0.68 * Fr_b)
        P0 = max(Fr_b, 0.5 * Fr_b + 0.38 * Fa)
        cv['%s %s' % (k, nome)] = dict(Fr=round(Fr_b), Fa=round(Fa), s0=round(C0[nome] / P0, 2))
        riga('%s  %s' % (k, nome), 'Fr %.0f Fa %.0f P0 %.0f s0 %.2f' % (Fr_b, Fa, P0, C0[nome] / P0))
# vita al continuo: vite a 1000 giri/min
Ft2, Ft1, Fr = CASI['continuo 14 Nm (avanti)']
for nome in C0:
    Fr_b = math.hypot(Ft1, Fr) / 2
    Pd = 0.41 * Fr_b + 0.87 * Ft2 if Ft2 / Fr_b > 0.68 else Fr_b
    L10 = (CR[nome] / Pd) ** 3
    riga('vita %s al continuo' % nome, 'P %.0f N  L10 %.0f Mgiri = %.0f h a 1000 giri/min' % (Pd, L10, L10 * 1e6 / 60000))
OUT['cuscinetti_vite'] = cv

# ghiere KM: KM0 (M10x0,75) e KM02 (M15x1): taglio del filetto della vite (zona non cementata, Rm ~ 600)
for nome, dmin, Lf in (('KM0 M10x0,75', 9.19, 4.0), ('KM02 M15x1', 13.92, 5.0)):
    Asf = math.pi * dmin * Lf * 0.75
    riga('ghiera %s' % nome, 'portata a taglio ~%.1f kN (0,6 x 600 MPa) contro %.1f kN' % (Asf * 0.6 * 600 / 1000, 2000 * T2D / D2 / 1000))

# ------------------------------------------------------------------ 6. cuscinetti ruota: 6203 fisso sotto, 6002 flottante sopra
# SKF: 6203 C 9,95 C0 4,75 kN; 6002 C 5,85 C0 2,85. Assiale max: serie 2 0,5 C0; serie 0 0,25 C0 (SKF, rilievo A2).
ZF, ZL = -14.5, 21.5                                  # centri 6203 e 6002
R2 = D2 / 2
print('\n== 6. cuscinetti ruota (6203 fisso, 6002 flottante) ==')
cr = {}
for k, (Ft2, Ft1, Fr) in CASI.items():
    L = ZL - ZF
    # piano tangenziale: Ft2 a z 0; piano radiale: Fr a z 0 + momento Fa2 x R2 (segno peggiore)
    t_f, t_l = Ft2 * ZL / L, Ft2 * (-ZF) / L
    m = Ft1 * R2 / L
    r_f = abs(Fr * ZL / L) + m
    r_l = abs(Fr * (-ZF) / L) + m
    Ff, Fl = math.hypot(t_f, r_f), math.hypot(t_l, r_l)
    P0f = max(Ff, 0.6 * Ff + 0.5 * Ft1)
    cr[k] = dict(F6203=round(Ff), Fa=round(Ft1), s0_6203=round(4750 / P0f, 2), F6002=round(Fl), s0_6002=round(2850 / Fl, 2),
                 Fa_su_C0=round(Ft1 / 4750, 2))
    riga(k, '6203 Fr %.0f Fa %.0f s0 %.2f (Fa/C0 %.2f, max 0,5) | 6002 Fr %.0f s0 %.2f' % (Ff, Ft1, 4750 / P0f, Ft1 / 4750, Fl, 2850 / Fl))
OUT['cuscinetti_ruota'] = cr
riga('anello DIN 472-40 / 471-17, labbro 1 mm', 'taglio labbro a r 20: %.1f MPa' % (CASI['motore 80 A avanti'][1] / (2 * math.pi * 20 * 1.0)))

# ------------------------------------------------------------------ 7. mozzi
T = float(T2D)
print('\n== 7. collegamenti a %d Nm ==' % T2D)
# V1: 6 M4 8.8 su PCD 54; precarico 4 kN a 2,6 Nm, assestamento -1,5 kN; mu 0,12; poi spine alesate insieme
r = 27.0
Tf = 6 * (4000 - 1500) * 0.12 * r / 1000
F1 = (T - Tf) * 1000 / r
riga('V1 attrito 6 M4 (dopo assestamento)', '%.0f Nm; resto sulle spine %.0f N' % (Tf, F1 * r / 1000 * 1000 / r))
for n_sp, txt in ((1, 'una sola spina porta'), (2, 'spine alesate insieme')):
    F = F1 / n_sp
    riga('V1 %s' % txt, 'tau spina Ø4 %.0f MPa, pressione sul labbro (4) %.0f MPa (Rp 280: SF %.2f)' % (
        F / (math.pi * 4), F / (4 * 4), 280 / (F / 16)))
# V2: linguetta A 6x6x22 (l eff 16) nel mozzo Ø32x22,2 + Loctite 638 con attivatore
p_k = 2 * T * 1000 / (18 * 16 * 2.5)
riga('V2 linguetta A 6x6x22 da sola', 'p mozzo %.0f MPa (Rp 280: SF %.2f)' % (p_k, 280 / p_k))
for tau, txt in ((10.0, 'Loctite 638 su bronzo, 25 MPa x 0,4'), (15.0, '25 MPa x 0,6')):
    riga('V2 %s' % txt, 'Ø18 x 22: %.0f Nm' % (tau * math.pi * 18 * 22 * 9 / 1000))
# V2 anima t = 8: striscia a sbalzo dal mozzo r 16, carico assiale Fa2 al primitivo
for t in (6.0, 8.0):
    Fa2 = CASI['motore 80 A avanti'][1]
    Mr = Fa2 * (R2 - 16) / (2 * math.pi * 16)
    riga('V2 anima t %.0f, Fa2 %.0f N' % (t, Fa2), 'sigma %.0f MPa (x Kt 2 al raccordo = %.0f) contro Rp 280' % (6 * Mr / t ** 2, 12 * Mr / t ** 2))
# uscita Ø16 h6, linguetta A 5x5x28 (l eff 23), mozzo del giunto in acciaio t2 2,3
riga('uscita Ø16 42CrMo4+QT', 'tau %.0f MPa (snerv. a taglio ~377)' % (16 * T * 1000 / (math.pi * 16 ** 3)))
riga('linguetta 5x5x28 sul mozzo del giunto (t2 2,3)', 'p %.0f MPa (acciaio C45 Rp >= 370)' % (2 * T * 1000 / (16 * 23 * 2.3)))
# motore: foro a D gioco ~0 + Loctite 641 sulla parte tonda
Ab = 0.8 * math.pi * 10 * 22
riga('motore: Loctite 641 su ~80% di Ø10x22', '%.1f Nm a 4 MPa di progetto contro %.1f Nm' % (4 * Ab * 5 / 1000, TM))
# viti motore M4x18: avvitamento 4,5 nel motore
Fstrip = math.pi * 4 * 4.5 * 0.75 * 170
riga('M4x18 avvitamento 4,5 in Al', 'strappo ~%.1f kN, precarico a 1,5 Nm ~%.1f kN, coppia di reazione %.0f N/vite' % (
    Fstrip / 1000, 1.5 / (0.2 * 0.004) / 1000, TM / (4 * 0.022)))
riga('coperchio M3x14: avvitamento 6 in 6082', 'strappo ~%.1f kN' % (math.pi * 3 * 6 * 0.75 * 170 / 1000))

# ------------------------------------------------------------------ 8. catena del gioco fino al manubrio
print('\n== 8. catena del gioco (sul d2, mm) ==')
cat = [('denti: sx1 1,903 (0/-0,02), interasse +0,03/0 (B2)', 0.060, 0.102),
       ('giochi radiali: C2 + accoppiamenti, posizione coperchio (ø0,02)', 0.0, 0.015),
       ('vite: gioco assiale O regolato con la ghiera, a freddo', 0.005, 0.015),
       ('ruota: gioco assiale del 6203 C2 montato x tan(29,8) = 0,57', 0.0, 0.040),
       ('uscita: linguetta 5x5 P9/P9 + mozzo a morsetto', 0.0, 0.0)]
lo = hi = 0.0
for k, a, b in cat:
    lo += a; hi += b
    riga(k, '%.3f - %.3f' % (a, b))
deg = lambda j: math.degrees(j / R2)
riga('TOTALE sul d2', '%.3f - %.3f mm = %.2f - %.2f gradi al manubrio' % (lo, hi, deg(lo), deg(hi)))
riga('collaudo: braccio 50 mm sull\'uscita, vite bloccata', 'gioco <= %.2f mm' % (hi * 50 / R2))
OUT['gioco'] = dict(min=round(lo, 3), max=round(hi, 3), gradi=[round(deg(lo), 2), round(deg(hi), 2)], collaudo_50=round(hi * 50 / R2, 2))
# dilatazione: vasca 6082 (23,4e-6) vs vite acciaio (11,5e-6) fra le spalle -28,3 e 31,3, +20 K
riga('O vite: dilatazione differenziale +20 K', '%.3f mm (precarico in piu\': gioco a freddo >= 0,005)' % (59.6 * 11.9e-6 * 20))

with open(os.path.join(QUI, 'esito_v11.json'), 'w') as f:
    json.dump(OUT, f, indent=1, ensure_ascii=False)
print('\nok -> esito_v11.json')
