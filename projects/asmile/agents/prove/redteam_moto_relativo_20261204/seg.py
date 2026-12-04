import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
import random
from sim import P0,old
from policy.mondo import Mondo
from policy.stati import Policy
def run(P,v0,gap0,vL,aL,t_br,classe='bicycle',hz=15,noise=0.0,dur=30,seed=1,lat=0.0,stopL=True):
    random.seed(seed);m,p=Mondo(P),Policy(P);xu=0;xL=gap0;v=v0;vl=vL;dt=1/hz;t=0;a_app=0;tc=None
    ming=1e9;nst=0;nfr=0;vfin=None;stopt=None;maxa=0
    while t<dur:
        if t>=t_br: vl=max(0,vl-aL*dt) if stopL else vl
        xL+=vl*dt;gap=xL-xu
        bl=[dict(d=gap-0.3+random.gauss(0,noise),xr0=lat-0.3,xr1=lat+0.3,h=1.6,classe=classe,fonte='stereo',conf=1)]
        o=p.passo(t,m.aggiorna(t,v,bl,conf_zona=1.0))
        st=o['stato']
        if st in('STOP','EMERGENZA'):
            nst+=1
            pr=P['profili']['emergenza' if st=='EMERGENZA' else 'frenata']
            if tc is None:tc=t
            if t-tc>=pr['t']:a_app=max(a_app,o['a_voluta'])
            if v>0.05 and v<= (o['v_obiettivo']+0.05): a_app=0 if o['v_obiettivo']>0.1 else a_app
        else: tc=None;a_app=0
        v=max(0,v-a_app*dt);xu+=v*dt
        if xL-xu<=0.3:return dict(res='COLLIDE',t=round(t,1),ming=0,nst=nst)
        ming=min(ming,xL-xu-0.3)
        t+=dt
    return dict(res='ok',ming=round(ming,2),nst=nst,vend=round(v,2),n=int(dur*hz))
if __name__=='__main__':
    print('--- FALSI SEGUIRE: leader a velocita costante, rumore distanza, quante frame di STOP dopo 8s (stesso nostro v) ---')
    for hz,nz in((15,0.1),(15,0.3),(15,0.6),(10,0.3),(5,0.3)):
      for v,cl in((3,'bicycle'),(1.5,'person'),(5,'bicycle')):
        n=o=0
        for s in range(10):
            r=run(P0,v,v*1.5+4,v,0,99,cl,hz,nz,dur=20,seed=s,stopL=False);n+=r['nst']
            r2=run(old(P0),v,v*1.5+4,v,0,99,cl,hz,nz,dur=20,seed=s,stopL=False);o+=r2['nst']
        print(f'hz{hz} noise{nz} v{v} {cl}: frame STOP nuova {n} vecchia(senza moto) {o} su {10*20*hz}')
    print('--- FERMATA dietro leader che si ferma: distanza minima e urti (obiettivo >=3 m) ---')
    for v,cl in((1.5,'person'),(3,'bicycle'),(5,'bicycle'),(6,'car')):
      for aL in(0.3,0.5,1.0,2.0,4.0):
        for gf in(1.5,3.0):
          r=run(P0,v,v*gf+3,v,aL,4,cl,15,0.1,dur=30)
          print(f'v{v} {cl} aL{aL} gap0 {v*gf+3:.1f}: {r}')
