# Sintesi leveraggio sterzo Asmile (vista dall'alto, piano). x avanti, y sinistra, mm.
# Perni ruota (0,±395); piantone/biella centrale perno (55,0); asse dietro x=-1150.
import math, itertools, json, sys
KP=395.0; PV=(55.0,0.0); L=1150.0
def rot(p,c,a):
    s,co=math.sin(a),math.cos(a); x,y=p[0]-c[0],p[1]-c[1]; return (c[0]+co*x-s*y, c[1]+s*x+co*y)
def ideal_inner(do):  # ackermann: cot(do)-cot(di)=2KP/L
    if do<=1e-6: return 0.0
    c=1/math.tan(do)-2*KP/L
    return math.atan(1/c) if c>0 else math.pi/2
def solve_wheel(K,W0,C,Lr,guess):
    # angolo d del fuso (attorno a K) tale che |rot(W0,K,d)-C|=Lr ; newton/bisezione vicino a guess
    f=lambda d: math.dist(rot(W0,K,d),C)-Lr
    a,b=guess-0.6,guess+0.6
    xs=[a+i*(b-a)/240 for i in range(241)]
    best=None
    for i in range(240):
        fa,fb=f(xs[i]),f(xs[i+1])
        if fa==0: return xs[i]
        if fa*fb<0:
            lo,hi=xs[i],xs[i+1]
            for _ in range(50):
                m=(lo+hi)/2
                if f(lo)*f(m)<=0: hi=m
                else: lo=m
            r=(lo+hi)/2
            if best is None or abs(r-guess)<abs(best-guess): best=r
    return best
def sim(wx,wy,cx,cy,hmax_deg,n=46):
    # lato sinistro: K=(0,KP), W0=(wx,wy) wy>0 ; C0 = PV+(cx,cy)
    KL=(0,KP); KR=(0,-KP); WL=(wx,wy); WR=(wx,-wy); CL0=(PV[0]+cx,PV[1]+cy); CR0=(PV[0]+cx,PV[1]-cy)
    LrL=math.dist(WL,CL0); LrR=math.dist(WR,CR0)
    out=[]; gL=gR=0.0
    for i in range(n+1):
        th=math.radians(hmax_deg)*i/n   # sterzo a sinistra: piantone ruota + (antiorario)
        CL=rot(CL0,PV,th); CR=rot(CR0,PV,th)
        dL=solve_wheel(KL,WL,CL,LrL,gL); dR=solve_wheel(KR,WR,CR,LrR,gR)
        if dL is None or dR is None: return None
        gL,gR=dL,dR
        # angolo di trasmissione (asta vs braccio) lato sinistro e destro
        def trans(K,W0,d,C):
            W=rot(W0,K,d); arm=(W[0]-K[0],W[1]-K[1]); rod=(C[0]-W[0],C[1]-W[1])
            c=abs(arm[0]*rod[0]+arm[1]*rod[1])/(math.hypot(*arm)*math.hypot(*rod)); return math.degrees(math.acos(min(1,c)))
        out.append((math.degrees(th),math.degrees(dL),math.degrees(dR),trans(KL,WL,dL,CL),trans(KR,WR,dR,CR)))
    return out
def score(res):
    # sterzo a sinistra: ruota interna = sinistra (dL>0), esterna = destra (dR>0 stesso verso)
    err=[];
    for th,dL,dR,tL,tR in res[1:]:
        di,do=dL,dR
        if do<=0: return 1e9,None
        err.append(di-math.degrees(ideal_inner(math.radians(do))))
    mt=min(min(r[3],r[4]) for r in res)
    return math.sqrt(sum(e*e for e in err)/len(err)), (max(err,key=abs), mt)
def search(target_mean, hmax=45.0):
    best=[]
    for wx in (140.0,150.0,155.0):
        for wy in (380.0,390.0,400.0,410.0,418.0):
            for cx in range(40,181,10):
                for cy in range(10,121,10):
                    r=sim(wx,wy,cx,cy,hmax,n=18)
                    if not r: continue
                    th,dL,dR,_,_=r[-1]; mean=(dL+dR)/2
                    if abs(mean-target_mean)>2.5: continue
                    s,info=score(r)
                    if info is None or info[1]<35: continue
                    best.append((s,wx,wy,cx,cy,dL,dR,info))
    best.sort(); return best[:5]
if __name__=='__main__':
    # vecchio leveraggio (parti spente nel 3D v96): W (155, 400), C rel (146,25.5) o (139,54.3)
    for nm,(cx,cy) in (('vecchio interno',(146.0,25.5)),('vecchio esterno',(139.0,54.3))):
        r=sim(155,400,cx,cy,45)
        if r:
            s,info=score(r); print(nm,'a 45 manubrio: sx %.1f dx %.1f | rms err %.1f max %.1f trasm min %.0f'%(r[-1][1],r[-1][2],s,info[0],info[1]))
        else: print(nm,'non risolve')
    for tgt in (45.0,30.0):
        print('== obiettivo media ruote %.0f a manubrio 45'%tgt)
        for b in search(tgt): print('  rms %.2f  W(%.0f,%.0f) C rel pivot(%.0f,%.0f)  interna %.1f esterna %.1f  maxerr %.1f trasm %.0f'%(b[0],b[1],b[2],b[3],b[4],b[5],b[6],b[7][0],b[7][1]))
