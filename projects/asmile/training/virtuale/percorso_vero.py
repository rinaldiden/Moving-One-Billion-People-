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
      yaw = imbardata_dps(gz_dps, v)                                  # gradi/s, + = destra, bias tolto da fermo
      P = percorso_vero(t_s, v, yaw, t0_s, smax=15.0, tmax=30.0)     # P.z avanti, P.x + destra (m), P.fine = perche' finisce
Chi tiene la propria imbardata (es. dallo sterzo, traiettoria_vera.py) usa fine_percorso() per sapere dove tagliare.
"""
import json, math, os
import numpy as np

V_FERMO_MS = 0.1      # sotto questa velocita' ruota la bici e' ferma (Daniele 21/12)
T_FERMO_S = 0.5       # ferma per almeno questo tempo = fermata: il percorso finisce all'inizio della fermata
S_AVVIO_M = 0.2       # se a t0 e' gia' ferma, il percorso parte quando parte la bici (la fermata conta dopo 0,2 m)
BUCO_S = 0.5          # un buco nei sensori piu' lungo di cosi' chiude il percorso (non si inventa la strada)

_CORR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "config", "corridoio_001.json")
try:
    GZ_SEGNO = int(json.load(open(_CORR))["parametri"]["gz_segno"])   # #001: gz negativo = imbardata a destra
except (OSError, ValueError, KeyError):
    GZ_SEGNO = -1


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


def imbardata_dps(gz_dps, v, segno=GZ_SEGNO, v_fermo=0.05, min_campioni=100):
    """imbardata in gradi/s (+ = destra) dal giroscopio di #001, con il bias = mediana di gz da fermo (se ci sono abbastanza campioni)."""
    gz = np.asarray(gz_dps, float); vv = np.nan_to_num(np.asarray(v, float), nan=1.0)
    fermo = vv < v_fermo
    bias = float(np.median(gz[fermo])) if fermo.sum() > min_campioni else 0.0
    return segno * (gz - bias)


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
