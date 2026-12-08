import sys,glob,os,json,numpy as np,cv2
D='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/logger/depth/'
sys.path.insert(0,D+'calib_rock'); sys.path.insert(0,D)
from stereo_common import Calib
import nuovo_online as NO, nuovo_reale as NR
_o=cv2.undistortPoints
def _u(p,K,D,dst,R,P,crit): return cv2.undistortPointsIter(p,K,D,R,P,crit)
cv2.undistortPoints=_u
cal=Calib.load(D+'calib_logger02.20261206.json')
G='/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/59fcfb04-59c5-493a-8d7e-640f9bbdfb9e/scratchpad/giro30/'
A=sorted(glob.glob(G+'*_A.npy')); n=len(A); print(n)
est=A[:n//2][::4][:24]; held=A[n//2:][::4][:24]
def load(fs): return {k:np.load(f) for k,f in enumerate(fs)}, {k:np.load(f.replace('_A','_B')) for k,f in enumerate(fs)}
eA,eB=load(est); hA,hB=load(held)
pairs=lambda m:[(k,k+1) for k in range(0,m-1,2)]
liberi=['wx','wz','ty','tz']
def inj(fB,rot):
    if not any(rot): return fB
    R=cv2.Rodrigues(np.radians(np.asarray(rot,float)).reshape(3,1))[0]
    mx,my=NR.rot_maps(cal.K2,cal.d2,R)
    return {k:cv2.remap(v,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE) for k,v in fB.items()}
def dyz(c,segs):
    v=NO.verifica_zone(c,segs,0.712)
    return [None if len(x)<40 else round(NO.robusto_dy(x),2) for x in v['dy']]
out={}
for nome,rot in [('nessuna',(0,0,0)),('pitch -0.5',(-0.5,0,0)),('roll +0.5',(0,0,0.5))]:
    sE=NR.segmento(eA,inj(eB,rot),pairs(len(eA)))
    rt=NO.Rett(cal); rs=[NO.rett_seg(rt,s,catene=False) for s in sE]
    th,_=NO.stima_epipolare(cal,rt,rs,sE,liberi); cand=NO.cand_da_theta(cal,th)
    sH=NR.segmento(hA,inj(hB,rot),pairs(len(hA)))
    r=dict(wx=float(np.degrees(th['wx'])),wz=float(np.degrees(th['wz'])),prima_held=dyz(cal,sH),dopo_held=dyz(cand,sH),dopo_est=dyz(cand,sE))
    out[nome]=r; print(nome,json.dumps(r),flush=True)
json.dump(out,open('holdout.json','w'),indent=1)
