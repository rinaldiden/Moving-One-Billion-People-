#!/usr/bin/env python3
"""percorso_vero.py — UNICA funzione del PERCORSO VERO di #001 (dove e' andata davvero la bici, col senno di poi):
ruota + giroscopio integrati IN AVANTI da t0, in ordine di strada, fino a una distanza o a un tempo massimo,
e FINISCE QUANDO LA BICI SI FERMA (ferma almeno 0,5 s, velocita' ruota < 0,1 m/s).

Perche' (Daniele 21/12/2026 22:13, 11:34 a 596 s: «qui sembra che il muro ci sono andato dritto»): il percorso vero
continuava DOPO la fermata (15 m o 30 s in video_confronto.py, 8 s nel maestro). Daniele si e' fermato a ~0,8 m dal muro e
ha girato da fermo: il percorso disegnava una curva che porta via dal muro -> 20 decisioni "curva" del maestro sbagliate.
La svolta fatta da fermo non e' la strada che la bici stava facendo: il percorso vero si ferma dove si ferma la bici.
test_percorso_vero.py la prova sul caso vero; test_fonte_percorso.py fallisce se uno script nuovo sotto training/
integra ruota + giroscopio per conto suo invece di passare da qui (come test_fonte_velocita.py per la velocita').

Uso:  from velocita_ruota import velocita_ruota
      from percorso_vero import percorso_vero, imbardata_dps
      v = velocita_ruota(t_ms, cum)                                   # m/s, UNICA fonte della velocita'
      yaw = imbardata_dps(gz_dps, v, t_s)                             # gradi/s, + = destra, bias sull'INTERO giro (bias_giro)
      P = percorso_vero(t_s, v, yaw, t0_s, smax=15.0, tmax=30.0)     # P.z avanti, P.x + destra (m), P.fine = perche' finisce
Chi tiene la propria imbardata (es. dallo sterzo, traiettoria_vera.py) usa fine_percorso() per sapere dove tagliare.
Bias del giroscopio: bias_giro(t, v, gz) sull'intero giro (fermate lunghe e stabili) o bias_giro_file(file sensori), MAI la mediana
da fermo su una finestra corta (prende le svolte fatte da fermo). Etichette: x_su_z(P, zg) e xz_dopo(P, h_s).
"""
import json, math, os
import numpy as np

V_FERMO_MS = 0.1      # sotto questa velocita' ruota la bici e' ferma (Daniele 21/12)
T_FERMO_S = 0.5       # ferma per almeno questo tempo = fermata: il percorso finisce all'inizio della fermata
S_AVVIO_M = 0.2       # se a t0 e' gia' ferma, il percorso parte quando parte la bici (la fermata conta dopo 0,2 m)
BUCO_S = 0.5          # un buco nei sensori piu' lungo di cosi' chiude il percorso (non si inventa la strada)

_CORR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "config", "corridoio_001.json")
try:
    _PAR = json.load(open(_CORR))["parametri"]
except (OSError, ValueError, KeyError):
    _PAR = {}
GZ_SEGNO = int(_PAR.get("gz_segno", -1))                       # #001: gz negativo = imbardata a destra
BIAS_CONFIG = float(_PAR.get("bias_gz_iniziale_dps", 1.75))     # se nel giro non c'e' nessuna fermata lunga e stabile
GZ_MAX_BIAS = float(_PAR.get("gz_max_bias_dps", 10.0))


class Percorso:
    """percorso vero in ordine di strada: z (avanti), x (+ destra), psi (rad, + destra), s (m percorsi), t (s); tutti dal punto
    di t0 (0, 0). fine: 'fermata' | 'distanza' | 'tempo' | 'buco' | 'dati'. t_fine: istante in cui finisce."""
    __slots__ = ("z", "x", "psi", "s", "t", "fine", "t_fine")

    def __init__(self, z, x, psi, s, t, fine):
        self.z, self.x, self.psi, self.s, self.t, self.fine = z, x, psi, s, t, fine
        self.t_fine = float(t[-1]) if len(t) else None

    @property
    def fermata(self):
        return self.fine == "fermata"

    def avanti(self):
        """(z, x) solo dei punti dove la bici avanza (niente punti doppi da fermo): per disegnare e per np.interp in ordine di strada."""
        keep = np.concatenate([[True], np.diff(self.s) > 1e-6])
        return self.z[keep], self.x[keep]

    def __repr__(self):
        return f"Percorso({len(self.z)} punti, s={self.s[-1]:.2f} m, x={self.x[-1]:+.2f} m, giro={math.degrees(self.psi[-1]):+.1f} gradi, fine={self.fine})"


def bias_giro(t, v, gz_dps, v_fermo=0.02, durata_s=2.0, taglio_s=0.5, mad_max=1.0, gz_max=GZ_MAX_BIAS):
    """bias del giroscopio (gradi/s) sull'INTERO giro: mediana di gz nelle fermate LUNGHE e STABILI (ruota < 0,02 m/s per almeno
    durata_s + 2*taglio_s; tolti taglio_s all'inizio e alla fine; tenuta solo se dentro la fermata gz non si muove: deviazione
    mediana <= mad_max e |mediana| <= gz_max). Le svolte fatte da fermo (gz che cambia o resta alto) sono escluse.
    Perche' (21/12, 596 s): la mediana "da fermo" su una finestra corta prende le svolte da fermo: 6,1 sui 30 s del caso, -5,6
    nella finestra del maestro, contro 1,94 sul giro. Ritorna (bias, n_fermate); senza fermate buone il valore di config (1,75)."""
    t = np.asarray(t, float); gz = np.asarray(gz_dps, float); vv = np.nan_to_num(np.asarray(v, float), nan=1.0)
    f = (vv < v_fermo).astype(np.int8); d = np.diff(np.concatenate([[0], f, [0]]))
    tenuti = []
    for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
        if t[b - 1] - t[a] < durata_s + 2 * taglio_s:
            continue
        m = (t[a:b] >= t[a] + taglio_s) & (t[a:b] <= t[b - 1] - taglio_s); g = gz[a:b][m]
        g = g[np.isfinite(g)]
        if len(g) < 10:
            continue
        md = float(np.median(g))
        if np.median(np.abs(g - md)) <= mad_max and abs(md) <= gz_max:
            tenuti.append(g)
    if not tenuti:
        return BIAS_CONFIG, 0
    return float(np.median(np.concatenate(tenuti))), len(tenuti)


_CACHE_FILE = {}


def bias_giro_file(path):
    """bias_giro() sull'intero file sensori di #001 (t_ms, imu_gz_dps, enc_wheel_cum; velocita' da velocita_ruota). Con cache."""
    import csv
    from velocita_ruota import velocita_ruota
    chiave = (os.path.abspath(path), os.path.getmtime(path))
    if chiave not in _CACHE_FILE:
        T, C, G = [], [], []
        with open(path, errors="ignore") as fh:
            rd = csv.reader(fh); h = next(rd); it, ig, ic = (h.index(k) for k in ("t_ms", "imu_gz_dps", "enc_wheel_cum"))
            for x in rd:
                try:
                    tt, g, c = int(x[it]), float(x[ig]), int(float(x[ic]))
                except (ValueError, IndexError):
                    continue
                T.append(tt); G.append(g); C.append(c)
        o = np.argsort(T, kind="stable"); T = list(np.array(T)[o]); C = list(np.array(C)[o]); G = np.array(G)[o]
        v = np.array([np.nan if a is None else a for a in velocita_ruota(T, C)])
        _CACHE_FILE[chiave] = bias_giro(np.array(T, float) / 1000.0, v, G)
    return _CACHE_FILE[chiave]


def imbardata_dps(gz_dps, v, t=None, segno=GZ_SEGNO, bias=None):
    """imbardata in gradi/s (+ = destra) dal giroscopio di #001. bias: se non dato, bias_giro() su TUTTI i campioni passati
    (passa l'intero giro, non una finestra corta: serve t)."""
    gz = np.asarray(gz_dps, float)
    if bias is None:
        if t is None:
            raise ValueError("imbardata_dps: serve t (bias sull'intero giro) o bias")
        bias = bias_giro(t, v, gz)[0]
    return segno * (gz - bias)


def x_su_z(P, zg):
    """x (m, + destra) del percorso vero alle profondita' zg (nan oltre dove arriva, anche se si e' fermato prima).
    Come prove_corridoio.vero(): z resa crescente (un percorso che torna indietro non si conta due volte)."""
    zg = np.asarray(zg, float)
    zm = np.maximum.accumulate(P.z); keep = np.concatenate([[True], np.diff(zm) > 1e-4])
    zl, xl = zm[keep], P.x[keep]
    out = np.interp(zg, zl, xl) if len(zl) > 1 else np.full(len(zg), np.nan)
    out[zg > (zl[-1] if len(zl) else 0)] = np.nan
    return out


def xz_dopo(P, h_s):
    """(x, z) del percorso vero h_s secondi dopo t0. Se il percorso e' finito alla FERMATA prima, la bici e' li' (punto della
    fermata); se e' finito per mancanza di dati/buco/limite prima di h_s: None (non si sa)."""
    t0 = float(P.t[0]); th = t0 + h_s
    if th > P.t_fine + 1e-9:
        if not P.fermata:
            return None
        return float(P.x[-1]), float(P.z[-1])
    return float(np.interp(th, P.t, P.x)), float(np.interp(th, P.t, P.z))


def _finestra(t, v, t0, smax, tmax, s, v_fermo, t_fermo, s_avvio, buco):
    """indici [i0, i_fine] del percorso vero, ds per passo, motivo della fine."""
    t = np.asarray(t, float); n = len(t)
    if n < 2:
        return 0, 0, np.zeros(0), "dati"
    i0 = min(int(np.searchsorted(t, t0)), n - 1)
    j = min(int(np.searchsorted(t, t0 + tmax, side="right")), n)
    fine = "tempo" if j < n else "dati"
    if j - i0 < 2:
        return i0, i0, np.zeros(0), fine
    tt = t[i0:j]; dt = np.diff(tt)
    bad = np.nonzero((dt <= 0) | (dt > buco))[0]
    if len(bad):
        j = i0 + int(bad[0]) + 1; fine = "buco"; tt = t[i0:j]; dt = np.diff(tt)
    vv = np.nan_to_num(np.asarray(v[i0:j], float), nan=0.0)        # velocita' che non c'e' = ferma (non si inventa strada)
    if s is not None:
        ds = np.diff(np.asarray(s[i0:j], float)); ds = np.where(np.abs(ds) > 0.5, 0.0, ds)   # salti encoder -> 0
    else:
        ds = vv[:-1] * dt
    ds = np.maximum(ds, 0.0)                                         # all'indietro non allunga la strada
    sc = np.concatenate([[0.0], np.cumsum(ds)])
    m = len(tt) - 1                                                  # ultimo indice relativo
    # 1) fermata: prima corsa di campioni fermi lunga >= t_fermo che comincia dopo s_avvio metri
    f = (vv < v_fermo).astype(np.int8)
    d = np.diff(np.concatenate([[0], f, [0]]))
    for a, b in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
        if sc[a] < s_avvio:                                          # ancora ferma da t0: il percorso parte quando parte la bici
            continue
        if tt[b - 1] - tt[a] >= t_fermo:
            m, fine = int(a), "fermata"
            break
    # 2) distanza
    k = np.nonzero(sc[:m + 1] >= smax)[0]
    if len(k):
        m, fine = int(k[0]), "distanza"
    return i0, i0 + m, ds[:m], fine


def fine_percorso(t, v, t0, smax=15.0, tmax=30.0, s=None, v_fermo=V_FERMO_MS, t_fermo=T_FERMO_S, s_avvio=S_AVVIO_M, buco=BUCO_S):
    """(t_fine, motivo): dove finisce il percorso vero da t0 (stesse regole di percorso_vero). Per chi integra con la sua imbardata."""
    i0, i1, _, fine = _finestra(t, v, t0, smax, tmax, s, v_fermo, t_fermo, s_avvio, buco)
    return float(np.asarray(t, float)[i1]), fine


def percorso_vero(t, v, yaw_dps, t0, smax=15.0, tmax=30.0, s=None, v_fermo=V_FERMO_MS, t_fermo=T_FERMO_S, s_avvio=S_AVVIO_M,
                  buco=BUCO_S):
    """percorso vero da t0 (s). t [s] crescente, v [m/s] dalla ruota (velocita_ruota.py; None/nan = ferma), yaw_dps [gradi/s,
    + = destra, bias gia' tolto: imbardata_dps()]. s opzionale: metri cumulati dell'encoder (se no ds = v*dt).
    Si ferma alla PRIMA di: fermata (>= t_fermo sotto v_fermo, dopo s_avvio m), smax metri, tmax secondi, buco nei dati."""
    i0, i1, ds, fine = _finestra(t, v, t0, smax, tmax, s, v_fermo, t_fermo, s_avvio, buco)
    t = np.asarray(t, float)
    tt = t[i0:i1 + 1] if len(t) else np.zeros(1)
    yw = np.nan_to_num(np.radians(np.asarray(yaw_dps[i0:i1], float)), nan=0.0)
    psi = np.concatenate([[0.0], np.cumsum(yw * np.diff(tt))])
    z = np.concatenate([[0.0], np.cumsum(ds * np.cos(psi[1:]))])
    x = np.concatenate([[0.0], np.cumsum(ds * np.sin(psi[1:]))])
    sc = np.concatenate([[0.0], np.cumsum(ds)])
    return Percorso(z, x, psi, sc, tt if len(tt) else np.array([t0]), fine)


if __name__ == "__main__":
    # dritto 1 m/s per 3 s, ferma 2 s girando 30 gradi/s (da fermo), riparte: il percorso finisce alla fermata, dritto
    t = np.arange(0, 8, 0.02); v = np.where((t >= 3) & (t < 5), 0.0, 1.0); yaw = np.where((t >= 3) & (t < 5), 30.0, 0.0)
    P = percorso_vero(t, v, yaw, 0.0)
    assert P.fermata and abs(P.s[-1] - 3.0) < 0.05 and abs(P.x[-1]) < 1e-6, P
    print("ok", P)
