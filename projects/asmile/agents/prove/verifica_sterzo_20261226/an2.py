import json,sys,numpy as np,collections
B='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/'
def L(p):
    o=[]
    for l in open(B+p):
        try:o.append(json.loads(l))
        except:pass
    return o
def run(ast,sterzo,tag):
    V={r['seq']:r for r in L(ast) if r.get('cosa')=='asmile_v1'}
    S=[r for r in L(sterzo) if r.get('cosa')=='sterzo_scelta' and r['esito']=='VAI' and r.get('tipo')=='nuova']
    ok=ko=nd=0;rows=[]
    for s in S:
        v=V.get(s['seq'])
        if not v: nd+=1;continue
        ob=[o for o in v['oggetti'] if o['d']<8 and not o.get('tenuto') and o['perche'] is None] or [o for o in v['oggetti'] if o['d']<8]
        # oggetti che toccano il corridoio allargato +-1.0
        ob=[o for o in ob if o['xr1']>-1.0 and o['xr0']<1.0]
        if not ob: nd+=1;continue
        o=min(ob,key=lambda o:o['d'])
        # lato dell'oggetto: lato piu' occupato rispetto a 0 (xr+ = dx?)
        c=(o['xr0']+o['xr1'])/2
        if o['xr0']<0<o['xr1'] and abs(c)<0.25: nd+=1;continue  # centrale: lato libero
        lo='dx' if c>0 else 'sx'
        good=(s['lato']!=lo)  # allontanarsi
        rows.append((s['seq'],s['lato'],lo,round(o['d'],1),round(c,2),s['regola'],good))
        ok+=good;ko+=(not good)
    print(tag,'verso=allontanarsi (xr+=dx):',ok,'contro',ko,'indeciso/centrale/senza oggetto',nd)
    for r in rows:
        if not r[-1]: print('   contro',r)
run('_log_20261226_154249/asmile_20261226_154251.jsonl','_log_20261226_154249/sterzo_20261226_154251.jsonl','26/12')
run('_asmile_bordo/asmile_20261222_160044.jsonl','_asmile_bordo/sterzo_20261222_160045.jsonl','22/12')
