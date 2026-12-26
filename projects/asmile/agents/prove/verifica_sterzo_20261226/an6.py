import json,numpy as np
exec(open('an4.py').read().split("for k,(ps,pa)")[0])
def a1(ast,sterzo):
    V={r['seq']:r for r in L(ast) if r.get('cosa')=='asmile_v1'};S=[r for r in L(sterzo) if r.get('cosa')=='sterzo_scelta' and r['esito']=='VAI' and r.get('tipo')=='nuova'];ok=ko=0;bad=[]
    for s in S:
        v=V.get(s['seq'])
        if not v:continue
        ob=[o for o in v['oggetti'] if o['d']<8 and o['xr1']>-1 and o['xr0']<1]
        if not ob:continue
        o=min(ob,key=lambda o:o['d']);c=(o['xr0']+o['xr1'])/2
        if o['xr0']<0<o['xr1'] and abs(c)<.25:continue
        if (('dx' if c>0 else 'sx')==s['lato']):ko+=1;bad.append((s['seq'],s['regola'],round(o['d'],1),round(c,2)))
        else: ok+=1
    return ok,ko,bad
for k,(ps,pa) in G.items():
    ok,ko,bad=a1(pa,ps);R=L(ps);A=[r for r in R if r['cosa']=='sterzo_attuazione'];sale=[r for r in R if r['cosa']=='sterzo_calib'][0]['sale_verso'];s=1 if sale=='DX' else -1
    d=np.array([(a['pos_fine']-a['pos'])/102.4*s*(1 if a['lato']=='dx' else -1) for a in A]);g=np.array([a['gradi'] for a in A])
    nm=((d<1.0)&(g>=4)&(d>-4)).sum();opp=(d<-4).sum();tetto=sum(a['esito']=='TETTO_35A' for a in A)
    T=sorted(a['t_ms'] for a in A if a['esito']=='TETTO_35A');t2=sum(1 for x,y in zip(T,T[1:]) if y-x<60000)
    stop=sum(a['esito']=='STOP' for a in A)
    print(k,'A1 giusti/contro',ok,ko,bad,'| A2 non mosso(d<1 deg,g>=4)',nm,' opposto>4',opp,' TETTO',tetto,'(due entro 60 s:',t2,') STOP',stop,' ritardo>150:',sum(a['ritardo_ms']>150 for a in A))
