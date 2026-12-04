import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
from sim import *
for hz,sg,v in [(3,1.0,3),(3,1.5,3),(15,1.0,3),(15,1.5,4),(3,1.0,4),(3,0.7,2)]:
    n=o=0
    for s in range(40):
        kw=dict(vL=0,v0=v,gap0=16,noise=sg,classe='person',hz=hz,seed=s,aL=0,t_br=99)
        n+=run(P0,**kw)[0]=='COLLIDE';o+=run(old(P0),**kw)[0]=='COLLIDE'
    print(hz,'Hz sigma',sg,'v',v,'nuova',n,'/40 vecchia',o,'/40')
