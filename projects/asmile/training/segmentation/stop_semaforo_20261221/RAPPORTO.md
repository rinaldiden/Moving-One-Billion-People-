# Stop e semaforo: la vista (D062, D063) — 21/12/2026 sera

Daniele 21/12 sera: «dobbiamo fermarci meglio agli stop, vederli tutti» (D062) e «riconoscere la luce del semaforo» (D063).
Comparto 1 (segmentazione) e il maestro che la insegna. Solo Mac: niente Pi, niente guida, niente candidata senza esame e firma.

**STATO 21/12 19:15: etichette pulite e criterio stop alzato PRIMA della notte. L'allenamento è uno solo, quello della rete
intera (`../rete_intera_20261221/notte.sh`, parte quando il maestro finisce 11:34/16:55/17:01); la testa stop si riallena DOPO,
in coda (`dopo_notte.sh`). Il numero sul banco stop della rete nuova esce stanotte: oggi NON è migliorato niente a bordo.**

## 1. STOP

### Cosa ho trovato (prima di allenare qualsiasi cosa)
Il maestro dello stop (`training/perception_pipeline/stop/stop_maestro.py`) non girava più sui giri di #001 dal 17/12 (lo
chiamava solo `maestro_logger`) e sui giri di oggi non trovava né i video (ora stanno accanto alla cartella) né i sensori (file a
data finta). Sistemato, l'ho fatto girare sui 4 giri di oggi e **ho guardato a occhio ogni stop che dava come vero**:

| giro 10:03 | eventi "stop vero" del maestro | veri a occhio | strisce pedonali prese per STOP |
|---|---|---|---|
| PRIMA (regole del 14/12) | 11 | 2 (333 s, 710 s) | 9 (251, 276, 369, 751-827, 877, 1011, 1040, 1050 s) |
| DOPO (regole del 21/12) | 3 | 3 (333 s scritta + linea, 710 s linea) | 0 |

Perché sbagliava: le strisce pedonali viste di fronte sono 3-6 barre lunghe lungo la marcia, come le lettere di STOP. Due
correzioni, misurate sulla 10:03:
- le barre tutte piene (riempiono il loro rettangolo >= 0,75, senza buchi) sono strisce, non lettere: S, T, O, P non riempiono
  (la scritta vera a 333 s ha una lettera a 0,59);
- **contro-prova del maestro**: pixel "strisce" del maestro (Mask2Former) nella strada davanti. Sugli stop veri 0-16 px, sulle
  strisce pedonali 5 000-28 000. Sopra 5 000 l'evento non è uno stop (diventa un negativo difficile, cioè proprio il caso in cui
  Asmile oggi vede uno stop che non c'è).

Altri giri di oggi: 11:34 nessuno stop (42 negativi), 16:55 e 17:01 nessuno stop (4 e 3 negativi; si rifanno da soli con la
contro-prova quando il maestro finisce la segmentazione). Velocità solo dalla ruota (`velocita_ruota.py`), tempi da `tempi_video.py`.

### Asmile in uso sui giri di oggi (registro di bordo, regola L1 "STOP", guardati a occhio)
| giro | episodi L1 | stop veri | falsi |
|---|---|---|---|
| 10:03 | 7 | 337 s, 712 s, 743 s (linea al semaforo rosso), 1022 s (scritta STOP) | 576 s (vialetto), 829 s (strisce pedonali); 226 s dubbio |
| 11:34 | 2 | 0 | 202 s (muro in curva), 284 s (bordo strada) |
| 16:55, 17:01 | 0 | - | - |

Stop veri che il maestro automatico NON ha preso sulla 10:03 (servono per il senno di poi; vanno a Daniele come dubbi, max 4):
746 s (linea al semaforo), 1025 s (scritta STOP a sinistra), 1109 s (cartello), 226 s (linea all'incrocio, forse precedenza).

### Il set della rete intera (coordinato con la notte)
La rete intera di stanotte impara anche lo stop. Prima di oggi la sua etichetta di stop veniva da SAM 3 da solo, che sulla
10:03 chiama "linea di stop" le strisce pedonali. Ora (`prepara_set.stop_confermati`) lo stop entra solo dentro gli eventi
confermati dal maestro dello stop; fuori diventa "strisce" (se il maestro vede strisce) o "ignora".
Fotogrammi della 10:03 con linea di stop nel set: **71 -> 7**. Niente immagini su git.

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
  strisce del maestro; scrittura atomica dell'indice.
- `training/perception_pipeline/maestro_auto.py`: passi `stop_maestro` e `semaforo_maestro` dopo il cercatore per #001 (non rendono
  la sessione "parziale"). Valgono dal prossimo avvio di maestro_auto.
- `training/segmentation/rete_intera_20261221/prepara_set.py` (stop solo confermato) e `giudica.py` (C5 alzato).
- `training/segmentation/stop_semaforo_20261221/semaforo_maestro.py`, `dopo_notte.sh`.
- Locale (mai su git): set stop in `~/.asmile_seg_models/pi/bordo_snello/set_stop/` (copie di sicurezza `indice_prima_20261221.jsonl`,
  `fatte_prima_20261221.json`); semafori in `~/.asmile_seg_models/pi/bordo_snello/semaforo/`.

**NON VERIFICATO**: le regole nuove della scritta sul giro 11/12 (i video dell'11/12 non sono più sul Mac: le 102 righe del set
11/12 sono quelle del 14/12, rimesse com'erano; `eventi.json` dell'11/12 è stato sovrascritto vuoto da una prova).
