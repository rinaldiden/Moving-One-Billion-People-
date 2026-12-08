import json,numpy as np,cv2
B='/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/logger/depth/'
cams=[]
for f in ['calib_logger02.20261206.json','calib_asmile-001.20261202.json']:
    d=json.load(open(B+f))
    for s in 'left','right':
        cams.append((f[6:14]+s[0],np.array(d['K_'+s],float),np.array(d['dist_'+s],float).ravel(),d['size']))
for n,K,D,sz in cams: print(n,sz,K[0,0].round(1),K[1,1].round(1),K[0,2].round(1),K[1,2].round(1),D.round(4))
W,H=cams[0][3]
# common reference: Kref = mean f, centre image; grid of pixels in the ORIGINAL image; direction rays via undistort with own K,D; compare ray angles
# Compare in the sense that matters: pixel position where a given ray lands, if each camera is modelled with the SAME K (mean) but its own distortion curve
Kref=np.array([[1120,0,W/2],[0,1120,H/2],[0,0,1]])
# normalised ray for rectified-ideal pixels; project through camera's own distortion with Kref
gx,gy=np.meshgrid(np.arange(0,W,20),np.arange(0,H,20))
P=np.stack([(gx-W/2)/1120,(gy-H/2)/1120,np.ones_like(gx)],-1).reshape(-1,3).astype(np.float64)
r=np.hypot(gx-W/2,gy-H/2).ravel()
out={}
for n,K,D,sz in cams:
    # distortion only, with fixed Kref (isolates the curve)
    pr,_=cv2.projectPoints(P.reshape(-1,1,3),np.zeros(3),np.zeros(3),Kref,D)
    out[n]=pr.reshape(-1,2)
names=list(out)
bins=[(0,300),(300,500),(500,650),(650,800)]
print('max r',r.max())
import itertools
for a,b in itertools.combinations(names,2):
    d=out[a]-out[b]; dx=np.abs(d[:,0]); dd=np.hypot(*d.T)
    print(a,b,[ (round(float(np.median(dd[(r>=lo)&(r<hi)])),2),round(float(np.percentile(dd[(r>=lo)&(r<hi)],95)),2)) for lo,hi in bins])
print('---- disparita da sola distorsione: camera L e R (due unita diverse) vs una coppia con stesse curve; px')
import itertools
tip=np.mean([cams[i][2] for i in range(4)],0)
dev={n:out[n]-out_t for n in []}
pt,_=cv2.projectPoints(P.reshape(-1,1,3),np.zeros(3),np.zeros(3),Kref,tip); pt=pt.reshape(-1,2)
dv={n:out[n]-pt for n in names}
zc=np.minimum(gx.ravel()*3//W,2); zr=np.minimum(gy.ravel()*3//H,2)
zn=['alto','mezzo','basso']; cn=['sx','centro','dx']
# errore di una camera rispetto a tipica: dx (disparita) e dy
for tag,ax in (('dx (disparita)',0),('dy',1)):
    print(tag)
    for r_ in range(3):
        row=[]
        for c_ in range(3):
            m=(zr==r_)&(zc==c_)
            v=[abs(dv[a][m,ax]-dv[b][m,ax]) for a in names for b in names if a!=b]  # L=a,R=b
            v=np.concatenate(v); row.append(f'{np.median(v):.2f}/{np.percentile(v,95):.2f}')
        print(' ',zn[r_],row)
# stesso, ma tipico vs vero singola camera
