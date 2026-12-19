"""Tavole quotate vite z6 + ruota z60 (per officine ingranaggi). Generate dai parametri del generatore Fusion v9."""
import math, os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Rectangle
D = os.path.dirname(os.path.abspath(__file__))
M, Z1, Z2, D1 = 1.25, 6, 60, 13.1
A = (D1 + Z2 * M) / 2
G = math.degrees(math.atan(Z1 * M / D1))

def quota(ax, p1, p2, txt, off=0.0, oriz=True, fs=7):
    (x1, y1), (x2, y2) = p1, p2
    if oriz:
        y = y1 + off
        ax.plot([x1, x1], [y1, y], lw=0.4, c='k'); ax.plot([x2, x2], [y2, y], lw=0.4, c='k')
        ax.annotate('', (x1, y), (x2, y), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text((x1 + x2) / 2, y + 0.6, txt, ha='center', va='bottom', fontsize=fs)
    else:
        x = x1 + off
        ax.plot([x1, x], [y1, y1], lw=0.4, c='k'); ax.plot([x2, x], [y2, y2], lw=0.4, c='k')
        ax.annotate('', (x, y1), (x, y2), arrowprops=dict(arrowstyle='<->', lw=0.6))
        ax.text(x + 0.6, (y1 + y2) / 2, txt, ha='left', va='center', fontsize=fs, rotation=90)

def tabella(ax, righe, x, y, titolo):
    ax.text(x, y, titolo, fontsize=8, weight='bold')
    for i, (k, v) in enumerate(righe):
        ax.text(x, y - 3.2 * (i + 1), k, fontsize=7); ax.text(x + 34, y - 3.2 * (i + 1), v, fontsize=7, weight='bold')

def cartiglio(fig, tit, n):
    fig.text(0.02, 0.97, tit, fontsize=11, weight='bold')
    fig.text(0.02, 0.945, 'Asmile - Moving One Billion People - Daniele Rinaldi, Tirano (SO) - 18/12/2026 - tavola %d/2 - quote in mm, tolleranze generali ISO 2768-m' % n, fontsize=7)

with PdfPages(os.path.join(D, 'disegno_vite_corona_z6_z60.pdf')) as pdf:
    # ---------------- VITE
    fig = plt.figure(figsize=(11.69, 8.27)); cartiglio(fig, 'VITE SENZA FINE z6 m1,25 - acciaio', 1)
    ax = fig.add_axes([0.04, 0.30, 0.62, 0.58]); ax.set_aspect('equal'); ax.axis('off')
    tr = [(-47, -18, 10.0), (-18, 18, 15.6), (18, 36, 15.0), (36, 38, 18.0), (38, 47, 15.0)]
    for x0, x1, d in tr:
        ax.add_patch(Rectangle((x0, -d / 2), x1 - x0, d, fill=False, lw=1.0))
    for k in range(-5, 6):                                   # filetto schematico
        x = k * 3.927 * 0.5
        if -18 < x < 18: ax.plot([x - 1.2, x + 1.2], [-7.8, 7.8], lw=0.5, c='0.4')
    ax.add_patch(Rectangle((-18, -4.9875), 36, 9.975, fill=False, lw=0.5, ls='--'))
    ax.add_patch(Rectangle((22, -5), 25, 10, fill=False, lw=0.6, ls=':'))   # foro Ø10
    ax.add_patch(Rectangle((-47, -3.05), 2, 6.1, fill=False, lw=0.6, ls=':'))  # sede magnete
    ax.plot([-52, 52], [0, 0], lw=0.4, ls='-.', c='0.3')
    quota(ax, (-47, 9), (47, 9), '94', off=9)
    quota(ax, (-47, 6), (-18, 6), '29', off=5); quota(ax, (-18, 8), (18, 8), '36 (filetto)', off=4)
    quota(ax, (18, 8), (38, 8), '20', off=4); quota(ax, (38, 8), (47, 8), '9', off=4)
    quota(ax, (36, -9), (38, -9), '2', off=-4)
    quota(ax, (22, -6), (47, -6), 'foro Ø10 H7 prof. 25', off=-11)
    ax.text(-47, -12, 'Ø10 k5\n(cuscinetto 6900)', fontsize=7); ax.text(-16, -12.5, 'Ø15,6 esterno / Ø13,1 primitivo / Ø9,975 fondo', fontsize=7)
    ax.text(18.5, 9.2, 'Ø15 k5', fontsize=7); ax.text(35, -14.5, 'spalla Ø18', fontsize=7); ax.text(39, 9.2, 'Ø15 k5 (6002)', fontsize=7)
    ax.text(-52, 4.5, 'sede magnete\nØ6,1 x 2', fontsize=6)
    ax.set_xlim(-55, 55); ax.set_ylim(-22, 26)
    at = fig.add_axes([0.66, 0.30, 0.30, 0.58]); at.axis('off'); at.set_xlim(0, 70); at.set_ylim(0, 70)
    tabella(at, [('numero principi z1', '6'), ('modulo assiale mx', '1,25'), ('passo assiale px', '3,927'), ('passo elica pz', '23,562'),
                 ('diametro primitivo d1', '13,10'), ('diametro esterno da1', '15,60'), ('diametro di fondo df1', '9,975'),
                 ('angolo d\'elica', '%.2f° DESTRA' % G), ('profilo', 'ZA (fianchi retti assiali)'), ('angolo di pressione αx', '20°'),
                 ('spessore dente assiale', 'px/2 - 0,04'), ('interasse con la ruota', '%.2f' % A), ('ruota coniugata', 'z60, tavola 2')],
            2, 66, 'Dati dentatura')
    at.text(2, 16, 'Materiale: 42CrMo4 bonificato oppure 16MnCr5\ncementato e temprato, fianchi rettificati Ra 0,4.\nSmussi 0,5x45° non quotati.\nModello 3D: vite_v9_z6_m1.25_6002_6900_foro10.step', fontsize=7)
    pdf.savefig(fig); plt.close(fig)
    # ---------------- RUOTA
    fig = plt.figure(figsize=(11.69, 8.27)); cartiglio(fig, 'RUOTA GLOBOIDALE z60 m1,25 - bronzo CuSn12', 2)
    ax = fig.add_axes([0.04, 0.12, 0.62, 0.78]); ax.set_aspect('equal'); ax.axis('off')
    ra, rgola = 39.25, 38.75
    rk = D1 / 2 - M                                          # raggio di gola
    def mezzo(s):                                           # sezione (r, z) metà superiore s=+1 / inferiore -1
        pts = [(9, -8), (13, -8), (13, -3), (30, -3), (30, -7), (ra, -7)]
        n = 12
        for i in range(n + 1):
            t = -math.pi / 2 + math.pi * i / n
            z = 7 * math.sin(t); r = A - math.sqrt(rk ** 2 - z ** 2) if abs(z) < rk else ra
            pts.append((min(r, ra), z))
        pts += [(ra, 7), (30, 7), (30, 3), (13, 3), (13, 8), (9, 8)]
        return [(z, s * r) for r, z in pts]
    for s in (1, -1):
        ax.add_patch(Polygon(mezzo(s), closed=True, fill=True, fc='0.9', ec='k', lw=1.0))
    ax.plot([-12, 12], [0, 0], lw=0.4, ls='-.', c='0.3')
    ax.add_patch(Rectangle((-8, 9), 16, 2.8, fill=False, lw=0.6, ls=':'))
    quota(ax, (-7, 39.25), (7, 39.25), 'b2 = 14', off=4)
    quota(ax, (-8, -9), (8, -9), '16', off=-36)
    quota(ax, (12, -39.25), (12, 39.25), 'Ø78,5 esterno', off=6, oriz=False)
    quota(ax, (-12, -38.75), (-12, 38.75), 'Ø77,5 gola', off=-4, oriz=False)
    quota(ax, (16, -37.5), (16, 37.5), 'Ø75 primitivo', off=12, oriz=False)
    quota(ax, (-14, -30), (-14, 30), 'Ø60 scarico', off=-12, oriz=False)
    quota(ax, (-9, -13), (-9, 13), 'Ø26 mozzo', off=-12, oriz=False)
    ax.text(-7, -5, 'foro Ø18 H7, cava 6 P9\nt2 = 2,8 (18 + 2,8 = 20,8)', fontsize=7)
    ax.text(-6, 20, 'anima 6 (scarichi\nprof. 4 per lato\nda r13 a r30)', fontsize=7)
    ax.text(-6, 41.5, 'raggio di gola %.2f su interasse %.2f' % (rk, A), fontsize=7)
    ax.set_xlim(-36, 40); ax.set_ylim(-48, 50)
    at = fig.add_axes([0.66, 0.12, 0.30, 0.78]); at.axis('off'); at.set_xlim(0, 70); at.set_ylim(0, 95)
    tabella(at, [('numero denti z2', '60'), ('modulo trasversale mt', '1,25'), ('diametro primitivo d2', '75,00'), ('diametro di gola', '77,50'),
                 ('diametro esterno', '78,50'), ('larghezza b2', '14'), ('interasse a', '%.2f' % A), ('rapporto', '1 : 10'),
                 ('vite coniugata', 'tavola 1 (z6, γ %.1f° dx)' % G), ('generazione', 'inviluppo della vite'),
                 ('', 'creatore coniugato o 5 assi'), ('gioco sui fianchi', '0,06 - 0,08 per fianco'),
                 ('qualità', 'DIN 3974 classe 8 o migliore')],
            2, 90, 'Dati dentatura')
    at.text(2, 38, 'Materiale: CuSn12 (G-CuSn12, colato in conchiglia\no centrifugato).\nRendimento all\'indietro richiesto (reversibile):\nfianchi lisci, niente bavature.\nModello 3D completo (69 MB) su richiesta.', fontsize=7)
    pdf.savefig(fig); plt.close(fig)
print('ok')
