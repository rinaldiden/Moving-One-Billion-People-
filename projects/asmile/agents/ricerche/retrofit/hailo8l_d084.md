# Proposta: Hailo-8L (AI HAT+ 13 TOPS) su #001 per D084 (asmile-retrofit, 24/12/2026)
Marcature: [MIS] misurato da noi · [F] fonte con link · STIMA · NV non verificato. Nessun acquisto: decide Daniele (D014).

## 0. Verdetto in 4 righe
- Serve: la sola visione a CPU e' 240 ms p99 a carico [MIS banco], il tetto per stare sotto 150 e' ~40. Nessun trucco software ci arriva.
- Costa: ~80 € per UN kit (iFixit Italia 79,95 € oggi) + 0-15 € di VM x86 per compilare. Prima si compila, poi si compra.
- Da solo NON basta: porta la catena da ~480 a ~170 ms p99 (STIMA); gli altri ~30 si prendono con regole e limiter (sez. 3).
- Rischio vero: la distanza in int8 (sulla CPU ha perso: p99 +41% [MIS]). Si decide con l'esame del metro, non con i ms.

## 1. Costo vero e montaggio
Prezzi letti il 24/12/2026 (IVA inclusa salvo nota; spedizione NON mostrata dai negozi = NV):
| negozio | 13 TOPS | note |
|---|---|---|
| iFixit Italia [F](https://www.ifixit.com/it-it/products/raspberry-pi-ai-hat-plus-13t) | 79,95 € | 4 pezzi in magazzino |
| Robot-domestici.it [F](https://store.robot-domestici.it/product/256991-raspberry-pi-ai-hat-13-tops) | 92,33 € + IVA 22% = 112,6 € | 17 pezzi |
| Pimoroni EU [F](https://shop.pimoroni.com/en-eu/products/raspberry-pi-ai-hat) | 63,95 € | ESAURITO (26 TOPS: 100,95 €) |
| Digikey CH [F](https://www.digikey.ch/it/products/detail/raspberry-pi/SC1785/25807415) | 63,26 CHF IVA incl. | Svizzera, dogana: non conviene |
Kit completo: scheda + cavo PCIe + header 16 mm + distanziali e viti inclusi [F raspberrypi.com]. Dissipatore non incluso (opzionale).
**Tetto proposto: 120 € totali con spedizione, kit da iFixit.** Prima scelta 80 €; se esaurito, Robot-domestici 113 €.
Montaggio su Pi 5 di #001, cosa ho controllato in sola lettura sul Pi (24/12 23:00):
- PCIe esterna LIBERA: `lspci` vede solo il ponte e RP1, nessun NVMe, nessun overlay PCIe in config [MIS]. Le 2 CSI restano alle OV9281; il cavo PCIe e' un connettore a parte.
- Raffreddamento: c'e' gia' una ventola PWM (Active Cooler) [MIS hwmon pwmfan]: e' quello che Raspberry raccomanda col HAT. Temperatura oggi 53 °C a riposo; con carico in strada fino a 85 °C (nota 30/11): l'HAT a 16 mm sopra riduce l'aria = RISCHIO, misurare.
- Alimentazione: EXT5V 4,94 V a riposo [MIS]; Hailo-8L ~1,5-2,5 W (STIMA, nessun dato misurato trovato) = ~0,4-0,5 A in piu' sul 5 V del Pololu, che gia' perde 0,3 V. Va misurato EXT5V sotto carico prima/dopo.
- Supercap 10F di hold-up: con +2 W la scarica e' piu' corta (STIMA -25%): rifare 3 distacchi batteria e leggere la tombstone di safe_shutdown.
- NON VERIFICATO (serve occhio fisico di Daniele): header GPIO occupato da fili di UART0/UART3/SPI1/I2C1/GPIO12/GPIO26: l'header di impilaggio li fa passare ma i connettori vanno sopra l'HAT; spazio con i cavi camera.
- Software sul Pi: pacchetto Hailo (apt) + overlay root in sola lettura: modifica del Pi = serve ok di Daniele, e spegnere/accendere lo fa solo lui.

## 2. Guadagno: le NOSTRE reti
**Compilate? NO.** Il compilatore Hailo (Dataflow Compiler) vuole Linux x86 Ubuntu 20/22/24; su questo Mac (arm64, niente Docker, 21 GB liberi, DFC non installato) non gira; su Mac M1 con Docker+Rosetta qualcuno ci e' riuscito ma Hailo "non lo valida" [F community](https://community.hailo.ai/t/cant-compile-from-onnx-to-hef-on-mac-m1/12061). Non l'ho installato. **Tutti i ms sotto sono STIMA** da zoo Hailo v2.20 scalato sui nostri G MAC (`rete_processore/stima_ms.py`).
| rete | cosa e' | dato zoo [F] | STIMA sul nostro 512x288 |
|---|---|---|---|
| seg DDRNet-23-slim int8, 61 cl, 2,70 G MAC | rete dello zoo Hailo | 24,2 fps su 1024x2048 (72,6 GOPS), mIoU 76,7 -> 76,3 su chip [F](https://github.com/hailo-ai/hailo_model_zoo/blob/master/docs/public_models/HAILO8L/HAILO8L_semantic_segmentation.rst) | 3 ms (zoo) - 6 ms (meta' dello zoo come sul Pi [F community](https://community.hailo.ai/t/benchmark-performance-differs-from-hailo-model-zoo-results-on-raspberry-pi-5-hailo-8l/19293)) + argmax CPU ~2 |
| distanza fine4_v3d_veloce, 0,585 G MAC su NPU + T 0,094 su CPU | nostra, "tutta conv" (prova 0 del 23/12, uguale a 4,4e-5 px [MIS]) | StereoNet zoo: solo Hailo-8, EPE int8 8,22 -> 10,3 (+25%) | 1-3 ms NPU + T ~4 ms CPU |
Totale visione, con trasferimenti PCIe e Python (3-6 ms, STIMA): **p50 ~15-25, p99 ~20-35 ms** contro 240 p99 oggi. Fuori dal totale: la maschera diventa dello STESSO fotogramma (oggi 0,47 s piu' vecchia: era la causa degli errori > 1 m) e la seg puo' girare a 15 Hz invece di 3.
Cosa va riscritto: seg niente (si usa l'export fp32 `..hailo_fp32_opset13.onnx` gia' pronto, non l'int8 QDQ in rilasci); distanza: gia' fatto (prova 0, niente riallenamento). NV: Sqrt/Div/Max/ReduceSum/Softmax nel parser Hailo; se rifiutati, normalizzazione spostata (2-4 h MPS).
**Int8: perche' potrebbe andare diversamente, e perche' no.** Sulla CPU ho quantizzato QDQ solo-Conv, 20 coppie: p99 +41% [MIS]. Hailo ha una quantizzazione piu' curata (piu' immagini di calibrazione, equalizzazione, 16 bit su strati scelti [F comunita': 16 bit con difetti nel DFC 3.33]) quindi PUO' fare meglio, ma lo zoo Hailo stesso perde il 25% sulla stereo. Non lo so: e' il criterio H3. Rete di salvataggio: testa di disparita' in 16 bit o su CPU (e' gia' T).

## 3. Cosa resta alla CPU (p99 dal banco, 15 Hz, carico video+regole)
Camere 40, ingresso+controllo 15, regole comparti 3-7 147 (58 p50), limiter 24, attesa presa 64, T+argmax ~6, codifica video (2 libx264, meta' del carico). Tolta la visione dai core, le regole non litigano piu' (STIMA 147 -> 60-90, NV).
Somma STIMA p99: 40 + 5 (decide all'arrivo) + 15 + 30 + 75 + 5 + 1 (limiter svegliato) = ~170 ms. Per <150 servono anche regole <= ~40 e video a 640x400 (-15% [MIS]). Questi tre lavori sono software e non dipendono dall'HAT.

## 4. Confronto in 5 righe
- **Hailo-8L 13 TOPS (HAT+ 80 €):** seg 3-6 + dist 1-3 ms STIMA; stesso Linux e codice; stereo solo "tutta conv".
- **Hailo-8 26 TOPS (HAT+ 101 € Pimoroni, +~20-40 €):** ~2x piu' veloce, serve solo se il profiler dice che l'8L e' stretto; stessa quantizzazione, non risolve la precisione.
- **TI AM67A (SK ~prezzo NV; 80-100 € a pezzo in flotta):** 16 bit nativo per la distanza, 4-6 W, SDE stereo hw; ma A53 lente per le regole, toolchain nuova, nessun kit da #001 (e' un'altra scheda): e' la finalista della flotta, non un retrofit.
- **Pi 5 CPU:** 240 p99 (visione), fuori.
- **Orin Nano:** riserva per la sola distanza, 7-25 W: fuori.

## 5. Flotta e 3.000 € (D044)
La BOM v2 della scheda nostra ha GIA' dentro il Hailo-8L M.2: 78 / 70 / 60 € a 10 / 100 / 1.000 pezzi (STIMA, 85 $ Electromaker 17/12) = ~106 / 95 / 81 € sul prezzo finale (x1,356) [`bom_v2.csv`]. L'HAT+ da 80 € e' solo il banco; in flotta non si compra. Il tetto 3.000 € NON ci sta a 1.000 pezzi comunque (3.290 €) e Hailo e' ~2,5% del prezzo: toglierlo non salva il tetto e senza non si fa D084. Con Hailo-8 in flotta +~25-40 € a pezzo (x1,356 = +35-55 €). AM67A risparmia ~50 €/pezzo ma costa 100-250 k€ una tantum di porting (STUDIO).

## 6. Piano di prova (criteri scritti PRIMA dei numeri)
Passo A (0-15 €, prima di comprare): VM x86 32 GB, parser+optimize+profiler per hailo8l e hailo8 con `t1_hailo.sh` e `distanza_npu_conv.onnx`; calibrazione con 1.000+ fotogrammi veri (restano sul Mac: nella VM solo le reti e immagini finte per i ms; l'emulazione accuratezza va in locale/disco liberato). Gate A: parser accetta tutto, profiler seg+dist <= 25 ms insieme, max 2 passaggi NPU<->CPU. Se cade: non si compra.
Passo B (acquisto del solo kit, ok di Daniele sul totale): Daniele spegne #001, monta, riaccende; installo il pacchetto Hailo con il suo ok. Banco = `banco_d084.py` esteso con un Lavoro Hailo (HailoRT, stesso fotogramma, 15 Hz, carico video_ultra+regole, 3.000 fotogrammi, 20 min a caldo), si ferma da solo con Asmile/camere/master ON come oggi.
| criterio | soglia |
|---|---|
| H1 visione seg+dist+T+argmax, stesso fotogramma | p99 <= 40 ms, p50 <= 25 |
| H2 CPU | regole p99 non peggio di oggi con la visione sul HAT; 0 errori HailoRT in 1 h |
| H3 distanza | esame del metro <= 1,83% (fp32 1,665%), nessuna cella < 15 m oltre 0,5 px, p99 errore <= +10% vs fp32 |
| H4 seg | 61 classi >= 0,235, persona >= 0,29, linea di stop >= 0,36 (`valuta_coda.py`, 658 fotogrammi) |
| H5 elettrica | EXT5V >= 4,75 V a carico, throttled=0, <= 80 °C dopo 20 min, 3 distacchi batteria con tombstone pulita |
Regola: tutti i 5 -> la scheda di flotta resta CM5+Hailo-8L; H1 fallisce entro 2x -> una volta HAT+ 26 TOPS (~+20 €); H3 fallisce -> distanza resta CPU (fp32) o 16 bit AM67A; H5 fallisce -> l'HAT+ si toglie e si resta al banco. Mai il freno dipende dal HAT senza la strada CPU come ripiego (D076 primario/secondario).
Lavori software in parallelo (senza HAT): coda144 (tenuta), video 640x400, limiter svegliato, decisione all'arrivo, regole <= 40.
