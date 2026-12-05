# logger02 v8 (27/11/2026) — gate NON verde

Solo logger02 (A sx, B dx). Candidato: `logger/depth/calib_logger02.CANDIDATO_v8_20261127.json`. Misure: `logger/depth/banco_fisso_logger02_20261127.json`. Foto per il metro: `agents/prove/metro_v8_logger02_20261127/`.

## Metodo
1. Tabellone ChArUco fermo (video 27/11 16:20): 34 posizioni, 72 viste. stereoCalibrate con K liberi: focale ~1113 px, |T| 195.4 mm (nominale 200 +-3%, non riscalato), rms 0.35 px.
2. Secondo passo con 169 000 match SIFT dello sfondo (tabellone mascherato), metà per il fit, metà fuori campione. Liberi solo Rx, Rz, Ty, Tz, cy dx e delta k1k2k3; f, cx, Ry, |T| del passo 1 fissi.

## Numeri
- dy fuori campione: mediana |dy| 0.42 px, p75 0.80, p95 1.96 (prima del passo 2: 1.02 / 1.57 / 2.90). Mediana per zona 3x3 fra -0.40 e +0.30. Il p95 resta sopra 1 px: parte è rumore SIFT, quanta NON VERIFICATO. Gate dy NON raggiunto.
- Tabellone dopo il passo 2: reproiezione 0.35 px (0.31 prima): il passo 2 non rompe la geometria. Un passo 2 con sole 5 rotazioni portava dy a 0.43 ma la reproiezione del tabellone a 0.78 px: scartato.
- Sensibilità focale (focale fissata, tabellone): rms 0.458 (1000), 0.385 (1050), 0.352 (1100), 0.359 (1150), 0.397 (1200), 0.518 (1300); libera 1113 -> 0.349. Focale 1113 +-40 px (circa +-4%). A 1000 l'rms sale del 31%.
- Metro 25/11 (6 punti, 1.8-3.8 m, mai nel fit v8, quindi indipendenti): errore su Z con d0=-2.5: +5.4, -0.1, -1.5, -3.0, -6.9, -7.9%. Dentro il +-2% <5 m solo 3 punti su 6; non conforme.

## Problema aperto (importante)
Il metro vicino (1.8-3.8 m) dà d = fB/Z + d0 con fB ~195 e d0 +8..+10; la coda lontana dei match SIFT dà d0 ~ -2.5. Il divario è ~13 px per qualunque focale testata: NON è un errore di focale. Sospetti: lente ai bordi alti (i punti 5-6 sono in alto a dx, zona poco coperta dal tabellone), d0 lontano distorto dal basso percentile SIFT, misura metro (distanza dal punto di mezzo). Non separabili con i dati attuali.
Conseguenza: sui 7 punti del vicolo v8 dà distanze 7-14% più corte della v7 (7.05->6.13, 8.57->7.38, 12.24->10.48 m). Solo il metro a 5-10 m decide quale delle due regge.

## Cosa manca (pose da rifare)
- Tabellone a 1.5, 2 e 3 m dalle camere (tutte e tre) e fermo: ora mancano, quindi focale e distorsione vicine non sono vincolate.
- Lato destro della B: nessuna vista con corner nel quarto destro di B (zona x>900, specie alto). Servono 4-6 pose con il tabellone che occupa quell'angolo (sx dell'immagine A, dx della B), inclinato 20-30 gradi.
- Per tutte: tabellone rigido, fermo 2 s per posa, 12+ pose per distanza.
- Metro: i 7 punti di `metro_v8_.../foto_metro.jpg` (sono gli stessi 7 della v7, distanze calcolate dentro punti.json); aggiungo a 2-3 m un oggetto con 3 punti sx/centro/dx.

## Stato gate
L0.calib_logger e L1.rettifica NON chiusi. L1.banco_fisso: punti indipendenti disponibili solo 1.8-3.8 m (non conformi). Non do verde.
