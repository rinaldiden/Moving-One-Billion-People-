import sys,json,os
sys.path.insert(0,'training/virtuale')
import numpy as np, spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
for i in sys.argv[1:]:
    c=json.load(open(f'training/perception_pipeline/casi_dubbi/queue/{i}.json')); x=c['contesto']; sess=c['session']
    with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
        next(fh); t_ini=int(next(fh).split(',')[1])
    a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
    reg,_=M.registro_per(t0-1000,t1+1000); sens,_=M.sensori_per(sess,t0,t1); dan=M.misura_daniele(sens,t0,t1,cor)
    recs=[r for r in reg if r.get('cosa') in M.FRENI and r.get('oggetti')]
    con=lambda r,z=None:[o for o in r['oggetti'] if o.get('d') is not None and o.get('xr0') is not None and o['d']>0 and (z is None or o.get('zona')==z)]
    r0=next((r for r in recs if con(r,'dentro')),None); pas=r0 is None; r0=r0 or next(r for r in recs if con(r))
    print('=====',i,'passaggio' if pas else 'dentro','t_ms',r0['t_ms'],'v %.1f'%(dan['v0']*3.6),'n recs',len(recs),'dur',(t1-t0)/1000)
    for o in sorted(con(r0),key=lambda o:o['d'])[:14]: print('   ',o['classe'],o['zona'],'d%.2f'%o['d'],'x[%.2f,%.2f]'%(o['xr0'],o['xr1']),'h',o.get('h'),o.get('fonte'),o.get('moto'))
    # objects across all recs on each side, min distance
    allo=[o for r in recs for o in con(r)]
    print('  all recs: right-side objs d<8:',sorted({round(o['d'],1) for o in allo if o['xr0']>0.65 and o['d']<8})[:6],' left:',sorted({round(o['d'],1) for o in allo if o['xr1']<-0.65 and o['d']<8})[:6])
