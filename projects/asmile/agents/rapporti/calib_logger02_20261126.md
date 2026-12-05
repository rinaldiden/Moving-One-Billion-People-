# Calibrazione logger02 del 26/11 (candidato v7) — il gate NON è verde

Solo logger02 (A sinistra, B destra, 1280x800). Nessun dato di altre unità usato per la geometria. Candidato: `logger/depth/calib_logger02.CANDIDATO_v7_20261126.json` (i vecchi non toccati). Misure: `logger/depth/banco_fisso_logger02_20261126.json`. Foto per il metro: `agents/prove/metro_finale_logger02_20261126/`.

## In breve
1. **La verticale (dy) si sistema, ma solo dentro una sessione.** Con la v7 il dy mediano in ogni zona dell'immagine sta sotto 0.5 px su fotogrammi mai usati nel fit (vicolo, garage). Zona basso-destra compresa: mediana +0.1 px. Il 95° percentile però resta 1.4 px (vicolo) e 2.7 px (strada al tramonto): **il criterio "p95 < 1 px" NON è raggiunto**. Parte di quella coda è rumore del misuratore (bordi, occlusioni, buio), ma non so quanta: NON VERIFICATO.
2. **Fra una sessione e l'altra la geometria si muove.** Con la stessa v6 il dy mediano vale +1.7 (24/11 14:57), +0.4 (25/11 mattina), +1.1 (25/11 10:23), −2.3 (26/11 16:09), −2.1 (26/11 16:30-17:00). Sono fino a 4.5 px di beccheggio relativo fra le due camere (circa 0.2 gradi), che arrivano a scatti fra una sessione e l'altra, non dentro. Una calibrazione fissa non può dare dy < 1 px in tutti i giorni: serve uno dei due, **irrigidire il montaggio delle due schede oppure misurare un solo numero (dy mediano) a inizio sessione e correggerlo** (un parametro, si fa dal video stesso). Cause possibili (case riaperto, bici maneggiata, schede che si flettono): non distinguibili con questi dati.
3. **Stabilità prima/dopo il giro (26/11):** vicolo 16:35-16:40 dy da −0.16 a +0.08; strada 17:00 (circa 100 s in moto, con buche) da −0.41 a 0.00, nessun salto, deriva circa 0.3 px. Il giro su strada coperto dalle coppie A+B è solo di circa 100 s (le altre coppie nel tratto sono garage fermo e buio; per 3-9 minuti dopo il vicolo la B non ha fotogrammi).
4. **La scala non è confermata a 5-10 m.** Ho solo i 6 punti col metro del 25/11 (1.95-4.1 m). Portati sulla geometria v7 (compensando l'offset verticale di quel giorno, +2.1 px) la scala si fissa con k = 1.0056 su |T| (188.5 mm; non è la baseline vera, assorbe la focale, la targa del 23/11 diceva 199±4 mm). Errori sui 6 punti: +5.5% (punto 1, bordo sinistro, escluso dalla scala), +2.5, +1.9, 0.0, −1.6, −1.6%. **Non sono indipendenti dal fit** (k è fittato su 2-6). Peggio: scala e d0 non si separano su 2-4 m. La regressione dei 6 punti dà d0 = +2.4 o +4.6 px, il candidato usa −2.55 (provvisorio, preso a occhio dalle colline lontane PRIMA della rimessa a fuoco, **non rimisurato**). Un errore di d0 di 2 px = circa 9% a 10 m. Per questo il metro a 5/10 m è indispensabile. Distanze del tabellone non usabili: il lato del quadretto (50 mm) è ricavato, non misurato, e i marker si vedono solo in un fotogramma.
5. Ruota BLE (15:47): non usata. Circonferenza non nota per questa bici e sessione 154711 con A+B non verificata: NON VERIFICATO.

## Come ho fatto (e cosa NON è)
- Coppie A+B per numero di fotogramma con |t_a(B)−t_a(A)| < 1 ms: 17 892 coppie, sincronia mediana 23 µs. Vicolo da fermo = fotogrammi 4650-10800 (persone e tabellone dentro, non usabili come tabellone: marker non visibili).
- Metodo senza tabellone: partenza dalla v6; fit su flusso ottico denso (8 fotogrammi del vicolo, 32 000 punti) di Rx, Rz, Ty, Tz, cy destra e k1,k2,k3 di entrambe le lenti. Fissi: f, cx, Ry (il dy non li vede: tengono la scala orizzontale della v6). Un modello più libero (anche f, cx, Ry) azzerava le zone ma spostava la disparità di 8-9 px e rompeva l'uniformità dei punti del metro: **scartato** (verificato col metro 25/11). Un modello con sole 5 rotazioni/traslazioni lasciava ±1 px agli angoli alti: scartato per le zone.
- Verifica fuori campione = flusso DIS su fotogrammi mai usati nel fit (vicolo altri 6, garage, strada), più SIFT indipendente sul JSON ricaricato (vicolo: mediana −0.03, 76% dei punti sotto 1 px; strada: −0.35, 59%).
- Il dy resta peggiore dove la scena è vicina (bordo sinistro del garage, fino a +1.1 px, oggetti a <1 m).

## Tabella errore per distanza
**Non disponibile in assoluto oltre 4 m** (manca il metro). Quel poco che c'è: 2-4 m entro ±2% sui punti 2-6 (non indipendenti), +5.5% al bordo sinistro a 1.95 m.

## Metro finale per Daniele
`agents/prove/metro_finale_logger02_20261126/foto_metro.jpg` + `punti.json`: fotogramma 8850 del vicolo (16:36, 26/11, logger02 fermo, camera rettificata v7), 7 punti numerati: 4.8, 5.0, 5.4 m (sx/dx, alto/basso), 7.05 e 7.1 m, 8.6 m, 12.2 m. Distanze calcolate dal punto di mezzo fra le lenti, scritte solo in punti.json e in `foto_metro_con_distanze_calcolate.jpg`. Limiti: nel vicolo non c'è niente a meno di 4.8 m (niente punto a 3 m), manca un punto al centro (il centro dell'immagine è il fondo del vicolo a 35-45 m, non misurabile); nel fotogramma c'è una persona lontana al centro (non su nessun punto). Il 12.2 m si misura solo se la bici sta ancora lì: la posizione della bici nel vicolo deve essere la stessa (centro lenti circa 0.83-1.1 m da terra, NON VERIFICATO).

## Interasse 150 mm contro 200 mm (con questa calibrazione)
Prodotto f×B misurato dalla v7 = 221.4 px·m (B effettivo 188.5 mm, f 1175 px). Per 150 mm si assume 0.75 volte (per ora è un calcolo, nessuna camera a 150 mm provata). Disparità misurata nel vicolo: 48 px a 4.8 m, 30 px a 7.1 m, 16 px a 12.2 m (a 150 mm: 0.75 volte). Rumore di disparità σ = 0.24 px misurato il 23/11 (interasse_150_logger02.md).

Errore di distanza % = Z·σ/(f·B), a σ = 0.24 px | con in più offset d0 di 0.5 px | con d0 incerto di 2 px (l'incertezza di OGGI):
| Z | disparità 200 | 200: σ / +0.5 px / +2 px | disparità 150 | 150: σ / +0.5 px / +2 px |
|---|---|---|---|---|
| 2 m | 111 | 0.2 / 0.5 / 1.8 | 83 | 0.3 / 0.7 / 2.4 |
| 3 m | 74 | 0.3 / 0.8 / 2.7 | 55 | 0.4 / 1.0 / 3.6 |
| 5 m | 44 | 0.5 / 1.3 / 4.6 | 33 | 0.7 / 1.7 / 6.1 |
| 10 m | 22 | 1.1 / 2.5 / 9.1 | 17 | 1.4 / 3.3 / 12.1 |
| 15 m | 15 | 1.6 / 3.8 / 13.6 | 11 | 2.2 / 5.0 / 18.2 |
| 20 m | 11 | 2.2 / 5.0 / 18.2 | 8.3 | 2.9 / 6.7 / 24.3 |
Distanza minima (disparità massima 270 px): 0.81 m a 200 mm, 0.61 m a 150 mm.
Conclusione: a 150 mm l'errore da rumore è ×1.33. Quello che decide il gate è d0: senza d0 misurato a ±0.5 px si resta fuori dal ±10% a 20 m anche con 200 mm. Il passaggio a 150 mm è accettabile solo dopo aver chiuso d0 e scala col metro; ora non lo posso confermare. **Effetto sul "case v7": NON VERIFICATO**, non trovo nei file cosa sia il case v7 né i suoi vincoli: se serve, dimmi dove è descritto.

## Che cosa serve per chiudere
1. Daniele misura col metro i 7 punti del vicolo (o altri fra 5 e 10 m, sx/centro/dx) e un paio a 3 m.
2. d0 vero: un punto a 30-50 m con distanza nota (es. un edificio misurato su mappa) oppure le colline lontane col fuoco di adesso.
3. Un giro su strada più lungo con A+B entrambe attive (oggi circa 100 s) per p95 in moto.
4. Decidere fra montaggio più rigido e dy a inizio sessione (punto 2 sopra).
