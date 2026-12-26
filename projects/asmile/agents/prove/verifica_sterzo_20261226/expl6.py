from carica import *
S=sterzo(GIRI["26/12"][0]); H=hub(GIRI["26/12"][1]); t=H['t_ms'];e=H['enc_steer_raw']
A=[s for s in S if s['cosa']=='sterzo_attuazione']
for k in (3,33,34,41,42):
    s=A[k]; sg=1 if s['lato']=='dx' else -1
    i=np.searchsorted(t,s['t_ms']-300); j=np.searchsorted(t,s['t_ms_fine']+200)
    print('---',k,s['lato'],s['gradi'],'dur',s['t_ms_fine']-s['t_ms'],s['esito'],s['motivo'][:90])
    e0=e[np.searchsorted(t,s['t_ms'])]
    for q in range(i,j,3):
        print(int(t[q]-s['t_ms']), round(sg*(e[q]-e0)/45.51,2), 'rpm',H['vesc_rpm'][q], 'im',H['vesc_i_motor'][q], 'cmd',H['steer_out_a'][q])
