"""Tavole di fabbricazione rev C del riduttore sterzo v10 (22/12/2026): tutti i pezzi.

Stesso standard della rev B (~/progetti/doppio/conoscenza: CARTA 25 regole, ingranaggi.md, quotatura, tolleranze,
GPS, rugosita', materiali) e stesse primitive (importate da ../../riduttore_vite_v9/rfq/tavole_vite_ruota_revB.py).
Cambi rispetto alla rev B: rilievi dei due controagenti del 22/12 (dimensionamento A, tolleranze B) e decisioni di
Daniele (mozzo in due varianti, campata corta, 80 A). Geometria dagli STEP v10 (../cad/step) e dai profili di
../cad/costruisci_v10.py; le sezioni della vasca sono tagliate dallo STEP vero (nessun contorno ridisegnato a mano).
Testo note >= 3,5 (IT) / 2,5 (EN), etichette tabelle 2,5 (CARTA regola 7, rilievo B7).
Lancio (FreeCAD: Part + matplotlib):  freecadcmd -c "exec(open('tavole_revC.py').read())"   dalla cartella tavole/
"""
import importlib.util
import math
import os

QUI = os.path.abspath('.')
_spec = importlib.util.spec_from_file_location('rb', os.path.join(QUI, '..', '..', 'riduttore_vite_v9', 'rfq', 'tavole_vite_ruota_revB.py'))
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)
plt, Polygon, Circle, Arc, PdfPages = rb.plt, rb.Polygon, rb.Circle, rb.Arc, rb.PdfPages
T, L, freccia, quota_h, quota_v, richiamo = rb.T, rb.L, rb.freccia, rb.quota_h, rb.quota_v, rb.richiamo
tolgeo, riferimento, rugosita, simbolo_diedro, v = rb.tolgeo, rb.riferimento, rb.rugosita, rb.simbolo_diedro, rb.v
LG, LF, DASHDOT, PT = rb.LG, rb.LF, rb.DASHDOT, rb.PT
from matplotlib.path import Path
from matplotlib.patches import PathPatch

DATA = '22/12/2026'
M, Z1, Z2, D1 = 1.25, 6, 60, 13.1
A = (D1 + Z2 * M) / 2
PX = math.pi * M
GAM = math.degrees(math.atan(Z1 * M / D1))
ALFA_N = math.degrees(math.atan(math.tan(math.radians(20)) * math.cos(math.radians(GAM))))
DA1, DF1 = D1 + 2 * M, D1 - 2.5 * M
SX1 = 1.903                                  # rev C: jt 0,06-0,10 con creatore nominale (controagente B, ricalcolato)
SN1 = SX1 * math.cos(math.radians(GAM))
M_WIRE = 16.107                              # 3 fili Ø2,000 sull'elica vera: 16,057 a sx 1,8835 + 2,5 x 0,0195
D2, DT, DE2, B2 = 75.0, 77.5, 78.5, 14.0
RK = A - DT / 2
DF2 = D2 - 2.5 * M


def eta_inv(mu):
    rho = math.atan(mu / math.cos(math.radians(ALFA_N)))
    g = math.radians(GAM)
    return math.tan(g - rho) / math.tan(g)


ETA = 'moto %.2f / spunto %.2f' % (eta_inv(0.12), eta_inv(0.18))      # CuAl10Fe5Ni5 + grasso: mu 0,12 / 0,18 (stima)
STEP = os.path.join(QUI, '..', 'cad', 'step')


# ------------------------------------------------------------------ foglio con rev e scala come parametri
def foglio(numero, titolo, sottotitolo, materiale, massa, quantita, rugo_gen, revisioni, scala='2:1', rev='C'):
    fig, ax, ytop = rb.foglio(numero, titolo, sottotitolo, materiale, massa, quantita, rugo_gen, revisioni)
    # rb.foglio scrive 'B' e '2:1': li copro e riscrivo
    x0, y0 = 230, 10
    ax.add_patch(plt.Rectangle((x0 + 140.3, y0 + 0.3), 17.4, 7.0, fc='white', ec='none', zorder=5))
    T(ax, x0 + 149, y0 + 1.5, rev, 5, ha='center', zorder=6)
    ax.add_patch(plt.Rectangle((x0 + 0.3, y0 + 36.3), 27.4, 11.5, fc='white', ec='none', zorder=5))
    T(ax, x0 + 4, y0 + 40, scala, 5, zorder=6)
    return fig, ax, ytop


def tabella(ax, x, ytop, righe, titolo, w=(74, 60)):
    return rb.tabella(ax, x, ytop, righe, titolo, w=w, h=2.5, passo=5.0)


def tabella25(ax, x, ytop, righe, titolo, w=(72, 62), passo=5.0):
    """come rb.tabella ma etichette 2,5 (regola 7)."""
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


def salva(pdf, fig, nome):
    pdf.savefig(fig)
    fig.savefig(os.path.join(QUI, nome + '.png'), dpi=110)
    plt.close(fig)
    print('  ', nome)


REV_V10 = 'v10: campata vite 64,7, 6002 fisso DIN 471/472, foro a D, sx1 1,903, CHD 0,2-0,35'


# ================================================================== 01 VITE
def tav_vite(pdf):
    rev = [('A', '18/12/2026', 'prima emissione (schema A4)'), ('B', DATA, 'tavola a norma ISO 2203/286/1101 (RV9-01)'),
           ('C', DATA, REV_V10)]
    fig, ax, _ = foglio('ASM-STZ-RV10-01', 'VITE SENZA FINE z1=6  mx 1,25', 'per ruota RV10-02 (V1) / RV10-04 (V2) z2=60, i=10, reversibile',
                        '16MnCr5 (1.7131) cementato e temprato - nota 1', '83 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    x0, y0, S = 52.0, 218.0, 2.0
    P = lambda X, r: (x0 + S * X, y0 + S * r)
    Pm = lambda X, r: P(X, -r)
    RT, RR = DA1 / 2, DF1 / 2
    prof = [(0, 4.5), (0.5, 5), (14.0, 5), (14.0, 4.8), (15.1, 4.8), (15.1, 5), (21.1, 5), (21.1, 4.8), (22.2, 4.8), (22.2, 5),
            (29, 5), (29, 4.95), (31.85, RT), (64.65, RT), (65, 7.45), (65, 7.5), (76.3, 7.5), (76.3, 9), (78.3, 9),
            (78.3, 7.5), (87.3, 7.5), (87.3, 7.15), (88.4, 7.15), (88.4, 7.5), (93.5, 7.5), (94, 7.0)]
    L(ax, [P(0, 0)] + [P(X, r) for X, r in prof] + [P(94, 0)])
    for X, r in prof[1:-1]:
        if r >= 4.8:
            L(ax, [P(X, 0), P(X, r)], lw=LG)
    L(ax, [P(29, RR), P(65, RR)], lw=LF)
    L(ax, [P(27, D1 / 2), P(67, D1 / 2)], lw=LF, ls=DASHDOT)
    tg = math.tan(math.radians(GAM))
    for Xc in (40, 46, 52):
        L(ax, [P(Xc + 3.2 * tg, 0.8), P(Xc - 3.2 * tg, 7.2)], lw=LF)
    # sezione (meta' inferiore): foro a D da 94 a 69 (nella sezione per l'asse il piano e' a 3,53 sotto)
    sez = [(2, 0), (2, 3.05), (0, 3.05), (0, 4.5), (0.5, 5), (14.0, 5), (14.0, 4.8), (15.1, 4.8), (15.1, 5), (21.1, 5),
           (21.1, 4.8), (22.2, 4.8), (22.2, 5), (29, 5), (29, RR), (65, RR), (65, 7.5), (76.3, 7.5), (76.3, 9), (78.3, 9),
           (78.3, 7.5), (87.3, 7.5), (87.3, 7.15), (88.4, 7.15), (88.4, 7.5), (93.5, 7.5), (94, 7.0), (94, 3.53),
           (69, 3.53), (69, 0)]
    tratteggio(ax, [Pm(X, r) for X, r in sez])
    L(ax, [Pm(29, 4.95), Pm(31.85, RT), Pm(64.65, RT), Pm(65, 7.45), Pm(65, RR)])
    L(ax, [Pm(31.85, RR), Pm(31.85, RT)]); L(ax, [Pm(64.65, RR), Pm(64.65, RT)])
    L(ax, [Pm(27, D1 / 2), Pm(67, D1 / 2)], lw=LF, ls=DASHDOT)
    L(ax, [P(-4, 0), P(98, 0)], lw=LF, ls=DASHDOT)
    zc = Pm(57, 6.4)
    ax.add_patch(Circle(zc, 6.5, fill=False, lw=LF)); T(ax, zc[0] + 5.5, zc[1] - 9, 'Z', 3.5)
    # diametri
    quota_v(ax, Pm(18, 5)[1], P(18, 5)[1], P(18, 0)[0], 'Ø10 js5\n(±0,003)', box=True)
    quota_v(ax, Pm(36, RT)[1], P(36, RT)[1], P(36, 0)[0], 'Ø15,6 h11\n(0/-0,11)', box=True, ty=Pm(0, 2.6)[1])
    quota_v(ax, Pm(71, 7.5)[1], P(71, 7.5)[1], P(71, 0)[0], 'Ø15', box=True)
    quota_v(ax, Pm(77.3, 9)[1], P(77.3, 9)[1], P(77.3, 0)[0], 'Ø18', box=True, ty=P(0, 2.8)[1])
    quota_v(ax, Pm(83, 7.5)[1], P(83, 7.5)[1], P(83, 0)[0], 'Ø15 j5\n(+0,005/-0,003)', box=True, sx=False)
    riferimento(ax, (P(18, 0)[0], P(18, 5)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (P(83, 0)[0], Pm(83, 7.5)[1] - 0.1), (0, -1), 'B')
    bx = tolgeo(ax, 24, P(0, 13)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 9)[1]), (P(20, 5)[0], P(0, 9)[1]), P(20, 5.15)], lw=LF); freccia(ax, P(20, 5.15), 0, -1)
    bx = tolgeo(ax, P(97, 0)[0] + 4, P(0, 15)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[0] + 2, bx[1]), P(86, 7.65)], lw=LF); freccia(ax, P(86, 7.65), -0.55, -0.83)
    bx = tolgeo(ax, P(66, 0)[0], P(0, 14)[1], '↗', '0,01', 'A-B')
    L(ax, [(bx[2] - 3, bx[1]), (bx[2] - 3, P(0, 9.6)[1]), (P(78.3, 0)[0] + 0.25, P(0, 9.6)[1])], lw=LF)
    freccia(ax, (P(78.3, 0)[0] + 0.25, P(0, 9.6)[1]), -1, 0)
    bx = tolgeo(ax, P(38, 0)[0], P(0, 11)[1], '↗', '0,02', 'A-B')
    L(ax, [(bx[0] + 3, bx[1]), P(43.5, RT + 0.15)], lw=LF); freccia(ax, P(43.5, RT + 0.15), 0, -1)
    rugosita(ax, P(16.5, 5.1), 'Ra 0,4', nota='rettificato')
    rugosita(ax, P(57.5, RT + 0.1), 'Ra 0,4', nota='fianchi rettificati')
    rugosita(ax, P(80.6, 7.6), 'Ra 0,4', nota='rettificato')
    # lunghezze
    quota_h(ax, P(0, 0)[0], P(94, 0)[0], P(0, 21)[1], '94', yref1=P(0, 4.5)[1] + 0.5, yref2=P(94, 7)[1] + 0.5)
    quota_h(ax, P(29, 0)[0], P(65, 0)[0], P(0, 17.5)[1], '36  (b1)', yref1=P(29, 5)[1] + 0.5, yref2=P(65, 7.5)[1] + 0.5)
    yb = Pm(0, 9)[1] - 14
    quota_h(ax, P(0, 0)[0], P(15.1, 0)[0], yb, '15,1', yref1=Pm(0, 4.5)[1] - 0.5, yref2=Pm(15.1, 5)[1] - 0.5)
    quota_h(ax, P(15.1, 0)[0], P(21.1, 0)[0], yb - 7, '6 (+0,1/0)', yref1=Pm(15.1, 5)[1] - 0.5, yref2=Pm(21.1, 5)[1] - 0.5)
    xR = P(94, 0)[0]
    for i, (X, r, s) in enumerate(((78.3, 9, '15,7'), (65, 7.5, '29'))):
        quota_h(ax, P(X, 0)[0], xR, yb - 7 * i, s, yref1=Pm(X, r)[1] - 0.5)
    quota_h(ax, P(78.3, 0)[0], P(87.3, 0)[0], yb - 14, '9 (+0,1/0)', yref1=Pm(78.3, 9)[1] - 0.5, yref2=Pm(87.3, 7.5)[1] - 0.5)
    L(ax, [(xR, Pm(94, 7)[1] - 0.5), (xR, yb - 2)], lw=LF)
    richiamo(ax, Pm(81, 3.53), (P(97, 0)[0] + 2, yb - 26), ha='right', txt=
             'foro a D: Ø10 H7 (+0,015/0), piano a 3,53 (+0,03/0)\ndall\'asse, ↧25 - albero Flipsky D10/8,5 scorrevole')
    bx = tolgeo(ax, P(70, 0)[0], yb - 40, '↗', '0,01', 'A-B')
    L(ax, [(bx[2], bx[1] + 2.5), (P(79, 0)[0], bx[1] + 2.5), Pm(79, 5.1)], lw=LF); freccia(ax, Pm(79, 5.15), 0, 1)
    T(ax, bx[2] + 2, bx[1] + 1, 'sul Ø10 H7, finito dopo tempra', 2.5)
    richiamo(ax, Pm(1, 3.05), (24, yb - 20), 'Ø6,1 (+0,1/0) ↧2 (magnete encoder)')
    richiamo(ax, P(14.5, 4.85), (26, P(0, 9)[1] + 3), '2× gola DIN 471 - 10\nØ9,6 h11 × 1,1 H13')
    richiamo(ax, Pm(87.8, 7.2), (P(97, 0)[0] + 30, yb - 4), 'gola DIN 471 - 15\nØ14,3 h11 × 1,1 H13', ha='right')
    T(ax, P(47, 0)[0], yb - 48, 'meta\' superiore: vista  -  meta\' inferiore: sezione per l\'asse (denti non tratteggiati)', 2.5, ha='center')
    # particolare Z 10:1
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
             ('classe DIN 3974-1:1995', '', '7'), ('ruota coniugata', '', 'RV10-02 / RV10-04 z2 60'),
             ('interasse', 'a', '44,05 (toll. su RV10-06)'), ('gioco previsto sul d2', 'jt', '0,06 - 0,10'),
             ('rendimento inverso', 'η′', ETA)]
    tabella25(ax, 274, 285, righe, 'DATI DELLA VITE / WORM DATA')
    nn = [('1. 16MnCr5 cementato e temprato 58-62 HRC, CHD 0,2-0,35 a 550 HV1\n    misurata a pezzo finito a meta\' fianco; cuore >= 30 HRC.',
           'Case hardened 58-62 HRC, CHD 0.2-0.35 @550 HV1 on the finished mid-flank. Alt.: 42CrMo4 nitrided >= 500 HV.'),
          ('2. Sovrametallo di rettifica 0,05-0,08 per fianco; rettificare fianchi, sedi A, B.', 'Grind flanks and seats A, B after hardening.'),
          ('3. Foro a D e sede magnete non cementati (protetti). Foro brocciato prima\n    della tempra, parte tonda ripresa dopo. Centri ISO 6411 ammessi.',
           'D-bore and magnet seat kept soft; broach before, finish the round part after hardening.'),
          ('4. Fianco ZA; ZK o ZI ammessi se vite e creatore hanno la stessa forma.', 'ZK/ZI accepted if worm and hob share the flank form.'),
          ('5. M sull\'elica vera; con un altro metodo di controllo vale sx1.', 'Over-wire M on the true helix; otherwise sx1 governs.'),
          ('6. Lo STEP ha sx1 1,884: vale il disegno. Fianchi lisci, niente bave.', 'The drawing governs over the 3D model.')]
    note(ax, 24, 96, nn)
    salva(pdf, fig, 'ASM-STZ-RV10-01_revC')


# ================================================================== ruote (dati comuni)
def righe_ruota(variante):
    return [('numero dei denti', 'z2', '60'), ('modulo trasversale', 'mt', '1,25'), ('diametro primitivo', 'd2', '75,00'),
            ('spostamento del profilo', 'x2', '0'), ('diametro di gola', 'dt', '(77,50)'), ('diametro esterno', 'de2', '78,50 h11'),
            ('raggio di gola', 'rk', '5,30'), ('larghezza', 'b2', '14'), ('angolo d\'elica', 'β', v('%.3f' % GAM) + '° DESTRO'),
            ('vite coniugata', '', 'RV10-01 z1 6 ZA'), ('interasse di taglio', 'a', '44,05'),
            ('generazione', '', 'creatore o fly-cutter n.2'), ('gioco sul d2', 'jt', '0,06-0,10 (n.3)'),
            ('impronta di contatto', '', 'nota 3'), ('classe DIN 3974-1:1995', '', '8'), ('rugosita\' fianchi', '', 'Ra <= 1,6'),
            ('rendimento inverso', 'η′', ETA), ('variante', '', variante)]


NOTE_RUOTA = [('1. CuAl10Fe5Ni5-C-GZ (EN 1982, CC333G) o -GC colata continua; Rp0,2 >= 280.',
               'Aluminium bronze CC333G, centrifugal or continuous cast (CuSn12 does not hold 75 Nm).'),
              ('2. Creatore o fly-cutter coniugato a RV10-01, dente nominale px/2, a 44,05.',
               'Hob or fly-cutter matching the worm, nominal tooth, at 44.05. Not 5-axis milled.'),
              ('3. Controllo con RV10-01 a 44,05: jt 0,06-0,10; impronta >= 60 % b2, centrata.',
               'Roll with worm -01 at 44.05: backlash 0.06-0.10, centred contact >= 60 %.'),
              ('4. REVERSIBILE: fianchi lisci, niente bave; teste smussate 0,3×45°.', 'Back-drivable: smooth flanks, tip chamfer 0.3x45.')]


def _sez_ruota(ax, S, profilo_corpo_sopra, profilo_corpo_sotto):
    """sezione A-A della dentatura (comune): gola e primitivi; i corpi li passa la variante."""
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
    L(ax, [S(-14, 0), S(14, 0)], lw=LF, ls=DASHDOT)
    L(ax, [S(0, -A - 6), S(0, A + 8)], lw=LF, ls=DASHDOT)
    return RO


# ================================================================== 02 ANELLO V1
def tav_anello(pdf):
    rev = [('C', DATA, 'nuovo: anello CuAl su flangia d\'acciaio RV10-03 (variante V1)')]
    fig, ax, _ = foglio('ASM-STZ-RV10-02', 'ANELLO DENTATO z2=60 m1,25 - V1', 'su flangia RV10-03, vite RV10-01, i = 10, reversibile',
                        'CuAl10Fe5Ni5-C-GZ (CC333G) - nota 1', '~200 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    cx, cy, S0 = 100.0, 180.0, 2.0
    C = lambda r: r * S0
    ax.add_patch(Circle((cx, cy), C(DE2 / 2), fill=False, lw=LG))
    ax.add_patch(Circle((cx, cy), C(D2 / 2), fill=False, lw=LF, ls=DASHDOT))
    ax.add_patch(Circle((cx, cy), C(30), fill=False, lw=LF, ls=(0, (3 / PT, 1.5 / PT))))   # Ø60 sotto il labbro (nascosto)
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
    for s in (1, -1):
        ye = cy + s * (C(DE2 / 2) + 3)
        L(ax, [(cx, ye), (cx, ye + s * 7)], lw=LG * 1.4)
        L(ax, [(cx, ye + s * 5), (cx + 9, ye + s * 5)], lw=LF); freccia(ax, (cx + 9, ye + s * 5), 1, 0, l=3)
        T(ax, cx + 11, ye + s * 5 - 1.7, 'A', 5)
    richiamo(ax, (cx + C(27) + C(2.25) * 0.7, cy + C(2.25) * 0.7), (cx + 52, cy + 62), '6× Ø4,5 passanti / thru\n⊕ Ø0,05 A B')
    p30 = (cx + C(27) * math.cos(math.radians(30)), cy + C(27) * math.sin(math.radians(30)))
    richiamo(ax, (p30[0] + 2.5, p30[1] + 2.5), (cx + 52, cy + 45), '2× Ø4 H7 (+0,012/0) passanti\n⊕ Ø0,02 A B  (spine ISO 8734 4m6)')
    T(ax, cx - 30, cy - C(27) - 14, 'PCD Ø54 - 6 fori a 60°, spine a 30° e 210°', 2.5)
    # sezione A-A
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
    T(ax, sx - 40, 86, 'Il piano medio dei denti sta a 3 ±0,02 dalla faccia B (appoggio sulla flangia).', 2.5)
    tabella25(ax, 274, 285, righe_ruota('V1 anello su flangia'), 'DATI DELLA RUOTA / WHEEL DATA')
    nn = NOTE_RUOTA + [('5. Denti tagliati con l\'anello centrato in A, battuta B.', 'Hob on an arbor in A, face B on shoulder.'),
                       ('6. 6 viti M4×10 ISO 4762 8.8 a 3 Nm + Loctite 243, 2 spine.', 'Assembly: 6 M4x10 8.8 at 3 Nm + 2 dowels.')]
    note(ax, 24, 80, nn)
    salva(pdf, fig, 'ASM-STZ-RV10-02_revC')


# ================================================================== alberi (profilo comune)
def _albero(ax, x0, y0, prof, S=2.0):
    """albero di rivoluzione: asse orizzontale, z del pezzo -> x del foglio. Meta' sopra vista, sotto sezione."""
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
    rev = [('C', DATA, 'nuovo: albero ruota v10 %s, 6003 sotto, uscita Ø16 5×5, 42CrMo4' % variante)]
    fig, ax, _ = foglio(numero, 'ALBERO RUOTA %s' % ('CON FLANGIA - V1' if v1 else 'V2'),
                        'per %s; uscita Ø16 chiavetta 5×5' % ('anello RV10-02' if v1 else 'ruota RV10-04'),
                        '42CrMo4+QT (EN 10083-3) 28-32 HRC', '288 g' if v1 else '139 g', '1-2 (prototipo)', 'Ra 3,2', rev)
    x0, y0, S = 150.0, 195.0, 2.0
    if v1:
        prof = [(-56.5, 0), (-56.5, 7.5), (-56, 8), (-19, 8), (-19, 8.5), (-8.5, 8.5), (-8.5, 10), (-6.5, 10), (-6.5, 29.5),
                (-6, 30), (2.5, 30), (3, 29.5), (3, 10), (17, 10), (17, 7.5), (23.5, 7.5), (24, 7), (24, 0)]
    else:
        prof = [(-56.5, 0), (-56.5, 7.5), (-56, 8), (-19, 8), (-19, 8.5), (-8.5, 8.5), (-8.5, 9), (8, 9), (8, 10), (17, 10),
                (17, 7.5), (23.5, 7.5), (24, 7), (24, 0)]
    P = _albero(ax, x0, y0, prof, S)
    nasc = (0, (3 / PT, 1.5 / PT))
    if v1:                                                      # alleggerimento sotto la flangia: linee nascoste
        for k in (1, -1):
            L(ax, [P(-6.5, k * 22), P(-2, k * 22), P(-2, k * 10)], lw=LF, ls=nasc)
    # cava 5x5 sull'uscita (vista dall'alto: contorno a testate tonde)
    for k in (1, -1):
        L(ax, [P(-54.5 + 2.5, k * 2.5), P(-26.5 - 2.5, k * 2.5)], lw=LG)
    ax.add_patch(Arc(P(-52, 0), 2 * 2.5 * S, 2 * 2.5 * S, theta1=90, theta2=270, lw=LG))
    ax.add_patch(Arc(P(-29, 0), 2 * 2.5 * S, 2 * 2.5 * S, theta1=-90, theta2=90, lw=LG))
    if not v1:
        for k in (1, -1):
            L(ax, [P(-8, k * 3), P(8, k * 3)], lw=LG)
        L(ax, [P(-8, -3), P(-8, 3)], lw=LG); L(ax, [P(8, -3), P(8, 3)], lw=LG)
    d = [(-13.5, 8.5, 'Ø17 k5\n(+0,009/+0,001)'), (20.5, 7.5, 'Ø15 j5\n(+0,005/-0,003)'), (12, 10, 'Ø20')]
    d.append((-1.5, 30, 'Ø60 k6 (+0,021/+0,002)') if v1 else (0, 9, 'Ø18 m6\n(+0,018/+0,007)'))
    for z, r, txt in d:
        quota_v(ax, P(z, -r)[1], P(z, r)[1], P(z, 0)[0], txt, box=True, sx=True)
    quota_v(ax, P(-40, -8)[1], P(-40, 8)[1], P(-40, 0)[0] - 14, 'Ø16 h6 (0/-0,011)', xref1=P(-40, 0)[0], xref2=P(-40, 0)[0])
    riferimento(ax, (P(-15.5, 0)[0], P(0, 8.5)[1] + 0.1), (0, 1), 'A')
    riferimento(ax, (P(19, 0)[0], P(0, -7.5)[1] - 0.1), (0, -1), 'B')
    rugosita(ax, P(-11, 8.6), 'Ra 0,4', verso=1)
    rugosita(ax, P(22, -7.6), 'Ra 0,4', verso=-1)
    bx = tolgeo(ax, P(-56, 0)[0], P(0, 21)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[2], bx[1] + 2.5), (P(-17.5, 0)[0], bx[1] + 2.5), P(-17.5, 8.65)], lw=LF); freccia(ax, P(-17.5, 8.65), 0, -1)
    bx = tolgeo(ax, P(26, 0)[0], P(0, -16)[1], 'tot', '0,005', 'A-B')
    L(ax, [(bx[0], bx[1] + 2.5), (P(21.5, 0)[0], bx[1] + 2.5), P(21.5, -7.65)], lw=LF); freccia(ax, P(21.5, -7.65), 0, 1)
    if v1:
        bx = tolgeo(ax, P(6, 0)[0], P(0, 38)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[0] + 3, bx[1]), P(3.2, 26)], lw=LF); freccia(ax, P(3.2, 26), -0.3, -1)
        T(ax, bx[2] + 2, bx[1] + 1, 'B\' = faccia appoggio anello', 2.5)
        bx = tolgeo(ax, P(-30, 0)[0], P(0, 38)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[2] - 3, bx[1]), P(-1.5, 30.2)], lw=LF); freccia(ax, P(-1.5, 30.2), 0.4, -1)
    else:
        bx = tolgeo(ax, P(6, 0)[0], P(0, 24)[1], '↗', '0,01', 'A-B')
        L(ax, [(bx[0] + 3, bx[1]), P(8.2, 9.6)], lw=LF); freccia(ax, P(8.2, 9.6), -0.3, -1)
        T(ax, bx[2] + 2, bx[1] + 1, 'battuta ruota', 2.5)
    # lunghezze dalla battuta del 6003 (z -8,5), in parallelo sotto
    zr = -8.5
    rmin = -30 if v1 else -10
    yb = P(0, rmin)[1] - 10
    marks = [(-56.5, '48'), (-19, '10,5')]
    marks += [(-6.5, '2'), (3, '11,5 ±0,02')] if v1 else [(8, '16,5 ±0,02')]
    marks += [(17, '25,5'), (24, '32,5')]
    xr = P(zr, 0)[0]
    L(ax, [(xr, P(0, rmin)[1] - 0.5), (xr, yb - 7 * (len(marks) - 1) - 2)], lw=LF)
    for i, (z, s_) in enumerate(marks):
        a, b = sorted((xr, P(z, 0)[0]))
        rr = [r for zz, r in prof if abs(zz - z) < 0.01]
        yref = P(0, -max(rr) if rr else -8)[1] - 0.5
        quota_h(ax, a, b, yb - 7 * i, s_, yref1=yref if z < zr else None, yref2=yref if z > zr else None)
    richiamo(ax, P(-40, 2.6), (P(-40, 0)[0] - 30, P(0, 22)[1] + 12),
             'cava DIN 6885-1 A 5×5×28: 5 P9 (-0,012/-0,042)\nt1 3,0 (+0,1/0)  ≡ 0,02 A,  da 2 a 30 dall\'estremita\'')
    if not v1:
        richiamo(ax, P(0, 3.1), (P(8, 0)[0] + 20, P(0, 30)[1]), 'cava DIN 6885-1 B 6×6×16 (testa piana)\n6 P9, t1 3,5 (+0,1/0)  ≡ 0,02 A, z -8..+8')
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
        T(ax, 272, 88, '6× M4-6H ↧8 (preforo Ø3,3 ↧9), PCD 54 a 0°/60°  ⊕ Ø0,05 A B\'', 2.5)
        T(ax, 272, 83, '2× Ø4 H7 (+0,012/0) ↧8, PCD 54 a 30° e 210°  ⊕ Ø0,02 A B\'', 2.5)
    nn = [('1. 42CrMo4+QT 28-32 HRC. Sedi A, B rettificate Ra 0,4.', 'Quenched and tempered; grind bearing seats.'),
          ('2. Gole di scarico DIN 509 E 0,4×0,2 ammesse alle spalle.', 'Undercuts DIN 509 E allowed.'),
          ('3. Lunghezze dalla battuta del 6003; catena assiale su RV10-06.', 'Axial chain: see housing RV10-06.'),
          ('4. Mozzo del giunto sul Ø16 in ACCIAIO (204 MPa a 75 Nm).', 'Coupling hub on Ø16 must be steel.')]
    if v1:
        nn.append(('5. Alleggerimento sotto la flangia Ø20-Ø44 prof. 4,5 (anima 5).', None))
    else:
        nn.append(('5. Ruota su Ø18 m6 con Loctite 638 + linguetta 6×6×16 B.', 'Wheel on Ø18 m6, Loctite 638 + key.'))
    note(ax, 24, 72, nn)
    salva(pdf, fig, numero + '_revC')


# ================================================================== 04 RUOTA V2
def tav_ruota_v2(pdf):
    rev = [('C', DATA, 'nuovo: ruota CuAl in un pezzo, mozzo Ø32 (variante V2); da RV9-02 rev B')]
    fig, ax, _ = foglio('ASM-STZ-RV10-04', 'RUOTA PER VITE z2=60 m1,25 - V2', 'in un pezzo su albero RV10-05, vite RV10-01, i = 10',
                        'CuAl10Fe5Ni5-C-GZ (CC333G) - nota 1', '~340 g', '1-2 (prototipo)', 'Ra 3,2', rev)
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
    for s in (1, -1):
        ye = cy + s * (C(DE2 / 2) + 3)
        L(ax, [(cx, ye), (cx, ye + s * 7)], lw=LG * 1.4)
        L(ax, [(cx, ye + s * 5), (cx + 9, ye + s * 5)], lw=LF); freccia(ax, (cx + 9, ye + s * 5), 1, 0, l=3)
        T(ax, cx + 11, ye + s * 5 - 1.7, 'A', 5)
    quota_h(ax, cx - C(bk / 2), cx + C(bk / 2), cy + C(tk) + 9, '6 P9 (-0,012/-0,042)', yref1=cy + C(tk), yref2=cy + C(tk))
    quota_v(ax, cy - C(rb_), cy + C(tk), cx - C(16) - 8, '20,8 (+0,1/0)', xref1=cx - C(2), xref2=cx - C(bk / 2))
    ang = math.radians(-60)
    richiamo(ax, (cx + C(rb_) * math.cos(ang), cy + C(rb_) * math.sin(ang)), (cx + 25, cy - 52), 'Ø18 H7 (+0,018/0) Ra 1,6\n≡ 0,02 A sulla cava')
    ang = math.radians(240)
    riferimento(ax, (cx + C(rb_) * math.cos(ang), cy + C(rb_) * math.sin(ang)), (math.cos(ang), math.sin(ang)), 'A')
    sx, sy, S = 236.0, 180.0, 2.0
    Sp = lambda z, r: (sx + S * z, sy + S * r)
    sopra = [(-8.5, tk), (-8.5, 10.5), (-7, 10.5), (-7, 16), (-3, 16), (-3, 30), (-7, 30), (-7, DF2 / 2), (7, DF2 / 2), (7, 30),
             (3, 30), (3, 16), (8, 16), (8, tk)]
    sotto = [(z, rb_ if r == tk else r) for z, r in sopra]
    RO = _sez_ruota(ax, Sp, sopra, sotto)
    rk_ = math.sqrt(rb_ ** 2 - (bk / 2) ** 2)
    L(ax, [Sp(-8.5, rk_), Sp(8, rk_)])
    T(ax, sx - 44, Sp(0, RO)[1] + 22, 'A - A', 5)
    quota_h(ax, Sp(-7, 0)[0], Sp(7, 0)[0], Sp(0, RO)[1] + 21, 'b2 14', yref1=Sp(-7, RO)[1] + 0.5, yref2=Sp(7, RO)[1] + 0.5)
    quota_h(ax, Sp(-8.5, 0)[0], Sp(0, 0)[0], Sp(0, RO)[1] + 13, '8,5 ±0,02', yref1=Sp(-8.5, 10.5)[1] + 0.5, yref2=Sp(0, A + 8)[1])
    quota_h(ax, Sp(-8.5, 0)[0], Sp(8, 0)[0], Sp(0, -RO)[1] - 8, '16,5 h9 (0/-0,043)', yref1=Sp(-8.5, -10.5)[1] - 0.5, yref2=Sp(8, -16)[1] - 0.5, sotto=True)
    xr = Sp(8, 0)[0]
    for i, (r, z, txt) in enumerate(((10.5, -8.5, 'Ø21 (appoggio 6003)'), (16, 8, 'Ø32'), (30, 3, 'Ø60'), (RO, 7, 'Ø78,5 h11 (0/-0,19)'))):
        quota_v(ax, Sp(0, -r)[1], Sp(0, r)[1], xr + 8 + 8 * i, txt, xref1=Sp(z, -r)[0] + 0.5, xref2=Sp(z, r)[0] + 0.5, sx=False)
    riferimento(ax, (Sp(-8.5, 0)[0] - 0.1, Sp(0, -10)[1]), (-1, 0), 'B')
    bx = tolgeo(ax, Sp(-8, 0)[0] - 34, Sp(0, -24)[1], '↗', '0,01', 'A')
    L(ax, [(bx[2] - 3, bx[3]), (bx[2] - 3, Sp(0, 13)[1]), (Sp(8, 0)[0] + 0.2, Sp(0, 13)[1])], lw=LF); freccia(ax, (Sp(8, 0)[0] + 0.2, Sp(0, 13)[1]), -1, 0)
    bx = tolgeo(ax, Sp(-7, 0)[0] - 46, Sp(0, RO + 4)[1], '↗', '0,02', 'A')
    L(ax, [(bx[2], bx[1] + 2.5), (Sp(-5.5, 0)[0], bx[1] + 2.5), Sp(-5.5, RO + 0.15)], lw=LF); freccia(ax, Sp(-5.5, RO + 0.15), 0, -1)
    T(ax, sx - 40, 86, 'Piano medio dei denti a 8,5 ±0,02 da B (appoggio sull\'anello interno del 6003).', 2.5)
    tabella25(ax, 274, 285, righe_ruota('V2 in un pezzo'), 'DATI DELLA RUOTA / WHEEL DATA')
    nn = NOTE_RUOTA + [('5. Denti tagliati su mandrino espansibile in A, battuta B.', 'Hob on an expanding arbor in A.'),
                       ('6. Su RV10-05 con Loctite 638 + linguetta 6×6×16 B.', 'Fit with Loctite 638 + key.')]
    note(ax, 24, 80, nn)
    salva(pdf, fig, 'ASM-STZ-RV10-04_revC')


# ================================================================== 06 VASCA e 07 COPERCHIO (sezioni dallo STEP)
def _sezioni(shape, normale, d, piano):
    """contorni chiusi della sezione dello STEP. piano: funzione (Vector) -> (u, v) del foglio."""
    import FreeCAD
    out = []
    for w in shape.slice(FreeCAD.Vector(*normale), d):
        pts = w.discretize(Deflection=0.02)
        out.append([piano(p) for p in pts])
    return out


def _disegna_sezione(ax, contorni, O, S=1.0, hatch=True):
    verts, codes = [], []
    for c in contorni:
        q = [(O[0] + S * u, O[1] + S * w) for u, w in c]
        verts += q + [q[0]]
        codes += [Path.MOVETO] + [Path.LINETO] * (len(q) - 1) + [Path.CLOSEPOLY]
        L(ax, q + [q[0]])
    if hatch:
        ax.add_patch(PathPatch(Path(verts, codes), fill=False, hatch='////', lw=0))


def tav_vasca(pdf):
    import Part
    c = Part.read(os.path.join(STEP, 'ASM-STZ-RV10-06_vasca_6082.step'))
    rev = [('A', '18/12/2026', 'v9d (disegno_vasca_v9d)'), ('C', DATA, 'v10: sedi vite e ruota nuove, interasse e profondita\' tollerati')]
    fig, ax, _ = foglio('ASM-STZ-RV10-06', 'VASCA RIDUTTORE 1:10', 'per vite RV10-01, alberi RV10-03/05, coperchio RV10-07',
                        'EN AW-6082-T6 (o 6061-T6) - nota 1', '424 g', '1-2 (prototipo)', 'Ra 3,2', rev, scala='1:1')
    # --- E-E: pianta tagliata a z = 15 (fori M3, spine, contorno)
    O0 = (85.0, 188.0)
    _disegna_sezione(ax, _sezioni(c, (0, 0, 1), 15.0, lambda p: (p.x, p.y)), O0)
    T(ax, O0[0] - 48, O0[1] + 78, 'E - E (z = 15, pianta)', 3.5)
    for (u0, u1), (w0, w1) in ((( -52, 52), (0, 0)), ((-52, 52), (A, A)), ((0, 0), (-50, 76))):
        L(ax, [(O0[0] + u0, O0[1] + w0), (O0[0] + u1, O0[1] + w1)], lw=LF, ls=DASHDOT)
    T(ax, O0[0] + 1, O0[1] - 49, 'D', 3.5); T(ax, O0[0] - 56, O0[1] + A + 1, 'C', 3.5)
    T(ax, O0[0] - 50, O0[1] - 56, 'origine: asse ruota D; y verso l\'asse vite C; fori in tabella', 2.5)
    # --- A-A: z = 0, per l'asse vite
    O1 = (205.0, 188.0)
    _disegna_sezione(ax, _sezioni(c, (0, 0, 1), 0.0, lambda p: (p.x, p.y)), O1)
    T(ax, O1[0] - 48, O1[1] + 78, 'A - A (z = 0, asse vite C)', 3.5)
    L(ax, [(O1[0] - 52, O1[1] + A), (O1[0] + 52, O1[1] + A)], lw=LF, ls=DASHDOT)
    L(ax, [(O1[0], O1[1] - 50), (O1[0], O1[1] + 76)], lw=LF, ls=DASHDOT)
    L(ax, [(O1[0] - 52, O1[1]), (O1[0] + 2, O1[1])], lw=LF, ls=DASHDOT)
    quota_v(ax, O1[1], O1[1] + A, O1[0] - 56, 'a 44,05 (+0,03/0)', xref1=O1[0] - 50, xref2=O1[0] - 50)
    quota_v(ax, O1[1] + A - 11, O1[1] + A + 11, O1[0] - 36, 'Ø22 H7', xref1=O1[0] - 40, xref2=O1[0] - 40, sx=False)
    quota_h(ax, O1[0] - 47.5, O1[0] - 25.4, O1[1] + A + 31, '22,1 (+0,1/0)', yref1=O1[1] + A + 11, yref2=O1[1] + A + 8.5)
    quota_h(ax, O1[0] + 31.3, O1[0] + 47.5, O1[1] + A + 31, '16,2', yref1=O1[1] + A + 16, yref2=O1[1] + A + 16)
    quota_v(ax, O1[1] + A - 16, O1[1] + A + 16, O1[0] + 40, 'Ø32 J7', xref1=O1[0] + 44, xref2=O1[0] + 44)
    riferimento(ax, (O1[0] - 44, O1[1] + A - 11.1), (0, -1), 'C')
    bx = tolgeo(ax, O1[0] + 14, O1[1] + 6, '◎', 'Ø0,01', 'C')
    L(ax, [(bx[2], bx[1] + 2.5), (O1[0] + 37, bx[1] + 2.5), (O1[0] + 37, O1[1] + A - 16.1)], lw=LF); freccia(ax, (O1[0] + 37, O1[1] + A - 16.1), 0, 1)
    richiamo(ax, (O1[0] + 41, O1[1] + A + 16.8), (O1[0] + 30, O1[1] + 90), 'gola DIN 472-32: Ø33,7 H11 × 1,3 H13, a 9 (+0,1/0) dalla battuta', ha='right')
    richiamo(ax, (O1[0] - 25, O1[1] + A + 8.5), (O1[0] - 30, O1[1] + 85), 'labbro Ø17: luce 0,5 al 6900 flottante', ha='right')
    T(ax, O1[0] - 48, O1[1] - 56, 'faccia interna +X a 29,3: 4 lamature Ø8 ↧3,7 (teste M4×18 DIN 7984)', 2.5)
    # --- B-B: x = 0, per l'asse ruota
    O2 = (85.0, 100.0)
    _disegna_sezione(ax, _sezioni(c, (1, 0, 0), 0.0, lambda p: (p.y, p.z)), O2)
    T(ax, O2[0] - 48, O2[1] + 26, 'B - B (x = 0, asse ruota D)', 3.5)
    L(ax, [(O2[0], O2[1] - 30), (O2[0], O2[1] + 24)], lw=LF, ls=DASHDOT)
    L(ax, [(O2[0] + A - 4, O2[1]), (O2[0] + A + 4, O2[1])], lw=LF, ls=DASHDOT); L(ax, [(O2[0] + A, O2[1] - 4), (O2[0] + A, O2[1] + 4)], lw=LF, ls=DASHDOT)
    T(ax, O2[0] + A + 2, O2[1] + 2, 'C', 3.5)
    riferimento(ax, (O2[0] - 17.6, O2[1] - 13), (-1, 0.0001), 'D')
    quota_v(ax, O2[1] - 18.5, O2[1], O2[0] + 82, '18,5 ±0,02', xref1=O2[0] + 17.5, xref2=O2[0] + A + 4, sx=False)
    quota_v(ax, O2[1], O2[1] + 20, O2[0] + 92, '20 ±0,02', xref1=O2[0] + A + 4, xref2=O2[0] + 72.15, sx=False)
    quota_h(ax, O2[0] - 17.5, O2[0] + 17.5, O2[1] - 34, 'Ø35 J7 (+0,014/-0,011)', yref1=O2[1] - 18.5, yref2=O2[1] - 18.5, sotto=True)
    richiamo(ax, (O2[0] - 12, O2[1] - 21.5), (O2[0] - 30, O2[1] - 29), 'Ø24', ha='right')
    bx = tolgeo(ax, O2[0] + 22, O2[1] - 28, '⊥', '0,01', 'C')
    L(ax, [(bx[0], bx[1] + 2.5), (O2[0] + 18.5, bx[1] + 2.5), (O2[0] + 18.5, O2[1] - 14)], lw=LF); freccia(ax, (O2[0] + 18.5, O2[1] - 14), 0, 1)
    righe = [('interasse vite-ruota', 'a', '44,05 (+0,03/0)'), ('sede 6900 (flottante)', '', 'Ø22 H7 (+0,021/0)'),
             ('sede 6002 vite (fissa)', '', 'Ø32 J7 (+0,014/-0,011)'), ('sede 6003 ruota', '', 'Ø35 J7, battuta 18,5'),
             ('asse D', '', '⊥ 0,01 C, stessa presa'), ('piano coperchio', '', '20 ±0,02 da C')]
    yy = tabella25(ax, 272, 285, righe, 'SEDI / SEATS', w=(66, 70))
    from_fori = [('M3-6H ↧8', x, y) for x, y in [(0.0, -42.5), (30.05, -30.05), (-45.0, 25.0), (45.0, 25.0), (-30.0, A + 25.6), (0.0, A + 25.6)]]
    from_fori += [('Ø4 H7 ↧6 spina', x, y) for x, y in [(-30.05, -30.05), (30.0, A + 25.6)]]
    from_fori += [('M5-6H ↧10 sotto', x, y) for x, y in [(41.5, 25.0), (41.5, 63.0), (-43.5, 25.0), (-43.5, 63.0)]]
    from_fori += [('M3 ↧7 faccia -X', -47.5, A - 19.0), ('M3 ↧7 faccia -X', -47.5, A + 19.0)]
    righe2 = [(f, '', v('x %.2f  y %.2f' % (x, y))) for f, x, y in from_fori]
    tabella25(ax, 272, yy - 3, righe2, 'FORI / HOLES (da D)', w=(66, 70), passo=4.6)
    nn = [('1. 6082-T6; sedi C e D nella stessa\n    presa (4 assi); tasche R4 come v9d.', 'Bores C and D in one setup.'),
          ('2. Spessori DIN 988 sotto il 6003 per\n    centrare l\'impronta; gioco 0-0,03 sopra.', 'Shims: centre contact, end play 0-0.03.'),
          ('3. Cuscinetti C2; grasso semifluido\n    NLGI 00 PAO, senza EP allo zolfo.', 'C2 bearings; PAO semi-fluid grease.'),
          ('4. Il resto come STEP v10 (contorno v9d).', 'Otherwise per STEP.')]
    note(ax, 192, 124, nn)
    salva(pdf, fig, 'ASM-STZ-RV10-06_revC')


def tav_coperchio(pdf):
    import Part
    k = Part.read(os.path.join(STEP, 'ASM-STZ-RV10-07_coperchio_6082.step'))
    rev = [('A', '18/12/2026', 'v9e (disegno_coperchio_v9e)'), ('C', DATA, 'v10: geometria uguale, sede 6002 tollerata, spessori')]
    fig, ax, _ = foglio('ASM-STZ-RV10-07', 'COPERCHIO PIATTO', 'per vasca RV10-06; sede 6002 alto dell\'albero ruota',
                        'EN AW-6082-T6 lastra 8 - nota 1', '200 g', '1-2 (prototipo)', 'Ra 3,2', rev, scala='1:1')
    O1 = (95.0, 160.0)
    _disegna_sezione(ax, _sezioni(k, (0, 0, 1), 24.0, lambda p: (p.x, p.y)), O1)
    T(ax, O1[0] - 45, O1[1] + 82, 'pianta, sezione a z = 4 dalla faccia inferiore', 3.5)
    L(ax, [(O1[0] - 52, O1[1]), (O1[0] + 52, O1[1])], lw=LF, ls=DASHDOT); L(ax, [(O1[0], O1[1] - 50), (O1[0], O1[1] + 76)], lw=LF, ls=DASHDOT)
    O2 = (95.0, 80.0)
    _disegna_sezione(ax, _sezioni(k, (1, 0, 0), 0.0, lambda p: (p.y, p.z - 20.0)), O2, S=1.0)
    T(ax, O2[0] - 45, O2[1] + 16, 'B - B (x = 0)', 3.5)
    quota_v(ax, O2[1], O2[1] + 6, O2[0] - 22, '6 ±0,02', xref1=O2[0] - 16, xref2=O2[0] - 16)
    quota_h(ax, O2[0] - 16, O2[0] + 16, O2[1] - 8, 'Ø32 J7 (+0,014/-0,011)', yref1=O2[1], yref2=O2[1], sotto=True)
    nn = [('1. Lastra 6082-T6 spessore 8, fresata; contorno, 6 fori Ø3,4 e 2 spine Ø4 H7\n    come v9e (STEP); sede cieca 6002 Ø32 J7 profonda 6 ±0,02.', 'Plate 8 mm, outline and holes per STEP v9e.'),
          ('2. Spessori DIN 988 (Ø26×32) fra 6002 e fondo sede: gioco assiale 0-0,03.', 'Shims between bearing and seat bottom: end play 0-0.03.'),
          ('3. Viti M3×10 ISO 4762 8.8 + 2 spine ISO 8734 4m6×10.', None)]
    note(ax, 196, 160, nn)
    salva(pdf, fig, 'ASM-STZ-RV10-07_revC')


if __name__ == '__main__' or True:
    with PdfPages(os.path.join(QUI, 'ASM-STZ-RV10_revC_tutte.pdf')) as pdf:
        tav_vite(pdf)
        tav_anello(pdf)
        tav_albero(pdf, 'ASM-STZ-RV10-03', 'V1')
        tav_ruota_v2(pdf)
        tav_albero(pdf, 'ASM-STZ-RV10-05', 'V2')
        tav_vasca(pdf)
        tav_coperchio(pdf)
    print('ok')
