# Campo visto 180-210°: quanto costa al Pi (asmile-bordo-snello, 15/12)

Vincolo di Daniele: NON allungare i tempi di segmentazione e depth a bordo. Domanda: `DOMANDA.md`. Catena di oggi e
misure Pi: `../bordo_snello/catena_veloce_20261214.md`.

## Come ho misurato
- Mac M4 Pro, CPU, onnxruntime 1.31, 1 thread (`banco_carico_mac.py`, `banco_taglie_mac.py`; numeri in
  `banco_carico_mac.json`, `banco_taglie_mac.json`). Nello stesso giro rimisuro il riferimento che conosco anche sul Pi:
  seg in uso (s4m_s0 int8 nhwc_rs) Mac 22,1 ms vs Pi 93,9 ms -> **rapporto 4,25**; depth 2 thread Mac 7,95 vs Pi 69,3 -> 8,7.
- Taglie diverse: stessa rete (ddrnet23slim_r4, pesi casuali, int8 QDQ come `misura_ms_candidati.py`) a 512x288 e alle altre
  taglie; il Pi si stima come 93,9 ms x (ms taglia / ms 512x288) misurati sul Mac nello stesso giro.
- OpenCV (decodifica MJPEG, remap, movimento): rapporto Pi/Mac NON misurato, uso 5-8x (fra il 4,25 della rete e il 9-10 del
  Python). **Tutti i ms del Pi qui sotto sono STIME**, salvo quelli già misurati il 14/12.
- Pi #001 spento oggi (ssh: nessuna risposta): PCIe libera o no **NON VERIFICATO**.

## Misure Mac (p50, 1 thread)
| pezzo | Mac ms | Pi stimato |
|---|---|---|
| seg in uso 512x288 (riferimento) | 22,1 | 93,9 misurato |
| stessa rete casuale 512x288 / 384x224 / 320x200 / 256x160 | 34,3 / 20,2 / 14,9 / 11,7 | 94 / 55 / 41 / 32 |
| stessa rete 1024x288 (panorama 2 camere) / 1536x288 (3 camere) | 67,1 / 98,3 | 184 / 269 |
| batch 2 a 512x288 / a 256x160 (int8 QDQ) | 128,4 / 35,0 | 352 / 96: **il batch PEGGIORA** (3,7x e 3,0x invece di 2x): in serie, mai in batch |
| decodifica MJPEG 640x400 grigio (20 kB) | 0,17 | ~1-1,5 |
| decodifica MJPEG 1280x800 (50 kB) | 0,57 | ~3-5 |
| YUV420/raw: prendere Y e ridurre a 640x400 | 0,01 | <0,1 |
| rettifica (remap) 640x400 | 0,48 | ~2,5-4 |
| panorama 3 camere -> 1024x288 (remap) | 0,59 | ~3-5 |
| movimento 320x200 (differenza+soglia+componenti) | 0,22 | ~1-2 |
| MOG2 320x200 | 1,06 | ~5-8,5 |

## 1) Stessa coppia, obiettivi più larghi (stesse dimensioni d'ingresso)
Costo in ms: **zero**. Costo in pixel (focale sull'ingresso 512x288; oggi f ~499 px seg, f·B ~116 px·m depth):
| | oggi 59° | 120° rettilineo (x0,33) | 180° fisheye (x0,36 al centro) | 210° fisheye (x0,31) |
|---|---|---|---|---|
| persona 0,5x1,7 m a 15 m (px) | 17x57 | 5x19 | 6x20 | 5x18 |
| persona a 10 m (px) | 25x85 | 8x28 | 9x31 | 8x26 |
| linea di stop 0,5 m a terra a 10 m / 15 m (px in altezza) | 2,1 / 0,9 | 0,7 / 0,3 | 0,7 / 0,3 | 0,6 / 0,3 |
| disparità a 15 m (px) | 7,8 | 2,6 | 2,8 | 2,4 |
| errore di distanza per 1 px di disparità a 10 / 15 m | 0,9 / 1,9 m | 2,6 / 5,9 m | 2,4 / 5,4 m | 2,8 / 6,3 m |
In più: una rettifica stereo rettilinea non arriva a 180° (diverge verso ±90°): la depth resterebbe comunque solo nella parte
centrale. Perde ~3x di pixel e ~3x di precisione di distanza a 10-15 m: **viola "non perdere depth e risoluzione"**.
Recuperarli vorrebbe un ingresso ~3x più grande = ~3x i ms. Bocciata.

## 2) Due camere laterali mono in più (la coppia frontale non si tocca)
**Acquisizione.** CSI: il Pi 5 ha solo CAM0/CAM1, già occupate; un multiplexer CSI alternerebbe le camere e romperebbe la
sincronia della coppia: no. Restano le USB UVC (es. Arducam B0332 OV9281 1280x800 MJPG/YUY2, 70° — troppo stretta: per
coprire da ±29,5° a ±105° servono ~90-100° di HFOV con asse a ~±70°; Waveshare OV9281 USB 105-120°). Costo CPU:
MJPEG 640x400 ~1-1,5 ms a fotogramma decodificato; YUY2/raw ~0 ms di decodifica ma più banda USB (640x480 YUY2 30 fps = 18 MB/s
a camera: una camera per porta USB3). Le camere UVC mandano il loro fps fisso: si decodifica solo 1 fotogramma ogni N (grab senza
retrieve). Driver uvcvideo/interrupt USB: non misurato (stima 1-3% di un core).

**Elaborazione** (2 camere, Pi stimato, carico in % di UN core):
| variante | ms a fotogramma | 2 Hz | 5 Hz |
|---|---|---|---|
| a. stessa rete 512x288 | 94 | 38% | 94% |
| b. stessa rete 320x200 | 41 | 16% | 41% |
| c. stessa rete 256x160 | 32 | 13% | 32% |
| d. movimento 320x200 + distanza dal piano strada (y del piede, h 828 mm) | ~2 (+1,5 decod.) | <2% | ~3,5% |
| e. MOG2 320x200 + piano strada | ~7 (+1,5) | ~3,5% | ~8,5% |
| batch 2 con la frontale | peggio della serie (vedi sopra) | | |

**Cosa ruba alla catena frontale.** Oggi non c'è un core libero: core 0 camere + Python (regole 64 ms), core 1 seg sempre
occupata (età p50 270 ms), core 2-3 depth. E la memoria è condivisa: depth+seg insieme costano già +27% senza camere (14/12).
- a/b/c sul core 1 (dentro il thread della seg): la seg frontale rallenta, 2 Hz c = 128 ms/s -> età delle classi ~+15-25%.
- a/b/c sul core 0: già provato il 14/12 (seg su core 0): seg max 124 -> 151 ms e il core 0 è quello delle camere. No.
- d (ed e a 2 Hz): ~2-4% di un core, in processo separato (OpenCV rilascia il GIL ma le regole sono Python: non nello stesso
  processo). Effetto atteso sulla depth/seg frontale: entro il rumore (STIMA, da misurare sul Pi a carico pieno, p99).
- Distanza laterale solo da piano strada = UNA camera: va contro "DUE CAMERE SEMPRE" se serve per agire. Va bene solo per
  "tenere d'occhio" (bisogno del 06/12: segmenti ai lati che possono entrare, niente azione finché sono fuori); quando entrano
  nel corridoio li misura la coppia frontale. Precisione: con 100° a 320 px, f~134 px: ~0,8 m per px a 10 m, ~0,2 m a 5 m.
- La rete a 256x160 sulle laterali sarebbe una COPIA da allenare (lente e scena diverse, nessun dato oggi).

## 3) Spostare il lavoro fuori dal Pi
**Hailo-8L (Raspberry Pi AI HAT+, 13 TOPS, da $70; 26 TOPS Hailo-8 nella versione più cara).**
- La nostra seg è esportabile: operatori del grafo = Conv, BN, Relu, Add, AveragePool, GlobalAveragePool, Concat, Resize,
  ArgMax (questo sull'host). Esiste già l'export `..._round3_hailo_fp32_opset13.onnx` e il set di calibrazione
  `~/.asmile_seg_models/pi/calib_hailo/` (500 ritagli). Compilazione NON fatta: il Dataflow Compiler gira solo su Linux x86.
- DDRNet-23-slim è nel model zoo Hailo-8L: 24,2 FPS a 1024x2048 (72,6 GOPS, mIoU 76,7 float / 76,3 su chip). A 512x288
  (14x meno pixel) ~3 ms di chip; sul Pi la comunità misura ~metà del zoo (PCIe Gen3 x1): **~6-10 ms (STIMA)**, CPU ~1-2 ms
  per trasferimento e argmax.
- Laterali 256x160 a 5 Hz sullo stesso chip: ~2-3 ms ciascuna, CPU quasi zero.
- **Libera il core 1** (94-170 ms di seg a fotogramma): la depth può passare a 3 thread core 1-3, misurato il 14/12 da sola
  53,7 contro 69,3 ms (-15 ms p50; in strada stimo -20..-35); l'età delle classi scende da p50 270 / max 1 070 ms a ~<100 ms.
  È l'unica opzione che GUADAGNA ms alla catena frontale.
- Depth: il modello `stereo_fine4_v3d` ha 7 GridSample (+ReduceL2, Softmax): GridSample NON è supportato dal compilatore Hailo
  (forum Hailo, staff). La depth resta sulla CPU salvo riscriverla.
- Rischi: int8 del chip da ripassare al cancello per classe (linea di stop sottile!); 5 V di #001 già al limite (0,3 V persi):
  consumo in più da misurare; PCIe libera NON VERIFICATO (Pi spento); serve una macchina Linux x86 per compilare. Daniele il 30/11:
  "proporre con costo, non comprare".
**OAK-D W (Luxonis: coppia OV9282 global shutter, 127° HFOV, baseline 7,5 cm, depth e rete sulla camera, USB3).**
- Come camere LATERALI: depth stereo fatta a bordo camera (~10 m al 10% dichiarati), il Pi riceve depth/rilevamenti: ~1-3 ms
  CPU a fotogramma (STIMA), zero inferenza sul Pi. Rispetta "due camere" anche ai lati. Costo e consumo (~2-5 W ciascuna) alti;
  nessuna sincronia hardware con la coppia frontale (timestamp software, ok a 2-5 Hz).
- Come coppia FRONTALE: no. Baseline 75 mm contro 196,6 e focale ~0,28x: errore di distanza a 15 m ~9x peggio.
- Non libera niente sulla catena frontale (che resta sul Pi).

## 4) Panorama unico (cucito) nella stessa rete
- Cucitura (remap di 3 camere): ~3-5 ms sul Pi (STIMA), poco.
- Stessa rete sul panorama a risoluzione piena: 1024x288 = 184 ms (+90), 1536x288 = 269 ms (+175): **viola il vincolo**.
- Panorama rimpicciolito a 512x288: 0 ms in più ma la parte frontale perde 2-3x di pixel (come la 1). La depth non può
  lavorare sul panorama (serve la coppia rettificata). Bocciata.

## Raccomandazione
1. Subito, senza hardware nuovo che pesi: **laterali USB mono a 2-5 Hz con solo movimento + piano strada (variante d)**,
   processo separato, nice, 1 fotogramma su N decodificato: ~2-4% di un core, catena frontale invariata (da verificare sul Pi
   a carico pieno, p99). Solo per "tenere d'occhio", mai per agire (una camera).
2. Se si vuole segmentazione (e prima o poi distanza) anche ai lati: **Hailo-8L** prima, non dopo. Seg frontale + 2 laterali sul
   chip, depth a 3 thread sulla CPU: la catena frontale guadagna ms invece di perderli. Prima prova a costo zero: compilare
   l'ONNX già esportato su una macchina x86 e misurare ms e cancello per classe dell'int8 Hailo (nessuna classe peggiore).
3. No a obiettivi più larghi sulla coppia (1) e al panorama (4): violano risoluzione/depth o i ms.

## Fonti
- Hailo model zoo HAILO8L semantic segmentation: https://github.com/hailo-ai/hailo_model_zoo/blob/master/docs/public_models/HAILO8L/HAILO8L_semantic_segmentation.rst
- Zoo vs Pi 5 reale (PCIe x1, ~metà): https://community.hailo.ai/t/benchmark-performance-differs-from-hailo-model-zoo-results-on-raspberry-pi-5-hailo-8l/19293 ,
  https://community.hailo.ai/t/yolov8n-real-performance-didnt-expected-from-hailo-model-zoo-documentation/18904
- GridSample non supportato: https://community.hailo.ai/t/support-for-gridsample-operation/13957
- Raspberry Pi AI HAT+: https://www.raspberrypi.com/products/ai-hat/ ; AI HAT+ 2 (Hailo-10H): https://raspberrypi.com/products/ai-hat-plus-2
- OAK-D W: https://docs.luxonis.com/hardware/products/OAK-D%20W ; OAK-D W PoE (baseline 7,5 cm): https://docs.luxonis.com/hardware/products/OAK-D%20W%20PoE
- Arducam B0332 OV9281 USB: https://www.arducam.com/product/arducam-120fps-global-shutter-usb-camera-board-1mp-720p-ov9281-uvc-webcam-module-with-low-distortion-m12-lens-without-microphones-for-computer-laptop-android-device-and-raspberry-pi/ ;
  Waveshare OV9281 USB: https://www.waveshare.com/wiki/OV9281_1MP_USB_Camera_(A)
