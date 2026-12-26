from carica import *
import collections
for g,(p,h) in GIRI.items():
    S=sterzo(p); A=[s for s in S if s['cosa']=='sterzo_attuazione']
    print(g,len(A),collections.Counter(s['esito'] for s in A), sorted(set(A[0].keys())-set(['parametri']))[:60] if g!='26/12' else '')
    print(' param',A[0].get('parametri'))
    print(' calib',[x for x in S if x['cosa']=='sterzo_calib'][:1])
    print(' err',[ (x['corsa'],x['motivo'][:70]) for x in S if x['cosa']=='errore_sterzo_suono'])
