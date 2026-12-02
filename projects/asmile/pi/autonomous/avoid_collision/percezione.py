"""percezione.py — dalla coppia stereo rettificata (mezza risoluzione) agli ostacoli in coordinate del corridoio.
Uguale sul Mac (ombra) e sul Pi. Solo numpy + cv2. Numeri da config/avoid_collision_<unita>.json.
Metodo = ombra 25/11 v2: SGBM, piano strada d = a (v - vh) con RANSAC sulle righe basse davanti alla bici, altezza sopra il
piano; blob sopra il piano fra altezza_min (0.10 m entro 4 m: cordoli) e 2 m; posizione laterale rispetto al percorso
curvo (xr*) e a quello dritto (xs*, per le sterzate di evitamento)."""
import json
import math
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def carica_config(unita="asmile-001", path=None):
    return json.load(open(path or os.path.join(ROOT, "config", f"avoid_collision_{unita.replace('asmile-', '')}.json")))


class Percezione:
    def __init__(self, cfg, f_full, cx_full, B, fattore=None, cy_full=None):
        """f_full, cx_full: focale e centro (px) della rettifica a PIENA risoluzione; B baseline (m)."""
        self.c, self.o = dict(cfg["camera"]), cfg["ostacoli"]
        # 30/11: scala di lavoro. I numeri in pixel della config sono per MEZZA risoluzione (0.5); sul Pi 0.25 (320x200):
        # SGBM 4-8 volte piu' leggero (a 0.5 costava 0,47 s/campione sul Pi e il carico pieno l'ha fatto cadere).
        self.fatt = float(fattore if fattore is not None else self.c.get("fattore", 0.5))
        k = self.fatt / 0.5
        c = self.c
        c["piano_riga_min_h"] = int(round(c["piano_riga_min_h"] * k))
        c["piano_colonne_h"] = [[int(round(a * k)), int(round(b * k))] for a, b in c["piano_colonne_h"]]
        c["piano_colonne_inclinato_h"] = [[int(round(a * k)), int(round(b * k))] for a, b in c.get("piano_colonne_inclinato_h", [])]
        c["piano_min_px"] = int(round(c["piano_min_px"] * k * k))
        c["piano_pendenza_h"] = [x for x in c["piano_pendenza_h"]]       # disparita'/riga: invariata con la scala
        c["disp_min_px"] = c["disp_min_px"] * k
        c["riga_min_ostacolo_h"] = int(round(c.get("riga_min_ostacolo_h", 0) * k))
        self.k = k
        s = dict(self.c["sgbm"])
        s["numDisparities"] = max(16, int(round(s["numDisparities"] * k / 16.0)) * 16)
        s["blockSize"] = max(5, int(round(s["blockSize"] * k)) | 1)
        s["P1"], s["P2"] = int(8 * s["blockSize"] ** 2), int(24 * s["blockSize"] ** 2)
        self.sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=s["numDisparities"], blockSize=s["blockSize"],
                                          P1=s["P1"], P2=s["P2"], disp12MaxDiff=s["disp12MaxDiff"],
                                          uniquenessRatio=s["uniquenessRatio"], speckleWindowSize=s["speckleWindowSize"],
                                          speckleRange=s["speckleRange"], preFilterCap=s["preFilterCap"],
                                          mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
        self.fh, self.cxh, self.B = f_full * self.fatt, cx_full * self.fatt, float(B)
        self.g, self.eta = None, 999
        # piano FISSO dalla geometria (regola ferrea: mai 'cieco' per piano non trovato): d(v) = a (v - vh)
        self.g_fisso = None
        if cy_full is not None and "altezza_m" in self.c:
            # 02/12: altezza e pitch dal file di montaggio dell'unita' se c'e' (il pitch_deg 7,4 della config era sbagliato)
            h_, pd_ = self.c["altezza_m"], self.c.get("pitch_deg", 0.0)
            try:
                from montaggio import montaggio
                h_, pd_, self.montaggio = montaggio(cfg.get("unita", "asmile-001"))
            except ImportError:
                pass
            p_ = math.radians(pd_); cyh = cy_full * self.fatt
            a_ = self.B * math.cos(p_) / h_
            self.g_fisso = (a_, cyh - self.fh * math.tan(p_), 0.0)
        self.piano_usato = None
        self.valida = None        # maschera (mezza ris.) dei pixel con dati veri: tessitura + dentro la rettifica

    def disparita(self, L_full, R_full):
        Lh = cv2.resize(L_full, None, fx=self.fatt, fy=self.fatt, interpolation=cv2.INTER_AREA)
        Rh = cv2.resize(R_full, None, fx=self.fatt, fy=self.fatt, interpolation=cv2.INTER_AREA)
        return self.disparita_ridotta(Lh, Rh)

    def disparita_ridotta(self, Lh, Rh):
        """come disparita() ma con le immagini rettificate GIA' alla scala di lavoro (fatt): camere dirette 30/11."""
        d = self.sgbm.compute(Lh, Rh).astype(np.float32) / 16.0
        c = self.c
        tess = cv2.blur(np.abs(cv2.Sobel(Lh, cv2.CV_32F, 1, 0, ksize=3)), (7, 7)) >= c.get("tessitura_min", 0.0)
        b = int(round(c.get("bordo_rettifica_px", 0) * self.k))
        if b:
            dentro = cv2.erode(((Lh > 0) & (Rh > 0)).astype(np.uint8), np.ones((2 * b + 1, 2 * b + 1), np.uint8)) > 0
            tess &= dentro
        self.valida = tess
        return d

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

    def piano_righe(self, disp, dg):
        """strada riga per riga: mediana delle disparita' entro +-banda dal piano unico nelle colonne davanti alla bici,
        lisciata su 15 righe; dove mancano punti resta il piano unico."""
        c = self.c
        r0, b = c["piano_riga_min_h"], c["piano_banda_px"]
        sub = np.hstack([disp[:, x0:x1] for (x0, x1) in c["piano_colonne_h"]])
        pred = dg[:, 0]
        ok = np.abs(sub - pred[:, None]) <= b
        cnt = ok.sum(1)
        with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
            __import__("warnings").simplefilter("ignore")
            med = np.where(cnt >= max(8, int(30 * self.k)), np.nanmedian(np.where(ok, sub, np.nan), axis=1) if ok.any() else pred, pred)
        med = np.where(np.isfinite(med), med, pred)
        med[:r0] = pred[:r0]
        k = np.ones(15) / 15.0
        corr = np.convolve(np.pad(med - pred, 7, mode="edge"), k, mode="valid")
        return np.maximum(pred + corr, 0.1)[:, None]

    def piano_incl(self, disp):
        """piano strada con inclinazione laterale: d = a*v + b*u + c. -> (a, b, c, frazione inlier) o None."""
        c = self.c
        r0 = c["piano_riga_min_h"]
        vs, us = [], []
        for (x0, x1) in c["piano_colonne_inclinato_h"]:
            sub = disp[r0:, x0:x1]
            v_, u_ = np.nonzero(sub > c["disp_min_px"] + 1)
            vs.append(v_ + r0); us.append(u_ + x0)
        v = np.concatenate(vs).astype(np.float32); u = np.concatenate(us).astype(np.float32)
        if len(v) < c["piano_min_px"]:
            return None
        rng = np.random.default_rng(0)
        idx = rng.choice(len(v), min(len(v), 20000), replace=False); v, u = v[idx], u[idx]
        d = disp[v.astype(int), u.astype(int)]
        A = np.stack([v, u, np.ones_like(v)], 1)
        lo, hi = c["piano_pendenza_h"]; bmax = c["piano_pendenza_laterale_max"]
        best = None
        for _ in range(200):
            j = rng.choice(len(v), 3, replace=False)
            try:
                p = np.linalg.solve(A[j], d[j])
            except np.linalg.LinAlgError:
                continue
            if not (lo < p[0] < hi and abs(p[1]) <= bmax):
                continue
            n = int((np.abs(A @ p - d) < 1.0).sum())
            if best is None or n > best[0]:
                best = (n, p)
        if best is None or best[0] < c["piano_frazione_min"] * len(v):
            return None
        inl = np.abs(A @ best[1] - d) < 1.0
        p = np.linalg.lstsq(A[inl], d[inl], rcond=None)[0]
        if not (lo < p[0] < hi and abs(p[1]) <= bmax):
            return None
        uc = self.cxh
        h0, h1 = c["altezza_cam_plausibile_m"]
        if not h0 <= self.B / p[0] <= h1:
            return None
        return float(p[0]), float(p[1]), float(p[2]), float(inl.mean())

    def misura(self, disp, cor):
        """-> (piano dict | None se cieco, lista blob ordinata per distanza dalla punta del muso)."""
        g = self.piano(disp)
        if g is not None:
            self.g, self.eta, self.piano_usato = g, 0, "stimato"
        else:
            self.eta += 1
        if self.g is None or self.eta > self.c["piano_tieni_campioni"]:
            if self.g_fisso is None:
                return None, []
            self.g, self.piano_usato = self.g_fisso, "fisso"          # muro davanti, piano non visibile: geometria della bici
        elif self.eta > 0:
            self.piano_usato = "tenuto"
        a, vh, frac = self.g
        o = self.o
        H, W = disp.shape
        rows = np.arange(H, dtype=np.float32)[:, None]
        dg = np.maximum(a * (rows - vh), 0.1)
        if self.c.get("piano_inclinato"):
            pi_ = self.piano_incl(disp)
            if pi_ is not None:
                self.gi = pi_
            if getattr(self, "gi", None) is not None and self.eta <= self.c["piano_tieni_campioni"]:
                ai, bi, ci, _ = self.gi
                cols = np.arange(W, dtype=np.float32)[None, :]
                dg = np.maximum(ai * rows + bi * cols + ci, 0.1)
                a = ai                                   # scala dell'altezza dalla pendenza verticale del piano inclinato
        if self.c.get("piano_per_riga"):
            c0 = min(int(self.cxh), dg.shape[1] - 1)    # dg e' (H,1) col piano unico, (H,W) con quello inclinato
            dg = dg + (self.piano_righe(disp, dg[:, [c0]]) - dg[:, [c0]])
        valid = disp > self.c["disp_min_px"]
        if self.valida is not None and self.valida.shape == disp.shape:
            valid &= self.valida
        Z = np.where(valid, self.fh * self.B / np.maximum(disp, 1e-3), 0)
        X = (np.arange(W, dtype=np.float32)[None, :] - self.cxh) * Z / self.fh - self.c["x_off_m"]
        hperp = self.B / a
        y = hperp * (disp - dg) / np.maximum(disp, 1e-3)
        hmin = np.where(Z <= o["vicino_m"], o["altezza_min_vicino_m"], o["altezza_min_m"])
        zc = np.clip(Z, cor.muso, o["z_max_m"])
        xp = cor.x_percorso(zc)
        lat = cor.hw + o["fascia_laterale_m"]
        m = (valid & (Z >= max(cor.muso, o["z_min_m"])) & (Z <= o["z_max_m"]) & ((np.abs(X - xp) <= lat) | (np.abs(X) <= lat))
             & (y >= hmin + 2 * hperp / np.maximum(disp, 1.0)) & (y <= o["altezza_max_m"]))
        m0 = m
        m = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
        m0 = m0 & (m > 0)              # le misure solo sui pixel VERI (la chiusura riempie i buchi con pixel senza Z)
        out = []
        for k in range(1, n):
            x0, y0, bw, bh, area = st[k]
            mk = (lab[y0:y0 + bh, x0:x0 + bw] == k) & m0[y0:y0 + bh, x0:x0 + bw]
            zz = Z[y0:y0 + bh, x0:x0 + bw][mk]
            if len(zz) < max(4, int(8 * self.k * self.k)):
                continue
            area = int(mk.sum())
            z20, z50, z80 = np.percentile(zz, [20, 50, 80])
            vic = z50 <= o["vicino_m"]
            if area * (z50 / self.fh) ** 2 < (0.005 if vic else 0.02) or bh * z50 / self.fh < (0.06 if vic else 0.20):
                continue
            if area < 0.20 * bw * bh or z80 > 1.6 * z20 + 0.7:
                continue
            xx = X[y0:y0 + bh, x0:x0 + bw][mk]; yy = y[y0:y0 + bh, x0:x0 + bw][mk]
            rr = np.nonzero(mk)[0] + y0
            base = rr >= np.percentile(rr, 85)
            # 30/11 (fantasmi E1/E2/E4 del giro frenate): un blob tutto nella parte alta dell'immagine e' sopra i 2 m da terra
            # per qualunque distanza utile -> non e' un ostacolo (bordi della rettifica, cielo, insegne)
            if y0 + bh < self.c.get("riga_min_ostacolo_h", 0):
                continue
            xr = xx - cor.x_percorso(np.clip(zz, cor.muso, o["z_max_m"]))
            out.append(dict(z=round(float(z20), 2), z50=round(float(z50), 2), d=round(float(z20 - cor.muso), 2),
                            xr0=round(float(np.percentile(xr, 5)), 2), xr1=round(float(np.percentile(xr, 95)), 2),
                            xs0=round(float(np.percentile(xx, 5)), 2), xs1=round(float(np.percentile(xx, 95)), 2),
                            h=round(float(np.percentile(yy, 90)), 2), poggia=bool(np.median(yy[base]) <= 0.40),
                            area=int(area), box=[int(x0 / self.fatt), int(y0 / self.fatt), int((x0 + bw) / self.fatt), int((y0 + bh) / self.fatt)]))
        out.sort(key=lambda b: b["d"])
        return dict(a=round(a, 4), vh=round(vh, 1), frac=round(frac, 3)), out[:o["max_blob"]]


    # ------------------------------------------------------------------------------------------ segmentazione (30/11)
    def misura_seg(self, disp, cor, cose, cose_cls, cose_conf, sfondo, sfondo_nomi, stop, cfg_seg):
        """Ostacoli dalla SEGMENTAZIONE del maestro (o dell'allievo a bordo), stesse coordinate dei blob stereo.
        cose: etichette di istanza (H,W) mezza ris. (0 = niente, k = istanza k-1 in cose_cls/cose_conf);
        sfondo: classi di sfondo (H,W) mezza ris. (indici in sfondo_nomi); stop: linee di stop [{cx, cy, ...}] mezza ris.
        -> lista di blob con 'classe' e 'fonte' ('cose' | 'sfondo' | 'stop'). Usa il piano strada dell'ultima misura()."""
        if self.g is None:
            return []
        a, vh, _ = self.g
        S = cfg_seg
        o = self.o
        H, W = disp.shape
        valid = disp > self.c["disp_min_px"]
        if self.valida is not None and self.valida.shape == disp.shape:
            valid &= self.valida
        Z = np.where(valid, self.fh * self.B / np.maximum(disp, 1e-3), 0)
        X = (np.arange(W, dtype=np.float32)[None, :] - self.cxh) * Z / self.fh - self.c["x_off_m"]
        hperp = self.B / a
        out = []

        def z_da_riga(v):                                       # distanza dal piano strada alla riga v (punto a terra)
            dg = a * (v - vh)
            return self.fh * self.B / dg if dg > 0.5 else None

        def x_da(u, z):
            return (u - self.cxh) * z / self.fh - self.c["x_off_m"]

        # --- cose: ogni istanza e' un ostacolo (tranne le marcature a terra)
        for k, (cl, cf) in enumerate(zip(cose_cls, cose_conf), start=1):
            if cl in S["cose_non_ostacolo"] or cf < S["conf_min"]:
                continue
            mk = cose == k
            if not mk.any():
                continue
            vs, us = np.nonzero(mk)
            vbase = float(np.percentile(vs, 97))                 # dove tocca terra
            if S.get("cose_riga_min") and vbase < self.c.get("riga_min_ostacolo_h", 0):
                continue                                         # 30/11: come i blob stereo, tutto nel quarto alto = sopra i 2 m
            mv = mk & valid
            if mv.sum() >= S["min_px_disparita"]:
                zz = Z[mv]; xx = X[mv]
                z = float(np.percentile(zz, 20))
                dg = a * (np.nonzero(mv)[0] - vh)
                yy = hperp * (disp[mv] - np.maximum(dg, 0.1)) / np.maximum(disp[mv], 1e-3)
                if np.percentile(yy, 5) > o["altezza_max_m"]:
                    continue                                     # tutto sopra 2 m (lampioni, insegne, arco alto)
                pm = S.get("piatta_max_m")
                if pm is not None and cl not in S.get("cose_buche", []) and np.percentile(yy, 95) < pm:
                    continue                                     # 30/11: a filo del piano (griglie/tombini): ci si passa sopra; le buche restano
                metodo = "stereo"
            else:                                                # vetrate, catene, pali sottili: distanza dal punto a terra
                z = z_da_riga(vbase)
                if z is None:
                    continue
                xx = np.array([x_da(float(np.percentile(us, 5)), z), x_da(float(np.percentile(us, 95)), z)])
                metodo = "a_terra"
            if not (cor.muso < z <= o["z_max_m"]):
                continue
            xp = float(cor.x_percorso(np.array([z]))[0])
            out.append(dict(z=round(z, 2), d=round(z - cor.muso, 2), xr0=round(float(np.percentile(xx, 5)) - xp, 2),
                            xr1=round(float(np.percentile(xx, 95)) - xp, 2), xs0=round(float(np.percentile(xx, 5)), 2),
                            xs1=round(float(np.percentile(xx, 95)), 2), classe=cl, conf=cf, fonte="cose", metodo=metodo,
                            box=[int(2 * us.min()), int(2 * vs.min()), int(2 * us.max()), int(2 * vs.max())]))

        # --- sfondo: raggio sul piano strada dentro la sagoma, primo metro non guidabile
        guid = {i for i, n in enumerate(sfondo_nomi) if n in S["sfondo_guidabile"]}
        ign = {i for i, n in enumerate(sfondo_nomi) if n in S["sfondo_ignora"]}
        n_c = S["campioni_sagoma"]
        for zz in np.arange(max(cor.muso, o["z_min_m"]), o["z_max_m"], S["passo_raggio_m"]):
            v = vh + self.fh * self.B / (zz * a)
            if not (0 <= v < H):
                continue
            xp = float(cor.x_percorso(np.array([zz]))[0])
            bad = []
            for x in np.linspace(xp - cor.hw, xp + cor.hw, n_c):
                u = self.cxh + self.fh * (x + self.c["x_off_m"]) / zz
                if not (0 <= u < W):
                    continue
                lb = int(sfondo[int(v), int(u)])
                if lb not in guid and lb not in ign and lb < len(sfondo_nomi):
                    # 30/11 (giro di apprendimento sulle frenate inutili): sfondo A FILO della strada (lastre lisce di
                    # Tirano prese per marciapiede) non e' un bordo. Se la stereo li' misura e l'altezza sul piano e'
                    # sotto filo_strada_m, il punto non conta; dove la stereo non misura si tiene (prudenza).
                    fm = S.get("filo_strada_m")
                    if fm is not None and valid[int(v), int(u)]:
                        dd = disp[int(v), int(u)]
                        if hperp * (dd - max(a * (v - vh), 0.1)) / max(dd, 1e-3) < fm:
                            continue
                    bad.append((x, lb))
            if len(bad) >= S["sfondo_conferma_px"]:
                from collections import Counter
                lb = Counter(b[1] for b in bad).most_common(1)[0][0]
                xs = [b[0] for b in bad]
                out.append(dict(z=round(float(zz), 2), d=round(float(zz) - cor.muso, 2), xr0=round(min(xs) - xp, 2),
                                xr1=round(max(xs) - xp, 2), xs0=round(min(xs), 2), xs1=round(max(xs), 2),
                                classe=sfondo_nomi[lb], fonte="sfondo", metodo="raggio_piano"))
                break

        # --- linea di stop dipinta: ci si ferma alla linea (se e' sul nostro corridoio)
        for sl in stop or []:
            z = z_da_riga(float(sl["cy"]))
            if z is None or not (cor.muso < z <= o["z_max_m"]):
                continue
            x = x_da(float(sl["cx"]), z); xp = float(cor.x_percorso(np.array([z]))[0])
            if abs(x - xp) <= cor.hw + 0.5:
                out.append(dict(z=round(z, 2), d=round(z - cor.muso, 2), xr0=round(x - xp - 0.3, 2), xr1=round(x - xp + 0.3, 2),
                                xs0=round(x - 0.3, 2), xs1=round(x + 0.3, 2), classe="stop line", fonte="stop", metodo="a_terra"))
        out.sort(key=lambda b: b["d"])
        return out


    def percorso_da_sfondo(self, sfondo, sfondo_nomi, cor, cfg_pv, cfg_seg):
        """Dove continua la strada (30/11): per Z da z_da a z_a il centro del tratto GUIDABILE (sfondo) che contiene il
        percorso previsto; fit x = x0 + h Z + (k/2) Z^2 -> dict per Corridoio.update(vis=...) o None se non si vede."""
        if self.g is None:
            return None
        a, vh, _ = self.g
        H, W = sfondo.shape
        guid = np.array([n in cfg_seg["sfondo_guidabile"] for n in sfondo_nomi] + [False] * 256)
        P = cfg_pv
        Zs, Xc = [], []
        for z in np.arange(P["z_da_m"], P["z_a_m"] + 1e-6, P["passo_m"]):
            v = vh + self.fh * self.B / (z * a)
            if not (0 <= v < H):
                continue
            xs = np.arange(-P["x_max_m"], P["x_max_m"] + 1e-6, P["passo_x_m"])
            us = (self.cxh + self.fh * (xs + self.c["x_off_m"]) / z).astype(int)
            ok = (us >= 0) & (us < W)
            g = np.zeros(len(xs), bool)
            g[ok] = guid[sfondo[int(v), us[ok]]]
            x0 = float(cor.x_percorso(np.array([z]))[0])
            i0 = int(np.argmin(np.abs(xs - x0)))
            if not g[i0]:                                  # il percorso previsto e' fuori dal guidabile: il tratto piu' vicino
                idx = np.nonzero(g)[0]
                if not len(idx):
                    continue
                i0 = int(idx[np.argmin(np.abs(idx - i0))])
            i, j = i0, i0
            while i > 0 and g[i - 1]:
                i -= 1
            while j < len(g) - 1 and g[j + 1]:
                j += 1
            if xs[j] - xs[i] < P["larghezza_min_m"]:
                continue
            Zs.append(z); Xc.append(0.5 * (xs[i] + xs[j]))
        if len(Zs) < P["punti_min"]:
            return None
        c2, c1, c0 = np.polyfit(np.array(Zs), np.array(Xc), 2)
        # solo direzione e curvatura della strada: la bici resta dov'e' (niente offset verso il centro della strada)
        return dict(k=float(2 * c2), heading_rad=float(np.arctan(c1)), offset_m=None, peso=P["peso"])
