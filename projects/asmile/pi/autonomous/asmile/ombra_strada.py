"""ombra_strada — v1.2.11 (D040/D053, Daniele 19/12 sera: «l'ombra che sceglie l'angolo guardando la strada davanti ... al prossimo
deploy deve esserci»). OMBRA dello sterzo che sceglie l'ANGOLO DI MANUBRIO solo da cio' che la camera vede davanti.

SOLO OMBRA: non importa ne' usa il canale dello sterzo, non tocca il freno, non legge imbardata, giroscopio ne' encoder del manubrio.
Ingressi: le classi della segmentazione di bordo (288x512, gia' calcolate da Asmile), l'istante del loro fotogramma e la velocita'
della ruota (serve solo per quanto guardare avanti). Uscita: un dict per il registro (riga "ombra_strada" in asmile_*.jsonl).

COME (tutto su ~16 righe dell'immagine, numpy, ~0,2 ms sul Mac):
  1) per righe dell'ingresso che sul piano strada (montaggio dell'unita': altezza, beccheggio) stanno fra Z_MIN e Z_MAX metri,
     dal basso in su: il tratto di SUPERFICIE GUIDABILE (strada; se sotto la bici c'e' marciapiede/porfido anche quello) che
     contiene la colonna attesa (la bici, poi il centro del tratto della riga sotto) -> bordo sinistro e destro in metri;
     un bordo che tocca il lato dell'immagine non e' un bordo (non visto). Ostacoli nel corridoio = non strada: il tratto si
     restringe da solo (corridoio libero).
  2) percorso voluto = "resto alla stessa distanza dai bordi che ho adesso": dalla riga piu' vicina con il bordo visto si prende
     la distanza bici-bordo, e alle altre righe x = bordo -/+ quella distanza (media dei due bordi se visti tutti e due).
  3) dritto della camera (imbardata di montaggio) imparato dalla visione stessa: media lenta (TAU_DRITTO_S) della pendenza del
     percorso visto in marcia (le strade in media sono dritte); niente giroscopio.
  4) parabola x = a + b z + c z^2 sui punti, punto a LD = clamp(v * T_AVANTI, LD_MIN, z piu' lontana vista) metri e
     inseguimento puro: k = 2 x(LD) / LD^2 -> angolo di manubrio = atan(k * passo) / rapporto (stessa cinematica di
     asmile/sterzo.py e del corridoio), tetto +-GRADI_MAX, + = DESTRA. Guardando 1,5 s avanti la curva entra PRIMA che Daniele
     la cominci.
  5) liscio leggero fra fotogrammi della segmentazione (3 Hz a bordo); confidenza 0..1 dalle righe viste e dalla bonta' del fit.
"""
import math
import time

import numpy as np

VERSIONE = "0.1.0"

W_IN, H_IN = 512, 288
CROP = (1152, 648, 152)            # come asmile/ingresso.py
Z_MIN, Z_MAX = 3.0, 14.0           # m sul piano strada
N_RIGHE = 16
T_AVANTI = 1.5                      # s: quanto avanti guarda (alla velocita' della ruota)
LD_MIN, LD_MAX = 4.0, 12.0
GRADI_MAX = 40.0                    # come l'ombra larga
V_MIN = 1.0                         # m/s: sotto, l'angolo si registra ma il dritto non impara
TAU_DRITTO_S = 40.0
LISCIO = 0.5                        # peso del nuovo valore (fotogrammi a 3 Hz)
SOGLIA_VERSO = 1.0                  # gradi
SALTO_COL = 40                      # px: il tratto della riga sopra deve stare entro questo dalla colonna attesa
LARGHEZZA_MIN_M = 0.6
# CURVA VISTA (spazio libero per direzione): a terra la direzione theta dalla camera e' una COLONNA dell'immagine; quanto la
# superficie guidabile resta libera salendo in quella colonna = strada libera in quella direzione. Se davanti la strada finisce
# presto (curva, angolo, muro in fondo) si va verso la direzione piu' libera.
FS_Z_MAX = 20.0                     # m: piu' in la' non si guarda
FS_PASSO_COL = 4                    # una colonna ogni 4 px dell'ingresso (128 direzioni)
FS_MEZZA_LARGH_M = 0.65             # la direzione deve essere libera per il corridoio di 1,30 m
FS_APERTO_M = 8.0                   # davanti libero almeno cosi' = strada che continua: vale il percorso dai bordi
FS_MIN_M = 3.5                      # direzione piu' libera sotto cosi' = strada chiusa davanti (nessun angolo)
FS_PENALITA_M_PER_GRADO = 0.08      # a parita' di spazio, la direzione piu' vicina al dritto
# GUADAGNI tarati SOLO sui giri del 16/12 16:37 e 16:42 (pendenza manubrio/ombra in marcia; training/virtuale/rigioca_ombra_strada.py),
# provati sul 19/12 14:46 e 18:05 (notte) mai usati per tararli. Sul dritto il manubrio di Daniele e' rumore che la strada non
# spiega (correlazione ~0): l'ombra dai bordi resta piccola; nella curva vista l'angolo geometrico e' circa il doppio del suo.
GUADAGNO_CURVA = 0.5
GUADAGNO_BORDI = 0.3

# id delle 61 classi (training/segmentation/modello_pi/classi_pi.json)
STRADA = (43, 44, 32, 33, 40, 52, 54)              # strada, strisce, segnaletica, linea stop, freccia, tombino, linee
MARCIAPIEDE = (45,)                                 # marciapiede (porfido dei portici, piazze)
# chi si muove (persone, bici, veicoli, animali, passeggini): per la FORMA della strada la strada continua sotto di loro
# (frenare per loro e' delle regole, non di quest'ombra); se no un'auto davanti farebbe "curvare" l'ombra
MOBILI = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 21, 35, 36, 56, 57, 58)


class OmbraStrada:
    def __init__(self, f, cx, cy, h_cam, pitch_deg, rapporto=0.55, passo=1.15, yaw0_deg=0.0):
        self.f, self.cx, self.cy = float(f), float(cx), float(cy)
        self.rapporto, self.passo_m = float(rapporto), float(passo)
        cw, ch, y0 = CROP
        self.x0 = (1280 - cw) // 2
        self.sc = W_IN / cw
        vr = y0 + (np.arange(H_IN) + 0.5) / self.sc
        ar = np.arctan2(vr - self.cy, self.f) + math.radians(pitch_deg)
        z_riga = np.where(ar > 1e-3, h_cam / np.tan(np.maximum(ar, 1e-3)), np.inf)
        self.fs_r0 = int(np.flatnonzero(z_riga <= FS_Z_MAX)[0])                 # riga piu' alta guardata
        self.fs_z = z_riga[self.fs_r0:][::-1].copy()                            # dal basso in su
        self.fs_cols = np.arange(FS_PASSO_COL // 2, W_IN, FS_PASSO_COL)
        self.fs_theta = np.arctan((self.x0 + (self.fs_cols + 0.5) / self.sc - self.cx) / self.f)   # direzione di ogni colonna
        righe = []
        for zt in np.geomspace(Z_MIN, Z_MAX, N_RIGHE):
            r = int(np.argmin(np.abs(z_riga - zt)))
            if np.isfinite(z_riga[r]) and Z_MIN * 0.9 <= z_riga[r] <= Z_MAX * 1.1 and r not in righe:
                righe.append(r)
        self.righe = np.array(sorted(righe, reverse=True), int)      # dal basso (vicino) in su (lontano)
        self.z = z_riga[self.righe]
        self.col_u = self.x0 + (np.arange(W_IN) + 0.5) / self.sc      # colonna -> u nel rettificato
        self.lut_strada = np.zeros(256, bool); self.lut_strada[list(STRADA)] = True
        self.lut_largo = self.lut_strada.copy(); self.lut_largo[list(MARCIAPIEDE)] = True
        self.lut_fs = {id(self.lut_strada): self.lut_strada.copy(), id(self.lut_largo): self.lut_largo.copy()}
        for v in self.lut_fs.values():
            v[list(MOBILI)] = True
        self.dritto = math.radians(yaw0_deg)      # pendenza x/z del "dritto" della camera (imparata)
        self.t_ult = None; self.t_cls = None; self.g = None; self.ult = None
        self.n = 0; self.errori = 0

    # ------------------------------------------------------------------ geometria
    def _x(self, col, z):
        return (self.col_u[col] - self.cx) * z / self.f

    def _col_bici(self, z):
        return int(np.clip(round((self.cx - self.x0) * self.sc - 0.5), 0, W_IN - 1))

    def bordi(self, classi):
        """-> lista (z, xL|None, xR|None) dal vicino al lontano, superficie usata."""
        fasce = classi[self.righe]                                        # N_RIGHE x 512
        cb = self._col_bici(self.z[0])
        vic = fasce[:2, max(0, cb - 30):cb + 30]
        lut = self.lut_strada if self.lut_strada[vic].mean() >= 0.5 else self.lut_largo
        sup = "strada" if lut is self.lut_strada else "strada+marciapiede"
        ok = lut[fasce]
        out = []; c_att = cb
        for i in range(len(self.righe)):
            m = ok[i]
            if not m.any():
                break
            d = np.diff(np.concatenate([[0], m.astype(np.int8), [0]]))
            a = np.flatnonzero(d == 1); b = np.flatnonzero(d == -1) - 1         # tratti [a, b]
            dentro = np.flatnonzero((a <= c_att) & (b >= c_att))
            if dentro.size:
                j = int(dentro[0])
            else:
                dist = np.minimum(np.abs(a - c_att), np.abs(b - c_att))
                j = int(np.argmin(dist))
                if dist[j] > SALTO_COL:
                    break
            la, lb = int(a[j]), int(b[j])
            z = float(self.z[i])
            xl = None if la <= 0 else self._x(la, z)
            xr = None if lb >= W_IN - 1 else self._x(lb, z)
            if xl is not None and xr is not None and xr - xl < LARGHEZZA_MIN_M:
                break
            out.append((z, xl, xr))
            c_att = (la + lb) // 2
        return out, sup

    def libero(self, classi, lut):
        """per direzione (colonna): metri di superficie guidabile libera dal basso (2 righe non guidabili di fila = fine)."""
        ok = lut[classi[self.fs_r0:, self.fs_cols]][::-1]                        # righe dal basso in su x direzioni
        stop = ~ok[:-1] & ~ok[1:]
        primo = np.where(stop.any(0), stop.argmax(0), len(self.fs_z) - 1)
        L = np.where(ok[0] | ok[1], self.fs_z[primo], self.fs_z[0])
        return np.minimum(L, FS_Z_MAX)

    def curva_vista(self, L, v):
        """-> (k, theta, L_davanti, L_scelta) dalla direzione piu' libera, o None se la strada davanti e' aperta/chiusa."""
        th = self.fs_theta - self.dritto
        # corridoio: la direzione vale il minimo delle direzioni a +-0,65 m alla sua distanza
        w = np.arctan(FS_MEZZA_LARGH_M / np.maximum(L, 1.0))
        Lm = np.where(np.abs(th[:, None] - th[None, :]) <= w[:, None], L[None, :], np.inf).min(1)
        L0 = float(np.interp(0.0, th, Lm))
        if L0 >= FS_APERTO_M:
            return None, L0
        score = Lm - FS_PENALITA_M_PER_GRADO * np.degrees(np.abs(th))
        i = int(np.argmax(score))
        if Lm[i] < FS_MIN_M or Lm[i] <= L0 + 0.5:
            return None, L0
        ld = float(np.clip(max(v, 0.0) * T_AVANTI, LD_MIN, LD_MAX))
        d = min(ld, float(Lm[i]))
        return (2.0 * math.sin(float(th[i])) / d, float(th[i]), float(Lm[i])), L0

    # ------------------------------------------------------------------ un passo
    def passo(self, classi, t_cls_s, v):
        """classi 288x512 (id), t_cls_s = istante del fotogramma delle classi, v = velocita' ruota (m/s).
        Calcola solo quando le classi sono nuove; mai un'eccezione verso chi chiama (errore nel dict)."""
        if classi is None or t_cls_s is None:
            return None
        if self.t_cls is not None and t_cls_s == self.t_cls:
            return self.ult
        t0 = time.perf_counter()
        try:
            out = self._passo(classi, float(t_cls_s), float(v or 0.0))
        except Exception as e:                       # l'ombra non puo' fermare Asmile
            self.errori += 1
            out = dict(gradi=None, verso=None, confidenza=0.0, da="errore", errore=repr(e)[:200])
        self.t_cls = t_cls_s
        out["ms"] = round((time.perf_counter() - t0) * 1000, 3)
        out["t_cls_ms"] = int(round(float(t_cls_s) * 1000))
        self.n += 1
        self.ult = out
        return out

    def _passo(self, classi, t, v):
        pts, sup = self.bordi(classi)
        lut = self.lut_strada if sup == "strada" else self.lut_largo
        cv, L0 = self.curva_vista(self.libero(classi, self.lut_fs[id(lut)]), v)
        dt = 0.0 if self.t_ult is None else min(max(t - self.t_ult, 0.0), 2.0)
        self.t_ult = t
        zs, xs, lati = [], [], set()
        dL = dR = None
        pts = [(z, None if xl is None else xl - self.dritto * z, None if xr is None else xr - self.dritto * z)
               for z, xl, xr in pts]                   # nel riferimento della bici (tolto il dritto della camera)
        for z, xl, xr in pts:                          # distanza bici-bordo dalla riga piu' vicina con quel bordo
            if dL is None and xl is not None and z <= 7.0:
                dL = -xl
            if dR is None and xr is not None and z <= 7.0:
                dR = xr
        for z, xl, xr in pts:
            c = []
            if xl is not None and dL is not None:
                c.append(xl + dL); lati.add("sx")
            if xr is not None and dR is not None:
                c.append(xr - dR); lati.add("dx")
            if c:
                zs.append(z); xs.append(sum(c) / len(c))
        base = dict(superficie=sup, righe=len(pts), punti=len(zs), z_vista=round(pts[-1][0], 1) if pts else None,
                    dritto_gradi=round(math.degrees(self.dritto), 2))
        base["libero_davanti_m"] = round(L0, 1)
        if cv is not None:                              # la strada davanti finisce presto: curva vista
            k, th, Ls = cv
            g = GUADAGNO_CURVA * max(-GRADI_MAX, min(GRADI_MAX, math.degrees(math.atan(k * self.passo_m)) / self.rapporto))
            self.g = g if self.g is None else self.g + LISCIO * (g - self.g)
            gg = self.g
            return dict(base, gradi=round(gg, 2), verso=(None if abs(gg) < SOGLIA_VERSO else ("dx" if gg > 0 else "sx")),
                        confidenza=round(min(1.0, (Ls - L0) / 6.0) * 0.8, 2), da="curva_vista", k=round(k, 4),
                        direzione_gradi=round(math.degrees(th), 1), libero_scelto_m=round(Ls, 1))
        if len(zs) < 4 or zs[-1] - zs[0] < 3.0:
            self.g = None
            return dict(base, gradi=None, verso=None, confidenza=0.0, da="strada non vista")
        Z = np.array(zs); X = np.array(xs)
        A = np.stack([np.ones_like(Z), Z, Z * Z], 1)
        wgt = 1.0 / Z
        coef, *_ = np.linalg.lstsq(A * wgt[:, None], X * wgt, rcond=None)
        res = float(np.sqrt(np.mean((A @ coef - X) ** 2)))
        if v >= V_MIN and dt > 0:                       # il dritto della camera dalla pendenza media vista in marcia
            b_vista = float(coef[1]) + self.dritto
            al = 1.0 - math.exp(-dt / TAU_DRITTO_S)
            self.dritto += al * (max(-0.12, min(0.12, b_vista)) - self.dritto)
        ld = float(np.clip(max(v, 0.0) * T_AVANTI, LD_MIN, LD_MAX)); ld = min(ld, float(Z[-1]))
        xld = float(coef[0] + coef[1] * ld + coef[2] * ld * ld)
        k = 2.0 * xld / (ld * ld)
        g = math.degrees(math.atan(k * self.passo_m)) / self.rapporto
        g = GUADAGNO_BORDI * max(-GRADI_MAX, min(GRADI_MAX, g))
        self.g = g if self.g is None else self.g + LISCIO * (g - self.g)
        conf = min(1.0, len(zs) / 10.0) * (1.0 if len(lati) == 2 else 0.7) * math.exp(-res / 0.4)
        da = "due_bordi" if len(lati) == 2 else ("bordo_" + next(iter(lati)) if lati else "nessuno")
        gg = self.g
        return dict(base, gradi=round(gg, 2), verso=(None if abs(gg) < SOGLIA_VERSO else ("dx" if gg > 0 else "sx")),
                    confidenza=round(conf, 2), da=da, ld_m=round(ld, 1), k=round(k, 4), curva_k=round(2 * float(coef[2]), 4),
                    residuo_m=round(res, 2))


def da_visione(f, cx, cy, unita="asmile-001", montaggio_path=None, par=None):
    """costruttore per asmile/__main__.py: montaggio dell'unita' e cinematica del corridoio (par = cor.par)."""
    from montaggio import montaggio
    h, pitch, _ = montaggio(unita, montaggio_path)
    par = par or {}
    return OmbraStrada(f, cx, cy, h, pitch, rapporto=par.get("rapporto_ruota_colonna", 0.55), passo=1.15)


def passo_sicuro(ombra, classi, t_cls_s, v):
    """per il ciclo di Asmile: qualunque errore dell'ombra = None (e contato), mai un'eccezione."""
    try:
        return None if ombra is None else ombra.passo(classi, t_cls_s, v)
    except Exception:
        try:
            ombra.errori += 1
        except Exception:
            pass
        return None
