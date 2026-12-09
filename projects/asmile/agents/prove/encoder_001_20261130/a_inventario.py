#!/usr/bin/env python3
"""Inventario file nuovi + griglia 50 Hz compatta (npz) per file. Solo CSV sul Mac. Uso: /usr/bin/python3 a_inventario.py"""
import numpy as np, pandas as pd, glob, os
D="asmile-loggers/asmile-001/_sensors/sensors/"; O="agents/prove/encoder_001_20261130/npz/"; os.makedirs(O,exist_ok=True)
MPC=15.760/742726
fl=sorted(glob.glob(D+"sensors_20261109_085334.csv")+glob.glob(D+"sensors_20261113_*.csv")+glob.glob(D+"sensors_20261123_*.csv")+glob.glob(D+"sensors_20261124_*.csv")+glob.glob(D+"sensors_20261125_*.csv"))
print("file | inizio wall | durata min | righe | m enc (|d|) | GPS vmax km/h | GPS fix | frames >6 km/h GPS s | brake_out_deg max")
for f in fl:
    d=pd.read_csv(f,low_memory=False); t0=d.t_ms.iloc[0]/1000
    n=os.path.basename(f)[8:-4]
    tg=np.arange(0,d.t_ms.iloc[-1]/1000-t0,0.02)
    e=d.dropna(subset=["enc_wheel_cum"]).drop_duplicates("enc_t_ms")
    c=np.interp(tg,e.enc_t_ms.values/1000-t0,e.enc_wheel_cum.values.astype(float))*MPC
    g=d.dropna(subset=["gps_t_ms","gps_lat"]).drop_duplicates("gps_t_ms")
    gok=g[(g.gps_fix==1)&(g.gps_hdop<3)]
    gv=np.interp(tg,gok.gps_t_ms.values/1000-t0,gok.gps_speed_ms.values) if len(gok)>10 else np.full(len(tg),np.nan)
    gt=gok.gps_t_ms.values/1000-t0 if len(gok) else np.array([])
    # gps valido solo se un campione entro 0.3 s
    if len(gt):
        idx=np.searchsorted(gt,tg); idx=np.clip(idx,1,len(gt)-1); near=np.minimum(abs(gt[idx]-tg),abs(gt[idx-1]-tg)); gv[near>0.3]=np.nan
    imu=d.dropna(subset=["imu_ax_g"]).drop_duplicates("t_ms")
    ay=np.interp(tg,imu.t_ms.values/1000-t0,imu.imu_ay_g.values); ax=np.interp(tg,imu.t_ms.values/1000-t0,imu.imu_ax_g.values); az=np.interp(tg,imu.t_ms.values/1000-t0,imu.imu_az_g.values)
    gy=np.interp(tg,imu.t_ms.values/1000-t0,imu.imu_gy_dps.values)
    b=d.brake_out_deg.fillna(0).values; bt=d.t_ms.values/1000-t0
    bg=np.interp(tg,bt,b); sm=d.servo_ma.fillna(0).values; smg=np.interp(tg,bt,sm)
    np.savez_compressed(O+n+".npz",tg=tg,c=c,gv=gv,ax=ax,ay=ay,az=az,gy=gy,brake=bg,ma=smg,wall0=d.wall.iloc[0])
    mv=np.nansum(gv>6/3.6)*0.02
    print(n,d.wall.iloc[0][11:19],round(tg[-1]/60,1),len(d),round(np.abs(np.diff(c)).sum(),1),round(np.nanmax(gv)*3.6,1) if len(gok) else None,len(gok),round(mv),round(bg.max(),1))
