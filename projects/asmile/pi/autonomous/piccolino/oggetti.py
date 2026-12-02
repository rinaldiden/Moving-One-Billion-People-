#!/usr/bin/env python3
"""oggetti.py — dal piccolino (classi + DISTANZA della testa B4) agli oggetti nel corridoio, a bordo (Daniele 02/12):
"la depth deve girare a bordo nel piccolino per stimare con esattezza dove si trovano i segmenti di nostro interesse, a che
distanza, se si muovono contro o verso di noi o sono fermi, per poi azionare all'occorrenza freno e sterzo". La stereo NON
serve piu' a bordo (01-02/12 fuori controllo: oggi le camere spostate di 7 px in verticale dopo il rimontaggio).

Ingresso per ogni fotogramma: classi (288x512, id delle 61 classi), distanza (36x64, metri lungo l'asse ottico, 0,5-15 m),
il corridoio (pi/autonomous/corridoio.py: dove va la bici, curvo con sterzo e imbardata) e la velocita' della ruota.
Su ogni cella 8x8 (36x64): classe prevalente fra quelle che contano (ostacolo, veicolo, persona, bici, animale, vetro),
X = (u - cx) Z / f, altezza da terra col montaggio dell'unita' (montaggio.py); tenute solo le celle fra 0,10 e 2 m da terra
(sopra 2 m si ignora, regola di Daniele) e dentro il corridoio LARGO 1,30 m (+ una fascia ai lati per chi sta per entrarci)
fino a Z_MAX = 15 m. In curva il corridoio si piega: le cose entrano ed escono da sole.
Uscita: lista di oggetti nello STESSO formato dei blob della stereo di avoid (d, z, xr0, xr1, h, ...) piu' classe e fonte
"piccolino", cosi' la decisione di avoid (decisione.py, con le tracce: vc = quanto cala la distanza, vx laterale) gira
uguale. stato_moto(): fermo / viene contro / va via, dalla velocita' della traccia meno la nostra.
Costo: tutto su 36x64 celle, decine di microsecondi in numpy.
Uso:  ogg = Oggetti(f, cx, cy);  blobs = ogg.misura(classi, distanza, cor)
"""
import json
import math
import os
import sys

import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
AUT = os.path.abspath(os.path.join(HERE, ".."))
ROOT = os.path.abspath(os.path.join(AUT, "..", ".."))
sys.path.insert(0, AUT)
from montaggio import montaggio   # noqa: E402

W_IN, H_IN, CELLA = 512, 288, 8
CROP = (1152, 648, 152)                  # w, h, y0 sul rettificato 1280x800 (come seg_ombra e il dataset)
MEZZA_LARGHEZZA_M = 0.65                 # corridoio 1,30 m (Daniele 02/12)
FASCIA_M = 0.80                          # ai lati: chi sta per entrare (la decisione guarda vx)
Z_MAX = 15.0
H_MIN, H_MAX = 0.10, 2.0
CONTANO = ("ostacolo", "veicolo", "persona", "bici", "animale", "vetro")
QUOTA_CELLA = 0.30                       # quota minima di pixel della classe nella cella
MIN_CELLE = 2
# SPAZIO LIBERO (02/12, f5000 vicolo): B4 sbaglia la distanza dei muri lunghi verso il fondo e li fa cadere nel corridoio. Un
# pezzo di STRUTTURA (muri, edifici, alberi) piu' vicino di dove la strada nel corridoio continua libera non e' nel corridoio.
# MAI per persone, veicoli, animali, bici, ne' per catene/sbarre/cancelli (la strada sotto di loro si vede comunque).
STRUTTURE = ("muri", "edifici", "alberi")
SUOLO = ("strada", "tombino", "marciapiede", "cordolo", "strisce", "segnaletica orizzontale", "freccia a terra",
         "linee_stradali", "linea di stop a terra", "prato")
STRISCE_CORRIDOIO = 4                    # lo spazio libero si misura su 4 strisce lungo la larghezza del corridoio
QUOTA_SUOLO = 0.5
LIBERO_TOLL = (0.8, 0.5)                 # struttura scartata se Z < 0,8 * libero - 0,5 m
# PIEDE A TERRA (02/12, f5036: persona coi piedi a ~7 m, B4 la dava a 3-4 m): chi tocca la strada ha la distanza dal punto in
# cui la tocca, col piano del montaggio calibrato (preciso su strada piana). B4 resta per chi non mostra il piede: piu' vicino
# del fondo immagine (~3 m) o sospeso (catene, sbarre: la strada continua sotto, il piede darebbe una distanza troppo lunga).
SOSPESI = ("catena", "sbarra")
RIGHE_SOTTO = 3                          # righe sotto il punto piu' basso che devono essere strada


class Oggetti:
    def __init__(self, f, cx, cy, unita="asmile-001", macro_path=None, montaggio_path=None):
        macro = json.load(open(macro_path or os.path.join(ROOT, "training", "segmentation", "modello_pi", "macro_avoid.json")))
        self.nomi = list(macro["macro"])
        self.lut = np.full(256, 255, np.uint8)
        for k, nm in enumerate(self.nomi):
            for c in macro["mappa"][nm]:
                self.lut[c] = k
        self.contano = [self.nomi.index(n) for n in CONTANO]
        cl = json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]
        self.is_strut = np.zeros(256, bool); self.is_suolo = np.zeros(256, bool); self.is_sosp = np.zeros(256, bool)
        for c in cl:
            if c["it"] in SOSPESI:
                self.is_sosp[c["id"]] = True
            if c["it"] in STRUTTURE:
                self.is_strut[c["id"]] = True
            if c["it"] in SUOLO:
                self.is_suolo[c["id"]] = True
        self.h_cam, self.pitch_deg, self.montaggio = montaggio(unita, montaggio_path)
        cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
        hc, wc = H_IN // CELLA, W_IN // CELLA
        self.u = x0 + (np.arange(wc) + 0.5) * CELLA / sc                 # colonna del centro cella nel rettificato
        self.v = y0 + (np.arange(hc) + 0.5) * CELLA / sc
        self.f, self.cx, self.cy = f, cx, cy
        # angolo sotto l'orizzontale di ogni riga (pitch + = camere verso il basso)
        self.ang = np.arctan2(self.v - cy, f) + math.radians(self.pitch_deg)
        self.hc, self.wc = hc, wc
        # distanza sul piano strada di ogni riga dell'ingresso 288 (per lo spazio libero)
        vr = y0 + (np.arange(H_IN) + 0.5) / sc
        ar = np.arctan2(vr - cy, f) + math.radians(self.pitch_deg)
        self.z_riga = np.where(ar > 1e-3, self.h_cam / np.tan(np.maximum(ar, 1e-3)), np.inf)
        self.x0, self.sc = x0, sc
        self.scarti = []

    def spazio_libero(self, classi, cor):
        """per STRISCE_CORRIDOIO strisce lungo la larghezza del corridoio: fin dove (m) la strada resta libera, dal fondo
        dell'immagine in su. Fondo immagine non strada = libero al fondo (~3 m): non scarta niente."""
        suolo = self.is_suolo[classi]
        lib = np.full(STRISCE_CORRIDOIO, np.nan); fuori = np.zeros(STRISCE_CORRIDOIO, int)
        for r in range(H_IN - 1, -1, -1):
            z = self.z_riga[r]
            if not np.isfinite(z) or z > Z_MAX:
                break
            xp = float(cor.x_percorso(np.array([z]))[0])
            bordi = np.linspace(xp - MEZZA_LARGHEZZA_M, xp + MEZZA_LARGHEZZA_M, STRISCE_CORRIDOIO + 1)
            cols = ((self.cx + self.f * bordi / z) - self.x0) * self.sc
            for k in range(STRISCE_CORRIDOIO):
                if not np.isnan(lib[k]):
                    continue
                a, b = int(max(0, cols[k])), int(min(W_IN, cols[k + 1]))
                if b <= a:
                    continue
                if suolo[r, a:b].mean() >= QUOTA_SUOLO:
                    fuori[k] = 0
                else:
                    fuori[k] += 1
                    if fuori[k] >= 2:
                        lib[k] = z
            if not np.isnan(lib).any():
                break
        lib[np.isnan(lib)] = Z_MAX
        return lib

    def celle(self, classi):
        """classe prevalente (fra quelle che contano) di ogni cella 36x64, 255 = niente."""
        mac = self.lut[classi]
        best, quota = np.full((self.hc, self.wc), 255, np.uint8), np.zeros((self.hc, self.wc), np.float32)
        for k in self.contano:
            q = cv2.resize((mac == k).astype(np.float32), (self.wc, self.hc), interpolation=cv2.INTER_AREA)
            m = (q >= QUOTA_CELLA) & (q > quota)
            best[m] = k; quota[m] = q[m]
        return best

    def basi(self, classi):
        """per ogni colonna 8 px (64): distanza sul piano strada del piede del primo oggetto che tocca la strada dal basso
        (nan = niente piede: oggetto che arriva al fondo immagine o nessuna strada sotto), e la riga del piede."""
        mac = self.lut[classi]; suolo = self.is_suolo[classi]
        ogg = np.isin(mac, self.contano) & ~self.is_sosp[classi]
        z_col = np.full(W_IN, np.nan, np.float32)
        # riga del primo pixel non-strada dal basso, colonna per colonna
        non = ~suolo
        dal_basso = np.where(non[::-1].any(0), H_IN - 1 - np.argmax(non[::-1], 0), -1)
        for c in np.nonzero(dal_basso >= 0)[0]:
            r = dal_basso[c]
            if r >= H_IN - 1 - RIGHE_SOTTO or not ogg[r, c]:
                continue                                  # tocca il fondo (piede fuori) o non e' un oggetto che conta
            if suolo[r + 1:r + 1 + RIGHE_SOTTO, c].all():
                z_col[c] = self.z_riga[r]
        zc = z_col.reshape(self.wc, CELLA)
        with np.errstate(all="ignore"):
            return np.where(np.isfinite(zc).any(1), np.nanmin(np.where(np.isfinite(zc), zc, np.inf), 1), np.nan)

    def misura(self, classi, distanza, cor):
        """-> lista di blob (dict) ordinata per distanza dalla punta del muso."""
        Zb4 = np.asarray(distanza, np.float32)
        cel = self.celle(classi)
        # distanza di ogni cella: piede a terra della sua colonna se c'e' (e l'oggetto non e' sospeso), altrimenti B4
        base = self.basi(classi)
        sosp = cv2.resize(self.is_sosp[classi].astype(np.float32), (self.wc, self.hc), interpolation=cv2.INTER_AREA) >= 0.3
        # il piede vale per le celle dell'oggetto SOPRA il piede (stessa colonna), non per cose piu' in alto e lontane: si tiene
        # se B4 non lo smentisce di grosso verso il lontano (B4 > 2x piede = cosa diversa dietro, es. edificio in fondo)
        usa_piede = np.isfinite(base)[None, :] & (cel != 255) & ~sosp & (Zb4 < 2.0 * np.nan_to_num(base, nan=1e9)[None, :] + 1.0)
        Z = np.where(usa_piede, np.nan_to_num(base, nan=0.0)[None, :], Zb4).astype(np.float32)
        X = (self.u[None, :] - self.cx) * Z / self.f
        h = self.h_cam - Z * np.tan(self.ang)[:, None]                     # altezza da terra della cella
        zc = np.clip(Z, cor.muso, Z_MAX)
        xp = cor.x_percorso(zc)
        dx = np.abs(X - xp)
        ok = (cel != 255) & (Z >= cor.muso) & (Z <= Z_MAX) & (h >= H_MIN) & (h <= H_MAX)
        # strutture "dentro" smentite dallo spazio libero (solo dove la distanza e' di B4: col piede e' gia' coerente)
        self.scarti = []
        strut = cv2.resize(self.is_strut[classi].astype(np.float32), (self.wc, self.hc), interpolation=cv2.INTER_AREA) >= 0.5
        cand = ok & (dx <= MEZZA_LARGHEZZA_M) & strut & ~usa_piede
        if cand.any():
            lib = self.spazio_libero(classi, cor)
            k_ = np.clip(((X - xp + MEZZA_LARGHEZZA_M) / (2 * MEZZA_LARGHEZZA_M) * STRISCE_CORRIDOIO).astype(int), 0, STRISCE_CORRIDOIO - 1)
            smentita = cand & (Z < LIBERO_TOLL[0] * lib[k_] - LIBERO_TOLL[1])
            if smentita.any():
                self.scarti.append(dict(motivo="struttura piu' vicina dello spazio libero", celle=int(smentita.sum()),
                                        z_min=round(float(Z[smentita].min()), 2), libero=[round(float(x), 1) for x in lib]))
                ok = ok & ~smentita
        # DENTRO il corridoio e nelle FASCE ai lati separati: i due muri di un vicolo uniti dal fondo non sono "un oggetto nel
        # corridoio" (prova 02/12 f4950: falsa emergenza). Le due fasce sono divise dal corridoio, quindi non si uniscono.
        zone = (("dentro", ok & (dx <= MEZZA_LARGHEZZA_M)),
                ("lato", ok & (dx > MEZZA_LARGHEZZA_M) & (dx <= MEZZA_LARGHEZZA_M + FASCIA_M)))
        out = []
        for zona, mz in zone:
            for k in self.contano:
                m = (mz & (cel == k)).astype(np.uint8)
                if m.sum() < MIN_CELLE:
                    continue
                n, lab = cv2.connectedComponents(m, connectivity=8)
                for j in range(1, n):
                    mk = lab == j
                    if mk.sum() < MIN_CELLE:
                        continue
                    # UNA fonte per oggetto (02/12: piede e B4 mescolati facevano saltare la distanza di ~1 m/s fra fotogrammi
                    # e le tracce davano velocita' assurde): piede se almeno meta' delle celle lo hanno, altrimenti B4
                    pk = usa_piede[mk]; sel = pk if pk.mean() >= 0.5 else ~pk
                    zz, xx, hh = Z[mk][sel], X[mk][sel], h[mk]
                    z20, z50 = np.percentile(zz, [20, 50])
                    xr = xx - cor.x_percorso(np.clip(zz, cor.muso, Z_MAX))
                    out.append(dict(z=round(float(z20), 2), z50=round(float(z50), 2), d=round(float(z20 - cor.muso), 2),
                                    xr0=round(float(np.percentile(xr, 5)), 2), xr1=round(float(np.percentile(xr, 95)), 2),
                                    xs0=round(float(np.percentile(xx, 5)), 2), xs1=round(float(np.percentile(xx, 95)), 2),
                                    h=round(float(hh.max()), 2), celle=int(mk.sum()), classe=self.nomi[k], zona=zona,
                                    piede=round(float(usa_piede[mk].mean()), 2), z_b4=round(float(np.percentile(Zb4[mk], 20)), 2),
                                    # muri/edifici/alberi = SFONDO come la policy li aspetta (mondo.py: lo sfondo non fa angolo
                                    # cieco; nei vicoli i muri ai lati facevano rallentare sempre, 02/12)
                                    fonte="sfondo" if strut[mk].mean() >= 0.5 else "piccolino"))
        out.sort(key=lambda b: b["d"])
        return out


MOBILI = ("persona", "veicolo", "bici", "animale")


class Moto:
    """02/12: il moto degli oggetti. FERMI (muri, edifici, pali, vetrine, cancelli...): si avvicinano alla nostra velocita'
    (ruota) -> vc = v, niente stima rumorosa (tracce di 5 campioni che saltavano fra i pezzi dei muri: vc fino a +-5 m/s).
    MOBILI (persona, veicolo, bici, animale): traccia per classe con filtro alfa-beta su distanza e posizione laterale;
    finche' la traccia e' giovane vc = v (come se fosse ferma: la decisione usa comunque max(v, vc))."""

    def __init__(self, alfa=0.35, beta=0.06, eta_min=3, perdi_s=0.8):
        self.a, self.b, self.eta_min, self.perdi = alfa, beta, eta_min, perdi_s
        self.tr, self.nid = [], 0

    def aggiorna(self, t, v, blobs):
        liberi = set(range(len(self.tr)))
        for bb in blobs:
            if bb["classe"] not in MOBILI:
                bb["vc_fissa"], bb["vx_fissa"] = float(v), 0.0
                continue
            xc = 0.5 * (bb["xs0"] + bb["xs1"])
            best, bd = None, 1e9
            for i in liberi:
                tr = self.tr[i]
                if tr["classe"] != bb["classe"]:
                    continue
                dt = t - tr["t"]
                zp, xp = tr["z"] - tr["vc"] * dt, tr["x"] + tr["vx"] * dt
                dd = abs(bb["z"] - zp) / (0.8 + 0.15 * bb["z"]) + abs(xc - xp) / 0.8
                if dd < 1.5 and dd < bd:
                    best, bd = i, dd
            if best is None:
                self.tr.append(dict(id=self.nid, classe=bb["classe"], t=t, z=bb["z"], x=xc, vc=float(v), vx=0.0, eta=1))
                self.nid += 1; tr = self.tr[-1]
            else:
                liberi.discard(best); tr = self.tr[best]
                dt = max(t - tr["t"], 1e-3)
                zp, xp = tr["z"] - tr["vc"] * dt, tr["x"] + tr["vx"] * dt
                rz, rx = bb["z"] - zp, xc - xp
                tr["z"], tr["x"] = zp + self.a * rz, xp + self.a * rx
                tr["vc"] -= self.b * rz / dt; tr["vx"] += self.b * rx / dt
                tr["t"] = t; tr["eta"] += 1
            bb["traccia_moto"] = tr["id"]
            ok = tr["eta"] >= self.eta_min
            bb["vc_fissa"] = float(tr["vc"]) if ok else float(v)
            bb["vx_fissa"] = float(tr["vx"]) if ok else 0.0
        self.tr = [tr for tr in self.tr if t - tr["t"] <= self.perdi]
        return blobs


def stato_moto(b, v, soglia=0.5):
    """b con vc (decisione.Tracce: m/s con cui CALA la distanza, contiene la nostra v). Velocita' propria lungo il percorso
    = v - vc: ~0 fermo, < 0 viene contro di noi, > 0 va nella nostra direzione."""
    if b.get("vc") is None:
        return None
    vp = v - b["vc"]
    return "fermo" if abs(vp) < soglia else ("contro" if vp < 0 else "via")
