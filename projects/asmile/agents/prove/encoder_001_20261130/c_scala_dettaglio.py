#!/usr/bin/env python3
"""Punto 2: rapporto enc/GPS a distanza (netto con segno e assoluto) per fascia velocita' e per giorno; controllo 9/11."""
import numpy as np, glob, os
O="agents/prove/encoder_001_20261130/npz/"
rows=[]
for f in sorted(glob.glob(O+"*.npz")):
    z=np.load(f,allow_pickle=True); n=os.path.basename(f)[:-4]; tg=z["tg"]; c=z["c"]; gv=z["gv"]
    N=50
    for i in range(len(tg)//N):
        s=slice(i*N,(i+1)*N)
        g=gv[s]
        if not np.isfinite(g).all() or g.mean()<1.5: continue
        dn=c[(i+1)*N-1]-c[i*N]; da=np.abs(np.diff(c[s])).sum()
        rows.append((n,g.mean()*3.6,g.mean()*(N-1)*0.02,dn,da,g.std()))
R=rows
print("giorno | fascia | n s | GPS m | enc netto/GPS | enc assoluto/GPS")
for dd in sorted(set(r[0][:8] for r in R)):
    for lo,hi in [(5.4,12),(12,18),(5.4,18)]:
        s=[r for r in R if r[0][:8]==dd and lo<=r[1]<hi]
        if len(s)<20: continue
        g=sum(r[2] for r in s)
        print(dd,"%.0f-%.0f"%(lo,hi),len(s),"%.0f"%g,"%.4f"%(abs(sum(r[3] for r in s))/g),"%.4f"%(sum(r[4] for r in s)/g))
print("\nper bin di 2 km/h (tutti i giorni nuovi 13-25/11, netto/GPS) e controllo 9/11:")
for lab,sel in [("nuovi",lambda r:r[0][:8]!="20261109"),("9/11",lambda r:r[0][:8]=="20261109")]:
    for lo in range(4,18,2):
        s=[r for r in R if sel(r) and lo<=r[1]<lo+2]
        if len(s)<10: continue
        g=sum(r[2] for r in s); print(lab,"%d-%d km/h"%(lo,lo+2),"n",len(s),"rapporto %.4f"%(abs(sum(r[3] for r in s))/g))
# dispersione per tratto di 60 s tra giri
print("\ndispersione rapporto su finestre di 60 s (GPS>=200 m... )")
for dd in sorted(set(r[0][:8] for r in R)):
    s=[r for r in R if r[0][:8]==dd]; vals=[]
    for k in range(0,len(s)-59,60):
        w=s[k:k+60]; g=sum(r[2] for r in w)
        if g>200: vals.append(abs(sum(r[3] for r in w))/g)
    if len(vals)>=3: print(dd,"n finestre",len(vals),"mediana %.4f media %.4f std %.4f"%(np.median(vals),np.mean(vals),np.std(vals)))
