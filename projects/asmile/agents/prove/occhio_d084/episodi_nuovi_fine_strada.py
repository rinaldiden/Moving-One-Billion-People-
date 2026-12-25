import sys,os,glob,json,pickle
sys.argv=sys.argv[:1]
sys.path.insert(0,'training/depth')
import numpy as np, esame_ruota as E
prof=json.load(open('config/soglie_attuazione_001.json'))["profili_frenata"]["frenata"]
res=[]
for p in sorted(glob.glob(os.path.join(E.OUT,'session_*.pkl'))):
    if p.endswith('_reti.pkl'): continue
    nome=os.path.basename(p)[:-4]
    R=pickle.load(open(p,'rb'))
    t0=E.tempi_video.tempi(os.path.join(E.LOGS,nome,'frames_right.csv'))[0]/1000.0
    t=R['t']; v=np.interp(t,R['hub']['t'],np.nan_to_num(R['hub']['v']))
    sp=v*prof['t_latenza_s']+v**2/(2*prof['decel_ms2'])+prof['cuscinetto_m']
    def runs(k):
        d=R['out'][k]['d_ampio']; s=(v>=1)&np.isfinite(d)&(d<sp); out=[];run=0
        for i,x in enumerate(s):
            run=run+1 if x else 0
            if run==2: out.append(i)
        return out
    a=runs('PRIMA'); b=runs('FINE')
    new=[i for i in b if not any(abs(t[i]-t[j])<2 for j in a)]
    for i in new:
        res.append((nome,round(float(t[i]-t0),1),round(float(v[i]),1),round(float(R['out']['PRIMA']['d_ampio'][i]),1),round(float(R['out']['FINE']['d_ampio'][i]),1),round(float(sp[i]),1),round(float(R['luma'][i]),0)))
    print(nome,len(a),len(b),len(new),file=sys.stderr)
for r in res: print(*r)
