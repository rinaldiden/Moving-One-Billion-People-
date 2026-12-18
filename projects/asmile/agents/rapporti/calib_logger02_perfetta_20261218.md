# logger02: calibrazione dalle sessioni già registrate — 18/12/2026 (asmile-calib, per Daniele)

## 5 righe per Daniele
1. Dalle sessioni che hai già fatto ho tirato fuori una calibrazione nuova per il periodo **dal 07/12 in poi** (dopo il rimontaggio): le due camere ora sono allineate in verticale (scarto 2,8 px → 0,0), verificato su un giro e su un altro giorno (officina 09/12). È già nel registro, tutte le pipeline la usano.
2. La distanza è buona: fino a 7 m sbaglia al massimo 2% (strada), a 6,5 m il marker torna giusto, a 13 e a 19,5 m è entro 2%.
3. **Non la chiamo "perfetta"**: manca una misura tra 8 e 10 m, la parte alta dell'immagine (cielo, cime dei palazzi) ha un errore di circa 1 px non coperto dal tabellone, e il punto zero della tua griglia dei marker (0,28 m dietro le lenti) è dedotto, non misurato.
4. I marker del 06/12 "a -10%" non erano un errore di scala: erano a posizioni dedotte dalle camere e le camere si sono mosse tra il 06 e il 07/12 (la convergenza è cambiata di circa 0,1°). Quindi serve ripetere un controllo ogni volta che si tocca il montaggio.
5. Per chiudere davvero mi basta **una sessione sola, di 15 minuti all'aperto** (vedi in fondo): 8 e 10,85 m col metro dalle lenti + 3 pose del tabellone in alto.

## 1. Cosa c'era e cosa ho recuperato
- Tabellone 06/12 (A 154405 / B 154653): i video ChArUco sono su TeraBox (890 MB, 40-130 KB/s) e **non li ho riscaricati**: le viste e le rilevazioni dei marker sono già nei pickle in `agents/prove/calib_logger02_20261206/` (viste.pkl, controlli_*.pkl) e la lente/T non cambiano.
- Giro 07/12 15:23 (A 152309 / B 152311, 29 clip, 264 MB): **riscaricato** (pacco `20261207`) in `asmile-loggers.noindex/_calib/giro_0712_1523` (collegamenti). Da qui il fit.
- Altre sessioni di calibrazione dopo il 07/12: **non ne esistono** (cercato in registro, manifest TeraBox 08-17/12, log, Downloads/Desktop: due foto Telegram del 16/12 sono la bici, non il tabellone; transcript: nessun nuovo tabellone). Le "foto e sessioni nuove" sono quindi il tabellone del 06/12 e il giro con i marker del 07/12.
- Unico altro giro A+B sul Mac: officina 09/12 (152701/152621), usato come **prova su un altro giorno**.

## 2. Punto 1: 0,28 m di scarto e multipli 1,96 / 2,17 m
**Era origine, non scala (07/12).** Misure indipendenti dalla griglia (grandezza del marker 180 mm con la focale, non usano baseline né rotazioni):

| posa | stereo (calib nuova) | da grandezza marker | griglia Daniele | stereo/lato |
|---|---|---|---|---|
| 6,51 m (514 fotogrammi, 4 soste) | 6,21 | 6,13 | 6,51 | 1,01 |
| "alla cieca" (Daniele 13,02) | 12,82 | 13,02 | – | 0,98 |
| 19,53 m (3 letture indipendenti) | 19,10 / 19,72 / 19,86 | 20,12 / 19,70 / 19,69 | 19,53 | ~0,98-1,0 |

La stereo e il marker si accordano entro ~2% a 6, 13 e 19 m **senza usare la griglia**: la scala è giusta a tutte le distanze; i 0,28-0,3 m in meno rispetto alla griglia sono la posizione dello zero della griglia (dietro le lenti). Prova che non è scala: uno scarto di scala darebbe lo stesso **per cento** a 6,5 e 19,5 m; qui è lo stesso **in metri** (-0,30 / -0,26).
**Limite onesto:** lo zero non l'ho misurato (serve sapere da dove hai misurato "O"); le letture a 19,5 m sono 3 (±2%).

**06/12 (multipli di 1,96 invece di 2,17, -10%):** la stereo del 06/12 sui marker dà 5,76 / 7,59 / 9,53 / 11,26 m contro 6,12 / 8,46 / 10,44 / 12,86 dalla grandezza del marker: stereo/lato 0,94 → 0,875, cioè uno scarto di disparità **costante di +2,5 px** (non di scala). E nello script i "multipli di 2,17 m" del 06/12 erano stati assegnati **dalle camere** ("confermati dalle cam"), non misurati col metro: sono etichette circolari. Il 07/12 stesso confronto dà ±0,5 px. Quindi tra la fine della sessione 06/12 e il 07/12 la convergenza della B è cambiata di ~2,5-3 px (≈0,13°), insieme al dy +2,8 px. Conclusione: la calib 06/12 è valida per il 06/12; il -10% non riguarda il montaggio di oggi. **Il montaggio non è stabile al livello di 0,1°** tra una sessione e l'altra: per questo il dy lo correggiamo sul giro e lo yaw va ricontrollato.

## 3. Punto 2: calibrazione per l'epoca dal 07/12 (scritta nel registro)
- File nuovo `logger/depth/calib_logger02.20261207_rimontaggio.json` (il file 06/12 non è toccato). Lente e |T| 197,6 mm dal tabellone; R ruotata sulla B: **pitch +0,128°, roll -0,014°, yaw 0**.
- Fit: solo corrispondenze SIFT naturali delle coppie **pari** del giro 07/12 (40 863 punti, tutta l'immagine). Verifica: coppie **dispari** (38 866 punti, mai usate), marker, strada, officina 09/12. Il metro e i marker **non** entrano nel fit.
- Yaw: il dy non lo vede. L'ho lasciato a quello del tabellone perché i marker (non fittati) lo confermano (tabella sopra). Provato anche a forzarlo coi punti lontani: darebbe -1 px, ma quei punti sono in alto, dove la lente non è verificata (vedi limiti), e peggiorerebbe i marker centrali.
- Registro: voce `da 2026-12-07T00:00`, altezza 0,712. Tra 06/12 17:35 e 07/12 15:23 non c'è nessuna sessione. Verificato `registro_calib.py`: 06/12 → vecchia, 07/12 e 09/12 → nuova. Script riproducibile: `logger02/calib_rimontaggio.py` (estrai / fit / dy).

**dy dopo la correzione**

| prova | prima | dopo |
|---|---|---|
| giro 07/12, coppie dispari: dy mediano | +2,88 px | **+0,008** |
| mediana |dy| / zone (9) | 2,89 | 0,29; ogni zona entro ±0,11 px |
| mediana per coppia, p95 | – | **0,30 px** (99% delle coppie <0,5) |
| p95 dei singoli punti SIFT | 3,96 | 1,93 (1,70 sulle sicure) |
| officina 09/12 (altro giorno): mediana per coppia p95 / max | +2,3 | **0,64 / 0,80 px** (mediano punti -0,46) |
| marker (7 pose) dy medio | +2,8 | 0,00 |

Il p95 dei singoli punti (1,7-1,9) è sopra 1 px: è rumore di localizzazione SIFT (cresce con la grandezza del punto: 1,5 sui piccoli, 3,0 sui grandi) e non bias, perché per coppia lo scarto è ≤0,3 px. Il gate "dy<1 px p95" lo do per **coppia e per zona**, non per punto singolo.

## 4. Punto 3: banco fisso (`logger/depth/banco_fisso_logger02_20261218.json`)
| fascia | riferimento (mai nel fit) | errore | gate | esito |
|---|---|---|---|---|
| 2-4 m | altezza dalla strada (0,712 m): 2-3 m 0,703, 3-4 m 0,710 | -1,3% / -0,3% | ±2% | OK |
| 1-4 m (montaggio vecchio) | marker col metro 06/12, 106 pose: 1 m -2,9%, 1,5 m -2,2%, 2 m -1,6%, 3 m -1,5%, 4 m -2,4% | -1,5…-2,9% | ±2% | entro 3%, non 2% a 1/1,5/4 m; non è l'epoca attuale |
| 4-7,5 m | strada: 4-5,5 m 0,722 (+1,4%), 5,5-7,5 m 0,700 (-1,7%) | ≤1,7% | ±5% | OK |
| 6,5 m | marker 6,51: stereo 6,21 | -4,7% grezzo; -0,4% con zero griglia; +1,3% sul marker | ±5% | OK (grezzo <5%) |
| 7,5-10 m | nessun punto (piano di strada non affidabile, nessun marker) | – | ±5% | **NON VERIFICATO** |
| 12,8 m | posa cieca (13,02) | -1,5% | ±10% | OK, riferimento incerto |
| 19,5 m | marker 19,53, 3 letture | +1,0% (mediana) | ±10% | OK |

Strada oltre 7,5 m: il piano per fascia (RANSAC) a 7,5-22 m prende muri e auto, mediane 0,47-0,67 con IQR enorme: **non uso questa misura** sopra 7,5 m.

## 5. Verdetto
**Giallo-verde, non "perfetta".** Tutti i gate passano sui punti misurabili (dy per zona e per coppia, ≤2% a 2-7 m sulla strada, marker entro 2% sulla grandezza, entro 5% sul grezzo), ma non posso dimostrarli tutti:
1. **7,5-10 m: nessun punto.**
2. **Alto dell'immagine**: sui punti lontani (montagne, y<150) la disparità è -0,9…-1,9 px invece di ~0 → lente non verificata là (il tabellone ha lasciato vuote le zone alto-sx e alto-c, già segnalato dal gate del 06/12). Oggetti alti a ~10 m: fino a ~6%. Non l'ho corretto (non ho dati nel resto dell'immagine per estrapolare).
3. **Zero griglia** dedotto, non misurato; 19,5 m con 3 letture.
4. **Stabilità dello yaw** provata su un solo giro (07/12): tra 06 e 07/12 si è mosso di ~0,13°. Dopo il 07/12 non ho una misura di yaw (non ci sono video con A+B all'aperto).
5. Tabellone 1-4 m: i dati sono del montaggio vecchio.

## 6. La sola misura minima per chiudere
Una sessione all'aperto di ~15 min con la calibrazione attuale, A+B accese: marker 180 mm a **8,0 m e 10,85 m misurati col metro dalle lenti** (dicendo da dove parte il metro) + 3 pose del **tabellone nel quarto alto dell'immagine** a 1,5-3 m (inclinato, in alto a sx/centro/dx). Da questa si chiudono 7,5-10 m, lo zero griglia, lo yaw attuale e la lente in alto.

## 7. File
- `logger/depth/calib_logger02.20261207_rimontaggio.json`, voce in `logger/depth/registro_calib.json`
- `logger/depth/banco_fisso_logger02_20261218.json`
- `logger02/calib_rimontaggio.py`

## Critico (asmile-calib-critico, 18/12/2026)
Rifatto da me con script mio (fuori dal repo, `nice`, 2 thread), mai sopra gli artefatti del produttore. Calib giudicata: `calib_logger02.20261207_rimontaggio.json`.

**Misure rifatte**
- Giro 07/12 15:23, fotogrammi MAI estratti dal produttore (frame%30==15; il produttore usava %30==0): 209 coppie, 87 393 punti SIFT. dy mediano +0,013 px; mediana per coppia p95 0,31 / max 0,41 px (0 coppie >0,5). Mediane per zona tra -0,08 e +0,08 px. Questo toglie il dubbio "pari/dispari vicine nel tempo": su fotogrammi nuovi il risultato è lo stesso. (Con 3 soli parametri di rotazione la fuga era comunque piccola.)
- Officina 09/12 (altro giorno, A 152701 / B 152621, 336 coppie, 52 073 punti): dy mediano **-0,45 px** (come il -0,46 del produttore); mediana per coppia p95 0,65 / max 0,81 px (30% delle coppie >0,5). Mediane per zona da -0,16 a -0,81 px (<1). Ma per zona e per coppia il p95 arriva a 1,0-1,3 px e qualche massimo a 1,9-3,5 px (scena al chiuso, pochi punti per zona): il gate "<1 px per zona" su 09/12 regge sulle mediane, NON sul p95 per zona-coppia.
- Punti lontani nel quarto alto (y<200): disparità mediana **-1,04 px** (produttore -0,9/-1,9): confermato. A 10 m (disparità ~25 px) = ~+4% di distanza, a 19,5 m (~12,6 px) ~+8-9% per oggetti in alto.
- Strada (RANSAC per fascia sui miei punti, pochi fotogrammi con piano buono): altezza 0,710 m a 1,5-3 m (25 fotogrammi), 0,687 (-3,5%) a 3-4 m (16), 0,736 (+3%) a 4-5,5 m (4). Coerente col banco fisso entro ~3%; campioni piccoli, non rafforzano né smentiscono il ±2% del produttore. Marker non rifatti (detector non rieseguito): NON RIVERIFICATI da me, accettati come dichiarati.

**(a) Usare la voce nuova al posto di quella del 06/12 per le sessioni dal 07/12: PASSA** (con `--parziale`, vedi sotto). Il guadagno è robusto e indipendente dal fit (dy da +2,8 px a ~0 sul giro, -0,45 px su un altro giorno) e non peggiora nulla di misurabile (lente e T identiche; yaw cambiato di 0,007 gradi, cioè 0,15 px).
Condizioni:
 1. La voce vale oggi "dal 07/12 in poi" senza fine: verificata SOLO il 07/12 e il 09/12. La deriva tra le due è già 0,45 px (circa 0,02 gradi). Sessioni 10-18/12: NON VERIFICATO. Le pipeline devono tenere la correzione dy in corsa (per sessione) e non fidarsi del dy statico oltre 0,5-1 px.
 2. Sopra ~7,5 m e nel quarto alto dell'immagine non usare le distanze senza margine: +4% a 10 m, ~+9% a 19,5 m per punti alti (bias -1 px di disparità).
 3. Aggiungere nella nota del registro la fine di validità "da verificare" e il limite alto/7,5-10 m, così chi usa la voce lo legge.

**(b) Dire "perfetta": NO.** Concordo col produttore e lo stringo: manca 7,5-10 m; lente non verificata in alto (confermato -1 px); zero griglia dedotto (0,28 m); yaw provato su un solo giro e il montaggio si è mosso di 0,13 gradi tra 06 e 07/12; 1-4 m del tabellone è del montaggio vecchio (-1,5/-2,9%). Gate "dy <1 px" per singolo punto non rispettato (p95 1,7-1,9 sul giro, 3,1 officina): rispettato per coppia e per zona (mediane), e il rapporto lo dice. Usare "buona, calibrata per l'epoca dal 07/12, dy <0,5 px per coppia", non "perfetta".

**TIENI:** voce nuova nel registro, file calib e script `calib_rimontaggio.py`, banco fisso, il dy corretto, la scelta di non fittare yaw sui punti alti, il rifiuto dichiarato di usare la strada >7,5 m.
**CORREGGI (solo questo):** (1) nota registro con limite di validità/alto/7,5-10 m; (2) sessione di 15 min già proposta in §6 (8,0 e 10,85 m col metro dalle lenti + 3 pose tabellone in alto), da cui chiudere zero griglia, yaw attuale e lente in alto; poi ripetere il dy su una sessione dopo il 09/12 per fissare la fine dell'epoca; (3) per "perfetta": chiudere i 5 limiti del §5.
Nessuna sicurezza persa: nessun VETO.
