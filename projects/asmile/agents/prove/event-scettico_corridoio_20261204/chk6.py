import sys,json,os
sys.path.insert(0,'training/virtuale')
import spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
c=json.load(open('training/perception_pipeline/casi_dubbi/queue/35ec3e69c5e5.json')); x=c['contesto']; sess=c['session']
with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
    next(fh); t_ini=int(next(fh).split(',')[1])
a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
reg,_=M.registro_per(t0-1000,t1+1000); sens,_=M.sensori_per(sess,t0,t1); dan=M.misura_daniele(sens,t0,t1,cor)
print('dur',(t1-t0)/1000,'v0 %.1f v1 %.1f dec %.2f'%(dan['v0']*3.6,dan['v1']*3.6,dan['dec']))
import numpy as np
tv=dan['_tv'];vs=dan['_vs']
for t in np.arange(t0/1000-1,t1/1000+4,0.5): print(' t%+.1f v %.1f km/h'%(t-t0/1000,vs[np.searchsorted(tv,t)]*3.6),end=';')
print()
for r in reg[::3]:
    print(r['t_ms']-t0,r.get('cosa'),r.get('motivo'),[(o['classe'],o['zona'],round(o['d'],1)) for o in (r.get('oggetti') or [])[:4]])
print('yaw',dan['yaw'],'dopo',dan['yaw_dopo'],'max',dan['yaw_max'])
yaw=dan['_yaw']
for t in np.arange(t0/1000-1,t1/1000+6,1.0): print(' t%+.0f yaw %.1f'%(t-t0/1000,yaw[np.searchsorted(tv,t)]),end=';')
