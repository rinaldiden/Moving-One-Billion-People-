import json,sys,collections
a=json.load(open(sys.argv[1]));b=json.load(open(sys.argv[2]))
def diff(x,y,p,out):
    if isinstance(x,dict) and isinstance(y,dict):
        for k in set(x)|set(y):
            if k!='dove': diff(x.get(k,'<manca>'),y.get(k,'<manca>'),p+'.'+k,out)
    elif isinstance(x,list) and isinstance(y,list) and len(x)==len(y):
        for i,(u,v) in enumerate(zip(x,y)): diff(u,v,'%s[%d]'%(p,i),out)
    elif x!=y: out.append((p,x,y))
c=collections.Counter(); es=[]
for r0,r1 in zip(a,b):
    o=[]; diff(r0,r1,'',o)
    if o: c[r0['e']]+=1; es.append((r0['k'],r0['e'],o[:3]))
print(len(a),len(b),'frame diversi:',sum(c.values()),dict(c))
for e in es[:8]: print(str(e)[:600])
print('eccezioni prima/dopo', sum(1 for r in a if r['exc']), sum(1 for r in b if r['exc']))
c0=collections.Counter(q['cosa'] for r in a for q in r['reg']); print(dict(c0))
