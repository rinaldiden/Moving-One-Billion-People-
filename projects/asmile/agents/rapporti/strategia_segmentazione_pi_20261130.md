# Segmentazione a bordo del Pi 5 (#001) — strategie e raccomandazione (30/11/2026)
Ricercatore: asmile-ricercatore. Stato: PROPOSTA, nessuna prova su #001. Niente e' stato modificato su Pi.

## Numeri che reggono (fonti primarie)
- Pi 5 CPU, INT8 XNNPACK (Arm/ExecuTorch), DDRNet-23-slim 960x720: 222 ms p50 (4,49 FPS), 4 core, mIoU 74,5 su CamVid, 5,6 MB. https://developer.arm.com/ai/models/hugging-face/Arm/ddrnet23-slim-int8-xnnpack-executorch-raspberrypi5/ddrnet23-slim-int8-pte
- Pi 5 CPU, YOLO26n detection 640 FP32: NCNN 67 ms, ONNX 126-128 ms (niente numeri seg, niente INT8). https://docs.ultralytics.com/guides/raspberry-pi/
- Hailo-8L, seg semantica (dal model zoo, FPS = limite alto del chip): yolo26n_sem 72,6 FPS a 1024x2048 (mIoU 75,9 Cityscapes); ddrnet_23_slim 24,2 FPS a 1024x2048; stdc1 14,7. https://github.com/hailo-ai/hailo_model_zoo/blob/master/docs/public_models/HAILO8L/HAILO8L_semantic_segmentation.rst
- Hailo-8L, istanze: yolov11n_seg 145 FPS, yolov8n_seg 168 FPS a 640x640 (mAP 29,7-31,1). https://github.com/hailo-ai/hailo_model_zoo/blob/master/docs/public_models/HAILO8L/HAILO8L_instance_segmentation.rst
- Sul Pi reale con Hailo il numero e' circa meta' di quello del zoo (YOLOv8n det: 62 FPS misurati vs 182 dichiarati). https://community.hailo.ai/t/yolov8n-real-performance-didnt-expected-from-hailo-model-zoo-documentation/18904
- NON TROVATI: tempi Pi 5 per PIDNet/TwinLiteNet/BiSeNet/YOLO-seg a 320, EdgeSAM su Pi. Le cifre "stimate" sotto sono scalate dai numeri sopra, da misurare.

## Strategie (ordinate)
| # | Idea | Modello/repo | Latenza Pi 5 | Allenamento dal maestro | Rischio |
|---|---|---|---|---|---|
| 1 | **Corridoio visto dall'alto (IPM) + seg. semantica piccola**, solo sul ritaglio: vista dall'alto 1,3 m x 1,2-20 m (piu' margine), curva con sterzo+giro. Vede cose piatte (linee stop, strisce, buche) | DDRNet-23-slim https://github.com/ydhongHIT/DDRNet (anche nello zoo Hailo); alternative PIDNet-S https://arxiv.org/abs/2206.02066, TwinLiteNetPlus https://github.com/chequanghuy/TwinLiteNetPlus (drivable+lane, 34 K-1,9 M param) | CPU: ~35-50 ms a ~512x288 su 4 core (STIMA: 222 ms a 960x720 scalato per pixel), ~80-100 ms su 2 core; Hailo: <15 ms | maschere SAM 3 del maestro riproiettate nella stessa vista alto; classi: strada, linea stop/strisce, buca, edificio/muro, vetro, cancello/catena, persona, auto, bici, altro | IPM presume suolo piano: oggetti alti si stirano (ok, servono come "occupato"); pitch 7,4 e altezza 828 mm vanno nella calib |
| 2 | **Seg. a bassa frequenza + inseguimento ad alta**: seg 3-5 Hz (regola Daniele 3 Hz), poi maschere spostate col moto proprio (encoder ruota+giro) e DIS flow sulle sole ROI | OpenCV DIS; stereo gia' esistente | quasi zero extra (flow ROI ~ms) | nessun training nuovo | maschere che "scivolano" su oggetti mobili: rinfrescare a ogni seg., e i mobili passano alla stereo |
| 3 | **Seg. istanze solo dove la stereo e' cieca**: se il corridoio ha "qualcosa di grande senza blob" (auto ferma a 5-6 m) o ROI da MOG2/flow, gira un YOLO-seg nano sul ritaglio; la distanza viene dalla stereo SGBM sulla sola maschera (distanza di classe+maschera). Chiude il buco "auto ferma non vista" e distingue muro (classe edificio) da ostacolo | YOLO26n/11n-seg (Ultralytics, AGPL: verificare licenza prima di prodotto) NCNN INT8; gate gia' in segment_gate_jev_approach.md | CPU ~25-45 ms a 320 su 2 core (STIMA da 67 ms/640 detect), Hailo yolov11n_seg 145 FPS zoo | pseudo-label SAM 3 -> formato YOLO-seg, fine-tune con classi tue | solo oggetti "con nome": non vede linea stop/buca; serve in coppia con #1 |
| 4 | **Acceleratore Hailo-8L** (AI Kit 13 TOPS, ~70 euro, M.2 su PCIe, camere CSI non toccate) per far girare #1 o #3 con CPU libera | Hailo Dataflow Compiler (x86), zoo ddrnet_23_slim / yolo26n_sem / yolov11n_seg | 7-15 ms (stima reale = ~meta' del zoo) | stesso training, poi ONNX -> HEF con calibrazione INT8 | alimentazione 5 V gia' al limite (0,3 V persi, 4 cadute di tensione, Pololu diretto): Hailo ~1,5-6,6 W in piu'; scalda un Pi gia' a 85 C; header GPIO occupato (encoder SPI, IMU I2C, VESC UART) vs HAT impilato; operatori custom non supportati; ricetta di training yolo26n_sem NON VERIFICATA |
| 5 | **Studente distillato da SAM 3** (EfficientSAM3: RepViT/TinyViT/EfficientViT) https://huggingface.co/Simon7108528/EfficientSAM3 ; EdgeSAM https://github.com/chongzhou96/EdgeSAM | encoder ViT | NON VERIFICATO su Pi; probabilmente >200 ms | e' gia' distillazione di SAM 3 | non adatto al loop; usarlo solo sul Mac per etichettare |

Non consigliati: YOLOP/YOLOPv2/HybridNets (pensati per strada con auto, GPU; BDD100K ha solo drivable area+corsie, non "linee di stop" come classe: https://arxiv.org/abs/1805.04687). Dataset utile per pre-training: Mapillary Vistas (marking e stop line fra le 152 classi, licenza da verificare); Roboflow stop-line e' piccolo e non validato. Per le tue classi (vetrate, catene, cancelli) l'unico dato e' quello del maestro.

## Raccomandazione: 1 + 2, con 3 come rete per gli oggetti, Hailo come ordine "in parallelo"
Motivo: la parte difficile non e' il modello, sono le etichette per IPM-corridoio; il modello si sceglie dopo la misura. Un solo modello (DDRNet-23-slim, ha misura Arm su Pi 5 e entry nello zoo Hailo) gira su entrambe le strade: CPU oggi, Hailo se serve.

Passi misurabili (ogni passo ha un numero di uscita):
1. Mac, ombra, giri registrati #001: per 1 giro, generare la vista dall'alto del corridoio (calib_asmile-001, pitch 7,4, h 828 mm, sterzo da encoder+gyro) e le maschere SAM 3 riproiettate. Uscita: >=2.000 ritagli etichettati, di cui >=100 con linea stop/buca/cancello/auto ferma >5 m (chiavi del test).
2. Mac: allenare DDRNet-23-slim a ~512x288. Uscita: mIoU per classe vs maestro su giri NON usati; richiamo >=90% su "auto ferma 5-20 m nel corridoio" e "linea stop" (soglie da fissare prima, come per il set D del 10/11).
3. Mac: confronto con la sola stereo sullo stesso giro (auto ferma 5-6 m, muri a fine curva): quanti falsi frenate/mancati in meno.
4. Pi, ombra (nessuna attuazione): export ONNX -> INT8, misurare 3 min a regime caldo: ms p50/p95 su 2 core, temperatura, FPS di avoid invariato. Regola di passaggio: p95 <=100 ms a <=75 C; altrimenti Hailo (ordinare l'AI Kit al passo 2, prima di sapere).
5. Pi: fusione con la stereo (classe sulla maschera + distanza) e tracking a 15-30 Hz; solo log, poi attuazione dopo firma (lavagna + DECISION_LOG).
Ventola domani: ripetere il passo 4 dopo.

Linee rosse: la seg puo' solo aggiungere cautela (muro/edificio non annulla un blob stereo vicino); freno e emergenza invariati.
Fonti non aperte/da ricontrollare: licenze AGPL Ultralytics e Mapillary; mIoU e FPS Arm da pagina, non da PDF.
