from carica import *
S=sterzo(GIRI["26/12"][0]); H=hub(GIRI["26/12"][1])
A=[s for s in S if s['cosa']=='sterzo_attuazione']
t=H['t_ms'];rpm=H['vesc_rpm'];e=H['enc_steer_raw']
print(np.isnan(rpm).mean(), np.nanpercentile(np.abs(rpm),[50,95,99]))
for s in A[:12]:
    i=np.searchsorted(t,s['t_ms']);j=np.searchsorted(t,s['t_ms_fine'])
    r=np.nan_to_num(rpm[i:j]); integ=r.sum()*0.02
    print(s['lato'],s['pos_fine']-s['pos'],e[min(j,len(e)-1)]-e[i],round(integ),round(s['gradi_fatti'],1), 'rapporto',round(integ/13.125/max(1e-9,(e[j]-e[i])),3) if e[j]!=e[i] else None)
