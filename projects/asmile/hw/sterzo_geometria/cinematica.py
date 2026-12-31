#!/usr/bin/env python3
"""
cinematica.py — cinematica 3D dell'avantreno di Asmile (tadpole: 2 ruote sterzanti davanti, 1 dietro, telaio rigido).

Studio R194/R195 (30/12/2026). Scritto da capo (non copiato da ../sterzo/avantreno_sim/geom.py, che serve da
confronto incrociato nei test). Stato dei valori di default (MISURE_3D.md, documento Fusion «Asmile» v96, 30/12):
  MISURATI: perno a y = +-395,0, s = 68,1 (braccio a terra), T = 926,2, R = 266, passo 1150, fori fuso +58,4 / -61,6,
  tacca = 12 gradi (30 denti; da verificare con una livella su #001), asse della tacca laterale a quota mozzo.
  #001 oggi: tau = -12 (tacca -1), foro dietro e = -61,6 -> avancorsa +6,4 mm (riprodotta dal modello, test).
  STIME (non nel 3D): xc, h, m (flusso_coppie_sterzo_001.py: 35 kg + 80 kg), rt, tp, v.
  Ackermann: il leveraggio NON e' nel 3D; 'ack' e' un parametro (1 = ideale), non una misura.

Riferimento (mm): x avanti, y sinistra, z su, terra z = 0. Si calcola la ruota SINISTRA; la destra e' lo specchio
della sinistra con sterzo opposto (destra a +d = specchio di sinistra a -d).

Parametri (classe P):
  R      raggio esterno ruota sotto carico [mm]        rt  raggio della sezione della gomma [mm] (contatto toroidale)
  tau    incidenza [deg]: + = asse col sopra INDIETRO (forcella da bici), - = sopra in avanti (Asmile oggi)
  sigma  KPI, inclinazione perno [deg]: + = sopra verso l'interno
  e      offset del centro ruota dall'asse, perpendicolare all'asse [mm]: + = ruota DAVANTI, - = ruota DIETRO (oggi -60)
  s      distanza laterale asse -> piano ruota a quota mozzo [mm], + = ruota fuori dall'asse
  gamma0 campanatura statica [deg] (+ = sopra fuori)     toe0 convergenza statica per ruota [deg] (+ = convergente)
  T      carreggiata alle impronte [mm]   L_ass distanza asse perno anteriore -> impronta posteriore [mm]
  xc     baricentro: distanza dall'impronta posteriore [mm]   h baricentro: altezza [mm]   m massa [kg]
  ack    Ackermann 0 = ruote parallele, 1 = Ackermann ideale   tp avancorsa pneumatica [mm]   v velocita' [m/s]

Convenzioni di segno nelle uscite (sterzo d_m = media degli angoli delle due ruote, + = a sinistra):
  campanatura: + = sopra verso FUORI dal veicolo (per ognuna delle due ruote)
  rollio telaio: + = il telaio si inclina verso SINISTRA (lato sinistro piu' basso). Con d_m > 0 (curva a sinistra)
                 rollio > 0 = verso l'INTERNO curva.
  avancorsa: + = impronta DIETRO il punto in cui l'asse buca terra (stabilizzante); braccio a terra: + = impronta fuori.
"""
import math
from dataclasses import dataclass, replace, asdict

import numpy as np

G = 9.81


@dataclass(frozen=True)
class P:
    R: float = 266.0
    rt: float = 30.0          # STIMA: meta' della larghezza gomma misurata (60 mm)
    tau: float = -12.0        # tacca -1 = 12 gradi (giunto a 30 denti, MISURE_3D v96); da verificare con livella su #001
    sigma: float = 0.0        # il giunto inclina solo avanti/indietro: KPI 0
    e: float = -61.6          # foro DIETRO del fuso (il davanti e' +58,4)
    s: float = 68.1           # 463,1 - 395,0
    gamma0: float = 0.0
    toe0: float = 0.0
    T: float = 926.2
    L_ass: float = 1150.0     # 1150 = passo asse-asse del 3D (asse perno -> asse ruota posteriore). Il passo del modello e' 1090: l'impronta anteriore sta 60 mm DIETRO l'asse
    xc: float = 800.0         # STIMA: baricentro ~290 mm dietro l'impronta anteriore di oggi (README 24/12: ~300); allineato alla tabella di sensibilita'
    h: float = 730.0          # STIMA
    m: float = 115.0          # STIMA flusso_coppie_sterzo_001.py: 35 kg + 80 kg
    ack: float = 1.0
    tp: float = 15.0
    v: float = 4.0


OGGI = P()   # Asmile #001 oggi: tacca -1 (-12 gradi), foro dietro (misure 3D v96; baricentro e massa stimati)
TACCA = 12.0   # gradi per tacca (giunto a 30 denti)
FORO_DIETRO, FORO_DAVANTI = -61.6, 58.4   # mm, offset del perno ruota sul fuso (e)


def _rot(v, u, a):
    c, s = math.cos(a), math.sin(a)
    return v * c + np.cross(u, v) * s + u * np.dot(u, v) * (1 - c)


def _giu(a):
    d = np.array([0.0, 0.0, -1.0]); d = d - a * np.dot(a, d)
    return d / np.linalg.norm(d)


class Ruota:
    """Ruota sinistra: rotazione rigida del gruppo ruota attorno all'asse del perno (Rodrigues)."""

    def __init__(self, p: P):
        self.p = p
        t, sg = math.radians(p.tau), math.radians(p.sigma)
        u = np.array([-math.tan(t), -math.tan(sg), 1.0])
        self.u = u / np.linalg.norm(u)
        ny = np.array([0.0, 1.0, 0.0]); ny = ny - self.u * np.dot(self.u, ny); ny /= np.linalg.norm(ny)
        nx = np.cross(ny, self.u)
        g0 = math.radians(p.gamma0)
        self.a0 = np.array([0.0, math.cos(g0), -math.sin(g0)])
        A = np.zeros(3)
        C = A + p.e * nx + p.s * ny
        P0 = self._contatto(C, self.a0)
        shift = np.array([0.0, p.T / 2 - P0[1], -P0[2]])     # impronta dritta in y = T/2, z = 0
        self.A, self.C0 = A + shift, C + shift

    def _contatto(self, C, a):
        """Contatto toroidale: il punto piu' basso del cerchio dei centri-sezione, piu' rt sotto."""
        Cc = C + (self.p.R - self.p.rt) * _giu(a)
        return Cc + np.array([0.0, 0.0, -self.p.rt])

    def stato(self, d_deg):
        p = self.p
        d = math.radians(d_deg)
        C = self.A + _rot(self.C0 - self.A, self.u, d)
        a = _rot(self.a0, self.u, d)
        Pc = self._contatto(C, a)
        lam = (Pc[2] - self.A[2]) / self.u[2]
        Gt = self.A + lam * self.u                       # dove l'asse buca il piano d'appoggio
        f = np.cross(a, [0.0, 0.0, 1.0]); f /= np.linalg.norm(f)
        lat = np.array([-f[1], f[0], 0.0])
        r = Pc - Gt
        trail = -float(np.dot(r, f))
        scrub = float(np.dot(r, lat))
        camber = -math.degrees(math.asin(max(-1.0, min(1.0, a[2]))))
        yaw = math.degrees(math.atan2(f[1], f[0]))       # direzione di marcia della ruota (+ = a sinistra)
        brake_arm = float(np.dot(np.cross(r, -f), self.u))     # mm di braccio della forza frenante attorno al perno
        # coppia sul perno per 1 N di forza laterale verso sinistra applicata a tp dietro il contatto
        rp = r - p.tp * f
        Mlat = float(np.dot(np.cross(rp, lat), self.u))        # mm (N*mm per N); <0 = tende a ridurre l'angolo
        return dict(dh=-float(Pc[2]), camber=camber, yaw=yaw, trail=trail, scrub=scrub,
                    px=float(Pc[0] - self.A[0]), py=float(Pc[1]), brake_arm=brake_arm, Mlat=Mlat,
                    Pc=Pc.tolist(), G=Gt.tolist())


def ackermann_angoli(d_m, p: P):
    """Angoli (interno, esterno) per sterzo medio d_m >= 0, mescolando parallelo (ack=0) e Ackermann ideale (ack=1).
    Ideale: cot(esterno) - cot(interno) = T / L0, con (int + est)/2 = d_m."""
    if d_m <= 0:
        return 0.0, 0.0
    L0 = passo(p)
    k = p.T / L0
    lo, hi = d_m, min(89.0, 2 * d_m)           # int in [d_m, 2 d_m]
    cot = lambda x: 1.0 / math.tan(math.radians(x))
    f = lambda di: cot(2 * d_m - di) - cot(di) - k
    a, b = lo, hi
    fa = f(a)
    for _ in range(80):
        mid = 0.5 * (a + b)
        fm = f(mid)
        if (fa > 0) == (fm > 0):
            a, fa = mid, fm
        else:
            b = mid
    di = 0.5 * (a + b)
    do = 2 * d_m - di
    return d_m + p.ack * (di - d_m), d_m + p.ack * (do - d_m)


def passo(p: P):
    """Passo a ruote dritte: dall'impronta posteriore all'impronta anteriore (che e' px davanti all'asse)."""
    return p.L_ass + Ruota(p).stato(0)['px']


def pilota(p: P, d_m):
    """Stato dell'intero avantreno per sterzo medio d_m (gradi, + sinistra, con segno). Telaio rigido a 3 appoggi."""
    sg = 1 if d_m >= 0 else -1
    di, do = ackermann_angoli(abs(d_m), p)
    w = Ruota(p)
    toe = p.toe0
    # sinistra: angolo reale eL; destra: specchio della sinistra a -(angolo reale destro).
    # convergenza statica: ruota sinistra ruotata a destra di toe0, destra a sinistra di toe0.
    if sg > 0:                       # curva a sinistra: sx interna (di), dx esterna (do)
        eL, eR_m = di - toe, -(do + toe)
    else:                            # curva a destra: sx esterna (-do), dx interna (-di)
        eL, eR_m = -do - toe, di - toe
    sL = w.stato(eL)
    sR = w.stato(eR_m)
    dhL, dhR = sL['dh'], sR['dh']
    roll = math.atan((dhR - dhL) / p.T)                  # + = lato sinistro piu' basso (dh sinistro < destro)
    L0 = passo(p)
    pitch = math.atan(((dhL + dhR) / 2) / L0)           # + = muso su
    xs = p.xc / L0                                       # frazione di peso davanti (equilibrio statico)
    # energia potenziale del baricentro (y_cg = 0): piano dei 3 appoggi + h(cos roll cos pitch)
    z_cg = xs * (dhL + dhR) / 2 + p.h * math.cos(roll) * math.cos(pitch)
    V = p.m * G * z_cg / 1000.0                          # J (mm -> m)
    return dict(d_m=d_m, di=di, do=do, L=sL, R=_specchia(sR), rollio=math.degrees(roll),
                beccheggio=math.degrees(pitch), alzata_media=(dhL + dhR) / 2, V=V, passo=L0, xs=xs)


def _specchia(s):
    """Stato della ruota destra visto dal veicolo (campanatura + = fuori; yaw: + = sinistra)."""
    t = dict(s)
    t['yaw'] = -s['yaw']
    return t


def camber_terra(st):
    """Campanatura rispetto al terreno: telaio che rolla di phi (+ = verso sinistra) sposta il sopra delle ruote a sinistra:
    sinistra: + (sopra verso fuori), destra: - (sopra verso dentro)."""
    phi = st['rollio']
    return st['L']['camber'] + phi, st['R']['camber'] - phi


def coppia_statica(p: P, d_m, dd=0.25):
    """Coppia di gravita' sullo sterzo, N*m per rad di sterzo medio: M = -dV/dd. Positiva = tende ad aumentare d."""
    Vp, Vm = pilota(p, d_m + dd)['V'], pilota(p, d_m - dd)['V']
    return -(Vp - Vm) / (2 * math.radians(dd))


def coppia_dinamica(p: P, d_m):
    """Coppia sullo sterzo dalla forza laterale in curva stazionaria alla velocita' p.v (N*m, + = aumenta d).
    Forza laterale davanti = xs * m * ay, divisa in parti uguali; applicata a tp dietro l'impronta."""
    if d_m == 0:
        return 0.0
    sg = 1 if d_m > 0 else -1
    st = pilota(p, abs(d_m))
    ay = p.v ** 2 * math.tan(math.radians(abs(d_m))) / st['passo'] * 1000.0     # m/s^2 (passo mm)
    Fy = 0.5 * st['xs'] * p.m * ay
    # sinistra (interna in curva a sinistra): forza verso sinistra; destra: specchio -> segno opposto e coppia ribaltata
    ML = Fy * st['L']['Mlat'] / 1000.0
    MR = Fy * st['R']['Mlat'] / 1000.0
    return sg * (ML + MR)


def coppia_totale(p, d_m):
    return coppia_statica(p, d_m) + coppia_dinamica(p, d_m)


def rigidezze(p: P, dd=1.0):
    """Rigidezza di ritorno al centro [N*m/rad]: positiva = auto-centrante (con segno cambiato: -dM/dd)."""
    k = lambda f: -(f(p, dd) - f(p, -dd)) / (2 * math.radians(dd))
    return dict(stat=k(coppia_statica), din=k(coppia_dinamica), tot=k(coppia_totale))


def accel_laterale_g(p: P, d_m):
    """Accelerazione laterale (in g) della curva stazionaria con sterzo medio d_m alla velocita' p.v."""
    return p.v ** 2 * math.tan(math.radians(abs(d_m))) / passo(p) * 1000.0 / G


def ay_ribaltamento_g(p: P):
    """Soglia di ribaltamento laterale a telaio rigido: (T/2)/h in g (oltre, la bici si alza da un lato)."""
    return (p.T / 2) / p.h


def angolo_fisico_max(p: P, dmax=30.0):
    """Massimo sterzo medio (gradi) a cui la curva stazionaria resta sotto il 90% del ribaltamento, alla velocita' p.v.
    Oltre, i valori dinamici (ritorno al centro) non descrivono una curva fisicamente possibile."""
    lim = 0.9 * ay_ribaltamento_g(p)
    d = 0.0
    while d < dmax and accel_laterale_g(p, d + 0.5) <= lim:
        d += 0.5
    return d


def ritorna_al_centro(p: P, dmax=30.0, passo_deg=2.0):
    """True se la coppia totale riporta SEMPRE verso il centro (M*d < 0) da 2 gradi fino al minore fra dmax e
    l'angolo oltre il quale la curva ribalta (vedi angolo_fisico_max)."""
    dmax = min(dmax, max(angolo_fisico_max(p, dmax), passo_deg))
    d = passo_deg
    while d <= dmax + 1e-9:
        if coppia_totale(p, d) >= 0:
            return False
        d += passo_deg
    return True


def impuntata(p: P, decel_g=0.3):
    """Frenata davanti: limite di ribaltamento in avanti (a/g = b/h, b = distanza baricentro-impronta anteriore)."""
    L0 = passo(p)
    b = L0 - p.xc
    # carico sul posteriore a decel_g (frazione del peso): Nr = (b - a h/g)/L
    nr = (b - decel_g * p.h) / L0
    return dict(b=b, limite_g=b / p.h, carico_post_frac=nr, carico_ant_frac=1 - nr, passo=L0)


def curva_completa(p: P, d_list=None):
    d_list = list(d_list if d_list is not None else range(-30, 31, 2))
    out = []
    for d in d_list:
        st = pilota(p, d)
        cL, cR = camber_terra(st)
        out.append(dict(d=d, di=st['di'], do=st['do'], camberL=st['L']['camber'], camberR=st['R']['camber'],
                        camberL_terra=cL, camberR_terra=cR, yawL=st['L']['yaw'], yawR=st['R']['yaw'],
                        trailL=st['L']['trail'], trailR=st['R']['trail'], scrubL=st['L']['scrub'], scrubR=st['R']['scrub'],
                        rollio=st['rollio'], beccheggio=st['beccheggio'], alzata=st['alzata_media'],
                        Mst=coppia_statica(p, d), Mdin=coppia_dinamica(p, d)))
    return out


def sintesi(p: P, d=30.0):
    """Numeri riassuntivi per confrontare configurazioni (curva a sinistra di d gradi medi)."""
    s0 = Ruota(p).stato(0)
    st = pilota(p, d)
    k = rigidezze(p)
    imp = impuntata(p)
    cL, cR = camber_terra(st)
    return dict(trail0=s0['trail'], scrub0=s0['scrub'], brake_arm0=s0['brake_arm'], px0=s0['px'],
                rollio_dentro=st['rollio'], beccheggio=st['beccheggio'], alzata=st['alzata_media'],
                camber_int=st['L']['camber'], camber_est=st['R']['camber'],
                camber_int_terra=cL, camber_est_terra=cR, yaw_int=st['L']['yaw'], yaw_est=st['R']['yaw'],
                K_stat=k['stat'], K_din=k['din'], K_tot=k['tot'], ritorna=ritorna_al_centro(p),
                d_fisico=angolo_fisico_max(p), ay30_g=accel_laterale_g(p, 30.0), ay_ribalta_g=ay_ribaltamento_g(p),
                limite_frenata_g=imp['limite_g'], b=imp['b'], passo=imp['passo'],
                trail_int=st['L']['trail'], trail_est=st['R']['trail'])


if __name__ == "__main__":
    import json
    for nome, p in [("#001 OGGI: tacca -1 (-12), foro dietro", OGGI),
                    ("confronto: -6 gradi, foro dietro", replace(OGGI, tau=-6)),
                    ("tacca -1 + foro davanti (inguidabile di Daniele)", replace(OGGI, e=FORO_DAVANTI))]:
        print("==", nome)
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in sintesi(p).items()}, indent=1))
