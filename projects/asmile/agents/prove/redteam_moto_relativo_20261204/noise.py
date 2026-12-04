import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
from sim import *
for desc,kw in [('persona ferma v3 noise.5',dict(vL=0,v0=3,gap0=15,noise=0.5,classe='person')),
 ('persona ferma v3 noise1.0 hz3',dict(vL=0,v0=3,gap0=15,noise=1.0,classe='person',hz=3)),
 ('persona ferma v4 noise.5 miss.3',dict(vL=0,v0=4,gap0=18,noise=0.5,miss=0.3,classe='person')),
 ('persona ferma v4 flip person/wall',dict(vL=0,v0=4,gap0=18,noise=0.3,flip='wall',classe='person')),
 ('bici ferma v5 noise .5',dict(vL=0,v0=5,gap0=20,noise=0.5,classe='bicycle')),
 ('persona cammina 1 incontro v3 gap 15 (viene contro)',dict(vL=-1.0,v0=3,gap0=15,noise=0.5,classe='person')),
 ]:
    n=o=0;fn=[];fo=[]
    for s in range(20):
        a=run(P0,seed=s,aL=0,t_br=99,**kw);b=run(old(P0),seed=s,aL=0,t_br=99,**kw)
        n+=a[0]=='COLLIDE';o+=b[0]=='COLLIDE'
    print(desc,'collisioni nuova',n,'/20 vecchia',o,'/20')
