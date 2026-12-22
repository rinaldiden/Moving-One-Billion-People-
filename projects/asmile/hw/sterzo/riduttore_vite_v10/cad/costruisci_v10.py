"""Riduttore sterzo v10 (22/12/2026) — geometria FUORI da Fusion (FreeCAD/OCC, processo che si può uccidere:
METODO-FUSION «da provare», 38 documenti aperti in Fusion e il doc del riduttore pesa 69 MB di denti).
Parte dai pezzi v9 di Daniele (STEP in ../../riduttore_vite_v9/step) e li modifica nei punti decisi il 22/12:
  vite   : 6002 bloccato nei due versi (spalla Ø18 + DIN 471/472), 6900 flottante più dentro, foro motore a D scorrevole
  vasca  : pareti di testa avvicinate alla ruota (campata 79,5 -> 64,7), 6003 sotto (uscita Ø16), sedi nuove
  albero : V1 con flangia per l'anello, V2 liscio per la ruota in un pezzo; uscita Ø16 chiavetta 5x5
  ruota  : V1 anello CuAl10Fe5Ni5 + labbro; V2 ruota CuAl10Fe5Ni5 in un pezzo, mozzo Ø32 (stadio a parte: ruote_v10.py)
Sistema globale (mm, come il generatore Fusion): asse ruota = Z per l'origine, asse vite = X a y = A, z = 0, motore a +X.
Uso: freecadcmd -c "exec(open('costruisci_v10.py').read())"   (dalla cartella cad/)
"""
import math
import os
import Part
from FreeCAD import Vector as V, Matrix

QUI = os.path.abspath('.')
V9 = os.path.normpath(os.path.join(QUI, '..', '..', 'riduttore_vite_v9', 'step'))
OUT = os.path.join(QUI, 'step')
os.makedirs(OUT, exist_ok=True)

A = (13.1 + 60 * 1.25) / 2                     # 44,05
# ---- vite (x globale)
X6900 = (-31.9, -25.9)                         # 6900 flottante (10x22x6): seat a 1,9 dalla tasca R40 della ruota
LABBRO_M = (-25.4, -24.4)                      # labbro Ø17 nella vasca: 0,5 di corsa libera all'anello esterno
X6002 = (31.3, 40.3)                           # 6002 fisso (15x32x9)
SPALLA_V = (29.3, 31.3)                        # spalla Ø18 sulla vite
GOLA471_15 = (40.3, 41.4, 14.3)                # DIN 471 15x1: gola larga 1,1, Ø fondo 14,3
GOLA472_32 = (40.3, 41.6, 33.7)                # DIN 472 32x1,2: gola larga 1,3, Ø fondo 33,7
GOLE471_10 = [(-25.9, -24.8), (-33.0, -31.9)]  # DIN 471 10x1 ai due lati del 6900: Ø fondo 9,6
D_PIANO = 3.53                                 # foro a D: piano a 3,53 dall'asse (albero Flipsky 8,5 -> 8,53 +0,05/+0,02)
X_PARETE_P = 29.3                              # faccia interna parete motore (v9: 35,5)
X_PARETE_M = -24.4                             # faccia interna parete -X (v9: -39,5)
SVASO_M4 = (8.0, 3.7)                          # lamatura teste M4 DIN 7984 (h 2,8) nella faccia interna
# ---- albero ruota (z globale)
Z6003 = (-18.5, -8.5)                          # 6003 (17x35x10) sotto, appoggio in battuta sulla vasca
Z6002R = (17.0, 26.0)                          # 6002 sopra nel coperchio v9e (invariato)
USCITA = (16.0, -56.5, -19.0)                  # Ø16 h6, sporge 32 sotto la vasca (-24,5)
CHIAV_U = (5.0, 5.0, 3.0, -54.5, -26.5)        # DIN 6885 A 5x5 l28: b, h, t1, z0, z1
FLANGIA = (60.0, -6.5, 3.0)                    # V1: flangia Ø60 g6 dentro l'anello
PCD = 54.0
VITI_ANG = [0, 60, 120, 180, 240, 300]         # 6 M4
SPINE_ANG = [30, 210]                          # 2 spine Ø4
ALB_V2 = 18.0                                  # V2: Ø18 m6 sotto la ruota
CHIAV_V2 = (6.0, 6.0, 3.5, -8.0, 8.0)          # DIN 6885 B 6x6 l16 (testa piana)
# ---- vasca
ZB, ZF, ZT = -24.5, -19.5, 20.0
Y_INT = (20.0, A + 23.1)                       # interno del rettangolo vite (v9)
R_TASCA = 40.0
BOSS = (43.0, -8.5)                            # bossolo 6003 Ø43 fino a z -8,5 (v9: Ø40 fino a -8)
FORO_SOTTO = 24.0
M4_ASSI = [(A + s1 * 22 / math.sqrt(2), s2 * 22 / math.sqrt(2)) for s1 in (1, -1) for s2 in (1, -1)]


def cil_x(r, x0, x1, y=A, z=0.0):
    return Part.makeCylinder(r, x1 - x0, V(x0, y, z), V(1, 0, 0))


def cil_z(r, z0, z1, x=0.0, y=0.0):
    return Part.makeCylinder(r, z1 - z0, V(x, y, z0), V(0, 0, 1))


def anello_z(ri, re, z0, z1):
    return cil_z(re, z0, z1).cut(cil_z(ri, z0 - 1, z1 + 1))


def rivoluzione(profilo_rz):
    """profilo chiuso (r, z) attorno a Z."""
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
    print('  STEP %-48s %.1f cm3' % (nome, s.Volume / 1000))
    return p


# ================================================================== vite
def vite():
    w = Part.read(os.path.join(V9, 'vite_v9_z6_m1.25_6002_6900_foro10.step')).Solids[0]
    loc = lambda x: x + 18.0                       # z locale = x globale + 18 (filetto locale 0..36)
    # spalla vecchia 36..38 -> Ø15; spalla nuova 29,3..31,3 Ø18
    w = w.cut(Part.makeCylinder(9.5, 2.0, V(0, 0, loc(36.0))).cut(Part.makeCylinder(7.5, 2.0, V(0, 0, loc(36.0)))))
    w = w.fuse(Part.makeCylinder(9.0, SPALLA_V[1] - SPALLA_V[0], V(0, 0, loc(SPALLA_V[0]))))
    # gola DIN 471 15
    g0, g1, dg = GOLA471_15
    w = w.cut(Part.makeCylinder(8.0, g1 - g0, V(0, 0, loc(g0))).cut(Part.makeCylinder(dg / 2, g1 - g0, V(0, 0, loc(g0)))))
    # gole DIN 471 10 ai lati del 6900
    for a, b in GOLE471_10:
        w = w.cut(Part.makeCylinder(5.5, b - a, V(0, 0, loc(a))).cut(Part.makeCylinder(4.8, b - a, V(0, 0, loc(a)))))
    # foro a D: riempio il segmento oltre il piano (foro tondo Ø10 da 40 a 65 locale)
    seg = Part.makeCylinder(5.0, 25.0, V(0, 0, 40.0)).common(Part.makeBox(10, 10, 25, V(-5, D_PIANO, 40.0)))
    w = w.fuse(seg)
    w = pulito(w, 'vite')
    m = Matrix()                                   # locale -> globale: z locale -> x globale, a y = A
    m.rotateY(math.pi / 2)
    g = w.copy()
    g.transformShape(m)
    g.translate(V(-18.0, A, 0))
    bb = g.BoundBox
    print('vite v10: x %.2f..%.2f  y %.2f..%.2f  vol %.0f mm3 = %.0f g' % (bb.XMin, bb.XMax, bb.YMin, bb.YMax, w.Volume, w.Volume * 7.85e-3))
    esporta(w, 'ASM-STZ-RV10-01_vite_z6_m1.25.step')
    return g


# ================================================================== alberi
def albero_v1():
    du, z0u, z1u = USCITA
    prof = [(0, z0u), (du / 2 - 0.5, z0u), (du / 2, z0u + 0.5), (du / 2, z1u), (8.5, z1u), (8.5, Z6003[1]),
            (10.0, Z6003[1]), (10.0, FLANGIA[1]), (FLANGIA[0] / 2 - 0.5, FLANGIA[1]), (FLANGIA[0] / 2, FLANGIA[1] + 0.5),
            (FLANGIA[0] / 2, FLANGIA[2] - 0.5), (FLANGIA[0] / 2 - 0.5, FLANGIA[2]), (10.0, FLANGIA[2]), (10.0, Z6002R[0]),
            (7.5, Z6002R[0]), (7.5, Z6002R[1] - 1.5), (7.0, Z6002R[1] - 1.0), (0, Z6002R[1] - 1.0)]
    s = rivoluzione(prof)
    s = s.cut(anello_z(10.0, 22.0, FLANGIA[1] - 1, -2.0))     # alleggerimento sotto: anima 5 (z -2..3) fra r 10 e 22
    b, h, t1, za, zb = CHIAV_U
    s = s.cut(cava_A(b, du / 2 - t1, za, zb))
    for ang in VITI_ANG:                               # M4: preforo 3,3 x 9 dalla faccia alta della flangia
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(1.65, FLANGIA[2] - 9.0, FLANGIA[2] + 1, x, y))
    for ang in SPINE_ANG:                              # spine Ø4 H7 x 8
        x, y = PCD / 2 * math.cos(math.radians(ang)), PCD / 2 * math.sin(math.radians(ang))
        s = s.cut(cil_z(2.0, FLANGIA[2] - 8.0, FLANGIA[2] + 1, x, y))
    s = pulito(s, 'albero V1')
    print('albero V1: vol %.0f mm3 = %.0f g 42CrMo4' % (s.Volume, s.Volume * 7.85e-3))
    esporta(s, 'ASM-STZ-RV10-03_albero_V1_flangia.step')
    return s


def cava_A(b, r_fondo, za, zb, ang=90.0):
    """cava per linguetta forma A (testate a semicerchio r = b/2) sull'albero, verso +Y; profondità fino a r_fondo."""
    L = zb - za
    corpo = Part.makeBox(b, 20, L - b, V(-b / 2, r_fondo, za + b / 2))
    t0 = Part.makeCylinder(b / 2, 20, V(0, r_fondo, za + b / 2), V(0, 1, 0))
    t1 = Part.makeCylinder(b / 2, 20, V(0, r_fondo, zb - b / 2), V(0, 1, 0))
    return corpo.fuse(t0).fuse(t1)


def cava_B(b, r_fondo, za, zb):
    """cava per linguetta forma B (testa piana): fresa a disco, fondo piano; testate vive verso l'esterno."""
    return Part.makeBox(b, 20, zb - za, V(-b / 2, r_fondo, za))


def albero_v2():
    du, z0u, z1u = USCITA
    r2 = ALB_V2 / 2
    prof = [(0, z0u), (du / 2 - 0.5, z0u), (du / 2, z0u + 0.5), (du / 2, z1u), (8.5, z1u), (8.5, Z6003[1]),
            (r2, Z6003[1]), (r2, 8.0), (10.0, 8.0), (10.0, Z6002R[0]), (7.5, Z6002R[0]), (7.5, Z6002R[1] - 1.5),
            (7.0, Z6002R[1] - 1.0), (0, Z6002R[1] - 1.0)]
    s = rivoluzione(prof)
    b, h, t1, za, zb = CHIAV_U
    s = s.cut(cava_A(b, du / 2 - t1, za, zb))
    b, h, t1, za, zb = CHIAV_V2
    s = s.cut(cava_B(b, r2 - t1, za, zb))
    s = pulito(s, 'albero V2')
    print('albero V2: vol %.0f mm3 = %.0f g 42CrMo4' % (s.Volume, s.Volume * 7.85e-3))
    esporta(s, 'ASM-STZ-RV10-05_albero_V2.step')
    return s


# ================================================================== vasca
def _raccorda_verticali(s, punti_xy, r=4.0, tol=0.05):
    """raccordo R sui soli spigoli verticali passanti per i punti (x, y) dati: scelti per posizione, non a caso."""
    ed = []
    for e in s.Edges:
        p0, p1 = e.Vertexes[0].Point, e.Vertexes[-1].Point
        if abs(p0.x - p1.x) > tol or abs(p0.y - p1.y) > tol or abs(p0.z - p1.z) < 1.0:
            continue
        for x, y in punti_xy:
            if abs(p0.x - x) < tol and abs(p0.y - y) < tol:
                ed.append(e)
    if not ed:
        print('  nessuno spigolo da raccordare in', punti_xy)
        return s
    return s.makeFillet(r, ed)


def vasca():
    c = Part.read(os.path.join(V9, 'case_v9d_vasca_6082.step')).Solids[0]
    y0, y1 = Y_INT
    # pareti di testa piene fino alle facce nuove (copre i vecchi raccordi), poi tasca ruota di nuovo
    c = c.fuse(Part.makeBox(X_PARETE_M + 40.5, y1 - y0 + 5.5, ZT - ZF, V(-40.5, y0 - 5.0, ZF)))
    c = c.fuse(Part.makeBox(36.5 - X_PARETE_P, y1 - y0 + 5.5, ZT - ZF, V(X_PARETE_P, y0 - 5.0, ZF)))
    c = c.cut(cil_z(R_TASCA, ZF, ZT + 1))
    c = pulito(c, 'vasca riempita')
    c = _raccorda_verticali(c, [(X_PARETE_M, y0), (X_PARETE_M, y1), (X_PARETE_P, y0), (X_PARETE_P, y1)])
    # bossolo 6003: via 0,5 di testa al vecchio, nuovo Ø43 fino a -8,5
    c = c.cut(cil_z(BOSS[0] / 2 + 0.2, BOSS[1], -7.9))
    c = c.fuse(cil_z(BOSS[0] / 2, ZF - 0.01, BOSS[1]))
    # sedi vite
    c = c.cut(cil_x(11.0, -48.0, LABBRO_M[0]))                 # 6900 Ø22 H7 dalla faccia -X
    c = c.cut(cil_x(8.5, LABBRO_M[0] - 0.01, LABBRO_M[1] + 0.5))  # labbro Ø17
    c = c.cut(cil_x(16.0, X6002[0], 48.0))                       # 6002 Ø32 dalla faccia motore
    c = c.cut(cil_x(12.0, SPALLA_V[0] - 0.5, X6002[0] + 0.01))   # foro Ø24 nella battuta
    g0, g1, dg = GOLA472_32
    c = c.cut(cil_x(dg / 2, g0, g1))                             # gola DIN 472 32
    for y, z in M4_ASSI:                                         # M4 passanti + lamature nella faccia nuova
        c = c.cut(cil_x(2.25, X_PARETE_P - 1, 48.0, y, z))
        c = c.cut(cil_x(SVASO_M4[0] / 2, X_PARETE_P - 1, X_PARETE_P + SVASO_M4[1], y, z))
    # sedi ruota
    c = c.cut(cil_z(17.5, Z6003[0], BOSS[1] + 1))               # 6003 Ø35 J7
    c = c.cut(cil_z(FORO_SOTTO / 2, ZB - 1, Z6003[0] + 0.01))     # battuta, foro Ø24
    c = pulito(c, 'vasca')
    bb = c.BoundBox
    print('vasca v10: %.0f cm3 = %.0f g 6082, facce %d, bb x %.1f..%.1f' % (c.Volume / 1000, c.Volume * 2.7e-3, len(c.Faces), bb.XMin, bb.XMax))
    esporta(c, 'ASM-STZ-RV10-06_vasca_6082.step')
    return c


def coperchio():
    k = Part.read(os.path.join(V9, 'case_v9e_coperchio_piatto_6082.step')).Solids[0]
    esporta(k, 'ASM-STZ-RV10-07_coperchio_6082.step')
    return k


# ================================================================== cuscinetti e controlli
def cusc_x(d, D, x0, x1):
    return cil_x(D / 2, x0, x1).cut(cil_x(d / 2, x0 - 1, x1 + 1))


def cusc_z(d, D, z0, z1):
    return anello_z(d / 2, D / 2, z0, z1)


def controlli(pz):
    print('\ncontrolli (interferenze in mm3, distanze minime in mm):')
    coppie = [('vasca', 'vite'), ('vasca', 'albero V1'), ('vasca', 'albero V2'), ('coperchio', 'albero V1'),
              ('vasca', '6900'), ('vasca', '6002 vite'), ('vasca', '6003'), ('coperchio', '6002 ruota'),
              ('vite', '6900'), ('vite', '6002 vite'), ('albero V1', '6003'), ('albero V1', '6002 ruota'),
              ('albero V2', '6003'), ('albero V2', '6002 ruota'), ('vasca', 'coperchio'), ('anello V1', 'albero V1'),
              ('ruota V2', 'albero V2'), ('anello V1', 'vasca'), ('ruota V2', 'vasca'), ('anello V1', 'coperchio'), ('ruota V2', 'coperchio'),
              ('anello V1', '6003'), ('ruota V2', '6003'), ('anello V1', 'vite'), ('ruota V2', 'vite')]
    for a, b in coppie:
        if a not in pz or b not in pz:
            continue
        v = pz[a].common(pz[b]).Volume
        dmin = pz[a].distToShape(pz[b])[0]
        print('  %-10s ^ %-12s  inters %8.3f   dist %.3f' % (a, b, v, dmin))
    # legamento fra sede cuscinetto e tasca della ruota
    for nome, x, r in (('6900', X6900[1], 11.0), ('6002 vite', X6002[0], 16.0)):
        print('  sede %-9s: punto più vicino all\'asse ruota r = %.2f (tasca R%.0f -> legamento %.2f)' % (
            nome, math.hypot(x, A - r), R_TASCA, math.hypot(x, A - r) - R_TASCA))
    print('  campata vite: %.1f mm (v9: 86,5)' % ((X6002[0] + X6002[1]) / 2 - (X6900[0] + X6900[1]) / 2))


# ================================================================== ruote: GREZZI prima della dentatura (i denti li taglia il creatore)
RO, RK = 78.5 / 2, A - 77.5 / 2                # esterno Ø78,5 h11, raggio di gola 5,30 sull'interasse


def _gola(s):
    toro = Part.Face(Part.Wire(Part.Circle(V(A, 0, 0), V(0, 1, 0), RK).toShape()))
    t = toro.revolve(V(0, 0, 0), V(0, 0, 1), 360)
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
    print('anello V1 (grezzo): %.1f cm3 = %.0f g CuAl10Fe5Ni5 (7,6)' % (s.Volume / 1000, s.Volume * 7.6e-3))
    esporta(s, 'ASM-STZ-RV10-02_anello_V1_grezzo_prima_dentatura.step')
    return s


def grezzo_v2():
    s = rivoluzione([(0.0, -8.5), (10.5, -8.5), (10.5, -7.0), (16.0, -7.0), (16.0, -3.0), (30.0, -3.0), (30.0, -7.0), (RO, -7.0),
                     (RO, 7.0), (30.0, 7.0), (30.0, 3.0), (16.0, 3.0), (16.0, 8.0), (0.0, 8.0)])
    s = _gola(s)
    s = s.cut(cil_z(9.0, -10, 10))
    s = s.cut(Part.makeBox(6.0, 9.0 + 2.8, 20, V(-3.0, 0, -10)))      # cava 6, t2 2,8 -> 20,8
    s = pulito(s, 'ruota V2')
    print('ruota V2 (grezzo): %.1f cm3 = %.0f g CuAl10Fe5Ni5 (7,6)' % (s.Volume / 1000, s.Volume * 7.6e-3))
    esporta(s, 'ASM-STZ-RV10-04_ruota_V2_grezzo_prima_dentatura.step')
    return s


if __name__ == '__main__' or True:
    pz = {}
    pz['vite'] = vite()
    pz['albero V1'] = albero_v1()
    pz['albero V2'] = albero_v2()
    pz['vasca'] = vasca()
    pz['coperchio'] = coperchio()
    pz['anello V1'] = grezzo_v1()
    pz['ruota V2'] = grezzo_v2()
    pz['6900'] = cusc_x(10, 22, *X6900)
    pz['6002 vite'] = cusc_x(15, 32, *X6002)
    pz['6003'] = cusc_z(17, 35, *Z6003)
    pz['6002 ruota'] = cusc_z(15, 32, *Z6002R)
    controlli(pz)
    for n in ('vasca', 'vite', '6900', '6002 vite', '6003', '6002 ruota'):
        pz[n].exportBrep(os.path.join(OUT, '_' + n.replace(' ', '_') + '.brep'))
