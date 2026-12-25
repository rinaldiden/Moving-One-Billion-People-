import sys,os,pickle,numpy as np
ASM=os.getcwd(); sys.path.insert(0,ASM+'/training/depth')
import esame_ruota as E, tempi_video
nome='session_20261224_172619'
R=pickle.load(open(f'{ASM}/asmile-loggers/_esame_ruota/{nome}.pkl','rb')); R['nome']=nome; R['t0_video']=tempi_video.tempi(os.path.join(E.LOGS,nome,'frames_right.csv'))[0]/1000.0
dv,ev,evs=E.verita(R); O=R['out']; t=R['t']-R['t0_video']
s=np.interp(R['t'],R['hub']['t'],R['hub']['s']); v=np.interp(R['t'],R['hub']['t'],np.nan_to_num(R['hub']['v']))
print('eventi',[(round(e[3]-R['t0_video'],1),round(e[2],2),e[5]) for e in evs])
for i in np.where((t>=458)&(t<=466))[0][::2]:
    f=lambda k,d='d_ampio':O[k][d][i]
    print(f"{t[i]:6.1f} v{v[i]:4.1f} s{s[i]:7.2f} eta{R['rec'][i]['eta']:.2f} verita {dv[i]:5.2f} | PRIMA {f('PRIMA'):5.2f} FRESCA {f('FRESCA'):5.2f} DOPO {f('DOPO'):5.2f} BORDO {f('BORDO'):5.2f} | cat PRIMA {f('PRIMA','d_cat'):5.2f} FRESCA {f('FRESCA','d_cat'):5.2f}")
