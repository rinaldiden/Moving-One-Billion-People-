# Testa cordoli (D056) — rapporto, 21/12/2026 (secondo giro)

Daniele 21/12: «fai già partire una testa che prende quei cordoli, marciapiedi e simili per evitarli in marcia. è superimportante».
Dopo il primo rapporto: «fai meglio su quei cordoli al parchetto e su altri che hai visto nel giro di stamattina»;
«li devi vedere tutti anche tu maestro». Lavoro del comparto 1 (segmentazione). Solo Mac: niente Pi, niente deploy.

## In breve
- **Una testa sopra Asmile congelato NON arriva a vedere i cordoli come il maestro.** È misurato. Anche allenandola apposta sul
  parchetto stesso (cioè barando), la somiglianza al maestro (IoU) arriva solo a 0,60. Il maestro ha 0,89, Asmile in uso 0,54.
  Quando inventa pochi cordoli quanto Asmile in uso (15-16), vede gli stessi pezzi (0,48-0,51 contro 0,50).
  Le feature di Asmile in uso non contengono abbastanza del cordolo: la testa non basta.
- **Le teste del 2° giro**: soglia scelta su dati di controllo separati, due semi. Vedono più pezzi di cordolo (nel parchetto
  0,50 → 0,53-0,55; fuori 0,30 → 0,37-0,39), ma inventano più cordoli davanti (parchetto 15 → 16-19; fuori 29 → 36-40).
  **L'obiettivo «sopra 0,50 con meno cordoli inventati di Asmile» NON è raggiunto.** Nessuna testa è candidata.
- **Cosa serve**: riallenare lo STUDENTE, cioè la rete intera e non una testa, sulle etichette della fascia (maestro + stereo).
  La rete va sbloccata, almeno gli ultimi blocchi e il ramo ad alta risoluzione. Le 61 classi cambiano, quindi serve il cancello
  completo. Il set per farlo è pronto (sotto).

## Il set (fatto, locale)
- 9 740 fotogrammi di #001 (calib `calib_asmile-001.json`, abbinamento delle camere coi tempi veri dei fotogrammi, non con il
  numero di riga). Ci sono il giro di stamattina 10:03 a 2 fotogrammi al secondo (3 133), il giro delle 11:34 (1 289, video
  completi, senza maschere del maestro perché SAM 3 non l'ha ancora fatto) e 15 sessioni dal 02/12.
- **5 028 fotogrammi con cordolo**, 8,0 milioni di pixel.
- **Etichetta = fascia intera** (alzata + spigolo):
  1. la stereo conferma un gradino di 6-40 cm sopra il piano della bici, lungo almeno 1 m;
  2. la macchia "cordolo" del maestro che tocca quel pezzo e che la stereo non smentisce diventa tutta cordolo;
  3. senza maestro si prende solo l'alzata entro ~12 cm. Una fascia di 25 cm allagava prato e collinette (guardato).
- Nel parchetto la fascia del maestro e quella della stereo coincidono quasi ovunque.
- Divisione per sessione o tratto, mai per fotogramma:
  - allenamento: 5 569 fotogrammi, compreso il giro di oggi fuori dal parchetto ±20 s e le 11:34, pesati il doppio;
  - **controllo** per la soglia: 16/12 10:29 + 14/12 18:13 (786 fotogrammi);
  - **esame**: parchetto 21/12 430-660 s (189 fotogrammi col maestro) + 16/12 17:00 + 19/12 notte (632).

## Numeri dell'esame (stessa misura per tutti)
"pezzi" = pezzi di cordolo confermati di cui almeno il 30% è visto. "inventati" = fotogrammi con almeno 150 px di cordolo nel
corridoio davanti, a più di ~0,5 m da ogni cordolo vero. "IoU maestro" = somiglianza con (maestro E stereo).

**Etichetta nuova (fascia intera)**

| chi | parchetto: pezzi / inventati / IoU / IoU maestro | 16/12 + 19/12: pezzi / inventati / IoU |
|---|---|---|
| maestro grezzo | 0,51 / 25 / 0,79 / 0,89 | 0,07 / 10 / 0,34 |
| **Asmile in uso** | **0,50 / 15 / 0,57 / 0,54** | **0,30 / 29 / 0,40** |
| testa v2 (feature 1/4), soglia 0,6 | 0,57 / 21 / 0,53 / 0,50 | 0,37 / 36 / 0,36 |
| testa v3 (feature + immagine a 1/2), seme 0, soglia 0,6 | 0,53 / 16 / 0,50 / 0,48 | 0,37 / 36 / 0,36 |
| testa v3, seme 1, soglia 0,6 | 0,55 / 19 / 0,54 / 0,51 | 0,39 / 40 / 0,35 |
| *tetto: v2 allenata SUL parchetto, soglia 0,7* | *0,51 / 16 / 0,62 / 0,60* | – |
| *tetto: v3 allenata SUL parchetto, soglia 0,6* | *0,57 / 23 / 0,63 / 0,60* | – |

La soglia 0,6 è stata scelta sul controllo con la regola decisa prima: la più bassa che non inventa più cordoli di Asmile in uso,
poi più pezzi.

**Primo giro (etichetta stretta, soglia scelta guardando gli esami: numeri ottimisti)**: testa 1x1 della ricetta stop scartata
(IoU massimo 0,27). Testa con contesto a soglia 0,6: pezzi 0,49 → 0,50 nel parchetto e 0,31 → 0,37 fuori, inventati 34 → 29 e
31 → 26. Con l'etichetta della fascia intera e la soglia scelta sul controllo, quel vantaggio non regge più.

## Perché la fascia sottile non ci sta, in numeri
- **Feature congelate**: il tetto (allenata e misurata sul parchetto stesso) è IoU maestro 0,60 contro 0,89 del maestro. Ai
  cordoli inventati di Asmile, i pezzi sono 0,48-0,51 contro 0,50. Il limite è dentro le feature, non nella testa.
- **Risoluzione**: aggiungere un ramo sull'immagine a metà risoluzione (v3, ~110 M MAC) non sposta il tetto (0,60 = 0,60).
  Un cordolino lontano è 1-3 celle a 1/4, ma con questi dati non è la causa principale.
- **Prima versione della v3**: con ReLU moriva (p massima 0,498). Corretta con LeakyReLU, poi rifatta con due semi.
- **Cosa serve** (stime NON VERIFICATE):
  1. Riallenare lo studente intero (DDRNet23-slim 512x288, stessa rete e stessi ms di oggi) con la fascia cordolo come etichetta
     della classe 46 e la distillazione dal maestro sulle altre classi, sui 9 740 fotogrammi + il dataset. Qualche ora di Mac
     (MPS, un lavoro alla volta). Poi cancello completo: le 61 classi cambiano.
  2. Se non basta: un ingresso più alto solo sulla parte bassa dell'immagine, oppure bordi più fini (la vecchia «testa r2»:
     +16% ms per +0,04 sui bordi).
  3. Sbloccare solo l'ultimo blocco è una via di mezzo: cambia comunque le 61 classi, quindi l'esame va rifatto tutto lo stesso.

## ms (Mac, 1 thread, 200 giri)

| | p50 | p99 |
|---|---|---|
| Asmile in uso | 22,46 | 23,01 |
| + testa v2 | 23,47 | 23,90 |
| + testa v3 | 24,50 | 24,99 |

Sul Pi la stima è +4-9% della segmentazione, NON VERIFICATA: nessuna testa è candidata, quindi non l'ho chiesta.

## Immagini (fuori da git, `immagini/` è in `.gitignore`)
Ogni immagine ha 4 riquadri: cordolo vero (stereo, giallino = ignorato) / maestro / Asmile in uso / testa v3 seme 1 soglia 0,6.
- Parchetto (esame): `immagini/g2_parco_t477.jpg`, `g2_parco_t500.jpg`, `g2_parco_t566.jpg`, `g2_parco_t639.jpg`
- Altri cordoli del giro di stamattina (questi sono in allenamento): `immagini/g2_20261221_100308_t313.jpg`, `g2_20261221_100308_t839.jpg`

Si vede che il maestro prende tutta la fascia (t500, t566). Asmile e la testa prendono una striscia più bassa e più stretta, e
la testa a volte aggiunge un pezzo lontano.

## Trovato strada facendo
- **Abbinamento delle camere** (da sistemare in `stop_maestro` e `seg_teacher_student`, lo fa il coordinatore). Il 21/12 10:03
  la camera right ha 12 fotogrammi persi a k=6287: abbinare per numero di riga sbaglia di 0,8 s. I miei script usano i tempi veri
  (`cordoli_estrai.tempi`).
- **Comparti 6-7 (solo informativo)**: le regole leggono già cordolo e marciapiede come bordo. Per evitarli in marcia, il cordolo
  deve diventare un punto ostacolo del margine: lista all'agente delle regole.

## Comandi (CPU, nice 10; un lavoro pesante alla volta)
```
P=~/.asmile_depth_venv/bin/python; D=training/segmentation/testa_cordoli
$P $D/cordoli_estrai.py <sessione> [--hz 2]   # coppie coi tempi veri, cache 288x512 + stereo + maestro se c'e'
$P $D/cordoli_testa.py set                    # etichette fascia intera + indice.jsonl con la provenienza
$P $D/giro2.py [--salta-mappe] [--solo-v3]    # teste v2/v3, soglia sul controllo, esame
$P $D/tetto.py                                # quanto puo' imparare una testa sulla rete congelata
$P $D/cordoli_immagini.py <onnx> 0.6 7500 8490 session_20261221_100308:4695
```
File locali (mai su git): `~/.asmile_seg_models/pi/bordo_snello/set_cordoli/` (cache/, lab/, indice.jsonl, mappe_*.npy ~7 GB:
si possono cancellare e rifare). Teste e misure: `~/.asmile_seg_models/pi/bordo_snello/testa_cordoli/` (giro2.json, tetto.json).
