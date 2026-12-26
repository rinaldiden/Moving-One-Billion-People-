import json,numpy as np,csv,sys
R="/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/"
H=list(csv.DictReader(open(R+"_log_20261226_154249/sensors_20261226_150337.csv")))
def col(k): return np.array([float(r[k]) if r[k] not in('',None) else np.nan for r in H])
e=col('enc_steer_raw'); t=col('t_ms'); print(len(e),t[0],t[-1])
print(np.nanpercentile(e,[0,1,5,25,50,75,95,99,100]))
S=[json.loads(l) for l in open(R+"_log_20261226_154249/sterzo_20261226_154251.jsonl") if l.startswith('{')]
A=[s for s in S if s['cosa']=='sterzo_attuazione']
print(min(s['t_ms'] for s in A),max(s['t_ms'] for s in A))
for s in A[:3]+A[-3:]:print(s['pos'],s['pos_fine'],s['target'])
for k in ('sterzo_episodio','errore_sterzo_suono','sterzo_scelta','sterzo_target'):
  print([x for x in S if x['cosa']==k][:1])
print([x for x in S if x['cosa']=='errore_sterzo_suono'])
