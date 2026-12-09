import sys,json,os,glob,re
sys.path.insert(0,'training/virtuale')
import spiega_casi_ombra as M
cor=M.Corridoio("asmile-001",calib=json.load(open('fleet/001/data/steering_limits_asmile-001.json')))
Mg=json.load(open(M.MARGINI))
for i in sys.argv[1:]:
    c=json.load(open(f'training/perception_pipeline/casi_dubbi/queue/{i}.json')); x=c['contesto']; sess=c['session']
    with open(os.path.join(M.LOGS,sess,'frames_left.csv')) as fh:
        next(fh); t_ini=int(next(fh).split(',')[1])
    a,b=x['t_video_s']; t0,t1=int(t_ini+a*1000),int(t_ini+b*1000)
    reg,_=M.registro_per(t0-1000,t1+1000); sens,_=M.sensori_per(sess,t0,t1); dan=M.misura_daniele(sens,t0,t1,cor)
    print('=====',i,'maestro:',c['candidate_interpretations'][0]['azione'])
    seen=set()
    for r in reg:
        if r.get('cosa') not in M.FRENI: continue
        for o in r.get('oggetti') or []:
            if o['classe'] in M.PERICOLO and o.get('zona')=='dentro' and o.get('d') is not None and 1.0<=o['d']<=9:
                r2=dict(r); r2['oggetti']=[o]
                res=M.corridoio_sterzo([r2],dan,cor,Mg)
                if res:
                    k=(o['classe'],round(o['d'],0),res[2]); 
                    if k in seen: continue
                    seen.add(k)
                    print('  t+%d %s d%.1f moto %s -> %s | %s'%(r['t_ms']-t0,o['classe'],o['d'],o.get('moto'),res[2],re.sub(r'^.*passava a ','passava a ',res[0])[:110]))
