import sys,os,pickle,glob,numpy as np
ASM=os.getcwd(); sys.path.insert(0,ASM+'/training/depth')
import esame_ruota as E, tempi_video
res=[]
for pk in sorted(glob.glob(ASM+'/asmile-loggers/_esame_ruota/session_*[0-9].pkl')):
    nome=os.path.basename(pk)[:-4]
    R=pickle.load(open(pk,'rb')); R['nome']=nome; R['t0_video']=tempi_video.tempi(os.path.join(E.LOGS,nome,'frames_right.csv'))[0]/1000.0
    dv,ev,evs=E.verita(R)
    t=R['t']; s=np.interp(t,R['hub']['t'],R['hub']['s']); v=np.interp(t,R['hub']['t'],np.nan_to_num(R['hub']['v']))
    d=R['out']['FRESCA']['d_ampio']
    for e,(i,j,da,tp,ts,tipo) in enumerate(evs):
        sel=np.where((ev==e)&np.isfinite(d)&np.isfinite(dv)&(np.abs(d-dv)<=np.maximum(1.5,.25*dv))&(dv>=2.5)&(dv<=12))[0]
        if len(sel)<8: continue
        # pendenza robusta stereo vs ruota
        x=s[sel]; y=d[sel]
        if x.max()-x.min()<2: continue
        A=np.polyfit(x,y,1)
        # Theil-Sen
        sl=[(y[b]-y[a])/(x[b]-x[a]) for a in range(len(x)) for b in range(a+1,len(x)) if x[b]-x[a]>1.0]
        if not sl: continue
        res.append((nome[8:],e,tipo,round(da,2),len(sel),round(x.max()-x.min(),1),round(float(np.median(sl)),3), round(float(np.mean(d[sel]-dv[sel])),2), round(float(np.median(v[sel])),1)))
for r in res: print(r)
sl=np.array([r[6] for r in res]); print('N eventi',len(sl),'pendenza mediana',np.median(sl),'p25/p75',np.percentile(sl,[25,75]))
