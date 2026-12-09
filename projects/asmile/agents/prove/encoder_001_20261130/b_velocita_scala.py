#!/usr/bin/env python3
"""Punti 1 e 2: velocita' encoder vs GPS 10 Hz a blocchi 1 s per fascia; rapporto distanze per giro/tratto. Legge npz di a_inventario.py."""
import numpy as np, glob, os
O="agents/prove/encoder_001_20261130/npz/"
bands=[(6,12),(12,18),(18,25)]
allb=[]; 
print("== per file: distanza (tratti in moto GPS>1.5 m/s)")
tratti=[]
for f in sorted(glob.glob(O+"*.npz")):
    z=np.load(f,allow_pickle=True); n=os.path.basename(f)[:-4]; tg=z["tg"]; c=z["c"]; gv=z["gv"]
    if np.nanmax(gv) if np.isfinite(gv).any() else 0: pass
    ok=np.isfinite(gv)
    if ok.sum()<500 or np.abs(np.diff(c)).sum()<50: continue
    N=50  # 1 s
    nb=len(tg)//N
    for i in range(nb):
        s=slice(i*N,(i+1)*N)
        g=gv[s]
        if not np.isfinite(g).all(): continue
        de=abs(c[(i+1)*N-1]-c[i*N])*N/(N-1)   # m in 1 s
        allb.append((n,i,g.mean()*3.6,de*3.6,g.std(),tg[i*N]))
    # tratti continui
    mv=np.isfinite(gv)&(gv>1.5)
    # unisci buchi <3 s
    idx=np.flatnonzero(mv); 
    if len(idx)==0: continue
    segs=[]; a=idx[0]; p=idx[0]
    for k in idx[1:]:
        if k-p>150: segs.append((a,p)); a=k
        p=k
    segs.append((a,p))
    for a,p in segs:
        if (p-a)*0.02<30: continue
        seg=slice(a,p+1); m=np.isfinite(gv[seg])
        # solo campioni con GPS valido (buchi GPS non entrano ne' in GPS ne' in encoder)
        dc=np.abs(np.diff(c[a:p+2])) if p+2<=len(c) else np.abs(np.diff(c[a:p+1]))
        gseg=gv[a:a+len(dc)]; ok=np.isfinite(gseg)
        if ok.sum()*0.02<30: continue
        dg=np.nansum(gseg)*0.02; de=dc[ok].sum()
        tratti.append((n,tg[a],ok.sum()*0.02,dg,de,de/dg,np.nanmean(gv[seg])*3.6))
print("tratto | t_inizio s | durata s | GPS m | enc m | enc/GPS | v media km/h")
for t in tratti: print("%s %7.0f %6.0f %8.1f %8.1f %.3f %5.1f"%t)
A=np.array([(t[3],t[4]) for t in tratti])
r=np.array([t[5] for t in tratti]); w=A[:,0]
print("\nTutti i tratti: n=%d dist GPS %.0f m enc %.0f m rapporto totale %.4f | rapporti: media %.4f mediana %.4f dev.std %.4f min %.3f max %.3f"%(len(r),A[:,0].sum(),A[:,1].sum(),A[:,1].sum()/A[:,0].sum(),r.mean(),np.median(r),r.std(),r.min(),r.max()))
rl=[t for t in tratti if t[2]>=100]; rr=np.array([t[5] for t in rl]); print("tratti >=100 s: n=%d media %.4f mediana %.4f std %.4f; media pesata %.4f"%(len(rr),rr.mean(),np.median(rr),rr.std(),sum(t[4] for t in rl)/sum(t[3] for t in rl)))
# per giorno
for dd in sorted(set(t[0][:8] for t in tratti)):
    s=[t for t in tratti if t[0][:8]==dd]; print(" giorno",dd,"n",len(s),"rapporto pesato %.4f"%(sum(t[4] for t in s)/sum(t[3] for t in s)), "dev.std %.4f"%np.std([t[5] for t in s]))
B=np.array([(b[2],b[3],b[4]) for b in allb]); print("\n== blocchi 1 s: n=%d totale, GPS vmax blocco %.1f km/h, enc vmax blocco %.1f km/h"%(len(B),B[:,0].max(),B[:,1].max()))
print("fascia GPS | n | s | err abs mediana % | p90 % | bias mediano % | bias medio % | n stabili(std GPS<0.3 m/s) err med")
for lo,hi in bands+[(6,25)]:
    m=(B[:,0]>=lo)&(B[:,0]<hi)
    if m.sum()==0: print("%d-%d km/h: n=0 -> NON VERIFICATO (nessun blocco)"%(lo,hi)); continue
    e=(B[m,1]-B[m,0])/B[m,0]*100; ms=m&(B[:,2]<0.3); es=(B[ms,1]-B[ms,0])/B[ms,0]*100
    print("%d-%d | %d | %d | %.2f | %.1f | %+.2f | %+.2f | %d %.2f"%(lo,hi,m.sum(),m.sum(),np.median(abs(e)),np.percentile(abs(e),90),np.median(e),e.mean(),ms.sum(),np.median(abs(es)) if ms.sum() else np.nan))
# per fascia per giorno (6-12 12-18)
print("\nper fascia e giorno (err abs mediana, bias mediano, n):")
names=np.array([b[0][:8] for b in allb])
for dd in sorted(set(names)):
    for lo,hi in bands:
        m=(names==dd)&(B[:,0]>=lo)&(B[:,0]<hi)
        if m.sum()>=5:
            e=(B[m,1]-B[m,0])/B[m,0]*100; print(dd,"%d-%d"%(lo,hi),"n",m.sum(),"err %.2f bias %+.2f"%(np.median(abs(e)),np.median(e)))
# massimi: fascia 18-25 dettaglio
m=B[:,0]>=16
print("\nblocchi GPS>=16 km/h:",m.sum(),"; GPS max",B[:,0].max())
for b in sorted(allb,key=lambda x:-x[2])[:8]: print("  top GPS blocco",b[0],"t=%.0f"%b[5],"GPS %.1f enc %.1f km/h"%(b[2],b[3]))
# lag test 0..1 s per 12-18 e 6-12 sul file piu' lungo? : bias per lag globale
