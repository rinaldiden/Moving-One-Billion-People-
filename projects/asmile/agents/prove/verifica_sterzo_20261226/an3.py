import json,csv,numpy as np
B='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/'
def L(p):
    o=[]
    for l in open(B+p):
        try:o.append(json.loads(l))
        except:pass
    return o
G={'26/12':'_log_20261226_154249/sterzo_20261226_154251.jsonl','24/12':'_asmile_bordo/sterzo_20261224_172623.jsonl','22/12':'_asmile_bordo/sterzo_20261222_160045.jsonl'}
for k,p in G.items():
    R=L(p);A=[r for r in R if r['cosa']=='sterzo_attuazione'];sale=[r for r in R if r['cosa']=='sterzo_calib'][0]['sale_verso']
    rit=np.array([a['ritardo_ms'] for a in A]);print(k,'ritardo ms p50/p95/p99/max',np.percentile(rit,[50,95,99,100]).round(0))
    arr=[a for a in A if a.get('arrivato')]
    # errore ampiezza quando arrivato
    sg=lambda a:(1 if a['lato']=='dx' else -1)*(1 if sale=='DX' else -1)
    e=np.array([abs(a['gradi']-sg(a)*(a['pos_fine']-a['pos'])/102.4) for a in arr]) if arr else np.array([])
    print('  arrivato',len(arr),'/',len(A),' errore ampiezza deg p50/p90/max',np.percentile(e,[50,90,100]).round(1) if len(e) else '-')
    # gradi_fatti: segno = encoder, non lato?
    n_enc=sum(abs(a['gradi_fatti']-(a['pos_fine']-a['pos'])/102.4)<0.06 for a in A); n_lat=sum(abs(a['gradi_fatti']-sg(a)*(a['pos_fine']-a['pos'])/102.4)<0.06 for a in A)
    print('  gradi_fatti = delta encoder (segno encoder):',n_enc,'/',len(A),' = delta col segno del lato:',n_lat)
    mx=[a['i_mot_max'] for a in A];print('  i_mot_max p50/p95/max',np.percentile(mx,[50,95,100]).round(1))
# frame
R=L(G['26/12']);A=[r for r in R if r['cosa']=='sterzo_attuazione']
rows=list(csv.DictReader(open(B+'_log_20261226_154249/sensors_20261226_150337.csv')))
T=np.array([int(x['t_ms']) for x in rows if x['t_ms'] and x['enc_steer_raw']]);E=np.array([int(x['enc_steer_raw']) for x in rows if x['t_ms'] and x['enc_steer_raw']])
print('raw enc p1/p50/p99',np.percentile(E,[1,50,99]))
x=[];y=[];lat=[];ok=0;tot=0;dd=[]
for a in A:
    i0=np.searchsorted(T,a['t_ms']);i1=np.searchsorted(T,a['t_ms_fine'])
    if i1>=len(T) or i0<2 or T[i0]-a['t_ms']>40: continue
    x.append(E[i1]-E[i0-1]);y.append(a['pos_fine']-a['pos'])
    s=(1 if a['lato']=='dx' else -1)  # sale DX
    seg=(E[i0:i1+1]-E[i0-1])*s
    j=np.argmax(seg>=0.5*45.51) if (seg>=0.5*45.51).any() else -1   # 0.5 gradi
    lat.append((T[i0+j]-a['t_ms']) if j>=0 else np.nan); dd.append(seg[-1]/45.51)
x=np.array(x);y=np.array(y);m=np.polyfit(x,y,1);print('pendenza pos_log/raw',m.round(3),'r',np.corrcoef(x,y)[0,1].round(4))
lat=np.array(lat);print('latenza al primo 0,5 gradi dal CSV 50Hz ms p50/p95/max',np.nanpercentile(lat,[50,95,100]),'mai mosso',np.isnan(lat).sum(),'/',len(lat))
print('centro raw ricavato: pos=8192+2.25*(raw-C): C mediano',np.median([ (np.interp(0,[0,1],[0,1])) for _ in [0]]))
