import sys,json,os,math,glob
sys.path.insert(0,'training/virtuale')
import numpy as np
import spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
ids=sys.argv[1:]
for i in ids:
    c=json.load(open(f'training/perception_pipeline/casi_dubbi/queue/{i}.json')); x=c['contesto']; sess=c['session']
    with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
        next(fh); t_ini=int(next(fh).split(',')[1])
    a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
    reg,_=M.registro_per(t0-1000,t1+1000); sens,_=M.sensori_per(sess,t0,t1)
    dan=M.misura_daniele(sens,t0,t1,cor)
    fr=[r for r in reg if r.get('cosa') in M.FRENI]
    print('=====',i,x['tipo'],'v0 %.1f km/h'%(dan['v0']*3.6),'yaw %.1f dopo %.1f'%(dan['yaw'],dan['yaw_dopo']),'n_fr',len(fr))
    r0=fr[0] if fr else reg[0]
    print(' motivo',r0.get('motivo'),r0.get('cosa'))
    for o in r0.get('oggetti') or []: print('   ',{k:(round(v,2) if isinstance(v,float) else v) for k,v in o.items()})
    # path: encoder steering cross-check
    tv=dan['_tv']; 
    st=np.array([s[1] for s in sens]); ts=np.array([s[0] for s in sens])
    m=(ts>=t0/1000)&(ts<=t1/1000+3)
    ks=(st[m]-4112)  # + = DX
    print('  steer raw dev mean %.0f (counts, +dx) yaw_dopo(+dx) %.1f deg/s'%(ks.mean(),dan['yaw_dopo']))
    z,xv,k0=M.percorsi(dan,r0['t_ms']/1000)
    print('  path len %.1f m, x at end %.2f, k0 %.3f'%(z[-1],xv[-1],k0))
    # bias sensitivity: yaw bias +-1 dps
    for db in (-1.5,1.5):
        d2=dict(dan); d2['_yaw']=dan['_yaw']+db
        z2,x2,_=M.percorsi(d2,r0['t_ms']/1000)
        print('  bias %+.1f dps: x at z=min(z)=%.2f -> lat offset change %.2f m at end'%(db,x2[-1],x2[-1]-xv[-1]) )
