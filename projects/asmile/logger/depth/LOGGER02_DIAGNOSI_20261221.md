# logger02: il video si sballa davvero? (diagnosi del 21/12/2026, asmile-calib)

Stato: **PASSA PARZIALE** di asmile-calib-critico (verdetto in fondo, correzioni applicate il 21/12 sera). La parola "perfetta" non si usa.
Solo letture sul Mac (nice, 1 coppia ogni ~1,5 s, niente GPU). Niente toccato su logger o Pi.

## Risposta corta
1. **No, il video non "si sballa" a caso.** Dopo il rimontaggio del 07/12 le due camere si sono mosse fra loro di **meno di 0,7 px in 14 giorni** (0,03 gradi) e di **0,1-0,3 px dentro un giro**. Gli urti (fino a 2,5 g) non causano nessun salto. La sincronia fra le due camere è a posto (sotto 0,3 ms).
2. **Il "salto" di 3 px che si vede nello storico è un artefatto dello strumento**: il monitor ha cambiato calibrazione (quella del 06/12 fino al 17/12, quella del rimontaggio dal 21/12). Sugli stessi giri rimisurati con entrambe le calibrazioni lo scarto fra le due è 2,82 / 2,86 / 2,87 px. Non è la bici.
3. **Via software si sistema la parte che si muove** (pitch e roll fra le camere): sui punti mai usati nel fit il dy per coppia (p95 della mediana per coppia) scende da 0,45-0,74 a circa **0,25 px da fermo o con guida dolce e 0,2-0,5 px in moto** (le cifre 0,07-0,21 della tabella sono le mie coppie migliori, NON una garanzia; il critico con coppie sue ha misurato 0,12/0,45). Non si sistema (e non è colpa della calibrazione) il rumore delle singole corrispondenze, e **non si può verificare** il yaw (distanza oltre 10 m) con i video di oggi: vedi "Cosa NON si sistema".

## Tabella: dy per giro (scala: calibrazione del rimontaggio 07/12; positivo = B più giù di A)
Giri con video (misura diretta, mediana per coppia, 5-95%) e giri senza più video (monitor + 2,85 px).

| giro (A) | fonte | coppie | dy mediano (5-95%) | pitch/roll px | altezza dal piano (metro 0,712) |
|---|---|---|---|---|---|
| 07/12 15:23 | video | 505 | +0,04 (-0,09 / +0,35) | +0,14 / +0,14 | 0,711 |
| 10/12 11:15 e 11:37 | monitor | 74, 31 | -0,01 / -0,06 | - | 0,70 / 0,69 |
| 11/12 (4 giri) | monitor | 27-52 | -0,24 ... +0,01 | - | 0,69-0,71 |
| 14/12 (2 giri) | monitor | 20-26 | +0,32 / +0,03 | - | - |
| 17/12 (6 giri) | monitor | 20-51 | +0,21 ... +0,44 | - | 0,62-0,72 |
| 19/12 14:59 | video | 459 | +0,60 (+0,47 / +0,76) | +0,64 / +0,21 | 0,697 |
| 19/12 15:12 | video | 227 | +0,45 (+0,39 / +0,73) | +0,42 / +0,26 | 0,698 |
| 21/12 13:56 (officina, fermo) | video | 445 | +0,47 (+0,41 / +0,52) | +0,49 / +0,26 | 0,731 |
| 21/12 15:24 | video | 254 | +0,42 (+0,33 / +0,67) | +0,41 / +0,63 | 0,674 |
| 21/12 15:31 | video | 215 | +0,40 (+0,33 / +0,64) | +0,47 / +0,18 | 0,762 |
| 21/12 18:33 | video | 159 | +0,55 (+0,43 / +0,70) | +0,38 / +0,66 | 0,710 |

Grafico (solo numeri, nessun fotogramma): `logger/depth/LOGGER02_DIAGNOSI_20261221_dy_nel_tempo.png`.
Per i giri del 08-18/12 il video non c'è più sul Mac (restano solo `*_frames.csv`, IMU, salute): lì vale solo il monitor, e le righe "monitor" sono NON VERIFICATE con altro metodo.
Le zone del monitor (9 zone, angoli compresi) stanno tutte entro ±0,3 px dalla mediana: lo scarto è uniforme, non c'è un angolo che parte.

## Le cinque cause, una per una
| causa | esito | prova |
|---|---|---|
| (a) meccanica: salto a un istante | **NO** | 6 giri, 330 urti >0,6 g (max 2,5 g): salto di pitch dopo-prima mediano -0,06...+0,03 px, p95 0,11-0,29 px = uguale a finestre prese a caso (0,10-0,28). |
| (a) meccanica: deriva lenta | **piccola, c'è** | -0,02...-0,07 px/min nei giri (0,1-0,3 px in 5 min); fra giorni 0,7 px picco-picco. Temperatura del chip: correlazione incoerente (da -0,64 a +0,08) con 10 gradi di escursione: non è chiaramente termica. Dopo i giri in moto il pitch è +0,1-0,2 px più alto che da fermo (5 giri su 6): flessione sotto carico, piccola. |
| (b) sincronia | **NO** | sfasamento fra fotogramma A e B più vicino: p95 0,06-0,23 ms in 40 giri su 42 (periodo 59,6 ms; fanno eccezione i 2 giri con B duplicata, vedi (c)). Dal video: dy contro giroscopio (2490 campioni fino a 60 gradi/s): sfasamento equivalente -0,2...+0,25 ms (IC95 chiusi su 0): a 30 gradi/s sono 0,1 px. |
| (c) fotogrammi persi/duplicati | **sì, ma solo B in 2 giri su 42** | 17/12 10:15 e 19/12 15:12: la B ha 203 e 233 timestamp duplicati a raffiche (~16 per 2,7 s) e 77-93 buchi. Nel giro 19/12 15:12 (c'è il video) il dy per coppia resta +0,4-0,6, non si vede un danno; da tenere d'occhio, causa lato firmware/scrittura B, NON risolta qui. Un buco di 118-178 ms a inizio pezzo c'è in quasi tutti i giri (primi secondi). |
| (d) calibrazione di partenza | **vera, ma una volta sola** | 06/12 dy <0,4 px; dopo il rimontaggio del 07/12 +2,8 px (R cambiata). Rimessa a posto con la calib del rimontaggio (18/12). Da allora la base regge a 0,5-0,7 px. |
| (e) strumento | **SÌ, due errori** | (1) il salto -2,8 -> +0,45 dello storico è il cambio di calibrazione (vedi sopra). (2) il p95 di |dy| sulle singole corrispondenze SIFT (1,4-2,8 px) NON misura la calibrazione: con affinamento a patch (NCC sub-pixel) sullo stesso giro in moto la mediana scende 0,50 -> 0,30 e il p95 2,9 -> 1,8 px, la stima del pitch non cambia. Il rumore sale in moto (sigma 0,3 -> 0,8 px) per sfocatura/compressione, non per le camere. |

## Cosa si sistema via software, provato
Metodo (`logger02/calib_sessione.py`): dalla calibrazione di base della STESSA unità (lente e |T| del tabellone 06/12, rimontaggio 07/12) si stima la piccola rotazione residua della B (pitch e roll) con un fit robusto su tutta l'immagine (modello dy = pitch(1+v²) + yaw·uv + roll·u + q·d). Nuovo json con data, mai sovrascritto. Segni verificati rimappando davvero (B spostata di 0,5 px, rimisurata).

**Prova dal vero** (`logger02/diagnosi_e2e.py`): fit sulla PRIMA metà del giro, calibrazione nuova scritta, SECONDA metà (mai vista) rettificata con la nuova e rimisurata da capo (SIFT rifatto):

| giro | |mediana dy| per coppia p50 / p95 / max: base | stessa, nuova calib |
|---|---|---|
| 07/12 15:23 | 0,05 / 0,18 / 0,43 | 0,12 / 0,20 / 0,33 (base già a posto: nessun guadagno) |
| 19/12 14:59 | 0,60 / 0,74 / 0,85 | **0,07 / 0,19 / 0,30** |
| 19/12 15:12 | 0,43 / 0,45 / 0,52 | 0,17 / 0,21 / 0,24 |
| 21/12 13:56 | 0,48 / 0,53 / 0,65 | **0,06 / 0,10 / 0,30** |
| 21/12 15:24 | 0,37 / 0,69 / 0,85 | 0,16 / 0,20 / 0,32 |
| 21/12 15:31 | 0,37 / 0,42 / 0,79 | **0,05 / 0,10 / 0,19** |
| 21/12 18:33 | 0,55 / 0,63 / 0,65 | **0,03 / 0,07 / 0,11** |

Correzione "in corsa" (causale: mediana delle stime dei 60 s PRIMA, mai la coppia stessa; `diagnosi_prova_correzione.py`): uguale alla correzione per sessione (p95 0,10-0,20), quindi si può fare a bordo senza aspettare la fine del giro. Dispersione residua per coppia (fondo di rumore): 0,05-0,22.

Zone 6x4 su tutta l'immagine (angoli compresi), mediana di zona dopo la correzione, coppie mai usate: massimo 0,18 / 0,23 / 0,29 / 0,40 px nei giri con 20-24 zone coperte. Nei giri con scena povera o buia (14/24 zone, officina, sera) alcune zone d'angolo hanno poche corrispondenze e la mediana di zona non è affidabile (nel test reale compaiono 0,9-5 px dovuti a corrispondenze sbagliate vicine): **angoli di quei giri NON VERIFICATI**. Una mappa residua fissa (polinomio) non serve: guadagno piccolo e instabile fra giri.

Registro (`registro_calib.json`, 6 voci nuove, vecchie intatte): `calib_logger02.20261219_sessione_145958.json`, `..._151253`, `calib_logger02.20261221_sessione_135620/152420/153132/183350.json`. Valgono per la sessione misurata; le sessioni senza video fino alla voce dopo usano la più vicina (stima, NON VERIFICATA).

**Zone con campo sotto 1 m (disparità >150 px):** in basso a sinistra del giro 21/12 15:43 (154313) la zona resta a ~0,9 px: guardato un fotogramma rettificato, è la bici stessa (telaio, sella, ruota anteriore a meno di 1 m), non la strada. Le zone con disparità >150 px sono escluse dal giudizio di zona (residuo dichiarato ~0,9 px); il test sulle zone vale per il campo oltre 1 m.

**Registro, prestiti:** le voci 19/12 15:12 (fino al 21/12 13:56, ~46 h) e 21/12 18:33 (aperta) coprono sessioni senza video oltre 1-2 h dalla misura: nella nota sono marcate **NON VERIFICATA**. `calib_sessione.py` ora rifiuta (nel codice) una --base che non sia di logger02.

## Cosa NON si sistema via software (e perché)
1. **Il rumore delle singole corrispondenze** (p95 1-2,8 px): è la misura (SIFT, sfocatura in moto, H.264), non la calibrazione. Il cancello "dy p95 <1 px" va giudicato sulla mediana per coppia e per zona; sul p95 delle singole corrispondenze nessuna calibrazione lo raggiunge con questo strumento (affinato: 1,8 px).
2. **Il yaw (convergenza) = scala oltre 10 m: non misurabile dal dy.** Marker del 07/12 a 6,5/19,5 m dicono scala giusta al centro (scarto costante 0,28 m). Il campo lontano (montagne) in alto nell'immagine (y<250) dà disparità all'infinito -1,2...-1,5 px il 07/12 e il 21/12 (stabile, non deriva), che sale a ~0 verso y 300. Quindi in alto la distanza di oggetti lontani è sovrastimata (+5% a 10 m, +10-13% a 20 m); al centro no. Non c'è un riferimento lontano nelle altre zone nei video di oggi: **NON VERIFICATO** al centro/basso dopo il 07/12. L'altezza dal piano (0,67-0,76 contro 0,712, ±5%) controlla la scala fino a ~10 m ma è cieca al yaw.
3. **Fotogrammi duplicati/persi della B** (2 giri su 42): si vedono solo dai timestamp, il fix è lato scrittura/firmware, non calibrazione.
4. **Camera che si muove durante il giro**: non si osserva (0,1-0,3 px, niente salti). Se un giorno si vedesse, il software può seguirla solo se lenta; un salto va fissato meccanicamente.

## Cosa fare alla bici/case
- Niente di urgente per il dy: dopo il rimontaggio regge. Se il dy mediano esce da ±1 px dalla calibrazione del giorno, rimontaggio vero (non deriva): rifare la voce di registro.
- **Richiesta a Daniele (yaw e scala oltre 10 m):** 5 minuti sul campo con un riferimento a 10 e 20 m (marker 180 mm o larghezza corsia) davanti al centro dell'immagine, oltre a un tratto con montagne a metà altezza immagine.
- Mettere in cantiere a bordo la correzione in corsa (pitch/roll, 60 s) e il controllo timestamp B duplicati nel monitor.

## Strumenti (tutti in `logger02/`)
`diagnosi_sync.py` (sincronia dai csv), `diagnosi_estrai.py` (corrispondenze per giro), `diagnosi_analisi.py` (modello), `diagnosi_prova_correzione.py`, `diagnosi_e2e.py` (prova dal vero), `diagnosi_raffina.py`, `diagnosi_grafico.py`, `calib_sessione.py`. Dati intermedi restano locali.

## Verdetto asmile-calib-critico (21/12/2026): PASSA PARZIALE
Rifatto dal critico su coppie diverse (183350 e 154313): correzione per sessione dy p50/p95 0,58/0,95 -> 0,12/0,45 px, zone 24/24 <=0,46; calib prestata da 153132/152420 a 154313 (1 h dopo): 0,64/0,68 -> 0,14-0,17/0,19-0,23; scala invariata (<=0,1%, <=0,07 px di disparita' a 3-20 m) su tutte e 6 le voci; registro: vecchie voci intatte, nuove con data e sessione, solo logger02.
Non dimostrato: p95 0,07-0,10 (con le mie coppie 0,2-0,45); zona in basso a sinistra di 154313 a 0,9 px (campo <1 m) non corretta; urti/sync/14 giorni non rifatti; yaw e scala >10 m (serve riferimento sul campo).
CORREGGI: numeri p95 onesti nel rapporto; zone d>150 px dichiarate o escluse; calib_sessione.py rifiuta base non logger02; voce prestata oltre 1-2 h = NON VERIFICATA nel registro.
