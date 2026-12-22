"""Tavole di fabbricazione rev B: vite z6 (ASM-STZ-RV9-01) e ruota z60 (ASM-STZ-RV9-02), per officine ingranaggi.

Rifatte sulla base del doppio (~/progetti/doppio/conoscenza: CARTA, rappresentazione/ingranaggi.md, quotatura,
tolleranze, GPS, rugosita', materiali). Numeri dal generatore Fusion riduttore_1a10_v9.py (vite v7 = v8 = v9, ruota v8)
e misurati sullo STEP della vite (OpenCascade): nessun numero ribattuto a mano senza controllo.
A3 orizzontale, primo diedro, scala 2:1, coordinate del foglio in mm.
Lancio: <python con matplotlib>/bin/python tavole_vite_ruota_revB.py
"""
import math
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle, Arc
from matplotlib.backends.backend_pdf import PdfPages

D = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({'font.family': 'DejaVu Sans', 'lines.scale_dashes': False, 'hatch.color': 'k',
                     'hatch.linewidth': 0.5, 'pdf.fonttype': 42})

# ------------------------------------------------------------------ dati (generatore v9 + conti)
M, Z1, Z2, D1, ALFA = 1.25, 6, 60, 13.1, 20.0
A = (D1 + Z2 * M) / 2                       # 44,05
PX = math.pi * M                            # 3,927
PZ = Z1 * PX                                # 23,562
GAM = math.degrees(math.atan(Z1 * M / D1))  # 29,792
ALFA_N = math.degrees(math.atan(math.tan(math.radians(ALFA)) * math.cos(math.radians(GAM))))
Q = D1 / M
DA1, DF1 = D1 + 2 * M, D1 - 2.5 * M         # 15,6 / 9,975
BL = 0.08                                   # BL_FIANCO del generatore: vite -0,04 per fianco, creatore +0,04 per fianco
SX1 = PX / 2 - BL                           # 1,8835 spessore assiale vite sul primitivo
SN1 = SX1 * math.cos(math.radians(GAM))
D2 = Z2 * M                                 # 75
DT = D2 + 2 * M                             # 77,5 gola
RK = A - DT / 2                             # 5,30 raggio di gola
DE2 = 78.5                                  # grezzo R_MAX 39,25
DF2 = D2 - 2.5 * M                          # 71,875
B2 = 14.0
WIRE, M_WIRE, DM_WIRE = 2.0, 16.06, -0.08   # trefili.py: elica vera, filo 2,000; s 0/-0,03 -> M 0/-0,075


def eta_inv(mu):
    rho = math.atan(mu / math.cos(math.radians(ALFA_N)))
    g = math.radians(GAM)
    return math.tan(g - rho) / math.tan(g)


DATA = '22/12/2026'
PT = 0.3528                                 # mm per punto
LG, LF = 0.5 / PT, 0.25 / PT                # linea grossa 0,5 / fine 0,25 (ISO 128-2)
DASHDOT = (0, (12 / PT, 1.5 / PT, 0.5 / PT, 1.5 / PT))
SCALA = 2.0


def fs(h):                                  # altezza delle maiuscole h (mm) -> punti (DejaVu: maiuscola 0,73 em)
    return h / 0.73 / PT


# ------------------------------------------------------------------ primitive
def T(ax, x, y, s, h=2.5, **kw):
    kw.setdefault('va', 'baseline')
    return ax.text(x, y, s, fontsize=fs(h), **kw)


def L(ax, pts, lw=LG, ls='-', **kw):
    ax.plot([p[0] for p in pts], [p[1] for p in pts], lw=lw, ls=ls, c='k', solid_capstyle='butt', **kw)


def freccia(ax, tip, ux, uy, l=2.5):
    w = l * math.tan(math.radians(10))
    bx, by = tip[0] - ux * l, tip[1] - uy * l
    ax.add_patch(Polygon([tip, (bx - uy * w, by + ux * w), (bx + uy * w, by - ux * w)], closed=True, fc='k', ec='k', lw=0.2))


def quota_h(ax, x1, x2, y, txt, yref1=None, yref2=None, h=2.5, sotto=False):
    """quota orizzontale su y; linee di riferimento dai punti (x1, yref1) e (x2, yref2)."""
    for x, yr in ((x1, yref1), (x2, yref2)):
        if yr is not None:
            L(ax, [(x, yr), (x, y + (2 if y > yr else -2))], lw=LF)
    L(ax, [(x1, y), (x2, y)], lw=LF)
    if abs(x2 - x1) > 8:
        freccia(ax, (x1, y), -1, 0); freccia(ax, (x2, y), 1, 0)
    else:
        L(ax, [(x1 - 5, y), (x1, y)], lw=LF); L(ax, [(x2, y), (x2 + 5, y)], lw=LF)
        freccia(ax, (x1, y), 1, 0); freccia(ax, (x2, y), -1, 0)
    T(ax, (x1 + x2) / 2, y + (-1.0 - h if sotto else 1.0), txt, h, ha='center')


def quota_v(ax, y1, y2, x, txt, xref1=None, xref2=None, h=2.5, sx=True, box=False, ty=None):
    """quota verticale su x (diametri e altezze); testo ruotato, a sinistra della linea se sx."""
    for y, xr in ((y1, xref1), (y2, xref2)):
        if xr is not None:
            L(ax, [(xr, y), (x + (2 if x > xr else -2), y)], lw=LF)
    L(ax, [(x, y1), (x, y2)], lw=LF)
    freccia(ax, (x, y1), 0, -1 if y1 < y2 else 1); freccia(ax, (x, y2), 0, 1 if y2 > y1 else -1)
    kw = dict(rotation=90, ha='right' if sx else 'left', va='center')
    if box:
        kw['bbox'] = dict(fc='white', ec='none', pad=0.6)
    T(ax, x + (-0.9 if sx else 0.9), ty if ty is not None else (y1 + y2) / 2, txt, h, **kw)


def richiamo(ax, p, q, txt, h=2.5, ha='left', punto=False):
    """linea di richiamo da p (sul pezzo: freccia, o punto se su una superficie) a q, testo dopo un tratto orizzontale."""
    dx = 8 if ha == 'left' else -8
    L(ax, [p, q, (q[0] + dx, q[1])], lw=LF)
    if punto:
        ax.add_patch(Circle(p, 0.5, fc='k', ec='k'))
    else:
        ux, uy = p[0] - q[0], p[1] - q[1]
        n = math.hypot(ux, uy)
        freccia(ax, p, ux / n, uy / n)
    lines = txt.split('\n')
    for i, s in enumerate(lines):
        T(ax, q[0] + dx + (1 if ha == 'left' else -1), q[1] + 0.8 - i * (h * 1.6), s, h, ha=ha)


def simbolo_runout_tot(ax, x, y, s=5):
    """⌰ disegnato: due frecce a 45 gradi su una base."""
    L(ax, [(x + 0.8, y + 1.2), (x + s - 0.8, y + 1.2)], lw=LF)
    for xx in (x + 1.2, x + 2.6):
        L(ax, [(xx, y + 1.2), (xx + 1.8, y + 3.6)], lw=LF)
        freccia(ax, (xx + 1.8, y + 3.6), 0.6, 0.8, l=1.2)


def tolgeo(ax, x, y, simbolo, valore, rif=None, h=2.5):
    """riquadro ISO 1101: altezza 2h, celle simbolo / valore / riferimento. (x, y) = angolo in basso a sinistra."""
    H = 2 * h
    celle = [H, max(H, len(valore) * h * 0.75 + 2)] + ([max(H, len(rif) * h * 0.8 + 2)] if rif else [])
    xx = x
    for i, w in enumerate(celle):
        ax.add_patch(plt.Rectangle((xx, y), w, H, fill=False, lw=LF))
        if i == 0:
            if simbolo == 'tot':
                simbolo_runout_tot(ax, xx, y + 0.1, H)
            else:
                T(ax, xx + w / 2, y + H / 2, simbolo, h, ha='center', va='center')
        else:
            T(ax, xx + w / 2, y + H / 2, valore if i == 1 else rif, h, ha='center', va='center')
        xx += w
    return x, y, xx, y + H


def riferimento(ax, p, verso, lettera, h=2.5):
    """simbolo di riferimento ISO 5459: triangolo pieno su p, gambo lungo verso (ux, uy), riquadro con la lettera."""
    ux, uy = verso
    w = 1.6
    ax.add_patch(Polygon([(p[0] - uy * w, p[1] + ux * w), (p[0] + uy * w, p[1] - ux * w), (p[0] + ux * 2.4, p[1] + uy * 2.4)],
                         closed=True, fc='k', ec='k'))
    q = (p[0] + ux * 7, p[1] + uy * 7)
    L(ax, [p, q], lw=LF)
    s = 2 * h
    cx, cy = q[0] + ux * s / 2, q[1] + uy * s / 2
    ax.add_patch(plt.Rectangle((cx - s / 2, cy - s / 2), s, s, fill=False, lw=LF))
    T(ax, cx, cy, lettera, h, ha='center', va='center')


def rugosita(ax, v, valore, verso=1, nota=None, h=2.5):
    """simbolo ISO 21920-1 con asportazione (barretta), vertice v sulla superficie, aperto verso l'alto (verso=1)
    o verso il basso (verso=-1)."""
    x, y = v
    H1, H2 = 1.4 * 2 * h * 0.5 + 1.5, 2 * 2 * h * 0.5 + 3
    t = math.tan(math.radians(30))
    a = (x - H1 * t, y + verso * H1)
    b = (x + H2 * t, y + verso * H2)
    L(ax, [a, (x, y), b], lw=LF)
    L(ax, [a, (x + H1 * t, y + verso * H1)], lw=LF)
    L(ax, [b, (b[0] + 13, b[1])], lw=LF)
    T(ax, b[0] + 0.8, b[1] - (h + 0.8 if verso > 0 else -0.8), valore, h, va='baseline')
    if nota:
        T(ax, b[0] + 0.8, b[1] + 0.8 if verso > 0 else b[1] - h - 0.8, nota, h * 0.8 if h > 2.5 else h)


def simbolo_diedro(ax, x, y):
    """primo diedro ISO 5456-2: tronco di cono (piccolo a sinistra) e, a destra, le due circonferenze."""
    h1, h2, l = 2.5, 5.0, 6.0
    L(ax, [(x, y - h1 / 2), (x + l, y - h2 / 2), (x + l, y + h2 / 2), (x, y + h1 / 2), (x, y - h1 / 2)], lw=LF)
    L(ax, [(x - 1, y), (x + l + 1, y)], lw=LF, ls=DASHDOT)
    cx = x + l + 6
    ax.add_patch(Circle((cx, y), h2 / 2, fill=False, lw=LF))
    ax.add_patch(Circle((cx, y), h1 / 2, fill=False, lw=LF))
    L(ax, [(cx - 3.5, y), (cx + 3.5, y)], lw=LF, ls=DASHDOT)
    L(ax, [(cx, y - 3.5), (cx, y + 3.5)], lw=LF, ls=DASHDOT)


# ------------------------------------------------------------------ foglio A3 ISO 5457 + cartiglio ISO 7200
def foglio(numero, titolo, sottotitolo, materiale, massa, quantita, rugo_gen, revisioni):
    fig = plt.figure(figsize=(420 / 25.4, 297 / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 420); ax.set_ylim(0, 297); ax.set_aspect('equal'); ax.axis('off')
    ax.add_patch(plt.Rectangle((20, 10), 390, 277, fill=False, lw=0.7 / PT))           # cornice
    for (x0, y0, x1, y1) in ((210, 0, 210, 10), (210, 287, 210, 297), (0, 148.5, 20, 148.5), (410, 148.5, 420, 148.5)):
        L(ax, [(x0, y0), (x1, y1)], lw=0.7 / PT)                                    # centratura
    # griglia 50 mm dagli assi: numeri in orizzontale, lettere in verticale (senza I e O)
    xs = [210 + 50 * k for k in range(-4, 5) if 20 <= 210 + 50 * k <= 410]
    cols = sorted(set([20] + xs + [410]))
    for i in range(len(cols) - 1):
        for yy in (5, 292):
            T(ax, (cols[i] + cols[i + 1]) / 2, yy - 1.2, str(i + 1), 2.5, ha='center')
    for x in xs:
        for y0, y1 in ((5, 10), (287, 292)):
            L(ax, [(x, y0), (x, y1)], lw=0.35 / PT)
    ys = [148.5 + 50 * k for k in range(-3, 4) if 10 <= 148.5 + 50 * k <= 287]
    rows = sorted(set([10] + ys + [287]), reverse=True)
    for i in range(len(rows) - 1):
        for xx in (15, 415):
            T(ax, xx, (rows[i] + rows[i + 1]) / 2, 'ABCDEFGH'[i], 2.5, ha='center', va='center')
    for y in ys:
        for x0, x1 in ((15, 20), (410, 415)):
            L(ax, [(x0, y), (x1, y)], lw=0.35 / PT)
    T(ax, 405, 3.2, 'A3', 2.5, ha='right')
    # cartiglio 180 x 36 in basso a destra
    x0, y0, W = 230, 10, 180
    ax.add_patch(plt.Rectangle((x0, y0), W, 36, fill=False, lw=LG))
    for yy in (19, 28):
        L(ax, [(x0, y0 + yy), (x0 + W, y0 + yy)], lw=LF)
    for xx in (60, 120):
        L(ax, [(x0 + xx, y0 + 28), (x0 + xx, y0 + 36)], lw=LF)
    for xx in (110, 140, 158):
        L(ax, [(x0 + xx, y0), (x0 + xx, y0 + 19)], lw=LF)
    lab = lambda x, y, s: T(ax, x, y, s, 1.8)
    lab(x0 + 1, y0 + 34, 'Proprietario / Owner'); T(ax, x0 + 1, y0 + 29.5, 'Moving One Billion People', 2.5)
    lab(x0 + 61, y0 + 34, 'Autore / Drawn'); T(ax, x0 + 61, y0 + 29.5, 'D. Rinaldi (doppio)', 2.5)
    lab(x0 + 121, y0 + 34, 'Approvato / Approved'); T(ax, x0 + 121, y0 + 29.5, 'D. Rinaldi', 2.5)
    lab(x0 + 1, y0 + 26, 'Titolo / Title'); T(ax, x0 + 1, y0 + 21.3, titolo, 3.5)
    T(ax, x0 + W - 1, y0 + 21.3, 'Disegno di fabbricazione - per offerta', 1.8, ha='right')
    lab(x0 + 1, y0 + 17, 'Sottotitolo / Subtitle'); T(ax, x0 + 1, y0 + 12.5, sottotitolo, 2.5)
    lab(x0 + 1, y0 + 8, 'Materiale / Material'); T(ax, x0 + 1, y0 + 3, materiale, 2.5)
    lab(x0 + 111, y0 + 17, 'N. disegno / Drawing No.'); T(ax, x0 + 111, y0 + 11.8, numero, 2.8)
    lab(x0 + 141, y0 + 8, 'Rev.'); T(ax, x0 + 149, y0 + 1.5, 'B', 5, ha='center')
    lab(x0 + 159, y0 + 17, 'Foglio / Sheet'); T(ax, x0 + 159, y0 + 12.5, '1 / 1', 2.5)
    lab(x0 + 159, y0 + 8, 'Emesso / Issued'); T(ax, x0 + 159, y0 + 3, DATA, 2.5)
    lab(x0 + 111, y0 + 8, 'Massa / Mass'); T(ax, x0 + 111, y0 + 3, massa, 2.5)
    L(ax, [(x0 + 110, y0 + 10), (x0 + 140, y0 + 10)], lw=LF); L(ax, [(x0 + 140, y0 + 10), (x0 + 180, y0 + 10)], lw=LF)
    # fascia sopra il cartiglio: scala, diedro, tolleranze generali, rugosita' generale, spigoli, quantita'
    y1 = y0 + 36
    ax.add_patch(plt.Rectangle((x0, y1), W, 16, fill=False, lw=LG))
    for xx in (28, 56, 126):
        L(ax, [(x0 + xx, y1), (x0 + xx, y1 + 16)], lw=LF)
    lab(x0 + 1, y1 + 13.5, 'Scala / Scale'); T(ax, x0 + 4, y1 + 4, '2:1', 5)
    lab(x0 + 29, y1 + 13.5, 'Proiezione'); simbolo_diedro(ax, x0 + 33, y1 + 6)
    lab(x0 + 57, y1 + 13.5, 'Tolleranze generali / General tolerances')
    T(ax, x0 + 57, y1 + 8.2, 'ISO 2768-mK    ISO 8015', 2.5)
    T(ax, x0 + 57, y1 + 2.5, 'Quote in mm / Dimensions in mm', 2.5)
    lab(x0 + 127, y1 + 13.5, 'Rugosita / Roughness  -  Spigoli / Edges')
    rugosita(ax, (x0 + 131, y1 + 1.6), rugo_gen, h=2.5)
    T(ax, x0 + 152, y1 + 1.6, '( √ )', 2.5)
    T(ax, x0 + 163, y1 + 8.6, 'ISO 13715', 1.8)
    T(ax, x0 + 163, y1 + 5.0, '-0,3', 2.5); T(ax, x0 + 163, y1 + 1.3, '+0,3', 2.5)
    L(ax, [(x0 + 161, y1 + 1), (x0 + 161, y1 + 11)], lw=LF); L(ax, [(x0 + 161, y1 + 11), (x0 + 166, y1 + 11)], lw=LF)
    # quantita' e tabella revisioni sopra
    y2 = y1 + 16
    ax.add_patch(plt.Rectangle((x0, y2), W, 6 + 5 * len(revisioni), fill=False, lw=LG))
    T(ax, x0 + 1, y2 + 1.5 + 5 * len(revisioni), 'Rev.   Data          Descrizione / Description', 1.8)
    L(ax, [(x0, y2 + 5 * len(revisioni) + 0.5), (x0 + W, y2 + 5 * len(revisioni) + 0.5)], lw=LF)
    for i, (r, d, s) in enumerate(revisioni):
        yy = y2 + 1.5 + 5 * (len(revisioni) - 1 - i)
        T(ax, x0 + 2, yy, r, 2.5); T(ax, x0 + 9, yy, d, 2.5); T(ax, x0 + 30, yy, s, 2.0)
    T(ax, x0 + W - 1, y2 + 1.5 + 5 * len(revisioni), 'Quantita / Qty: ' + quantita, 1.8, ha='right')
    return fig, ax, y2 + 6 + 5 * len(revisioni)


def tabella(ax, x, ytop, righe, titolo, w=(70, 56), h=2.5, passo=4.6):
    """tabella dati dentatura (ISO 1340), in alto a destra."""
    n = len(righe)
    H = passo * (n + 1) + 1
    ax.add_patch(plt.Rectangle((x, ytop - H), w[0] + w[1], H, fill=False, lw=LG))
    T(ax, x + 1.5, ytop - passo + 1, titolo, 3.5)
    L(ax, [(x, ytop - passo - 0.6), (x + w[0] + w[1], ytop - passo - 0.6)], lw=LF)
    L(ax, [(x + w[0], ytop - passo - 0.6), (x + w[0], ytop - H)], lw=LF)
    for i, (k, s, v) in enumerate(righe):
        yy = ytop - passo * (i + 2) + 1.2
        T(ax, x + 1.2, yy, k, 2.0)
        T(ax, x + w[0] - 1.2, yy, s, 2.0, ha='right', style='italic')
        T(ax, x + w[0] + 1.2, yy, v, 2.5 if len(v) < 26 else 2.0)
        if i < n - 1:
            L(ax, [(x, yy - 1.5), (x + w[0] + w[1], yy - 1.5)], lw=0.13 / PT)
    return ytop - H


def note(ax, x, ytop, righe, h=2.5, larg=None):
    T(ax, x, ytop, 'NOTE / NOTES', 3.5)
    y = ytop - 6
    for it, en in righe:
        T(ax, x, y, it, h); y -= h * 1.55
        if en:
            T(ax, x + 4, y, en, h * 0.8, style='italic'); y -= h * 1.55
        y -= 0.8
    return y


def v(x):                                   # numero con la virgola (ISO 129-1)
    return x.replace('.', ',')


# ================================================================== tavola 1: VITE
def tavola_vite(pdf):
    rev = [('A', '18/12/2026', 'prima emissione (schema A4 senza riferimenti ne tolleranze)'),
           ('B', DATA, 'tavola a norma: ISO 2203, tabella dati, A-B, ISO 286/1101, trattamento; sx1 = px/2 - 0,08')]
    fig, ax, ytab = foglio('ASM-STZ-RV9-01', 'VITE SENZA FINE z1=6  mx 1,25', 'per ruota ASM-STZ-RV9-02 z2=60, i = 10, reversibile',
                           '16MnCr5 (1.7131) cementato e temprato - nota 1', '81 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    x0, y0 = 52.0, 218.0                     # X = 0 (estremita' libera, lato 6900) ; asse
    P = lambda X, r: (x0 + SCALA * X, y0 + SCALA * r)
    Pm = lambda X, r: P(X, -r)
    RT = DA1 / 2                             # 7,8
    RR = DF1 / 2                             # 4,9875
    prof = [(0, 4.5), (0.5, 5), (29, 5), (29, 4.95), (31.85, RT), (64.65, RT), (65, 7.45), (65, 7.5), (83, 7.5), (83, 9),
            (85, 9), (85, 7.5), (93.5, 7.5), (94, 7.0)]
    # ---- meta' superiore: vista
    L(ax, [P(0, 0), P(0, 4.5)] + [P(X, r) for X, r in prof] + [P(94, 0)])
    for X, r in ((0.5, 5), (29, 5), (31.85, RT), (64.65, RT), (65, 7.5), (83, 9), (85, 9), (93.5, 7.5)):
        L(ax, [P(X, 0), P(X, r)], lw=LG)
    L(ax, [P(29, RR), P(65, RR)], lw=LF)                                  # piede in vista: fine
    L(ax, [P(27, D1 / 2), P(67, D1 / 2)], lw=LF, ls=DASHDOT)              # primitivo
    tg = math.tan(math.radians(GAM))
    for Xc in (40, 46, 52):                                               # elica destra: tre linee fini
        L(ax, [P(Xc + 3.2 * tg, 0.8), P(Xc - 3.2 * tg, 7.2)], lw=LF)
    # ---- meta' inferiore: sezione per l'asse (denti non tratteggiati)
    sez = [(2, 0), (2, 3.05), (0, 3.05), (0, 4.5), (0.5, 5), (29, 5), (29, RR), (65, RR), (65, 7.5), (83, 7.5), (83, 9),
           (85, 9), (85, 7.5), (93.5, 7.5), (94, 7.0), (94, 5), (69, 5), (69, 0)]
    ax.add_patch(Polygon([Pm(X, r) for X, r in sez], closed=True, fill=False, hatch='////', lw=0))
    L(ax, [Pm(X, r) for X, r in sez] + [Pm(*sez[0])])
    L(ax, [Pm(29, 4.95), Pm(31.85, RT), Pm(64.65, RT), Pm(65, 7.45), Pm(65, RR)])
    L(ax, [Pm(31.85, RR), Pm(31.85, RT)]); L(ax, [Pm(64.65, RR), Pm(64.65, RT)])
    L(ax, [Pm(27, D1 / 2), Pm(67, D1 / 2)], lw=LF, ls=DASHDOT)
    L(ax, [P(-4, 0), P(98, 0)], lw=LF, ls=DASHDOT)                       # asse
    zc = Pm(57, 6.4)                                                      # richiamo particolare Z
    ax.add_patch(Circle(zc, 6.5, fill=False, lw=LF))
    T(ax, zc[0] + 5.5, zc[1] - 9, 'Z', 3.5)

    # ---- diametri (albero tornito: linee di misura attraverso il pezzo, testo su fondo bianco)
    quota_v(ax, Pm(18, 5)[1], P(18, 5)[1], P(18, 0)[0], 'Ø10 js5\n(±0,003)', box=True)
    quota_v(ax, Pm(36, RT)[1], P(36, RT)[1], P(36, 0)[0], 'Ø15,6 h11\n(0/-0,11)', box=True, ty=Pm(0, 2.6)[1])
    quota_v(ax, Pm(74, 7.5)[1], P(74, 7.5)[1], P(74, 0)[0], 'Ø15', box=True)
    quota_v(ax, Pm(84, 9)[1], P(84, 9)[1], P(84, 0)[0], 'Ø18', box=True, ty=P(0, 2.8)[1])
    quota_v(ax, Pm(90, 7.5)[1], P(90, 7.5)[1], P(90, 0)[0], 'Ø15 j5\n(+0,005/-0,003)', box=True, sx=False)
    # ---- riferimenti A (sede 6900) e B (sede 6002) sulle linee di misura dei diametri
    riferimento(ax, (P(18, 0)[0], P(18, 5)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (P(90, 0)[0], Pm(90, 7.5)[1] - 0.1), (0, -1), 'B')
    # ---- tolleranze geometriche
    bx = tolgeo(ax, 24, P(0, 12.5)[1], 'tot', '0,005', 'A-B')                         # sede A
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 9)[1]), (P(24, 5)[0], P(0, 9)[1]), P(24, 5.15)], lw=LF)
    freccia(ax, P(24, 5.15), 0, -1)
    bx = tolgeo(ax, P(97, 0)[0] + 4, P(0, 15)[1], 'tot', '0,005', 'A-B')               # sede B
    L(ax, [(bx[0] + 2, bx[1]), P(92.5, 7.65)], lw=LF)
    freccia(ax, P(92.5, 7.65), -0.55, -0.83)
    bx = tolgeo(ax, P(70, 0)[0], P(0, 13.5)[1], '↗', '0,01', 'A-B')             # spallamento 6002 (assiale)
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 8.3)[1]), (P(85, 0)[0] + 0.25, P(0, 8.3)[1])], lw=LF)
    freccia(ax, (P(85, 0)[0] + 0.25, P(0, 8.3)[1]), -1, 0)
    bx = tolgeo(ax, P(42, 0)[0], P(0, 10.8)[1], '↗', '0,02', 'A-B')             # testa filetto
    L(ax, [(bx[0] + 3, bx[1]), P(43.5, RT + 0.15)], lw=LF); freccia(ax, P(43.5, RT + 0.15), 0, -1)
    # ---- rugosita'
    rugosita(ax, P(4, 5.1), 'Ra 0,4', nota='rettificato')
    rugosita(ax, P(57.5, RT + 0.1), 'Ra 0,4', nota='fianchi rettificati')
    rugosita(ax, P(86.6, 7.6), 'Ra 0,4', nota='rettificato')
    # ---- lunghezze: totale e filetto sopra, il resto in parallelo dalla faccia lato motore (X = 94) sotto
    quota_h(ax, P(0, 0)[0], P(94, 0)[0], P(0, 21)[1], '94', yref1=P(0, 4.5)[1] + 0.5, yref2=P(94, 7)[1] + 0.5)
    quota_h(ax, P(29, 0)[0], P(65, 0)[0], P(0, 17)[1], '36  (b1)', yref1=P(29, 5)[1] + 0.5, yref2=P(65, 7.5)[1] + 0.5)
    xR = P(94, 0)[0]
    yb = Pm(0, 9)[1] - 16
    for i, (X, r, s) in enumerate(((85, 9, '9'), (83, 9, '11'), (65, 7.5, '29'), (29, 5, '65'))):
        quota_h(ax, P(X, 0)[0], xR, yb - 7 * i, s, yref1=Pm(X, r)[1] - 0.5, sotto=False)
    L(ax, [(xR, Pm(94, 7)[1] - 0.5), (xR, yb - 7 * 3 - 2)], lw=LF)
    # ---- richiami: foro motore, sede magnete, smussi, coni di fine filetto
    richiamo(ax, Pm(80, 5), (P(97, 0)[0], yb - 7 * 3 - 6), ha='right', txt=
             'Ø10 H7 (+0,015/0) ↧25\nfondo piano, Ra 1,6\n(albero motore + Loctite 638)')
    richiamo(ax, Pm(1, 3.05), (26, Pm(0, 9)[1] - 16), 'Ø6,1 (+0,1/0) ↧2\n(magnete encoder)')
    richiamo(ax, P(0.25, 4.75), (26, P(0, 7.5)[1] + 1), '2× 0,5×45°')
    richiamo(ax, Pm(30.4, 6.4), (P(24, 0)[0], Pm(0, 9)[1] - 4), 'fine filetto a 45°', ha='right')
    T(ax, P(47, 0)[0], yb - 7 * 3 - 22, 'meta\' superiore: vista  -  meta\' inferiore: sezione per l\'asse (denti non tratteggiati)',
      2.5, ha='center')

    # ---- particolare Z: profilo assiale 10:1 (sotto la tabella)
    zx, zy, S = 345.0, 118.0, 10.0
    T(ax, 286, zy + 38, 'Z  (10:1)  sezione assiale / axial section', 3.5)
    t = math.tan(math.radians(ALFA))
    ha, hf = M, 1.25 * M
    hu = SX1 / 2
    Z = lambda u, w: (zx + S * u, zy + S * w)
    lim = PX
    pts = [(-PX, ha), (-PX + hu - ha * t, ha), (-PX + hu + hf * t, -hf), (-hu - hf * t, -hf), (-hu + ha * t, ha),
           (hu - ha * t, ha), (hu + hf * t, -hf), (PX - hu - hf * t, -hf), (PX - hu + ha * t, ha), (PX, ha)]
    L(ax, [Z(*p) for p in pts])
    L(ax, [Z(-lim - 0.2, 0), Z(lim + 0.2, 0)], lw=LF, ls=DASHDOT)
    quota_h(ax, Z(-hu, 0)[0], Z(hu, 0)[0], Z(0, ha)[1] + 8, 'sx1 1,884 (0/-0,03)', yref1=Z(0, 0)[1], yref2=Z(0, 0)[1])
    quota_h(ax, Z(-PX, 0)[0], Z(0, 0)[0], Z(0, -hf)[1] - 6, 'px 3,927', yref1=Z(-PX, ha)[1], yref2=Z(0, ha)[1], sotto=True)
    xq = Z(-lim, 0)[0] - 5
    quota_v(ax, Z(0, 0)[1], Z(0, ha)[1], xq, '1,25', xref1=Z(-lim, 0)[0], xref2=Z(-PX, ha)[0])
    quota_v(ax, Z(0, -hf)[1], Z(0, 0)[1], xq, '1,5625', xref1=Z(-PX + hu + hf * t, -hf)[0])
    fx, fy = Z(hu + hf * t, -hf)
    L(ax, [(fx, fy), (fx, fy + 30)], lw=LF)
    ax.add_patch(Arc((fx, fy), 48, 48, theta1=90, theta2=110, lw=LF))
    T(ax, fx + 1.5, fy + 25.5, '20° (αx)', 2.5)
    T(ax, 286, zy - 30, 'raccordo di piede: max R0,3 a cura dell\'officina', 2.5)
    T(ax, 286, zy - 34, 'root fillet max R0.3, shop\'s choice', 2.0, style='italic')

    # ---- tabella dati
    righe = [('numero dei principi', 'z1', '6'), ('modulo assiale', 'mx', '1,25'), ('fattore di diametro', 'q', v('%.3f' % Q)),
             ('diametro primitivo', 'd1', '13,10'), ('diametro di testa', 'da1', '15,60 h11'), ('diametro di piede', 'df1', '(9,975)'),
             ('angolo d\'elica sul primitivo', 'γ', v('%.3f' % GAM) + '° = 29°47′31″'), ('senso dell\'elica', '', 'DESTRO / right hand'),
             ('forma del fianco (DIN 3975)', '', 'ZA - nota 4'), ('angolo di pressione assiale', 'αx', '20°  (αn ' + v('%.2f' % ALFA_N) + '°)'),
             ('passo assiale', 'px', '3,927'), ('passo dell\'elica', 'pz', '23,562'), ('addendum / dedendum', 'ha / hf', '1,25 / 1,5625'),
             ('spessore assiale sul primitivo', 'sx1', '1,884 (0/-0,03)'), ('spessore normale (rif.)', 'sn1', v('(%.3f)' % SN1)),
             ('misura su 3 fili Ø2,000', 'M', '16,06 (0/-0,08) - nota 5'), ('lunghezza filettata', 'b1', '36'),
             ('classe (DIN 3974-1:1995)', '', '7'), ('rugosita\' fianchi', '', 'Ra 0,4 rettificati'),
             ('ruota coniugata', '', 'ASM-STZ-RV9-02  z2 = 60'), ('interasse di lavoro', 'a', '44,05 (toll. sulla scatola)'),
             ('rapporto', 'i', '10'), ('rendimento inverso (μ 0,05 / 0,10)', 'η′', v('%.2f / %.2f' % (eta_inv(0.05), eta_inv(0.10))) + '  REVERSIBILE')]
    tabella(ax, 282, 283, righe, 'DATI DELLA VITE / WORM DATA')
    # ---- note
    nn = [('1. 16MnCr5 (EN ISO 683-3) cementato e temprato 58-62 HRC, CHD 0,3-0,5 (550 HV1), cuore >= 30 HRC.',
           'Case hardened 58-62 HRC, CHD 0.3-0.5 mm, core >= 30 HRC.'),
          ('   Quotare anche: 42CrMo4+QT 28-32 HRC, fianchi rettificati (confronto prezzo).', 'Please also quote 42CrMo4+QT, ground flanks.'),
          ('2. Dopo il trattamento rettificare fianchi e sedi A, B (sovrametallo a cura dell\'officina).', 'Grind flanks and seats A, B after hardening.'),
          ('3. Foro Ø10 H7 e sede magnete non cementati (protetti) o ripresi dopo tempra. Centri ISO 6411',
           'Bore and magnet seat kept soft. Centre holes allowed in the magnet seat and as 60° chamfer at the bore.'),
          ('   ammessi: nel fondo della sede magnete e come smusso 60° all\'imbocco del foro (max Ø11).', None),
          ('4. Fianco ZA come il modello. Ammessi ZK o ZI se vite e creatore della ruota hanno la stessa forma.',
           'ZA as modelled; ZK/ZI accepted if worm and hob share the flank form (state it in the quote).'),
          ('5. M su 3 fili calcolato sull\'elica vera (filo 2,000); con un altro metodo di controllo vale sx1.',
           'Over-wire M computed on the true helix; with another method sx1 governs.'),
          ('6. Coppia REVERSIBILE: la ruota trascina la vite. Fianchi lisci, niente bave.', 'Back-drivable pair: smooth flanks, no burrs.'),
          ('7. Modello 3D: vite_v9_z6_m1.25_6002_6900_foro10.step. Se differisce, vale il disegno.', 'The drawing governs over the 3D model.')]
    note(ax, 24, 102, nn, h=2.5)
    pdf.savefig(fig)
    fig.savefig(os.path.join(D, 'ASM-STZ-RV9-01_revB.png'), dpi=110)
    return fig


# ================================================================== tavola 2: RUOTA
def tavola_ruota(pdf):
    rev = [('A', '18/12/2026', 'prima emissione (schema A4: sezione non tratteggiata, niente riferimenti)'),
           ('B', DATA, 'tavola a norma: vista + sezione A-A, tabella dati, rif. A/B, contatto, creatore')]
    fig, ax, ytab = foglio('ASM-STZ-RV9-02', 'RUOTA PER VITE z2=60  m 1,25', 'per vite ASM-STZ-RV9-01 z1=6, i = 10, reversibile',
                           'CuSn12-C (EN 1982) centrifugato - nota 1', '372 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    cx, cy = 106.0, 178.0
    C = lambda r: r * SCALA
    ax.add_patch(Circle((cx, cy), C(DE2 / 2), fill=False, lw=LG))                 # diametro esterno
    ax.add_patch(Circle((cx, cy), C(D2 / 2), fill=False, lw=LF, ls=DASHDOT))     # primitivo
    ax.add_patch(Circle((cx, cy), C(30), fill=False, lw=LG))                     # bordo dello scarico
    ax.add_patch(Circle((cx, cy), C(13), fill=False, lw=LG))                     # mozzo
    rb, bk, tk = 9.0, 6.0, 9.0 + 2.8
    a0 = math.degrees(math.asin((bk / 2) / rb))
    ax.add_patch(Arc((cx, cy), C(2 * rb), C(2 * rb), theta1=90 + a0, theta2=90 - a0 + 360, lw=LG))
    yk0 = cy + C(math.sqrt(rb ** 2 - (bk / 2) ** 2))
    L(ax, [(cx - C(bk / 2), yk0), (cx - C(bk / 2), cy + C(tk)), (cx + C(bk / 2), cy + C(tk)), (cx + C(bk / 2), yk0)])
    R0 = C(DE2 / 2) + 6
    L(ax, [(cx - R0, cy), (cx + R0, cy)], lw=LF, ls=DASHDOT); L(ax, [(cx, cy - R0), (cx, cy + R0)], lw=LF, ls=DASHDOT)
    for s in (1, -1):                        # traccia A-A: si guarda da sinistra, la sezione sta a destra (primo diedro)
        ye = cy + s * (C(DE2 / 2) + 3)
        L(ax, [(cx, ye), (cx, ye + s * 7)], lw=LG * 1.4)
        L(ax, [(cx, ye + s * 5), (cx + 9, ye + s * 5)], lw=LF); freccia(ax, (cx + 9, ye + s * 5), 1, 0, l=3)
        T(ax, cx + 11, ye + s * 5 - 1.7, 'A', 5)
    quota_h(ax, cx - C(bk / 2), cx + C(bk / 2), cy + C(tk) + 9, '6 P9 (-0,012/-0,042)', yref1=cy + C(tk), yref2=cy + C(tk))
    xq = cx - C(13) - 8
    quota_v(ax, cy - C(rb), cy + C(tk), xq, '20,8 (+0,1/0)', xref1=cx - C(2), xref2=cx - C(bk / 2))
    ang = math.radians(-60)
    richiamo(ax, (cx + C(rb) * math.cos(ang), cy + C(rb) * math.sin(ang)), (cx + 25, cy - 52),
             'Ø18 H7 (+0,018/0)  Ra 1,6\ncava DIN 6885-1 6×6 / keyway')
    ang = math.radians(240)
    riferimento(ax, (cx + C(rb) * math.cos(ang), cy + C(rb) * math.sin(ang)), (math.cos(ang), math.sin(ang)), 'A')

    # ---- sezione A-A: asse ruota orizzontale, piano per la cava (cava in alto)
    sx, sy = 228.0, cy
    S = lambda z, r: (sx + SCALA * z, sy + SCALA * r)
    RO = DE2 / 2
    zg = math.sqrt(RK ** 2 - (A - RO) ** 2)
    gola = [(z, A - math.sqrt(RK ** 2 - z ** 2)) for z in [-zg + 2 * zg * i / 30 for i in range(31)]]
    RF = DF2 / 2
    for s in (1, -1):
        rbore = tk if s > 0 else rb
        hatch = [(-8, rbore), (-8, 13), (-3, 13), (-3, 30), (-7, 30), (-7, RF), (7, RF), (7, 30), (3, 30), (3, 13), (8, 13), (8, rbore)]
        ax.add_patch(Polygon([S(z, s * r) for z, r in hatch], closed=True, fill=False, hatch='\\\\\\\\', lw=0))
        L(ax, [S(z, s * r) for z, r in hatch] + [S(-8, s * rbore)])
        if s > 0:                            # spigolo foro-cava visto oltre il piano di taglio
            rk_ = math.sqrt(rb ** 2 - (bk / 2) ** 2)
            L(ax, [S(-8, rk_), S(8, rk_)])
        denti = [(-7, RF), (-7, RO), (-zg, RO)] + gola + [(zg, RO), (7, RO), (7, RF)]
        L(ax, [S(z, s * r) for z, r in denti])
        L(ax, [S(-7.6, s * D2 / 2), S(7.6, s * D2 / 2)], lw=LF, ls=DASHDOT)                 # primitivo d2
        ax.add_patch(Arc(S(0, s * A), C(D1), C(D1), theta1=180 if s > 0 else 0, theta2=360 if s > 0 else 180,
                         lw=LF, ls=DASHDOT))                                                # primitivo della vite
    L(ax, [S(-12, 0), S(12, 0)], lw=LF, ls=DASHDOT)
    L(ax, [S(0, -A - 6), S(0, A + 8)], lw=LF, ls=DASHDOT)                                   # piano medio
    T(ax, sx - 44, S(0, RO)[1] + 22, 'A - A', 5)
    quota_h(ax, S(-7, 0)[0], S(7, 0)[0], S(0, RO)[1] + 21, 'b2 14', yref1=S(-7, RO)[1] + 0.5, yref2=S(7, RO)[1] + 0.5)
    quota_h(ax, S(-8, 0)[0], S(0, 0)[0], S(0, RO)[1] + 13, '8 ±0,02', yref1=S(-8, 13)[1] + 0.5, yref2=S(0, A + 8)[1])
    richiamo(ax, S(1.2, -22), (S(-8, 0)[0] - 6, S(0, -40)[1]), 'anima t=6', ha='right', punto=True)
    quota_h(ax, S(-8, 0)[0], S(8, 0)[0], S(0, -RO)[1] - 8, '16 h9 (0/-0,043)', yref1=S(-8, -13)[1] - 0.5, yref2=S(8, -13)[1] - 0.5, sotto=True)
    xr = S(8, 0)[0]
    for i, (r, z, txt) in enumerate(((13, 8, 'Ø26'), (30, 3, 'Ø60'), (RO, 7, 'Ø78,5 h11 (0/-0,19)'))):
        quota_v(ax, S(0, -r)[1], S(0, r)[1], xr + 10 + 9 * i, txt, xref1=S(z, -r)[0] + 0.5, xref2=S(z, r)[0] + 0.5, sx=False)
    quota_v(ax, sy, S(0, A)[1], S(-8, 0)[0] - 10, 'a 44,05', xref1=S(-12, 0)[0], xref2=S(0, A)[0] - 0.5)
    pg = (-zg * 0.75, A - math.sqrt(RK ** 2 - (zg * 0.75) ** 2))
    L(ax, [S(0, A), S(*pg)], lw=LF)
    dxg, dyg = pg[0], pg[1] - A
    n = math.hypot(dxg, dyg)
    freccia(ax, S(*pg), dxg / n, dyg / n)
    T(ax, S(1.5, 0)[0], S(0, A + 1.2)[1], 'R5,3', 2.5)
    riferimento(ax, (S(-8, 0)[0] - 0.1, S(0, -11)[1]), (-1, 0), 'B')
    bx = tolgeo(ax, S(-8, 0)[0] - 24, S(0, -22)[1], '↗', '0,01', 'A')                 # faccia B
    L(ax, [(bx[2] - 3, bx[3]), (bx[2] - 3, S(0, -12.5)[1]), (S(-8, 0)[0] - 0.2, S(0, -12.5)[1])], lw=LF)
    freccia(ax, (S(-8, 0)[0] - 0.2, S(0, -12.5)[1]), 1, 0)
    bx = tolgeo(ax, S(8, 0)[0] + 3, S(0, -22)[1] - 11, '↗', '0,01', 'A')             # faccia opposta
    L(ax, [(bx[0] + 3, bx[3]), (bx[0] + 3, S(0, -10.5)[1]), (S(8, 0)[0] + 0.2, S(0, -10.5)[1])], lw=LF)
    freccia(ax, (S(8, 0)[0] + 0.2, S(0, -10.5)[1]), -1, 0)
    bx = tolgeo(ax, S(-7, 0)[0] - 44, S(0, RO + 4)[1], '↗', '0,02', 'A')             # diametro esterno
    L(ax, [(bx[2], bx[1] + 2.5), (S(-5.5, 0)[0], bx[1] + 2.5), S(-5.5, RO + 0.15)], lw=LF); freccia(ax, S(-5.5, RO + 0.15), 0, -1)

    righe = [('numero dei denti', 'z2', '60'), ('modulo (trasversale = mx vite)', 'mt', '1,25'), ('diametro primitivo', 'd2', '75,00'),
             ('spostamento del profilo', 'x2', '0'), ('diametro di gola', 'dt', '(77,50)'), ('diametro esterno', 'de2', '78,50 h11'),
             ('raggio di gola', 'rk', '5,30'), ('diametro di piede (rif.)', 'df2', '(71,875)'), ('larghezza', 'b2', '14'),
             ('angolo d\'elica', 'β', v('%.3f' % GAM) + '°  DESTRO / right'), ('angolo di pressione assiale vite', 'αx', '20°'),
             ('vite coniugata', '', 'ASM-STZ-RV9-01  z1 6  ZA'), ('interasse di taglio e lavoro', 'a', '44,05 (toll. sulla scatola)'),
             ('generazione', '', 'CREATORE coniugato - nota 2'), ('gioco circonferenziale (sul d2)', 'jt', '0,08 - 0,16'),
             ('impronta di contatto', '', 'nota 3'), ('classe (DIN 3974-1:1995)', '', '8'), ('rugosita\' fianchi', '', 'Ra <= 1,6'),
             ('rapporto', 'i', '10'), ('rendimento inverso (μ 0,05 / 0,10)', 'η′', v('%.2f / %.2f' % (eta_inv(0.05), eta_inv(0.10))) + '  REVERSIBILE')]
    tabella(ax, 282, 283, righe, 'DATI DELLA RUOTA / WHEEL DATA')
    nn = [('1. CuSn12-C (EN 1982) centrifugato (GZ) o in conchiglia (GC); corona senza porosita\'.',
           'CuSn12-C centrifugal (GZ) or chill cast (GC), rim free of porosity.'),
          ('2. Denti generati con CREATORE coniugato alla vite ASM-STZ-RV9-01 (stessi z1, mx, γ, senso e fianco),',
           'Teeth hobbed with a hob matching the worm, at centre distance 44.05; not 5-axis milled.'),
          ('   all\'interasse 44,05. Non fresata a 5 assi. Piano medio dei denti a 8 ±0,02 dalla faccia B.', None),
          ('3. Impronta di contatto con la vite: >= 60 % di b2, >= 50 % dell\'altezza, centrata (lavora nei due versi).',
           'Contact pattern: >= 60 % of b2, >= 50 % of depth, centred (runs both ways).'),
          ('4. Coppia REVERSIBILE: la ruota trascina la vite. Fianchi lisci, niente bave.', 'Back-drivable pair: smooth flanks, no burrs.'),
          ('5. Ra 1,6 su foro, facce del mozzo e fianchi. Teste dei denti smussate 0,3×45° sulle due facce.',
           'Ra 1.6 on bore, hub faces, flanks. Tooth tips chamfered 0.3x45°.'),
          ('6. Modello 3D (69 MB) su richiesta. Se differisce, vale il disegno.', 'The drawing governs over the 3D model.')]
    note(ax, 24, 84, nn, h=2.5)
    pdf.savefig(fig)
    fig.savefig(os.path.join(D, 'ASM-STZ-RV9-02_revB.png'), dpi=110)
    return fig


if __name__ == '__main__':
    print('gamma %.3f  alfa_n %.3f  a %.3f  rk %.3f  sx1 %.4f  sn1 %.4f  eta_inv %.3f/%.3f  b1 cons. %.1f' % (
        GAM, ALFA_N, A, RK, SX1, SN1, eta_inv(0.05), eta_inv(0.10), math.pi * M * (4.5 + 0.02 * Z2)))
    with PdfPages(os.path.join(D, 'ASM-STZ-RV9-01_revB.pdf')) as pdf:
        tavola_vite(pdf)
    with PdfPages(os.path.join(D, 'ASM-STZ-RV9-02_revB.pdf')) as pdf:
        tavola_ruota(pdf)
    print('ok')
