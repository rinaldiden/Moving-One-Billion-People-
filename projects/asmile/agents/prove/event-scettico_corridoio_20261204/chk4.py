import sys,json,os,glob
sys.path.insert(0,'training/virtuale')
import spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
for f in sorted(glob.glob(M.QDIR+'/*.json')):
    c=json.load(open(f))
    if c.get('stage')!='ombra_freno' or c.get('status')!='open' or c['contesto']['tipo']!='asmile_frena_daniele_no': continue
    x=c['contesto']; sess=c['session']
    with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
        next(fh); t_ini=int(next(fh).split(',')[1])
    a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
    reg,_=M.registro_per(t0-1000,t1+1000); sens,_=M.sensori_per(sess,t0,t1); dan=M.misura_daniele(sens,t0,t1,cor)
    v=dan['v0']; ar=M.arresto(v)
    prop=c['candidate_interpretations'][0]
    hits=[]
    for r in reg:
        if r.get('cosa') not in M.FRENI: continue
        for o in r.get('oggetti') or []:
            if o['classe'] in M.PERICOLO and o.get('zona')=='dentro' and o.get('d') is not None and o['d']<=max(ar,8):
                hits.append((r['t_ms']-t0,o['classe'],round(o['d'],1),o.get('moto'),o.get('fonte')))
    # motivo counts
    mot=sorted({r.get('motivo') for r in reg if r.get('cosa') in M.FRENI})
    print(c['id'],prop['azione'],prop['regola'],'v%.1f arr%.1f'%(v*3.6,ar),'dur%.1f'%((t1-t0)/1000),'| periclo dentro:',hits[:4],'| nhits',len(hits))
