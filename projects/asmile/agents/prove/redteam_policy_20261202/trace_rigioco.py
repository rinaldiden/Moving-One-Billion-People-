import sys,json
sys.path.insert(0,'pi/autonomous')
from policy.parametri import carica
from policy.mondo import Mondo
from policy.stati import Policy
P=carica(); m,p=Mondo(P),Policy(P)
F='asmile-loggers/asmile-001/giro_avoid_20261130_1626/avoid_collision_20261130_162402.jsonl'
LIV=("frenata","emergenza","stretto","pronto")
moto=caut=cautv=0.0; prev=None
win=[(7648.3,7651.5)]
for l in open(F):
    try: r=json.loads(l)
    except: continue
    if r.get("cosa") not in ("campione",)+LIV or r.get("t_ms") is None: continue
    t=r["t_ms"]/1000; v=float(r.get("v") or 0)
    bl=[dict(d=b[0],xr0=b[1],xr1=b[2],h=b[3],fonte="stereo") for b in (r.get("blob") or [])]
    sc=m.aggiorna(t,v,bl,cieco=bool(r.get("cieco"))); o=p.passo(t,sc)
    dt=0 if prev is None else min(.5,t-prev); prev=t
    if v*3.6>=5:
        moto+=dt
        if o["stato"]!="NORMALE": caut+=dt
        if o["v_obiettivo"]<v-0.1 or o["a_voluta"]>0.05: cautv+=dt
    for a,b in win:
        if a<=r["t_mono"]<=b or a<=t<=b:
            c=o["critico"]
            print(round(t,1),r["cosa"],"v%.1f"%(v*3.6),o["stato"],o["motivo"][:50],"crit",c and (c["d"],c["cat"],c["eta_s"],c["vc"]),"se",o["spazio_emergenza"],"avoid:",r.get("motivo"),"d",r.get("d"))
print("moto",moto,"policy non-NORMALE in moto",caut,"policy chiede decel/v_ob<v in moto",cautv)
