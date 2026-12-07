# Calibrazione logger02 da zero — 05/12/2026

Daniele 05/12: "rifacciamola da zero così siamo sicuri. Case montato definitivo sulla bici campione." e "rifacciamo
tutto fino a 10 metri o più"; poi: tabellone entro 4 m + un marker A4 che si vede a 10 m per le misure lontane.
Serve per: mock, logger03 con camere più strette (150 mm), depth esatta sulle nuove Asmile con queste camere.

## Dati usati per i punti
- Camere a **712 mm** da terra (metro Daniele 05/12), interasse ~195 mm, A = sinistra, B = destra.
- 1280×800, focale ~1113 px → campo 60° in orizzontale, 40° in verticale; la terra entra nell'immagine da 1,98 m.
- Tabellone ChArUco 11×8, quadretto 50 mm (550×400 mm), DICT_5X5_1000, marker 37 mm. Lato quadretto da rimisurare col metro.
  A 4 m un quadretto è ~14 px: oltre 4 m il tabellone non si legge.
- Oltre 4 m (solo misure di distanza, non forma della lente): marker A4 `marker_lontani/marker_10m_A4.pdf`, DICT_4X4_50
  ID 1 (uno solo), quadrato nero 180 mm, stampa al 100%. Provato su immagini sintetiche con rumore e sfocatura: letto 20/20 a 8 e
  10 m (25/20 px), 19/20 a 12 m, 0/20 a 15 m. Quindi fino a 12 m.

## Riferimento a terra
- **Origine O** = punto a terra sotto il centro fra le due lenti (filo a piombo).
- **X** = avanti, lungo l'asse della bici (linea col gesso da O in avanti).
- **Y** = di lato: **SX = verso sinistra**, **DX = verso destra**, guardando come guarda la bici.
- Misure al centro del tabellone / del marker; altezza = centro da terra.
- La bici NON si tocca per tutta la registrazione (cavalletto, nessuno si appoggia, case chiuso).

## Parte 1 — tabellone, 1-4 m (forma della lente, interasse, rotazioni)
Per ogni punto 3 pose ferme **2 s**: (1) dritto verso la bici, (2) girato ~25° (alternare sx/dx), (3) inclinato ~25°
(alternare avanti/indietro). Tenerlo dai bordi, senza coprire i marker.

| X (avanti) | Y | altezze del centro |
|---|---|---|
| 1,0 m | 0 · SX 0,15 · DX 0,15 | 0,70 (a 1 m 5 pose: dritto, girato sx, girato dx, avanti, indietro) |
| 1,5 m | 0 · SX 0,45 · DX 0,45 | 0,45 · 0,70 · 1,00 |
| 1,5 m bordi | SX 0,65 · DX 0,65 | 0,70 |
| 2,0 m | 0 · SX 0,70 · DX 0,70 | 0,25 · 0,70 · 1,15 |
| 2,0 m bordi | SX 0,90 · DX 0,90 | 0,70 |
| 3,0 m | 0 · SX 1,30 · DX 1,30 | 0,25 · 0,70 · 1,50 |
| 3,0 m bordi | SX 1,50 · DX 1,50 | 0,70 |
| 4,0 m | 0 · SX 1,85 · DX 1,85 | 0,70 (al centro anche 0,25 e 1,80) |

I "bordi" mettono il tabellone sul bordo destro dell'immagine B e sul bordo sinistro della A (il buco della v8).
~125 pose, ~20 minuti.

## Parte 2 — marker A4 su punti misurati, 5-12 m (scala e distanza vera)
Daniele 05/12: "facciamo una bella calibrazione entro i 4 metri" + marker A4 per le misure lontane.
Marker incollato piatto su un cartone rigido, dritto verso la bici, centro a ~0,70 m (sedia/scatola). Posizione
misurata **a nastro da O**: X avanti e Y di lato, al centro del marker. Fermo 3 s per punto, poi si sposta (con 2-4
stampe se ne mettono più insieme).

| X (avanti) | Y |
|---|---|
| 5 m | SX 1,5 · 0 · DX 1,5 |
| 7 m | SX 2 · 0 · DX 2 |
| 10 m | SX 3 · 0 · DX 3 |
| 12 m | 0 |

A 5 e 10 m al centro anche basso (~0,25) e alto (~1,50).

## Parte 3 — paletti 15-20 m (solo verifica)
Paletto o cono a 15 e 20 m al centro, distanza a nastro da O. Lo segno a mano sull'immagine.

## Cosa scrivere (le misure vere)
Lato quadretto del tabellone e lato nero del marker A4 col metro; per ogni marker e paletto X e Y misurati.
Una foto del foglio con le misure va bene.

## Uso dei dati (deciso prima di misurare)
- Forma della lente, interasse e rotazioni: SOLO tabellone 1-4 m (parte 1).
- Scala lontana (fB e d0): metà dei punti marker (parte 2).
- Verifica MAI nel fit: l'altra metà dei punti marker (alternati per distanza e lato) + paletti della parte 3.
- Gate: errore ≤2% sotto i 10 m sui punti di verifica, dy mediano <0,5 px e p95 <1 px su una sessione diversa (un
  giro dopo la calibrazione).

## Ordine
1. Daniele dice "ora" vicino al logger (la bici si muove un attimo per svegliarlo).
2. `python3 logger02/calibrazione.py inizio --min 60`: modalità calibrazione del firmware che gira (`/calib?min=60` sulla A,
   c'è dal 27/11; la B segue la A) e la sessione di A e di B viene segnata come **CALIBRAZIONE, non giro** in
   `logger/depth/registro_calib.json` (niente manovre, situazioni, dataset di guida, monitor dei giri). 60 min perché
   con le misure lontane serve più di mezz'ora. `calibrazione.py stato` dice quanto manca.
3. 10 s senza niente davanti (sfondo per il dy), parte 1 dal vicino al lontano, parte 2, parte 3.
4. Fine: `python3 logger02/calibrazione.py fine`. Scarico SOLO questa sessione (lo scarico logger02 resta in pausa; le
   sessioni 20261205_070932 e 20261205_072330 della mattina sono escluse in `.non_salvare_logger02`).
5. Calibrazione da zero (niente valori delle versioni vecchie), poi asmile-calib-critico.
6. Salvataggio CON LA DATA (Daniele 05/12), mai sovrascrivere: `logger/depth/calib_logger02.<AAAAMMGG>.json`, poi
   `python3 logger/depth/registro_calib.py aggiungi logger02 calib_logger02.<AAAAMMGG>.json --da <inizio della sessione
   di calibrazione> --altezza 0.712 --nota "..."`. Da lì ogni sessione prende da sola la calibrazione valida quando è
   stata girata (registro_calib.calib_per_sessione).
