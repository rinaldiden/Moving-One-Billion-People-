import sys,os,pickle,glob,numpy as np
ASM=os.getcwd(); sys.path.insert(0,ASM+'/training/depth')
import esame_ruota as E, tempi_video
rows=[]
for pk in sorted(glob.glob(ASM+'/asmile-loggers/_esame_ruota/session_*[0-9].pkl')):
    nome=os.path.basename(pk)[:-4]
    R=pickle.load(open(pk,'rb')); R['nome']=nome; R['t0_video']=tempi_video.tempi(os.path.join(E.LOGS,nome,'frames_right.csv'))[0]/1000.0
    dv,ev,evs=E.verita(R); O=R['out']; v=np.interp(R['t'],R['hub']['t'],np.nan_to_num(R['hub']['v']))
    P=O['PRIMA']['d_ampio'];F=O['FRESCA']['d_ampio']
    eta=np.array([r['eta'] for r in R['rec']])
    tipo=np.array([('' if q<0 else evs[q][5]) for q in ev])
    rows.append((nome,P,F,dv,v,eta,tipo,R['luma']))
P=np.concatenate([r[1] for r in rows]);F=np.concatenate([r[2] for r in rows]);dv=np.concatenate([r[3] for r in rows]);v=np.concatenate([r[4] for r in rows]);eta=np.concatenate([r[5] for r in rows]);tp=np.concatenate([r[6] for r in rows]);lu=np.concatenate([r[7] for r in rows])
mv=v>1.0
both=np.isfinite(P)&np.isfinite(F)&mv
print('frame in moto con P e F:',both.sum(),'eta p50/p90',np.nanpercentile(eta[mv],[50,90]).round(2))
d=np.abs(P-F)
for z0,z1 in((0,12),(0,6),(6,12)):
    s=both&(P<z1)&(P>=z0)
    print(f'tutti i frame in moto, P in [{z0},{z1}): n {s.sum()} |P-F|>0.5 {np.mean(d[s]>.5):.3f} >1 {np.mean(d[s]>1):.3f} >2 {np.mean(d[s]>2):.3f}  F piu lontano di P>2m {np.mean((F-P)[s]>2):.3f}  F piu vicino {np.mean((F-P)[s]<-2):.3f}')
# nella verita
g=both&np.isfinite(dv)
print('frame con verita (no gate) n',g.sum(),'|P-F|>1',np.mean(d[g]>1).round(3),'>2',np.mean(d[g]>2).round(3))
# dove differiscono >1 m: chi e' piu' vicino alla verita
s=g&(d>1)
print('n diff>1 con verita',s.sum(),' errore |P-dv| mediano',np.median(np.abs(P-dv)[s]).round(2),' |F-dv|',np.median(np.abs(F-dv)[s]).round(2),' F migliore',np.mean(np.abs(F-dv)[s]<np.abs(P-dv)[s]).round(3))
# per tipo
for T in ('arresto','arresto_verificato','passaggio'):
    for a,b in((3,6),(6,10)):
        s=g&(tp==T)&(dv>=a)&(dv<b)&np.isfinite(F)
        if s.sum()>5: print(T,a,b,'n',s.sum(),'err mediano F-dv',np.median((F-dv)[s]).round(2),' rel',np.median(((F-dv)/dv)[s]).round(3))
# notte
n=lu<70
for a,b in((3,6),(6,10)):
    s=g&n&(dv>=a)&(dv<b)&np.isfinite(F); print('notte',a,b,'n',s.sum(),'sessioni?')
print([ (r[0][8:], int(np.sum(np.isfinite(r[3])&(r[7]<70)))) for r in rows])
