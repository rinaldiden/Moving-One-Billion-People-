import sys,os,pickle,glob,csv,numpy as np
ASM=os.getcwd(); sys.path.insert(0,ASM+'/training/depth')
import esame_ruota as E
for pk in sorted(glob.glob(ASM+'/asmile-loggers/_esame_ruota/session_*[0-9].pkl')):
    nome=os.path.basename(pk)[:-4]; R=pickle.load(open(pk,'rb')); f=R['hubf']
    p=glob.glob(E.LOGS+'/_sensors/sensors/'+f)[0]
    rd=csv.reader(open(p,errors='ignore')); h=next(rd)
    ig=[i for i,c in enumerate(h) if 'gps' in c and 'speed' in c]
    it=h.index('t_ms'); T=[];G=[]
    for x in rd:
        try: t=int(x[it]); g=float(x[ig[0]])
        except: continue
        T.append(t);G.append(g)
    T=np.array(T)/1000;G=np.array(G)
    ht=R['hub']['t']; hv=np.nan_to_num(R['hub']['v'])
    m=(T>=ht[0])&(T<=ht[-1])&(G>=3)&np.isfinite(G)
    gv=np.interp(ht,T[m],G[m]) if m.sum()>20 else None
    mm=np.isin(np.round(ht,0),np.round(T[m],0))
    sel=(hv>3)&mm
    if sel.sum()<50: print(nome,'poco gps',sel.sum()); continue
    print(nome[8:],'n',sel.sum(),'ruota/gps (v>3 m/s)',round(float(np.sum(hv[sel])/np.sum(gv[sel])),3), 'campi gps',[h[i] for i in ig])
