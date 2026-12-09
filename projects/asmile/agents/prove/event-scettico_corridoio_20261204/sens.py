import sys,json,glob,os,collections
sys.path.insert(0,'training/virtuale')
import numpy as np, spiega_casi_ombra as M
M.margini_guide=lambda:json.load(open(M.MARGINI))
orig=M.misura_daniele
DB=[0.0]
def pert(sens,t0,t1,cor):
    d=orig(sens,t0,t1,cor)
    if d: d['_yaw']=d['_yaw']+DB[0]; d['yaw']+=DB[0]; d['yaw_dopo']+=DB[0]
    return d
M.misura_daniele=pert
Mg=json.load(open(M.MARGINI)); vic=M.risolti_vicini()
base={}
for db in (0,-1,1,-0.5,0.5):
    DB[0]=db; res={}
    for f in sorted(glob.glob(M.QDIR+'/*.json')):
        c=json.load(open(f))
        if c.get('stage')!='ombra_freno' or c.get('status')!='open': continue
        s,_=M.spiega(c,Mg,vic); res[c['id']]=s.get('azione')
    if db==0: base=res
    flips={k:(base[k],v) for k,v in res.items() if v!=base[k]}
    print('bias %+.1f dps: flips %d/%d'%(db,len(flips),len(res)),flips)
