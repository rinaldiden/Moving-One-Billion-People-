# Stop e semaforo: la vista (D062, D063) — 21/12/2026 sera

Daniele 21/12 sera: «dobbiamo fermarci meglio agli stop, vederli tutti» (D062) e «riconoscere la luce del semaforo» (D063).
Comparto 1 (segmentazione) e il maestro che la insegna. Solo Mac: niente Pi, niente guida, niente candidata senza esame e firma.

**STATO 21/12 20:25: etichette stop rifatte con le risposte di Daniele (D064) e criterio stop alzato PRIMA della notte.
L'allenamento è uno solo, quello della rete intera (`../rete_intera_20261221/notte.sh`, alle 20:12 aspetta ancora il maestro su
16:55); la testa stop si riallena DOPO, in coda (`dopo_notte.sh`). Il numero sul banco stop della rete nuova esce stanotte: oggi
NON è migliorato niente a bordo.**

## 0. D069 — la frenata dopo il VERDE (21/12 sera, urgente)

**Trovata: giro 10:03, 830 s (10:16:59).** Pagina: http://localhost:8765/casi/session_20261221_100308/semaforo.html (primo caso,
video 820-842 s; poi l'arrivo al rosso 735-760 s e i semafori lontani 822-834 s).

| s video | cosa |
|---|---|
| 738-750 | il maestro vede il pallino in ALTO acceso (ROSSO) su 3 semafori dell'incrocio Mazzini/Pedrotti/Viale Italia (14 fotogrammi, due camere: altezza 1,9-2,6 m) |
| 743 | Asmile frena per la FRECCIA a terra (L1 "STOP a 4,4 m", errore, D064) |
| 752-756 | frena alla linea vera (L1) e si ferma: giusto, era rosso |
| 756-829 | fermi alla linea; il semaforo vicino è fuori dall'inquadratura, quelli lontani (a ~30 m, corpo ~50 px) non si leggono in mono |
| 829 | si riparte (verde) |
| **829,7-832** | **Asmile, regola L1: "STOP a 3,8 m"** = la STRISCIA PEDONALE subito dopo la linea. Freno 4,5° -> 34° -> **49°** (832 s), da **7,3 a 1,5 km/h** in mezzo alle strisce. Davanti: niente ostacoli, nessuna Persona sulle strisce (veicolo a 11,6 m e muri a 11-12 m, lontani) |
| 834-836 | rilascia e riparte |

Motivo sbagliato: strisce pedonali prese per linea di stop (stesso errore di D061 e dei "stop falsi" del banco), e nessuna regola
sapeva che il semaforo era verde. Con D069 la linea dopo il verde non deve far frenare; con la vista giusta le strisce non sono
uno stop (il maestro dello stop ora le scarta, sez. 1).

**Stato della lampada per la guida in ombra (pronto):** `semaforo_maestro.StatoPerGuida.aggiorna(t, crop, d_semaforo_m, d_linea)`
restituisce `st['semaforo'] = dict(stato 'rosso'|'giallo'|'verde', conferme, d_linea, d_semaforo_m, visto)`, il formato di
`guida_v1212.semaforo`; ricorda lo stato 12 s quando il semaforo esce dall'inquadratura. Per il rigioco:
`semaforo_maestro.py guida <sessione>` -> `~/.asmile_seg_models/pi/bordo_snello/semaforo/<sessione>_guida.jsonl` (10:03: 14 righe,
tutte rosso). Su un fotogramma isolato la lampada può uscire "giallo" (744 s): la regola deve chiedere >= 2 conferme.
**Limite da dire**: da fermi alla linea il passaggio rosso -> verde oggi NON si vede (semaforo vicino fuori campo, lontani illeggibili).
Il "verde" va preso dal ripartire della bici col semaforo ricordato (SEM_DOPO_VERDE_S della guida) finché non c'è una vista migliore
(camera più larga, TODO fisheye 15/12).

## 1. STOP

### Cosa ho trovato (prima di allenare qualsiasi cosa)
Il maestro dello stop (`training/perception_pipeline/stop/stop_maestro.py`) non girava più sui giri di #001 dal 17/12 (lo
chiamava solo `maestro_logger`) e sui giri di oggi non trovava né i video (ora stanno accanto alla cartella) né i sensori (file a
data finta). Sistemato, l'ho fatto girare sui 4 giri di oggi e **ho guardato a occhio ogni stop che dava come vero**.
Tempi = secondi del video della camera di Asmile (`tempi_video.py`).

| giro 10:03 | eventi "stop vero" | veri | sbagliati |
|---|---|---|---|
| PRIMA (regole del 14/12) | 11 | 2 (336 s, 712 s) | 9 strisce pedonali (254, 279, 372, 754-830, 880, 1014, 1043, 1053 s) |
| 1° giro di correzioni (21/12 19:00) | 3 | 3 (336 s scritta + linea, 712 s) | 0, ma 4 stop veri persi |
| DOPO (D064, 21/12 20:20) | 7 | 7: 231 s, 336 s, 368 s, 712 s, 752 s, 1023 s (+ scritta 336 s) | 0 (guardati a occhio) |

Correzioni, tutte misurate sulla 10:03 e sulla 16:55:
- **strisce pedonali non sono lettere**: barre tutte piene (riempimento >= 0,75, senza buchi) = strisce (la scritta vera ha una
  lettera a 0,59);
- **contro-prova del maestro**: pixel "strisce" del maestro (Mask2Former) nella strada davanti, ma SOLO alla linea o più vicino
  (le pedonali subito dopo una linea d'arresto vera non la smentiscono, 10:03 752 s). Stop veri 0-16 px, strisce prese per stop
  5 000-28 000;
- **D064, linea di traverso larga solo sulla nostra corsia = STOP** (Daniele: «quella di traverso larga come questa è stop, solo
  per la corsia di marcia»): basta >= 1 m davanti alla bici, larga >= 0,3 m, entro 45 gradi (si arriva di sbieco). Così il maestro
  prende lo stop in fondo alla discesa della 16:55 (49,7-51,3 s, prima perso) e la seconda linea della 10:03 (752 s);
- **D064, freccia a terra = negativo**: la freccia a T che indica le direzioni (10:03 740-744 s) non è uno stop; i suoi fotogrammi
  entrano come negativi anche se cadono nei 10 s prima dello stop vero;
- **verifiche a occhio** (`stop/verifiche_a_occhio.json`, vincono sulle regole, si correggono con le risposte di Daniele): smentiti
  foglie sui ciottoli (10:03 64 s), bordo in pietra dei parcheggi (434 s), righe dei parcheggi (11:34 302 s); dubbio la barra corta
  all'uscita del vicolo (10:03 129 s).

Set stop dei giri di oggi: 10:03 79 positivi e 106 negativi (7 stop), 11:34 0 e 40, 16:55 4 e 4 (1 stop), 17:01 0 e 3.
Ricontrollati con la regola D064 anche 11:34 e 17:01: nessuna linea di traverso sulla corsia (11:34 218 s e 378 s restano dubbi
deboli, a occhio niente linea). Velocità solo dalla ruota (`velocita_ruota.py`).

### Asmile in uso sui giri di oggi (registro di bordo, regola L1 "STOP", guardati a occhio)
| giro | episodi L1 | stop veri presi | falsi | stop veri persi |
|---|---|---|---|---|
| 10:03 | 7 | 226 s, 337 s, 712 s, 1022 s | 576 s (vialetto), 829 s (strisce pedonali), 743 s (la FRECCIA, D064: la seconda linea a 752 s è stata superata) | 368 s, 752 s |
| 11:34 | 2 | - | 202 s (muro in curva), 284 s (bordo strada) | - |
| 16:55 | 0 | - | - | 50 s (fondo della discesa, D064) |
| 17:01 | 0 | - | - | - |

Risposte di Daniele (D067, id 3000015-3000017, scritte in `verifiche_a_occhio.json`, 10:03 rifatta): 226 s STOP sì («si vede
benissimo»), 1025 s STOP sì (erano già positivi), 1109 s NESSUNO STOP (il "cartello dubbio" diventa 5 negativi, 1106-1110 s).
10:03 ora: 7 stop veri, 111 negativi. D070: anche 129 s (barra corta all'uscita del vicolo) è STOP: 10:03 = 8 stop veri, 85 positivi.
D070 classi: 11:34 447,9 s muro letto VEICOLO (errore di classe, conferma di Daniele in `seg_veicolo` e `seg_muri` del catalogo). Classi (cercatore, `catalogo_segmenti.jsonl`, conferme di Daniele): 945 s FIORIERA (né auto
né prato: sbagliavano maestro e Asmile), 618 s CORDOLO sì.

### Stop dal logger02 (Daniele 21/12 ~22:15: «altri stop o cordoli - abbiamo allenato queste?»)
Per la VISTA le immagini del logger vanno bene (D042 vieta solo la guida dai logger). Cosa ho trovato:
- **Sul Mac ci sono solo 73 minuti di video del logger02** (12 giri: 07/12 15:23, 19/12 14:59 e 15:12, nove giri del 21/12). Le
  "migliaia di clip" sono le righe dei csv: i video degli altri giorni sono su TeraBox. Ho fatto riscaricare i giri con più stop
  visti dal maestro (10/12 11:12, 11:15, 11:37 e 11/12 10:57, 10:58, 11:07, 11:19, 11:38: ~1,8 GB, ~170 KB/s, finisce stanotte).
- `stop_maestro.py` ora lavora anche sul logger02: calib del logger02 per sessione (`registro_calib.json`, mai #001); "Daniele si
  ferma" dall'IMU del logger (vibrazione sotto 0,02 g: fermo 0,001-0,002, in moto 0,06-0,3 g; il logger non ha GPS né ruota nei
  file); strisce del maestro dalle clip A; regole D064/D067; verifiche a occhio con tempi dell'orologio della camera A.
- **Tutti i "stop" automatici del logger02 guardati a occhio erano falsi**: i 6 nuovi (disegno del selciato, sole, gradini di
  ciottoli, abbagliamento di notte) e i **12 già nel set dal 17/12** (tratteggio, dosso, strisce pedonali). Questi 12 insegnavano
  alla testa stop che strisce e dossi sono stop: li ho girati in negativi. La camera del logger (esposizione, sole) e la mancanza
  di GPS/ruota rendono le prove automatiche deboli: **sul logger02 un positivo entra solo dopo verifica a occhio o di Daniele**
  (altrimenti resta dubbio), e un negativo con la bici che si ferma subito dopo resta dubbio (potrebbe essere uno stop perso).
- Set stop adesso: #001 191 positivi (9 giri), logger02 0 positivi; negativi #001 531, logger02 669.
- **10/12 riscaricato e guardato a occhio (23:30)**: 2 stop veri del logger02 (11:37 117 s scritta STOP + linea; 11:15 557 s linea
  di traverso sulla corsia, D064) -> 11 positivi; 6 eventi falsi (ciottoli, panche, foglie) -> negativi; tolti 2 fotogrammi del
  "senno di poi" finiti sulle strisce pedonali. 11/12 in riscarico: si etichetta nella catena, positivi solo dopo verifica.
- `stop_logger02.sh` (in coda): aspetta la fine della rete intera e dei riscarichi, rifà tutti i giri del logger02 sul Mac e
  riallena la testa stop UNA volta col cancello di sempre. Risultato sotto quando esce.
- **Dubbi a Daniele**: nessuno ancora (max 5, con video): i positivi dei giri riscaricati li guardo prima io.
- **Cordoli dal logger02: NON fatti stanotte.** `cordoli_estrai` è scritto per #001 (video, calib, ruota); per il logger servono
  calib e IMU come sopra e, visto quanto sbagliano le prove automatiche sul logger, una verifica a occhio. Prossimo giro.

### Risultato della notte (22/12 03:55)
| | stop presi sul banco 11/12 (10 veri) | fotogrammi con stop falso davanti (banco fisso 658) | esito |
|---|---|---|---|
| Asmile in uso | 2 | 3 | - |
| rete intera ri21_s0 / ri21_s1 | 1 / 3 | 2 / 3 | NON candidate (C1-C5) |
| rete intera ri21b_s0 / ri21b_s1 | 1 / 1 | 4 / 3 | NON candidate |
| rete intera P1 / P2 | 3 / 3 | 3 / 2 | NON candidate |
| testa stop (03:51, set con logger02 e D064-D070), soglia 0,90 | 6 | 34 | NON passa (falsi) |
| testa stop, soglia 0,99 | 2 | 3 | NON passa (non prende di più) |

Nessuna arriva al criterio stop (>= 5 su 10 senza più falsi). La testa sopra Asmile congelato resta nello stesso limite del 14/12:
prendere più stop costa 10 volte più stop falsi. Il set è ancora piccolo: 197 positivi da #001 e 22 dal logger02.
Logger02 nella catena: 8 giri sul Mac (i giri del 19 e 21/12 sono già tornati su TeraBox); 11/12 guardato a occhio dopo la
catena: 3 stop veri (10:58 186 s uscita dal vicolo, 244 s e 307 s linee di traverso sulla corsia), 4 falsi. Questi entrano dal
prossimo riallenamento (non rifatto: il limite è la rete congelata, non tre stop in più).

### Primi numeri della notte (21/12 21:55)
- **Testa stop** (`dopo_notte.sh`, 20:56-21:00, con le etichette D064 ma prima di D067): **NON passa**. A soglia 0,90 prende 6 stop
  su 10 sul banco 11/12 (in uso 2) ma con 46 fotogrammi di stop falso davanti sul banco fisso (in uso 3); a 0,995 torna 2 e 3.
  Stesso limite del 14/12: sopra Asmile congelato, più stop = più falsi. Le etichette D067 entrano al prossimo giro.
  Nota: è partita 4 minuti prima della notte rilanciata (il `notte.log` vecchio diceva FINITO); niente sovrapposizione con
  l'allenamento (la rete intera è partita alle 21:00:44), controllo corretto in `dopo_notte.sh`.
- **Rete intera ri21_s0**: NON candidata (C1-C5 no, C6 ok). Stop sul banco 11/12: **1 su 10** (in uso 2), falsi davanti 2 (in uso 3).
  ri21_s1 in allenamento.

### Il set della rete intera (coordinato con la notte)
La rete intera di stanotte impara anche lo stop. Prima la sua etichetta di stop veniva da SAM 3 da solo, che sulla 10:03 chiama
"linea di stop" le strisce pedonali. Ora (`prepara_set.stop_confermati`, legge il set stop quando parte) lo stop entra solo dentro
gli eventi confermati; fuori diventa "strisce" (se il maestro vede strisce) o "ignora"; nei fotogrammi positivi entra la maschera
geometrica della linea. Fotogrammi della 10:03 con linea di stop nel set: **SAM 3 71 -> confermati 27** (7 alle 19:00, prima di
D064). La 16:55 entra quando notte.sh fa la sua cache. Niente immagini su git.


### Criterio stop del giudizio della rete intera (alzato PRIMA degli esami, `giudica.py` C5)
Era "non peggiore". Ora: sul banco del giro 11/12 (10 stop veri, corretti a mano) **presi >= in uso + 3** (in uso 2, quindi
almeno 5 su 10), zebratura 14:44:58 non presa, stop falsi davanti sul banco fisso (658 fotogrammi) **<= in uso (3)**.
L'obiettivo D062 (>= 7 su 10) si riporta nel verdetto, a parte.
Se la rete intera vede meglio i cordoli ma non gli stop, NON è candidata: si tiene come base per il prossimo giro stop.

### Tabella prima/dopo (banco)
| misura | Asmile in uso (PRIMA) | rete intera ri21 (DOPO) | testa stop riallenata (DOPO) |
|---|---|---|---|
| stop presi, giro 11/12 (10 veri) | 2 | stanotte (`ri21_s{0,1}/verdetto.json`) | dopo la notte (`dopo_notte.sh`) |
| zebratura 14:44:58 presa | no | stanotte | dopo la notte |
| fotogrammi con stop falso davanti, banco fisso 658 | 3 | stanotte | dopo la notte |
| ms Mac 1 thread p50 / p99 | 23,1 / 25,1 | stanotte (C6 ±5%) | +0,7 (14/12) |

Onesto: la testa stop sopra Asmile congelato il 14/12 non passava (più stop presi solo con più stop falsi). Oggi ha più negativi
veri (strisce pedonali, muri, bordi: 165 nuovi) e il cancello è lo stesso, scritto prima. Se nessuna delle due passa, la strada è
la stessa della rete intera ma con più stop veri confermati: servono altri giri con stop (vedi sotto).

### Cosa serve per "vederli tutti"
Positivi confermati in tutto il set stop: 11/12 (9 eventi, ma è anche il banco: entra solo a pieghe), 16/12 (4), logger02 (5),
oggi 3. Sono pochi: per allenare bene servono 30-50 stop veri diversi. Un giro dedicato sugli stop di Tirano (gli stop OSM sono 23)
con #001, di giorno, passando ogni stop due volte, raddoppia il set in un'ora.

## 2. SEMAFORO (camere mono)

### Metodo (`semaforo_maestro.py`, nessuna rete nuova)
1. **Corpo**: riquadro "traffic light" di SAM 3 (maestro, 1 Hz), verticale (alto/largo 1,6-4,5).
2. **Lampada**: la macchia chiara tonda più grande dentro il corpo scuro, con la sua colonna scura sopra/sotto (le lampade spente);
   la sua altezza nel corpo dice quale: alto = rosso, centro = giallo, basso = verde. (Le tre fasce fisse non vanno: da lontano la
   lampada accesa "sbava" su due fasce.)
3. **Due camere**: lo stesso riquadro cercato sulla riga rettificata dell'altra camera -> distanza, altezza da terra 1,5-7 m,
   corpo alto 0,45-1,4 m (mediana sul semaforo).
4. **Tempo**: stesso stato in almeno 2 fotogrammi di fila dello stesso semaforo.
Costo: 0,06 ms p50, 0,5 ms p99 per semaforo sul Mac (un ritaglio a piena risoluzione dal fotogramma che il Pi ha già): nessuna testa
da allenare, niente ms sulla segmentazione.

### Numeri sui video di #001 sul Mac (14 giri con video e maestro)
| cosa | quanti |
|---|---|
| riquadri "traffic light" di SAM 3 | 486 |
| di forma verticale | 295 |
| con una lampada accesa (solo lampada) | 30 |
| confermati (lampada + tempo + due camere) | **14 fotogrammi, 3 semafori, 1 incrocio** (Mazzini/Pedrotti/Viale Italia, 10:03 738-750 s), tutti **rosso** |
| confermati sbagliati (guardati a occhio) | 0 su 14 |
| stato dato dalla sola lampada ma sbagliato (finestre, sole, sfocati) | tolto dal filtro tempo + due camere |

Banco fisso del semaforo: `~/.asmile_seg_models/pi/bordo_snello/semaforo/banco_semaforo.json` (28 riquadri: 14 rosso guardati a
occhio, 14 senza lampada leggibile), `semaforo_maestro.py banco`.

**I semafori nei video sono troppo pochi per allenare qualsiasi cosa**: un solo incrocio, solo rosso, niente verde né giallo
confermati. Gran parte dei riquadri di SAM 3 non sono semafori (specchi, finestre, cartelli). Con sole forte (01/12 15:13,
incrocio a 322-334 s) le lampade non si leggono in mono.

Uscita già nel formato della regola in ombra della guida (`training/virtuale/guida_v1212.semaforo`: st['semaforo'] =
stato 'rosso'|'giallo'|'verde', distanza, conferme): la regola resta in ombra finché la vista non è provata e firmata.

### Cosa girare (proposta per Daniele)
I 4 semafori di Tirano su OpenStreetMap: **Via Mazzini / Via Pedrotti / Viale Italia**; **Via Ninguarda / Via Lucini**;
**Lungo Adda IV Novembre / Via Giustizia**; **SS38 dello Stelvio** (46,2140 N 10,1754 E). Un anello che li passa tutti, 5 volte
ciascuno, fermandosi al rosso fino al verde (si prende anche il cambio rosso -> verde); con cielo coperto o a fine pomeriggio
(controluce e sole diretto spengono le lampade in mono). Servono almeno 15 passaggi per stato (rosso, giallo, verde) prima di dire
"riconosce la luce"; il giallo dura 3-4 s: si prende solo arrivando al verde che cambia.
Asmile in uso vede male il semaforo stesso (cercatore: 3 su 90 d'accordo col maestro): la lampada si legge solo se prima la
segmentazione trova il corpo. La rete intera di stanotte impara "traffic light" dal maestro sulla 10:03; poi si misura.

## 3. Cosa è cambiato nel codice (su git) e cosa resta locale
- `training/perception_pipeline/stop/stop_maestro.py`: video accanto alla cartella; sensori agganciati per t_ms + wall; velocità
  da `velocita_ruota.py`; niente più filtro t < 1000 s (giri nella prima ora dall'avvio); barre piene = strisce; contro-prova
  strisce del maestro (solo alla linea o più vicino); linea di traverso sulla sola corsia = stop e freccia a terra = negativo
  (D064); `verifiche_a_occhio.json`; un fotogramma positivo non si sovrascrive con un negativo; scrittura atomica dell'indice.
- `training/perception_pipeline/maestro_auto.py`: passi `stop_maestro` e `semaforo_maestro` dopo il cercatore per #001 (non rendono
  la sessione "parziale"). Valgono dal prossimo avvio di maestro_auto.
- `training/segmentation/rete_intera_20261221/prepara_set.py` (stop solo confermato) e `giudica.py` (C5 alzato).
- `training/segmentation/stop_semaforo_20261221/semaforo_maestro.py`, `dopo_notte.sh`.
- Locale (mai su git): set stop in `~/.asmile_seg_models/pi/bordo_snello/set_stop/` (copie di sicurezza `indice_prima_20261221.jsonl`,
  `fatte_prima_20261221.json`); semafori in `~/.asmile_seg_models/pi/bordo_snello/semaforo/`.

**NON VERIFICATO**: le regole nuove della scritta sul giro 11/12 (i video dell'11/12 non sono più sul Mac: le 102 righe del set
11/12 sono quelle del 14/12, rimesse com'erano; `eventi.json` dell'11/12 è stato sovrascritto vuoto da una prova).
