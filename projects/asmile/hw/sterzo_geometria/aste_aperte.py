"""R229: con le aste «classiche» (aperte, ruota sinistra allo snodo sinistro della biella) cosa si ottiene?
Varianti: braccetti davanti al perno (x +155) o dietro (x -155, Ackermann classico), biella 110 davanti o dietro al piantone.
Usa le funzioni di sintesi_110_155.py (stessa geometria, Ackermann esatto con le impronte vere)."""
import math, sys
import sintesi_110_155 as S
DBG=[]
def simula(wx, wy, cy, cx_segno, corsa=50.0, n=25):
    cx = cx_segno*math.sqrt(S.RB*S.RB-cy*cy)
    KL, KR = (0.0, S.KP), (0.0, -S.KP); WL, WR = (wx, wy), (wx, -wy)
    CL0, CR0 = (S.PV[0]+cx, cy), (S.PV[0]+cx, -cy)
    LL, LR = math.dist(WL, CL0), math.dist(WR, CR0)
    gL = gR = 0.0; err = []; trm = 180; pm = 1e9; fin = None
    for i in range(n+1):
        th = math.radians(corsa)*i/n
        CL, CR = S.rot(CL0, S.PV, th), S.rot(CR0, S.PV, th)
        dL, dR = S.ruota(KL, WL, CL, LL, gL), S.ruota(KR, WR, CR, LR, gR)
        if dL is None or dR is None: return None
        gL, gR = dL, dR
        WLt, WRt = S.rot(WL, KL, dL), S.rot(WR, KR, dR)
        for K, W, C in ((KL, WLt, CL), (KR, WRt, CR)):
            a = S.ang((W[0]-K[0], W[1]-K[1]), (C[0]-W[0], C[1]-W[1])); trm = min(trm, a, 180-a)
            b = S.ang((C[0]-S.PV[0], C[1]-S.PV[1]), (W[0]-C[0], W[1]-C[1])); trm = min(trm, b, 180-b)
        pm = min(pm, S.dist_seg(S.PV, CL, WLt), S.dist_seg(S.PV, CR, WRt))
        if i:
            if dL*dR <= 0: return None                                   # ruote che girano in versi opposti
            di, do = (abs(dL), abs(dR)) if abs(dL) >= abs(dR) else (abs(dR), abs(dL))
            if (dL > 0) != (abs(dL) >= abs(dR)): err.append(99.0)          # la ruota interna gira meno dell'esterna: Ackermann al contrario
            else: err.append(math.degrees(di-S.ideale_interna(do)))
        fin = (math.degrees(dL), math.degrees(dR))
    if not err or trm < S.TRASM_MIN or pm < 32: return None
    DBG.append(1)
    return dict(wx=wx, wy=wy, cy=cy, cx=cx, L=LL, err=max(err, key=abs), trm=trm, fin=fin)
def cerca(wx, wys, cx_segno):
    best = None
    for wy in wys:
        for cy in [k*2.0 for k in range(1, 55)]:
            r = simula(wx, wy, cy, cx_segno)
            if r and (best is None or abs(r['err']) < abs(best['err'])): best = r
    return best
def riga(t, r):
    if not r: print('%-58s nessuna soluzione che regga i vincoli' % t); return
    print('%-58s errore max %5.1f°  braccetto y %5.1f  biella snodi (%+.1f, ±%.1f) dal piantone  aste %.1f  50° piantone: %.1f/%.1f  trasm %.0f°'
          % (t, r['err'], r['wy'], r['cx'], r['cy'], r['L'], r['fin'][0], r['fin'][1], r['trm']))
if __name__ == '__main__':
    riga('A. aperte, braccetti DAVANTI 155, biella davanti', cerca(155.0, [415-5*k for k in range(0, 17)], +1))
    riga('B. aperte, braccetti DIETRO 155, biella davanti', cerca(-155.0, [395-5*k for k in range(0, 21)], +1))
    riga('C. aperte, braccetti DIETRO 155, biella dietro', cerca(-155.0, [395-5*k for k in range(0, 21)], -1))
    riga('D. aperte, braccetti DIETRO 120, biella dietro', cerca(-120.0, [395-5*k for k in range(0, 21)], -1))
    print('retta perno -> centro asse dietro: a x -155 passa a y %.1f (classico Jeantaud)' % (395-395*155/1150))
