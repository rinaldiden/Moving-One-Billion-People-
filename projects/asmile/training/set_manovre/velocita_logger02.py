#!/usr/bin/env python3
"""velocita_logger02.py — VELOCITA' di logger02: odometria visiva stereo (metri) fusa con l'accelerazione avanti dell'IMU della A.
Richiede: vo_<sessione>.csv (vo_stereo_logger02.py) e assi_imu_logger02.json (assi_imu_logger02.py). Solo Mac, dati scaricati.

Kalman a 2 stati [v, b] a 50 Hz (b = scostamento dell'accelerometro avanti: pendenza della strada, bias), poi smoother RTS:
  predizione   v += (a_avanti_imu - b) dt          (a_avanti = R_imu_to_bici riga x . accelerometro, in m/s2)
  misure       v_VO = spostamento camera lungo l'avanti / dt, solo fotogrammi STEREO con >= 15 inlier, sigma da inlier, distanza mediana dei punti e velocita',
               scarto degli outlier (innovazione > 3 sigma);  v = 0 nei tratti fermi IMU (vibrazione ~0).
Affidabilita' (per campione a 10 Hz): SI' solo se sigma_v < 0.4 m/s E una misura stereo accettata (o fermo) entro 1 s.
Altrimenti motivo, in ordine: fuori_finestra_vo / B_assente (mono = senza scala) / buio (luma<25) / poca_texture (inlier<15) /
  misure_scartate / sigma_alta. Mai inventata: dove non e' affidabile la velocita' resta, ma con affidabile=0 e il motivo.
Sessione: avvisi su calib (|dy| stereo mediano > 1.5 px = la calib del periodo non regge), sync A/B (firmware prima del
  23/11 19:47 e' accettato solo se sync_ab_logger02.py ha misurato lo scarto vero dalle immagini, <= 3 ms).
Uscite: asmile-loggers/_work/logger02_velocita/vel_<sessione>.csv (10 Hz, NON su git)
        training/set_manovre/velocita_logger02_sessioni.csv (riepilogo piccolo, su git)
"""
import datetime, glob, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from logger02_comune import *
from assi_imu_logger02 import fermi

G = 9.80665
ASSI = os.path.join(HERE, "assi_imu_logger02.json")
OUTS = os.path.join(HERE, "velocita_logger02_sessioni.csv")
SYNC = os.path.join(HERE, "sync_ab_logger02.json")
FIX_SYNC = datetime.datetime.fromisoformat("2026-11-23T19:47").timestamp()
SIG_A = 3.0          # rumore accelerometro (vibrazione strada), m/s2
SIG_B = 0.05         # deriva di b, m/s2 per radice di secondo
LUMA_BUIO = 25


def assi_per(A, pref):
    """assi per la sessione: i suoi se l'avanti e' affidabile; altrimenti quelli della sessione con avanti affidabile piu' vicina nel
    tempo (stesso montaggio sulla bici, piu' probabile). Offset e bias: i suoi se l'imbardata correla bene, se no mediana globale."""
    S = {s["sessione"]: s for s in A["sessioni"]}
    s = S.get(pref, {})
    good_f = [p for p, x in S.items() if x.get("avanti_affidabile")]
    if s.get("avanti_affidabile"):
        Riv, Ric, fonte = np.array(s["R_imu_to_bici"]), np.array(s["R_imu_to_cam_rett_sx"]), "sessione"
    else:
        q = min(good_f, key=lambda p: abs(name_ep(p) - name_ep(pref)))
        Riv, Ric, fonte = np.array(S[q]["R_imu_to_bici"]), np.array(S[q]["R_imu_to_cam_rett_sx"]), f"da {q}"
    off = s["offset_s"] if s.get("usata_nel_globale") else A["offset_temporale_s"]["valore"]
    bias = np.array(s["bias_gyro_dps"]) if s.get("bias_gyro_dps") else None
    return Riv, Ric, off, bias, fonte


def fuse(pref, A):
    vo = pd.read_csv(os.path.join(WORK, f"vo_{pref}.csv"))
    for c in ("cx", "cy", "cz", "n_inl", "b_dt_us", "n_st", "luma", "dt_s"):
        if c not in vo: vo[c] = np.nan
    X = imu(pref)
    Riv, Ric, off, bias, fonte_assi = assi_per(A, pref)
    fm, _ = fermi(X)
    if bias is None: bias = X[fm, 4:7].mean(0) if fm.sum() > 50 else np.zeros(3)
    t = X[:, 0] / 1e6                                # orologio A (IMU)
    a_f = (X[:, 1:4] @ Riv.T)[:, 0] * G              # specifica avanti (m/s2)
    a_up = (X[:, 1:4] @ Riv.T)[:, 2]
    yaw = ((X[:, 4:7] - bias) @ Riv.T)[:, 2]         # dps, + = sinistra
    Rcv = Riv @ Ric.T                                # cam -> bici
    xcam = Rcv[0]
    # misure VO sul tempo IMU: t_imu = t_video + off (definizione in assi_imu_logger02.json); istante = meta' intervallo
    v = vo.copy()
    v["t_imu"] = v.t_us / 1e6 - v.dt_s.fillna(0) / 2 + off
    st = (v.modo == "stereo") & (v.n_inl >= 15)
    C = v[["cx", "cy", "cz"]].values
    v["v_vo"] = np.where(st, (C @ xcam) / v.dt_s.values, np.nan)
    # incertezza della misura VO: pochi inlier e punti lontani (z_med grande: d piccola, errore di d0 e di sub-pixel pesa di piu')
    v["sig"] = 0.35 * np.sqrt(40.0 / v.n_inl.clip(lower=10)) * np.maximum(1.0, v.z_med.fillna(10) / 10.0) + 0.04 * np.abs(v.v_vo.fillna(0))
    meas = v[st & np.isfinite(v.v_vo)].sort_values("t_imu")
    tm, zm, sm = meas.t_imu.values, meas.v_vo.values, meas.sig.values
    # filtro
    n = len(t); xs = np.zeros((n, 2)); Ps = np.zeros((n, 2, 2)); xp = np.zeros((n, 2)); Pp = np.zeros((n, 2, 2))
    x = np.array([0.0, 0.0]); P = np.diag([4.0, 1.0])
    used = np.zeros(len(tm), bool); rej = np.zeros(len(tm), bool)
    zupt = fm
    k = 0
    for i in range(n):
        dt = t[i] - t[i - 1] if i else 0.02
        if dt > 0.5: P = np.diag([4.0, 1.0]) + P * 0       # buco nei sensori: ricomincio incerto
        dt = min(dt, 0.1)
        F = np.array([[1, -dt], [0, 1]])
        x = F @ x + np.array([a_f[i] * dt, 0]); P = F @ P @ F.T + np.diag([(SIG_A * dt) ** 2, SIG_B ** 2 * dt])
        xp[i] = x; Pp[i] = P
        while k < len(tm) and tm[k] <= t[i]:
            if t[i] - tm[k] < 0.05:
                S = P[0, 0] + sm[k] ** 2; inn = zm[k] - x[0]
                if inn ** 2 / S < 9 or P[0, 0] > 1.0:
                    K = P[:, 0] / S; x = x + K * inn; P = P - np.outer(K, P[0]); used[k] = True
                else:
                    rej[k] = True
            k += 1
        if zupt[i]:
            S = P[0, 0] + 0.05 ** 2; K = P[:, 0] / S; x = x + K * (0 - x[0]); P = P - np.outer(K, P[0])
        if x[0] < 0 and P[0, 0] < 0.25: x[0] = 0.0
        xs[i] = x; Ps[i] = P
    # smoother RTS
    xr = xs.copy(); Pr = Ps.copy()
    for i in range(n - 2, -1, -1):
        dt = min(max(t[i + 1] - t[i], 0), 0.1)
        F = np.array([[1, -dt], [0, 1]])
        Cg = Ps[i] @ F.T @ np.linalg.inv(Pp[i + 1])
        xr[i] = xs[i] + Cg @ (xr[i + 1] - xp[i + 1]); Pr[i] = Ps[i] + Cg @ (Pr[i + 1] - Pp[i + 1]) @ Cg.T
    vv = np.maximum(xr[:, 0], 0); sv = np.sqrt(np.maximum(Pr[:, 0, 0], 0))
    # uscita a 10 Hz
    tg = np.arange(np.ceil(t[0] * 10) / 10, t[-1], 0.1)
    o = pd.DataFrame(dict(t_imu=tg))
    o["t_us_video"] = ((tg - off) * 1e6).astype(np.int64)
    o["v_ms"] = np.interp(tg, t, vv); o["sigma_ms"] = np.interp(tg, t, sv)
    o["a_avanti_imu_ms2"] = np.interp(tg, t, pd.Series(a_f - xr[:, 1]).rolling(25, center=True, min_periods=1).mean().values)
    o["imbardata_dps"] = np.interp(tg, t, pd.Series(yaw).rolling(5, center=True, min_periods=1).mean().values)
    o["fermo_imu"] = np.interp(tg, t, zupt.astype(float)) > 0.5
    # affidabilita'
    tu = tm[used]
    j = np.searchsorted(tu, tg)
    near = np.minimum(np.abs(tg - tu[np.clip(j, 0, len(tu) - 1)]) if len(tu) else np.full(len(tg), 1e9),
                      np.abs(tg - tu[np.clip(j - 1, 0, len(tu) - 1)]) if len(tu) else np.full(len(tg), 1e9))
    vo_t = v.t_imu.values; vo_o = np.argsort(vo_t); vo_t = vo_t[vo_o]
    jj = np.clip(np.searchsorted(vo_t, tg), 0, len(vo_t) - 1)
    rowv = v.iloc[vo_o].iloc[jj]
    dist_vo = np.abs(vo_t[jj] - tg)
    aff = ((near < 1.0) | o.fermo_imu.values) & (o.sigma_ms.values < 0.4)
    mot = np.full(len(tg), "", object)
    nb = ~aff
    mot[nb & (dist_vo > 1.0)] = "fuori_finestra_vo"
    r = nb & (mot == "")
    mot[r & rowv.b_dt_us.isna().values] = "B_assente"
    r = nb & (mot == ""); mot[r & (rowv.luma.values < LUMA_BUIO)] = "buio"
    r = nb & (mot == ""); mot[r & ((rowv.modo.values == "mono") | (rowv.n_st.fillna(0).values < 12))] = "senza_disparita (scena troppo vicina/uniforme)"
    r = nb & (mot == ""); mot[r & (rowv.luma.values < LUMA_BUIO)] = "buio"
    r = nb & (mot == ""); mot[r & (rowv.n_inl.fillna(0).values < 15)] = "poca_texture"
    r = nb & (mot == ""); mot[r & (near >= 1.0)] = "misure_scartate"
    r = nb & (mot == ""); mot[r] = "sigma_alta"
    o["affidabile"] = aff.astype(int); o["motivo"] = mot
    o["luma"] = rowv.luma.values
    o.to_csv(os.path.join(WORK, f"vel_{pref}.csv"), index=False)
    # riepilogo
    meta = {l.split("=", 1)[0]: l.rstrip("\n").split("=", 1)[1] for l in open(os.path.join(WORK, f"vo_{pref}.csv.meta")) if "=" in l}
    moto = o.v_ms.values > 1.0
    # in marcia secondo l'IMU (vibrazione strada, stessa soglia di vo_stereo_logger02): per dire quanta GUIDA resta senza velocita'
    bb = np.floor(t).astype(int); sa = pd.Series(np.linalg.norm(X[:, 1:4], axis=1)).groupby(bb).std()
    mimu = np.isin(np.floor(tg).astype(int), sa.index[sa.values > 0.08].values)
    cnt_m = pd.Series(mot[~aff & mimu]).value_counts().to_dict()
    dyv = vo.dy_st.median()
    avv = []
    if dyv > 1.5: avv.append(f"calib non regge (|dy| stereo mediano {dyv:.2f} px)")
    sy = json.load(open(SYNC)).get(pref) if os.path.exists(SYNC) else None
    if sy and "dt_ms" in sy:
        if max(abs(x) for x in sy["dt_ms_ic95"]) > 3: avv.append(f"sync A/B misurata {sy['dt_ms']} ms (>3 ms: stereo in curva distorta)")
    elif name_ep(pref) < FIX_SYNC: avv.append("sync A/B prima del fix firmware, non misurata (sync_ab_logger02.py)")
    if name_ep(pref) < datetime.datetime.fromisoformat("2026-11-23T00:00").timestamp(): avv.append("prima del 23/11: montaggio camere non verificato (calib v2 per ripiego)")
    cnt = pd.Series(mot[~aff & (dist_vo <= 1.0)]).value_counts().to_dict()
    vstats = o.v_ms[aff.astype(bool) & moto]
    rr = dict(sessione=pref, sessione_B=meta.get("sessione_B"), calib=meta.get("calib"), assi=fonte_assi, offset_s=off,
              finestra_vo_s=round(float((dist_vo <= 1.0).sum()) / 10, 1),
              moto_affidabile_s=round(float((aff & moto).sum()) / 10, 1), fermo_affidabile_s=round(float((aff & o.fermo_imu.values).sum()) / 10, 1),
              non_affidabile_s=round(float((~aff & (dist_vo <= 1.0)).sum()) / 10, 1),
              marcia_imu_s=round(float(mimu.sum()) / 10, 1), marcia_imu_affidabile_s=round(float((mimu & aff).sum()) / 10, 1),
              marcia_imu_non_affidabile=";".join(f"{k}:{v / 10:.0f}s" for k, v in cnt_m.items()),
              motivi_non_affidabile=";".join(f"{k}:{v / 10:.0f}s" for k, v in cnt.items()),
              v_mediana_moto_kmh=round(float(vstats.median() * 3.6), 1) if len(vstats) else None,
              v_max_kmh=round(float(vstats.max() * 3.6), 1) if len(vstats) else None,
              misure_vo_usate=int(used.sum()), misure_vo_scartate=int(rej.sum()),
              dy_stereo_mediano_px=round(float(dyv), 2) if np.isfinite(dyv) else None,
              b_dt_us_p95=round(float(np.nanpercentile(np.abs(vo.b_dt_us), 95)), 0) if vo.b_dt_us.notna().any() else None,
              sync_ab_misurata_ms=sy.get("dt_ms") if sy else None,
              qualita="media" if not avv else "bassa", avvisi="; ".join(avv))
    return rr


def main():
    A = json.load(open(ASSI))
    rows = []
    ss = sys.argv[1:] or sorted(os.path.basename(f)[3:-4] for f in glob.glob(os.path.join(WORK, "vo_2*.csv")) if os.path.exists(f + ".meta"))
    for p in ss:
        try:
            r = fuse(p, A)
        except Exception as e:
            r = dict(sessione=p, avvisi=f"errore {e!r}"[:200])
        rows.append(r); print(r, flush=True)
    d = pd.DataFrame(rows); d.to_csv(OUTS, index=False)
    if "moto_affidabile_s" in d:
        print("ore in moto affidabili:", round(d.moto_affidabile_s.sum() / 3600, 3), " qualita media:",
              round(d[d.qualita == "media"].moto_affidabile_s.sum() / 3600, 3))


if __name__ == "__main__":
    main()
