# Un modello nostro sul Pi 5 che vede il corridoio e comanda il freno (30/11/2026)
Ricercatore: asmile-ricercatore. Stato: PROPOSTA. Nessuna prova su #001, nessun codice toccato.
Le cifre "STIMA" sono calcolate da misure altrui (scalate per pixel e per numero di core): vanno misurate sul Pi (vedi fondo).

## 1. Chi ha fatto qualcosa di simile (e cosa dicono i numeri)
Onesta' prima di tutto: NON ho trovato nessun progetto pubblico che faccia come noi (modello proprio sul Pi 5, segmentazione, comando di un attuatore in anello chiuso con latenza misurata). Ho trovato pezzi. Chi dice il contrario, mostra la fonte.

| # | Progetto | Cosa insegna | Numeri |
|---|---|---|---|
| 1 | [Arm, DDRNet-23-slim INT8 su Pi 5 (ExecuTorch+XNNPACK)](https://developer.arm.com/ai/models/hugging-face/Arm/ddrnet23-slim-int8-xnnpack-executorch-raspberrypi5/ddrnet23-slim-int8-pte) | Unica seg. semantica con ricetta e misura ufficiale su Pi 5 | 960x720: 222 ms p50 su 4 core (baseline 743 ms), mIoU 74,5 CamVid, 5,6 MB |
| 2 | [Arm, PIDNet-S INT8 su Pi 5](https://developer.arm.com/ai/models/hugging-face/Arm/pidnet-s-int8-xnnpack-executorch-raspberrypi5/pidnet-s-int8-pte) | Stessa cosa per PIDNet | 2048x1024: 956 ms p50 su 4 core (baseline 3324 ms), mIoU 78,6 (-0,16 dopo INT8), 7,6 M param, MIT |
| 3 | [LiteRT PIDNet-S (HF)](https://huggingface.co/litert-community/PIDNet-S-Cityscapes-LiteRT) | Controprova indipendente, float | Pi 5, XNNPACK 4 thread: 482 ms mediana a 1024x1024 (a 512x288 ~68 ms scalato: coerente col #2) |
| 4 | [SailSwarm LRASPP student (HF)](https://huggingface.co/NexusDwin/sailswarm-lraspp-student) | E' il nostro schema: maestro grande -> etichette automatiche -> studente piccolo, lavoro asincrono a bassa frequenza | 10.731 frame etichettati dal maestro; studente MobileNetV3 LRASPP 3,2 M; Pi 4, ONNX Runtime INT8, 2 thread: 512x384 = 217 ms (3 Hz con worker asincrono); IoU ostacolo 0,947; INT8 uguale a FP32 sul 99,1-99,3% dei pixel. Licenza dati LaRS non commerciale |
| 5 | [IISc, YOLOv8n su Pi 5 + Hailo-8](https://rajneeshbabu.github.io/Edge-AI-Based-Hailo-Accelerated-Real-Time-2D-Semantic-Mapping-with-RPi5-for-Assistive-Navigation/) | Ricetta quantizzazione: FP32 -> PTQ -> QAT -> potatura 20% | 24,7 FPS su Hailo; mAP50 0,609 (solo PTQ) -> 0,679 (con QAT+potatura): la quantizzazione puo' costare molto |
| 6 | [Ultralytics + Arm, YOLO26n su Pi 5](https://learn.arm.com/learning-paths/embedded-and-microcontrollers/yolo26-arm-runtime/compare-performance/) | Detection (non seg.), 640, 4 thread | NCNN 67 ms; runtime Arm 36,6 ms; ONNX 126 ms. Solo inferenza, senza pre/post |
| 7 | [Arm, YOLOv8s-seg INT8 su Pi 5](https://developer.arm.com/ai/models/hugging-face/Arm/yolov8s-seg-int8-xnnpack-executorch/yolov8s-seg-int8-v2-pte) | Le YOLO-seg su CPU con ExecuTorch NON sono veloci | 640x640: 774 ms p50 (baseline 1391), mask mAP 35,2, licenza AGPL-3.0 |
| 8 | [TwinLiteNetPlus](https://github.com/chequanghuy/TwinLiteNetPlus) (MIT) | Rete minuscola ma solo 2 teste (area guidabile + corsie), BDD100K | 0,03-1,94 M param, 0,57-17,6 GFLOPs. Nessuna latenza Pi pubblicata; una scheda LiteRT cita ~44 ms su Pixel 8a a 640x360 ([modello](https://github.com/tlee75/LiteRT-Models)) |
| 9 | [AAAI 2026, DonkeyCar/NeuroWheel + BEV](https://ojs.aaai.org/index.php/AAAI/article/view/41484/45445) | Seg. YOLO addestrata su soli ~250 immagini simulate, politica su vista dall'alto; Pi/Hailo solo "lavoro futuro" | nessuna latenza (da snippet, articolo non letto per intero) |
| 10 | [dev.to: YOLO26n-sem PyTorch vs ONNX](https://dev.to/kiarina/comparing-yolo26-semantic-segmentation-with-pytorch-and-onnx-20mb) | TRUCCO: il post-processing in PyTorch costa 236 ms, in ONNX (argmax dentro il grafo) 0,7 ms; inferenza 26-29 ms | Mac M1 Max, 640, non Pi. Pixel uguali tra i due 99,3% |

Duckietown/F1TENTH/carrozzine: trovati solo articoli con detection (carrozzina su Pi: detector a box + visual servoing, [MDPI 2026](https://www.mdpi.com/2227-7390/14/10/1698)) o Jetson; nessun numero Pi 5 per seg.

## 2. Confronto per noi
Stime Pi 5 CPU INT8, ROI 512x288 (147 k pixel) e 320x320 (102 k). Calcolo: ms misurati da Arm x (pixel nostri / pixel di Arm); 2 core = 4 core x ~1,8. STIMA +-30%.

| Modello | Cose piatte (linee/stop/cordoli) | Ostacoli (persona, auto, cancello, vetro) | 512x288 4 core / 2 core | 320x320 4 core / 2 core | Licenza codice | Rischio licenza pesi |
|---|---|---|---|---|---|---|
| **DDRNet-23-slim** | si': seg. semantica, output 1/8 (linee sottili: servono loss pesata e voto nel tempo) | si', per classe e maschera (non separa due persone attaccate: per frenare non serve) | ~47 / ~85 ms | ~33 / ~59 ms | MIT ([API GitHub](https://api.github.com/repos/ydhongHIT/DDRNet/license)); repo fermo dal 06/2023 | pesi Cityscapes/CamVid: non usarli; partire da ImageNet |
| **PIDNet-S** | meglio sui bordi (ramo "boundary" nel disegno), da provare | come sopra | ~67 / ~121 ms (1,4x piu' lento per pixel) | ~47 / ~84 ms | MIT, repo vivo (12/2025) | idem |
| **TwinLiteNetPlus** (Medium 0,48 M; Large 1,94 M) | si' su strada/corsie, ma da rifare con le nostre classi | poco collaudata su ostacoli vari | NON MISURATO (4,6 GFLOPs Medium: stesso ordine di DDRNet, NON VERIFICATO) | idem | MIT | pesi BDD100K: licenza da verificare |
| **YOLOE-26-N / YOLO11n-seg** | male: sono rilevatori a istanze (box + maschera), strada/cordolo/linea di stop non sono "oggetti" | bene, anche cose con nome | ~28 / ~50 ms (da 67 ms a 640 detection, scalato, +25% testa maschere) | ~20 / ~36 ms | **AGPL-3.0** ([API GitHub](https://api.github.com/repos/ultralytics/ultralytics/license)) | serve licenza Enterprise a pagamento per venderlo chiuso |

Nota importante sul tempo: le stime NCNN/ONNX delle YOLO sono belle, ma quelle YOLO-seg con ExecuTorch (#7) sono lente; il numero vero dipende dal runtime. Per tutte vale: includere sempre post-processing nella misura (trucco #10).

## 3. LA SCELTA: DDRNet-23-slim, un solo modello, ROI 512x288, uscita = classi per pixel
Perche':
1. Un solo modello che fa strada, bordi, linea di stop E ostacoli come classi per pixel: e' esattamente lo schema Affan Khan (mappa di priorita') senza un secondo modello. La distanza viene dalla stereo sui pixel della classe-ostacolo.
2. L'istanza (separare due persone) non serve a frenare: basta "ostacolo nel corridoio a X m".
3. Licenza MIT, nessun obbligo di aprire il prodotto (a differenza di AGPL/Ultralytics).
4. Unico con ricetta INT8 + misura ufficiale su Pi 5 (222 ms a 960x720) e con entry nel model zoo Hailo (via d'uscita se la CPU non basta: stesso modello, niente riscrittura).
5. E' il piu' veloce per pixel fra i semantici provati (321 ns/pixel contro 456 di PIDNet-S, dai numeri Arm).
Sfidante: PIDNet-S, stessa ricetta, un giorno di prova in piu': vince solo se IoU su "linea di stop/cordolo" e' >= +3 punti a parita' di dati e p95 resta nel budget. YOLOE-26-N resta solo come riferimento di confronto (AGPL), non nel prodotto.

Attenzione a due cose che cambiano il progetto:
- **I 100 ms**: con seg a 2 Hz il risultato ha fino a 500 ms di eta' per definizione. Quello che deve stare sotto 100 ms e' il percorso stereo -> lettura della maschera piu' recente -> comando. La seg non e' nel percorso critico: gira in parallelo (processo a parte, 2 core fissati) e aggiorna la mappa; la maschera si sposta col moto proprio (encoder ruota+giro) tra un aggiornamento e l'altro. Regola: maschera piu' vecchia di ~600 ms = non credere, solo cautela.
- **Vista dall'alto (IPM)**: darla in pasto alla rete stira le cose lontane (a 20 m il corridoio e' pochi pixel e l'IPM li moltiplica interpolando). Consiglio: la rete vede il ritaglio PROSPETTICO del corridoio alla risoluzione nativa (stessa vista in cui allena il maestro), e la vista dall'alto si fa DOPO, proiettando la maschera a terra con calib #001 (pitch 7,4, altezza 828 mm). Provare l'IPM come variante nell'ablazione, non come default.

## 4. Ricetta di allenamento per noi
**Dati**
- Frame campionati a 2 Hz dai giri di #001 (e dal logger SOLO se si dichiara: hardware diverso; il modello per #001 si valida su #001), ritaglio del corridoio come a bordo (stessa geometria, stessa curva da sterzo+giro).
- Etichette: maschere del maestro (SAM 3 per le "cose", Mask2Former per lo sfondo) -> mappa classi, pixel incerti/in conflitto = ignore (255). Meglio ancora con probabilita' del maestro (distillazione soft, KL a T=2) dove le abbiamo; se solo maschere dure, va bene lo stesso (SailSwarm: 99,5% di accordo col maestro con sole maschere).
- Quantita': partire da 6-10 mila ritagli (SailSwarm 10,7 k; l'esempio AAAI mostra che anche 250 bastano in un mondo semplice, il nostro no). Minimo 300 ritagli per classe rara (linea di stop, cancello/catena, vetro, buca/gradino) con campionamento bilanciato.
- Divisione: per SESSIONE/giro, mai per frame (frame vicini quasi uguali). 15% sessioni intere come prova, mai viste.
- Le camere OV9281 sono in bianco e nero: allenare su grigio replicato sui 3 canali, con le stesse luminanze che escono dalla camera (luma Y).

**Classi minime (12, da riunire dalle 42 "cose" + 18 "sfondo" di classi.json)**
0 strada guidabile (strada+strisce pedonali+linee) - 1 marciapiede/cordolo/bordo basso - 2 linea di stop (e frecce di stop) - 3 persona/bambino/animale - 4 bici/moto/sedia a rotelle/passeggino - 5 auto/furgone/camion/bus - 6 palo/cartello/cestino/panchina/cono/colonnina - 7 cancello/catena/sbarra/recinzione/ringhiera - 8 vetro/vetrina/porta - 9 muro/edificio - 10 prato/alberi - 11 buca/tombino/gradino. Cielo/altro = ignore. Le classi fini restano nel maestro; a bordo servono solo per decidere "ostacolo / strada / linea di stop / bordo".

**Training**
- Risoluzione 512x288 (provare anche 384x224, e 320x320 solo se il corridoio e' stretto).
- Backbone DDRNet-23-slim da ImageNet (non da Cityscapes); testa a 12 classi + testa ausiliaria del codice originale.
- Perdita: cross-entropy con OHEM + Dice, pesi alti su "linea di stop", "cordolo", "buca" (sottili; l'uscita e' a 1/8: sovracampionare il logit prima della perdita).
- 80-100 epoche, batch 16, SGD o AdamW con LR poly (partire da 0,01 SGD come l'autore), early stop sulla prova per sessione. Cifre di partenza, da affinare: non le ho trovate in nessuna fonte per dataset piccoli (NON VERIFICATO).
- Augment: ridimensiona 0,75-1,5 e ritaglia, specchio orizzontale (poi spostamento laterale/rotazione piccola del ritaglio per simulare la curva), luminosita'/gamma/contrasto forti (sera, controluce), rumore e sfocatura da movimento, cutout. NIENTE mosaic (rompe la geometria del corridoio).
- Metrica d'uscita: IoU per classe sulle sessioni non viste, e soprattutto richiamo >=90% su "ostacolo nel corridoio 5-20 m" e "linea di stop"; soglie fissate PRIMA e committate (come per il set D del 10/11).

**Export e quantizzazione**
1. PyTorch -> ONNX (opset 17, forma fissa 1x3x288x512), con argmax e ritaglio dentro il grafo (trucco #10: niente post-processing in Python).
2. INT8 statico per canale (QDQ) con 300-500 ritagli veri di calibrazione presi da giri diversi; controllo: accordo con FP32 >= 99% dei pixel e perdita < 2 punti IoU sulle classi sottili (SailSwarm 99,1-99,3%). Se piu' di 2 punti: QAT (IISc: PTQ solo = -7 punti rispetto a QAT+potatura).
3. Tre runtime a confronto sullo stesso ONNX, vince il piu' veloce a parita' di precisione: ONNX Runtime INT8 CPU (2 thread), ExecuTorch XNNPACK INT8 (la ricetta di Arm), NCNN FP16 (pnnx).
4. Hailo (HEF) solo se tutto sopra fallisce: ordine all'ultimo, non prima.

## 5. Latenza attesa (STIMA) su 2 core, DDRNet-23-slim INT8
- 512x288: ~85 ms (range 60-110), 4 core ~47 ms.
- 384x224: ~50 ms, 320x320: ~59 ms.
- Con post-processing dentro il grafo e lettura maschera: +2-5 ms. Con ventola e meno throttling potrebbe scendere (oggi #001 a 83-86 C: i numeri caldi sono peggiori dei freddi).
- A 2 Hz il carico e' ~17% di 2 core. Il vincolo vero non e' la media, e' il p95 e il calore.
Regola di passaggio proposta: p95 <= 90 ms a 512x288 e <= 75 C; altrimenti 384x224; altrimenti Hailo.

## 6. Come misurarla (senza allenare niente)
La latenza non dipende dai pesi: si misura un modello a pesi casuali.
1. Mac: esportare DDRNet-23-slim, PIDNet-S, (e TwinLiteNetPlus-Medium) a pesi casuali in ONNX 1x3x288x512 (e 224x384, 320x320), INT8 statico con 50 immagini qualsiasi.
2. Pi 5 di #001 FERMO, nessuna guida, ma NON spegnerlo ne' toccare servizi: copiare il file in cartella a parte, lanciare con `taskset -c 2,3` e `intra_op_num_threads=2` (ORT) per simulare i 2 core liberi.
3. 20 inferenze di riscaldamento, poi 3 minuti a regime a 2 Hz E a piena velocita'; registrare ms p50/p95/p99 INCLUSO pre/post-processing, temperatura (vcgencmd measure_temp) e throttling (vcgencmd get_throttled), e se i FPS di avoid_collision calano.
4. Ripetere dopo la ventola. Aggiungere l'ExecuTorch (ricetta Arm) e NCNN sullo stesso modello.
5. Costo: mezza giornata, zero rischio per la bici (e' una lettura/misura; si chiede a Daniele solo prima di COPIARE file sul Pi).

## 7. Legale: da decidere prima del prodotto
- Ultralytics (YOLOE-26, YOLO11, YOLO26) = AGPL-3.0 (verificato via GitHub). Venduto dentro un dispositivo = obbligo di rilasciare il sorgente o comprare la licenza Enterprise (prezzo non pubblico).
- DDRNet, PIDNet, TwinLiteNet(Plus), PaddleSeg = MIT/Apache: codice libero. I pesi gia' addestrati su Cityscapes/BDD/CamVid hanno la licenza dei dataset (non commerciale, da verificare): partire da ImageNet e addestrare sulle NOSTRE etichette.
- **Punto aperto**: lo sfondo dell'etichettatore e' Mask2Former con pesi Mapillary Vistas. Vistas e' gratis per ricerca, licenza commerciale a parte (Mapillary 2017, [TechCrunch](https://techcrunch.com/2017/05/03/mapillary-open-sources-25k-street-level-images-to-train-automotive-ai-systems)): etichette generate da quei pesi sono zona grigia per un prodotto venduto. Strade: (a) licenza commerciale Mapillary (bozza email, parte col tap di Daniele), (b) rifare lo sfondo con SAM 3 a frasi (strada, marciapiede, cordolo, muro), (c) correzione a mano di un sottoinsieme. Non verificato: testo della licenza dei pesi.
- SAM 3: licenza "other", testo dietro login Hugging Face, NON LETTO: controllare le condizioni su uso di output/distillazione prima di vendere.

## 8. Cosa NON ho verificato
Latenze Pi 5 per PIDNet/DDRNet a 512x288/320 (stimate); TwinLiteNetPlus su Pi; numeri epoche/LR per piccoli dataset; licenze reali di Cityscapes/BDD/SAM 3/Mapillary (testi non letti); articolo AAAI per intero; mIoU DDRNet-23-slim su Cityscapes.
