#!/usr/bin/env python3
"""camera.py - CAMPIONE PICCOLO: yaw rate dal flusso ottico della camera sinistra di #001 (nessun giroscopio), poi la stessa stima
dell'angolo di manubrio (stesso kappa e stessa mappa di analisi.py) e confronto con AMT22 e con la stima IMU.

Metodo: Shi-Tomasi + Lucas-Kanade tra fotogrammi consecutivi a 640x400, punti nella fascia alta (lontana, poca traslazione),
coordinate normalizzate con K e distorsione di calib_asmile-001.20261202.json, yaw = -mediana(dx_norm)/dt (la scena va a sinistra se
la bici gira a destra; camera montata capovolta ma registrata con flip, quindi dritta: il segno e' verificato contro l'IMU, non assunto).
La velocita' v resta dall'encoder ruota (la camera da sola non da' la scala): "solo camera" qui = niente giroscopio e niente AMT22.
Uso: nice /usr/bin/python3 camera.py <sessione_video> <file_sensori_hub> <epoca21=1 per usare lo zero 21/12>
"""
import csv, json, os, sys, time
import numpy as np
import cv2

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import carica as C   # noqa: E402
import stima as S    # noqa: E402
import sterzo_calib as SC   # noqa: E402

CAL = os.path.join(C.ASMILE, "logger", "depth", "calib_asmile-001.20261202.json")


def flusso_yaw(video, frames_csv, t0_ms, t1_ms, scala=0.5, max_punti=150):
    K = np.array(json.load(open(CAL))["K_left"])
    dist = np.array(json.load(open(CAL))["dist_left"])
    fr = [(int(r["frame"]), float(r["t_ms"])) for r in csv.DictReader(open(frames_csv))]
    tf = {i: t for i, t in fr}
    cap = cv2.VideoCapture(video)
    Ks = K.copy()
    Ks[:2] *= scala
    prev = None
    out_t, out_w, ms = [], [], []
    i = -1
    while True:
        ok, im = cap.read()
        if not ok:
            break
        i += 1
        t = tf.get(i)
        if t is None or t < t0_ms - 500:
            continue
        if t > t1_ms:
            break
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) if im.ndim == 3 else im
        g = cv2.resize(g, None, fx=scala, fy=scala, interpolation=cv2.INTER_AREA)
        h, w = g.shape
        a = time.perf_counter()
        if prev is not None:
            mask = np.zeros_like(g)
            mask[int(0.10 * h):int(0.52 * h), int(0.08 * w):int(0.92 * w)] = 255
            p0 = cv2.goodFeaturesToTrack(prev[1], max_punti, 0.01, 8, mask=mask)
            if p0 is not None and len(p0) >= 12:
                p1, st, _ = cv2.calcOpticalFlowPyrLK(prev[1], g, p0, None, winSize=(21, 21), maxLevel=3)
                st = st.ravel() == 1
                if st.sum() >= 12:
                    n0 = cv2.undistortPoints(p0[st], Ks, dist).reshape(-1, 2)
                    n1 = cv2.undistortPoints(p1[st], Ks, dist).reshape(-1, 2)
                    dx = n1[:, 0] - n0[:, 0]
                    m = np.abs(dx - np.median(dx)) < 3 * (1.4826 * np.median(np.abs(dx - np.median(dx))) + 1e-4)
                    dt = (t - prev[0]) / 1000.0
                    if m.sum() >= 8 and 0.03 < dt < 0.2:
                        out_t.append(t)
                        out_w.append(-float(np.median(dx[m])) / dt)       # rad/s, + = destra (scena verso sinistra)
        ms.append((time.perf_counter() - a) * 1000)
        prev = (t, g)
    return np.array(out_t), np.array(out_w), np.array(ms)


def main(video, frames_csv, hub_csv, usa_zero_2112):
    d = C.leggi(hub_csv)
    t = d["t_ms"]
    v = C.velocita(t, d["enc_wheel_cum"])
    fr = np.loadtxt(frames_csv, delimiter=",", skiprows=1, usecols=(1,))
    t0, t1 = fr[0], fr[-1]
    om_imu, vv = S.preparazione(d, v)
    tc, wc, ms = flusso_yaw(video, frames_csv, t0, t1)
    # sul tempo dei fotogrammi
    vf = np.interp(tc, t, np.nan_to_num(vv))
    wi = np.interp(tc, t, om_imu)
    corr = np.corrcoef(wc[vf > 1], wi[vf > 1])[0, 1] if (vf > 1).sum() > 20 else np.nan
    gain = float(np.sum(wc[vf > 1] * wi[vf > 1]) / np.sum(wi[vf > 1] ** 2)) if (vf > 1).sum() > 20 else np.nan
    dtf = float(np.median(np.diff(tc))) / 1000.0
    kc, ossc, vrc = S.kappa(wc, vf, tau=0.25, vmin=0.3) if False else (None, None, None)
    # kappa a passo fotogrammi
    w = np.isfinite(vf).astype(float)
    n1, _ = S.ewma(wc * vf, w, 0.25, dt=dtf)
    n2, _ = S.ewma(vf * vf, w, 0.25, dt=dtf)
    kc = n1 / n2
    ossc = n2 >= 1.0
    c = json.load(open(os.path.join(QUI, "risultati.json")))["mappa"]["cubw"]["coef_tutti"]
    est_cam = c[0] * kc + c[1] * kc ** 3
    # stima IMU e AMT22 sullo stesso istante
    k_i, oss_i, vr_i = S.kappa(om_imu, vv, tau=0.25, vmin=0.3)
    est_imu = c[0] * k_i + c[1] * k_i ** 3
    eps = SC.epoche()["epoche"]
    ep = [e for e in eps if e["nome"].startswith("21/12 encoder sterzo e motore fissati")][0]
    cal = SC.calib_da_epoca(SC._completa(SC.epoche(), ep, "asmile-001"))
    raw = d["enc_steer_raw"]
    amt = np.full(len(raw), np.nan)
    okr = np.isfinite(raw)
    amt[okr] = SC.gradi(raw[okr].astype(np.int64), cal)
    amt_f = np.interp(tc, t, np.nan_to_num(amt))
    ei = np.interp(tc, t, np.nan_to_num(est_imu))
    m = ossc & (vf >= 1.0)
    r = {"video": os.path.basename(video), "fotogrammi_validi": int(len(tc)), "s_con_v>=1": round(float(m.sum() * dtf), 1),
         "corr_yaw_camera_vs_imu": round(float(corr), 3), "guadagno_camera/imu": round(gain, 3),
         "ms_per_fotogramma_Mac_mediana": round(float(np.median(ms)), 1), "ms_p95": round(float(np.percentile(ms, 95)), 1)}
    if m.sum() > 50:
        for nome, e in (("camera_vs_AMT22", est_cam - amt_f), ("imu_vs_AMT22", ei - amt_f), ("camera_vs_imu", est_cam - ei)):
            a = np.abs(e[m])
            r[nome] = {"med": round(float(np.median(a)), 2), "p95": round(float(np.percentile(a, 95)), 2), "p99": round(float(np.percentile(a, 99)), 2),
                       "bias": round(float(np.median(e[m])), 2)}
        for lo, hi in ((0.3, 1), (1, 2), (2, 9)):
            mm = ossc & (vf >= lo) & (vf < hi)
            if mm.sum() > 20:
                a = np.abs((est_cam - amt_f)[mm])
                r[f"camera_vs_AMT22_v{lo}-{hi}"] = {"n": int(mm.sum()), "med": round(float(np.median(a)), 2), "p95": round(float(np.percentile(a, 95)), 2)}
    return r, dict(tc=tc, est_cam=est_cam, est_imu=ei, amt=amt_f, m=m, vf=vf)


if __name__ == "__main__":
    import glob
    casi = [("session_20261222_160043", "sensors_20261222_155837.csv", "22/12 giro pulito (zero 21/12 fissato)"),
            ("session_20261223_113243_8ec29ada", "sensors_20261030_180026_38989c8c.csv", "23/12 11:32, tratto in cui AMT22 e IMU divergono")]
    ris = {}
    ser = {}
    for sess, hub, nome in casi:
        dsess = os.path.join(C.RADICE, sess)
        vid = os.path.join(C.RADICE, sess + "_left.h264")
        hubp = glob.glob(os.path.join(C.RADICE, "_sensors", "sensors", hub))[0]
        print(nome)
        r, s = main(vid, os.path.join(dsess, "frames_left.csv"), hubp, True)
        print(json.dumps(r, indent=1))
        ris[nome] = r
        ser[nome] = s
    json.dump(ris, open(os.path.join(QUI, "risultati_camera.json"), "w"), indent=1)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(len(ser), 1, figsize=(12, 3.6 * len(ser)))
    for a, (nome, s) in zip(np.atleast_1d(ax), ser.items()):
        t = (s["tc"] - s["tc"][0]) / 1000
        mm = s["m"]
        a.plot(t, s["amt"], label="AMT22", lw=1)
        a.plot(t[mm], s["est_imu"][mm], ".", ms=2, label="stima IMU+ruota")
        a.plot(t[mm], s["est_cam"][mm], ".", ms=2, label="stima camera+ruota")
        a.set_title(nome)
        a.set_ylabel("gradi manubrio")
        a.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.abspath(os.path.join(QUI, "..", "..", "agents", "rapporti", "stima_angolo_sterzo_senza_encoder_20261224_camera.png")), dpi=110)
