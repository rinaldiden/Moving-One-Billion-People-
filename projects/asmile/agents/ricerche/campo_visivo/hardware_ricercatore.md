# Campo visivo #001: alternative HARDWARE (asmile-ricercatore, 15/12/2026)

Domanda: `DOMANDA.md`. Obiettivo 180-210° (105° per parte), senza perdere profondita' e risoluzione, senza allungare seg/depth, sync software. Niente acquisti, Pi non toccato.
Prezzi: valuta della fonte, snapshot dei risultati di ricerca del 15/12 (listini non riletti uno per uno); cambio EUR non verificato, uso ~0,9 EUR/USD solo come ordine di grandezza.

## Geometria di partenza (calcolata, non misurata)
- Sensore OV9281: 1280x800 x 3 um = 3,84 x 2,40 mm (diag 4,53 mm) ([Inno-Maker](https://www.inno-maker.com/product/cam-mipi9281raw/), area immagine 3896x2453 um).
- #001 oggi (calib 20261202): fx 1123 px -> f = 3,37 mm -> HFOV 59,6°, 21 px/grado. f*B rettificato 262 px*m (B = 196,6 mm).
- Regola: a parita' di sensore e baseline, f*B scala con 1/tan(HFOV/2). Disparita' a 15 m = f*B/15; errore a Z = Z^2/(f*B) * errore di disparita'.
  - HFOV 59,6° -> f*B 262 -> disparita' a 15 m 17,5 px; errore a 10 m (0,25 px sub-pixel) ~0,10 m
  - HFOV ~105° (rettilineo) -> f ~ 491 px -> f*B ~ 96 -> 6,4 px a 15 m; errore a 10 m ~0,26 m
  - fisheye ~176° (f ~1,25 mm, equidistante ideale) -> f ~ 417 px -> f*B ~ 82 -> 5,5 px a 15 m; errore a 10 m ~0,30 m; 7 px/grado
- Vincolo fisico che nessun obiettivo risolve: la baseline apparente di una coppia frontale scende come B*cos(angolo dall'asse): a 90° di lato vale zero. Con due camere frontali la profondita' stereo ai lati estremi e' impossibile. Quindi: stereo = fascia frontale (ancora metrica), lati = rilevamento di segmenti in moto (che e' proprio il bisogno del 06/12: tenerli d'occhio senza agire).
- Copertura con due laterali di HFOV h centrate a +-a dall'asse: totale = 2(a + h/2). Con h = 105° e a = 52,5° -> 210°. Con h = 100°, a = 50° -> 200°. Sovrapposizione con lo stereo frontale (+-30°) ampia.

## Tabella opzioni
| # | Opzione | Prezzo (fonte) | HFOV tot. | Risoluz./shutter | Interfaccia / sync | CPU Pi (stima) | Rischio principale |
|---|---|---|---|---|---|---|---|
| 1 | Obiettivi M12 larghi sulle 2 OV9281 attuali | camera $34,99 ([Inno-Maker](https://www.inno-maker.com/product/cam-mipi9281raw/)); lenti M12 fisheye 1/4": Commonlands 200° @2,9 mm $49 (CIL208), 180° @4,6 mm $59 ([Commonlands](https://commonlands.com/products/180-4-6mm-m12-fisheye-cil256)); Pi Hut 185° 1/2,5" GBP 11,5 | 105° rettilineo o ~176° fisheye (calcolo) | 1280x800 globale; px/grado -2x / -3x | CSI invariata, --sync invariato | zero capt.; fisheye richiede rettifica (remap LUT, NON VERIFICATO costo) | f*B 262 -> 82-96 (3x peggio): perde l'ancora metrica a >8 m. Ricalibrazione completa. Montatura M12 NON confermata (vedi sotto) |
| 2 | Due camere divergenti (le attuali ruotate) | 0 EUR | 150° con le lenti da 59° a +-45°; ma zero sovrapposizione | idem oggi | CSI | zero | Elimina lo stereo (nessuna sovrapposizione) o con lenti larghe vale come opz. 1. Viola "non perdere profondita'". SCARTATA |
| 3a | Stereo invariata + 2 laterali USB globali M12 | Waveshare OV9281 USB (A): $26,99 cad., 120° (diag. dichiarata; ~99° H calcolati), 1,65 mm, MJPG only 1280x720/800x600/640x480 a 120 fps, 25x25 mm, USB2, lente M7 fissa ([Waveshare](https://www.waveshare.com/product/ov9281-1mp-usb-camera-a.htm)); Arducam B0385 OV9782 colore UVC M12 ~AUD 97 ([Core Electronics](https://core-electronics.com.au/120fps-global-shutter-color-usb-camera-board.html)); Inno-Maker OV9281 USB 148° ~$62 ([Newegg listing](https://www.newegg.com/p/3C6-038N-01VG2) non verificato) | ~200-210° (2 x ~100-105° a +-50-52°) | 1280x720 MJPG, globale | USB2/3 (2 porte USB3 libere? NON VERIFICATO); nessun trigger -> sync software via timestamp (accettabile, i laterali non fanno stereo) | acquisizione a 5-10 fps: ~2-5% di un core (stima; decode MJPG 1280x720 qualche ms per frame, NON MISURATO) | Waveshare non e' M12 (M7 fisso) e solo MJPG; scegliere modello UVC con M12 vero; cavi USB sul telaio; banda/alimentazione USB |
| 3b | Arducam Camarray 4 canali OV9281 su una CSI | kit B0267 $296 (snapshot RobotShop, "re-stocking") ([RobotShop](https://robotshop.com/en/arducam-1mp4-quadrascopic-monochrome-camera-bundle-kit.html)) | 4 cam: stereo + 2 laterali = come 3a | 5120x800 a 45 fps RAW8 ([Arducam docs](https://docs.arducam.com/Raspberry-Pi-Camera/Multi-Camera-CamArray/Multi-Camera-CamArray/)); 1 CSI | clock/I2C condivisi dal HAT: sync hardware | 1 sola pipeline; il frame diventa 4x piu' largo: split e copia costano; arducam_fix.so necessario | Va a SOSTITUIRE le due camere: perde stereo e calib di #001 (baseline fissata dai cavi, NON VERIFICATO), Pi 5 non confermato nel testo letto. Meno sinergia con "stereo com'e'" |
| 3c | Mux CSI | non cercato | - | - | alterna le camere nel tempo | - | CAM0 e CAM1 sono gia' occupate; commutazione = meta' fps e GPIO in piu'. SCARTATA, NON VERIFICATO |
| 4 | Luxonis OAK-D W | $429 ([Luxonis](https://shop.luxonis.com/products/oak-d-w)) | 127° H / 150° D / 79,5° V ([docs](https://docs.luxonis.com/hardware/products/OAK-D%20W.md)) | OV9282 1280x800 globale; baseline 75 mm | USB3; depth+rete a bordo (1,4 TOPS AI) | host: solo USB + depthai (NON MISURATO) | f*B ~24 px*m (319 px x 0,075 m): 11x peggio di oggi, a 15 m 1,6 px di disparita': inutile come ancora metrica. Utile solo da vicino. OAK-D Lite: 73° H, 640x480 (spec sheet Luxonis): non allarga nulla |
| 5 | Hailo-8L (AI HAT+ 13 TOPS) | $70 ([raspberrypi.com](https://www.raspberrypi.com/products/ai-hat/)); Pi Hut GBP 67,2 | - | - | PCIe del Pi 5 + header 40 pin | libera CPU: YOLOv8s 60-80 fps (pagina tutorial, risoluzione non detta) contro 5-8 fps di YOLOv8n sul solo CPU ([raspberry.tips](https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-ai-hat-plus-ai-acceleration)) | Il HAT occupa l'header 40 pin (encoder SPI, I2C, UART VESC, GPIO12 freno!): servirebbe M.2 HAT+ o stacking header. PCIe di #001 libera? NON VERIFICATO. DDRNet 61 classi su Hailo: compilazione NON VERIFICATA. Non e' un allargamento di angolo, e' una scorta di CPU |
| 6a | Laterali come "tripwire": differenza/flusso ottico a 320x200, SENZA segmentazione | solo software | - | - | - | stima ~2-5 ms/frame a 10 fps su un core (NON MISURATO) | Non classifica. Basta per "segmento con velocita' propria verso il corridoio"; la classe la da' la stereo quando entra |
| 6b | MCU dedicata ai laterali (ESP32-P4 che gia' usiamo sui logger) che invia solo "oggetto in moto a sinistra/destra" via UART | ~20-30 EUR/lato (NON VERIFICATO) | - | - | UART | zero | Sviluppo nuovo, un firmware in piu' |

## Sulla CAM-MIPI9281RAW-V2 e l'attacco M12
- La pagina Inno-Maker NON dichiara l'attacco: dice "wide-angle fisheye lens, focal distance adjustable" e si contraddice sul campo (tabella 72° H/90° D con 2,8 mm; testo 118° H/148° D). Le misure di #001 (59,6° H, f 3,37 mm) non coincidono con nessuno dei due numeri: la lente montata sul set e' un'altra. Il manuale (CAM-MIPIOV9281-V2-User-Manual-V1.4.pdf) non l'ho letto: NON VERIFICATO.
- Una recensione cliente citata in una scheda rivenditore parla di attacco M12 con lente sostituibile, qualita' lente scarsa. Insufficiente come fonte primaria. Da fare, prima di qualsiasi ordine: foto del portaobiettivo di #001 (filetto e passo) o domanda scritta a Inno-Maker (bozza, parte col tap di Daniele).

## Raccomandazione (costa meno, guadagna di piu' angolo)
**Stereo frontale lasciata com'e' + 2 laterali USB (3a) usate come tripwire a bassa frequenza (6a).**
- Costo: 2 camere USB UVC globali con M12 reale da ~100-105° H = circa 2 x $30-62 + cavi -> ~60-130 USD (~55-120 EUR), lenti incluse. Con l'opzione 1 (lenti nuove) si spende meno in hardware (~2 x $49-59) ma si butta la profondita' di 3 volte.
- Angolo: da 59,6° a ~200-210° (2 x ~100-105° a +-50-52°); lo stereo resta identico: f*B 262, 17,5 px a 15 m, nessuna ricalibrazione, nessun impatto su seg/depth (che girano solo sulla coppia).
- Carico Pi: capture 5-10 fps dei laterali + flusso a 320x200: stima < 10% di un core (NON MISURATO; da provare con `top` su una prova a banco, in sola lettura).
- Sync: timestamp software (le UVC non hanno trigger) accettabile perche' i laterali non fanno stereo.
- Opzione di riserva se i laterali servono con classi: aggiungere Hailo-8L (70 USD) solo dopo aver risolto header/PCIe e la compilazione del modello.
- Da NON fare: lenti fisheye sulle due OV9281 (profondita' 3x peggio), OAK-D W come ancora (11x peggio), divergenti (niente stereo).

## Prove proposte (cosa provare, costo, prova attesa)
1. Ispezione portaobiettivo e filetto delle OV9281 di #001 (0 EUR): conferma M12 o no.
2. Banco su Mac o Pi spento-non toccato: 1 camera USB M12 ~100° (~30 USD) su una scena corridoio, verificare che un pedone a 5 m laterale dia >= 40 px e che flusso ottico 320x200 lo rilevi (prova attesa: segmento in moto rilevato con ritardo < 0,2 s).
3. Misura CPU su Pi solo lettura: `top` durante cattura UVC 1280x720 MJPG a 10 fps (richiede ok di Daniele per collegare l'USB al Pi).

## Fonti / non verificato
Verificate (pagine lette): Inno-Maker CAM-MIPI9281RAW, Luxonis docs OAK-D W, Waveshare OV9281 USB (A), Arducam CamArray docs. Da risultati di ricerca non riaperti: prezzi Luxonis/RobotShop/Hailo, Commonlands, Newegg, raspberry.tips. NON VERIFICATO: filetto M12 delle OV9281 di #001, PCIe libera, USB libere, CPU di tutte le stime, costo remap fisheye, compilazione DDRNet su Hailo, Pi 5 + Camarray quad su #001.
