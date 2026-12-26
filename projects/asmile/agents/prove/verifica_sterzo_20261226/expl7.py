from carica import *
import glob,os
for p in sorted(glob.glob(R+"_asmile_bordo/sterzo_2026121[1-9]*.jsonl")+glob.glob(R+"_asmile_bordo/sterzo_202612[2]*.jsonl")):
    S=sterzo(p); A=[s for s in S if s['cosa']=='sterzo_attuazione' and s.get('gradi_fatti') is not None]
    if not A: continue
    f=np.array([(1 if s['lato']=='dx' else -1)*s['gradi_fatti'] for s in A]); g=np.array([s['gradi'] for s in A])
    c=[x for x in S if x['cosa']=='sterzo_calib']
    er=sum(1 for x in S if x['cosa']=='errore_sterzo_suono' and 'VERSO' in x.get('motivo',''))
    print(os.path.basename(p)[7:20],len(A),'neg(<-1)',(f<-1).sum(),'med f/g',round(float(np.median(f/np.maximum(g,.1))),2),'verso_err',er,c[0].get('sale_verso') if c else '',c[0].get('epoca') if c else '')
