from leveraggio_sintesi import *
def search2(target, hmax=45.0, wxs=(150.0,), wys=(360.0,380.0,400.0,418.0)):
    best=[]
    for wx in wxs:
        for wy in wys:
            for cx in range(-140,181,20):
                for cy in range(10,301,20):
                    r=sim(wx,wy,cx,cy,hmax,n=15)
                    if not r: continue
                    th,dL,dR,_,_=r[-1]; mean=(dL+dR)/2
                    if abs(mean-target)>3: continue
                    s,info=score(r)
                    if info is None or info[1]<35: continue
                    best.append((round(s,2),wx,wy,cx,cy,round(dL,1),round(dR,1),[round(info[0],1),round(info[1])]))
    best.sort(); return best[:4]
for tgt in (45.0,30.0):
    print('== davanti (braccetti avanti x=150) obiettivo',tgt)
    for b in search2(tgt): print('  ',b)
    print('== dietro (braccetti indietro x=-150, verso dentro) obiettivo',tgt)
    for b in search2(tgt,wxs=(-150.0,),wys=(320.0,340.0,360.0,380.0)): print('  ',b)
