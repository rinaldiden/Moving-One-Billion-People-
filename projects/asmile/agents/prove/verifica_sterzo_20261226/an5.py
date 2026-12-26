import json,numpy as np
exec(open('an4.py').read().split("for k,(ps,pa)")[0])
for k,(ps,pa) in G.items():
    R=L(ps);A=sorted([r for r in R if r['cosa']=='sterzo_attuazione'],key=lambda r:r['t_ms']);sale=[r for r in R if r['cosa']=='sterzo_calib'][0]['sale_verso']
    s=1 if sale=='DX' else -1
    V=L(pa);Vt=np.array([r['t_ms'] for r in V if r.get('cosa')=='campione' and r.get('v') is not None]);Vv=np.array([r['v'] for r in V if r.get('cosa')=='campione' and r.get('v') is not None])
    ev=[]
    for a in A:
        d=(a['pos_fine']-a['pos'])/102.4*s*(1 if a['lato']=='dx' else -1)   # + = nel verso chiesto
        sg=1 if a['lato']=='dx' else -1
        v=float(np.interp(a['t_ms'],Vt,Vv)); dur=(a['t_ms_fine']-a['t_ms'])/1000
        ev.append((a['t_ms'],sg*d,v,dur,sg*d))
    # contributo muso: tenere la correzione d gradi per dur: psi = v*tan(.55*d)/1.15*dur ; segno = lato
    ps_=[(t,np.degrees(v*np.tan(np.radians(.55*abs(d)))/1.15*dur)*np.sign(d)) for t,d,v,dur,_ in ev]
    T=np.array([x[0] for x in ev]);D=np.array([x[1] for x in ev]);P=np.array([x[1] for x in ps_])
    for W in (10,):
        sd=[abs(D[(T>=t)&(T<t+W*1000)].sum()) for t in T];sp=[abs(P[(T>=t)&(T<t+W*1000)].sum()) for t in T]
        n=[int(((T>=t)&(T<t+W*1000)).sum()) for t in T]
        print(k,W,'s: somma gradi corretti (con lato) p50/p95/max',np.percentile(sd,[50,95,100]).round(1),'| muso da correzioni p50/p95/max',np.percentile(sp,[50,95,100]).round(1),'| correzioni nella finestra max',max(n))
