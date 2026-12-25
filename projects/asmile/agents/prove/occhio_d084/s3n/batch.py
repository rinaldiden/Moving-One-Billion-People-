"""occhio: dispar. bordo e S3n su tutto il video a 1 Hz (stesse coppie), salva float16 + rif 144x256. uso: batch.py session_xxx hz"""
import sys,os,pickle,numpy as np,cv2,time
ASM='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile'
sys.path[:0]=[ASM+'/logger/depth',ASM+'/pi/autonomous',ASM+'/training/perception_pipeline/stop',ASM+'/training/perception_pipeline',ASM+'/training/virtuale']
import onnxruntime as ort
from stereo_common import Calib
from asmile.ingresso import Ingresso
from stop_maestro import coppie_001
sess,hz=sys.argv[1],float(sys.argv[2])
cal=Calib.load(ASM+'/logger/depth/calib_asmile-001.json');R=cal.rectify();ing=Ingresso(R)
so=ort.SessionOptions();so.intra_op_num_threads=3
B=ort.InferenceSession(os.path.expanduser('~/asmile_rilasci/_albero_v1_2_18/modelli/asmile_piccolino_stereo_fine4_v3d_veloce.onnx'),so,providers=['CPUExecutionProvider'])
S=ort.InferenceSession(os.path.expanduser('~/.asmile_seg_models/pi/asmile_piccolino_stereo_d084_S3n.onnx'),so,providers=['CPUExecutionProvider'])
P=pickle.load(open(f'{ASM}/asmile-loggers/_esame_ruota/{sess}.pkl','rb'))
sd=f'{ASM}/asmile-loggers/asmile-001/{sess}'
T,DB,DS,RF,SS,LU=[],[],[],[],[],[]
t00=time.time()
for t,g,h in coppie_001(sd,hz=hz):
    rif=ing(g,'rif');alt=ing(h,'altra')
    x={'rif':rif[None,None].astype(np.float32),'altra':alt[None,None].astype(np.float32)}
    DB.append(B.run(None,x)[0][0,0].astype(np.float16));DS.append(S.run(None,x)[0][0,0].astype(np.float16))
    T.append(t-P['t0_video']);SS.append(float(np.interp(t,P['hub']['t'],P['hub']['s'])))
    RF.append(cv2.resize(rif,(256,144),interpolation=cv2.INTER_AREA).astype(np.uint8));LU.append(float(rif.mean()))
np.savez_compressed(ASM+f'/agents/prove/occhio_d084/s3n/batch_{sess[-15:]}.npz',t=T,s=SS,db=np.array(DB),ds=np.array(DS),rif=np.array(RF),luma=LU)
print(sess,len(T),'frame',round(time.time()-t00),'s')
