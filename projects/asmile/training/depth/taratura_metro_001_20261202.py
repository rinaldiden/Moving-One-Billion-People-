"""rotazione orizzontale fra le camere tarata su TUTTE le misure col metro di Daniele (02/12)."""
import sys, numpy as np, cv2, math
sys.path.insert(0,"logger/depth"); sys.path.insert(0,"pi/autonomous")
from stereo_common import Calib
from avoid_collision.percezione import Percezione, carica_config
base=Calib.load("logger/depth/calib_asmile-001.SBAGLIATA_senza_yaw_20261202.json")   # ritocco solo verticale
IM={"muro395":("/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/ora_cam1.png","/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/ora_cam0.png"),"muro169":("/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/live_right.png","/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/live_left.png"),"vicolo":("/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/ora3_cam1.png","/private/tmp/claude-501/-Users-danielerinaldi-progetti-Moving-One-Billion-People-/512ca91f-6696-4ad2-8c56-37d13d9b5acb/scratchpad/piccolino_viste/ora3_cam0.png")}
IM={k:(cv2.imread(a,0),cv2.imread(b,0)) for k,(a,b) in IM.items()}
# (immagine, finestra (u0,v0,u1,v1) piena ris., metro, tipo) ; tipo 'avanti' = muro di fronte, 'retta' = linea retta orizzontale
MIS=[("muro395",(200,200,660,540),3.95,"avanti"),("muro169",(200,200,660,540),1.69,"avanti"),
     ("vicolo",(899,554,911,566),8.60,"retta"),("vicolo",(1094,464,1106,476),4.80,"retta"),("vicolo",(404,394,416,406),11.85,"retta")]
def misura(yaw):
    Rc=cv2.Rodrigues(np.array([0,np.radians(yaw),0.]))[0]@base.R
    c=Calib(base.K1,base.d1,base.K2,base.d2,Rc,base.T,size=base.size,baseline_mm=base.baseline_mm); R=c.rectify()
    n=float(np.linalg.norm(c.T)); B=n/(1000.0 if n>10 else 1.0); f,cx=R["focal_px"],R["P1"][0,2]
    per=Percezione(carica_config(),f,cx,B,fattore=1.0,cy_full=R["P1"][1,2]); out=[]; cache={}
    for k,(u0,v0,u1,v1),zt,tipo in MIS:
        if k not in cache:
            g1,g0=IM[k]; cache[k]=per.disparita_ridotta(cv2.remap(g1,R["m1x"],R["m1y"],cv2.INTER_LINEAR),cv2.remap(g0,R["m2x"],R["m2y"],cv2.INTER_LINEAR))
        w=cache[k][v0:v1,u0:u1]; w=w[w>1]; z=per.fh*B/np.median(w); X=((u0+u1)/2-cx)*z/f
        out.append(math.hypot(z,X) if tipo=="retta" else z)
    return np.array(out), c
zt=np.array([m[2] for m in MIS])
for y in (-0.448,):
    zm,_=misura(y); print("yaw",y,"stereo",zm.round(2),"metro",zt,"errore %",(100*(zm/zt-1)).round(1))
best=None
for y in np.arange(-0.50,-0.20,0.01):
    zm,_=misura(y); e=np.sqrt(np.mean((zm/zt-1)**2))
    if best is None or e<best[0]: best=(e,y,zm)
e,y,zm=best; print("MIGLIORE yaw %.3f  errore rms %.1f%%"%(y,100*e), "errori %", (100*(zm/zt-1)).round(1))
if len(sys.argv)>1: misura(y)[1].save(sys.argv[1]); print("scritto", sys.argv[1])
