#!/usr/bin/env python3
"""assi_imu_logger02.py — AUTOCALIBRAZIONE degli assi dell'IMU della scheda A di logger02 (MPU6050) e offset IMU<->video.
Solo dati gia' scaricati + odometria visiva (vo_stereo_logger02.py). Niente logger, niente rete.

Passi, per ogni sessione con odometria visiva:
  1. bias giroscopio e VERTICALE dai tratti fermi (vibrazione ~0): la media dell'accelerometro da fermo punta in SU (+1 g);
  2. offset temporale grezzo: cross-correlazione |w| giroscopio vs |w| visivo (non dipende dagli assi);
  3. rotazione IMU->camera (sinistra rettificata) con Kabsch sulle velocita' angolari (giroscopio integrato sul fotogramma vs
     rotazione visiva PnP/essenziale), con scarto degli outlier;
  4. AVANTI = direzione media dello spostamento visivo della camera (stereo in metri, o mono come direzione) tolta la verticale;
     sistema bici ISO 8855: x avanti, y sinistra, z su; imbardata positiva = curva a SINISTRA;
  5. offset fine: cross-correlazione imbardata giroscopio vs imbardata visiva (asse z su);
  6. CONTROLLI indipendenti: (a) avanti dall'accelerometro da solo = direzione delle accelerazioni orizzontali che seguono dv/dt
     visivo (passa-alto 3 s), angolo con l'avanti visivo e segno; (b) espansione del flusso >0 quando la camera avanza;
     (c) imbardata: correlazione, guadagno e segno giroscopio vs visione; (d) confronto con imu_montaggio_case_v5.json (stima del 23/11).
Uscita: training/set_manovre/assi_imu_logger02.json (globale + per sessione, con affidabilita').
"""
import glob, json, os, sys
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from logger02_comune import *

G = 9.80665
OUTJ = os.path.join(HERE, "assi_imu_logger02.json")


def leggi_meta(p):
    m = {}
    for l in open(p):
        if "=" in l: k, v = l.rstrip("\n").split("=", 1); m[k] = v
    return m


def fermi(X, win=1.0):
    """maschera campioni IMU 'fermi': in finestre di 1 s std|a| < 0.008 g e std|gyro| < 0.4 dps"""
    t = X[:, 0] / 1e6; b = np.floor(t / win).astype(int)
    a = np.linalg.norm(X[:, 1:4], axis=1); g = np.linalg.norm(X[:, 4:7], axis=1)
    df = pd.DataFrame(dict(b=b, a=a, g=g)).groupby("b").agg(sa=("a", "std"), sg=("g", "std"), n=("a", "size"))
    ok = df.index[(df.sa < 0.008) & (df.sg < 0.4) & (df.n >= 30)].values
    return np.isin(b, ok), ok


class Integrale:
    """integrale cumulativo di un segnale campionato (per la media su un intervallo qualsiasi)"""
    def __init__(self, t, y):
        self.t = t; dt = np.diff(t)[:, None]
        self.C = np.vstack([np.zeros((1, y.shape[1])), np.cumsum(0.5 * (y[1:] + y[:-1]) * dt, axis=0)])

    def media(self, a, b):
        Ca = np.column_stack([np.interp(a, self.t, self.C[:, i]) for i in range(self.C.shape[1])])
        Cb = np.column_stack([np.interp(b, self.t, self.C[:, i]) for i in range(self.C.shape[1])])
        return (Cb - Ca) / (b - a)[:, None]


def kabsch(A, B, w=None):
    """R che minimizza sum |B - R A|^2 (A,B: Nx3)"""
    w = np.ones(len(A)) if w is None else w
    H = (A * w[:, None]).T @ B
    U, S, Vt = np.linalg.svd(H)
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    return Vt.T @ D @ U.T


def angolo(R1, R2):
    return float(np.degrees(np.arccos(np.clip((np.trace(R1 @ R2.T) - 1) / 2, -1, 1))))


def ang_vec(a, b):
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b), -1, 1))))


def xcorr_lag(f, lags):
    v = [f(l) for l in lags]
    i = int(np.nanargmax(v))
    if 0 < i < len(lags) - 1 and np.isfinite(v[i - 1]) and np.isfinite(v[i + 1]):
        y0, y1, y2 = v[i - 1], v[i], v[i + 1]; den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den != 0 else 0
        return float(lags[i] + d * (lags[1] - lags[0])), float(v[i])
    return float(lags[i]), float(v[i])


def sessione(pref):
    vo = pd.read_csv(os.path.join(WORK, f"vo_{pref}.csv"))
    for c in ("cx", "cy", "cz", "ux", "uy", "uz", "wx", "wy", "wz", "n_inl", "espansione"):
        if c not in vo: vo[c] = np.nan
    X = imu(pref)
    out = dict(sessione=pref)
    fm, binfermi = fermi(X)
    out["secondi_fermi"] = int(len(binfermi))
    if len(binfermi) < 3:
        out["errore"] = "troppo pochi tratti fermi per la verticale"; return out, None
    bias = X[fm, 4:7].mean(0)
    # verticale: un vettore per ogni tratto fermo (bin consecutivi)
    t = X[:, 0] / 1e6; b = np.floor(t).astype(int)
    grp = np.split(binfermi, np.where(np.diff(binfermi) > 1)[0] + 1)
    ups = []
    for gidx in grp:
        sel = np.isin(b, gidx)
        if sel.sum() >= 50: ups.append(X[sel, 1:4].mean(0))
    ups = np.array(ups); un = ups / np.linalg.norm(ups, axis=1)[:, None]
    up_fermo = np.median(un, 0); up_fermo /= np.linalg.norm(up_fermo)
    spread = [ang_vec(u, up_fermo) for u in un]
    # verticale = mediana delle SOSTE. Provata anche la media in marcia: sbaglia il beccheggio di 4-11 gradi (vibrazione fino a 0.5 g
    # sul MPU6050 a +-2 g + maneggio in officina), quindi scartata. Il cavalletto inclina la bici di lato (dispersione soste p90 10-20
    # gradi): sposta il ROLLIO del sistema bici, non l'avanti (l'avanti viene dal moto e l'inclinazione laterale gli e' ortogonale).
    a_n = np.linalg.norm(X[:, 1:4], axis=1)
    mv = pd.Series(a_n).groupby(b).transform("std").values > 0.08
    up_marcia = X[mv, 1:4].mean(0) if mv.sum() > 500 else up_fermo
    up_imu = up_fermo; fonte_up = "soste (mediana)"
    out.update(bias_gyro_dps=bias.round(3).tolist(), n_soste=len(ups), modulo_g_fermo=round(float(np.median(np.linalg.norm(ups, axis=1))), 4),
               verticale_imu=up_imu.round(4).tolist(), verticale_fonte=fonte_up, verticale_marcia_vs_soste_deg=round(ang_vec(up_marcia, up_fermo), 2),
               verticale_dispersione_soste_deg=dict(mediana=round(float(np.median(spread)), 2),
                                                                                            p90=round(float(np.percentile(spread, 90)), 2)))
    # velocita' angolari
    gy = np.radians(X[:, 4:7] - bias)
    Ig = Integrale(t, gy)
    Ia = Integrale(t, X[:, 1:4] * G)
    v = vo[vo.modo.isin(["stereo", "mono"]) & vo.dt_s.notna()].copy()
    v["t1"] = v.t_us / 1e6; v["t0"] = v.t1 - v.dt_s
    wv = v[["wx", "wy", "wz"]].values / v.dt_s.values[:, None]
    ok = np.isfinite(wv).all(1) & (v.n_inl.values >= 15) & (np.linalg.norm(wv, axis=1) < 3.0)
    v = v[ok]; wv = wv[ok]
    # 2. offset grezzo con le norme
    nv = np.linalg.norm(wv, axis=1)

    def c_norm(l):
        ng = np.linalg.norm(Ig.media(v.t0.values + l, v.t1.values + l), axis=1)
        return float(np.corrcoef(ng, nv)[0, 1])
    off0, c0 = xcorr_lag(c_norm, np.arange(-0.30, 0.3001, 0.01))
    # 3. Kabsch con outlier
    wg = Ig.media(v.t0.values + off0, v.t1.values + off0)
    sel = (np.linalg.norm(wg, axis=1) > 0.05) & (nv > 0.05)
    R = kabsch(wg[sel], wv[sel])
    for _ in range(3):
        res = np.linalg.norm(wv - wg @ R.T, axis=1)
        thr = max(3 * np.median(res[sel]), 0.02)
        s2 = sel & (res < thr)
        R = kabsch(wg[s2], wv[s2])
    res = np.linalg.norm(wv - wg @ R.T, axis=1)
    out.update(offset_grezzo_s=round(off0, 3), corr_norme=round(c0, 3), kabsch_n=int(s2.sum()),
               kabsch_residuo_mediano_dps=round(float(np.degrees(np.median(res[s2]))), 3))
    # 4. avanti
    st = v.modo.values == "stereo"
    C = np.where(st[:, None], v[["cx", "cy", "cz"]].values, v[["ux", "uy", "uz"]].values if "ux" in v else np.nan)
    sp = np.where(st, np.linalg.norm(C, axis=1) / v.dt_s.values, np.nan)
    use = (st & (sp > 1.5)) | (~st & np.isfinite(C).all(1) & (v.n_inl.values >= 40))
    D = C[use] / np.linalg.norm(C[use], axis=1)[:, None]
    fwd_cam = np.median(D, 0); fwd_cam /= np.linalg.norm(fwd_cam)
    disp = [ang_vec(d, fwd_cam) for d in D]
    up_cam = R @ up_imu
    x = fwd_cam - np.dot(fwd_cam, up_cam) * up_cam; x /= np.linalg.norm(x)
    z = up_cam; y = np.cross(z, x)
    Rcv = np.vstack([x, y, z])          # cam -> bici
    Riv = Rcv @ R                       # imu -> bici
    pitch_cam = float(np.degrees(np.arcsin(np.dot([0, 0, 1], z))))   # asse ottico sopra(+)/sotto(-) l'orizzontale
    yaw_cam = float(np.degrees(np.arctan2(-np.dot([0, 0, 1.0], y), np.dot([0, 0, 1.0], x))))  # asse ottico a dx(+) dell'avanti
    roll_cam = float(np.degrees(np.arctan2(np.dot([1.0, 0, 0], z), -np.dot([0, 1.0, 0], z))))
    out.update(avanti_cam=fwd_cam.round(4).tolist(), avanti_n=int(use.sum()), avanti_n_stereo=int((use & st).sum()),
               avanti_dispersione_deg=dict(mediana=round(float(np.median(disp)), 2), p90=round(float(np.percentile(disp, 90)), 2)),
               camera_su_bici=dict(asse_ottico_sopra_orizzonte_deg=round(pitch_cam, 2), asse_ottico_a_destra_dell_avanti_deg=round(yaw_cam, 2),
                                   rollio_camera_deg=round(roll_cam, 2)))
    # 5. offset fine sull'imbardata
    yv = (wv @ Rcv.T)[:, 2]

    def c_yaw(l):
        yg = (Ig.media(v.t0.values + l, v.t1.values + l) @ Riv.T)[:, 2]
        return float(np.corrcoef(yg, yv)[0, 1])
    off1, c1 = xcorr_lag(c_yaw, np.arange(-0.30, 0.3001, 0.005))
    # incertezza dell'offset: bootstrap a blocchi di 30 s
    blk = (v.t1.values // 30).astype(int); ub = np.unique(blk); rng = np.random.default_rng(0); bo = []
    for _ in range(30):
        pick = rng.choice(ub, len(ub)); idx = np.concatenate([np.where(blk == u)[0] for u in pick])
        def cy(l, idx=idx):
            yg = (Ig.media(v.t0.values[idx] + l, v.t1.values[idx] + l) @ Riv.T)[:, 2]
            return float(np.corrcoef(yg, yv[idx])[0, 1])
        bo.append(xcorr_lag(cy, np.arange(off1 - 0.05, off1 + 0.0501, 0.005))[0])
    yg = (Ig.media(v.t0.values + off1, v.t1.values + off1) @ Riv.T)[:, 2]
    big = np.abs(yv) > np.radians(5)
    slope = float(np.sum(yg[big] * yv[big]) / np.sum(yg[big] ** 2)) if big.sum() > 20 else np.nan
    sgn = float(np.mean(np.sign(yg[big]) == np.sign(yv[big]))) if big.sum() else np.nan
    out.update(offset_s=round(off1, 4), offset_sd_s=round(float(np.std(bo)), 4), corr_imbardata=round(c1, 3),
               imbardata=dict(n_curve_oltre_5dps=int(big.sum()), stesso_segno_frazione=round(sgn, 3),
                              guadagno_visione_su_giro=round(slope, 3)))
    # 6a. avanti dall'accelerometro da solo: griglia 10 Hz, passa-banda (media 2 s meno media 8 s) su accelerazione orizzontale IMU
    #     e dv/dt della velocita' visiva stereo; direzione u (sistema IMU) = regressione di a_orizz su dv/dt
    if st.sum() > 200:
        vf = (C[st] @ x) / v.dt_s.values[st]
        tv_ = v.t1.values[st] - v.dt_s.values[st] / 2
        tg = np.arange(tv_.min(), tv_.max(), 0.1)
        vg = np.interp(tg, tv_, vf)
        gap = np.interp(tg, v.t1.values[st], np.r_[0, np.diff(v.t1.values[st])]) > 0.3
        sm = lambda y, w: pd.DataFrame(y).rolling(int(w * 10), center=True, min_periods=3).mean().values
        vg = pd.Series(vg).rolling(7, center=True, min_periods=3).median().values   # via i salti isolati della VO
        vs = sm(vg, 2)[:, 0]; dv = np.gradient(vs, 0.1); dvb = dv - sm(dv, 8)[:, 0]
        ai = Ia.media(tg - 0.05 + off1, tg + 0.05 + off1)
        ah = ai - (ai @ up_imu)[:, None] * up_imu[None, :]
        ahb = sm(ah, 2) - sm(sm(ah, 2), 8)
        m = np.isfinite(dvb) & np.isfinite(ahb).all(1) & ~gap & (vs > 1) & (np.abs(dvb) < 3)
        u = (ahb[m] * dvb[m, None]).sum(0) / (dvb[m] ** 2).sum()
        x_imu = Riv.T @ np.array([1.0, 0, 0])
        afw = ahb[m] @ x_imu
        forte = np.abs(afw) > 0.2      # solo dove l'IMU vede un'accelerazione vera (la VO derivata e' rumorosa)
        k_sc = float(np.sum(afw[forte] * dvb[m][forte]) / np.sum(afw[forte] ** 2)) if forte.sum() > 50 else np.nan
        out["controllo_accelerometro"] = dict(
            n_campioni_10hz=int(m.sum()), angolo_avanti_acc_vs_avanti_visivo_deg=round(ang_vec(u, x_imu), 1),
            segno_concorde=bool(np.dot(u, x_imu) > 0),
            scala_dvdt_visivo_su_acc_imu=round(k_sc, 3), n_accelerazioni_vere=int(forte.sum()),
            corr_acc_avanti_vs_dvdt_visivo=round(float(np.corrcoef(afw, dvb[m])[0, 1]), 3),
            nota="passa-banda 2-8 s; scala = regressione di dv/dt visivo su accelerazione IMU dove |a|>0.2 m/s2: ~1 = scala della velocita' "
                 "visiva coerente con l'accelerometro (include beccheggio in frenata e tolleranza MPU6050 +-3%); corr bassa = poche accelerazioni")
    # 6b. espansione
    e = v.espansione.values; cz = C[:, 2]
    mm = st & (sp > 1.5) & np.isfinite(e)
    out["controllo_espansione"] = dict(n=int(mm.sum()), frazione_espansione_positiva=round(float(np.mean(e[mm] > 0)), 3),
                                       frazione_cz_positivo=round(float(np.mean(cz[mm] > 0)), 3))
    return out, dict(R_ic=R, Riv=Riv, Rcv=Rcv, n=int(s2.sum()), up_imu=up_imu, off=off1)


def main():
    files = sorted(glob.glob(os.path.join(WORK, "vo_2*.csv")))
    sess, mats = [], {}
    for f in files:
        pref = os.path.basename(f)[3:-4]
        if not os.path.exists(f + ".meta"): continue
        try:
            o, m = sessione(pref)
        except Exception as ex:   # sessione senza abbastanza dati
            o, m = dict(sessione=pref, errore=repr(ex)[:200]), None
        o["meta"] = leggi_meta(f + ".meta")
        sess.append(o)
        if m: mats[pref] = m
        print(pref, {k: o.get(k) for k in ("offset_s", "corr_imbardata", "kabsch_n", "errore")}, flush=True)
    # sessioni buone per IMU->camera: imbardata ben correlata e abbastanza coppie
    good = [o["sessione"] for o in sess if o["sessione"] in mats and o.get("corr_imbardata", 0) > 0.8 and o["kabsch_n"] > 500]
    # sessioni buone per l'AVANTI (dipende da come e' montato il logger sulla bici): moto stereo vero e accelerometro concorde
    def avanti_ok(o):
        ca = o.get("controllo_accelerometro") or {}
        return (o.get("avanti_n_stereo", 0) >= 1000 and ca.get("segno_concorde") is True
                and (ca.get("angolo_avanti_acc_vs_avanti_visivo_deg") or 99) < 10 and o.get("corr_imbardata", 0) > 0.7)
    goodf = [o["sessione"] for o in sess if o["sessione"] in mats and avanti_ok(o)]
    W = np.array([mats[p]["n"] for p in good], float)
    # rotazioni medie (pesate per numero di coppie usate): proiezione della somma pesata sulle rotazioni (SVD)
    def media_rot(key):
        Mi = sum(w * mats[p][key] for p, w in zip(good, W)); U, _, Vt = np.linalg.svd(Mi)
        return U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
    Ric = media_rot("R_ic") if good else None
    Wf = np.array([mats[p]["n"] for p in goodf], float)
    Riv = None
    if goodf:
        Mi = sum(w * mats[p]["Riv"] for p, w in zip(goodf, Wf)); U, _, Vt = np.linalg.svd(Mi); Riv = U @ np.diag([1, 1, np.linalg.det(U @ Vt)]) @ Vt
    v5 = json.load(open(os.path.join(DEPTH, "imu_montaggio_case_v5.json")))
    Rv5 = np.array(v5["R_imu_to_cam_rettificata_sx"])
    offs = np.array([mats[p]["off"] for p in good]);
    for s in sess:
        p = s["sessione"]
        if p in mats:
            s["R_imu_to_bici"] = mats[p]["Riv"].round(5).tolist(); s["R_imu_to_cam_rett_sx"] = mats[p]["R_ic"].round(5).tolist()
            if Ric is not None: s["scarto_da_globale_imu_cam_deg"] = round(angolo(mats[p]["R_ic"], Ric), 2)
            if Riv is not None: s["scarto_da_globale_imu_bici_deg"] = round(angolo(mats[p]["Riv"], Riv), 2)
            s["usata_nel_globale"] = p in good
            s["avanti_affidabile"] = p in goodf
    lettura = None
    if Riv is not None:
        names = ["x", "y", "z"]
        lettura = {f"bici_{a}": " ".join(f"{'+' if c > 0 else '-'}{abs(c):.3f}*imu_{names[j]}" for j, c in enumerate(Riv[i]) if abs(c) > 0.05)
                   for i, a in enumerate(["avanti", "sinistra", "su"])}
    out = dict(
        unita="logger02", scheda="A (MPU6050, camera SINISTRA)", creato="assi_imu_logger02.py", data="2026-11-25",
        convenzione="v_bici = R_imu_to_bici @ v_imu; bici ISO 8855: x avanti, y sinistra, z su; imbardata + = curva a SINISTRA, "
                    "frenata = accelerazione x NEGATIVA. Accelerometro in g (da fermo legge +1 g verso l'alto), giroscopio in dps meno bias.",
        R_imu_to_bici=Riv.round(5).tolist() if Riv is not None else None,
        lettura_assi=lettura,
        R_imu_to_cam_rett_sx=Ric.round(5).tolist() if Ric is not None else None,
        confronto_con_v5_23nov_deg=round(angolo(Ric, Rv5), 2) if Ric is not None else None,
        offset_temporale_s=dict(valore=round(float(np.median(offs)), 4) if good else None, sd_fra_sessioni=round(float(np.std(offs)), 4) if good else None,
                                definizione="t_imu = t_video + offset (stesso orologio della A): lo stesso evento ha timestamp IMU = timestamp fotogramma + offset; offset<0 = timestamp IMU in anticipo",
                                per_sessione_min_max=[round(float(offs.min()), 4), round(float(offs.max()), 4)] if good else None),
        sessioni_usate=good,
        sessioni_usate_avanti=goodf,
        stabilita_fra_sessioni_deg=dict(imu_cam_max=max(s.get("scarto_da_globale_imu_cam_deg", 0) for s in sess if s.get("usata_nel_globale")),
                                        imu_bici_max=max(s.get("scarto_da_globale_imu_bici_deg", 0) for s in sess if s.get("avanti_affidabile")),
                                        solo_asse_avanti_max=max(ang_vec(mats[p]["Riv"][0], Riv[0]) for p in goodf) if goodf else None,
                                        solo_asse_su_max=max(ang_vec(mats[p]["Riv"][2], Riv[2]) for p in goodf) if goodf else None,
                                        nota="l'asse avanti e' stabile; lo scarto totale e' soprattutto il ROLLIO (verticale dalle soste: bici inclinata sul cavalletto)") if good else None,
        sessioni=sess)
    json.dump(out, open(OUTJ, "w"), indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({k: v for k, v in out.items() if k != "sessioni"}, indent=1, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
