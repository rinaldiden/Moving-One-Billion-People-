import json,sys,numpy as np,collections
B='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/'
def load(p):
    R=[]
    for l in open(B+p):
        try:R.append(json.loads(l))
        except:pass
    return R
def an(p,tag):
    R=load(p); A=[r for r in R if r.get('cosa')=='sterzo_attuazione']
    S=[r for r in R if r.get('cosa')=='sterzo_scelta']
    cal=[r for r in R if r.get('cosa')=='sterzo_calib'][0]; sale=cal['sale_verso']
    print('==',tag,len(A),'att',len(S),'scelte',sale)
    rows=[]
    for a in A:
        sg=(1 if a['lato']=='dx' else -1)*(1 if sale=='DX' else -1)  # dx => encoder sale se sale_verso DX
        d=(a['pos_fine']-a['pos'])*sg/102.4
        rows.append((a['gradi'],a['gradi_fatti'],d,a['esito'],a['lato'],a['ritardo_ms'],a['t_ms'],a['t_ms_fine'],a.get('arrivato')))
    g=np.array([r[0] for r in rows]);f=np.array([r[1] for r in rows]);d=np.array([r[2] for r in rows])
    print('gradi chiesti min/med/max',g.min(),np.median(g),g.max())
    print('gradi_fatti med',np.median(f),' d_enc firmato med',np.median(d),'corr(f,d)',np.corrcoef(f,d)[0,1])
    print('verso coerente (d>0):',(d>0).sum(),'/',len(d),' d>=0.5*chiesto',(d>=0.5*g).sum())
    print('fatti segno: pos',(f>0).sum(),'neg',(f<0).sum(),' rapporto d/g p10 p50 p90',np.percentile(d/g,[10,50,90]).round(2))
    for e in set(r[3] for r in rows):
        m=[i for i,r in enumerate(rows) if r[3]==e]; print(' ',e,len(m),'d/g med',np.median(d[m]/g[m]).round(2),'dur med s',np.median([(rows[i][7]-rows[i][6])/1000 for i in m]).round(2))
    for r,dd in zip(rows,d):
        if dd<=0: print('  CONTRARIO',r[3],r[4],'chiesti',r[0],'fatti',r[1],'d_enc',round(dd,1),'t',r[6])
    return R,rows
an('_log_20261226_154249/sterzo_20261226_154251.jsonl','26/12')
an('_asmile_bordo/sterzo_20261224_172623.jsonl','24/12')
an('_asmile_bordo/sterzo_20261222_160045.jsonl','22/12')
