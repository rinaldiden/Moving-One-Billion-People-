#!/usr/bin/env python3
"""
geom.py — cinematica 3D dell'avantreno di Asmile (tadpole: 2 ruote sterzanti davanti, 1 dietro).

Riferimento (scala reale, mm): x avanti, y sinistra, z su, terra z=0.
Si calcola la ruota SINISTRA; la destra e' la speculare della sinistra con sterzo opposto
(destra a +d = specchio di sinistra a -d).

Parametri della ruota (convenzioni Daniele):
  R      raggio ruota sotto carico [mm]
  tau    incidenza [deg]: + = asse col sopra INDIETRO (come la bici), - = sopra in avanti
  sigma  inclinazione perno (KPI) [deg]: + = sopra verso l'interno
  e      offset del centro ruota dall'asse, perpendicolare all'asse [mm]:
         + = ruota DAVANTI all'asse (come la forcella), - = ruota dietro (oggi Asmile: -60)
  s      distanza laterale asse -> piano ruota [mm], + = ruota fuori dall'asse
  gamma0 campanatura statica [deg], + = sopra verso fuori
  T      carreggiata alle impronte [mm], L passo [mm]

Uscite per sterzo d (gradi ruota, + = verso sinistra):
  dh       alzata dell'angolo di telaio [mm] (+ = il telaio sale) — perche' l'impronta resta a terra
  camber   campanatura [deg] (+ = sopra fuori)
  trail    avancorsa [mm] (+ = impronta dietro al punto dove l'asse buca terra)
  scrub    braccio a terra [mm] (+ = impronta fuori dal punto dell'asse)
  px       posizione longitudinale dell'impronta [mm] rispetto all'asse a mozzo
"""
import math
import numpy as np


def _rot(v, u, a):
    """Ruota v attorno all'asse unitario u di a radianti (Rodrigues)."""
    c, s = math.cos(a), math.sin(a)
    return v * c + np.cross(u, v) * s + u * np.dot(u, v) * (1 - c)


class Ruota:
    def __init__(self, R=255.0, tau=-6.5, sigma=0.0, e=-60.0, s=60.0, gamma0=0.0, T=950.0):
        self.R, self.T = R, T
        t, sg = math.radians(tau), math.radians(sigma)
        u = np.array([-math.tan(t), -math.tan(sg), 1.0])       # sopra indietro e verso dentro (-y)
        self.u = u / np.linalg.norm(u)
        ny = np.array([0.0, 1.0, 0.0]); ny -= self.u * np.dot(self.u, ny); ny /= np.linalg.norm(ny)
        nx = np.cross(ny, self.u)                                # avanti, perpendicolare all'asse
        g0 = math.radians(gamma0)
        self.a0 = np.array([0.0, math.cos(g0), -math.sin(g0)])   # asse di rotazione ruota (verso sinistra)
        # asse a quota mozzo in x=0; centro ruota spostato di e (avanti) e s (fuori)
        A = np.array([0.0, 0.0, 0.0])
        C = A + e * nx + s * ny
        # metto l'impronta a ruote dritte in y = T/2, z = 0
        P0 = C + R * self._giu(self.a0)
        shift = np.array([0.0, T / 2 - P0[1], -P0[2]])
        self.A, self.C0 = A + shift, C + shift
        self.Ax = self.A[0]

    @staticmethod
    def _giu(a):
        d = np.array([0.0, 0.0, -1.0]); d -= a * np.dot(a, d)
        return d / np.linalg.norm(d)

    def stato(self, d_deg):
        d = math.radians(d_deg)
        C = self.A + _rot(self.C0 - self.A, self.u, d)
        a = _rot(self.a0, self.u, d)
        P = C + self.R * self._giu(a)
        zP = P[2]
        # punto dove l'asse buca il piano d'appoggio locale (z = zP)
        lam = (zP - self.A[2]) / self.u[2]
        G = self.A + lam * self.u
        f = np.cross(a, [0.0, 0.0, 1.0]); f /= np.linalg.norm(f)   # direzione di marcia
        lat = np.array([-f[1], f[0], 0.0])                          # sinistra = fuori per la ruota sx
        r = P - G
        trail = -float(np.dot(r, f))
        scrub = float(np.dot(r, lat))
        camber = -math.degrees(math.asin(max(-1, min(1, a[2]))))
        # braccio della forza frenante attorno all'asse (Nm per N -> mm): F = -f sull'impronta
        brake_arm = float(np.dot(np.cross(r, -f), self.u))
        return dict(dh=-zP, camber=camber, trail=trail, scrub=scrub, px=float(P[0] - self.Ax),
                    py=float(P[1]), brake_arm=brake_arm, C=C, P=P, G=G, a=a)


def ackermann(d_mean, L, Tk):
    """Ackermann ideale: angolo interno ed esterno dato lo sterzo medio (gradi, + sinistra)."""
    if abs(d_mean) < 1e-6:
        return 0.0, 0.0
    sgn = 1 if d_mean > 0 else -1
    Rm = L / math.tan(math.radians(abs(d_mean)))
    di = math.degrees(math.atan(L / (Rm - Tk / 2)))
    do = math.degrees(math.atan(L / (Rm + Tk / 2)))
    return sgn * di, sgn * do


class Veicolo:
    """Tadpole rigido: due impronte davanti, una dietro. Niente sospensioni: l'assetto cambia solo per la geometria."""

    def __init__(self, ruota: Ruota, L=1150.0, h_cg=700.0, b_cg=300.0):
        self.w, self.L = ruota, L
        self.h_cg = h_cg      # altezza baricentro [mm]
        self.b_cg = b_cg      # baricentro dietro la linea delle impronte anteriori, a ruote come oggi [mm]

    def curva(self, d_mean):
        """Sterzo a sinistra (+): ruota sx = interna."""
        di, do = ackermann(d_mean, self.L, self.w.T)
        sx = self.w.stato(di)              # interna
        dx = self.w.stato(-do)             # esterna (specchio)
        T = self.w.T
        # rollio del telaio: + = verso l'INTERNO della curva (lato interno piu' basso)
        lean_in = math.degrees(math.atan((dx['dh'] - sx['dh']) / T))
        pitch = math.degrees(math.atan(((sx['dh'] + dx['dh']) / 2) / self.L))   # + = muso su
        return dict(d_in=di, d_out=do, inn=sx, out=dx, lean_in=lean_in, pitch=pitch,
                    dh_mean=(sx['dh'] + dx['dh']) / 2)

    def frenata_limite(self, px_ref):
        """Decelerazione [g] a cui si alza il dietro (impuntata).
        px_ref = posizione impronta della config. di riferimento (oggi); se l'impronta va avanti, b cresce."""
        b = self.b_cg + (self.w.stato(0)['px'] - px_ref)
        return b / self.h_cg


def riassunto(nome, ruota, L=1150.0, d_list=(0, 10, 20, 30), px_ref=None, h_cg=700.0, b_cg=300.0):
    v = Veicolo(ruota, L, h_cg, b_cg)
    s0 = ruota.stato(0)
    px_ref = s0['px'] if px_ref is None else px_ref
    righe = [f"== {nome}",
             f"   ruote dritte: avancorsa {s0['trail']:+.1f} mm  braccio a terra {s0['scrub']:+.1f} mm  "
             f"impronta {s0['px']:+.1f} mm dall'asse  frenata limite {v.frenata_limite(px_ref):.2f} g"]
    for d in d_list:
        c = v.curva(d)
        righe.append(f"   sterzo {d:>2}° (int {c['d_in']:.1f}/est {c['d_out']:.1f}): "
                     f"rollio verso dentro {c['lean_in']:+.2f}°  telaio medio {c['dh_mean']:+.1f} mm  "
                     f"camp. int {c['inn']['camber']:+.1f}° est {c['out']['camber']:+.1f}°  "
                     f"avanc. int {c['inn']['trail']:+.0f} est {c['out']['trail']:+.0f}")
    return "\n".join(righe)


if __name__ == "__main__":
    oggi = Ruota(tau=-6.5, sigma=0, e=-60, s=60)
    print(riassunto("OGGI (stima): incidenza -6,5°, ruota 60 dietro, KPI 0", oggi))
    px0 = oggi.stato(0)['px']
    print(riassunto("SPECCHIO puro: incidenza +6,5°, ruota 60 davanti", Ruota(tau=6.5, e=60, s=60), px_ref=px0))
    print(riassunto("BICI: incidenza 18°, ruota 45 davanti, KPI 0", Ruota(tau=18, e=45, s=60), px_ref=px0))
    print(riassunto("BICI + KPI 16° (braccio a terra negativo)", Ruota(tau=18, sigma=16, e=45, s=60), px_ref=px0))
