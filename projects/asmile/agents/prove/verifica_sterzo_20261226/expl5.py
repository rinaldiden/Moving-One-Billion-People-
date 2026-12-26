from carica import *
S=sterzo(GIRI["26/12"][0]); H=hub(GIRI["26/12"][1]); t=H['t_ms'];e=H['enc_steer_raw']
A=[s for s in S if s['cosa']=='sterzo_attuazione']
print("n lato chiesti fattiS durata imot icmd esito arr tenuto agg | enc(-0.5s..fine+0.5s step) ")
for k,s in enumerate(A):
    sg=1 if s['lato']=='dx' else -1
    f=sg*s['gradi_fatti']; D=(s['t_ms_fine']-s['t_ms'])/1000
    c=sg*(s['pos_fine']-s['pos'])
    if f<1.5 or c<0 or s['esito']!='FINE_RICHIESTA':
        i=np.searchsorted(t,s['t_ms']-500); j=np.searchsorted(t,s['t_ms_fine']+500)
        tr=(e[i:j:max(1,(j-i)//8)]-e[np.searchsorted(t,s['t_ms'])])/45.51*sg
        print(k,s['lato'],s['gradi'],round(f,1),round(D,2),s['i_mot_max'],s['i_cmd_max'],s['esito'],s['arrivato'],s['tenuto_s'],s['target_aggiornati'],np.round(tr,1))
