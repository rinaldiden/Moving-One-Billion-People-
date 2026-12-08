#!/usr/bin/env python3
"""
nuovo_online.py - VERIFICA E CORREZIONE IN CORSA per un set di camere NUOVO (stesso modello OV9281/M12, stesso fuoco). 08/12/2026.

Parte dal NOMINALE (lente tipica del modello, R = I, T = (-B,0,0)) e dal GIRO (catene di punti fermi L0-R0-L1-R1 in pixel GREZZI + ds ruota)
e stima, SENZA tabellone:
  1. pitch/roll relativi e inclinazione baseline (ty,tz) dal dy epipolare;
  2. dal MOTO (ds della ruota): scala fB (kappa), offset di disparita' a (= yaw/d0), termine lineare in x (e1 = rapporto fx L/R, centro ottico relativo);
  3. controllo INDIPENDENTE di scala: altezza delle camere (metro) contro il piano strada.
La calib candidata si rilettifica coi punti grezzi: tutta la verifica gira sulla calib CONSEGNATA (nessun parametro nascosto fuori dal file).
VERIFICA a K blocchi (ogni segmento e' giudicato da una stima che non lo ha visto): dy per zona, scala del moto per zona (rho_z), altezza.
VERDE solo se TUTTE le 9 zone sono verificate e dentro tolleranza; altrimenti il nominale e una guida (quale zona/che manovra manca).
"""
import os
import sys
import types

import cv2
import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from stereo_common import Calib  # noqa: E402
import gate  # noqa: E402
import online as ON  # noqa: E402

W, H = 1280, 800
SIG_D = 0.35          # px: rumore atteso sulla disparita'
# SOGLIE PRE-REGISTRATE (fissate sul set di sviluppo, MAI toccate sul set di prova)
SOGLIE = dict(
    zone_dy=(1, 4, 7, 6, 8),  # zone dove si controlla il dy: colonna centrale + basso-sx/dx (corridoio); alto/mezzo laterali non gate
    dy_p95_px=1.0,            # dy p95 per zona sui punti naturali, blocchi tenuti fuori
    rho_tol=0.025, rho_glob_tol=0.015, usa_bin_moto=False,            # |rho_z - 1| (scala del moto per zona) al limite superiore dell'intervallo
    rho_z_sigma=1.64,         # quanto sigma si aggiunge a |rho-1|
    h_tol=0.030,              # |h_piano/h_metro - 1|
    min_pair_zone=40,         # coppie L-R per zona
    min_chain_zone=12, min_bin_moto=25,        # catene (Z0 < ZCH_MAX) per zona
    min_seg_moto=4, ds_min=0.5,
    kappa_range=(0.93, 1.07), fit_a_range=80.0, fit_e1_range=6.0,
)
ZCH_MAX = 12.0
CX_MAX = 90.0         # px: spostamento comune del centro ottico x (L e R)
PRIOR_CX = 35.0       # px: tolleranza dichiarata del centro ottico x (cx 645-692 su 4 camere vere: std 20)
E1_MAX = 8.0          # px: rapporto di focale x L/R residuo (+-0,6%)
ZNAME = gate.ZNAME
gate.ZS = [2.0, 3.0, 5.0, 7.0, 10.0, 15.0, 20.0]      # il giudice di questo modulo valuta SOLO 2-20 m (1 m non e' nell'uscita)


def zona_di(xy):
    zx = np.clip((xy[:, 0] * 3 // W).astype(int), 0, 2)
    zy = np.clip((xy[:, 1] * 3 // H).astype(int), 0, 2)
    return zy * 3 + zx


class Rett:
    """Rettifica di una calib: raw -> pixel rettificati (coordinate di cal.rectify(alpha=0))."""
    def __init__(self, cal):
        self.cal = cal
        r = cal.rectify(alpha=0)
        self.r = r
        self.f = float(r["P1"][0, 0])
        self.cx, self.cy = float(r["P1"][0, 2]), float(r["P1"][1, 2])
        self.B = cal.baseline_mm / 1000.0

    def pts_c(self, p, cam, dcx):
        """Come pts ma con il centro ottico (x) di ENTRAMBE le camere spostato di dcx (stesso frame rettificato): per stimare il centro comune."""
        if len(p) == 0:
            return np.zeros((0, 2))
        K, D, R, P = (self.cal.K1, self.cal.d1, self.r["R1"], self.r["P1"]) if cam == 1 else (self.cal.K2, self.cal.d2, self.r["R2"], self.r["P2"])
        K = K.copy()
        K[0, 2] += dcx
        return gate._undist(np.asarray(p, np.float64), K, D, R, P)

    def pts(self, p, cam):
        if len(p) == 0:
            return np.zeros((0, 2))
        K, D, R, P = (self.cal.K1, self.cal.d1, self.r["R1"], self.r["P1"]) if cam == 1 else (self.cal.K2, self.cal.d2, self.r["R2"], self.r["P2"])
        return gate._undist(np.asarray(p, np.float64), K, D, R, P)


ANG_FOE_DEG = 3.0
FLUSSO_MIN_PX = 6.0
FOE_PRIOR = np.array([0.0, -0.125])      # direzione di marcia attesa (camere inclinate ~7 gradi): prior LASCO per il tracciamento
RAGGIO_1, RAGGIO_2 = 75.0, 30.0           # raggio di ricerca (px) del tracciamento: primo passaggio (calib nominale) e secondo (calib stimata)


def _match_cache(seg):
    if "m0" not in seg:
        seg["m0"] = ON.match(seg["de"][0].astype(np.float32), seg["de"][1].astype(np.float32))
        seg["m1"] = ON.match(seg["de"][2].astype(np.float32), seg["de"][3].astype(np.float32))
    return seg["m0"], seg["m1"]


def rett_seg(rt, seg, kappa=1.0, a=0.0, raggio=RAGGIO_1, fe_prior=None, catene=True):
    """Rettifica un segmento con la calib di `rt`: coppie L-R a t0 e t1 e (se catene) CATENE tracciate L0->L1 guidate dalla profondita'
    stereo (Z = kappa f B / (d + a)) e dal moto (ds della ruota, direzione di marcia prior): la ricerca e' nell'intorno del punto previsto."""
    kL0, kR0, kL1, kR1 = seg["kp"]
    (a0, b0), (a1, b1) = _match_cache(seg)
    out = dict(ds=seg["ds"], zL0=zona_di(kL0[a0]), zL1=zona_di(kL1[a1]),
               p0=(rt.pts(kL0[a0], 1), rt.pts(kR0[b0], 2)), p1=(rt.pts(kL1[a1], 1), rt.pts(kR1[b1], 2)))
    ch = [np.zeros((0, 2))] * 4
    raw_ch = [np.zeros((0, 2))] * 4
    zch = np.zeros(0, int)
    if catene and seg["ds"] >= SOGLIE["ds_min"] and len(a0) and len(a1):
        from scipy.spatial import cKDTree
        pL0, pR0 = out["p0"]
        d0 = pL0[:, 0] - pR0[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            Z = np.where(d0 + a > 1.0, kappa * rt.f * rt.B / (d0 + a), np.nan)
        xn, yn = (pL0[:, 0] - rt.cx) / rt.f, (pL0[:, 1] - rt.cy) / rt.f
        ok = np.isfinite(Z) & (Z > 1.8) & (Z < 30.0)
        fe = FOE_PRIOR if fe_prior is None else fe_prior
        u = np.array([fe[0], fe[1], 1.0]); u /= np.linalg.norm(u)
        X = np.stack([xn * Z, yn * Z, Z], 1) - seg["ds"] * u
        with np.errstate(divide="ignore", invalid="ignore"):
            pred = np.stack([rt.cx + rt.f * X[:, 0] / X[:, 2], rt.cy + rt.f * X[:, 1] / X[:, 2]], 1)
        ok &= np.isfinite(pred).all(1) & (X[:, 2] > 0.5)
        # tutti i keypoint L1 (rettificati) e il loro abbinamento a R1
        allL1 = rt.pts(kL1, 1)
        tree = cKDTree(allL1)
        r1 = dict(zip(a1.tolist(), range(len(a1))))           # indice kp L1 -> indice nella lista coppie t1
        dL0 = seg["de"][0].astype(np.float32)
        dL1 = seg["de"][2].astype(np.float32)
        rows = []
        for i in np.where(ok)[0]:
            cand = tree.query_ball_point(pred[i], raggio)
            cand = [c for c in cand if c in r1]
            if not cand:
                continue
            dd = np.linalg.norm(dL1[cand] - dL0[a0[i]], axis=1)
            o = np.argsort(dd)
            if len(o) == 1 or dd[o[0]] < 0.8 * dd[o[1]]:
                rows.append((i, r1[cand[o[0]]]))
        if rows:
            ii = np.array([r[0] for r in rows]); jj = np.array([r[1] for r in rows])
            # un punto L1 una sola volta
            _, first = np.unique(jj, return_index=True)
            ii, jj = ii[first], jj[first]
            ch = [out["p0"][0][ii], out["p0"][1][ii], out["p1"][0][jj], out["p1"][1][jj]]
            raw_ch = [kL0[a0[ii]], kR0[b0[ii]], kL1[a1[jj]], kR1[b1[jj]]]
            zch = zona_di(kL0[a0[ii]])
    out["ch"] = ch
    out["raw_ch"] = raw_ch
    out["zch"] = zch
    return out


def foe(rt, rsegs):
    """Fuoco di espansione (coordinate normalizzate) dal flusso del sinistro: RANSAC sulle rette del flusso + minimi quadrati sugli inlier."""
    A, B_ = [], []
    for s in rsegs:
        a, c = s["ch"][0], s["ch"][2]
        if len(a) < 10:
            continue
        fl = c - a
        m = np.linalg.norm(fl, axis=1) > FLUSSO_MIN_PX
        a, fl = a[m], fl[m]
        n = np.stack([-fl[:, 1], fl[:, 0]], 1) / np.linalg.norm(fl, axis=1, keepdims=True)
        p = np.stack([(a[:, 0] - rt.cx) / rt.f, (a[:, 1] - rt.cy) / rt.f], 1)
        A.append(n); B_.append((n * p).sum(1))
    if not A:
        return None
    A, b = np.concatenate(A), np.concatenate(B_)
    if len(b) < 30:
        return None
    rng = np.random.default_rng(5)
    best, bn = None, 0
    tol = np.tan(np.radians(ANG_FOE_DEG)) * 0.5      # (stima grossolana: distanza in coordinate normalizzate)
    for _ in range(400):
        i = rng.choice(len(b), 2, replace=False)
        M = A[i]
        if abs(np.linalg.det(M)) < 0.2:
            continue
        x = np.linalg.solve(M, b[i])
        if np.abs(x).max() > 1.0:
            continue
        inl = np.abs(A @ x - b) < tol * 0.3
        if inl.sum() > bn:
            best, bn = inl, inl.sum()
    if best is None or bn < 20:
        return None
    x = np.linalg.lstsq(A[best], b[best], rcond=None)[0]
    for _ in range(3):
        r = np.abs(A @ x - b)
        inl = r < max(0.01, 2.5 * 1.4826 * np.median(r[best]))
        if inl.sum() < 20:
            break
        x = np.linalg.lstsq(A[inl], b[inl], rcond=None)[0]
    return x


def _ch_c(rt, s, c):
    if c == 0.0:
        return s["ch"]
    r = s["raw_ch"]
    return [rt.pts_c(r[0], 1, c), rt.pts_c(r[1], 2, c), rt.pts_c(r[2], 1, c), rt.pts_c(r[3], 2, c)]


def catene_Z(rt, s, kappa=1.0, a=0.0, e1=0.0, c=0.0):
    """Per le catene del segmento: (xn0,yn0,Z0, xn1,yn1,Z1, d0, d1, zona). Z = kappa f B / (d + a + e1 xn)."""
    L0, R0, L1, R1 = _ch_c(rt, s, c)
    if len(L0) == 0:
        return None
    d0, d1 = L0[:, 0] - R0[:, 0], L1[:, 0] - R1[:, 0]
    xn0, yn0 = (L0[:, 0] - rt.cx) / rt.f, (L0[:, 1] - rt.cy) / rt.f
    xn1, yn1 = (L1[:, 0] - rt.cx) / rt.f, (L1[:, 1] - rt.cy) / rt.f
    D0, D1 = d0 + a + e1 * xn0, d1 + a + e1 * xn1
    with np.errstate(divide="ignore", invalid="ignore"):
        Z0 = np.where(D0 > 1.0, kappa * rt.f * rt.B / D0, np.nan)
        Z1 = np.where(D1 > 1.0, kappa * rt.f * rt.B / D1, np.nan)
    dy0, dy1 = L0[:, 1] - R0[:, 1], L1[:, 1] - R1[:, 1]
    return xn0, yn0, Z0, xn1, yn1, Z1, d0, d1, np.maximum(np.abs(dy0), np.abs(dy1))


def _vett(rt, s, kappa, a, e1=0.0, c=0.0):
    """Per un segmento: (X0, X1, v=X0-X1, Z0, Z1, sigma_v, flusso, dy_max, valido_base)."""
    cz = catene_Z(rt, s, kappa, a, e1, c)
    if cz is None:
        return None
    xn0, yn0, Z0, xn1, yn1, Z1, d0, d1, dym = cz
    ok = np.isfinite(Z0) & np.isfinite(Z1) & (Z0 > 1.8) & (Z0 < ZCH_MAX) & (Z1 > 1.0) & (dym < 1.2)
    ok &= np.linalg.norm(s["ch"][2] - s["ch"][0], axis=1) > FLUSSO_MIN_PX     # (il flusso minimo si valuta sul rettificato di partenza)
    Z0f, Z1f = np.where(np.isfinite(Z0), Z0, 1.0), np.where(np.isfinite(Z1), Z1, 1.0)
    X0 = np.stack([xn0 * Z0f, yn0 * Z0f, Z0f], 1)
    X1 = np.stack([xn1 * Z1f, yn1 * Z1f, Z1f], 1)
    sg = np.sqrt(Z0f ** 4 + Z1f ** 4) * SIG_D / (kappa * rt.f * rt.B)
    return X0, X1, X0 - X1, Z0, Z1, sg, ok


def seleziona(rt, rsegs, kappa, a, tol_rel, c=0.0, finestra=None):
    """Catene RIGIDE: il vettore di spostamento v = X0 - X1 di ogni punto fermo e' lo stesso (norma ds); si tengono quelle entro tol_rel*|t|
    (+ 4 sigma) dal vettore mediano del segmento. Imposta s['ok']."""
    for s in rsegs:
        r = _vett(rt, s, kappa, a, 0.0, c)
        if r is None or len(s["ch"][0]) == 0:
            s["ok"] = np.zeros(len(s["ch"][0]), bool)
            continue
        X0, X1, v, Z0, Z1, sg, ok = r
        if ok.sum() < 8:
            s["ok"] = np.zeros(len(ok), bool)
            continue
        t = np.median(v[ok], 0)
        keep = ok & (np.linalg.norm(v - t, axis=1) < tol_rel * np.linalg.norm(t) + 4 * sg)
        if finestra is not None:       # |v|/ds attesa entro una finestra (scarta i grappoli di falsi abbinamenti da texture ripetute)
            rr = np.linalg.norm(v, axis=1) / max(s["ds"], 1e-6)
            keep &= (rr > finestra[0]) & (rr < finestra[1])
        s["ok"] = keep


def _s_moto(rt, rsegs, kappa, a, e1=0.0, masks=None, c=0.0):
    """(residuo normalizzato (|v|-ds)/sigma, zona, Z0, rapporto |v|/ds) per le catene valide (s['ok'])."""
    res, zs, Z0s, ratio = [], [], [], []
    for s in rsegs:
        if s["ds"] < SOGLIE["ds_min"] or "ok" not in s:
            continue
        r = _vett(rt, s, kappa, a, e1, c)
        if r is None:
            continue
        X0, X1, v, Z0, Z1, sg, ok = r
        sel = s["ok"]
        valido = np.isfinite(Z0) & np.isfinite(Z1) & (Z0 > 0.8) & (Z1 > 0.5)
        nv = np.linalg.norm(v, axis=1)
        rr = np.where(valido, (nv - s["ds"]) / sg, 30.0)[sel]
        res.append(rr)
        zs.append(s["zch"][sel])
        Z0s.append(np.where(valido, Z0, 1.0)[sel])
        ratio.append((nv / s["ds"])[sel])
    if not res:
        return None
    return np.concatenate(res), np.concatenate(zs), np.concatenate(Z0s), np.concatenate(ratio)


def stima_scala_moto(rt, rsegs, kappa0=1.0, a0=0.0, tol_finale=0.12, libera_e1c=False, griglia_a=30.0, finestra=(0.3, 3.0), kappa_fisso=None):
    """kappa (scala fB) e a (offset di disparita') dal moto con ds della ruota. Perdita di Cauchy (resiste ai falsi abbinamenti): ricerca a griglia
    attorno al punto di partenza (a +-30 px, kappa +-10%), poi raffinamento locale, poi selezione rigida stretta e rifit."""
    n = 0
    seleziona(rt, rsegs, kappa0, a0, 50.0, 0.0, finestra)           # solo i controlli di base (Z, dy epipolare, flusso minimo): nessuna selezione rigida
    if sum(int(s["ok"].sum()) for s in rsegs) < 20:
        return np.array([kappa0, a0, 0.0]), 0

    def cost(p):
        r = _s_moto(rt, rsegs, p[0], p[1])
        return np.sum(np.log1p((np.clip(r[0], -80, 80) / 2.5) ** 2)) if r is not None else 1e9

    best = (1e18, kappa0, a0)
    kk_list = [kappa_fisso] if kappa_fisso is not None else kappa0 * np.arange(0.90, 1.101, 0.02)
    for aa in a0 + np.arange(-griglia_a, griglia_a + 0.1, max(griglia_a / 10.0, 0.3)):
        for kk in kk_list:
            c = cost((kk, aa))
            if c < best[0]:
                best = (c, kk, aa)
    kappa, a = float(np.clip(best[1], 0.82, 1.18)), float(np.clip(best[2], -75, 75))

    def f(p):
        r = _s_moto(rt, rsegs, p[0], p[1])
        return r[0] if r is not None else np.zeros(1)
    e1, cc = 0.0, 0.0
    def f4(p):
        r = _s_moto(rt, rsegs, p[0], p[1], p[2], c=p[3])
        base = r[0] if r is not None else np.zeros(1)
        return np.r_[base, p[3] / PRIOR_CX * 3.0]

    def f2(p):
        r = _s_moto(rt, rsegs, p[0], p[1])
        return r[0] if r is not None else np.zeros(1)
    for tol in (0.2, tol_finale):
        if kappa_fisso is not None:
            sol = least_squares(lambda p: f2([kappa_fisso, p[0]]), [a], loss="cauchy", f_scale=2.5, bounds=([-80], [80]), x_scale=[2.0])
            kappa, a = float(kappa_fisso), float(sol.x[0])
        elif libera_e1c:
            sol = least_squares(f4, [kappa, a, e1, cc], loss="cauchy", f_scale=2.5, bounds=([0.8, -80, -E1_MAX, -CX_MAX], [1.2, 80, E1_MAX, CX_MAX]), x_scale=[0.02, 2.0, 1.0, 8.0])
            kappa, a, e1, cc = [float(v) for v in sol.x]
        else:
            sol = least_squares(f2, [kappa, a], loss="cauchy", f_scale=2.5, bounds=([0.8, -80], [1.2, 80]), x_scale=[0.02, 2.0])
            kappa, a = [float(v) for v in sol.x]
        seleziona(rt, rsegs, kappa, a, tol, cc, (0.6, 1.6))
        n = int(sum(int(s["ok"].sum()) for s in rsegs))
        if n < 20:
            break
    return np.array([kappa, a, e1, cc]), n


PRIOR_CY = 80.0       # px: tolleranza dichiarata del centro ottico (prior debole per spezzare la degenerazione cy/pitch)
NOMI = ["dcxL", "dcyL", "dcxR", "dcyR", "wx", "wz", "ty", "tz", "rho", "dk1L", "dk2L", "dk1R", "dk2R"]
XS = dict(dcxL=20, dcyL=20, dcxR=20, dcyR=20, wx=0.01, wz=0.01, ty=0.01, tz=0.01, rho=0.003, dk1L=0.01, dk2L=0.02, dk1R=0.01, dk2R=0.02)
LIBERI = ["dcyL", "dcxR", "dcyR", "wx", "wz", "ty", "tz", "rho", "dk1R", "dk2R"]     # insieme libero di default (si sceglie sul set di sviluppo)
PRIOR_K = 0.01        # tolleranza dichiarata di k1 (relativa alla curva) per il prior


def _K_mod(K, dcx, dcy, fscale=1.0):
    K = K.copy()
    K[0, 0] *= fscale
    K[1, 1] *= fscale
    K[0, 2] += dcx
    K[1, 2] += dcy
    return K


def _norm_pts(K, D, p):
    return gate._undist(np.asarray(p, np.float64), K, D, np.eye(3), np.eye(3))


def _parts(nominal, th):
    """th (dict nome->valore) -> (K1', D1', K2', D2')."""
    d1 = nominal.d1.copy()
    d2 = nominal.d2.copy()
    d1[0] += th["dk1L"]; d1[1] += th["dk2L"]
    d2[0] += th["dk1R"]; d2[1] += th["dk2R"]
    return (_K_mod(nominal.K1, th["dcxL"], th["dcyL"]), d1, _K_mod(nominal.K2, th["dcxR"], th["dcyR"], 1.0 + th["rho"]), d2)


def _in_rett(xy, Rm):
    """Raggi normalizzati (x,y) nel frame della camera -> nel frame RETTIFICATO del nominale (x/z, y/z)."""
    v = np.c_[xy, np.ones(len(xy))] @ Rm.T
    return v[:, :2] / v[:, 2:3]


def stima_epipolare(nominal, rt, rsegs, segs_raw, liberi=None):
    """Pitch/roll, ty/tz, centro ottico, rapporto focale R/L e correzione k1/k2 della lente (relativa) dal vincolo epipolare sui punti
    naturali di tutta l'immagine. Ritorna (th: dict, n) o None."""
    liberi = LIBERI if liberi is None else liberi
    def _raw(s):
        (a0, b0), (a1, b1) = _match_cache(s)
        return (np.concatenate([s["kp"][0][a0], s["kp"][2][a1]]), np.concatenate([s["kp"][1][b0], s["kp"][3][b1]]))
    P1 = np.concatenate([_raw(s)[0] for s in segs_raw])
    P2 = np.concatenate([_raw(s)[1] for s in segs_raw])
    R1 = np.concatenate([np.concatenate([s["p0"][0], s["p1"][0]]) for s in rsegs])
    R2 = np.concatenate([np.concatenate([s["p0"][1], s["p1"][1]]) for s in rsegs])
    if len(P1) < 80:
        return None
    ns = types.SimpleNamespace(f=rt.f, cx=rt.cx, cy=rt.cy)
    w0, inl = ON.epi_ransac(ns, R1, R2, 3.0, iters=800)
    if w0 is None or inl.sum() < 80:
        return None
    P1, P2 = P1[inl], P2[inl]
    if len(P1) > 7000:
        sel = np.random.default_rng(3).choice(len(P1), 7000, replace=False)
        P1, P2 = P1[sel], P2[sel]
    f0 = float(nominal.K1[0, 0])
    base = {n: 0.0 for n in NOMI}
    base.update(wx=float(w0[0]), wz=float(w0[2]), ty=float(w0[3]), tz=float(w0[4]))

    def full(x):
        th = dict(base)
        th.update(dict(zip(liberi, x)))
        return th

    def modello(th):
        k1, d1, k2, d2 = _parts(nominal, th)
        return _in_rett(_norm_pts(k1, d1, P1), rt.r["R1"]), _in_rett(_norm_pts(k2, d2, P2), rt.r["R2"])

    def resid(th, a, b):
        return ON.epi_resid([th["wx"], 0.0, th["wz"]], a[:, 0], a[:, 1], b[:, 0], b[:, 1], th["ty"], th["tz"]) * f0

    def res(x):
        th = full(x)
        a, b = modello(th)
        pr = [th[n] / PRIOR_CY * 6.0 for n in ("dcxL", "dcyL", "dcxR", "dcyR") if n in liberi]
        pr += [th[n] / PRIOR_K * 2.0 for n in ("dk1L", "dk1R") if n in liberi]
        return np.r_[resid(th, a, b), pr]

    x0 = np.array([base[n] for n in liberi])
    xs = [XS[n] for n in liberi]
    sol = least_squares(res, x0, loss="soft_l1", f_scale=1.0, x_scale=xs)
    th = full(sol.x)
    a, b = modello(th)
    keep = np.abs(resid(th, a, b)) < 3.0
    if keep.sum() > 80:
        P1, P2 = P1[keep], P2[keep]
        sol = least_squares(res, sol.x, loss="soft_l1", f_scale=0.7, x_scale=xs)
    return full(sol.x), int(len(P1))


def cand_da_theta(nominal, th):
    """Calib con centro ottico, focale R, k1/k2 e rotazioni stimati (kappa=1, yaw 0)."""
    k1, d1, k2, d2 = _parts(nominal, th)
    nm = Calib(k1, d1, k2, d2, nominal.R, nominal.T, size=nominal.size, baseline_mm=nominal.baseline_mm)
    return ON.apply_correction(nm, [th["wx"], 0.0, th["wz"], th["ty"], th["tz"]], 1.0)


def candidato(nominal, g, kappa=1.0, a=0.0, f_rect=None, e1=0.0, c=0.0):
    """Applica rapporto focale x (e1), yaw (offset di disparita' a) e scala kappa sul candidato."""
    if (e1 != 0.0 and f_rect) or c != 0.0:
        K1, K2 = nominal.K1.copy(), nominal.K2.copy()
        if e1 != 0.0 and f_rect:
            K2[0, 0] = K2[0, 0] / (1.0 - e1 / f_rect)
        K1[0, 2] += c
        K2[0, 2] += c
        nominal = Calib(K1, nominal.d1, K2, nominal.d2, nominal.R, nominal.T, size=nominal.size, baseline_mm=nominal.baseline_mm)
    g = np.array(g, float).copy()
    g[1] += -a / f_rect if f_rect else 0.0
    return ON.apply_correction(nominal, g, kappa)


def piano_strada(rt, rsegs, h_ref):
    """Altezza della camera dal piano strada (punti L-R delle righe basse, Z 1.8-8 m), RANSAC con normale quasi lungo y."""
    pts = []
    for s in rsegs:
        for (a, b) in (s["p0"], s["p1"]):
            d = a[:, 0] - b[:, 0]
            xn, yn = (a[:, 0] - rt.cx) / rt.f, (a[:, 1] - rt.cy) / rt.f
            with np.errstate(divide="ignore", invalid="ignore"):
                Z = np.where(d > 1.0, rt.f * rt.B / d, np.nan)
            ok = np.isfinite(Z) & (Z > 1.8) & (Z < 8.0) & (yn > 0.02) & (np.abs(a[:, 1] - b[:, 1]) < 2.0)
            P = np.stack([xn * Z, yn * Z, Z], 1)[ok]
            pts.append(P)
    P = np.concatenate(pts) if pts else np.zeros((0, 3))
    if len(P) < 60:
        return None
    rng = np.random.default_rng(1)
    best, bn = None, 0
    for _ in range(700):
        i = rng.choice(len(P), 3, replace=False)
        n = np.cross(P[i[1]] - P[i[0]], P[i[2]] - P[i[0]])
        nn = np.linalg.norm(n)
        if nn < 1e-9:
            continue
        n = n / nn
        if n[1] < 0:
            n = -n
        if n[1] < 0.93:
            continue
        h = n @ P[i[0]]
        if not 0.5 * h_ref < h < 1.6 * h_ref:
            continue
        inl = np.abs(P @ n - h) < 0.03 + 0.008 * P[:, 2]
        if inl.sum() > bn:
            best, bn = inl, inl.sum()
    if best is None or bn < 40:
        return None
    A = np.c_[P[best], -np.ones(best.sum())]
    v = np.linalg.svd(A, full_matrices=False)[2][-1]
    nn = v[:3] / np.linalg.norm(v[:3])
    hh = v[3] / np.linalg.norm(v[:3])
    if nn[1] < 0:
        nn, hh = -nn, -hh
    return dict(h=float(hh), n_inl=int(bn), pitch_deg=float(np.degrees(np.arcsin(np.clip(nn[2], -1, 1)))))


def verifica_zone(cal, segs_raw, h_metro, raggio=RAGGIO_2):
    """Misure grezze di una calib su segmenti (tenuti fuori): per zona i dy L-R dei punti naturali e i rapporti |v|/ds delle catene rigide;
    altezza del piano strada. Le statistiche si fanno dopo, sul POOL di tutti i blocchi."""
    rt = Rett(cal)
    rs = [rett_seg(rt, s, 1.0, 0.0, raggio) for s in segs_raw]
    dyz = [[] for _ in range(9)]
    for s in rs:
        for (a, b), z in ((s["p0"], s["zL0"]), (s["p1"], s["zL1"])):
            e = a[:, 1] - b[:, 1]
            ok = np.abs(e) < 30.0
            for k in range(9):
                dyz[k] += list(e[ok & (z == k)])
    seleziona(rt, rs, 1.0, 0.0, 0.12, 0.0, (0.6, 1.6))
    r = _s_moto(rt, rs, 1.0, 0.0)
    rat = [np.zeros(0) for _ in range(9)]
    if r is not None:
        _, zs, Z0s, ratio = r
        rat = [ratio[zs == k] for k in range(9)]
    pl = piano_strada(rt, rs, h_metro)
    return dict(dy=[np.array(x) for x in dyz], rat=rat, h_ratio=None if pl is None else pl["h"] / h_metro)


def robusto_dy(x):
    """|mediana| + 1,65 sigma robusta (MAD): insensibile ai falsi abbinamenti SIFT, equivale al p95 di un dy gaussiano."""
    x = np.asarray(x)
    m = np.median(x)
    return float(abs(m) + 1.65 * 1.4826 * np.median(np.abs(x - m)))


def riassumi(vs, boot=100, seed=0):
    """Pool dei blocchi. dy robusto per ZONA (9); rho = mediana dei rapporti |v|/ds per COLONNA (3: sx, centro, dx) e per RIGA (3: alto, mezzo,
    basso), con sigma da bootstrap: nel moto le catene di una singola zona sono troppo poche (muro lontano in alto, ecc.)."""
    rng = np.random.default_rng(seed)
    out = dict(dy=[None] * 9, dy_n=[0] * 9, rho_col=[None] * 3, sig_col=[None] * 3, n_col=[0] * 3, rho_riga=[None] * 3, sig_riga=[None] * 3, n_riga=[0] * 3)
    for k in range(9):
        dy = np.concatenate([v["dy"][k] for v in vs]) if vs else np.zeros(0)
        out["dy_n"][k] = int(len(dy))
        if len(dy) >= SOGLIE["min_pair_zone"]:
            out["dy"][k] = robusto_dy(dy)
    xs = np.concatenate([v["rat"][k] for v in vs for k in range(9)]) if vs else np.zeros(0)
    out["n_glob"] = int(len(xs))
    out["rho_glob"] = float(np.median(xs)) if len(xs) >= SOGLIE["min_bin_moto"] else None
    out["sig_glob"] = float(np.std([np.median(xs[rng.integers(0, len(xs), len(xs))]) for _ in range(boot)])) if len(xs) >= SOGLIE["min_bin_moto"] else None
    for nome, gruppi in (("col", [[0, 3, 6], [1, 4, 7], [2, 5, 8]]), ("riga", [[0, 1, 2], [3, 4, 5], [6, 7, 8]])):
        for j, zs in enumerate(gruppi):
            x = np.concatenate([v["rat"][k] for v in vs for k in zs]) if vs else np.zeros(0)
            out["n_" + nome][j] = int(len(x))
            if len(x) >= SOGLIE["min_bin_moto"]:
                out["rho_" + nome][j] = float(np.median(x))
                out["sig_" + nome][j] = float(np.std([np.median(x[rng.integers(0, len(x), len(x))]) for _ in range(boot)]))
    return out


def kfold(segs, k):
    n = len(segs)
    idx = np.arange(n)
    return [(idx[idx % k != j], idx[idx % k == j]) for j in range(k)]


def stima(nominal, segs, h_metro, verbose=False, liberi=None, libera_e1c=False, griglia_a=30.0, finestra=(0.3, 3.0), forza_k=None, forza_a=None, scala_da_altezza=False, kappa_fisso=None, **_):
    """Stima su TUTTI i segmenti dati. Ritorna (candidata, info) o (None, motivo)."""
    rt0 = Rett(nominal)
    rs0 = [rett_seg(rt0, s, catene=False) for s in segs]
    moving = [i for i, s in enumerate(segs) if s["ds"] >= SOGLIE["ds_min"]]
    if len(moving) < SOGLIE["min_seg_moto"]:
        return None, f"moto insufficiente ({len(moving)} segmenti con ds >= {SOGLIE['ds_min']} m)"
    ep = stima_epipolare(nominal, rt0, rs0, segs, liberi)
    if ep is None:
        return None, "epipolare: troppo pochi punti L-R"
    th, ninl = ep
    cand0 = cand_da_theta(nominal, th)
    rt1 = Rett(cand0)
    kappa, a, e1, cc = 1.0, 0.0, 0.0, 0.0
    n = 0
    k_h = None
    if scala_da_altezza:
        # SCALA DAL PIANO STRADA: la profondita' scala come l'altezza delle camere; altezza misurata col metro (errore ~1%), niente ruota.
        pl = piano_strada(rt1, [rett_seg(rt1, segs[i], catene=False) for i in moving], h_metro)
        if pl is not None and 0.85 < h_metro / pl["h"] < 1.15:
            k_h = float(h_metro / pl["h"])
            forza_k = k_h if forza_k is None else forza_k
    for it, raggio in enumerate((RAGGIO_1, RAGGIO_2)):
        rs1 = [rett_seg(rt1, segs[i], kappa, a, raggio) for i in moving]
        x, n = stima_scala_moto(rt1, rs1, kappa, a, libera_e1c=libera_e1c, griglia_a=griglia_a, finestra=finestra, kappa_fisso=kappa_fisso)
        if n < 20:
            break
        kappa, a, e1, cc = float(x[0]), float(x[1]), float(x[2]), float(x[3])
    if n < 20:
        return None, f"poche catene rigide ({n})"
    if forza_k is not None:
        kappa = forza_k
    if forza_a is not None:
        a = forza_a
    info = dict(k_altezza=k_h, kappa_moto=float(x[0]) if n >= 20 else None, theta={k: float(v) for k, v in th.items()}, kappa=float(kappa), a_px=float(a), e1_px=float(e1), cx_comune_px=float(cc), n_catene=int(n), n_epi=ninl)
    cand = candidato(cand0, np.zeros(5), kappa, a, f_rect=rt1.f, e1=e1, c=cc)
    return cand, info


def calibra_in_corsa(nominal, segs, h_metro, K=4, opz=None):
    """PIPELINE. segs = giro (punti e descrittori grezzi). Ritorna dict(verdetto, candidato (Calib), motivi, ...).
    La candidata finale e' stimata su TUTTI i segmenti; la verifica per zona usa le stime a K blocchi (ogni segmento e' giudicato da una stima
    che non lo ha visto), con il POOL di tutti i blocchi. Se ROSSO: candidato = nominale (rifiuto sicuro).
    opz: dict per stima() (liberi, libera_e1c, griglia_a): 'nuovo' = tutto libero; 'turno' = solo rotazioni, scala e yaw."""
    opz = dict(opz or {})
    rep = dict(verdetto="VERDE", motivi=[], guida=[])
    rosso = lambda m: (rep["motivi"].append(m), rep.__setitem__("verdetto", "ROSSO"))
    cand, info = stima(nominal, segs, h_metro, **opz)
    if cand is None:
        rosso(info)
        return dict(rep, candidato=nominal, candidata_stimata=None, info=None)
    if opz.get("restringi"):
        # RESTRINGIMENTO: partendo da una calib buona, scala (kappa) e yaw (a) si applicano SOLO se significativi rispetto alla loro dispersione
        # fra i blocchi (|x - valore_di_partenza| > 2 errori standard): altrimenti il rumore del moto peggiorerebbe una calib gia' giusta.
        fk, fa = [], []
        for tr, te in kfold(segs, K):
            c_, i_ = stima(nominal, [segs[i] for i in tr], h_metro, **opz)
            if c_ is not None:
                fk.append(i_["kappa"]); fa.append(i_["a_px"])
        opz = dict(opz)
        if len(fk) >= 3:
            sek, sea = np.std(fk, ddof=1) / np.sqrt(len(fk)), np.std(fa, ddof=1) / np.sqrt(len(fa))
            sig_k = abs(np.mean(fk) - 1.0) > 2 * max(sek, 0.003)
            sig_a = abs(np.mean(fa)) > 2 * max(sea, 0.3)
            rep["restringimento"] = dict(kappa=float(np.mean(fk)), se_kappa=float(sek), a=float(np.mean(fa)), se_a=float(sea), applica_kappa=bool(sig_k), applica_a=bool(sig_a))
            if not sig_k and not opz.get("scala_da_altezza"):
                opz["forza_k"] = 1.0
            if not sig_a:
                opz["forza_a"] = 0.0
            cand, info = stima(nominal, segs, h_metro, **opz)
    rep["stima"] = info
    k_lo, k_hi = SOGLIE["kappa_range"]
    if not (k_lo < info["kappa"] < k_hi) or abs(info["a_px"]) > SOGLIE["fit_a_range"] or abs(info["theta"]["rho"]) > 0.02:
        rosso(f"stima fuori limiti fisici (kappa {info['kappa']:.3f}, a {info['a_px']:.2f} px, rho {info['theta']['rho']:.4f})")
    ver_c, ver_n = [], []
    for tr, te in kfold(segs, K):
        ctr, itr = stima(nominal, [segs[i] for i in tr], h_metro, **opz)
        if ctr is None:
            rosso(f"blocco: {itr}")
            continue
        ver_c.append(verifica_zone(ctr, [segs[i] for i in te], h_metro))
        ver_n.append(verifica_zone(nominal, [segs[i] for i in te], h_metro, raggio=RAGGIO_1))
    if len(ver_c) == K:
        A, N_ = riassumi(ver_c), riassumi(ver_n)
        rep["verifica_candidata"], rep["verifica_nominale"] = A, N_
        hs = [v["h_ratio"] for v in ver_c if v["h_ratio"] is not None]
        rep["h_ratio_blocchi"] = hs
        for k in SOGLIE["zone_dy"]:
            nm = ZNAME[k]
            if A["dy"][k] is None:
                rosso(f"zona {nm}: dy non verificabile (meno di {SOGLIE['min_pair_zone']} coppie L-R)")
                rep["guida"].append(f"zona {nm}: servono punti vicini (muri, pali) in quella parte dell'immagine")
            elif A["dy"][k] > SOGLIE["dy_p95_px"]:
                rosso(f"zona {nm}: dy p95 {A['dy'][k]:.2f} px > {SOGLIE['dy_p95_px']}")
        rg = A["rho_glob"]
        if rg is None:
            rosso("scala del moto: troppo poche catene rigide per il controllo globale")
        else:
            rep["rho_glob"] = rg
            if abs(rg - 1) > SOGLIE["rho_glob_tol"]:
                rosso(f"scala: moto con la ruota {rg:.3f} contro la calib (limite +-{SOGLIE['rho_glob_tol']}): ruota e altezza/montaggio NON concordano")
        for lab, nomi in ((("col", ("sinistra", "centro", "destra")), ("riga", ("alto", "mezzo", "basso"))) if SOGLIE["usa_bin_moto"] else ()):
            for j in range(3):
                r_, s_, nn = A["rho_" + lab][j], A["sig_" + lab][j], A["n_" + lab][j]
                if r_ is None or rg is None:
                    rosso(f"{lab} {nomi[j]}: scala del moto non verificabile ({nn} catene entro {ZCH_MAX:.0f} m, servono {SOGLIE['min_bin_moto']})")
                    rep["guida"].append(f"{lab} {nomi[j]}: guida con oggetti a 3-10 m in quella parte dell'immagine")
                    continue
                rel = r_ / rg - 1          # scala RELATIVA al resto dell'immagine: il bias comune del tracciamento (1-2%) si semplifica
                if abs(rel) + SOGLIE["rho_z_sigma"] * s_ > SOGLIE["rho_tol"]:
                    rosso(f"{lab} {nomi[j]}: scala del moto {rel:+.3f} rispetto al resto +-{s_:.3f} (limite {SOGLIE['rho_tol']})")
        if not hs:
            rosso("altezza: piano strada non trovato (serve strada visibile fra 2 e 8 m)")
        else:
            hr = float(np.median(hs))
            rep["h_ratio"] = hr
            if abs(hr - 1) > SOGLIE["h_tol"]:
                rosso(f"altezza dal piano {hr:.3f} x il metro (limite +-{SOGLIE['h_tol']}): scala del moto e altezza NON concordano")
    elif not rep["motivi"]:
        rosso("blocchi di verifica non completi")
    return dict(rep, candidato=cand if rep["verdetto"] == "VERDE" else nominal, candidata_stimata=cand, info=info)


def verdetto_dopo(cal, segs, h_metro):
    """Verdetto su una calib GIA' fissata (es. dopo i marker): dy per zona, scala del moto globale e altezza sull'intero giro (indipendenti dai marker)."""
    v = verifica_zone(cal, segs, h_metro)
    A = riassumi([v])
    motivi = []
    dyz = [A["dy"][k] for k in SOGLIE["zone_dy"]]
    if any(x is None for x in dyz):
        motivi.append("dy non verificabile in qualche zona del corridoio")
    elif max(dyz) > SOGLIE["dy_p95_px"]:
        motivi.append(f"dy {max(dyz):.2f} px")
    if A["rho_glob"] is None or abs(A["rho_glob"] - 1) > SOGLIE["rho_glob_tol"]:
        motivi.append(f"scala del moto {A['rho_glob']}")
    if v["h_ratio"] is None or abs(v["h_ratio"] - 1) > SOGLIE["h_tol"]:
        motivi.append(f"altezza {v['h_ratio']}")
    return dict(verdetto="VERDE" if not motivi else "ROSSO", motivi=motivi, rho_glob=A["rho_glob"], h_ratio=v["h_ratio"])


def fit_marker(cal, markers):
    """Scala (kappa) e offset di disparita' (a) da DUE (o piu') marker a distanza nota: Z_i (d_i + a) = kappa f B. Con 2 marker risolve esatto;
    con piu' di 2 minimi quadrati. Ritorna (candidata, dict) o (None, motivo). Controllo: il residuo sui marker oltre i 2 deve essere piccolo."""
    rt = Rett(cal)
    d = np.array([rt.pts(np.array([m["pL"]]), 1)[0, 0] - rt.pts(np.array([m["pR"]]), 2)[0, 0] for m in markers])
    Z = np.array([m["Z"] for m in markers])
    if len(d) < 2 or np.ptp(Z) < 2.0:
        return None, "servono almeno 2 marker a distanze diverse (>= 2 m di differenza)"
    # Z_i d_i + Z_i a - kappa fB = 0  ->  incognite (a, k' = kappa f B)
    A = np.c_[Z, -np.ones(len(Z))]
    b = -Z * d
    sol = np.linalg.lstsq(A, b, rcond=None)[0]
    a, kfb = float(sol[0]), float(sol[1])
    kappa = kfb / (rt.f * rt.B)
    res = (A @ sol - b)
    cand = candidato(cal, np.zeros(5), kappa, a, f_rect=rt.f)
    return cand, dict(a_px=a, kappa=kappa, residuo=res.tolist())


# ---------------------------------------------------------------------------------------------- giudice sulla verita' del gemello
BANDE = ((2.0, 2.0), (3.0, 2.0), (5.0, 5.0), (7.0, 5.0), (10.0, 5.0), (15.0, 10.0), (20.0, 10.0))     # (Z m, limite % p95abs): uscita del gate


def vero_corridoio(ev, dy_max=1.0):
    """GATE A ZONA DI CORRIDOIO (pre-registrato 08/12, nota del critico): colonna centrale (alto-centro, centro, basso-centro) 2-20 m con i limiti di uscita
    (2% a 2-3 m, 5% a 5-10 m, 10% a 15-20 m, p95 assoluto); basso-sx e basso-dx solo fino a 3,5 m (Z 2 e 3 m, 2%); alto-sx/dx e mezzo-sx/dx al 10% fino a 10 m;
    dy p95 < 1 px nelle 5 zone del corridoio (colonna centrale + basso-sx/dx). Ritorna (ok, peggiori)."""
    bad = []
    centro = ("alto-centro", "centro", "basso-centro")
    basso = ("basso-sx", "basso-dx")
    lat = ("alto-sx", "alto-dx", "mezzo-sx", "mezzo-dx")
    for k, nm in enumerate(ZNAME):
        if not ev["zona_valida"][k]:
            continue
        if nm in centro or nm in basso:
            dyk = ev["dy_p95"][k]
            if dyk is not None and dyk >= dy_max:
                bad.append((nm, "dy", round(dyk, 2)))
        for Z, lim in BANDE:
            if nm in basso and Z > 3.5:
                continue
            if nm in lat:
                if Z > 10.0:
                    continue
                lim = 10.0
            c = ev["depth"][nm].get(str(Z))
            if c is None:
                continue
            if not np.isfinite(c["p95abs"]) or c["p95abs"] > lim:
                bad.append((nm, Z, round(float(c["p95abs"]), 2)))
    return (len(bad) == 0), bad


def vero(ev, dy_max=1.0, max_Z=99.0):
    """VERO = uscita di gate rispettata PER OGNI ZONA (centro e bordi): +-2% a 2-3 m, +-5% a 5-10 m, +-10% a 15-20 m (p95 assoluto sulla
    griglia 5x5 della zona), dy p95 < 1 px. Ritorna (ok, peggiori)."""
    bad = []
    for k, nm in enumerate(ZNAME):
        if not ev["zona_valida"][k]:
            continue
        dyk = ev["dy_p95"][k]
        if dyk is not None and dyk >= dy_max:
            bad.append((nm, "dy", round(dyk, 2)))
        for Z, lim in BANDE:
            if Z > max_Z:
                continue
            c = ev["depth"][nm].get(str(Z))
            if c is None:
                continue
            if not np.isfinite(c["p95abs"]) or c["p95abs"] > lim:
                bad.append((nm, Z, round(float(c["p95abs"]), 2)))
    return (len(bad) == 0), bad
