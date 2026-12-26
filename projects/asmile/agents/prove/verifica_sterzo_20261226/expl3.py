from carica import *
S=sterzo(GIRI["26/12"][0]); H=hub(GIRI["26/12"][1])
A=[s for s in S if s['cosa']=='sterzo_attuazione']
t=H['t_ms'];e=H['enc_steer_raw']
x=[];y=[]
for s in A:
    i=np.searchsorted(t,s['t_ms']); x.append(e[i]); y.append(s['pos'])
x=np.array(x);y=np.array(y); print(np.polyfit(x,y,1), np.corrcoef(x,y)[0,1])
p=np.polyfit(x,y,1); print('raw a cui pos=8192:',(8192-p[1])/p[0])
# rpm integrata
vt=H['vesc_t_ms'];ok=~np.isnan(vt)&~np.isnan(H['vesc_rpm']); print(ok.sum(), np.median(np.diff(vt[ok])))
rt=vt[ok];rr=H['vesc_rpm'][ok]
res=[]
for s in A:
    m=(rt>=s['t_ms'])&(rt<=s['t_ms_fine'])
    if m.sum()<3: continue
    integ=np.trapezoid(rr[m],rt[m])/1000
    i=np.searchsorted(t,s['t_ms']);j=np.searchsorted(t,s['t_ms_fine'])
    res.append((e[j]-e[i],integ))
res=np.array(res);print(len(res),np.polyfit(res[:,0],res[:,1],1),np.corrcoef(res.T)[0,1])
print('erpm/(grado manubrio) =',np.polyfit(res[:,0]/45.511,res[:,1],1)[0])
