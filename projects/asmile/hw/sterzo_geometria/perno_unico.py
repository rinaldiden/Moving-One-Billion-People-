"""R233: tutte le configurazioni con la biella a PERNO UNICO (le due aste sullo stesso bullone, sulla linea di mezzo) e
aste aperte. Variano: distanza e verso del perno della biella (avanti/dietro al piantone), posizione del fulcro
dell'asta sul fuso (avanti/dietro al perno, dentro/fuori). Vincoli: sterzo nel verso giusto, nessun punto morto
(asta-braccetto e asta-biella >= 35 gradi), aste lontane dal tubo del piantone, fulcro fuori dalla gomma
(la gomma occupa x -328..204 a quota mozzo: li' il fulcro deve stare a y <= 425; davanti alla gomma puo' andare oltre).
Rapporto piantone/ruote al centro fra 1,2 e 2. Ackermann esatto con le impronte vere (sintesi_110_155.py)."""
import math, sintesi_110_155 as S
def sim(c, wx, wy, n=6):
    KL,KR=(0,395.0),(0,-395.0); WL,WR=(wx,wy),(wx,-wy); C0=(55.0+c,0.0); L=math.dist(WL,C0)
    if L<40: return None
    gL=gR=0.0; em=0.0; trm=180; pm=1e9; fin=None; r0=None
    for i in range(n+1):
        t=math.radians(50.0)*i/n; C=S.rot(C0,S.PV,t)
        dL=S.ruota(KL,WL,C,L,gL); dR=S.ruota(KR,WR,C,L,gR)
        if dL is None or dR is None: return None
        gL,gR=dL,dR; WLt,WRt=S.rot(WL,KL,dL),S.rot(WR,KR,dR)
        for K,W in ((KL,WLt),(KR,WRt)):
            a=S.ang((W[0]-K[0],W[1]-K[1]),(C[0]-W[0],C[1]-W[1])); trm=min(trm,a,180-a)
            if abs(c)>1: b=S.ang((C[0]-S.PV[0],C[1]-S.PV[1]),(W[0]-C[0],W[1]-C[1])); trm=min(trm,b,180-b)
            pm=min(pm,S.dist_seg(S.PV,C,W) if math.dist(C,S.PV)>30 else 99)
        if i==1: r0=math.radians(50.0/n)/max(1e-9,(dL+dR)/2)
        if i:
            if dL<=0 or dR<=0: return None
            em=max(em,abs(math.degrees(dL-S.ideale_interna(dR))))
        fin=(math.degrees(dL),math.degrees(dR))
    if trm<35 or pm<32 or not (1.2<=r0<=2.0): return None
    return dict(c=c,wx=wx,wy=wy,L=L,err=em,trm=trm,r=r0,fin=fin)
def gomma_ok(wx,wy): return wy<=425 or not (-328<=wx<=204)
if __name__=='__main__':
    best=[]
    for c in range(-200,201,20):
        for wx in range(-260,261,20):
            for wy in range(250,481,10):
                if not gomma_ok(wx,wy): continue
                r=sim(float(c),float(wx),float(wy))
                if r: best.append(r)
    best.sort(key=lambda r:r['err'])
    print('configurazioni valide:',len(best))
    for r in best[:8]:
        print('perno biella %+4.0f dal piantone | fulcro asta x %+4.0f y %3.0f (%+.0f dal perno) | asta %.0f | err max %.1f | trasm %.0f | rapporto %.2f | 50 piantone %.1f/%.1f'
              %(r['c'],r['wx'],r['wy'],r['wy']-395,r['L'],r['err'],r['trm'],r['r'],*r['fin']))
    import json; json.dump(best[:30],open('perno_unico_risultati.json','w'),indent=1)
