import json,numpy as np,math
B='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/'
def L(p):
    o=[]
    for l in open(B+p):
        try:o.append(json.loads(l))
        except:pass
    return o
G={'26/12':('_log_20261226_154249/sterzo_20261226_154251.jsonl','_log_20261226_154249/asmile_20261226_154251.jsonl'),
   '24/12':('_asmile_bordo/sterzo_20261224_172623.jsonl','_asmile_bordo/asmile_20261224_172623.jsonl'),
   '22/12':('_asmile_bordo/sterzo_20261222_160045.jsonl','_asmile_bordo/asmile_20261222_160044.jsonl')}
for k,(ps,pa) in G.items():
    R=L(ps);A=[r for r in R if r['cosa']=='sterzo_attuazione'];sale=[r for r in R if r['cosa']=='sterzo_calib'][0]['sale_verso']
    s=1 if sale=='DX' else -1
    # ping-pong
    sc=sorted([(a['t_ms'],a['lato'],a['gradi']) for a in A]);pp=[(b[0]-a[0])/1000 for a,b in zip(sc,sc[1:]) if a[1]!=b[1]]
    pp3=sum(x<3 for x in pp);pp2=sum(x<2 for x in pp);pp5=sum(x<5 for x in pp)
    # ping-pong "vero": 3 inversioni consecutive entro 6 s
    inv=[i for i,(a,b) in enumerate(zip(sc,sc[1:])) if a[1]!=b[1] and (b[0]-a[0])<3000]
    tri=sum(1 for i,j in zip(inv,inv[1:]) if j==i+1)
    print(k,'attuazioni',len(A),'cambi lato <2/3/5 s',pp2,pp3,pp5,' doppie inversioni consecutive <3 s:',tri)
    # heading
    V=[(r['t_ms'],r['v']) for r in L(pa) if r.get('cosa')=='campione' and r.get('v') is not None]
    O=[(r['t_ms'],r['ang_manubrio']) for r in R if r['cosa']=='sterzo_ombra_larga']
    if k!='26/12': pass
    Vt=np.array([x[0] for x in V]);Vv=np.array([x[1] for x in V]);Ot=np.array([x[0] for x in O]);Oa=np.array([x[1] for x in O])
    # ang nel frame log centrato sul centro del log (8192) -> gradi manubrio (il segno: sale_verso)
    t=np.arange(max(Vt[0],Ot[0]),min(Vt[-1],Ot[-1]),100)
    v=np.interp(t,Vt,Vv);a=np.interp(t,Ot,Oa)
    psi=np.degrees(v*np.tan(np.radians(0.55*a))/1.15*0.1)  # gradi per passo 0.1 s
    cs=np.cumsum(psi)
    for W in (10,20):
        n=W*10;w=cs[n:]-cs[:-n]
        print('   muso (da sterzo+ruota) in',W,'s: p50 |.|',np.percentile(abs(w),50).round(1),'p95',np.percentile(abs(w),95).round(1),'p99',np.percentile(abs(w),99).round(1),'max',abs(w).max().round(1))
    print('   muso cumulato netto da inizio max |.|',abs(cs).max().round(1),' manubrio |ang| p50/p95/max',np.percentile(abs(Oa),[50,95,100]).round(1),'percorso m',round(float(np.sum(v)*0.1)))
