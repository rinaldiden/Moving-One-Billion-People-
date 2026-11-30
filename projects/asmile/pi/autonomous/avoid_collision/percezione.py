"""percezione.py — dalla coppia stereo rettificata (mezza risoluzione) agli ostacoli in coordinate del corridoio.
Uguale sul Mac (ombra) e sul Pi. Solo numpy + cv2. Numeri da config/avoid_collision_<unita>.json.
Metodo = ombra 25/11 v2: SGBM, piano strada d = a (v - vh) con RANSAC sulle righe basse davanti alla bici, altezza sopra il
piano; blob sopra il piano fra altezza_min (0.10 m entro 4 m: cordoli) e 2 m; posizione laterale rispetto al percorso
curvo (xr*) e a quello dritto (xs*, per le sterzate di evitamento)."""
import json
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def carica_config(unita="asmile-001", path=None):
    return json.load(open(path or os.path.join(ROOT, "config", f"avoid_collision_{unita.replace('asmile-', '')}.json")))


class Percezione:
    def __init__(self, cfg, f_full, cx_full, B):
        """f_full, cx_full: focale e centro (px) della rettifica a PIENA risoluzione; B baseline (m)."""
        self.c, self.o = cfg["camera"], cfg["ostacoli"]
        s = self.c["sgbm"]
        self.sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=s["numDisparities"], blockSize=s["blockSize"],
                                          P1=s["P1"], P2=s["P2"], disp12MaxDiff=s["disp12MaxDiff"],
                                          uniquenessRatio=s["uniquenessRatio"], speckleWindowSize=s["speckleWindowSize"],
                                          speckleRange=s["speckleRange"], preFilterCap=s["preFilterCap"],
                                          mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        self.fh, self.cxh, self.B = f_full / 2.0, cx_full / 2.0, float(B)
        self.g, self.eta = None, 999

    def disparita(self, L_full, R_full):
        Lh = cv2.resize(L_full, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        Rh = cv2.resize(R_full, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)
        return self.sgbm.compute(Lh, Rh).astype(np.float32) / 16.0

    def piano(self, disp):
        c = self.c
        r0 = c["piano_riga_min_h"]
        sub = np.hstack([disp[r0:, a:b] for (a, b) in c["piano_colonne_h"]])
        vs, us = np.nonzero(sub > c["disp_min_px"] + 1)
        if len(vs) < c["piano_min_px"]:
            return None
        idx = np.random.default_rng(0).choice(len(vs), min(len(vs), 20000), replace=False)
        v = vs[idx] + float(r0); d = sub[vs[idx], us[idx]]
        rng = np.random.default_rng(1); best = None
        lo, hi = c["piano_pendenza_h"]
        for _ in range(150):
            i, j = rng.choice(len(v), 2, replace=False)
            if abs(v[i] - v[j]) < 30:
                continue
            a = (d[i] - d[j]) / (v[i] - v[j])
            if not lo < a < hi:
                continue
            vh = v[i] - d[i] / a
            n = int((np.abs(d - a * (v - vh)) < 1.0).sum())
            if best is None or n > best[0]:
                best = (n, a, vh)
        if best is None or best[0] < c["piano_frazione_min"] * len(v):
            return None
        _, a, vh = best
        inl = np.abs(d - a * (v - vh)) < 1.0
        s, k = np.linalg.lstsq(np.vstack([v[inl], np.ones(inl.sum())]).T, d[inl], rcond=None)[0]
        if s <= 0:
            return None
        h0, h1 = c["altezza_cam_plausibile_m"]
        if not h0 <= self.B / s <= h1:
            return None
        return float(s), float(-k / s), float(inl.mean())

    def misura(self, disp, cor):
        """-> (piano dict | None se cieco, lista blob ordinata per distanza dalla punta del muso)."""
        g = self.piano(disp)
        if g is not None:
            self.g, self.eta = g, 0
        else:
            self.eta += 1
        if self.g is None or self.eta > self.c["piano_tieni_campioni"]:
            return None, []
        a, vh, frac = self.g
        o = self.o
        H, W = disp.shape
        rows = np.arange(H, dtype=np.float32)[:, None]
        dg = np.maximum(a * (rows - vh), 0.1)
        valid = disp > self.c["disp_min_px"]
        Z = np.where(valid, self.fh * self.B / np.maximum(disp, 1e-3), 0)
        X = (np.arange(W, dtype=np.float32)[None, :] - self.cxh) * Z / self.fh - self.c["x_off_m"]
        hperp = self.B / a
        y = hperp * (disp - dg) / np.maximum(disp, 1e-3)
        hmin = np.where(Z <= o["vicino_m"], o["altezza_min_vicino_m"], o["altezza_min_m"])
        zc = np.clip(Z, cor.muso, o["z_max_m"])
        xp = cor.x_percorso(zc)
        lat = cor.hw + o["fascia_laterale_m"]
        m = (valid & (Z >= cor.muso) & (Z <= o["z_max_m"]) & ((np.abs(X - xp) <= lat) | (np.abs(X) <= lat))
             & (y >= hmin + 2 * hperp / np.maximum(disp, 1.0)) & (y <= o["altezza_max_m"]))
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
        out = []
        for k in range(1, n):
            x0, y0, bw, bh, area = st[k]
            mk = lab[y0:y0 + bh, x0:x0 + bw] == k
            zz = Z[y0:y0 + bh, x0:x0 + bw][mk]
            if len(zz) < 8:
                continue
            z20, z50, z80 = np.percentile(zz, [20, 50, 80])
            vic = z50 <= o["vicino_m"]
            if area * (z50 / self.fh) ** 2 < (0.005 if vic else 0.02) or bh * z50 / self.fh < (0.06 if vic else 0.20):
                continue
            if area < 0.20 * bw * bh or z80 > 1.6 * z20 + 0.7:
                continue
            xx = X[y0:y0 + bh, x0:x0 + bw][mk]; yy = y[y0:y0 + bh, x0:x0 + bw][mk]
            rr = np.nonzero(mk)[0] + y0
            base = rr >= np.percentile(rr, 85)
            xr = xx - cor.x_percorso(np.clip(zz, cor.muso, o["z_max_m"]))
            out.append(dict(z=round(float(z20), 2), z50=round(float(z50), 2), d=round(float(z20 - cor.muso), 2),
                            xr0=round(float(np.percentile(xr, 5)), 2), xr1=round(float(np.percentile(xr, 95)), 2),
                            xs0=round(float(np.percentile(xx, 5)), 2), xs1=round(float(np.percentile(xx, 95)), 2),
                            h=round(float(np.percentile(yy, 90)), 2), poggia=bool(np.median(yy[base]) <= 0.40),
                            area=int(area), box=[int(2 * x0), int(2 * y0), int(2 * (x0 + bw)), int(2 * (y0 + bh))]))
        out.sort(key=lambda b: b["d"])
        return dict(a=round(a, 4), vh=round(vh, 1), frac=round(frac, 3)), out[:o["max_blob"]]
