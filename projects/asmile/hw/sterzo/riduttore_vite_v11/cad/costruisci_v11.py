"""Riduttore sterzo v11 (22/12/2026) — geometria FUORI da Fusion (FreeCAD/OCC), stessi numeri delle tavole rev D.
Parte dagli STEP v9 di Daniele (../../riduttore_vite_v9/step) come la v10 e corregge i VETO del secondo giro dei
controagenti (A2 dimensionamento, B2 tolleranze), conti in ../calcoli/dimensionamento_v11.py:
  vite   : spinta su 2 obliqui a O (7000AC lato -X, 7002AC lato motore), registrati con 2 ghiere KM0 / KM02; niente anelli
           elastici; filetto RIGENERATO con sx1 1,903 (la v10 aveva ancora 1,884 della v9); estremi ridotti per le ghiere
  vasca  : sede 7000AC Ø26 a -36,3..-28,3 (legamento 2 alla tasca), sede 7002AC Ø32 senza gola, lamature M4 a 4,7
           (M4x18, avvitamento 4,5 nel motore); sotto 6203 FISSO (Ø40, labbro in alto, DIN 472-40 in basso)
  albero : 6203 fisso (DIN 471-17 + spessori 17x24), 6002 flottante in alto con sede intera 9; V2 mozzo lungo 22,2,
           linguetta A 6x6x22 in cava fresata a dito
  ruota  : V2 anima 8 (era 6), mozzo Ø32 x 22,2; V1 anello invariato
  coperchio: sede 6002 H7 profonda 6,5 (6002 flottante, luce 0,5)
Sistema globale (mm): asse ruota = Z per l'origine, asse vite = X a y = A, z = 0, motore a +X.
Uso (dalla cartella cad/): /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -c "exec(open('costruisci_v11.py').read())"
"""
import math
import os
import Part
from FreeCAD import Vector as V, Matrix

QUI = os.path.abspath('.')
V9 = os.path.normpath(os.path.join(QUI, '..', '..', 'riduttore_vite_v9', 'step'))
OUT = os.path.join(QUI, 'step')
os.makedirs(OUT, exist_ok=True)

MX, Z1, D1 = 1.25, 6, 13.1
A = (D1 + 60 * MX) / 2                         # 44,05
PX = math.pi * MX
PZ = Z1 * PX
SX1 = 1.903                                    # spessore assiale sul primitivo (rev D, tavola RV11-01)
RT, RR, R1 = (D1 + 2 * MX) / 2, (D1 - 2.5 * MX) / 2, D1 / 2
# ---- vite (x globale; x locale STEP v9 = x + 18)
X7000 = (-36.3, -28.3)                         # 7000AC 10x26x8 (lato -X), spalla vasca a -28,3: legamento 2,0
KM0 = (-40.3, -36.3)                           # ghiera KM0 M10x0,75 (larga 4)
X7002 = (31.3, 40.3)                           # 7002AC 15x32x9 (lato motore), spalla vasca a 31,3
KM02 = (40.3, 45.3)                            # ghiera KM02 M15x1 (larga 5)
SPALLA_V = (29.3, 31.3)                        # spalla Ø18 sulla vite (appoggio anello interno 7002AC)
D_PIANO = 3.53                                 # foro a D: piano a 3,53 dall'asse (albero Flipsky 10 D 8,5)
X_PARETE_P, X_PARETE_M = 29.3, -24.4           # facce interne delle pareti di testa (come v10)
X_FACCIA = 47.5                                # facce esterne della vasca (v9d)
LAMATURA_M4 = (8.0, 4.7)                       # Ø8 profonda 4,7: testa DIN 7984 M4 (2,8) incassata, M4x18 avvita 4,5
# ---- albero ruota (z globale)
Z6203 = (-20.5, -8.5)                          # 6203 FISSO 17x40x12: anello esterno contro il labbro (z -8,5)
Z6002R = (17.0, 26.0)                          # 6002 FLOTTANTE 15x32x9 nel coperchio
P_SPESS = 0.3                                  # spessori 17x24 fra anello interno e spalla: centrano l'impronta (+-0,3)
F_SPESS = 0.2                                  # spessori 17x24 fra anello interno e DIN 471-17: gioco zero
Z_SPALLA = Z6203[1] + P_SPESS                  # -8,2: battuta dell'albero (V1) / del naso del mozzo (V2)
GOLA471_17 = (Z6203[0] - F_SPESS - 1.1, Z6203[0] - F_SPESS, 16.2)   # m 1,1, Ø fondo 16,2
Z_SEDE_BASSA = -23.3                           # fine del Ø17 (spallamento sotto la gola: n 1,5)
USCITA = (16.0, -56.5, Z_SEDE_BASSA)           # Ø16 h6, sporge 32 sotto la vasca (-24,5)
CHIAV_U = (5.0, 5.0, 3.0, -54.5, -26.5)        # DIN 6885 A 5x5x28
FLANGIA = (60.0, -6.5, 3.0)                    # V1: flangia Ø60 k6 dentro l'anello, faccia B' a z 3
PCD = 54.0
VITI_ANG = [0, 60, 120, 180, 240, 300]
SPINE_ANG = [30, 210]
ALB_V2 = 18.0
MOZZO_V2 = (Z_SPALLA, 14.0)                    # mozzo V2 Ø32 da -8,2 a 14 (22,2)
CHIAV_V2 = (6.0, 6.0, 3.5, -8.0, 14.0)         # DIN 6885 A 6x6x22, cava fresata a dito (testate tonde)
# ---- vasca
ZB, ZF, ZT = -24.5, -19.5, 20.0
Y_INT = (20.0, A + 23.1)
R_TASCA = 40.0
BOSS = (48.0, -7.5)                            # bossolo 6203 Ø48 fino a z -7,5 (labbro 1 mm sopra la sede)
LABBRO_D = 34.0                                # foro del labbro: appoggia l'anello esterno fra Ø34 e Ø40
GOLA472_40 = (Z6203[0] - 1.85, Z6203[0], 42.5)  # DIN 472-40: m 1,85, Ø fondo 42,5
M4_ASSI = [(A + s1 * 22 / math.sqrt(2), s2 * 22 / math.sqrt(2)) for s1 in (1, -1) for s2 in (1, -1)]
# ---- coperchio
SEDE_COP = (32.0, 6.5)                         # Ø32 H7 profonda 6,5 dalla faccia inferiore (6002 flottante, luce 0,5)


def cil_x(r, x0, x1, y=A, z=0.0):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def cil_z(r, z0, z1, x=0.0, y=0.0):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def anello_z(ri, re, z0, z1):
    return cil_z(re, z0, z1).cut(cil_z(ri, z0 - 1, z1 + 1))


def rivoluzione(profilo_rz):
    pts = [V(r, 0, z) for r, z in profilo_rz] + [V(profilo_rz[0][0], 0, profilo_rz[0][1])]
    f = Part.Face(Part.makePolygon(pts))
    return f.revolve(V(0, 0, 0), V(0, 0, 1), 360)


def pulito(s, nome):
    s = s.removeSplitter()
    if len(s.Solids) != 1:
        raise RuntimeError('%s in %d solidi' % (nome, len(s.Solids)))
    if not s.isValid():
        s.fix(1e-4, 1e-5, 1e-3)
    return s.Solids[0]


def esporta(s, nome):
    p = os.path.join(OUT, nome)
    s.exportStep(p)
    print('  STEP %-52s %.1f cm3' % (nome, s.Volume / 1000))
    return p


# ================================================================== vite
def _vani(z0, z1):
    """6 vani elicoidali ZA (profilo rettilineo nella sezione assiale), destri, passo d'elica PZ: vano largo px - sx1
    sul primitivo, fianchi a 20 gradi assiali, fondo piatto sul df1. Sweep del profilo assiale lungo l'elica (Frenet)."""
    t = math.tan(math.radians(20.0))
    hw = lambda r: (PX - SX1) / 2 + (r - R1) * t
    rs = (RR, RT + 0.6)
    prof = [V(rs[0], 0, -hw(rs[0])), V(rs[1], 0, -hw(rs[1])), V(rs[1], 0, hw(rs[1])), V(rs[0], 0, hw(rs[0])), V(rs[0], 0, -hw(rs[0]))]
    w = Part.makePolygon(prof)
    w.translate(V(0, 0, z0))
    hel = Part.makeHelix(PZ, z1 - z0, R1)
    hel.translate(V(0, 0, z0))
    # il profilo e' nel piano XZ che contiene l'inizio dell'elica (R1, 0, z0): lo sposto all'inizio vero
    sw = Part.Wire(hel).makePipeShell([w], True, True)
    vani = sw
    for k in range(1, Z1):
        c = sw.copy()
        c.rotate(V(0, 0, 0), V(0, 0, 1), 360.0 * k / Z1)
        vani = vani.fuse(c)
    return vani


def vite():
    w = Part.read(os.path.join(V9, 'vite_v9_z6_m1.25_6002_6900_foro10.step')).Solids[0]
    loc = lambda x: x + 18.0
    # spalla v9 36..38 -> Ø15; spalla nuova Ø18 a 29,3..31,3 (come v10)
    w = w.cut(Part.makeCylinder(9.5, 2.0, V(0, 0, loc(36.0))).cut(Part.makeCylinder(7.5, 2.0, V(0, 0, loc(36.0)))))
    w = w.fuse(Part.makeCylinder(9.0, SPALLA_V[1] - SPALLA_V[0], V(0, 0, loc(SPALLA_V[0]))))
    # foro a D (come v10)
    seg = Part.makeCylinder(5.0, 25.0, V(0, 0, 40.0)).common(Part.makeBox(10, 10, 25, V(-5, D_PIANO, 40.0)))
    w = w.fuse(seg)
    # estremi per le ghiere: lato -X Ø9 oltre il filetto M10 (la ghiera KM0 passa), lato motore Ø14 oltre M15x1
    w = w.cut(Part.makeCylinder(6.0, KM0[0] - (-47.0), V(0, 0, loc(-47.0))).cut(Part.makeCylinder(4.5, 40, V(0, 0, loc(-48.0)))))
    w = w.cut(Part.makeCylinder(8.0, 47.0 - KM02[1], V(0, 0, loc(KM02[1]))).cut(Part.makeCylinder(7.0, 40, V(0, 0, loc(KM02[1])))))
    # filetto: via i denti v9 (sx 1,884), grezzo con le uscite a 45 gradi, 6 vani nuovi con sx1 1,903
    w = w.cut(Part.makeCylinder(8.5, 36.0, V(0, 0, 0)).cut(Part.makeCylinder(RR, 36.0, V(0, 0, 0))))
    pf = [(RR, 0.0), (RT, RT - RR), (RT, 36.0 - (RT - RR)), (RR, 36.0)]
    pts = [V(r, 0, z) for r, z in pf] + [V(0, 0, 36.0), V(0, 0, 0.0), V(RR, 0, 0.0)]
    grezzo = Part.Face(Part.makePolygon(pts)).revolve(V(0, 0, 0), V(0, 0, 1), 360)
    vani = _vani(-PZ / 2, 36.0 + PZ / 2).common(Part.makeCylinder(RT + 0.7, 36.0, V(0, 0, 0)))
    w = w.fuse(grezzo.cut(vani))
    w = pulito(w, 'vite')
    m = Matrix()
    m.rotateY(math.pi / 2)
    g = w.copy()
    g.transformShape(m)
    g.translate(V(-18.0, A, 0))
    bb = g.BoundBox
    print('vite v11: x %.2f..%.2f  vol %.0f mm3 = %.0f g' % (bb.XMin, bb.XMax, w.Volume, w.Volume * 7.85e-3))
    esporta(w, 'ASM-STZ-RV11-01_vite_z6_m1.25.step')
    return g, w


def misura_sx(w):
    """spessore assiale del dente sul primitivo, sulla sezione assiale della vite (piano y = 0 locale): punti dove la
    retta r = R1 incontra i bordi della sezione."""
    sec = w.slice(V(0, 1, 0), 0.0)
    linea = Part.makeLine(V(R1, 0, 6.0), V(R1, 0, 30.0))
    pts = []
    for wi in sec:
        for e in wi.Edges:
            d, p, _ = e.distToShape(linea)
            if d < 1e-6:
                for pp in p:
                    pts.append(round(pp[0].z, 4))
    pts = sorted(set(pts))
    lungh = [pts[i + 1] - pts[i] for i in range(len(pts) - 1)]
    denti = [l for l in lungh if abs(l - SX1) < 0.3]
    vani = [l for l in lungh if abs(l - (PX - SX1)) < 0.3]
    print('  misura sul primitivo: denti %s  vani %s' % (['%.3f' % l for l in denti[:3]], ['%.3f' % l for l in vani[:3]]))
    return denti


# ================================================================== alberi
def cava_A(b, r_fondo, za, zb):
    """cava per linguetta forma A (testate tonde, fresa a dito), verso +Y."""
    L = zb - za
    corpo = Part.makeBox(b, 20, L - b, V(-b / 2, r_fondo, za + b / 2))
    t0 = Part.makeCylinder(b / 2, 20, V(0, r_fondo, za + b / 2), V(0, 1, 0))
    t1 = Part.makeCylinder(b / 2, 20, V(0, r_fondo, zb - b / 2), V(0, 1, 0))
    return corpo.fuse(t0).fuse(t1)


def _comune_albero(s):
    du, z0u, z1u = USCITA
    b, h, t1, za, zb = CHIAV_U
    s = s.cut(cava_A(b, du / 2 - t1, za, zb))
    g0, g1, dg = GOLA471_17
    s = s.cut(anello_z(dg / 2, 9.0, g0, g1))
    return s


def albero_v1():
    du, z0u, z1u = USCITA
    prof = [(0, z0u), (du / 2 - 0.5, z0u), (du / 2, z0u + 0.5), (du / 2, z1u), (8.5, z1u), (8.5, Z_SPALLA),
            (10.0, Z_SPALLA), (10.0, FLANGIA[1]), (FLANGIA[0] / 2 - 0.5, FLANGIA[1]), (FLANGIA[0] / 2, FLANGIA[1] + 0.5),
            (FLANGIA[0] / 2, FLANGIA[2] - 0.5), (FLANGIA[0] / 2 - 0.5, FLANGIA[2]), (10.0, FLANGIA[2]), (10.0, Z6002R[0]),
            (7.5, Z6002R[0]), (7.5, Z6002R[1] - 0.5), (7.0, Z6002R[1]), (0, Z6002R[1])]
    s = rivoluzione(prof)
    s = s.cut(anello_z(10.0, 22.0, FLANGIA[1] - 1, -2.0))
    s = _comune_albero(s)
    for ang in VITI_ANG:
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(1.65, FLANGIA[2] - 9.0, FLANGIA[2] + 1, x, y))
    for ang in SPINE_ANG:
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(2.0, FLANGIA[2] - 8.0, FLANGIA[2] + 1, x, y))
    s = pulito(s, 'albero V1')
    print('albero V1: %.0f g 42CrMo4' % (s.Volume * 7.85e-3))
    esporta(s, 'ASM-STZ-RV11-03_albero_V1_flangia.step')
    return s


def albero_v2():
    du, z0u, z1u = USCITA
    r2 = ALB_V2 / 2
    prof = [(0, z0u), (du / 2 - 0.5, z0u), (du / 2, z0u + 0.5), (du / 2, z1u), (8.5, z1u), (8.5, Z_SPALLA),
            (r2, Z_SPALLA), (r2, MOZZO_V2[1]), (10.0, MOZZO_V2[1]), (10.0, Z6002R[0]), (7.5, Z6002R[0]),
            (7.5, Z6002R[1] - 0.5), (7.0, Z6002R[1]), (0, Z6002R[1])]
    s = rivoluzione(prof)
    s = _comune_albero(s)
    b, h, t1, za, zb = CHIAV_V2
    s = s.cut(cava_A(b, r2 - t1, za, zb))
    s = pulito(s, 'albero V2')
    print('albero V2: %.0f g 42CrMo4' % (s.Volume * 7.85e-3))
    esporta(s, 'ASM-STZ-RV11-05_albero_V2.step')
    return s


# ================================================================== vasca
def _raccorda_verticali(s, punti_xy, r=4.0, tol=0.05):
    ed = []
    for e in s.Edges:
        p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
        if abs(p0.x - p1.x) > tol or abs(p0.y - p1.y) > tol or abs(p0.z - p1.z) < 1.0:
            continue
        for x, y in punti_xy:
            if abs(p0.x - x) < tol and abs(p0.y - y) < tol:
                ed.append(e)
    return s.makeFillet(r, ed) if ed else s


def vasca():
    c = Part.read(os.path.join(V9, 'case_v9d_vasca_6082.step')).Solids[0]
    y0, y1 = Y_INT
    c = c.fuse(Part.makeBox(X_PARETE_M + 40.5, y1 - y0 + 5.5, ZT - ZF, V(-40.5, y0 - 5.0, ZF)))
    c = c.fuse(Part.makeBox(36.5 - X_PARETE_P, y1 - y0 + 5.5, ZT - ZF, V(X_PARETE_P, y0 - 5.0, ZF)))
    c = c.cut(cil_z(R_TASCA, ZF, ZT + 1))
    c = pulito(c, 'vasca riempita')
    c = _raccorda_verticali(c, [(X_PARETE_M, y0), (X_PARETE_M, y1), (X_PARETE_P, y0), (X_PARETE_P, y1)])
    # pareti di testa: riempio le sedi v9 (pieno attorno all'asse vite) e rifaccio quelle v11
    c = c.fuse(cil_x(17.0, -X_FACCIA, X_PARETE_M))
    c = c.fuse(cil_x(17.0, X_PARETE_P, X_FACCIA))
    c = c.cut(cil_z(R_TASCA, ZF, ZT + 1))                       # la tasca della ruota resta quella v9d
    c = c.cut(cil_x(13.0, -X_FACCIA - 1, X7000[1]))                # 7000AC Ø26 K6/J6 dalla faccia -X
    c = c.cut(cil_x(8.5, X7000[1] - 0.01, X_PARETE_M + 0.01))      # passaggio Ø17 nella spalla
    c = c.cut(cil_x(16.0, X7002[0], X_FACCIA + 1))                 # 7002AC Ø32 dalla faccia motore
    c = c.cut(cil_x(12.0, X_PARETE_P - 0.01, X7002[0] + 0.01))     # passaggio Ø24 nella spalla (spalla Ø18 della vite)
    for y, z in M4_ASSI:
        c = c.cut(cil_x(2.25, X_PARETE_P - 1, X_FACCIA + 1, y, z))
        c = c.cut(cil_x(LAMATURA_M4[0] / 2, X_PARETE_P - 1, X_PARETE_P + LAMATURA_M4[1], y, z))
    # fondo: via bossolo e sedi v9/v10, bossolo Ø48 nuovo, sede 6203 Ø40 passante dal basso, gola DIN 472-40, labbro Ø34
    c = c.fuse(cil_z(BOSS[0] / 2, ZB, BOSS[1]))
    c = c.cut(cil_z(20.0, ZB - 1, Z6203[1]))
    g0, g1, dg = GOLA472_40
    c = c.cut(anello_z(19.9, dg / 2, g0, g1))
    c = c.cut(cil_z(LABBRO_D / 2, Z6203[1] - 0.01, BOSS[1] + 0.01))
    c = pulito(c, 'vasca')
    print('vasca v11: %.0f g 6082, facce %d' % (c.Volume * 2.7e-3, len(c.Faces)))
    esporta(c, 'ASM-STZ-RV11-06_vasca_6082.step')
    return c


def coperchio():
    k = Part.read(os.path.join(V9, 'case_v9e_coperchio_piatto_6082.step')).Solids[0]
    k = k.cut(cil_z(SEDE_COP[0] / 2, ZT - 0.01, ZT + SEDE_COP[1]))
    k = pulito(k, 'coperchio')
    print('coperchio v11: %.0f g' % (k.Volume * 2.7e-3))
    esporta(k, 'ASM-STZ-RV11-07_coperchio_6082.step')
    return k


# ================================================================== ruote: GREZZI prima della dentatura
RO, RK = 78.5 / 2, A - 77.5 / 2


def _gola(s):
    t = Part.Face(Part.Wire(Part.Circle(V(A, 0, 0), V(0, 1, 0), RK).toShape())).revolve(V(0, 0, 0), V(0, 0, 1), 360)
    return s.cut(t)


def grezzo_v1():
    s = rivoluzione([(30.0, -7.0), (RO, -7.0), (RO, 7.0), (24.0, 7.0), (24.0, 3.0), (30.0, 3.0)])
    s = _gola(s)
    for ang in VITI_ANG:
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(2.25, 2.0, 8.0, x, y))
    for ang in SPINE_ANG:
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(2.0, 2.0, 8.0, x, y))
    s = pulito(s, 'anello V1')
    print('anello V1 (grezzo): %.0f g CuAl10Fe5Ni5 (7,6)' % (s.Volume * 7.6e-3))
    esporta(s, 'ASM-STZ-RV11-02_anello_V1_grezzo_prima_dentatura.step')
    return s


def grezzo_v2():
    z0, z1 = MOZZO_V2
    s = rivoluzione([(0.0, z0), (10.5, z0), (10.5, -7.0), (16.0, -7.0), (16.0, -4.0), (30.0, -4.0), (30.0, -7.0), (RO, -7.0),
                     (RO, 7.0), (30.0, 7.0), (30.0, 4.0), (16.0, 4.0), (16.0, z1), (0.0, z1)])
    s = _gola(s)
    s = s.cut(cil_z(9.0, z0 - 1, z1 + 1))
    s = s.cut(Part.makeBox(6.0, 9.0 + 2.8, z1 - z0 + 2, V(-3.0, 0, z0 - 1)))
    s = pulito(s, 'ruota V2')
    print('ruota V2 (grezzo): %.0f g CuAl10Fe5Ni5 (7,6)' % (s.Volume * 7.6e-3))
    esporta(s, 'ASM-STZ-RV11-04_ruota_V2_grezzo_prima_dentatura.step')
    return s


# ================================================================== controlli
def cusc_x(d, D, x0, x1):
    return cil_x(D / 2, x0, x1).cut(cil_x(d / 2, x0 - 1, x1 + 1))


def controlli(pz):
    print('\ncontrolli (interferenze mm3, distanze minime mm):')
    coppie = [('vasca', 'vite'), ('vasca', 'albero V1'), ('vasca', 'albero V2'), ('coperchio', 'albero V1'), ('coperchio', 'albero V2'),
              ('vasca', '7000AC'), ('vasca', '7002AC'), ('vasca', '6203'), ('coperchio', '6002 ruota'),
              ('vite', '7000AC'), ('vite', '7002AC'), ('albero V1', '6203'), ('albero V1', '6002 ruota'),
              ('albero V2', '6203'), ('albero V2', '6002 ruota'), ('vasca', 'coperchio'), ('anello V1', 'albero V1'),
              ('ruota V2', 'albero V2'), ('anello V1', 'vasca'), ('ruota V2', 'vasca'), ('anello V1', 'coperchio'),
              ('ruota V2', 'coperchio'), ('ruota V2', '6203'), ('anello V1', '6203'), ('ruota V2', '6002 ruota'),
              ('anello V1', 'vite'), ('ruota V2', 'vite')]
    for a, b in coppie:
        v = pz[a].common(pz[b]).Volume
        dmin = pz[a].distToShape(pz[b])[0]
        print('  %-10s ^ %-12s  inters %8.3f   dist %.3f' % (a, b, v, dmin))
    for nome, x, r in (('7000AC', X7000[1], 13.0), ('7002AC', X7002[0], 16.0)):
        print('  sede %-7s: legamento alla tasca R%.0f = %.2f' % (nome, R_TASCA, math.hypot(x, A - r) - R_TASCA))
    print('  campata vite (centri): %.1f mm (v10 64,7)' % ((X7002[0] + X7002[1]) / 2 - (X7000[0] + X7000[1]) / 2))


if __name__ == '__main__' or True:
    pz = {}
    pz['vite'], wl = vite()
    misura_sx(wl)
    pz['albero V1'] = albero_v1()
    pz['albero V2'] = albero_v2()
    pz['vasca'] = vasca()
    pz['coperchio'] = coperchio()
    pz['anello V1'] = grezzo_v1()
    pz['ruota V2'] = grezzo_v2()
    pz['7000AC'] = cusc_x(10, 26, *X7000)
    pz['7002AC'] = cusc_x(15, 32, *X7002)
    pz['6203'] = anello_z(8.5, 20.0, *Z6203)
    pz['6002 ruota'] = anello_z(7.5, 16.0, *Z6002R)
    controlli(pz)
    for n in ('vasca', 'vite', '7000AC', '7002AC', '6203', '6002 ruota', 'coperchio', 'albero V1', 'albero V2', 'anello V1', 'ruota V2'):
        pz[n].exportBrep(os.path.join(OUT, '_' + n.replace(' ', '_') + '.brep'))
