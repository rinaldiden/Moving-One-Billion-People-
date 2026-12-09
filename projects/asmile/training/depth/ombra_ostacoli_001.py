#!/usr/bin/env python3
"""ombra_ostacoli_001.py — ombra Mac (2026-11-25): distanza del primo ostacolo nel corridoio, asmile #001, giro 095037.
Calib B30 con B=0.19656 (T), SGBM full-res rettificato, piano strada stimato per frame (a, vh liberi), ostacolo = altezza>=0.25 m.
Scrive CSV piccolo (1 riga per campione a 5 Hz). Uso: ombra_ostacoli_001.py --step 3 [--start N --n M] --out csv"""
import sys, os, json, argparse, time, csv
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import depth_seg_001 as D
CAL = os.path.join(D.ROOT, "logger", "depth", "calib_asmile-001.json")      # VALIDATA (Daniele 2026-11-25); v1 usava per errore la CANDIDATO_v2_B30
sys.path.insert(0, os.path.join(D.ROOT, "pi", "autonomous"))
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")))
import coppie_stereo as CS   # noqa: E402  09/12: sinistra/destra per orario di scatto, mai per indice
SENS_DIR = os.path.join(D.LOGS, "_sensors")
def load_sens():
    """sensor_hub: parte dal Pi (sensors_t3290-3618_dalPi.csv, file 20261030_180028 con nome-data sbagliato) + file locale 20261125_095548 (t_ms>=3618156). Chiave = t_ms (boottime, come i fotogrammi)."""
    rows = []
    for f in (os.path.join(SENS_DIR, "da_pi_20261125", "sensors_t3290-3618_dalPi.csv"), os.path.join(SENS_DIR, "sensors", "sensors_20261125_095548.csv")):
        for r in csv.DictReader(open(f)):
            if r["enc_steer_raw"] and r["enc_wheel_cum"] and r["imu_gz_dps"]:
                rows.append((int(r["t_ms"]) / 1000.0, int(float(r["enc_steer_raw"])), int(float(r["enc_wheel_cum"])), float(r["imu_gz_dps"])))
    rows.sort(key=lambda x: x[0]); out = []; last = -1
    for r in rows:
        if r[0] > last: out.append(r); last = r[0]
    return out
def make_corridor():
    from corridoio import Corridoio, VelRuota
    import sterzo_calib as SC                  # 07/12: epoca sterzo del giro 25/11 (13/11-04/12, centro 4112) da config/epoche_sterzo_001.json
    cal = SC.calib_file(os.path.join(SENS_DIR, "sensors", "sensors_20261125_095548.csv"))
    cor = Corridoio("asmile-001", calib=cal); cor.orizzonte = 20.0
    return cor, VelRuota(cor.par["m_per_count_ruota"])
def path_xp(cor, k):
    """centro percorso x(Z) (m, + destra, rif. asse bici) per curvatura k, fino a 20 m, con il modulo pi/autonomous/corridoio.py"""
    cor.k = k; cor.psi0 = 0.0; cor.x0 = 0.0; cor._cache = None; cor.orizzonte = 20.0
    z, x = cor.percorso(20.0)
    return lambda Z: np.interp(Z, z, x)
SESS = "session_20261125_095037"
RMIN, RMAX = 0.0, 1e9      # solo registro il rapporto (poi lo valuto)
HMIN, ZMIN, ZMAX, XOFF = 0.25, 1.5, 20.0, 0.098

def setup():
    rc = D.Rect(CAL)
    rc.B = float(np.linalg.norm(rc.c.T)) if hasattr(rc.c, "T") else 0.19656
    # immagini a 500 kbps = molto lisce: SGBM a MEZZA risoluzione (INTER_AREA), blocco 9, uniqueness 5 (a piena risoluzione solo 13-18% valido)
    rc.sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=160, blockSize=9, P1=8 * 81, P2=24 * 81, disp12MaxDiff=2,
        uniquenessRatio=5, speckleWindowSize=100, speckleRange=1, preFilterCap=31, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    rc.fh, rc.cxh = rc.f / 2, rc.cx / 2
    return rc

rc_B = 0.19656
last_g = [None, -999]
def fit_ground(disp):
    """d_g = a (v - vh), RANSAC sui pixel validi righe 450+, colonne 350-930 (davanti alla bici)."""
    sub = np.hstack([disp[225:, 110:330], disp[225:, 470:550]])    # esclude la barra sfocata (x~680-930) della cam sx
    vs, us = np.nonzero(sub > 6)
    if len(vs) < 1500: return None
    idx = np.random.default_rng(0).choice(len(vs), min(len(vs), 20000), replace=False)
    v = vs[idx] + 225.0; d = sub[vs[idx], us[idx]]
    best = None
    rng = np.random.default_rng(1)
    for _ in range(150):
        i, j = rng.choice(len(v), 2, replace=False)
        if abs(v[i] - v[j]) < 30: continue
        a = (d[i] - d[j]) / (v[i] - v[j])
        if not 0.12 < a < 0.45: continue
        vh = v[i] - d[i] / a
        n = int((np.abs(d - a * (v - vh)) < 1.0).sum())
        if best is None or n > best[0]: best = (n, a, vh)
    if best is None or best[0] < 0.20 * len(v): return None
    n, a, vh = best
    inl = np.abs(d - a * (v - vh)) < 1.0
    A = np.vstack([v[inl], np.ones(inl.sum())]).T
    s, c = np.linalg.lstsq(A, d[inl], rcond=None)[0]
    if s <= 0: return None
    if not 0.70 <= rc_B / s <= 0.95: return None          # altezza camera plausibile (0.77 nominale)
    return float(s), float(-c / s), float(inl.mean())

def analyse(rc, disp, xp, hw):
    g = fit_ground(disp)
    if g is not None: last_g[0] = g; last_g[1] = 0
    else:
        last_g[1] += 1
        if last_g[0] is None or last_g[1] > 15: return None, []     # niente piano: nessuna misura (dichiarato)
        g = last_g[0]
    a, vh, frac = g
    Hh, Wh = disp.shape
    v = np.arange(Hh, dtype=np.float32)[:, None]
    dg = np.maximum(a * (v - vh), 0.1)
    valid = disp > 5
    Z = np.where(valid, rc.fh * rc.B / np.maximum(disp, 1e-3), 0)
    X = (np.arange(Wh, dtype=np.float32)[None, :] - rc.cxh) * Z / rc.fh - XOFF
    hperp = rc.B / a
    y = hperp * (disp - dg) / np.maximum(disp, 1e-3)
    m = valid & (Z >= ZMIN) & (Z <= ZMAX) & (np.abs(X - xp(Z)) <= hw) & (y >= HMIN + 2 * hperp / np.maximum(disp, 1.0)) & (y <= 2.5)
    m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    out = []
    for k in range(1, n):
        x0, y0, bw, bh, area = st[k]
        mk = lab == k
        zz = Z[mk]
        if len(zz) == 0: continue
        z20, z50, z80 = np.percentile(zz, [20, 50, 80])
        zm = float(z50)
        if area * (zm / rc.fh) ** 2 < 0.02: continue                      # >= ~17x17 cm
        if bh * zm / rc.fh < 0.20: continue                                # estensione verticale >= 25 cm
        if area < 0.20 * bw * bh: continue                                 # compatto, non frammenti sparsi
        if z80 > 1.6 * z20 + 0.7: continue                                 # un oggetto, non un pezzo di fondale
        ys_, xs_ = np.nonzero(mk)
        base = ys_ >= np.percentile(ys_, 85)                               # la base deve poggiare a terra
        if float(np.median(y[ys_[base], xs_[base]])) > 0.40: continue
        # controllo incrociato col piano strada: distanza del punto di contatto (riga piu' bassa) vs Z stereo, entro 30%
        vb = float(np.median(ys_[base])); dgb = a * (vb - vh)
        zpl = rc.fh * rc.B / dgb if dgb > 1 else 1e9
        if not (RMIN < zm / zpl < RMAX): continue
        out.append(dict(z=zm, z20=float(z20), zpl=float(zpl), wm=float(bw * zm / rc.fh), x=float(np.median(X[mk])), h=float(np.median(y[mk])), box=[int(2 * x0), int(2 * y0), int(2 * (x0 + bw)), int(2 * (y0 + bh))], area=int(area), zspan=float(z80 / max(z20, .1))))
    out.sort(key=lambda o: o["z"])
    return dict(a=a, vh=vh, frac=frac, hperp=hperp), out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--step", type=int, default=3); ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--n", type=int, default=10**9); ap.add_argument("--out", required=True); ap.add_argument("--dritto", action="store_true", help="solo attribuzione: corridoio dritto (k=0), larghezza 1.10"); a = ap.parse_args()
    rc = setup(); sd = os.path.join(D.LOGS, SESS)
    fr = list(csv.DictReader(open(os.path.join(sd, "frames_left.csv"))))
    meta = json.load(open(os.path.join(sd, "metadata.json"))); off = meta["clock_map_start"]["wall_minus_boottime_s"]
    vL = os.path.join(D.LOGS, f"{SESS}_right.h264"); vR = os.path.join(D.LOGS, f"{SESS}_left.h264")
    cor, vr = make_corridor(); sens = load_sens(); si = 0; hw = cor.hw; rows = []; t0 = time.time()
    for i, (Lr, Rr) in enumerate(CS.zip_coppie(vL, vR)):
        if Rr is None:   # coppia oltre 5 ms o senza scatto (coppie_stereo, come a bordo)
            continue
        if i >= a.start + a.n: break
        if i < a.start or (i - a.start) % a.step: continue
        L, R = rc(Lr, Rr)
        Lh = cv2.resize(L, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); Rh = cv2.resize(R, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        disp = rc.sgbm.compute(Lh, Rh).astype(np.float32) / 16.0
        ts = int(fr[i]["t_ms"]) / 1000.0
        while si < len(sens) and sens[si][0] <= ts:                      # replay causale sterzo + imbardata + velocita' ruota
            tt_, st_, cum_, gz_ = sens[si]; cor.update(tt_, st_, vr.update(tt_, cum_), gz_); si += 1
        stale = si == 0 or ts - sens[si - 1][0] > 0.5
        k = 0.0 if (stale or a.dritto) else cor.k
        g, obs = analyse(rc, disp, path_xp(cor, k), hw)
        tw = ts + off
        rows.append(dict(frame=i, t_wall=round(tw, 3), ground=g, obs=obs[:4], k=round(float(k), 5), steer_deg=round(float(cor.steer_deg), 2), sens_stale=bool(stale)))
        if len(rows) % 50 == 0: print(i, f"{time.time()-t0:.0f}s", flush=True)
    json.dump(dict(calib="calib_asmile-001.json VALIDATA", hw=hw, corridoio="curvo (pi/autonomous/corridoio.py, sterzo+gz), 20 m", B=rc.B, f=rc.f, rows=rows), open(a.out, "w"))
    print("fatto", len(rows), f"{time.time()-t0:.0f}s")
if __name__ == "__main__":
    main()
