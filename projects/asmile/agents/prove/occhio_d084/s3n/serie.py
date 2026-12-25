"""occhio: serie Z(t) bordo vs S3n su un tratto del video, + consistenza con la ruota (Z + s = costante). uso: serie.py sess a b hz"""
import sys, os, json, pickle, numpy as np, cv2
ASM='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile'
sys.path[:0]=[ASM+'/logger/depth',ASM+'/pi/autonomous',ASM+'/training/perception_pipeline/stop',ASM+'/training/perception_pipeline',ASM+'/training/virtuale']
import onnxruntime as ort
from stereo_common import Calib
from asmile.ingresso import Ingresso
from stop_maestro import coppie_001
sess,a,b,hz=sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4])
out=ASM+'/agents/prove/occhio_d084/s3n/'
cal=Calib.load(ASM+'/logger/depth/calib_asmile-001.json');R=cal.rectify()
n=float(np.linalg.norm(cal.T));fB=R['focal_px']*n/(1000.0 if n>10 else 1.0);fBsc=fB*512/1152
ing=Ingresso(R)
so=ort.SessionOptions();so.intra_op_num_threads=4
B=ort.InferenceSession(os.path.expanduser('~/asmile_rilasci/_albero_v1_2_18/modelli/asmile_piccolino_stereo_fine4_v3d_veloce.onnx'),so,providers=['CPUExecutionProvider'])
S=ort.InferenceSession(os.path.expanduser('~/.asmile_seg_models/pi/asmile_piccolino_stereo_d084_S3n.onnx'),so,providers=['CPUExecutionProvider'])
P=pickle.load(open(f'{ASM}/asmile-loggers/_esame_ruota/{sess}.pkl','rb'))
ht,hs=P['hub']['t'],P['hub']['s'];t0=P['t0_video']*1000
sd=f'{ASM}/asmile-loggers/asmile-001/{sess}'
res=[]
for t,g,h in coppie_001(sd,hz=hz,finestre=[(P['t0_video']+a,P['t0_video']+b)]):
    rif=ing(g,'rif');alt=ing(h,'altra')
    x={'rif':rif[None,None].astype(np.float32),'altra':alt[None,None].astype(np.float32)}
    db=B.run(None,x)[0][0,0];ds=S.run(None,x)[0][0,0]
    tv=t-P['t0_video']
    s=float(np.interp(t*1000, ht, hs))
    res.append((tv,s,db,ds,rif))
    cv2.imwrite(out+f'{sess[-6:]}_{tv:.1f}.jpg',rif)
    np.savez_compressed(out+f'{sess[-6:]}_{tv:.1f}.npz',db=db,ds=ds)
print(len(res), 'primo t',res[0][0],'s',res[0][1])
