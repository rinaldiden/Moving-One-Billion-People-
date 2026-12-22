"""Tavole di fabbricazione rev D del riduttore sterzo v11 (22/12/2026): 7 pezzi + assieme RV11-08 con distinta.

Stesso standard della rev B/C (~/progetti/doppio/conoscenza: CARTA 25 regole, ingranaggi, quotatura, tolleranze, GPS,
rugosita', materiali, cina-gb-equivalenze) e stesse primitive (../../riduttore_vite_v9/rfq/tavole_vite_ruota_revB.py).
Rev D = rilievi del secondo giro dei controagenti sulla v10 (A2 dimensionamento, B2 tolleranze), numeri da
../calcoli/dimensionamento_v11.py e geometria dagli STEP v11 (../cad/costruisci_v11.py, stessi numeri di queste tavole).
Due serie: IT/EN (tavole/) e CN/EN/IT per Echo Reducer (tavole_cn/: punto decimale, richiami 6-M4 EQS, etichette
cinesi nel cartiglio, norme GB tra parentesi, richiesta del certificato materiale 材质证明).
Lancio: /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -c "exec(open('tavole_revD.py').read())"  da tavole/
"""
import importlib.util
import math
import os
import re

QUI = os.path.abspath('.')
_spec = importlib.util.spec_from_file_location('rb', os.path.join(QUI, '..', '..', 'riduttore_vite_v9', 'rfq', 'tavole_vite_ruota_revB.py'))
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)
plt, Polygon, Circle, Arc, PdfPages = rb.plt, rb.Polygon, rb.Circle, rb.Arc, rb.PdfPages
L, freccia, quota_h, quota_v, richiamo = rb.L, rb.freccia, rb.quota_h, rb.quota_v, rb.richiamo
tolgeo, riferimento, rugosita, simbolo_diedro, v = rb.tolgeo, rb.riferimento, rb.rugosita, rb.simbolo_diedro, rb.v
LG, LF, DASHDOT, PT = rb.LG, rb.LF, rb.DASHDOT, rb.PT
from matplotlib.path import Path
from matplotlib.patches import PathPatch
from matplotlib import font_manager

DATA = '22/12/2026'
M, Z1, Z2, D1 = 1.25, 6, 60, 13.1
A = (D1 + Z2 * M) / 2
PX = math.pi * M
GAM = math.degrees(math.atan(Z1 * M / D1))
ALFA_N = math.degrees(math.atan(math.tan(math.radians(20)) * math.cos(math.radians(GAM))))
DA1, DF1 = D1 + 2 * M, D1 - 2.5 * M
SX1 = 1.903
SN1 = SX1 * math.cos(math.radians(GAM))
M_WIRE = 16.106                              # B2: fili liberi di allinearsi al vano (~28 gradi), elica vera
D2, DT, DE2, B2 = 75.0, 77.5, 78.5, 14.0
RK = A - DT / 2
DF2 = D2 - 2.5 * M
STEP = os.path.join(QUI, '..', 'cad', 'step')


def eta_inv(mu):
    rho = math.atan(mu / math.cos(math.radians(ALFA_N)))
    g = math.radians(GAM)
    return math.tan(g - rho) / math.tan(g)


ETA = v('moto %.2f / spunto %.2f' % (eta_inv(0.12), eta_inv(0.18)))

# ------------------------------------------------------------------ serie cinese: testo trasformato in T
CN = {'on': False}
_T0 = rb.T
ETICHETTE_CN = {
    'Proprietario / Owner': '所有者 Owner', 'Autore / Drawn': '设计 Drawn', 'Approvato / Approved': '批准 Approved',
    'Titolo / Title': '名称 Title', 'Sottotitolo / Subtitle': '说明 Subtitle', 'Materiale / Material': '材料 Material',
    'N. disegno / Drawing No.': '图号 Drawing No.', 'Rev.': '版本 Rev.', 'Foglio / Sheet': '第1张 共1张 Sheet',
    'Emesso / Issued': '日期 Date', 'Massa / Mass': '重量 Weight', 'Scala / Scale': '比例 Scale', 'Proiezione': '投影 Projection',
    'Tolleranze generali / General tolerances': '未注公差 General tolerances',
    'Rugosita / Roughness  -  Spigoli / Edges': '表面粗糙度 Roughness - 锐边 Edges',
    'NOTE / NOTES': '技术要求 / NOTES', 'Quote in mm / Dimensions in mm': '单位 mm / Dimensions in mm',
    'Disegno di fabbricazione - per offerta': '生产图 - 报价用 / for quotation',
    'ISO 2768-mK    ISO 8015': 'ISO 2768-mK (GB/T 1804-m, GB/T 1184-K)',
}


def _cn(s):
    if not isinstance(s, str):
        return s
    s = ETICHETTE_CN.get(s, s)
    for a, b in (('42CrMo4+QT (EN 10083-3)', '42CrMo4+QT (GB 42CrMo) 材质证明'),
                 ('CuAl10Fe5Ni5-C-GZ (CC333G) - nota 1', 'CuAl10Fe5Ni5-C (CC333G) 材质证明 - note 1'),
                 ('16MnCr5 (1.7131) EN 10084', '16MnCr5 (1.7131) 材质证明'), ('EN AW-6082-T6', '6082-T6 (GB/T 3190)')):
        s = s.replace(a, b)
    s = re.sub(r'(\d),(\d)', r'\1.\2', s)                 # punto decimale
    s = re.sub(r'(\d+)× (?=[ØM])', r'\1-', s)              # 6× M4 -> 6-M4
    if 'PCD' in s and 'EQS' not in s:
        s = s.replace('PCD', 'EQS P.C.D')
    return s


def T(ax, x, y, s, h=2.5, **kw):
    return _T0(ax, x, y, _cn(s) if CN['on'] else s, h, **kw)


rb.T = T
for _p in ('/Library/Fonts/Arial Unicode.ttf',):
    if os.path.exists(_p):
        font_manager.fontManager.addfont(_p)
plt.rcParams['font.family'] = ['DejaVu Sans', 'Arial Unicode MS']


def foglio(numero, titolo, sottotitolo, materiale, massa, quantita, rugo_gen, revisioni, scala='2:1', rev='D'):
    fig, ax, ytop = rb.foglio(numero, titolo, sottotitolo, materiale, massa, quantita, rugo_gen, revisioni)
    x0, y0 = 230, 10
    ax.add_patch(plt.Rectangle((x0 + 140.3, y0 + 0.3), 17.4, 7.0, fc='white', ec='none', zorder=5))
    T(ax, x0 + 149, y0 + 1.5, rev, 5, ha='center', zorder=6)
    ax.add_patch(plt.Rectangle((x0 + 0.3, y0 + 36.3), 27.4, 11.5, fc='white', ec='none', zorder=5))
    T(ax, x0 + 4, y0 + 40, scala, 5, zorder=6)
    if CN['on']:                                                    # revisione grande in alto a destra (uso cinese)
        ax.add_patch(plt.Rectangle((372, 288.2), 18, 8.3, fill=False, lw=LG))
        T(ax, 374, 290.2, '版本', 2.5); T(ax, 386, 290, rev, 5, ha='center')
    return fig, ax, ytop


def tabella25(ax, x, ytop, righe, titolo, w=(72, 62), passo=5.0):
    n = len(righe)
    H = passo * (n + 1) + 1
    ax.add_patch(plt.Rectangle((x, ytop - H), w[0] + w[1], H, fill=False, lw=LG))
    T(ax, x + 1.5, ytop - passo + 1, titolo, 3.5)
    L(ax, [(x, ytop - passo - 0.6), (x + w[0] + w[1], ytop - passo - 0.6)], lw=LF)
    L(ax, [(x + w[0], ytop - passo - 0.6), (x + w[0], ytop - H)], lw=LF)
    for i, (k, s, val) in enumerate(righe):
        yy = ytop - passo * (i + 2) + 1.3
        T(ax, x + 1.2, yy, k, 2.5)
        T(ax, x + w[0] - 1.2, yy, s, 2.5, ha='right', style='italic')
        T(ax, x + w[0] + 1.2, yy, val, 2.5)
        if i < n - 1:
            L(ax, [(x, yy - 1.6), (x + w[0] + w[1], yy - 1.6)], lw=0.13 / PT)
    return ytop - H


def note(ax, x, ytop, righe):
    """note numerate: IT 3,5, EN 2,5 corsivo (regola 7 e 21)."""
    T(ax, x, ytop, 'NOTE / NOTES', 3.5)
    y = ytop - 6.5
    for it, en in righe:
        for s in it.split('\n'):
            T(ax, x, y, s, 3.5); y -= 5.4
        if en:
            T(ax, x + 5, y + 0.8, en, 2.5, style='italic'); y -= 4.4
        y -= 0.6
    return y


def tratteggio(ax, pts, verso='////'):
    ax.add_patch(Polygon(pts, closed=True, fill=False, hatch=verso, lw=0))
    L(ax, list(pts) + [pts[0]])


def traccia(ax, p0, p1, lettera):
    """traccia del piano di sezione (ISO 128-3): tratti grossi agli estremi, tratto-punto fine, frecce e lettere.
    Le frecce guardano a sinistra della direzione p0 -> p1 ruotata di -90 gradi (verso di vista)."""
    ux, uy = p1[0] - p0[0], p1[1] - p0[1]
    n = math.hypot(ux, uy)
    ux, uy = ux / n, uy / n
    L(ax, [p0, p1], lw=LF, ls=DASHDOT)
    nx, ny = uy, -ux
    for p, s in ((p0, 1), (p1, -1)):
        q = (p[0] + s * ux * 6, p[1] + s * uy * 6)
        L(ax, [p, q], lw=LG * 1.4)
        a = (p[0] + s * ux * 3, p[1] + s * uy * 3)
        L(ax, [a, (a[0] + nx * 6, a[1] + ny * 6)], lw=LF)
        freccia(ax, (a[0] + nx * 6, a[1] + ny * 6), nx, ny, l=2.5)
        T(ax, a[0] + nx * 9 - 1.7, a[1] + ny * 9 - 1.7, lettera, 5)


def salva(pdf, fig, nome):
    pdf.savefig(fig)
    d = os.path.join(QUI, '..', 'tavole_cn') if CN['on'] else QUI
    fig.savefig(os.path.join(d, nome + ('_CN' if CN['on'] else '') + '.png'), dpi=110)
    plt.close(fig)
    print('  ', nome)


REV_V11 = 'v11: 7000AC/7002AC a O con ghiere KM, niente anelli elastici, STEP = disegno (sx1 1,903)'


# ================================================================== 01 VITE  (X del foglio = x globale + 47)
def tav_vite(pdf):
    rev = [('B', DATA, 'tavola a norma ISO 2203/286/1101 (RV9-01)'), ('C', DATA, 'v10: campata 64,7, foro a D, sx1 1,903 (RV10-01)'),
           ('D', DATA, REV_V11)]
    fig, ax, _ = foglio('ASM-STZ-RV11-01', 'VITE SENZA FINE z1=6  mx 1,25', 'per ruota RV11-02 (V1) / RV11-04 (V2) z2=60, i=10, reversibile',
                        '16MnCr5 (1.7131) EN 10084 cementato e temprato - nota 1', '84 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    x0, y0, S = 52.0, 218.0, 2.0
    P = lambda X, r: (x0 + S * X, y0 + S * r)
    Pm = lambda X, r: P(X, -r)
    RT, RR = DA1 / 2, DF1 / 2
    prof = [(0, 4.0), (0.5, 4.5), (6.7, 4.5), (6.7, 5), (29, 5), (29, 4.95), (31.85, RT), (64.65, RT), (65, 7.45), (65, 7.5),
            (76.3, 7.5), (76.3, 9), (78.3, 9), (78.3, 7.5), (92.3, 7.5), (92.3, 7.0), (93.5, 7.0), (94, 6.5)]
    L(ax, [P(0, 0)] + [P(X, r) for X, r in prof] + [P(94, 0)])
    for X, r in prof[1:-1]:
        if r >= 4.5:
            L(ax, [P(X, 0), P(X, r)], lw=LG)
    L(ax, [P(29, RR), P(65, RR)], lw=LF)
    L(ax, [P(27, D1 / 2), P(67, D1 / 2)], lw=LF, ls=DASHDOT)
    for (a, b, rmin) in ((6.7, 10.7, 4.6), (87.3, 92.3, 6.95)):        # filetti ISO 6410: diametro di nocciolo fine
        L(ax, [P(a, rmin), P(b, rmin)], lw=LF)
    tg = math.tan(math.radians(GAM))
    for Xc in (40, 46, 52):
        L(ax, [P(Xc + 3.2 * tg, 0.8), P(Xc - 3.2 * tg, 7.2)], lw=LF)
    sez = [(2, 0), (2, 3.05), (0, 3.05), (0, 4.0), (0.5, 4.5), (6.7, 4.5), (6.7, 5), (29, 5), (29, RR), (65, RR), (65, 7.5),
           (76.3, 7.5), (76.3, 9), (78.3, 9), (78.3, 7.5), (92.3, 7.5), (92.3, 7.0), (93.5, 7.0), (94, 6.5), (94, 3.53),
           (70, 3.53), (69, 3.0), (69, 0)]
    tratteggio(ax, [Pm(X, r) for X, r in sez])
    L(ax, [Pm(29, 4.95), Pm(31.85, RT), Pm(64.65, RT), Pm(65, 7.45), Pm(65, RR)])
    L(ax, [Pm(31.85, RR), Pm(31.85, RT)]); L(ax, [Pm(64.65, RR), Pm(64.65, RT)])
    L(ax, [Pm(27, D1 / 2), Pm(67, D1 / 2)], lw=LF, ls=DASHDOT)
    L(ax, [P(-4, 0), P(98, 0)], lw=LF, ls=DASHDOT)
    zc = Pm(57, 6.4)
    ax.add_patch(Circle(zc, 6.5, fill=False, lw=LF)); T(ax, zc[0] + 5.5, zc[1] - 9, 'Z', 3.5)
    quota_v(ax, Pm(3, 4.5)[1], P(3, 4.5)[1], P(3, 0)[0], 'Ø9', box=True)
    quota_v(ax, Pm(14.7, 5)[1], P(14.7, 5)[1], P(14.7, 0)[0], 'Ø10 js5\n(±0,003)', box=True)
    quota_v(ax, Pm(36, RT)[1], P(36, RT)[1], P(36, 0)[0], 'Ø15,6 h11\n(0/-0,11)', box=True, ty=Pm(0, 2.6)[1])
    quota_v(ax, Pm(71, 7.5)[1], P(71, 7.5)[1], P(71, 0)[0], 'Ø15', box=True)
    quota_v(ax, Pm(77.3, 9)[1], P(77.3, 9)[1], P(77.3, 0)[0], 'Ø18', box=True, ty=P(0, 2.8)[1])
    quota_v(ax, Pm(82.8, 7.5)[1], P(82.8, 7.5)[1], P(82.8, 0)[0], 'Ø15 j5\n(+0,005/-0,003)', box=True, sx=False)
    riferimento(ax, (P(14.7, 0)[0], P(14.7, 5)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (P(85.5, 0)[0], Pm(85.5, 7.5)[1] - 0.1), (0, -1), 'B')
    bx = tolgeo(ax, 24, P(0, 13)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 9)[1]), (P(16.5, 5)[0], P(0, 9)[1]), P(16.5, 5.15)], lw=LF); freccia(ax, P(16.5, 5.15), 0, -1)
    bx = tolgeo(ax, P(97, 0)[0] + 4, P(0, 15)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[0] + 2, bx[1]), P(81, 7.65)], lw=LF); freccia(ax, P(81, 7.65), -0.55, -0.83)
    bx = tolgeo(ax, P(66, 0)[0], P(0, 14)[1], '↗', '0,01', 'A-B')
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 9.6)[1]), (P(78.3, 0)[0] + 0.25, P(0, 9.6)[1])], lw=LF)
    freccia(ax, (P(78.3, 0)[0] + 0.25, P(0, 9.6)[1]), -1, 0)
    bx = tolgeo(ax, P(38, 0)[0], P(0, 11)[1], '↗', '0,02', 'A-B')
    L(ax, [(bx[0] + 3, bx[1]), P(43.5, RT + 0.15)], lw=LF); freccia(ax, P(43.5, RT + 0.15), 0, -1)
    rugosita(ax, Pm(17.5, 5.1), 'Ra 0,4', verso=-1, nota='rettificato')
    rugosita(ax, P(57.5, RT + 0.1), 'Ra 0,4', nota='fianchi rettificati')
    rugosita(ax, P(80.6, 7.6), 'Ra 0,4', nota='rettificato')
    quota_h(ax, P(0, 0)[0], P(94, 0)[0], P(0, 21)[1], '94', yref1=P(0, 4.0)[1] + 0.5, yref2=P(94, 6.5)[1] + 0.5)
    quota_h(ax, P(29, 0)[0], P(65, 0)[0], P(0, 17.5)[1], '36  (b1)', yref1=P(29, 5)[1] + 0.5, yref2=P(65, 7.5)[1] + 0.5)
    yb = Pm(0, 9)[1] - 14
    quota_h(ax, P(0, 0)[0], P(6.7, 0)[0], yb, '6,7', yref1=Pm(0, 4.0)[1] - 0.5, yref2=Pm(6.7, 5)[1] - 0.5)
    quota_h(ax, P(0, 0)[0], P(20, 0)[0], yb - 7, '20 (sede A)', yref1=None, yref2=Pm(20, 5)[1] - 0.5)
    xR = P(94, 0)[0]
    for i, (X, r, s) in enumerate(((92.3, 7.5, '1,7'), (87.3, 7.5, '6,7'), (78.3, 9, '15,7'), (65, 7.5, '29'))):
        quota_h(ax, P(X, 0)[0], xR, yb - 7 * i, s, yref1=Pm(X, r)[1] - 0.5)
    L(ax, [(xR, Pm(94, 6.5)[1] - 0.5), (xR, yb - 23)], lw=LF)
    L(ax, [(P(0, 0)[0], Pm(0, 4.0)[1] - 0.5), (P(0, 0)[0], yb - 9)], lw=LF)
    richiamo(ax, Pm(8.7, 5.0), (24, yb - 34), 'M10×0,75-6g (ghiera KM0), non cementato')
    richiamo(ax, Pm(89.8, 7.5), (P(97, 0)[0] + 30, yb - 30), 'M15×1-6g (ghiera KM02)\nnon cementato', ha='right')
    richiamo(ax, Pm(81, 3.53), (P(97, 0)[0] + 2, yb - 42), ha='right', txt=
             'foro a D: Ø10 H7 (+0,015/0), piano a 3,53 (+0,03/0)\ndall\'asse, ↧25, scarico Ø10,5 sul fondo - nota 3')
    bx = tolgeo(ax, P(52, 0)[0], yb - 54, '↗', '0,01', 'A-B')
    L(ax, [(bx[2], bx[1] + 2.5), (P(75, 0)[0], bx[1] + 2.5), Pm(75, 5.1)], lw=LF); freccia(ax, Pm(75, 5.15), 0, 1)
    T(ax, bx[2] + 2, bx[1] + 1, 'sul Ø10 H7, finito dopo tempra', 2.5)
    richiamo(ax, Pm(1, 3.05), (24, yb - 22), 'Ø6,1 (+0,1/0) ↧2 (magnete encoder)')
    T(ax, P(47, 0)[0], yb - 62, 'meta\' superiore: vista  -  meta\' inferiore: sezione per l\'asse (denti non tratteggiati)', 2.5, ha='center')
    zx, zy, Sz = 345.0, 128.0, 10.0
    T(ax, 286, zy + 36, 'Z  (10:1)  sezione assiale / axial section', 3.5)
    t = math.tan(math.radians(20)); ha, hf = M, 1.25 * M; hu = SX1 / 2
    Zp = lambda u, w: (zx + Sz * u, zy + Sz * w)
    pts = [(-PX, ha), (-PX + hu - ha * t, ha), (-PX + hu + hf * t, -hf), (-hu - hf * t, -hf), (-hu + ha * t, ha),
           (hu - ha * t, ha), (hu + hf * t, -hf), (PX - hu - hf * t, -hf), (PX - hu + ha * t, ha), (PX, ha)]
    L(ax, [Zp(*p) for p in pts])
    L(ax, [Zp(-PX - 0.2, 0), Zp(PX + 0.2, 0)], lw=LF, ls=DASHDOT)
    quota_h(ax, Zp(-hu, 0)[0], Zp(hu, 0)[0], Zp(0, ha)[1] + 8, 'sx1 1,903 (0/-0,02)', yref1=Zp(0, 0)[1], yref2=Zp(0, 0)[1])
    quota_h(ax, Zp(-PX, 0)[0], Zp(0, 0)[0], Zp(0, -hf)[1] - 6, 'px 3,927', yref1=Zp(-PX, ha)[1], yref2=Zp(0, ha)[1], sotto=True)
    xq = Zp(-PX, 0)[0] - 5
    quota_v(ax, Zp(0, 0)[1], Zp(0, ha)[1], xq, '1,25', xref1=Zp(-PX, 0)[0], xref2=Zp(-PX, ha)[0])
    quota_v(ax, Zp(0, -hf)[1], Zp(0, 0)[1], xq, '1,5625', xref1=Zp(-PX + hu + hf * t, -hf)[0])
    T(ax, 286, zy - 28, 'raccordo di piede max R0,3 / root fillet max R0.3', 2.5)
    righe = [('numero dei principi', 'z1', '6'), ('modulo assiale', 'mx', '1,25'), ('diametro primitivo', 'd1', '13,10'),
             ('diametro di testa', 'da1', '15,60 h11'), ('diametro di piede', 'df1', '(9,975)'),
             ('angolo d\'elica', 'γ', v('%.3f' % GAM) + '° DESTRO'), ('forma del fianco DIN 3975', '', 'ZA - nota 4'),
             ('angolo di pressione', 'αx', '20° (αn ' + v('%.2f' % ALFA_N) + '°)'), ('passo assiale / elica', 'px/pz', '3,927 / 23,562'),
             ('spessore assiale', 'sx1', '1,903 (0/-0,02)'), ('spessore normale (rif.)', 'sn1', v('(%.3f)' % SN1)),
             ('misura su 3 fili Ø2,000', 'M', v('%.3f' % M_WIRE) + ' (0/-0,05) n.5'), ('lunghezza filettata', 'b1', '36'),
             ('classe DIN 3974-1:1995', '', '7'), ('ruota coniugata', '', 'RV11-02 / RV11-04 z2 60'),
             ('interasse', 'a', '44,05 (toll. su RV11-06)'), ('gioco previsto sul d2', 'jt', '0,06 - 0,10'),
             ('rendimento inverso', 'η′', ETA)]
    tabella25(ax, 274, 285, righe, 'DATI DELLA VITE / WORM DATA')
    nn = [('1. 16MnCr5 cementato e temprato 58-62 HRC, CHD 0,2-0,35 a 550 HV1\n    misurata a pezzo finito a meta\' fianco; cuore >= 30 HRC.',
           'Case hardened 58-62 HRC, CHD 0.2-0.35 @550 HV1 on the finished mid-flank. No softer alternative.'),
          ('2. Sovrametallo di rettifica 0,05-0,08 per fianco; rettificare fianchi e sedi A, B.', 'Grind flanks and seats A, B after hardening.'),
          ('3. Protetti dalla cementazione: filetti M10 e M15, foro a D, sede magnete.\n    Foro a D stozzato o elettroerosione a tuffo (cieco: non brocciato).',
           'Threads, D-bore, magnet seat kept soft. D-bore slotted or sinker-EDM (blind, no broaching).'),
          ('4. Fianco ZA; ZK o ZI ammessi se vite e creatore hanno la stessa forma.', 'ZK/ZI accepted if worm and hob share the flank form.'),
          ('5. M con 3 fili Ø2,000 LIBERI di allinearsi al vano (~28°): due in vani\n    adiacenti, uno opposto. Fili tenuti a 90° all\'asse: M ~ 18,81, NON vale.',
           'Wires free to align with the groove (~28 deg); fixed perpendicular holder reads ~18.81: not valid.'),
          ('6. Vale il disegno; lo STEP RV11-01 ha gli stessi numeri (sx1 1,903).', 'The drawing governs over the 3D model.')]
    note(ax, 24, 96, nn)
    salva(pdf, fig, 'ASM-STZ-RV11-01_revD')


# ================================================================== ruote
def righe_ruota(variante):
    return [('numero dei denti', 'z2', '60'), ('modulo trasversale', 'mt', '1,25'), ('diametro primitivo', 'd2', '75,00'),
            ('spostamento del profilo', 'x2', '0'), ('diametro di gola', 'dt', '(77,50)'), ('diametro esterno', 'de2', '78,50 h11'),
            ('raggio di gola', 'rk', '5,30'), ('larghezza', 'b2', '14'), ('angolo d\'elica', 'β', v('%.3f' % GAM) + '° DESTRO'),
            ('vite coniugata', '', 'RV11-01 z1 6 ZA'), ('interasse di taglio', 'a', '44,05'),
            ('generazione', '', 'creatore o fly-cutter n.2'), ('gioco sul d2', 'jt', '0,06-0,10 (n.3)'),
            ('impronta di contatto', '', 'nota 3'), ('classe DIN 3974-1:1995', '', '8'), ('rugosita\' fianchi', '', 'Ra <= 1,6'),
            ('rendimento inverso', 'η′', ETA), ('variante', '', variante)]


NOTE_RUOTA = [('1. CuAl10Fe5Ni5-C-GZ (EN 1982, CC333G) o -GC colata continua;\n    Rp0,2 >= 280, Rm >= 650. Certificato del materiale (3.1).',
               'Aluminium bronze CC333G, centrifugal or continuous cast, material certificate EN 10204 3.1.'),
              ('2. Creatore o fly-cutter coniugato a RV11-01, dente nominale px/2, a 44,05.',
               'Hob or fly-cutter matching the worm, nominal tooth, at 44.05. Not 5-axis milled.'),
              ('3. Controllo con RV11-01 a 44,05: jt 0,06-0,10; impronta >= 60 % b2, centrata.',
               'Roll with worm -01 at 44.05: backlash 0.06-0.10, centred contact >= 60 %.'),
              ('4. REVERSIBILE: fianchi lisci, niente bave; teste smussate 0,3×45°.', 'Back-drivable: smooth flanks, tip chamfer 0.3x45.')]


def _sez_ruota(ax, S, profilo_corpo_sopra, profilo_corpo_sotto):
    RO = DE2 / 2
    zg = math.sqrt(RK ** 2 - (A - RO) ** 2)
    gola = [(z, A - math.sqrt(RK ** 2 - z ** 2)) for z in [-zg + 2 * zg * i / 30 for i in range(31)]]
    RF = DF2 / 2
    for s, prof in ((1, profilo_corpo_sopra), (-1, profilo_corpo_sotto)):
        tratteggio(ax, [S(z, s * r) for z, r in prof], verso='\\\\\\\\')
        denti = [(-7, RF), (-7, RO), (-zg, RO)] + gola + [(zg, RO), (7, RO), (7, RF)]
        L(ax, [S(z, s * r) for z, r in denti])
        L(ax, [S(-7.6, s * D2 / 2), S(7.6, s * D2 / 2)], lw=LF, ls=DASHDOT)
        ax.add_patch(Arc(S(0, s * A), 2 * D1, 2 * D1, theta1=180 if s > 0 else 0, theta2=360 if s > 0 else 180, lw=LF, ls=DASHDOT))
    L(ax, [S(-14, 0), S(17, 0)], lw=LF, ls=DASHDOT)
    L(ax, [S(0, -A - 6), S(0, A + 8)], lw=LF, ls=DASHDOT)
    return RO


def tav_anello(pdf):
    rev = [('C', DATA, 'nuovo: anello CuAl su flangia d\'acciaio (variante V1) RV10-02'), ('D', DATA, 'v11: spine alesate a pezzi montati, 4m6×12, Rm 650')]
    fig, ax, _ = foglio('ASM-STZ-RV11-02', 'ANELLO DENTATO z2=60 m1,25 - V1', 'su flangia RV11-03, vite RV11-01, i = 10, reversibile',
                        'CuAl10Fe5Ni5-C-GZ (CC333G) - nota 1', '214 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    cx, cy, S0 = 100.0, 180.0, 2.0
    C = lambda r: r * S0
    ax.add_patch(Circle((cx, cy), C(DE2 / 2), fill=False, lw=LG))
    ax.add_patch(Circle((cx, cy), C(D2 / 2), fill=False, lw=LF, ls=DASHDOT))
    ax.add_patch(Circle((cx, cy), C(30), fill=False, lw=LF, ls=(0, (3 / PT, 1.5 / PT))))
    ax.add_patch(Circle((cx, cy), C(24), fill=False, lw=LG))
    ax.add_patch(Circle((cx, cy), C(27), fill=False, lw=LF, ls=DASHDOT))
    for ang in range(0, 360, 60):
        p = (cx + C(27) * math.cos(math.radians(ang)), cy + C(27) * math.sin(math.radians(ang)))
        ax.add_patch(Circle(p, C(2.25), fill=False, lw=LG))
    for ang in (30, 210):
        p = (cx + C(27) * math.cos(math.radians(ang)), cy + C(27) * math.sin(math.radians(ang)))
        ax.add_patch(Circle(p, C(2.0), fill=False, lw=LG)); L(ax, [(p[0] - 5, p[1]), (p[0] + 5, p[1])], lw=LF, ls=DASHDOT)
    R0 = C(DE2 / 2) + 6
    L(ax, [(cx - R0, cy), (cx + R0, cy)], lw=LF, ls=DASHDOT); L(ax, [(cx, cy - R0), (cx, cy + R0)], lw=LF, ls=DASHDOT)
    traccia(ax, (cx, cy + C(DE2 / 2) + 10), (cx, cy - C(DE2 / 2) - 10), 'A')
    richiamo(ax, (cx + C(27) + C(2.25) * 0.7, cy + C(2.25) * 0.7), (cx + 52, cy + 62), '6× Ø4,5 passanti / thru\n⊕ Ø0,05 A B')
    p30 = (cx + C(27) * math.cos(math.radians(30)), cy + C(27) * math.sin(math.radians(30)))
    richiamo(ax, (p30[0] + 2.5, p30[1] + 2.5), (cx + 52, cy + 45), '2× Ø4 H7 (+0,012/0) passanti, ALESATI\ncon RV11-03 montata (nota 7)')
    T(ax, cx - 30, cy - C(27) - 14, 'PCD Ø54 - 6 fori a 60°, spine a 30° e 210°', 2.5)
    sx, sy, S = 236.0, 180.0, 2.0
    Sp = lambda z, r: (sx + S * z, sy + S * r)
    corpo = [(-7, 30), (-7, DF2 / 2), (7, DF2 / 2), (7, 24), (3, 24), (3, 30)]
    RO = _sez_ruota(ax, Sp, corpo, corpo)
    T(ax, sx - 44, Sp(0, RO)[1] + 22, 'A - A', 5)
    quota_h(ax, Sp(-7, 0)[0], Sp(7, 0)[0], Sp(0, RO)[1] + 21, 'b2 14', yref1=Sp(-7, RO)[1] + 0.5, yref2=Sp(7, RO)[1] + 0.5)
    quota_h(ax, Sp(0, 0)[0], Sp(3, 0)[0], Sp(0, RO)[1] + 13, '3 ±0,02', yref1=Sp(0, A + 8)[1], yref2=Sp(3, 24)[1] + 0.5)
    quota_h(ax, Sp(3, 0)[0], Sp(7, 0)[0], Sp(0, -RO)[1] - 8, '4', yref1=Sp(3, -24)[1] - 0.5, yref2=Sp(7, -24)[1] - 0.5, sotto=True)
    xr = Sp(7, 0)[0]
    for i, (r, z, txt) in enumerate(((24, 7, 'Ø48'), (30, -7, 'Ø60 H7 (+0,030/0)'), (RO, 7, 'Ø78,5 h11 (0/-0,19)'))):
        quota_v(ax, Sp(0, -r)[1], Sp(0, r)[1], xr + 10 + 9 * i, txt, xref1=Sp(z, -r)[0] + 0.5, xref2=Sp(z, r)[0] + 0.5, sx=False)
    riferimento(ax, (Sp(-3, 0)[0], Sp(0, -30)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (Sp(3, 0)[0] + 0.1, Sp(0, 27)[1]), (1, 0.0001), 'B')
    bx = tolgeo(ax, Sp(-7, 0)[0] - 46, Sp(0, RO + 4)[1], '↗', '0,02', 'A')
    L(ax, [(bx[2], bx[1] + 2.5), (Sp(-5.5, 0)[0], bx[1] + 2.5), Sp(-5.5, RO + 0.15)], lw=LF); freccia(ax, Sp(-5.5, RO + 0.15), 0, -1)
    bx = tolgeo(ax, Sp(-7, 0)[0] - 46, Sp(0, -12)[1], '⊥', '0,01', 'A')
    L(ax, [(bx[2], bx[1] + 2.5), (Sp(3, 0)[0] + 0.2, bx[1] + 2.5), Sp(3, -27)], lw=LF); freccia(ax, Sp(3, -27), 0, -1)
    rugosita(ax, Sp(-5, -29.9), 'Ra 1,6', verso=1)
    T(ax, sx - 40, 86, 'Piano medio dei denti a 3 ±0,02 dalla faccia B.', 3.5)
    tabella25(ax, 274, 285, righe_ruota('V1 anello su flangia'), 'DATI DELLA RUOTA / WHEEL DATA')
    nn = NOTE_RUOTA + [('5. Denti tagliati con l\'anello centrato in A, battuta B.', 'Hob on an arbor in A, face B on shoulder.'),
                       ('6. Su RV11-03 (Ø60 H7/k6): 6 viti M4×10 ISO 4762 8.8 a 2,6 Nm + Loctite 243.', 'Assembly: 6 M4x10 8.8 at 2.6 Nm + Loctite 243.'),
                       ('7. Fori spina Ø4 H7 alesati con RV11-03 montata; spine ISO 8734 4m6×12.', 'Dowel holes reamed with -03 assembled.')]
    note(ax, 24, 80, nn)
    salva(pdf, fig, 'ASM-STZ-RV11-02_revD')


# ================================================================== alberi (z del pezzo -> x del foglio)
def _albero(ax, x0, y0, prof, S=2.0):
    P = lambda z, r: (x0 + S * z, y0 + S * r)
    L(ax, [P(z, r) for z, r in prof])
    L(ax, [P(z, -r) for z, r in prof])
    for z, r in prof:
        if r > 0.1:
            L(ax, [P(z, -r), P(z, r)], lw=LG)
    zs = [z for z, r in prof]
    L(ax, [P(min(zs) - 3, 0), P(max(zs) + 3, 0)], lw=LF, ls=DASHDOT)
    return P


def tav_albero(pdf, numero, variante):
    v1 = variante == 'V1'
    rev = [('C', DATA, 'nuovo: albero ruota v10 %s (RV10)' % variante),
           ('D', DATA, 'v11: 6203 fisso + DIN 471-17, 6002 flottante sede 9, %s' % ('flangia k6' if v1 else 'mozzo 22,2, linguetta A 6×6×22'))]
    fig, ax, _ = foglio(numero, 'ALBERO RUOTA %s' % ('CON FLANGIA - V1' if v1 else 'V2'),
                        'per %s; uscita Ø16 linguetta 5×5' % ('anello RV11-02' if v1 else 'ruota RV11-04'),
                        '42CrMo4+QT (EN 10083-3) 28-32 HRC', '290 g' if v1 else '137 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    x0, y0, S = 150.0, 195.0, 2.0
    zs = -8.2
    if v1:
        prof = [(-56.5, 0), (-56.5, 7.5), (-56, 8), (-23.3, 8), (-23.3, 8.5), (zs, 8.5), (zs, 10), (-6.5, 10), (-6.5, 29.5),
                (-6, 30), (2.5, 30), (3, 29.5), (3, 10), (17, 10), (17, 7.5), (25.5, 7.5), (26, 7), (26, 0)]
    else:
        prof = [(-56.5, 0), (-56.5, 7.5), (-56, 8), (-23.3, 8), (-23.3, 8.5), (zs, 8.5), (zs, 9), (14, 9), (14, 10), (17, 10),
                (17, 7.5), (25.5, 7.5), (26, 7), (26, 0)]
    P = _albero(ax, x0, y0, prof, S)
    nasc = (0, (3 / PT, 1.5 / PT))
    if v1:
        for k in (1, -1):
            L(ax, [P(-6.5, k * 22), P(-2, k * 22), P(-2, k * 10)], lw=LF, ls=nasc)
    for k in (1, -1):                                            # gola DIN 471-17
        L(ax, [P(-21.8, k * 8.5), P(-21.8, k * 8.1), P(-20.7, k * 8.1), P(-20.7, k * 8.5)], lw=LG)
    for k in (1, -1):
        L(ax, [P(-54.5 + 2.5, k * 2.5), P(-26.5 - 2.5, k * 2.5)], lw=LG)
    ax.add_patch(Arc(P(-52, 0), 2 * 2.5 * S, 2 * 2.5 * S, theta1=90, theta2=270, lw=LG))
    ax.add_patch(Arc(P(-29, 0), 2 * 2.5 * S, 2 * 2.5 * S, theta1=-90, theta2=90, lw=LG))
    if not v1:
        for k in (1, -1):
            L(ax, [P(-8.0 + 3, k * 3), P(14.0 - 3, k * 3)], lw=LG)
        ax.add_patch(Arc(P(-5.0, 0), 2 * 3 * S, 2 * 3 * S, theta1=90, theta2=270, lw=LG))
        ax.add_patch(Arc(P(11.0, 0), 2 * 3 * S, 2 * 3 * S, theta1=-90, theta2=90, lw=LG))
    d = [(-14.5, 8.5, 'Ø17 k5\n(+0,009/+0,001)'), (21.5, 7.5, 'Ø15 j5\n(+0,005/-0,003)')]
    d.append((10, 10, 'Ø20') if v1 else (15.5, 10, 'Ø20'))
    d.append((-1.5, 30, 'Ø60 k6 (+0,021/+0,002)') if v1 else (2, 9, 'Ø18 m6\n(+0,018/+0,007)'))
    for z, r, txt in d:
        quota_v(ax, P(z, -r)[1], P(z, r)[1], P(z, 0)[0], txt, box=True, sx=True)
    quota_v(ax, P(-40, -8)[1], P(-40, 8)[1], P(-40, 0)[0] - 14, 'Ø16 h6 (0/-0,011)', xref1=P(-40, 0)[0], xref2=P(-40, 0)[0])
    riferimento(ax, (P(-16.5, 0)[0], P(0, 8.5)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (P(19, 0)[0], P(0, -7.5)[1] - 0.1), (0, -1), 'B')
    rugosita(ax, P(-11, 8.6), 'Ra 0,4', verso=1)
    rugosita(ax, P(23, -7.6), 'Ra 0,4', verso=-1)
    bx = tolgeo(ax, P(-56, 0)[0], P(0, 21)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[2], bx[1] + 2.5), (P(-18.5, 0)[0], bx[1] + 2.5), P(-18.5, 8.65)], lw=LF); freccia(ax, P(-18.5, 8.65), 0, -1)
    bx = tolgeo(ax, P(28, 0)[0], P(0, -16)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[0], bx[1] + 2.5), (P(22.5, 0)[0], bx[1] + 2.5), P(22.5, -7.65)], lw=LF); freccia(ax, P(22.5, -7.65), 0, 1)
    bx = tolgeo(ax, P(-56, 0)[0], P(0, 12)[1], '↗', '0,02', 'A-B')
    L(ax, [(bx[2], bx[1] + 2.5), (P(-47, 0)[0], bx[1] + 2.5), P(-47, 8.15)], lw=LF); freccia(ax, P(-47, 8.15), 0, -1)
    if v1:
        bx = tolgeo(ax, P(6, 0)[0], P(0, 38)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[0] + 3, bx[1]), P(3.2, 26)], lw=LF); freccia(ax, P(3.2, 26), -0.3, -1)
        T(ax, bx[2] + 2, bx[1] + 1, 'B\' = faccia appoggio anello', 2.5)
        bx = tolgeo(ax, P(-30, 0)[0], P(0, 38)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[2] - 3, bx[1]), P(-1.5, 30.2)], lw=LF); freccia(ax, P(-1.5, 30.2), 0.4, -1)
    else:
        bx = tolgeo(ax, P(6, 0)[0], P(0, 24)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[0] + 3, bx[1]), P(14.2, 9.6)], lw=LF); freccia(ax, P(14.2, 9.6), -0.3, -1)
        T(ax, bx[2] + 2, bx[1] + 1, 'C\' = battuta del mozzo', 2.5)
    # lunghezze: V1 dalla spalla del 6203 (z -8,2), V2 dalla battuta del mozzo (z 14)
    zr = zs if v1 else 14.0
    rmin = -30 if v1 else -10
    yb = P(0, rmin)[1] - 10
    if v1:
        marks = [(-56.5, '48,3'), (-23.3, '15,1'), (-20.7, '12,5 (+0,1/0)'), (-6.5, '1,7'), (3, '11,2 ±0,02'), (17, '25,2'), (26, '34,2')]
    else:
        marks = [(-56.5, '70,5'), (-23.3, '37,3'), (-20.7, '34,7 (+0,1/0)'), (zs, '22,2 ±0,02'), (17, '3'), (26, '12')]
    xr = P(zr, 0)[0]
    L(ax, [(xr, P(0, rmin)[1] - 0.5), (xr, yb - 7 * (len(marks) - 1) - 2)], lw=LF)
    for i, (z, s_) in enumerate(marks):
        a, b = sorted((xr, P(z, 0)[0]))
        rr = [r for zz, r in prof if abs(zz - z) < 0.01]
        yref = P(0, -max(rr) if rr else -8.1)[1] - 0.5
        quota_h(ax, a, b, yb - 7 * i, s_, yref1=yref if z < zr else None, yref2=yref if z > zr else None)
    richiamo(ax, P(-40, 2.6), (P(-40, 0)[0] - 30, P(0, 22)[1] + 12),
             'cava DIN 6885-1 A 5×5×28: 5 P9 (-0,012/-0,042)\nt1 3,0 (+0,1/0)  ≡ 0,02 A, da 2 a 30 dall\'estremita\'')
    richiamo(ax, P(-21.2, -8.1), (P(-21.2, 0)[0] - 20, P(0, -16)[1] - 22), 'gola DIN 471-17: Ø16,2 h11 × 1,1 H13', ha='right')
    if not v1:
        richiamo(ax, P(3, 3.1), (P(8, 0)[0] + 24, P(0, 30)[1]),
                 'cava DIN 6885-1 A 6×6×22 fresata a dito\n6 P9 (-0,012/-0,042), t1 3,5 (+0,1/0)  ≡ 0,02 A\nda 0,2 dalla spalla a 22 dalla battuta C\'')
    if v1:
        fx, fy = 340.0, 128.0
        T(ax, 300, fy + 40, 'FLANGIA vista da B\' (1:1)', 3.5)
        ax.add_patch(Circle((fx, fy), 30, fill=False, lw=LG)); ax.add_patch(Circle((fx, fy), 10, fill=False, lw=LG))
        ax.add_patch(Circle((fx, fy), 27, fill=False, lw=LF, ls=DASHDOT))
        for ang in range(0, 360, 60):
            q = (fx + 27 * math.cos(math.radians(ang)), fy + 27 * math.sin(math.radians(ang)))
            ax.add_patch(Circle(q, 2.0, fill=False, lw=LF)); ax.add_patch(Circle(q, 1.65, fill=False, lw=LG))
        for ang in (30, 210):
            q = (fx + 27 * math.cos(math.radians(ang)), fy + 27 * math.sin(math.radians(ang)))
            ax.add_patch(Circle(q, 2.0, fill=False, lw=LG))
        L(ax, [(fx - 34, fy), (fx + 34, fy)], lw=LF, ls=DASHDOT); L(ax, [(fx, fy - 34), (fx, fy + 34)], lw=LF, ls=DASHDOT)
        T(ax, 272, 88, '6× M4-6H ↧8 / Ø3,3 ↧9, PCD 54 a 0°/60°  ⊕ Ø0,05 A B\'', 2.5)
        T(ax, 272, 83, '2× Ø4 H7 ↧8, PCD 54 a 30° e 210°, alesati con RV11-02 montato', 2.5)
    nn = [('1. 42CrMo4+QT 28-32 HRC. Sedi A, B rettificate Ra 0,4.', 'Quenched and tempered; grind bearing seats.'),
          ('2. Gole di scarico DIN 509 E 0,4×0,2 ammesse alle spalle.', 'Undercuts DIN 509 E allowed.'),
          ('3. Catena assiale e spessori: tavola d\'assieme RV11-08.', 'Axial chain and shims: assembly RV11-08.'),
          ('4. Mozzo del giunto sul Ø16: acciaio, a morsetto + linguetta (RV11-08).', 'Coupling hub on Ø16: steel, clamping + key.')]
    nn.append(('5. Alleggerimento sotto la flangia Ø20-Ø44 prof. 4,5.', None) if v1 else
              ('5. Ruota su Ø18 m6: Loctite 638 + attivatore 7649 + linguetta A.', 'Wheel on Ø18 m6, Loctite 638 + key.'))
    note(ax, 24, 72, nn)
    salva(pdf, fig, numero + '_revD')


# ================================================================== 04 RUOTA V2
def tav_ruota_v2(pdf):
    rev = [('C', DATA, 'nuovo: ruota CuAl in un pezzo (V2) RV10-04'), ('D', DATA, 'v11: anima 8, mozzo 22,2, naso 8,2 dal piano medio')]
    fig, ax, _ = foglio('ASM-STZ-RV11-04', 'RUOTA PER VITE z2=60 m1,25 - V2', 'in un pezzo su albero RV11-05, vite RV11-01, i = 10',
                        'CuAl10Fe5Ni5-C-GZ (CC333G) - nota 1', '~395 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    cx, cy, S0 = 100.0, 180.0, 2.0
    C = lambda r: r * S0
    ax.add_patch(Circle((cx, cy), C(DE2 / 2), fill=False, lw=LG))
    ax.add_patch(Circle((cx, cy), C(D2 / 2), fill=False, lw=LF, ls=DASHDOT))
    ax.add_patch(Circle((cx, cy), C(30), fill=False, lw=LG)); ax.add_patch(Circle((cx, cy), C(16), fill=False, lw=LG))
    rb_, bk, tk = 9.0, 6.0, 9.0 + 2.8
    a0 = math.degrees(math.asin((bk / 2) / rb_))
    ax.add_patch(Arc((cx, cy), C(2 * rb_), C(2 * rb_), theta1=90 + a0, theta2=90 - a0 + 360, lw=LG))
    yk0 = cy + C(math.sqrt(rb_ ** 2 - (bk / 2) ** 2))
    L(ax, [(cx - C(bk / 2), yk0), (cx - C(bk / 2), cy + C(tk)), (cx + C(bk / 2), cy + C(tk)), (cx + C(bk / 2), yk0)])
    R0 = C(DE2 / 2) + 6
    L(ax, [(cx - R0, cy), (cx + R0, cy)], lw=LF, ls=DASHDOT); L(ax, [(cx, cy - R0), (cx, cy + R0)], lw=LF, ls=DASHDOT)
    traccia(ax, (cx, cy + C(DE2 / 2) + 10), (cx, cy - C(DE2 / 2) - 10), 'A')
    quota_h(ax, cx - C(bk / 2), cx + C(bk / 2), cy + C(tk) + 9, '6 P9 (-0,012/-0,042)', yref1=cy + C(tk), yref2=cy + C(tk))
    quota_v(ax, cy - C(rb_), cy + C(tk), cx - C(16) - 8, '20,8 (+0,1/0)', xref1=cx - C(2), xref2=cx - C(bk / 2))
    ang = math.radians(-60)
    richiamo(ax, (cx + C(rb_) * math.cos(ang), cy + C(rb_) * math.sin(ang)), (cx + 25, cy - 52), 'Ø18 H7 (+0,018/0) Ra 1,6\ncava brocciata ≡ 0,02 A')
    ang = math.radians(240)
    riferimento(ax, (cx + C(rb_) * math.cos(ang), cy + C(rb_) * math.sin(ang)), (math.cos(ang), math.sin(ang)), 'A')
    sx, sy, S = 214.0, 175.0, 2.0
    Sp = lambda z, r: (sx + S * z, sy + S * r)
    zn, zt = -8.2, 14.0
    sopra = [(zn, tk), (zn, 10.5), (-7, 10.5), (-7, 16), (-4, 16), (-4, 30), (-7, 30), (-7, DF2 / 2), (7, DF2 / 2), (7, 30),
             (4, 30), (4, 16), (zt, 16), (zt, tk)]
    sotto = [(z, rb_ if r == tk else r) for z, r in sopra]
    RO = _sez_ruota(ax, Sp, sopra, sotto)
    rk_ = math.sqrt(rb_ ** 2 - (bk / 2) ** 2)
    L(ax, [Sp(zn, rk_), Sp(zt, rk_)])
    T(ax, sx - 44, Sp(0, RO)[1] + 22, 'A - A', 5)
    quota_h(ax, Sp(-7, 0)[0], Sp(7, 0)[0], Sp(0, RO)[1] + 21, 'b2 14', yref1=Sp(-7, RO)[1] + 0.5, yref2=Sp(7, RO)[1] + 0.5)
    quota_h(ax, Sp(zn, 0)[0], Sp(0, 0)[0], Sp(0, RO)[1] + 13, '8,2 ±0,02', yref1=Sp(zn, 10.5)[1] + 0.5, yref2=Sp(0, A + 8)[1])
    quota_h(ax, Sp(zn, 0)[0], Sp(zt, 0)[0], Sp(0, -RO)[1] - 8, '22,2 h9 (0/-0,052)', yref1=Sp(zn, -10.5)[1] - 0.5, yref2=Sp(zt, -16)[1] - 0.5, sotto=True)
    quota_h(ax, Sp(-4, 0)[0], Sp(4, 0)[0], Sp(0, -RO)[1] - 16, 'anima 8', yref1=Sp(-4, -30)[1] - 0.5, yref2=Sp(4, -30)[1] - 0.5, sotto=True)
    xr = Sp(zt, 0)[0]
    for i, (r, z, txt) in enumerate(((10.5, zn, 'Ø21'), (16, zt, 'Ø32'), (30, 4, 'Ø60'), (RO, 7, 'Ø78,5 h11 (0/-0,19)'))):
        quota_v(ax, Sp(0, -r)[1], Sp(0, r)[1], xr + 8 + 8 * i, txt, xref1=Sp(z, -r)[0] + 0.5, xref2=Sp(z, r)[0] + 0.5, sx=False)
    riferimento(ax, (Sp(zn, 0)[0] - 0.1, Sp(0, -10)[1]), (-1, 0), 'B')
    bx = tolgeo(ax, Sp(-8, 0)[0] - 34, Sp(0, -24)[1], '↗', '0,01', 'A')
    L(ax, [(bx[2] - 3, bx[3]), (bx[2] - 3, Sp(0, 13)[1]), (Sp(zt, 0)[0] + 0.2, Sp(0, 13)[1])], lw=LF); freccia(ax, (Sp(zt, 0)[0] + 0.2, Sp(0, 13)[1]), -1, 0)
    bx = tolgeo(ax, Sp(-7, 0)[0] - 46, Sp(0, RO + 4)[1], '↗', '0,02', 'A')
    L(ax, [(bx[2], bx[1] + 2.5), (Sp(-5.5, 0)[0], bx[1] + 2.5), Sp(-5.5, RO + 0.15)], lw=LF); freccia(ax, Sp(-5.5, RO + 0.15), 0, -1)
    T(ax, 120, 86, 'Piano medio dei denti a 8,2 ±0,02 da B.', 3.5)
    tabella25(ax, 274, 285, righe_ruota('V2 in un pezzo'), 'DATI DELLA RUOTA / WHEEL DATA')
    nn = NOTE_RUOTA + [('5. Denti tagliati su mandrino espansibile in A, battuta B.', 'Hob on an expanding arbor in A.'),
                       ('6. Su RV11-05: Loctite 638 + attivatore + linguetta A 6×6×22.', 'Fit with Loctite 638 + activator + key.')]
    note(ax, 24, 80, nn)
    salva(pdf, fig, 'ASM-STZ-RV11-04_revD')


# ================================================================== sezioni dallo STEP
def _sezioni(shape, normale, d, piano):
    import FreeCAD
    out = []
    for w in shape.slice(FreeCAD.Vector(*normale), d):
        pts = w.discretize(Deflection=0.02)
        out.append([piano(p) for p in pts])
    return out


def _disegna_sezione(ax, contorni, O, S=1.0, hatch='////', lw=None):
    verts, codes = [], []
    for c in contorni:
        q = [(O[0] + S * u, O[1] + S * w) for u, w in c]
        verts += q + [q[0]]
        codes += [Path.MOVETO] + [Path.LINETO] * (len(q) - 1) + [Path.CLOSEPOLY]
        L(ax, q + [q[0]], lw=lw or LG)
    if hatch and verts:
        ax.add_patch(PathPatch(Path(verts, codes), fill=False, hatch=hatch, lw=0))


def tav_vasca(pdf):
    import Part
    c = Part.read(os.path.join(STEP, 'ASM-STZ-RV11-06_vasca_6082.step'))
    rev = [('A', '18/12/2026', 'v9d (disegno_vasca_v9d)'), ('C', DATA, 'v10 RV10-06: interasse e profondita\' tollerati'),
           ('D', DATA, 'v11: sedi 7000AC/7002AC a O, 6203 fisso con labbro, M4 ↧4,7, posizioni ⊕')]
    fig, ax, _ = foglio('ASM-STZ-RV11-06', 'VASCA RIDUTTORE 1:10', 'per vite RV11-01, alberi RV11-03/05, coperchio RV11-07',
                        'EN AW-6082-T6 (o 6061-T6) - nota 1', '409 g', '1-2 (prototipo)', 'Ra 3,2', rev, scala='1:1')
    # --- E-E: pianta tagliata sotto il piano del coperchio (fori M3, spine, contorno)
    O0 = (85.0, 188.0)
    _disegna_sezione(ax, _sezioni(c, (0, 0, 1), 15.0, lambda p: (p.x, p.y)), O0)
    T(ax, O0[0] - 48, O0[1] + 78, 'E - E', 5)
    for (u0, u1), (w0, w1) in (((-52, 52), (0, 0)), ((-52, 52), (A, A)), ((0, 0), (-50, 76))):
        L(ax, [(O0[0] + u0, O0[1] + w0), (O0[0] + u1, O0[1] + w1)], lw=LF, ls=DASHDOT)
    T(ax, O0[0] + 1, O0[1] - 49, 'D', 3.5); T(ax, O0[0] - 56, O0[1] + A + 1, 'C', 3.5)
    T(ax, O0[0] - 50, O0[1] - 56, 'fori in tabella: X, Y dal riferimento D (asse ruota), Y verso C', 2.5)
    # --- A-A: piano per l'asse vite C
    O1 = (205.0, 188.0)
    _disegna_sezione(ax, _sezioni(c, (0, 0, 1), 0.0, lambda p: (p.x, p.y)), O1)
    T(ax, O1[0] - 48, O1[1] + 78, 'A - A', 5)
    L(ax, [(O1[0] - 52, O1[1] + A), (O1[0] + 52, O1[1] + A)], lw=LF, ls=DASHDOT)
    traccia(ax, (O1[0], O1[1] - 47), (O1[0], O1[1] + 74), 'B')
    L(ax, [(O1[0] - 52, O1[1]), (O1[0] + 2, O1[1])], lw=LF, ls=DASHDOT)
    quota_v(ax, O1[1], O1[1] + A, O1[0] - 58, 'a 44,05 (+0,03/0)', xref1=O1[0] - 50, xref2=O1[0] - 50)
    quota_v(ax, O1[1] + A - 13, O1[1] + A + 13, O1[0] - 38, 'Ø26 J7 (+0,012/-0,009)', xref1=O1[0] - 42, xref2=O1[0] - 42, sx=False)
    quota_h(ax, O1[0] - 28.3, O1[0], O1[1] + A + 33, '28,3 ±0,02', yref1=O1[1] + A + 13, yref2=O1[1] + A + 26)
    quota_h(ax, O1[0], O1[0] + 31.3, O1[1] + A + 33, '31,3 ±0,02', yref1=None, yref2=O1[1] + A + 16)
    quota_v(ax, O1[1] + A - 16, O1[1] + A + 16, O1[0] + 40, 'Ø32 J7 (+0,014/-0,011)', xref1=O1[0] + 44, xref2=O1[0] + 44)
    riferimento(ax, (O1[0] - 44, O1[1] + A - 13.1), (0, -1), 'C')
    bx = tolgeo(ax, O1[0] + 10, O1[1] + 6, '◎', 'Ø0,01', 'C')
    L(ax, [(bx[2], bx[1] + 2.5), (O1[0] + 37, bx[1] + 2.5), (O1[0] + 37, O1[1] + A - 16.1)], lw=LF); freccia(ax, (O1[0] + 37, O1[1] + A - 16.1), 0, 1)
    richiamo(ax, (O1[0] - 26, O1[1] + A + 8.5), (O1[0] - 30, O1[1] + 88), 'passaggio Ø17 / Ø24', ha='right')
    richiamo(ax, (O1[0] + 31, O1[1] + 22), (O1[0] - 62, O1[1] - 62),
             '4× Ø4,5 passanti, lamatura Ø8 ↧4,7 dall\'interno\nPCD 44 a 45° su C (motore, M4×18 DIN 7984)')
    # --- B-B: piano per l'asse ruota D
    O2 = (85.0, 100.0)
    _disegna_sezione(ax, _sezioni(c, (1, 0, 0), 0.0, lambda p: (p.y, p.z)), O2)
    T(ax, O2[0] - 48, O2[1] + 26, 'B - B', 5)
    traccia(ax, (O2[0] - 52, O2[1]), (O2[0] + 82, O2[1]), 'A')
    traccia(ax, (O2[0] - 52, O2[1] + 15), (O2[0] + 82, O2[1] + 15), 'E')
    L(ax, [(O2[0], O2[1] - 30), (O2[0], O2[1] + 24)], lw=LF, ls=DASHDOT)
    L(ax, [(O2[0] + A, O2[1] - 4), (O2[0] + A, O2[1] + 4)], lw=LF, ls=DASHDOT)
    T(ax, O2[0] + A + 2, O2[1] + 2, 'C', 3.5)
    riferimento(ax, (O2[0] - 20.1, O2[1] - 15), (-1, 0.0001), 'D')
    quota_v(ax, O2[1] - 8.5, O2[1], O2[0] + 92, '8,5 ±0,02', xref1=O2[0] + 17, xref2=O2[0] + A + 4, sx=False)
    quota_v(ax, O2[1], O2[1] + 20, O2[0] + 100, '20 ±0,02', xref1=O2[0] + A + 4, xref2=O2[0] + 72.15, sx=False)
    quota_v(ax, O2[1] - 20.5, O2[1] - 8.5, O2[0] + 84, '12,1 (+0,05/0)', xref1=O2[0] + 21.25, xref2=O2[0] + 20, sx=False)
    quota_h(ax, O2[0] - 20, O2[0] + 20, O2[1] - 34, 'Ø40 J7 (+0,014/-0,011)', yref1=O2[1] - 20, yref2=O2[1] - 20, sotto=True)
    richiamo(ax, (O2[0] - 17, O2[1] - 8.0), (O2[0] - 26, O2[1] - 30), 'labbro Ø34', ha='right')
    richiamo(ax, (O2[0] + 21.25, O2[1] - 21.4), (O2[0] + 56, O2[1] - 40), 'gola DIN 472-40: Ø42,5 H11 × 1,85 H13')
    bx = tolgeo(ax, O2[0] + 26, O2[1] - 30, '⊥', '0,01', 'C')
    L(ax, [(bx[0], bx[1] + 2.5), (O2[0] + 20.5, bx[1] + 2.5), (O2[0] + 20.5, O2[1] - 14)], lw=LF); freccia(ax, (O2[0] + 20.5, O2[1] - 14), 0, 1)
    righe = [('interasse vite-ruota', 'a', '44,05 (+0,03/0)'), ('sede 7000AC (-X)', '', 'Ø26 J7, spalla 28,3 ±0,02 da D'),
             ('sede 7002AC (motore)', '', 'Ø32 J7, spalla 31,3 ±0,02 da D'), ('sede 6203 (fisso)', '', 'Ø40 J7, labbro 8,5 ±0,02 da C'),
             ('asse D', '', '⊥ 0,01 C, stessa presa'), ('piano coperchio', '', '20 ±0,02 da C'), ('rugosita\' sedi', '', 'Ra 1,6')]
    yy = tabella25(ax, 272, 285, righe, 'SEDI / SEATS', w=(62, 74))
    fori = [('M3-6H ↧8 / Ø2,5 ↧10', x, y) for x, y in [(0.0, -42.5), (30.05, -30.05), (-45.0, 25.0), (45.0, 25.0), (-30.0, A + 25.6), (0.0, A + 25.6)]]
    fori += [('Ø4 H7 ↧6 ⊕Ø0,02 C D', x, y) for x, y in [(-30.05, -30.05), (30.0, A + 25.6)]]
    fori += [('M5-6H ↧10 / Ø4,2 ↧13 sotto', x, y) for x, y in [(41.5, 25.0), (41.5, 63.0), (-43.5, 25.0), (-43.5, 63.0)]]
    fori += [('M3-6H ↧7 faccia -X', -47.5, A - 19.0), ('M3-6H ↧7 faccia -X', -47.5, A + 19.0)]
    righe2 = [(f, '', v('X %.2f  Y %.2f' % (x, y))) for f, x, y in fori]
    tabella25(ax, 272, yy - 3, righe2, 'FORI / HOLES (da D, ⊕Ø0,2 se non indicato)', w=(62, 74), passo=4.6)
    nn = [('1. 6082-T6; sedi C e D e spalle nella\n    stessa presa (4 assi); tasche R4.', 'Bores C, D and shoulders in one setup.'),
          ('2. Motore: nessun centraggio sulla vasca;\n    si centra sulla vite (RV11-08 nota 7).', 'Motor centres on the worm, not on the housing.'),
          ('3. Spigoli vivi delle sedi smussati 0,3.', None),
          ('4. Quote non indicate dallo STEP RV11-06;\n    vale il disegno.', 'Undimensioned: STEP; the drawing governs.')]
    note(ax, 274, 152, nn)
    salva(pdf, fig, 'ASM-STZ-RV11-06_revD')


def tav_coperchio(pdf):
    import Part
    k = Part.read(os.path.join(STEP, 'ASM-STZ-RV11-07_coperchio_6082.step'))
    rev = [('A', '18/12/2026', 'v9e (disegno_coperchio_v9e)'), ('C', DATA, 'v10 RV10-07'),
           ('D', DATA, 'v11: quotato per intero, sede H7 ↧6,5 (6002 flottante), spine ⊕, M3×14')]
    fig, ax, _ = foglio('ASM-STZ-RV11-07', 'COPERCHIO PIATTO', 'per vasca RV11-06; sede 6002 flottante dell\'albero ruota',
                        'EN AW-6082-T6 lastra 8 - nota 1', '199 g', '1-2 (prototipo)', 'Ra 3,2', rev, scala='1:1')
    O1 = (110.0, 160.0)
    _disegna_sezione(ax, _sezioni(k, (0, 0, 1), 27.0, lambda p: (p.x, p.y)), O1, hatch=None)
    ax.add_patch(Circle(O1, 16, fill=False, lw=LF, ls=(0, (3 / PT, 1.5 / PT))))
    T(ax, O1[0] - 75, O1[1] + 98, 'vista dall\'alto (sede Ø32 nascosta)', 3.5)
    L(ax, [(O1[0] - 54, O1[1]), (O1[0] + 54, O1[1])], lw=LF, ls=DASHDOT); L(ax, [(O1[0], O1[1] - 50), (O1[0], O1[1] + 78)], lw=LF, ls=DASHDOT)
    traccia(ax, (O1[0], O1[1] - 52), (O1[0], O1[1] + 80), 'B')
    quota_h(ax, O1[0] - 47.5, O1[0] + 47.5, O1[1] + 82, '95', yref1=O1[1] + 66, yref2=O1[1] + 66)
    quota_v(ax, O1[1], O1[1] + 72.15, O1[0] + 60, '72,15', xref1=O1[0] + 2, xref2=O1[0] + 42, sx=False)
    richiamo(ax, (O1[0] - 45 * math.cos(math.radians(60)), O1[1] - 45 * math.sin(math.radians(60))), (O1[0] - 40, O1[1] - 60), 'R45 (centro D)', ha='right')
    richiamo(ax, (O1[0] + 41.5 + 6 * 0.707, O1[1] + 66.15 + 6 * 0.707), (O1[0] + 62, O1[1] + 90), '2× R6')
    richiamo(ax, (O1[0] - 45.62, O1[1] + 14.40), (O1[0] - 62, O1[1] + 6), '4× R4 tangenti', ha='right')
    riferimento(ax, (O1[0] - 30.05 - 2.0, O1[1] - 30.05), (-1, 0.0001), 'E')
    riferimento(ax, (O1[0] + 30.0 + 2.0, O1[1] + 69.65), (1, 0.0001), 'F')
    fori = [('6× Ø3,4 passanti (M3×14)', [(0.0, -42.5), (30.05, -30.05), (-45.0, 25.0), (45.0, 25.0), (-30.0, 69.65), (0.0, 69.65)], '⊕Ø0,2 E F'),
            ('2× Ø4 H7 (+0,012/0) passanti = E, F', [(-30.05, -30.05), (30.0, 69.65)], ''),
            ('4× Ø8 passanti (accesso M5)', [(-47.75, 11.01), (-43.5, 17.79), (43.5, 17.79), (47.75, 11.01)], '⊕Ø0,3'),
            ('2× Ø12 passanti (accesso M5)', [(-41.5, 66.15), (41.5, 66.15)], '⊕Ø0,3')]
    righe = []
    for desc, pts, tol in fori:
        for i, (x, y) in enumerate(pts):
            righe.append((desc + '  ' + tol if i == 0 else '', '', v('X %.2f  Y %.2f' % (x, y))))
    righe.append(('sede Ø32 H7 (+0,025/0) ↧6,5 ±0,02, ⊕Ø0,02 E F', '', 'X 0  Y 0 (D)'))
    tabella25(ax, 238, 285, righe, 'FORI / HOLES  (X, Y dal centro della sede D)', w=(118, 52), passo=4.6)
    O2 = (110.0, 78.0)
    _disegna_sezione(ax, _sezioni(k, (1, 0, 0), 0.0, lambda p: (p.y, p.z - 20.0)), O2, S=1.0)
    T(ax, O2[0] - 50, O2[1] + 14, 'B - B', 5)
    quota_v(ax, O2[1], O2[1] + 6.5, O2[0] - 24, '6,5 ±0,02', xref1=O2[0] - 16, xref2=O2[0] - 16)
    quota_v(ax, O2[1], O2[1] + 8, O2[0] + 80, '8', xref1=O2[0] + 72, xref2=O2[0] + 72, sx=False)
    quota_h(ax, O2[0] - 16, O2[0] + 16, O2[1] - 8, 'Ø32 H7 (+0,025/0)', yref1=O2[1], yref2=O2[1], sotto=True)
    rugosita(ax, (O2[0] + 16, O2[1] + 3), 'Ra 1,6', verso=1)
    nn = [('1. Lastra 6082-T6 spessore 8, fresata. Faccia inferiore\n    planare 0,02 (appoggio sulla vasca).', 'Plate 8 mm; bottom face flat 0.02.'),
          ('2. 6002 FLOTTANTE: anello esterno libero nella sede H7,\n    luce assiale >= 0,5 sopra (nessuno spessore).', 'Floating bearing: no shims, >= 0.5 axial room.'),
          ('3. Viti M3×14 ISO 4762 8.8 a 1,2 Nm; spine ISO 8734 4m6×12.', 'M3x14 8.8 at 1.2 Nm; dowels 4m6x12.')]
    note(ax, 238, 128, nn)
    salva(pdf, fig, 'ASM-STZ-RV11-07_revD')


# ================================================================== 08 ASSIEME + DISTINTA
DISTINTA = [
    ('1', 'ASM-STZ-RV11-06', 'vasca', '1', '6082-T6'),
    ('2', 'ASM-STZ-RV11-07', 'coperchio', '1', '6082-T6'),
    ('3', 'ASM-STZ-RV11-01', 'vite z1 6', '1', '16MnCr5'),
    ('4', 'ASM-STZ-RV11-04', 'ruota V2 (oppure 4a RV11-02 anello V1)', '1', 'CuAl10Fe5Ni5-C'),
    ('5', 'ASM-STZ-RV11-05', 'albero V2 (oppure 5a RV11-03 V1)', '1', '42CrMo4+QT'),
    ('6', '7002 AC (25°)', 'obliquo lato motore, es. NSK 7002A5', '1', 'C0 >= 3,2 kN'),
    ('7', '7000 AC (25°)', 'obliquo lato -X, es. NSK 7000A5', '1', 'C0 >= 2,4 kN'),
    ('8', '6203-RS1 C2', 'fisso ruota, tenuta verso il basso', '1', 'SKF o equiv.'),
    ('9', '6002 C2', 'flottante ruota, aperto', '1', 'SKF o equiv.'),
    ('10', 'KM 0 + KM 02', 'ghiere M10×0,75 / M15×1 + Loctite 243', '1+1', 'acciaio'),
    ('11', 'DIN 471-17 / DIN 472-40', 'anelli elastici ruota', '1+1', 'acciaio'),
    ('12', 'DIN 988 17×24', 'spessori P (0,3 nom.) e F (0,2 nom.)', 'set', '0,1/0,2/0,3'),
    ('13', 'spessori S Ø40/Ø32', 'da lamierino 0,05/0,1 (anello est. 6203)', 'set', 'acciaio'),
    ('14', 'DIN 6885 A 6×6×22 / A 5×5×28', 'linguette ruota (V2) / uscita', '1+1', 'C45'),
    ('15', 'DIN 7984 M4×18 8.8', 'motore, 1,5 Nm + Loctite 243', '4', ''),
    ('16', 'ISO 4762 M3×14 8.8 / ISO 8734 4m6×12', 'coperchio 1,2 Nm / spine', '6+2', ''),
    ('17', 'Flipsky 6354 140KV, albero 10 D', 'motore (VERIFICARE albero, nota 7)', '1', ''),
    ('18', 'magnete Ø6×2,5 N35SH diametrale', 'encoder AS5048A', '1', ''),
    ('19', 'grasso semifluido NLGI 00 PAO', 'senza EP allo zolfo, ~35 g (nota 5)', '35 g', ''),
]


def tav_assieme(pdf):
    import Part
    pz = {}
    for n in ('vasca', 'coperchio', 'vite', 'albero_V2', 'ruota_V2', '7000AC', '7002AC', '6203', '6002_ruota'):
        s = Part.Shape(); s.read(os.path.join(STEP, '_' + n + '.brep')); pz[n] = s
    rev = [('D', DATA, 'prima emissione: assieme v11 (V2), distinta, catena del gioco, registrazione')]
    fig, ax, _ = foglio('ASM-STZ-RV11-08', 'RIDUTTORE STERZO 1:10 - ASSIEME', 'variante V2 disegnata; V1: pos. 4a + 5a',
                        'vedi distinta / see parts list', '~1,25 kg', '1-2 (prototipo)', '-', rev, scala='1:1')
    tratti = {'vasca': '////', 'coperchio': '\\\\\\\\', 'vite': 'xx', 'albero_V2': '---', 'ruota_V2': '\\\\\\\\',
              '7000AC': '', '7002AC': '', '6203': '', '6002_ruota': ''}
    O1 = (85.0, 200.0)
    for n, s in pz.items():
        _disegna_sezione(ax, _sezioni(s, (1, 0, 0), 0.0, lambda p: (p.y, p.z)), O1, hatch=tratti[n] or None, lw=LG if tratti[n] else LF)
    T(ax, O1[0] - 50, O1[1] + 36, 'sezione per l\'asse ruota D (piano B-B di RV11-06)', 3.5)
    L(ax, [(O1[0], O1[1] - 60), (O1[0], O1[1] + 32)], lw=LF, ls=DASHDOT)
    O2 = (205.0, 200.0)
    for n in ('vasca', 'ruota_V2', '7000AC', '7002AC'):
        _disegna_sezione(ax, _sezioni(pz[n], (0, 0, 1), 0.01, lambda p: (p.x, p.y)), (O2[0], O2[1] - 40), S=0.75,
                         hatch=tratti[n] or None, lw=LG if tratti[n] else LF)
    T(ax, O2[0] - 40, O2[1] + 36, 'sezione per l\'asse vite C (A-A), 3:4', 3.5)
    # vite non sezionata (ISO 128-3: alberi e viti in sezione longitudinale si disegnano in vista)
    Sv = 0.75
    Ov = (O2[0], O2[1] - 40 + Sv * A)
    VP = [(-47, 4.0), (-46.5, 4.5), (-40.3, 4.5), (-40.3, 5), (-18, 5), (-18, 4.95), (-15.15, DA1 / 2), (17.65, DA1 / 2), (18, 7.45),
          (18, 7.5), (29.3, 7.5), (29.3, 9), (31.3, 9), (31.3, 7.5), (45.3, 7.5), (45.3, 7.0), (46.5, 7.0), (47, 6.5)]
    for k in (1, -1):
        L(ax, [(Ov[0] + Sv * x, Ov[1] + k * Sv * r) for x, r in VP], lw=LG)
    for x, r in (VP[0], VP[-1]):
        L(ax, [(Ov[0] + Sv * x, Ov[1] - Sv * r), (Ov[0] + Sv * x, Ov[1] + Sv * r)], lw=LG)
    L(ax, [(Ov[0] - Sv * 50, Ov[1]), (Ov[0] + Sv * 50, Ov[1])], lw=LF, ls=DASHDOT)
    L(ax, [(Ov[0] - Sv * 18, Ov[1] + Sv * D1 / 2), (Ov[0] + Sv * 18, Ov[1] + Sv * D1 / 2)], lw=LF, ls=DASHDOT)
    pal = [('1', O1, (-40, 10)), ('2', O1, (20, 24)), ('4', O1, (34, 3)), ('5', O1, (2, -50)), ('8', O1, (-19, -15)),
           ('9', O1, (-14, 21)), ('11', O1, (-20, -22)), ('12', O1, (-10, -10)), ('3', O1, (44, 0)),
           ('6', (O2[0], O2[1] - 40), (0.75 * 36, 0.75 * A)), ('7', (O2[0], O2[1] - 40), (-0.75 * 32, 0.75 * A)),
           ('10', (O2[0], O2[1] - 40), (-0.75 * 38.5, 0.75 * A + 6))]
    for num, O, (u, w) in pal:
        p = (O[0] + u, O[1] + w)
        q = (p[0] + (14 if u >= 0 else -14), p[1] + 9)
        L(ax, [p, q], lw=LF); ax.add_patch(Circle(p, 0.5, fc='k'))
        ax.add_patch(Circle(q, 3.2, fill=False, lw=LF)); T(ax, q[0], q[1], num, 3.5, ha='center', va='center')
    # distinta (ISO 7573) a destra
    x, ytop = 272.0, 285.0
    w = (7, 45, 54, 10, 20)
    H = 4.6 * (len(DISTINTA) + 1) + 1
    ax.add_patch(plt.Rectangle((x, ytop - H), sum(w), H, fill=False, lw=LG))
    cols = [x]
    for ww in w[:-1]:
        cols.append(cols[-1] + ww)
    for i, h in enumerate(('pos', 'norma / numero', 'descrizione', 'q.ta', 'materiale')):
        T(ax, cols[i] + 1, ytop - 3.6, h, 2.5)
    for xx in cols[1:]:
        L(ax, [(xx, ytop), (xx, ytop - H)], lw=LF)
    for j, r in enumerate(DISTINTA):
        yy = ytop - 4.6 * (j + 2) + 1.2
        for i, s in enumerate(r):
            T(ax, cols[i] + 0.8, yy, s, 2.0 if i in (1, 2, 4) else 2.5)
        L(ax, [(x, yy - 1.4), (x + sum(w), yy - 1.4)], lw=0.13 / PT)
    # catena del gioco
    cat = [('denti (sx1, interasse +0,03/0)', '0,060 - 0,102'), ('giochi radiali C2 + posizione coperchio', '0 - 0,015'),
           ('vite: gioco assiale O (ghiera), a freddo', '0,005 - 0,015'), ('ruota: assiale 6203 C2 × 0,57', '0 - 0,040'),
           ('uscita: mozzo a morsetto + linguetta P9', '0'), ('TOTALE sul d2 (0,10°-0,26° al manubrio)', '0,065 - 0,172')]
    yc = ytop - H - 4
    tabella25(ax, x, yc, [(a, '', b) for a, b in cat], 'CATENA DEL GIOCO / BACKLASH CHAIN (mm sul d2)', w=(92, 46), passo=4.6)
    nn = [('1. Ruota: 6203 dal basso contro il labbro; spessori S sotto l\'anello esterno\n    fino a gioco 0-0,01 contro il DIN 472-40.', 'Fixed 6203: shims S to 0-0.01 under the 472 circlip.'),
          ('2. Albero: spessori P (0,3 nom.) fra anello interno e spalla/mozzo, F sopra il\n    DIN 471-17 fino a 0-0,01. Impronta centrata >= 60 %: P ±0,1 (F di conseguenza).',
           'P shims centre the contact pattern; F shims take the play.'),
          ('3. Vite: 7002AC + KM02 (243) sulla vite, vite dal lato motore; 7000AC + KM0 dal\n    lato -X; KM0 fino a gioco assiale 0,005-0,015 (comparatore), poi 243.',
           'Worm bearings in O, end play 0.005-0.015 cold, set with the KM0 nut.'),
          ('4. COLLAUDO: braccio 50 sull\'uscita, vite ferma: gioco <= 0,23 mm (0,26°).\n    Ruota libera a mano in retro, senza punti duri.', 'Acceptance: <= 0.23 mm on a 50 mm arm at the output.'),
          ('5. Grasso semifluido NLGI 00 PAO senza EP allo zolfo (es. Klübersynth GE 46-1200,\n    da confermare), ~35 g; coperchio con 2 spine + 6 M3×14 a 1,2 Nm.', 'Semi-fluid PAO grease ~35 g.'),
          ('6. INTERFACCE OBBLIGATORIE: mozzo del giunto in\n    acciaio sul Ø16, a morsetto (2× M5) + linguetta P9;\n    fine corsa del manubrio con tampone in elastomero\n    <= 30 Nm alla ruota + rallentamento software.\n    Battuta rigida NON ammessa.',
           'Steel clamping hub; elastomer end stop <= 30 Nm + software slow-down REQUIRED.'),
          ('7. Motore: albero 10 D (piano 8,5) nel foro a D,\n    Loctite 641 sulla parte tonda; M4×18 a mano, il motore\n    si centra sulla vite, poi 1,5 Nm + 243. #001 ha un\n    6354 con albero Ø8 a chiavetta: misurarlo.',
           'Motor centres on the worm; check shaft variant (10 mm D vs 8 mm keyed).'),
          ('8. Carico di progetto 90 Nm alla ruota\n    (80 A, attrito allo spunto 0,18).', 'Design torque 90 Nm at the wheel.')]
    note(ax, 24, 126, nn[:5])
    note(ax, 274, 150, nn[5:])
    salva(pdf, fig, 'ASM-STZ-RV11-08_revD')


def serie(nome_pdf):
    with PdfPages(nome_pdf) as pdf:
        tav_vite(pdf)
        tav_anello(pdf)
        tav_albero(pdf, 'ASM-STZ-RV11-03', 'V1')
        tav_ruota_v2(pdf)
        tav_albero(pdf, 'ASM-STZ-RV11-05', 'V2')
        tav_vasca(pdf)
        tav_coperchio(pdf)
        tav_assieme(pdf)


if __name__ == '__main__' or True:
    serie(os.path.join(QUI, 'ASM-STZ-RV11_revD_tutte.pdf'))
    CN['on'] = True
    os.makedirs(os.path.join(QUI, '..', 'tavole_cn'), exist_ok=True)
    serie(os.path.join(QUI, '..', 'tavole_cn', 'ASM-STZ-RV11_revD_CN.pdf'))
    print('ok')
