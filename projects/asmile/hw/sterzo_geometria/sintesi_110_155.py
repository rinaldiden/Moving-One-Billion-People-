"""Sintesi del leveraggio Ackermann di Asmile con biella centrale 110 mm e braccetto sul fuso a 155 mm davanti al perno
(Daniele 31/12/2026, R225: «biella centrale 110 mm e fissaggio sulla ruota davanti al perno circa 155 mm per avere il
rapporto bello in guida. ridammi punti esatti dove fissare aste di sterzo per avere sterzata perfetta»).

Vista dall'alto, piana. x avanti, y sinistra, mm, origine a terra sotto il centro dell'asse anteriore (MISURE_3D.md).
  perni di sterzo (0, +-395); asse del piantone = perno della biella (55, 0); asse posteriore x = -1150.
  ruota nel foro DIETRO come #001: centro ruota 61,6 dietro il perno, piano ruota 68,1 fuori dal perno.
  biella: i due snodi delle aste a 110 dall'asse del piantone, simmetrici (55+cx, +-cy), cx^2+cy^2 = 110^2.
  cy > 0: l'asta sinistra va allo snodo di sinistra (aste aperte); cy < 0: l'asta sinistra va allo snodo di DESTRA
  (aste incrociate, su due quote diverse della biella). Con le aste aperte e il braccetto a 155 dentro la gomma
  (wy <= 415) l'Ackermann non si ottiene: il braccetto dovrebbe puntare a y 448 (retta perno-centro asse dietro).
  braccetto: snodo sul fuso a (155, +-wy) a ruote dritte, wy <= 415 (gomma da y 433, testina + gioco).
Ackermann esatto: le due ruote rotolano senza strisciare attorno allo stesso punto della retta dell'asse posteriore,
con le impronte vere (che si spostano quando la ruota gira, perche' stanno 61,6 dietro e 68,1 fuori dal perno).
Uso: python3 sintesi_110_155.py            (stampa soluzione e tabella)
     python3 sintesi_110_155.py --test     (fallisce se l'errore supera SOGLIA_ERR o i vincoli non tengono)
"""
import math, sys
KP = 395.0; PV = (55.0, 0.0); XR = -1150.0
OFF = (-61.6, 68.1)            # impronta rispetto al perno, ruota sinistra a sterzo 0
RB = 110.0; WX = 155.0; WY_MAX = 415.0
CORSA = 50.0                   # gradi di piantone per parte
SOGLIA_ERR = 1.0               # gradi: errore massimo ammesso sull'angolo della ruota interna (test)
TRASM_MIN = 40.0               # gradi: angolo minimo fra asta e braccetto / asta e biella

def rot(p, c, a):
    s, co = math.sin(a), math.cos(a); x, y = p[0]-c[0], p[1]-c[1]
    return (c[0]+co*x-s*y, c[1]+s*x+co*y)

def impronta(lato, d):         # lato +1 sinistra, -1 destra; d angolo ruota (+ = verso sinistra), rad
    K = (0.0, lato*KP); o = (OFF[0], lato*OFF[1])
    return rot((K[0]+o[0], K[1]+o[1]), K, d)

def yO(lato, d):               # dove la normale al piano ruota per l'impronta taglia la retta dell'asse posteriore
    P = impronta(lato, d); n = (-math.sin(d), math.cos(d))
    t = (XR-P[0])/n[0]; return P[1]+t*n[1]

def ideale_interna(do):        # curva a sinistra: esterna = destra (do), interna = sinistra
    if do < 1e-7: return 0.0
    y = yO(-1, do)
    lo, hi = do, math.radians(89)
    f = lambda di: yO(+1, di)-y
    for _ in range(100):
        m = 0.5*(lo+hi)
        if (f(lo) > 0) == (f(m) > 0): lo = m
        else: hi = m
    return 0.5*(lo+hi)

def classica_interna(do):      # cot(do) - cot(di) = 2*KP / passo (impronte ignorate)
    if do < 1e-7: return 0.0
    c = 1/math.tan(do)-2*KP/(-XR)
    return math.atan(1/c) if c > 0 else math.pi/2

def ruota(K, W0, C, L, guess):  # angolo del fuso (attorno a K) con |W(d) - C| = L, la radice vicina a guess
    f = lambda d: math.dist(rot(W0, K, d), C)-L
    best = None; a = guess-0.5; n = 200; h = 1.0/n
    for i in range(n):
        x0, x1 = a+i*h, a+(i+1)*h
        if f(x0)*f(x1) <= 0:
            lo, hi = x0, x1
            for _ in range(60):
                m = 0.5*(lo+hi)
                if f(lo)*f(m) <= 0: hi = m
                else: lo = m
            r = 0.5*(lo+hi)
            if best is None or abs(r-guess) < abs(best-guess): best = r
    return best

def ang(u, v):
    c = (u[0]*v[0]+u[1]*v[1])/(math.hypot(*u)*math.hypot(*v)); return math.degrees(math.acos(max(-1, min(1, c))))

def dist_seg(p, a, b):
    ab = (b[0]-a[0], b[1]-a[1]); t = max(0, min(1, ((p[0]-a[0])*ab[0]+(p[1]-a[1])*ab[1])/(ab[0]**2+ab[1]**2)))
    return math.dist(p, (a[0]+t*ab[0], a[1]+t*ab[1]))

def simula(cy, wy, corsa=CORSA, n=50):
    """Sterzo a sinistra da 0 a corsa (simmetrico a destra). Ritorna righe o None se il leveraggio si blocca."""
    cx = math.sqrt(RB*RB-cy*cy)
    KL, KR = (0.0, KP), (0.0, -KP); WL, WR = (WX, wy), (WX, -wy)
    CL0, CR0 = (PV[0]+cx, cy), (PV[0]+cx, -cy)
    LL, LR = math.dist(WL, CL0), math.dist(WR, CR0)
    righe = []; gL = gR = 0.0
    for i in range(n+1):
        th = math.radians(corsa)*i/n
        CL, CR = rot(CL0, PV, th), rot(CR0, PV, th)
        dL, dR = ruota(KL, WL, CL, LL, gL), ruota(KR, WR, CR, LR, gR)
        if dL is None or dR is None: return None
        gL, gR = dL, dR
        WLt, WRt = rot(WL, KL, dL), rot(WR, KR, dR)
        tr = min(ang((WLt[0]-KL[0], WLt[1]-KL[1]), (CL[0]-WLt[0], CL[1]-WLt[1])),
                 ang((WRt[0]-KR[0], WRt[1]-KR[1]), (CR[0]-WRt[0], CR[1]-WRt[1])))
        tr = min(tr, 180-tr)
        tb = min(ang((CL[0]-PV[0], CL[1]-PV[1]), (WLt[0]-CL[0], WLt[1]-CL[1])),
                 ang((CR[0]-PV[0], CR[1]-PV[1]), (WRt[0]-CR[0], WRt[1]-CR[1])))
        tb = min(tb, 180-tb)
        pt = min(dist_seg(PV, CL, WLt), dist_seg(PV, CR, WRt))     # distanza delle aste dall'asse del piantone
        di, do = dL, dR                                            # sinistra interna, destra esterna
        ide = ideale_interna(do) if do > 0 else 0.0
        righe.append(dict(th=math.degrees(th), di=math.degrees(di), do=math.degrees(do), ide=math.degrees(ide),
                          cla=math.degrees(classica_interna(do)) if do > 0 else 0.0, err=math.degrees(di-ide),
                          tr=tr, tb=tb, piantone=pt))
    return dict(cx=cx, cy=cy, wy=wy, LL=LL, LR=LR, righe=righe)

def punteggio(s):
    if s is None: return None
    r = s['righe']
    if any(x['do'] <= 0 and x['th'] > 0 for x in r): return None
    if min(min(x['tr'], x['tb']) for x in r) < TRASM_MIN: return None
    if min(x['piantone'] for x in r) < 24+8: return None       # tubo piantone R24 + testina
    return max(abs(x['err']) for x in r[1:])

def cerca(cys, wys=None, fine=True):
    wys = wys or [WY_MAX-k for k in range(0, 91)]
    best = None
    for cy in cys:
        for wy in wys:
            p = punteggio(simula(cy, wy, n=10))
            if p is not None and (best is None or p < best[0]): best = (p, cy, wy)
    if best is None or not fine: return best
    p0, cy0, wy0 = best
    for dcy in [x*0.1 for x in range(-20, 21)] if len(cys) > 1 else [0.0]:
        for dwy in [x*0.1 for x in range(-10, 11)]:
            cy, wy = cy0+dcy, min(WY_MAX, wy0+dwy)
            if not min(cys) <= cy <= max(cys): continue
            p = punteggio(simula(cy, wy, n=20))
            if p is not None and p < best[0]: best = (p, cy, wy)
    return best

def stampa(s, titolo):
    print('==', titolo, '(aste INCROCIATE)' if s['cy'] < 0 else '(aste aperte)')
    print('  asta SINISTRA: biella (%.1f, %+.1f) -> fuso sinistro (%.1f, %+.1f)' % (PV[0]+s['cx'], s['cy'], WX, s['wy']))
    print('  asta DESTRA:   biella (%.1f, %+.1f) -> fuso destro   (%.1f, %+.1f)' % (PV[0]+s['cx'], -s['cy'], WX, -s['wy']))
    print('  [biella %.0f dal piantone (55,0); braccetto %.1f dal perno]' % (RB, math.dist((WX, s['wy']), (0, KP))))
    print('  asta: %.1f mm (centro snodo - centro snodo), uguali a dx e sx' % s['LL'])
    r = s['righe']
    print('  piantone  interna  esterna  ideale  errore  classica  trasm  biella')
    for x in r:
        if round(x['th']) % 5 == 0 and abs(x['th']-round(x['th'])) < 1e-6:
            print('  %6.0f  %7.2f  %7.2f  %6.2f  %+6.2f  %7.2f  %5.0f  %5.0f' % (x['th'], x['di'], x['do'], x['ide'], x['err'], x['cla'], x['tr'], x['tb']))
    a1 = r[1]; print('  rapporto piantone/ruota al centro: %.2f ; errore max %.2f gradi; trasmissione min %.0f' %
                    (a1['th']/((a1['di']+a1['do'])/2), max(abs(x['err']) for x in r[1:]), min(min(x['tr'], x['tb']) for x in r)))

def main():
    b = cerca([float(c) for c in range(-110, 111, 2)])
    s = simula(b[1], b[2], n=50)
    stampa(s, 'MIGLIORE: biella 110 dal piantone, braccetto a 155 davanti al perno')
    s40 = simula(b[1], b[2], corsa=40, n=40)['righe'][-1]
    print('  a 40 gradi di piantone: interna %.1f esterna %.1f' % (s40['di'], s40['do']))
    a = cerca([float(c) for c in range(0, 111, 2)])
    if a: stampa(simula(a[1], a[2], n=50), 'MIGLIORE CON ASTE APERTE')
    for cy in (55.0, -55.0):
        v = cerca([cy])
        if v: stampa(simula(v[1], v[2], n=50), 'VARIANTE se «110» = distanza fra i due snodi della biella (cy %+.0f)' % cy)
    return b, s

def test():
    b = cerca([float(c) for c in range(-110, 111, 2)])
    assert b is not None, 'nessun leveraggio rispetta i vincoli'
    s = simula(b[1], b[2], n=50)
    e = max(abs(x['err']) for x in s['righe'][1:])
    assert e <= SOGLIA_ERR, 'errore Ackermann %.2f > %.2f gradi' % (e, SOGLIA_ERR)
    assert min(min(x['tr'], x['tb']) for x in s['righe']) >= TRASM_MIN
    assert b[2] <= WY_MAX
    # caso noto: ruote parallele (snodi fusi e biella allineati su y uguale e braccetti dritti) danno errore grande
    par = simula(0.0, KP, n=20)
    assert par is None or max(abs(x['err']) for x in par['righe'][1:]) > 3*SOGLIA_ERR
    # l'ideale esatto torna la formula classica se le impronte stanno sull'asse del perno
    global OFF
    o = OFF; OFF = (0.0, 0.0)
    try:
        d = math.radians(25); assert abs(ideale_interna(d)-classica_interna(d)) < 1e-6
    finally: OFF = o
    print('test ok: errore max %.2f gradi (soglia %.1f), trasmissione >= %.0f' % (e, SOGLIA_ERR, TRASM_MIN))

if __name__ == '__main__':
    test() if '--test' in sys.argv else main()
