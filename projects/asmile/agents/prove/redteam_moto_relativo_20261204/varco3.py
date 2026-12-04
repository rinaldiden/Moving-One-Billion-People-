import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
from sim import P0
from policy.mondo import Mondo
from policy.stati import Policy
import collections
# varco rettilineo: pareti lunghe (due blob: vicino e lontano) ; bici avanza a v costante se NON frena (simula obbedienza); se STOP/EMERG decelera 1.1
for w in (1.0,1.15,1.2,1.28,1.4):
  for v0 in (1.0,1.5,2.0,2.5):
    m,p=Mondo(P0),Policy(P0);v=v0;x=0;c=collections.Counter();passed=False
    for i in range(15*30):
        t=i/15
        # pareti da x=8 a x=14 (lunghe 6 m): blob a distanza della parte piu' vicina davanti alla bici
        bl=[]
        for a,b in ((8,14),):
            near=max(a-x,0.0) if x<b else None
            if near is not None and b-x>0.5:
                bl+= [dict(d=max(near,0.5),xr0=-3,xr1=-w/2,h=1.8,classe='wall',fonte='stereo'),dict(d=max(near,0.5),xr0=w/2,xr1=3,h=1.8,classe='wall',fonte='stereo')]
        o=p.passo(t,m.aggiorna(t,v,bl)); c[o['stato']]+=1
        if o['stato'] in('STOP','EMERGENZA'): v=max(0,v-1.1/15)
        else: v=min(v0,min(v+0.5/15,o['v_max']))
        x+=v/15
        if x>14: passed=True;break
    print(f'w{w} v0 {v0}: passato={passed} x={x:.1f} stati {dict(c)}')
