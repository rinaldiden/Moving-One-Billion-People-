# Stop mirato 14/12: copia della segmentazione rifinita sugli stop persi del giro comandato 11/12

Daniele 14/12: «riallenare la segmentazione solo per questi stop mancati in modo da fare un miglioramento mirato».
Comparto 1 (segmentazione) e basta: regole, L1, corridoio e freno non sono stati toccati. Tutto sul Mac, Pi spento, niente deploy.
Asmile in uso: `s4m_s0_int8_nhwc_rs` (mai toccato). Le copie stanno in `~/.asmile_seg_models/pi/bordo_snello/chirurgia/*_sm*_int8_nhwc_rs.onnx`.

## VERDETTO: NO, non è candidata per la v1.2.3
Sui fotogrammi del giro TENUTI FUORI la copia vede più stop (vedi sotto), ma sul banco fisso la **linea di stop peggiora** in
tutte e 4 le ricette provate: perde la regola "nessuna classe peggiora". Il motivo misurato: le etichette del giro insegnano alla rete
a colorare 'linea di stop' anche su cordoli, tombini, frecce e segnaletica (falsi da 9 458 a 19 000-44 000 pixel sul fisso).
Si tiene il set etichettato (506 fotogrammi, corretti a mano) per il prossimo giro del maestro. Il verdetto non dipende dai ms (sono uguali).

## Cosa ho fatto
1. **Fotogrammi** (`stop_giro1112.py estrai`): 506 fotogrammi a 3,75 Hz dal video della camera di Asmile (`moto_502_1252_right.h264`),
   in 7 TRATTI, uno per ogni avvicinamento a uno stop: A 14:41 (1690-1714 s), B 14:44:00-03, C 14:44:45-58, D 14:45:39, E 14:46:10,
   F 14:47:57-14:48:03, G 14:48:18-28. Ingresso salvato in due modi: come il dataset (ritaglio 1152x648 -> 512x288) e come lo vede il
   Pi (`asmile.ingresso.Ingresso`, 'rif'); le misure sul giro usano l'ingresso del Pi.
2. **Etichette** = SAM 3 (il maestro) rifatto sul ritaglio 1152x648, stesse regole di pittura del dataset + la frase in più per la
   linea di stop, lucchetto comune (50 min di MPS). Poi le ho GUARDATE tratto per tratto e corrette (`stop_giro1112_mano.json`):
   - C dopo 1912 s e D a sinistra: SAM 3 chiama "linea di stop" una **zona zebrata** (tratteggio obliquo di divieto di sosta): -> segnaletica.
     **Il caso 14:44:58 "linea 2,3 m" del maestro NON è uno stop: è la zona zebrata** (nessun pixel stop nell'etichetta corretta).
   - E (14:46:10), F (2105-2106 s), G (2127-2131 s = **14:48:28**): la scritta STOP e la linea erano dipinte da SAM 3 come 'freccia'
     o 'segnaletica' -> linea di stop, A MANO (è il caso in cui Daniele dice che anche il maestro la perde: confermato).
   - linee consumate viste da SAM 3 (conf >= 0,6, trasversali) ma tolte perché "non abbastanza chiare" -> rimesse; in A anche quelle
     tolte per una "freccia" che non c'è (in B la freccia di svolta c'è davvero e resta).
3. **Copia**: stessa rete e partenza di Asmile in uso (s4m_s0), stessa ricetta di s4m (KD morbida M3 + SAM 3 + stop x60), 2 000 passi,
   lr 0,001 (7 min a copia), più i fotogrammi del giro a quota fissa (`studente_morbido.py --giro --quota-giro`, `stop_mirato.sh`).
   Export int8 (`esporta.py`) + coda nhwc_rs: **STESSO GRAFO** di Asmile in uso (559 nodi, stessi operatori e forme).
4. **Split per tratto** (mai per fotogramma): piega 1 allena su B, D, F e misura su A, C, E, G; piega 2 il contrario.
   Ogni caso degli 11 è misurato da una copia che non ha mai visto il suo tratto.

## (a) Stop sul giro 11/12 — fotogrammi TENUTI FUORI (ricetta sm1, quota 0,15)
'preso' = in almeno 2 fotogrammi della finestra [-3 s, +1 s] la rete colora >= 30% dei pixel stop dell'etichetta (linea >= 150 px,
cartello >= 30 px), ingresso del Pi, int8.
| caso | cosa | tratto | Asmile in uso | copia fuori allenamento |
|---|---|---|---|---|
| 14:41:13 | stop a terra (Daniele), linea consumata | A | preso (4/15) | preso (4/15) |
| 14:44:00 | cartello a 8,7 m | B | no (0/15) | no (0/15) — nell'etichetta 1 solo fotogramma, troppo piccolo |
| 14:44:03 | cartello a 1,8 m | B | no (0/15) | no (0/15) |
| 14:44:45 | linea a 1,6 m | C | preso (10/15) | preso (10/15) |
| 14:44:58 | "linea 2,3 m" | C | — | — **non è uno stop: zona zebrata** |
| 14:45:39 | cartello (visto da L1) | D | no (0/15) | **preso (2/15)** |
| 14:46:10 | stop (Daniele) | E | no (1/15) | no (1/15) |
| 14:47:57 | linea (vista da L1) | F | no (0/15) | **preso (5/15)** |
| 14:48:03 | stop a terra (Daniele) | F | preso (3/15) | preso (5/15) |
| 14:48:18 | linea a 2,3 m | G | no (0/15) | no (1/15) |
| 14:48:28 | stop a terra, perso anche dal maestro | G | no (0/15) | **preso (4/15)** |
| **totale** | | | **3 su 10 veri** | **6 su 10 veri** |
IoU linea di stop sui tratti fuori: piega 1 0,163 -> 0,265, piega 2 0,261 -> 0,314; cartello 0,379 -> 0,357 e 0,02 -> 0,055.
(Con l'allenamento su tutti i tratti, cioè DENTRO, la copia sm1 ne prende 9/10 e sm4 8/10: numero solo informativo.)

## (b) Banco fisso (test fisso 658 fotogrammi #001, etichette SAM 3) — tutte le classi
| | Asmile in uso s4m_s0 | controllo sm0 (stessa rifinitura SENZA giro) | sm1 (quota 0,15) | sm2 (0,05) | sm3 (0,05, peso-stop 0) | **sm4** (0,05, peso-stop 0, senza linee consumate) |
|---|---|---|---|---|---|---|
| linea di stop int8: falsi px / mancati px / IoU | 9 458 / 4 487 / 0,376 | 7 908 / 5 791 / 0,341 | 44 157 / 819 / 0,211 | 29 469 / 918 / 0,282 | 28 752 / 888 / 0,288 | 19 334 / 1 725 / 0,346 |
| immagini con >= 150 px di stop falso | 5 | 4 | 30 | 23 | 18 | 10 |
Il controllo dice che la rifinitura da sola non crea falsi: li creano le etichette del giro (meno con meno quota e senza le linee consumate).

Macro (12), fp32 (`confronta.py s4m_s0 copia`) e int8 nhwc_rs (`valuta_vero.py`):
| macro | in uso fp32 | sm4 fp32 | sm1 fp32 | in uso int8 | sm4 int8 | sm1 int8 |
|---|---|---|---|---|---|---|
| linea di stop | 0,406 | **0,350** | **0,200** | 0,529 | **0,390** | **0,237** |
| persona | 0,300 | 0,296 | 0,306 | 0,272 | 0,257 | 0,286 |
| bici | 0,693 | 0,671 | 0,689 | 0,533 | 0,506 | 0,559 |
| linee | 0,229 | 0,222 | 0,185 | 0,207 | 0,171 | 0,150 |
| marciapiede/cordolo | 0,406 | 0,415 | 0,409 | 0,398 | 0,401 | 0,389 |
| ostacolo / veicolo / strada | 0,933 / 0,913 / 0,800 | 0,934 / 0,913 / 0,801 | 0,931 / 0,913 / 0,799 | 0,921 / 0,919 / 0,786 | 0,922 / 0,917 / 0,789 | 0,919 / 0,918 / 0,788 |
| strisce / vetro / sfondo / animale | 0,007 / 0,497 / 0,583 / 0,150 | 0,006 / 0,502 / 0,592 / 0,153 | 0,005 / 0,483 / 0,581 / 0,140 | 0,013 / 0,505 / 0,578 / 0,131 | 0,010 / 0,503 / 0,588 / 0,117 | 0,011 / 0,490 / 0,564 / 0,098 |
| media 12 macro | 0,493 | 0,488 | 0,470 | 0,483 | 0,464 | 0,451 |
| media 61 classi | 0,242 | 0,248 | 0,240 | | | |
| falsi allarmi nel corridoio | 0,137 | 0,084 | 0,121 | | | |
| verdetto confronta.py | — | PEGGIO (linea di stop) | PEGGIO | | | |
Per classe (61, fp32), sm4 contro l'in uso: peggio di oltre 0,02 linea di stop (0,406 -> 0,350), bici (0,506 -> 0,474), bidone,
cancello; meglio cartello STOP (0,19 -> 0,26), barriera (0,04 -> 0,16), vetrina, lampione, arco, fioriera, gradino.
Test vero (215 fotogrammi, int8): sm4 media 0,395 -> 0,401, persona 0,590 -> 0,613, linea di stop 0,200 -> 0,202 (niente di peggio di 0,02).
Avvertenza sul fisso: la linea di stop del test fisso viene quasi tutta da UNA scena (session_20261125_100852 f2821-2848), dove
l'etichetta stessa chiama 'segnaletica' una parte della linea: è una misura fragile, ma è il metro fissato e la copia lo perde.

## (c) ms
Stesso grafo ONNX di Asmile in uso (confronta_grafo: STESSO GRAFO, sm1 e sm4). Mac M4 Pro, 1 thread come a bordo, blocchi alterni,
200 inferenze: in uso p50 22,31 / p99 22,64 ms; sm4 p50 22,33 / p99 22,69 ms (uguali entro il rumore). Pi 5: stessi ms per costruzione
(stessi operatori e pesi della stessa forma) — **NON VERIFICATO sul Pi** (Pi spento).

## Cosa si impara / prossimo passo (proposta, non fatto)
- Gli stop persi del giro sono in gran parte un problema di ETICHETTE del maestro: SAM 3 chiama 'freccia' o 'segnaletica' le scritte
  STOP viste di sbieco, 'linea di stop' le zone zebrate, e scarta le linee consumate. Corretti a mano, la copia impara a vederli
  (3 -> 6 stop veri su 10 fuori allenamento), ma con pochi fotogrammi di un solo giro impara anche "vernice bianca a terra = stop".
- Per non pagare i falsi servono NEGATIVI del nostro mondo con lo stesso peso: fotogrammi con cordoli, tombini, frecce, zebrature dei
  giri già etichettati (non del rigioco), o etichette morbide del maestro corrette con le stesse regole a mano (scritta STOP = linea).
  Secondo me la strada giusta è correggere le regole di pittura nel MAESTRO (scritta STOP vista come freccia/segnaletica, zebrature)
  e rietichettare tutto: così il guadagno arriva su tutti i fotogrammi e non solo su 506.
- Il caso 14:44:58 va tolto dagli "stop persi": è una zona zebrata (comparto 1 del maestro, non di Asmile).

## File
- `agents/ricerche/bordo_snello/stop_giro1112.py` (estrai, etichetta, mano, valuta), `stop_giro1112_mano.json` (correzioni a mano con perché),
  `stop_giro1112.sh` (attesa Mac libero), `stop_mirato.sh` + `stop_mirato_catena*.sh` (copie), `studente_morbido.py --giro/--quota-giro`.
- Dati locali (mai su git): `~/.asmile_seg_models/pi/bordo_snello/stop1112/` (img, hr, bordo, lab, lab_hr, stop.jsonl, stop_nc.jsonl,
  giro_*.jsonl, base.json, p1_fuori.json, p2_fuori.json, tutti_dentro.json, valuta_vero_sm.json); copie in `~/.asmile_seg_models/pi/bordi/runs/sm*`.

## 14/12 15:30 — seconda via (Daniele: «allena solo quei segmenti, v1.2.5, mezz'ora»): TESTA STOP SEPARATA su Asmile CONGELATO
`testa_stop.py` / `testa_stop_valuta.py`. Asmile in uso intatto, si aggiunge solo un'uscita `stop_p` (Concat_4 a 1/4 -> conv1x1 93->16,
ReLU, conv1x1 16->1, sigmoide, 288x512): **61 classi identiche su 658/658 fotogrammi** del fisso. Allenata su pixel campionati dei 506
fotogrammi del giro + 700 fotogrammi del TRAIN (negativi cordoli/tombini/frecce/zebrature/scritte e positivi del dataset), pieghe per
tratto come sopra. Stop = seg {33,11} OPPURE testa > soglia. Corridoio = trapezio fisso davanti (approssimato, NON la L1).
| | in uso | testa 0,5 | testa 0,95 | testa 0,99 |
|---|---|---|---|---|
| stop veri presi fuori allenamento (10; 14:44:58 non è uno stop) | 2 | 9 | 5 | 4 |
| fisso: fotogrammi con >= 150 px di stop falso nel corridoio (658) | **3** | 180 | 35 | **8** |
| fisso: pixel stop falsi / IoU stop | 10 780 / 0,349 | 614 999 / 0,022 | 64 226 / 0,154 | 16 181 / 0,339 |
ms Mac 1 thread: in uso p50 22,19 / p99 22,84; con testa 22,88 / 24,39 (+0,7 ms, +3%; Pi stimato +3% circa, NON VERIFICATO).
**Verdetto: NON entra nella v1.2.5.** A nessuna soglia la testa prende più stop senza aumentare gli stop falsi nel corridoio
(a 0,99: 4 contro 2 presi, ma 8 contro 3 fotogrammi con uno stop falso davanti). Il criterio di Daniele (falsi stop nel corridoio non
peggiori) non è rispettato. Aggancio in asmile_v1_2_3 NON scritto.
