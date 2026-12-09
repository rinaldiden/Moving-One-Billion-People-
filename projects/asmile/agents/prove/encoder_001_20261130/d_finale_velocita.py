#!/usr/bin/env python3
"""Punti 1+2 versione finale. Regola inclusione: file con encoder > 100 m percorsi (altrimenti bici ferma/trasportata: GPS si muove, ruota no).
Blocchi 1 s, lag GPS stimato per file (max corr), fasce su velocita' GPS. Rapporti di distanza per giro (file) e tratto."""
import numpy as np, glob, os
O="agents/prove/encoder_001_20261130/npz/"
print("FILE ESCLUSI (encoder <100 m): ", end="")
inc=[]
for f in sorted(glob.glob(O+"*.npz")):
    z=np.load(f,allow_pickle=True); n=os.path.basename(f)[:-4]; c=z["c"]; gv=z["gv"]; dist=np.abs(np.diff(c)).sum()
    gm=np.nanmax(gv)*3.6 if np.isfinite(gv).any() else 0
    if dist<100:
        if gm>3: print("%s(enc %.1f m, GPS max %.1f km/h)"%(n,dist,gm),end="; ")
        continue
    inc.append((n,z))
print()
Nb=50; blocks=[]; per_file=[]; tratti=[]
for n,z in inc:
    tg=z["tg"]; c=z["c"]; gv=z["gv"]
    ve=np.gradient(c,0.02); ve=np.convolve(np.abs(ve),np.ones(25)/25,mode="same")   # 0.5 s
    m=np.isfinite(gv)&(gv>1.5)
    best=(0,-2)
    for L in np.arange(-1.0,1.01,0.1):
        k=int(round(L/0.02)); e2=np.roll(ve,k); mm=m&np.roll(m,k)
        r=np.corrcoef(e2[mm],gv[mm])[0,1]
        if r>best[1]: best=(L,r)
    L=best[0]; k=int(round(L/0.02))
    cl=np.roll(c,k)   # c(t-L)? roll by +k  -> sposta enc in avanti (GPS in ritardo di L)
    cl[:abs(k)+1]=np.nan
    nb=0
    for i in range(len(tg)//Nb):
        s=slice(i*Nb,(i+1)*Nb); g=gv[s]
        if not np.isfinite(g).all() or np.isnan(cl[s]).any(): continue
        sp=np.abs(np.diff(cl[s]))/0.02
        blocks.append((n,g.mean()*3.6,abs(cl[i*Nb+Nb-1]-cl[i*Nb])/((Nb-1)*0.02)*3.6,g.std(),sp.std(),i*Nb*0.02)); nb+=1
    # distanza per giro, solo campioni con GPS valido e in moto GPS>1.5
    dc=np.abs(np.diff(cl)); gg=gv[1:]; ok=np.isfinite(gg)&(gg>1.5)&np.isfinite(dc)
    dg=gg[ok].sum()*0.02; de=dc[ok].sum()
    per_file.append((n,L,best[1],ok.sum()*0.02,dg,de,de/dg))
    idx=np.flatnonzero(ok); a=idx[0]; p=idx[0]; segs=[]
    for q in idx[1:]:
        if q-p>150: segs.append((a,p)); a=q
        p=q
    segs.append((a,p))
    for a,p in segs:
        sl=slice(a,p+1); o=ok[sl]
        if o.sum()*0.02<30: continue
        g_=gg[sl][o].sum()*0.02; e_=dc[sl][o].sum(); tratti.append((n,tg[a],o.sum()*0.02,g_,e_,e_/g_,gg[sl][o].mean()*3.6))
print("\n== per giro (file): lag GPS stimato | corr | s in moto | GPS m | enc m | enc/GPS")
for t in per_file: print("%s lag %+.1fs corr %.3f %5.0fs %7.1f %7.1f  %.4f %s"%(t+("OK" if 0.97<=t[6]<=1.03 else "FUORI 0.97-1.03",)))
print("\n== per tratto continuo >=30 s di dati GPS validi")
for t in tratti: print("%s t=%5.0f %4.0fs GPS %6.1f enc %6.1f ratio %.3f vmedia %.1f %s"%(t+("" if 0.97<=t[5]<=1.03 else "  FUORI",)))
r=np.array([t[5] for t in tratti]); tot=sum(t[4] for t in tratti)/sum(t[3] for t in tratti)
print("tratti n=%d nel criterio 0.97-1.03: %d | rapporto pesato %.4f mediana %.4f media %.4f std %.4f"%(len(r),((r>=.97)&(r<=1.03)).sum(),tot,np.median(r),r.mean(),r.std()))
print("giri (file) n=%d nel criterio: %d"%(len(per_file),sum(0.97<=t[6]<=1.03 for t in per_file)))
B=np.array([(b[1],b[2],b[3],b[4]) for b in blocks]); names=np.array([b[0][:8] for b in blocks])
print("\n== blocchi 1 s (n=%d), GPS max blocco %.1f km/h, enc max blocco %.1f km/h"%(len(B),B[:,0].max(),B[:,1].max()))
print("fascia | sottoinsieme | n | err abs mediana %% | p90 %% | bias mediano %% | criterio mediana<=5%%")
def rep(lab,msk):
    for lo,hi in [(6,12),(12,18),(18,25)]:
        m=msk&(B[:,0]>=lo)&(B[:,0]<hi)
        if m.sum()==0: print("%d-%d | %s | n=0 NON VERIFICATO"%(lo,hi,lab)); continue
        e=(B[m,1]-B[m,0])/B[m,0]*100
        print("%d-%d | %s | %d | %.2f | %.1f | %+.2f | %s"%(lo,hi,lab,m.sum(),np.median(abs(e)),np.percentile(abs(e),90),np.median(e),"SI" if np.median(abs(e))<=5 else "NO"))
rep("tutti",np.ones(len(B),bool))
rep("stabili (std GPS<0.3 e std enc<0.5 m/s)",(B[:,2]<0.3)&(B[:,3]<0.5))
rep("solo giri nuovi 13-25/11",names!="20261109")
rep("solo 9/11 (controllo)",names=="20261109")
rep("solo 25/11",names=="20261125")
print("\nbias per fascia 2 km/h (blocchi stabili, giri nuovi):")
st=(B[:,2]<0.3)&(B[:,3]<0.5)&(names!="20261109")
for lo in range(6,18,2):
    m=st&(B[:,0]>=lo)&(B[:,0]<lo+2)
    if m.sum()>10: e=(B[m,1]-B[m,0])/B[m,0]*100; print(" %d-%d n %d bias mediano %+.2f%% err abs med %.2f%%"%(lo,lo+2,m.sum(),np.median(e),np.median(abs(e))))
print("\nblocchi GPS>=16 km/h:",(B[:,0]>=16).sum()," GPS max %.1f"%B[:,0].max())
