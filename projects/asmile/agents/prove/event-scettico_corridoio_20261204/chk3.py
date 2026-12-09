import sys,json,os
sys.path.insert(0,'training/virtuale')
import spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
for i in sys.argv[1:]:
    c=json.load(open(f'training/perception_pipeline/casi_dubbi/queue/{i}.json')); x=c['contesto']; sess=c['session']
    with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
        next(fh); t_ini=int(next(fh).split(',')[1])
    a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
    reg,_=M.registro_per(t0-1000,t1+1000)
    print('=====',i)
    for r in reg:
        if r.get('cosa') not in M.FRENI: continue
        R=[(o['classe'],round(o['d'],1),round(o['xr0'],2),round(o['xr1'],2),o.get('moto')) for o in r['oggetti'] if o.get('xr0') is not None and o['xr0']>0.5 and o['d']<9]
        L=[(o['classe'],round(o['d'],1),round(o['xr1'],2),o.get('moto')) for o in r['oggetti'] if o.get('xr0') is not None and o['xr1']<-0.5 and o['d']<9]
        P=[(o['classe'],o['zona'],round(o['d'],1),o.get('moto')) for o in r['oggetti'] if o['classe'] in M.PERICOLO]
        print(' t+%d'%(r['t_ms']-t0),'R',R[:3],'L',L[:2],'PERIC',P[:4])
