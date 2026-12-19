"""Tavole quotate di vasca v9d, coperchio v9e e albero v9e (per Xometry e officine CNC).
Le viste sono SEZIONI calcolate dagli STEP veri (OpenCascade, pacchetto cadquery-ocp), disegnate in scala 1:1 su A3;
le quote sono scritte dai numeri misurati sugli STEP (fori: tabella coordinate dall'asse ruota).
Lancio: <venv con cadquery-ocp e matplotlib>/bin/python disegni_pezzi.py"""
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from OCP.STEPControl import STEPControl_Reader
from OCP.gp import gp_Pln, gp_Pnt, gp_Dir
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopoDS import TopoDS
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.GCPnts import GCPnts_QuasiUniformDeflection

D = os.path.dirname(os.path.abspath(__file__))
STEP = os.path.join(D, '..', 'step')
A = 44.05                       # interasse: asse vite a y 44,05, z 0
DATA = '18/12/2026'


def carica(nome):
    r = STEPControl_Reader(); r.ReadFile(os.path.join(STEP, nome)); r.TransferRoots(); return r.OneShape()


def sezione(s, asse, val):
    n = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[asse]
    o = [0.0, 0.0, 0.0]; o['xyz'.index(asse)] = val
    sec = BRepAlgoAPI_Section(s, gp_Pln(gp_Pnt(*o), gp_Dir(*n))); sec.Build()
    out, ex = [], TopExp_Explorer(sec.Shape(), TopAbs_EDGE)
    while ex.More():
        c = BRepAdaptor_Curve(TopoDS.Edge(ex.Current()))
        d = GCPnts_QuasiUniformDeflection(c, 0.02)
        out.append([(d.Value(i).X(), d.Value(i).Y(), d.Value(i).Z()) for i in range(1, d.NbPoints() + 1)])
        ex.Next()
    return out


def disegna(ax, segs, f, lw=0.9, c='k', ls='-'):
    for e in segs:
        pts = [f(*p) for p in e]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=lw, c=c, ls=ls, solid_capstyle='round')


def foglio(tit, sotto, n, tot):
    fig = plt.figure(figsize=(16.54, 11.69))                 # A3 orizzontale
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.set_aspect('equal'); ax.axis('off')
    ax.add_patch(plt.Rectangle((5, 5), 410, 287, fill=False, lw=1.0))
    ax.add_patch(plt.Rectangle((255, 5), 160, 32, fill=False, lw=0.8))
    ax.text(259, 30, tit, fontsize=11, weight='bold')
    for i, r in enumerate(sotto):
        ax.text(259, 24 - 4.2 * i, r, fontsize=6.6)
    ax.text(410, 8, 'tav. %d/%d' % (n, tot), fontsize=7, ha='right')
    return fig, ax


def quota(ax, p1, p2, txt, off, oriz=True, fs=6.5):
    (x1, y1), (x2, y2) = p1, p2
    if oriz:
        y = max(y1, y2) + off if off > 0 else min(y1, y2) + off
        ax.plot([x1, x1], [y1, y + (0.8 if off > 0 else -0.8)], lw=0.35, c='k')
        ax.plot([x2, x2], [y2, y + (0.8 if off > 0 else -0.8)], lw=0.35, c='k')
        ax.annotate('', (x1, y), (x2, y), arrowprops=dict(arrowstyle='<|-|>', lw=0.5, mutation_scale=5, color='k'))
        ax.text((x1 + x2) / 2, y + 0.6, txt, ha='center', va='bottom', fontsize=fs)
    else:
        x = max(x1, x2) + off if off > 0 else min(x1, x2) + off
        ax.plot([x1, x + (0.8 if off > 0 else -0.8)], [y1, y1], lw=0.35, c='k')
        ax.plot([x2, x + (0.8 if off > 0 else -0.8)], [y2, y2], lw=0.35, c='k')
        ax.annotate('', (x, y1), (x, y2), arrowprops=dict(arrowstyle='<|-|>', lw=0.5, mutation_scale=5, color='k'))
        ax.text(x - 0.8, (y1 + y2) / 2, txt, ha='right', va='center', fontsize=fs, rotation=90)


def richiamo(ax, p, q, txt, fs=6.3, ha='left'):
    ax.annotate(txt, p, q, fontsize=fs, ha=ha, va='center',
                arrowprops=dict(arrowstyle='-|>', lw=0.4, mutation_scale=5, color='k', shrinkA=0, shrinkB=0))


def assi(ax, x0, x1, y0, y1):
    ax.plot([x0, x1], [y0, y1], lw=0.35, ls=(0, (8, 2, 1, 2)), c='0.35')


def tabella(ax, x, y, titolo, intest, righe, larg, fs=6.3, passo=3.6):
    ax.text(x, y, titolo, fontsize=7.5, weight='bold')
    cx = [x + sum(larg[:i]) for i in range(len(larg))]
    for i, h in enumerate(intest):
        ax.text(cx[i], y - passo, h, fontsize=fs, weight='bold')
    for k, r in enumerate(righe):
        for i, v in enumerate(r):
            ax.text(cx[i], y - passo * (k + 2), v, fontsize=fs)
    return y - passo * (len(righe) + 2)


# -------------------------------------------------------------------- fori (misurati sugli STEP)
M3 = [(0.0, -42.5), (30.05, -30.05), (-45.0, 25.0), (45.0, 25.0), (-30.0, 69.65), (0.0, 69.65)]
SPINE = [(-30.05, -30.05), (30.0, 69.65)]
M5 = [(41.5, 25.0), (41.5, 63.0), (-43.5, 25.0), (-43.5, 63.0)]
M4 = [(28.49, 15.56), (28.49, -15.56), (59.61, 15.56), (59.61, -15.56)]        # (y, z) nella parete +X
ENC = [(25.05, 0.0), (63.05, 0.0)]                                               # (y, z) nella faccia -X


def tavola_vasca(pdf_path):
    s = carica('case_v9d_vasca_6082.step')
    fig, ax = foglio('VASCA RIDUTTORE v9d - alluminio 6082-T6 (o 6061-T6)',
                     ['Housing, aluminium 6082-T6 / 6061-T6. Quantita\' 1 (e 2). Scala 1:1. Quote in mm.',
                      'Tolleranze generali ISO 2768-m. Sedi cuscinetti H7, Ra 1,6. Nessun trattamento superficiale, spigoli smussati.',
                      'Raccordi interni verticali R4 (fresa Ø8), esterni R6 e R4 come da modello 3D.',
                      'Origine: asse ruota (x 0, y 0), piano z 0 = asse vite. Modello 3D: case_v9d_vasca_6082.step',
                      'Asmile - Moving One Billion People - Daniele Rinaldi, Tirano (SO) - ' + DATA], 1, 3)
    # --- pianta: sezione a z 18 (sotto il bordo: si vedono fori M3 e spine), centro asse ruota in (90, 170)
    cx, cy = 90.0, 170.0
    P = lambda x, y, z: (cx + x, cy + y)
    disegna(ax, sezione(s, 'z', 18.0), P)
    for x, y in M5:
        ax.add_patch(Circle(P(x, y, 0), 2.5, fill=False, lw=0.5, ls='--'))          # M5 da sotto (nascosti)
    ax.add_patch(Circle(P(0, 0, 0), 16, fill=False, lw=0.5, ls='--'))                 # sede 6002 ruota (sul fondo)
    ax.add_patch(Circle(P(0, 0, 0), 10, fill=False, lw=0.5, ls='--'))
    assi(ax, cx - 55, cx + 55, cy, cy); assi(ax, cx, cx, cy - 52, cy + 78)
    assi(ax, cx - 55, cx + 55, cy + A, cy + A)
    ax.text(cx - 54, cy + 81, 'PIANTA (sezione a z 18) - TOP VIEW', fontsize=7.5, weight='bold')
    quota(ax, P(-47.5, 72.15, 0), P(47.5, 72.15, 0), '95', 5)
    quota(ax, P(-47.5, -45, 0), P(-47.5, 72.15, 0), '117,15', -6, oriz=False)
    quota(ax, P(-47.5, 0, 0), P(-47.5, 44.05, 0), '44,05 (asse vite)', -16, oriz=False)
    quota(ax, P(47.5, 15, 0), P(47.5, 72.15, 0), '57,15', 5, oriz=False)
    richiamo(ax, P(-31.8, -31.8, 0), (cx - 62, cy - 52), 'R45 esterno, R40 interno\n(parete 5)', ha='left')
    richiamo(ax, P(0, -16, 0), (cx + 8, cy - 60), 'sede 6002 Ø32 H7 sul fondo (vedi B-B)')
    for i, (x, y) in enumerate(M3):
        ax.text(*P(x + 2.0, y + 2.0, 0), 'F%d' % (i + 1), fontsize=5.8, color='b')
    for i, (x, y) in enumerate(SPINE):
        ax.text(*P(x - 7.0, y - 5.0, 0), 'S%d' % (i + 1), fontsize=5.8, color='b')
    for i, (x, y) in enumerate(M5):
        ax.text(*P(x + (-2 if x > 0 else 3), y - 6.5, 0), 'B%d' % (i + 1), fontsize=5.8, color='b')
    ax.text(*P(-38, 50, 0), 'parete 8', fontsize=6, rotation=90)
    ax.text(*P(36, 50, 0), 'parete 12', fontsize=6, rotation=90)
    ax.text(*P(-20, 61.5, 0), 'interno y 20 ... 67,15', fontsize=6)
    # --- sezione A-A sull'asse vite (y 44,05): x orizzontale, z verticale, sotto la pianta
    ay = 70.0
    Q = lambda x, y, z: (cx + x, ay + z)
    disegna(ax, sezione(s, 'y', A), Q)
    assi(ax, cx - 55, cx + 55, ay, ay)
    ax.text(cx - 54, ay + 29, 'SEZIONE A-A (asse vite, y 44,05)', fontsize=7.5, weight='bold')
    quota(ax, Q(-47.5, 0, -24.5), Q(47.5, 0, -24.5), '95', -6)
    quota(ax, Q(38, 0, 16), Q(47.5, 0, 16), '9,5', 4)
    quota(ax, Q(35.5, 0, 12), Q(38, 0, 12), '2,5', 9)
    quota(ax, Q(-47.5, 0, 11), Q(-41, 0, 11), '6,5', 9)
    quota(ax, Q(47.5, 0, -24.5), Q(47.5, 0, 20), '44,5', 6, oriz=False)
    quota(ax, Q(47.5, 0, -24.5), Q(47.5, 0, -19.5), '5', 14, oriz=False)
    richiamo(ax, Q(43, 0, -16), (cx + 58, ay - 30), 'Ø32 H7 prof. 9,5\n(6002, dalla faccia +X)')
    richiamo(ax, Q(37, 0, -12), (cx + 58, ay - 19), 'Ø24 x 2,5 (scarico)')
    richiamo(ax, Q(-44, 0, -11), (cx - 64, ay - 32), 'Ø22 H7 prof. 6,5\n(6900, dalla faccia -X)', ha='left')
    richiamo(ax, Q(-40.2, 0, -8), (cx - 64, ay - 20), 'Ø16 passante', ha='left')
    # --- sezione B-B sull'asse ruota (x 0): z orizzontale, y verticale, a destra della pianta
    bx = 205.0
    R = lambda x, y, z: (bx + z, cy + y)
    disegna(ax, sezione(s, 'x', 0.0), R)
    assi(ax, bx - 30, bx + 26, cy, cy); assi(ax, bx, bx, cy - 50, cy + 76)
    ax.text(bx - 30, cy + 81, 'SEZIONE B-B (asse ruota, x 0)', fontsize=7.5, weight='bold')
    quota(ax, R(0, 72.15, -24.5), R(0, 72.15, 20), '44,5', 5)
    richiamo(ax, R(0, -16, -12.5), (bx + 14, cy - 38), 'Ø32 H7 prof. 9\n(6002 ruota, dall\'interno)')
    richiamo(ax, R(0, -10, -21), (bx + 14, cy - 26), 'Ø20 passante\n(albero uscita)')
    richiamo(ax, R(0, -20, -14), (bx + 14, cy - 52), 'bossolo Ø40 fino a z -8')
    ax.text(bx - 24, cy - 58, 'z: -24,5 fondo esterno, -19,5 fondo interno,\n20 bordo (piano coperchio, planarita\' 0,05)', fontsize=6)
    # --- vista faccia +X (motore) e faccia -X (encoder): sezioni a x +-46, y orizzontale, z verticale
    for k, (xs, titolo, ox) in enumerate(((46.0, 'PARETE +X (motore) sez. x 46', 262.0), (-46.0, 'PARETE -X (encoder) sez. x -46', 335.0))):
        V = lambda x, y, z, ox=ox: (ox + y - 15, ay + z)
        disegna(ax, sezione(s, 'x', xs), V)
        assi(ax, ox - 3, ox + 61, ay, ay); assi(ax, ox + A - 15, ox + A - 15, ay - 28, ay + 24)
        ax.text(ox - 2, ay + 29, titolo, fontsize=7.5, weight='bold')
        quota(ax, V(0, 15, -24.5), V(0, 72.15, -24.5), 'y 15 ... 72,15 (y verso destra)', -6)
    ox = 262.0
    V = lambda x, y, z: (ox + y - 15, ay + z)
    ax.add_patch(Circle(V(0, A, 0), 22, fill=False, lw=0.35, ls=(0, (8, 2, 1, 2)), ec='0.35'))
    richiamo(ax, V(0, 28.49, 15.56), (ox - 2, ay + 40), '4x Ø4,5 passanti (viti M4 motore)\nsu Ø44 a 45°, centro asse vite', ha='left')
    richiamo(ax, V(0, A + 16, 0), (ox + 46, ay - 36), 'Ø32 H7', ha='left')
    ox = 335.0
    V = lambda x, y, z: (ox + y - 15, ay + z)
    richiamo(ax, V(0, 25.05, 0), (ox - 2, ay + 40), '2x M3 prof. 7 (foro Ø2,5)\na y 44,05 ± 19 (carterino encoder)', ha='left')
    richiamo(ax, V(0, A + 11, 0), (ox + 46, ay - 36), 'Ø22 H7', ha='left')
    # --- tabella fori (coordinate dall'asse ruota)
    righe = [('F%d' % (i + 1), '%.2f' % x, '%.2f' % y, 'M3, foro Ø2,5 prof. 8, filetto 6', 'dal bordo z 20') for i, (x, y) in enumerate(M3)]
    righe += [('S%d' % (i + 1), '%.2f' % x, '%.2f' % y, 'Ø4 H7 prof. 6 (spina)', 'dal bordo z 20') for i, (x, y) in enumerate(SPINE)]
    righe += [('B%d' % (i + 1), '%.2f' % x, '%.2f' % y, 'M5, foro Ø4,2 prof. 10, filetto 8', 'dal fondo z -24,5') for i, (x, y) in enumerate(M5)]
    tabella(ax, 262, 280, 'TABELLA FORI / HOLE TABLE (x, y dall\'asse ruota)', ('foro', 'x', 'y', 'tipo', 'da'),
            righe, (14, 18, 18, 54, 30))
    ax.text(262, 205, 'Fori nella parete +X: 4x Ø4,5 passanti a (y, z) = (28,49 / 59,61 ; ±15,56)\n'
                      'Fori nella faccia -X: 2x M3 prof. 7 a (y, z) = (25,05 / 63,05 ; 0)', fontsize=6.3)
    fig.savefig(pdf_path); fig.savefig(pdf_path.replace('.pdf', '.png'), dpi=110); plt.close(fig)


def tavola_coperchio(pdf_path):
    s = carica('case_v9e_coperchio_piatto_6082.step')
    fig, ax = foglio('COPERCHIO PIATTO v9e - alluminio 6082-T6 (o 6061-T6)',
                     ['Cover, aluminium 6082-T6 / 6061-T6, piastra 8 mm. Quantita\' 1 (e 2). Scala 1:1. Quote in mm.',
                      'Tolleranze generali ISO 2768-m. Sede cuscinetto H7, Ra 1,6. Nessun trattamento, spigoli smussati.',
                      'Contorno uguale alla vasca (R45, 95 x 117,15, spigoli R6/R4 come da modello 3D).',
                      'Origine: asse ruota. Modello 3D: case_v9e_coperchio_piatto_6082.step',
                      'Asmile - Moving One Billion People - Daniele Rinaldi, Tirano (SO) - ' + DATA], 2, 3)
    cx, cy = 100.0, 165.0
    P = lambda x, y, z: (cx + x, cy + y)
    disegna(ax, sezione(s, 'z', 27.0), P)
    ax.add_patch(Circle(P(0, 0, 0), 16, fill=False, lw=0.6, ls='--'))
    assi(ax, cx - 55, cx + 55, cy, cy); assi(ax, cx, cx, cy - 52, cy + 78)
    ax.text(cx - 54, cy + 81, 'PIANTA - TOP VIEW', fontsize=7.5, weight='bold')
    quota(ax, P(-47.5, 72.15, 0), P(47.5, 72.15, 0), '95', 5)
    quota(ax, P(-47.5, -45, 0), P(-47.5, 72.15, 0), '117,15', -6, oriz=False)
    richiamo(ax, P(11.3, -11.3, 0), (cx + 30, cy - 62), 'sede 6002 Ø32 H7 prof. 6 da sotto (cieca, fondo 2)')
    richiamo(ax, P(-31.8, -31.8, 0), (cx - 62, cy - 54), 'R45', ha='left')
    for i, (x, y) in enumerate(M3):
        ax.text(*P(x + 2.4, y + 2.2, 0), 'F%d' % (i + 1), fontsize=5.8, color='b')
    for i, (x, y) in enumerate(SPINE):
        ax.text(*P(x + 2.6, y - 3.8, 0), 'S%d' % (i + 1), fontsize=5.8, color='b')
    # sezione C-C su x 0: y orizzontale, z verticale (spessore 8)
    ay = 55.0
    Q = lambda x, y, z: (cx - 10 + y, ay + z - 24)
    disegna(ax, sezione(s, 'x', 0.0), Q)
    ax.text(cx - 58, ay + 14, 'SEZIONE C-C (x 0)', fontsize=7.5, weight='bold')
    quota(ax, Q(0, -16, 20), Q(0, 16, 20), 'Ø32 H7', -7)
    quota(ax, Q(0, 72.15, 20), Q(0, 72.15, 28), '8', 5, oriz=False)
    quota(ax, Q(0, 16, 20), Q(0, 16, 26), '6', 9, oriz=False)
    quota(ax, Q(0, -45, 28), Q(0, 72.15, 28), '117,15', 6)
    righe = [('F%d' % (i + 1), '%.2f' % x, '%.2f' % y, 'Ø3,4 passante (vite M3)') for i, (x, y) in enumerate(M3)]
    righe += [('S%d' % (i + 1), '%.2f' % x, '%.2f' % y, 'Ø4 H7 passante (spina)') for i, (x, y) in enumerate(SPINE)]
    tabella(ax, 262, 280, 'TABELLA FORI / HOLE TABLE (x, y dall\'asse ruota)', ('foro', 'x', 'y', 'tipo'), righe, (14, 18, 18, 50))
    ax.text(262, 230, 'Le posizioni coincidono con i fori della vasca v9d (tav. 1).\nFaccia inferiore: planarita\' 0,05.', fontsize=6.3)
    fig.savefig(pdf_path); fig.savefig(pdf_path.replace('.pdf', '.png'), dpi=110); plt.close(fig)


def tavola_albero(pdf_path):
    s = carica('albero_ruota_v9e_uscita12.step')
    fig, ax = foglio('ALBERO RUOTA v9e - acciaio C45',
                     ['Wheel shaft, steel C45 (EN 1.0503). Quantita\' 1 (e 2). Scala 2:1. Quote in mm.',
                      'Tolleranze generali ISO 2768-m. Sedi cuscinetti 6002 Ø15 k6, Ra 0,8. Smussi 0,5x45°.',
                      'Cave per linguette DIN 6885 A: 6x6 sotto la ruota, 4x4 sull\'uscita. Nessun trattamento.',
                      'Modello 3D: albero_ruota_v9e_uscita12.step',
                      'Asmile - Moving One Billion People - Daniele Rinaldi, Tirano (SO) - ' + DATA], 3, 3)
    k = 2.0                                     # scala 2:1
    ox, oy = 150.0, 190.0                      # z 0 dell'albero
    P = lambda x, y, z: (ox + k * z, oy + k * y)          # sezione x 0: z orizzontale, y verticale (cave in alto)
    disegna(ax, sezione(s, 'x', 0.0), P, lw=1.0)
    assi(ax, ox - 95, ox + 60, oy, oy)
    ax.text(ox - 92, oy + 48, 'VISTA IN SEZIONE (piano delle cave) - scala 2:1', fontsize=7.5, weight='bold')
    tr = [(-44, -17, 'Ø12 h6'), (-17, -8, 'Ø15 k6'), (-8, 8, 'Ø18 k6'), (8, 17, 'Ø20'), (17, 26, 'Ø15 k6')]
    for z0, z1, t in tr:
        quota(ax, P(0, -10, z0), P(0, -10, z1), '%g' % (z1 - z0), -8)
        ax.text(*P(0, -8.0, (z0 + z1) / 2), t, fontsize=6.5, ha='center', va='top')
    quota(ax, P(0, -10, -44), P(0, -10, 26), '70', -22)
    quota(ax, P(0, 6, -42), P(0, 6, -22), '20 (cava 4 P9)', 14)
    quota(ax, P(0, 9, -44), P(0, 9, -42), '2', 6)
    quota(ax, P(0, 9, -6), P(0, 9, 6), '12 (cava 6 P9)', 8)
    richiamo(ax, P(0, 3.5, -30), (ox - 92, oy + 40), 'cava 4 P9, fondo a 3,5 dall\'asse\n(t1 2,5), fondo piano', ha='left')
    richiamo(ax, P(0, 5.5, 0), (ox - 10, oy + 40), 'cava 6 P9, fondo a 5,5 dall\'asse (t1 3,5)', ha='left')
    richiamo(ax, P(0, 10, 12.5), (ox + 40, oy + 32), 'collare Ø20 (battuta ruota\ne cuscinetto sopra)', ha='left')
    ax.text(ox - 92, oy - 52, 'z: uscita -44 ... -17 (sporge 19,5 sotto la vasca), cuscinetto -17 ... -8, ruota -8 ... 8, '
            'collare 8 ... 17, cuscinetto 17 ... 26', fontsize=6.3)
    # sezioni trasversali D-D (z 0) ed E-E (z -30), scala 2:1
    for (zz, nome, px) in ((0.0, 'D-D (z 0)', 90.0), (-30.0, 'E-E (z -30)', 170.0)):
        Q = lambda x, y, z, px=px: (px + k * x, 85 + k * y)
        disegna(ax, sezione(s, 'z', zz), Q, lw=1.0)
        assi(ax, px - 24, px + 24, 85, 85); assi(ax, px, px, 61, 109)
        ax.text(px - 22, 113, 'SEZIONE ' + nome, fontsize=7.5, weight='bold')
    quota(ax, (90 - 6, 85 + 11), (90 + 6, 85 + 11), '6 P9', 6)
    quota(ax, (90 + 18, 85 - 18), (90 + 18, 85 + 11), '14,5', 5, oriz=False)
    quota(ax, (170 - 4, 85 + 7), (170 + 4, 85 + 7), '4 P9', 9)
    quota(ax, (170 + 12, 85 - 12), (170 + 12, 85 + 7), '9,5', 5, oriz=False)
    fig.savefig(pdf_path); fig.savefig(pdf_path.replace('.pdf', '.png'), dpi=110); plt.close(fig)


if __name__ == '__main__':
    tavola_vasca(os.path.join(D, 'disegno_vasca_v9d.pdf'))
    tavola_coperchio(os.path.join(D, 'disegno_coperchio_v9e.pdf'))
    tavola_albero(os.path.join(D, 'disegno_albero_v9e.pdf'))
    print('ok')
