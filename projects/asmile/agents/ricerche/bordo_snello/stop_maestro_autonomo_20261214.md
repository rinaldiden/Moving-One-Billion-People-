# Stop: il maestro li riconosce da solo (14/12)

Daniele 14/12: «troviamo il modo di migliorare sugli stop, molto importante. Tra poco arrivano tanti video dai logger e dobbiamo
essere pronti: tu maestro devi fare tutto da solo».

Lavoro fatto tutto sul Mac: niente sul Pi, nessun video su git, nessun SAM 3 lanciato (sono state usate le maschere SAM 3 già fatte
del giro 11/12). Ho usato 2-3 thread con nice, perché intanto girava il rigioco della v1.2.5.
Codice: `training/perception_pipeline/stop/`. Dati locali: `~/.asmile_seg_models/pi/bordo_snello/set_stop/`.

## 1. Come riconosce gli stop ora (`stop_maestro.py`)
L'etichetta dello stop non viene più da un modello solo. I candidati sono tre: Asmile in uso, la testa stop e SAM 3 dove ci sono
le sue maschere. Ognuno viene confermato o smentito da controlli indipendenti.
- **Geometria dalle due camere.** Il piano della strada viene dalla disparità della stereo di Asmile. Se il piano della stereo non è
  coerente (altezza a più di 10 cm dal montaggio, rollio alto), si usa il montaggio misurato con la stereo (0,821 m), che è il caso
  più frequente: per fotogramma la stereo ha retto 152 volte su 1519. La vernice si cerca nella vista dall'alto (x da -4 a 4 m,
  z da 1,2 a 16 m), come chiaro locale dentro le classi del piano strada.
  - **Linea di stop**: striscia piena spessa 0,25-0,75 m e lunga almeno 1 m, con la strada oltre (il bordo di un marciapiede non
    passa). Deve essere trasversale alla marcia (entro 35°) oppure parallela alla riga di una scritta STOP vicina. Questo serve
    perché la bici entra spesso di lato: alle 14:44:45 scritta e linea sono girate di 70-90°.
  - **Zebratura**: tre o più strisce parallele, oppure una macchia "a pettine" (le strisce unite dal bordo, come alle 14:44:58).
    Le strisce pedonali sono tre strisce lungo la marcia.
  - **Scritta STOP**: 2-6 lettere della stessa altezza (0,6-2,8 m), perpendicolari a una riga di 1,2-3,6 m. Con 2 lettere ci vuole
    anche il buco di una O o di una P. Niente OCR: una freccia è una macchia sola.
  - **Cartello**: ottagono pieno e regolare, misurato con la stereo (diametro 0,4-1,1 m, 0,9-3,3 m sopra la strada). Deve esserci
    sopra anche la classe "cartello stop" della rete.
- **Tempo.** Un evento è la stessa linea, scritta o cartello che si avvicina di almeno 0,3 m, coerente con la ruota (#001) o
  monotona (logger). Con la bici ferma non nasce nessun evento.
- **Prove esterne.**
  - GPS contro OpenStreetMap: `osm_stop_tirano.json`, scaricato una volta dall'API 0.6, con 23 stop, 9 precedenze e 682 incroci a
    Tirano. Overpass ci blocca, quindi è stato usato l'API.
  - Comportamento di Daniele: rallenta sotto 1,5 m/s o si ferma prima di arrivare alla linea.
  - Avvertenza: in OSM gli stop piccoli del centro non ci sono (quello più vicino ai 10 stop veri è a 120-440 m). Conta quindi
    l'incrocio entro 25 m, che c'era per tutti i 10.
- **Regola.** Per dire POSITIVO servono almeno una prova visiva (scritta, rete/SAM 3 d'accordo) e una esterna (OSM o Daniele). Sui
  logger, che non hanno GPS né ruota, servono due prove visive.
- **Senno di poi.** Una linea confermata da vicino si riporta indietro fino a 10 s o 25 m con la ruota, ed etichetta i fotogrammi in
  cui era lontana. Si prendono solo i pixel chiari che la rete vede come vernice: le macchie di sole no.
- **Negativi difficili.** La rete o la testa vede uno stop davanti, la geometria dice di no, non c'è una fermata vicino a un
  incrocio e non c'è nessuno stop nei 10 s dopo.
- **SAM 3 confermato.** Dove ci sono le maschere di SAM 3, le si tiene solo dentro un evento positivo del maestro.

## 2. Numeri prima / dopo sulle etichette

### Giro 11/12: 506 fotogrammi dei 7 tratti, verità = etichette corrette a mano (`valuta_stop_1112.py`)

| | stop veri presi (10) | zebratura 14:44:58 | fotogrammi stop giusti / falsi / mancati (181 veri) |
|---|---|---|---|
| PRIMA: SAM 3 da solo | 9 | **presa** | 119 / **15** / 62 |
| DOPO: maestro (geometria + tempo + prove + senno di poi) | 7 | no | 76 / 18 / 105 |
| **DOPO: SAM 3 confermato dal maestro** (la regola del set) | 7 | **no** | 91 / 18 / 90 |
| SAM 3 + i veti del maestro (veto per pixel) | 9 | presa (5 fotogrammi su 15) | 136 / 28 / 45 |

- **I 15 falsi di SAM 3** sono le zebrature di C (14:44:58) e di D. Il maestro li toglie tutti.
- **I 18 "falsi" del maestro li ho guardati a occhio.** Sono gli stessi 18 nelle due righe del maestro.
  - 9 sono stop veri che l'etichetta a mano non ha:
    - B 1841-1842: linea davanti alla scritta STOP grande;
    - D 1963.9-1964.9: linea con scritta a 18-22 m;
    - D 1968.4-1968.7: linea a 3-4 m.
  - 9 sono E 1990.8-1993.5, una fascia chiara al sole in fondo alla via. Anche l'etichetta a mano la chiama stop alle 1990.3, quindi
    resta dubbia.
  - Falsi chiari: 0.
- **Stop persi dal maestro: 3.**
  - A 14:41:13: linea molto consumata e obliqua, cartello tagliato dal bordo dell'immagine.
  - B 14:44:00 e 14:44:03: cartello piccolo (circa 18 px) e linea lontana.
  - Il maestro li perde perché non trova la geometria, non perché la sbagli.

### Giro 11/12 intero (1519 fotogrammi a 2 Hz, 53 s)
- 9 eventi positivi. A occhio, 7 sono stop veri, compresi 2 stop nuovi fuori dai 7 tratti (14:44:16 = 1880 s e 14:49:28 =
  2192 s), e 1 resta dubbio (14:50:09 = 2233 s, segni piccoli).
- Un falso c'era nella prima passata: una scritta trovata a bici ferma in garage. È stato tolto dalla regola "bici ferma = niente
  evento".
- I negativi difficili guardati a occhio sono piede del muro, ciottoli, cordolo e tombino. Due cadevano sopra uno stop lontano
  (1838, 2101); dopo la correzione della finestra di 10 s ne restano 0.

### Banco fisso: 658 fotogrammi singoli, niente tempo né GPS (`valuta_banco.py`)
- **Stop falsi davanti.** La geometria per fotogramma non conferma nessuno dei 3 fotogrammi con stop falso davanti di Asmile in uso,
  né dei 7 della testa a 0,99. A occhio, uno dei 3 dell'in uso (f002847) è una scritta STOP vera che l'etichetta del banco non ha:
  il banco resta fragile, come già scritto.
- **Stop dell'etichetta.** Degli 8 fotogrammi con stop nell'etichetta, la geometria ne conferma 0. Sono tutti della stessa scena
  25/11: lente con una banda scura, strada bagnata, scritta tagliata.
- **Falsi della geometria.** Su un singolo fotogramma la geometria scatta in 19 dei 650 senza stop (riflessi bagnati, ciottoli).
  Per questo il maestro decide solo per evento (tempo + prove), mai su un fotogramma.

### 14/12 e logger
- **#001, 14/12** (1064 fotogrammi): 0 positivi, 14 negativi difficili, 1 linea dubbia (a 2,6-3,3 m mentre Daniele rallenta).
- **#001, 11/12 seconda uscita (145544)**: 1 negativo.
- **logger02**: sul Mac ci sono solo le due sessioni del 14/12 (104559 e 111723). Sono in officina, ferme davanti a un muro: 0 eventi
  e 0 negativi su 943 fotogrammi (A+B accoppiate). Le clip del 13/12 e dell'11/12 sono già su TeraBox.
- **Coda casi dubbi**: 3 file, uno per sessione, con 7 momenti in tutto (al massimo 4 per sessione):
  `casi_dubbi/queue/stop_*.json`, stage `stop`.
- **Set stop di oggi**: 117 fotogrammi (77 positivi, di cui 42 col senno di poi; 40 negativi), 9 eventi positivi, tutti con la
  provenienza in `indice.jsonl`.

## 3. Aggancio ai video nuovi
`maestro_logger.py` (launchd ogni 5 min) ha una funzione nuova, `stop_dopo()`. Parte solo quando la segmentazione non ha lavorato in
quel giro e la coda del maestro #001 è vuota. Prende lo stesso lucchetto di SAM 3, quindi c'è un solo lavoro pesante alla volta.
1. Chiama `stop_maestro.py nuove 1`: fa una sessione nuova per volta.
   - logger02: quando tutte le clip A della sessione hanno il segno `.fatto`; sessioni di calibrazione escluse.
   - #001: sessioni dall'11/12 in poi. Per le date finte 20261030 conta la data del file.
   - Le sessioni già fatte stanno in `fatte.json`.
2. Poi chiama `riallena_testa.py`.

## 4. Riallenamento automatico (`riallena_testa.py`, D021)
- **Quando**: con almeno 15 eventi positivi nuovi oppure almeno 300 negativi nuovi. Asmile in uso resta congelato e la testa è
  piccola, come in `testa_stop.py`.
- **Dati**: i 506 fotogrammi corretti a mano, i 700 fotogrammi del TRAIN e il set del maestro.
- **Split**: per tratto o per blocco di 60 s, mai per fotogramma. Le righe del set che cadono nei tratti dell'11/12 seguono il
  loro tratto. Nella prima prova la fuga c'era (candidata 20261214_1617, SCARTATA): l'ho trovata e chiusa.
- **Cancello**, provato alle soglie 0,90 / 0,95 / 0,98 / 0,99 / 0,995. La candidata deve rispettare tutte e tre le condizioni:
  - prendere più stop dell'in uso sui tratti e sui blocchi tenuti fuori;
  - non avere più fotogrammi con stop falso davanti (banco fisso e negativi tenuti fuori);
  - non prendere la zebratura.
- **La candidata non va mai sul Pi da sola**: va in `testa_stop/candidate/<data>/` con `rapporto.json` e una riga IN PROVA in
  `training/virtuale/V1_2_CANDIDATI.md`.

### Prova di oggi (con `--forza`, 117 fotogrammi nel set)

| | stop presi fuori (giro 10 + set 9) | falsi davanti: fisso / negativi fuori |
|---|---|---|
| Asmile in uso | 2 + 3 | 3 / 1 |
| candidata 0,99 | 4 + 3 | 8 / 7 (bocciata) |
| **candidata 0,995** | **3 + 3** | **3 / 1** |

La candidata 0,995 passa il cancello, ma di poco: prende un solo stop in più. Il set di oggi viene da un solo giro, quindi il
guadagno vero arriverà con i video nuovi.

## Limiti
- Il controllo per fotogramma è permissivo. La precisione viene dal tempo e dalle prove, per questo sul banco di fotogrammi
  singoli la geometria non basta.
- Le linee molto consumate e i cartelli piccoli o tagliati non vengono presi: restano negli stop persi, e non diventano negativi
  grazie alla finestra di 10 s.
- I logger non hanno GPS né ruota, quindi servono due prove visive e il senno di poi usa la velocità stimata dall'evento.
- Per i video nuovi le maschere di SAM 3 non vengono salvate, quindi la regola "SAM 3 confermato" vale solo dove esistono.
- I ms della testa candidata sono quelli della testa di prima: +0,7 ms sul Mac, NON VERIFICATO sul Pi.
