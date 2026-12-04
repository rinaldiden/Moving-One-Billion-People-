import sys;sys.path.insert(0,'/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/57d74bc5-efb9-4c60-8db0-9c5474350025/scratchpad')
from sim import *
import collections
c=collections.Counter();bad=[]
for hz,noise in ((15,0.0),(15,0.3),(10,0.5)):
 for cl,vs in (('person',(1.0,1.5,2.5)),('bicycle',(3,5,7)),('car',(5,8))):
  for v in vs:
   for gapf in (0.7,1.0,1.5,2.5):
    for aL in (1.0,3.0,6.0):
     for tb in (1.5,3.0,5.0):
      for seed in (1,2):
        gap=max(2.5,v*gapf+1)
        a=dict(v0=v,gap0=gap,vL=v,aL=aL,t_br=tb,classe=cl,dur=16,hz=hz,noise=noise,seed=seed)
        n=run(P0,**a)[0];o=run(old(P0),**a)[0]
        c['tot']+=1;c['n']+=n=='COLLIDE';c['o']+=o=='COLLIDE'
        if n=='COLLIDE' and o!='COLLIDE': bad.append((hz,noise,cl,v,gapf,aL,tb))
print(c);print(bad[:15])
