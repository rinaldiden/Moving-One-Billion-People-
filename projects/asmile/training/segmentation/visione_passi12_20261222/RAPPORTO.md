# Passi 1 e 2 del piano della Fonderia (visione, 22/12/2026)

Piano: `fonderia/visione_20261222/aiengineer.md` §5-6 (criteri scritti lì PRIMA). Comparto 1 (segmentazione). Solo misure:
nessun allenamento, niente Pi, niente logger. Un lavoro pesante alla volta sul Mac (stereo, poi metro, poi SAM 3 su MPS col
lucchetto del maestro). Video, etichette e dettagli restano in `~/.asmile_seg_models/pi/bordo_snello/visione_passi12/`.
Il criterio di accettazione delle reti NON cambia qui: lo decide Daniele. Qui ci sono solo i numeri.

## In breve
1. **Passo 1a, etichetta del cordolo: con una stereo più fine cambia molto.** Somiglianza fra l'etichetta di oggi (stereo di
   bordo 72x128) e la stessa ricetta con una stereo fine (FoundationStereo, 0,833 della piena risoluzione): **0,71** su 117
   fotogrammi d'esame (parchetto 0,79; 16/12 0,43; 19/12 notte 0,67). È sotto 0,80: secondo la regola del piano,
   **il criterio "cordolo ≥ 0,75" è irraggiungibile per definizione**: due etichette fatte con la stessa ricetta non arrivano a 0,75 fra loro.
   Basta spostare la fascia di 2 px per scendere a 0,79.
2. **Passo 1b, metro nuovo sui modelli già salvati: il verdetto della notte resta.** Nessuna rete della notte guadagna recall per
   tratto (serviva +0,10): la migliore fa +0,007…+0,028, dentro il rumore. ri21b s1, P1 e P2 sono peggiori oltre il rumore
   (−0,03) sull'esame allargato (59 tratti). L'errore laterale mediano è 1-3 cm per tutti, ma solo sulle celle prese: non
   distingue le reti.
3. **Il metro di oggi favorisce Asmile in uso per costruzione.** `cordoli_geo` prende i candidati anche dalla classe cordolo
   di Asmile in uso. Con la stessa ricetta senza Asmile in uso, la recall per tratto di in uso scende da 0,36 a 0,18 (fuori dal
   parchetto 0,12-0,13), e l'errore laterale al 90° percentile sale a ~78 cm fuori dal parchetto.
4. **Passo 2, SAM 3 ridotto contro pieno: i pixel non sono la causa.** Così come gira il maestro, SAM 3 sull'immagine 512x288
   perde il **3,9%** delle linee di stop oltre 8 m che prende a piena risoluzione (5 su 129), il 5% dei semafori e lo 0% dei
   cartelli. Alla risoluzione nativa di SAM 3 (1008) perde il **4,9%** delle linee oltre 8 m e il 2,8% dei semafori. La regola
   (perdita ≥ 30%) non scatta: **P3 non si propone** per stop, cartello e semaforo.
   Unico segnale: i corpi di semaforo molto piccoli (sotto 15 px a 512) si perdono di più, 14-43% a seconda della soglia, ma sono
   solo 6-16 oggetti.
5. **Scoperta: il maestro non gira SAM 3 a piena risoluzione.** Senza `imgsz`, ultralytics lo fa girare a 644 di lato lungo
   (avviso nel log del maestro: "imgsz=[640] … updating to [644]"). Quindi il maestro vede appena 1,26 volte i pixel di Asmile.
6. **I tre "non so" del piano**:
   - segmentazione sul Pi: **186 ms p50, 264 ms p99**. Sono 10 882 misure dai registri già scaricati (19-21/12). La segmentazione
     gira in un thread a parte, fuori dal ciclo camera→freno (82/128 ms); le classi arrivano con 330/600 ms di età. Dei due
     numeri nel repo, quello giusto è "195", non "150".
   - giro 11/12 e testa stop: è fuori per TRATTO, non per giro. Le due pieghe si allenano ognuna sugli altri tratti dello stesso giro.
   - 0,314 → 0,332: stesso modello, etichetta cambiata. Il set è stato rifatto alle 21:00 con lo stop solo dagli eventi confermati.
     La "linea di stop" del parchetto è scesa sotto i 2 000 px, è uscita dalla media, e la media è salita.

## Passo 1a — quanto cambia l'etichetta del cordolo con una stereo fine (`passo1_etichetta.py`)
- **Fotogrammi**: 40 a caso per gruppo d'esame con cordolo (parchetto 21/12 430-660 s, 16/12 17:00, 19/12 notte). Sono 120, e
  117 si possono abbinare.
- **Coppia**: dai video grezzi di #001, con i tempi veri. Rettificata con la calib di #001 e ritagliata come l'Ingresso
  (1152x648). Controllo: la sua riduzione coincide con la cache, correlazione ≥ 0,998.
- **Stereo fine = FoundationStereo small** (ONNX 576x960, già sul Mac): una passata su tutto il ritaglio a 960x540, 30 s per
  fotogramma su CPU, 22 GB di picco. Ridotta alla griglia 512 con la media dei soli pixel validi.
  - Sulla strada davanti si accorda con la stereo di bordo: mediana 0,59 px a 512.
  - Prima scelta scartata: SGBM a 1152x648 copre solo il 6-50% della strada liscia delle OV9281 (mediana 17-25%). Avrebbe misurato i buchi di SGBM.
- **Etichetta** = stessa `cordoli_geo.etichetta`, con la disparità nuova. Il maestro viene riportato alla camera di Asmile con la
  disparità nuova. Esclusi i pixel il cui corrispondente esce dall'altra immagine.
- Su 11 fotogrammi il piano sotto la bici non si trova con la stereo fine: esclusi.

| gruppo | IoU(72x128, fine) | IoU dove nessuna delle due dice "ignora" | mediana per fotogramma |
|---|---|---|---|
| parchetto | **0,785** | 0,953 | 0,70 |
| 16/12 17:00 | **0,429** | 0,678 | 0,25 |
| 19/12 notte | **0,673** | 0,888 | 0,12 |
| tutti (117) | **0,714** | 0,910 | 0,49 |

- Solo il maestro riportato con la disparità vecchia invece che con la nuova: 0,95 di somiglianza con la versione fine. Quasi
  tutta la differenza viene dalla geometria, non dal maestro.
- **Sensibilità**: la fascia fine spostata di 1 px dà 0,88 di IoU con sé stessa, di 2 px dà 0,79.
- **Verdetto (regola del piano, scritta prima)**: IoU = 0,71 < 0,80, quindi il criterio cordolo **0,75 è irraggiungibile per definizione**.
  Lo è anche sul solo parchetto (0,785).
  Proposta del piano, da confermare da Daniele: errore laterale mediano ≤ 20 cm nei primi 6 m, recall per tratto ≥ in uso + 0,10
  con IC95 sopra zero, cordoli inventati ≤ in uso. Ma vedi il passo 1b: la parte "errore mediano" non distingue le reti.

## Passo 1b — modelli già salvati, metro nuovo, esame allargato (`passo1_metro.py`)
**Metro, fissato prima** (decisione del 22/12 nel registro):
- vista dall'alto sul piano della cache, con celle lato sx/dx × fasce di 0,5 m fra 1,5 e 6 m;
- bordo della cella = 5° percentile di |x|;
- errore laterale = |rete − etichetta| sulle celle dove ci sono tutte e due, a meno di 1 m; preso = errore ≤ 30 cm;
- tratti = fotogrammi con cordolo staccati da più di 3 s; IC95 della differenza col bootstrap sui tratti (2000 volte);
- inventati = fotogrammi con una cella della rete dove l'etichetta dice "sicuro non cordolo".

Esame allargato: 821 fotogrammi con etichetta, **59 tratti** (parchetto 8, 16/12 29, 19/12 22) contro i 5 del criterio della notte.

**Riferimento = etichetta di oggi** (quella su cui la notte è stata giudicata). Recall per tratto, differenza con in uso [IC95], inventati:

| modello | tutti (59 tratti) | parchetto | 16/12 | 19/12 notte | errore mediano / p90 (cm) | inventati |
|---|---|---|---|---|---|---|
| in uso | 0,356 | 0,541 | 0,310 | 0,349 | 1,4 / 20 | 162 |
| ri21 s0 | 0,353 (−0,003 [−0,021; 0,014]) | 0,527 | 0,315 | 0,338 | 2,1 / 20 | 227 |
| ri21 s1 | 0,350 (−0,006 [−0,024; 0,012]) | 0,501 | 0,311 | 0,347 | 1,9 / 20 | 239 |
| ri21b s0 | 0,341 (−0,015 [−0,035; 0,002]) | 0,483 | 0,319 | 0,319 | 2,1 / 21 | 192 |
| ri21b s1 | 0,324 (**−0,032 [−0,052; −0,013]**) | 0,453 | 0,294 | 0,317 | 2,5 / 21 | 156 |
| P1 | 0,328 (**−0,029 [−0,049; −0,012]**) | 0,475 | 0,284 | 0,331 | 1,7 / 22 | 165 |
| P2 | 0,329 (**−0,027 [−0,044; −0,011]**) | 0,467 | 0,295 | 0,324 | 1,7 / 21 | 155 |

**Riferimento senza Asmile in uso fra i candidati.** Stessa ricetta, ma senza la classe cordolo e il confine strada|salito
della rete in uso. È stato aggiunto prima dei numeri veri, dopo che una prova su 40 fotogrammi dava a in uso un errore di 0,7 cm.

| modello | recall per tratto, tutti (76 tratti) | parchetto | 16/12 | 19/12 | errore mediano / p90 (cm) | inventati |
|---|---|---|---|---|---|---|
| in uso | 0,182 | 0,586 | 0,115 | 0,127 | 2,7 / 38 | 365 |
| ri21 s0 | 0,191 (+0,009 [−0,012; 0,032]) | 0,572 | 0,120 | 0,146 | 2,7 / 38 | 366 |
| ri21 s1 | 0,185 (+0,003) | 0,557 | 0,116 | 0,141 | 2,6 / 38 | 375 |
| ri21b s0 | 0,178 (−0,005) | 0,538 | 0,124 | 0,122 | 2,9 / 44 | 343 |
| ri21b s1 | 0,162 (−0,020 [−0,039; −0,006]) | 0,499 | 0,108 | 0,114 | 3,3 / 43 | 307 |
| P1 | 0,165 (−0,018 [−0,037; 0,000]) | 0,528 | 0,099 | 0,120 | 2,9 / 41 | 337 |
| P2 | 0,167 (−0,016 [−0,035; 0,004]) | 0,522 | 0,100 | 0,125 | 2,8 / 41 | 341 |

Fuori dal parchetto, con questo riferimento, l'errore laterale mediano è 6-19 cm e il 90° percentile ~78-87 cm, per tutte le reti.

**Riferimento = etichetta con la stereo fine** (106 fotogrammi del passo 1a, tratti radi):
- in uso 0,545, ri21 s0 0,533, ri21 s1 0,551 (+0,007 [−0,021; 0,034]);
- ri21b s0 0,517, ri21b s1 0,497 (−0,048 [−0,082; −0,018]), P1 e P2 0,527 (−0,018);
- errore mediano 1,6-2,8 cm, p90 19-25 cm.

**Verdetto passo 1b**:
- Con tutti e tre i riferimenti nessuna rete della notte arriva a +0,10. La migliore (ri21 s1 / s0) resta dentro il rumore.
- ri21b s1, P1 e P2 sono peggiori oltre il rumore sull'esame allargato, e ri21 inventa più cordoli (227-239 contro 162).
- Il verdetto della notte (nessuna candidata) **non dipendeva dal metro piccolo**: resta.
- L'errore mediano ≤ 20 cm lo passano tutti, anche in uso: sulle celle prese il bordo coincide. Conta la recall, e la parte "errore"
  del criterio proposto va letta sul p90 o sulle celle perse, non sulla mediana. Questo lo decide Daniele.

## Passo 2 — SAM 3 sull'immagine ridotta contro piena (`passo2_sam3.py`)
**Prova**: stesso fotogramma due volte. PIENA = ritaglio rettificato 1152x648. RIDOTTA = lo stesso portato a 512x288, cioè quello
che vede Asmile, e poi riportato a 1152x648. Frasi: "stop line", "white stop line painted across the road", "stop sign",
"traffic light"; oggetti con confidenza ≥ 0,45 come il maestro.

**Fotogrammi**:
- A) giro 11/12, 183 fotogrammi con linea o cartello (etichetta SAM 3 + correzioni a mano);
- B) set stop del maestro, 120 positivi #001 con video (11 eventi);
- C) 40 fotogrammi con semaforo e 40 con cartello stop, dove il maestro li aveva visti (sessioni dal 02/12, calib valida).

Linea presa = le maschere coprono ≥ 20% della linea dell'etichetta. Distanza dalla riga, col piano piatto (approssimata).

**Corsa 1, come gira il maestro (ultralytics 640 → 644 di lato lungo)**, confidenza 0,45:

| | fotogrammi | presi piena | presi ridotta | perdita |
|---|---|---|---|---|
| linee < 5 m | 68 | 64 | 62 | 4,7% |
| linee 5-8 m | 72 | 69 | 70 | 0% |
| linee 8-12 m | 86 | 84 | 83 | 1,2% |
| linee > 12 m | 46 | 45 | 41 | 8,9% |
| **linee oltre 8 m** | 132 | 129 | 124 | **3,9%** |
| cartello stop (11/12) | 48 | 48 | 45 | 6,2% |
| corpi di semaforo | 38 oggetti | — | 36 | 5,3% (7 sotto 15 px: 14%) |
| cartelli stop (C) | 24 oggetti | — | 24 | 0% |

Spessore mediano della linea a 512 px: 5 px fra 8 e 12 m, 3-6 px oltre 12 m. Anche così SAM 3 la trova sull'immagine ridotta.

**Corsa 2, SAM 3 alla risoluzione nativa (imgsz 1008)**, confidenza 0,45 (tra parentesi 0,30):

| | fotogrammi | presi piena | presi ridotta | perdita |
|---|---|---|---|---|
| linee < 5 m | 68 | 59 | 58 | 3,4% (0%) |
| linee 5-8 m | 72 | 68 | 69 | 0% (0%) |
| linee 8-12 m | 86 | 81 | 82 | 2,5% (0%) |
| linee > 12 m | 46 | 41 | 38 | 9,8% (6,7%) |
| **linee oltre 8 m** | 132 | 122 | 120 | **4,9% (2,3%)** |
| cartello stop (11/12) | 48 | 44 | 42 | 6,8% (6,5%) |
| corpi di semaforo | 36 oggetti (48) | — | 35 (41) | **2,8% (14,6%)**; sotto 15 px: 1 su 6 (6 su 14) |
| cartelli stop (C) | 27 oggetti (30) | — | 25 (26) | 7,4% (13,3%) |

A 1008 la piena prende **meno** linee che a 644 (122 contro 129 oltre 8 m): far girare il maestro a 1008 non porta più linee di stop.

**Verdetto passo 2 (regola del piano, scritta prima)**:
- La ridotta perde il 3,9% (644) o il 4,9% (1008) delle linee di stop oltre 8 m, e il 2,8-5,3% dei corpi di semaforo, contro una
  soglia del 30%. **La causa dello stop perso non sono i pixel: sono la rete e i dati. P3 (in ogni forma) non si propone per lo
  stop né per il semaforo.**
- Da tenere d'occhio solo i semafori lontanissimi (corpo sotto 15 px a 512). Sono pochi esempi e il verde comunque si prende dalla
  ripartenza (D069).

Attenzione al giro circolare: le etichette di A e B vengono in parte da SAM 3 a piena risoluzione (644), quindi la "piena" parte
avvantaggiata. È un motivo in più per leggere bassa la perdita della ridotta, non alta.

## I "non so" del piano
1. **ms della segmentazione sul Pi**. Dai registri di bordo già scaricati (`asmile-loggers/asmile-001/_asmile_bordo/asmile_*.jsonl`,
   campo `ms.seg`), 19-21/12, 10 882 campioni, modello s4m_s0 int8 nhwc_rs:

   | | p50 | p90 | p99 |
   |---|---|---|---|
   | segmentazione | **186** | 220 | **264** |
   | stereo | 79 | 96 | 124 |
   | ciclo camera→decisione | 82 | 100 | 128 |
   | età delle classi quando la guida le usa | 330 | 470 | 600 |

   Dal 16/12 al 21/12 ogni giro ha p50 164-195 e p99 202-275. Il "150 ms" di ROADMAP.md è vecchio. Un +16% di P3 vorrebbe dire
   circa +30 ms p50 e +42 ms p99 sul thread della segmentazione, e classi più vecchie (stima, non misurata: il Pi non si tocca).
2. **Giro 11/12 e testa stop** (`training/perception_pipeline/stop/riallena_testa.py`, `piega_riga`).
   - Il 6/10 si misura a pieghe: la testa p1 si allena sui tratti B, D, F e si misura su A, C, E, G; la p2 al contrario.
   - Le righe del set che cadono nei tratti del giro seguono il loro tratto.
   - Il dataset TRAIN (split_round3, del 03/12) non contiene l'11/12.
   - Quindi è **fuori per tratto, non per giro**: stessa strada, stesso giorno, stessa luce. Il 6/10 resta un po' ottimista.
3. **0,314 → 0,332**.
   - `prova_in_uso/valuta_rete.json` (18:32) e `ri21_s0/valuta_rete.json` (21:30) danno per in uso gli stessi IoU su tutte le
     classi, tranne la "linea di stop" (33).
   - Prima valeva 0,0198 su ≥ 2 000 px di etichetta. Dopo che il set è stato rifatto alle 21:00 (stop solo dagli eventi confermati,
     D062/D064), nel parchetto ha meno di 2 000 px ed esce dalla media.
   - 18 classi → 17: la media sale di 0,017. Il modello è lo stesso.

## Cosa proporre a Daniele (decide lui)
1. Il criterio "cordolo ≥ 0,75 di somiglianza al maestro" va sostituito: due etichette della stessa ricetta non arrivano a 0,75
   fra loro. La proposta del piano (errore laterale + recall per tratto + inventati, sull'esame di 59 tratti) è misurabile e già
   scritta in `passo1_metro.py`. Conviene leggere l'errore sul p90 e usare il riferimento senza Asmile in uso.
2. **Nessuna delle 7 reti salvate si avvicina**: Asmile in uso resta. Non rifare le cinque prove della notte.
3. **P3 non si propone per stop, cartello e semaforo**: SAM 3 trova le linee oltre 8 m anche dall'immagine di Asmile. Il limite è
   la rete piccola e i pochi eventi veri (passi 3-4 del piano), non i pixel.
4. Da sapere sul maestro (comparto 1, solo Mac): SAM 3 gira a 644, non a 1008. Per le linee di stop non conta: a 1008 ne prende
   di meno (122 contro 129) e costa ~3 volte il tempo (4,2 s contro 1,4 s per due passate). Non lo cambierei; va scritto nella
   scheda del maestro perché nessuno lo creda "a piena risoluzione" (non fatto qui).

## Comandi
```
cd training/segmentation/visione_passi12_20261222
~/.asmile_depth_venv/bin/python passo1_etichetta.py --per-gruppo 40     # ~1 h CPU, 22 GB
~/.asmile_depth_venv/bin/python passo1_metro.py                         # ~5 min
~/.asmile_depth_venv/bin/python passo2_sam3.py [--imgsz 1008]           # SAM 3 su MPS, col lucchetto del maestro
```
Numeri: `passo1_etichetta.json`, `passo1_metro.json`, `passo2_sam3.json`, `passo2_sam3_imgsz1008.json` (qui).
