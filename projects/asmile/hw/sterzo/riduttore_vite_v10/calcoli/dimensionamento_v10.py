"""Dimensionamento riduttore sterzo v10 (22/12/2026). Caso di progetto (Daniele 22/12: «dimensiono per 80 A»):
coppia sulla ruota 75 Nm = motore al limite di corrente 80 A (Kt fino a 0,068 Nm/A, 140KV vero) x 10 / rendimento
inverso allo spunto, cioe' il ciclista che forza il manubrio contro il motore. Piu' l'urto a fine corsa 26-85 Nm.
Coppia vite-ruota INVARIATA (z6/z60, m1,25, d1 13,1, a 44,05): cambia solo il materiale della ruota se serve.

Metodo: DIN 3996 nelle sue forme base (Ft2, tauF con Yeps 0,5, YF = 2,9 mx/sft2, Ygamma = 1/cos gamma; sigmaHm Hertz
medio con p*m = 1). Ammissibili: vedi MAT, con la fonte o "stima". Per i picchi rari (pochi secondi, pochi cicli)
confronto la tensione di taglio al piede con lo snervamento a taglio 0,58 Rp0,2 (deformazione permanente: MITCalc,
"nei denti in bronzo la deformazione plastica arriva prima della rottura"), per il continuo con tauFlim (fatica).
Uscita: tabella stampata + calcoli/esito_v10.json. Nessun numero e' preso dai file vecchi senza ricalcolo.
"""
import json
import math
import os

d = math.radians
MX, Z1, Z2, D1, AX = 1.25, 6, 60, 13.1, 20.0
D2 = Z2 * MX
A = (D1 + D2) / 2
G = math.atan(Z1 * MX / D1)
AN = math.atan(math.tan(d(AX)) * math.cos(G))
B2H = 10.0                        # larghezza portante della ruota (8,5-11,7 dal contato; 2mx*sqrt(q+1) = 8,5)
SFT2 = math.pi * MX / 2 - 0.04 + 2 * 1.5625 * math.tan(d(AX))   # corda al piede ruota ~3,0 mm
YF = 2.9 * MX / SFT2
YG = 1 / math.cos(G)
YE = 0.5

# EN 1982 (getti centrifugati GZ), minimi garantiti; sigmaHlim/tauFlim DIN 3996 da database KISSsoft/esempi
MAT = {
    'CuSn12-C-GZ (CC483K)': dict(Rp=150, Rm=280, E=98000, sHlim=425, tFlim=89, mu_k=1.00,
                                 fonte='EN 1982 Rp/Rm; sHlim 425/tFlim 89 stima (esempi DIN 3996)'),
    'CuSn12Ni2-C-GZ (CC484K)': dict(Rp=180, Rm=300, E=98000, sHlim=520, tFlim=90, mu_k=1.00,
                                    fonte='EN 1982; sHlim 520 / tFlim 90 esempio DIN 3996 (KISSsoft 03/2017, kadkraft)'),
    'CuAl10Fe5Ni5-C-GZ (CC333G)': dict(Rp=280, Rm=750, E=122000, sHlim=660, tFlim=120, mu_k=1.20,
                                       fonte='EN 1982 Rp 280 Rm 750; sHlim 660 / tFlim 120 STIMA da verificare; mu x1,2 stima'),
}


def eta(mu):
    rho = math.atan(mu / math.cos(AN))
    return math.tan(G) / math.tan(G + rho), math.tan(G - rho) / math.tan(G)


def tauF(T2):
    Ft2 = 2000 * T2 / D2
    return Ft2 / (B2H * MX) * YE * YF * YG


def sigH(T2, E2):
    Ered = 2 / ((1 - 0.3 ** 2) / 210000 + (1 - 0.35 ** 2) / E2)
    return 4 / math.pi * math.sqrt(1.0 * T2 * 1000 * Ered / A ** 3)


CASI = {'continuo 14 Nm': 14.0, 'picco motore avanti 43 Nm': 43.0, 'ciclista contro motore 80 A 75 Nm': 75.0}
out = {'geometria': dict(a=A, gamma=math.degrees(G), alpha_n=math.degrees(AN), YF=YF, b2H=B2H), 'materiali': {}}
print('a %.2f  gamma %.3f  alpha_n %.2f  YF %.2f  b2H %g' % (A, math.degrees(G), math.degrees(AN), YF, B2H))
for nome, p in MAT.items():
    ty = 0.58 * p['Rp']
    r = {}
    print('\n' + nome, '-', p['fonte'])
    for caso, T in CASI.items():
        tf, sh = tauF(T), sigH(T, p['E'])
        lim_t = p['tFlim'] if T <= 14 else ty
        lim_h = p['sHlim']
        r[caso] = dict(tauF=round(tf, 1), SF=round(lim_t / tf, 2), sigH=round(sh), SH=round(lim_h / sh, 2))
        print('  %-34s tauF %5.1f MPa (amm %5.1f) SF %.2f | sigmaH %4.0f (lim %d) SH %.2f' % (caso, tf, lim_t, lim_t / tf, sh, lim_h, lim_h / sh))
    eb = {k: round(eta(mu * p['mu_k'])[1], 2) for k, mu in (('moto_mu0.10', 0.10), ('spunto_mu0.15', 0.15))}
    ef = round(eta(0.10 * p['mu_k'])[0], 2)
    print('  rendimento inverso', eb, ' avanti (mu 0,10)', ef)
    out['materiali'][nome] = dict(casi=r, eta_inverso=eb, eta_avanti=ef, fonte=p['fonte'])

# coppia di progetto ricalcolata con l'attrito della ruota scelta (CuAl: allo spunto mu 0,18)
for kt in (0.0516, 0.068):
    for mu in (0.15, 0.18):
        print('Kt %.4f 80 A, spunto mu %.2f -> T2 contro motore %.1f Nm' % (kt, mu, kt * 80 * 10 / eta(mu)[1]))

# alternativa: limitatore a frizione tra anello e mozzo (V1) tarato 40 Nm -> CuSn12 basta
print('\nlimitatore 40 Nm con CuSn12: tauF %.1f vs %.1f -> SF %.2f' % (tauF(40), 0.58 * 150, 0.58 * 150 / tauF(40)))

# fine corsa: inerzia rotore 6354 ~2,5e-4 kg m2 (stima) x i^2 = 0,025 kg m2 al manubrio
J = 2.5e-4 * 100
for w in (3.0, 6.0):
    E = 0.5 * J * w ** 2
    for k, chi in ((5000, 'battuta rigida'), (1000, 'tampone PU 90A 10x10x5 a r40')):
        print('urto %.0f rad/s, %s k %d Nm/rad -> %.0f Nm' % (w, chi, k, math.sqrt(2 * E * k)))

os.makedirs(os.path.dirname(os.path.abspath(__file__)), exist_ok=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'esito_v10.json'), 'w') as f:
    json.dump(out, f, indent=1, ensure_ascii=False)


# ================================================================== parte 2: pezzi intorno alla coppia (v10)
print('\n=== v10: pezzi ===')
MU_CUAL = 0.10 * 1.2


def forze(T2, mu=MU_CUAL):
    rho = math.atan(mu / math.cos(AN))
    Ft2 = 2000 * T2 / D2                       # tangenziale ruota = assiale vite
    Ft1 = Ft2 * math.tan(G + rho)              # tangenziale vite = assiale ruota
    Fr = Ft2 * math.tan(AN) * math.cos(rho) / math.cos(G + rho)
    return Ft2, Ft1, Fr


E_ACC = 210000.0
X6900, X6002 = -28.9, 35.8                     # centri cuscinetti vite v10 (v9: -44 / +42,5)
res = {}
for nome, (xa, xb) in (('v9', (-44.0, 42.5)), ('v10', (X6900, X6002))):
    a_, b_ = -xa, xb
    L = a_ + b_
    Ieq = math.pi * 11.0 ** 4 / 64             # filetto: nocciolo 9,975 + denti; perni 10/15 -> Ø11 equivalente
    for T2 in (14.0, 75.0):
        Ft2, Ft1, Fr = forze(T2)
        F = math.hypot(Ft1, Fr)
        dl = F * a_ ** 2 * b_ ** 2 / (3 * E_ACC * Ieq * L)
        res['%s_%g' % (nome, T2)] = round(dl, 4)
        print('%s campata %.1f  T2 %g: F radiale %.0f N  freccia %.4f mm' % (nome, L, T2, F, dl))
print('freccia v10/v9 = %.2f' % (res['v10_14'] / res['v9_14']))

# cuscinetti (SKF: 6002 C 5,85 C0 2,85; 6900 C 2,7? C0 1,27; 6003 C 6,37 C0 3,25)
for T2 in (14.0, 75.0):
    Ft2, Ft1, Fr = forze(T2)
    L = -X6900 + X6002
    R6002 = math.hypot(Ft1, Fr) * (-X6900) / L + Ft2 * (D1 / 2) / L
    P0 = max(R6002, 0.6 * R6002 + 0.5 * Ft2)
    print('T2 %g: vite Fa %.0f N -> 6002 Fr %.0f  P0 %.0f  s0 %.2f' % (T2, Ft2, R6002, P0, 2850 / P0))
    # albero ruota: Fa = Ft1, carico radiale Ft2/Fr diviso sui due (campata -13,5 .. 21,5 ~ simmetrico)
    Fa2 = Ft1
    Rr = math.hypot(Ft2, Fr) * 0.6 + Ft1 * (D2 / 2) / 35.0 * 0.5
    print('        ruota Fa %.0f N -> 6003 (giu) s0 %.2f, 6002 (su) s0 %.2f; radiale ~%.0f' % (
        Fa2, 3250 / max(Rr, 0.6 * Rr + 0.5 * Fa2), 2850 / max(Rr, 0.6 * Rr + 0.5 * Fa2), Rr))

T = 75.0
# V1: anello CuAl su flangia d'acciaio, 6 M4 8.8 + 2 spine Ø4 su Ø54
r = 27.0
F_spina = T * 1000 / r / 2
print('\nV1: spina Ø4 taglio %.0f MPa, pressione sul labbro 4 mm %.0f MPa (CuAl Rp 280)' % (F_spina / (math.pi * 4), F_spina / (4 * 4)))
Fv = 4500.0                                    # precarico M4 8.8 a 3 Nm circa
print('V1: attrito 6 M4 (mu 0,15) = %.0f Nm' % (6 * Fv * 0.15 * r / 1000))
# V2: mozzo CuAl Ø32, foro Ø18, chiavetta 6x6 testa piana l 16 + Loctite 638
for tau in (8.0, 25.0):
    print('V2: Loctite 638 su Ø18x16 a %.0f MPa = %.0f Nm' % (tau, tau * math.pi * 18 * 16 * 9 / 1000))
print('V2: chiavetta 6x6 B l16 sola: p mozzo %.0f MPa; parete mozzo sopra la cava %.1f mm' % (2 * T * 1000 / (18 * 16 * 2.5), 16 - (9 + 2.8)))
# alberi 42CrMo4+QT (Rp >= 650 per d<=40, EN 10083-3)
for d_, nome in ((16.0, 'uscita Ø16'), (18.0, 'sotto la ruota Ø18'), (17.0, 'perno 6003 Ø17')):
    print('%s: tau %.0f MPa (snervamento a taglio ~%.0f)' % (nome, 16 * T * 1000 / (math.pi * d_ ** 3), 0.58 * 650))
print('uscita 5x5 A l28 (l eff 23): p %.0f MPa sul mozzo del giunto (acciaio)' % (2 * T * 1000 / (16 * 23 * 2.0)))
print('motore: foro a D 10/8,5 l 22, coppia 0,068x80 = %.1f Nm -> pressione sul piano ~%.0f MPa' % (
    0.068 * 80, 0.068 * 80 * 1000 / (0.5 * 7.1 * 22 * 2.5)))
