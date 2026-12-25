import sys,glob,pickle,numpy as np,re
ASM='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile'
sess=sys.argv[1];x0,x1,y0,y1=[int(v) for v in sys.argv[2:6]]   # box in coordinate 512x288
P=pickle.load(open(f'{ASM}/asmile-loggers/_esame_ruota/session_{sess}.pkl','rb'))
fBsc=None
from numpy import linalg
sys.path[:0]=[ASM+'/logger/depth']
from stereo_common import Calib
cal=Calib.load(ASM+'/logger/depth/calib_asmile-001.json');R=cal.rectify();n=float(linalg.norm(cal.T));fB=R['focal_px']*n/(1000.0 if n>10 else 1.0);fBsc=fB*512/1152
rows=[]
for f in sorted(glob.glob(ASM+f'/agents/prove/occhio_d084/s3n/{sess[-6:]}_*.npz'),key=lambda f:float(re.findall(r'_([\d.]+)\.npz',f)[0])):
    tv=float(re.findall(r'_([\d.]+)\.npz',f)[0]);d=np.load(f);s=float(np.interp(P['t0_video']+tv,P['hub']['t'],P['hub']['s']))
    o=[tv,s]
    for k in('db','ds'):
        D=d[k];sc=512/128
        z=fBsc/np.maximum(D[int(y0/4):int(y1/4),int(x0/4):int(x1/4)],0.05)
        o+= [float(np.percentile(z,20)),float(np.median(z))]
    rows.append(o)
rows=np.array(rows)
print('t_video  s_ruota | bordo z20 med | S3n z20 med | z20+s bordo / S3n')
for r in rows: print(f'{r[0]:7.1f} {r[1]:7.2f} | {r[2]:6.2f} {r[3]:6.2f} | {r[4]:6.2f} {r[5]:6.2f} | {r[2]+r[1]:6.2f} {r[4]+r[1]:6.2f}')
