"""Monte Carlo targhe UE 520x110 (08/12): quante targhe per scala < 0,5% e d0 < 0,3 px. Rumore: marker vero del giro 07/12 (jitter w 0,08-0,25 px, d per posa ~0,4 px); pessimista = 0,5/0,8 px e targhe fino a 25 gradi. Uscita: zero_metro_mc_targhe.json"""
import numpy as np,json
rng=np.random.default_rng(20261208)
f=1119.0; W=0.52; B0=0.1976; d0t=0.0
def trial(N,sw,sd,theta_max,dist=(4,22),Bprior=None):
    Z=rng.uniform(*dist,N); th=np.radians(rng.uniform(0,theta_max,N))
    w=f*W/Z*np.cos(th)*(1+rng.normal(0,0.002,N))+rng.normal(0,sw,N)
    d=f*B0/Z+d0t+rng.normal(0,sd,N)
    out={}
    if N>=2 and np.ptp(Z)>3:
        A=np.c_[w,np.ones(N)]; s,c=np.linalg.lstsq(A,d,rcond=None)[0]; out['B']=s*W/B0-1; out['d0']=c
    # baseline da progetto con errore sistematico noto sigma 0.35% (dopo correzione del ritiro appreso da logger02): d0 = media(d - B_des w/W)
    Bdes=B0*(1+rng.normal(0,0.0035)); out['d0_B']=np.mean(d-Bdes*w/W)
    return out
print('N | scala (1 sigma %) da pendenza | d0 (1 sigma px) da intercetta | d0 con baseline da progetto +-0.35% (px)')
res={}
for lab,(sw,sd,thm) in {'rumore reale ottimista (0.25px,0.4px, plate<10 gradi)':(0.25,0.4,10),'rumore pessimista (0.5px,0.8px, plate<25 gradi)':(0.5,0.8,25)}.items():
    print('==',lab); res[lab]={}
    for N in (2,3,4,5,6,8,10,15,20,30):
        T=[trial(N,sw,sd,thm) for _ in range(3000)]
        B=np.array([t['B'] for t in T if 'B' in t]); d0=np.array([t['d0'] for t in T if 'd0' in t]); d0b=np.array([t['d0_B'] for t in T])
        # include bias: sqrt(mean^2+sd^2) (rms)
        r=lambda x:float(np.sqrt(np.mean(x**2)))
        print(f'{N:2d} | {100*r(B):6.2f}% | {r(d0):6.2f} px | {r(d0b):6.2f} px')
        res[lab][N]=dict(scala_rms_pct=100*r(B),d0_rms_px=r(d0),d0_con_baseline_progetto_rms_px=r(d0b))
json.dump(res,open('/private/tmp/claude-501/scratch_nuovo/mc_targhe.json','w'),indent=1)
