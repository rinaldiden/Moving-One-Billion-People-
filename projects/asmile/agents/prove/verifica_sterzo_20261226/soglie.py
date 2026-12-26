from carica import *; from modello import *
import sys
for g,(p,h) in GIRI.items():
    A=[s for s in sterzo(p) if s['cosa']=='sterzo_attuazione']; X=[riga(s) for s in A]
    buoni=[x for x in X if x['esito']=='FINE_RICHIESTA' and x['I']<15 and x['ea']>1.5]
    r=np.array([x['r'] for x in buoni]); 
    arr=[x for x in X if x['arr']]
    rt=np.array([x['D']/x['T'] for x in arr])
    print(g,'n',len(X),'buoni',len(buoni),'r p5/p10/p50/p90',np.round(np.nanpercentile(r,[5,10,50,90]),2),
      'arrivati',len(arr),'D/T p50/p90/p95',np.round(np.percentile(rt,[50,90,95]),2) if len(rt) else '',
      'I tutti p50/p90/p99',np.round(np.percentile([x['I'] for x in X],[50,90,99]),1))
    f=np.array([x['f'] for x in buoni]); print('   f buoni min',round(f.min(),1),'neg<-1',(f<-1).sum())
    ia=[x for x in X if x['esito']!='TETTO_35A' and x['I']>=15]; print('   I>=15 non-tetto',[(round(x['I']),round(x['f'],1),x['esito']) for x in ia])
