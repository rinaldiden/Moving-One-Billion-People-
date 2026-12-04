import sys,copy,random;sys.path.insert(0,'/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/pi/autonomous')
from policy.parametri import carica
from policy.mondo import Mondo
from policy.stati import Policy
P0=carica()
def run(P,v0,gap0,vL,aL,t_br,classe='person',hz=15,noise=0.0,dur=14,lat=0.0,seed=1,flip=None,miss=0.0):
    random.seed(seed)
    m,p=Mondo(P),Policy(P)
    x_us=0;x_L=gap0;v=v0;vLt=vL;dt=1/hz;t=0;lag=[];vo=v0
    first=None;minap=1e9;pend=[]  # brake latency: a applied after t_lat
    a_app=0;tcmd=None
    while t<dur:
        if t>=t_br: vLt=max(0,vLt-aL*dt)
        x_L+=vLt*dt; 
        gap=x_L-x_us
        # perception
        cl=classe if not (flip and int(t*2)%2==1) else flip
        bl=[] if random.random()<miss else [dict(d=gap-0.3+random.gauss(0,noise),xr0=lat-0.3,xr1=lat+0.3,h=1.7 if classe=='person' else 1.5,classe=cl,fonte='stereo',conf=1)]
        out=p.passo(t,m.aggiorna(t,v,bl,conf_zona=1.0))
        if first is None and out['stato'] in('STOP','EMERGENZA'): first=(round(t,2),out['stato'],round(gap,2),round(v,2))
        # actuation: latency from profile
        prof=P['profili']['emergenza' if out['stato']=='EMERGENZA' else 'frenata']
        if out['stato'] in('STOP','EMERGENZA'):
            if tcmd is None: tcmd=t
            if t-tcmd>=prof['t']: a_app=max(a_app,out['a_voluta'])
        else:
            tcmd=None; a_app=0
        v=max(0,v-a_app*dt); x_us+=v*dt
        minap=min(minap,x_L-x_us-0.6)  # front of bike ~ 0.6? ignore: use raw gap
        if x_L-x_us<=0.3: return ('COLLIDE',round(t,2),round(v,2),first)
        t+=dt
    return ('ok',round(min(minap,99),2),first)
def old(P):
    Q=copy.deepcopy(P);Q['moto_relativo']['categorie']=[];Q['moto_relativo']['dec_dolce_ms2']=99;Q['moto_relativo']['dec_emergenza_ms2']=99;return Q
if __name__=='__main__':
    for name,args in [
      ('persona 1.5m/s ferma di colpo,v1.5 gap3', dict(v0=1.5,gap0=3,vL=1.5,aL=3,t_br=3)),
      ('ciclista 5m/s inchioda 3m/s2 gap 5.5 v5',dict(v0=5,gap0=5.5,vL=5,aL=3,t_br=3,classe='bicycle')),
      ('ciclista 5m/s inchioda gap 8 v5',dict(v0=5,gap0=8,vL=5,aL=3,t_br=3,classe='bicycle')),
      ('ciclista 4 frena 1.0 gap 6',dict(v0=4,gap0=6,vL=4,aL=1.0,t_br=3,classe='bicycle')),
      ('auto 8m/s inchioda 5 gap 9',dict(v0=4.2,gap0=9,vL=4.2,aL=5,t_br=3,classe='car')),
      ('persona 1.2 stop gap 2.2 v1.2',dict(v0=1.2,gap0=2.2,vL=1.2,aL=3,t_br=3)),
      ('persona 1 si ferma, ci avviciniamo v3.5? ',dict(v0=3.5,gap0=9,vL=1.0,aL=0,t_br=99)),
      ('persona sta ferma v4 gap 15',dict(v0=4,gap0=15,vL=0,aL=0,t_br=99)),
      ]:
        print(name);print('  nuova',run(P0,**args));print('  vecchia',run(old(P0),**args))
