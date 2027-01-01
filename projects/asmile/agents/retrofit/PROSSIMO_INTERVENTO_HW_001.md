# Prossimo intervento hardware su #001 — lista unica (aperta il 27/12/2026, D106)

Daniele 27/12: «Tamponiamo; poi, quando c'è da cambiare anche altro, segna che cambiamo l'IMU.»

Regola della lista: **un intervento solo**, quando c'è da aprire #001 per qualcosa d'altro. Le voci si sommano qui, non si
fanno una alla volta. Padrone: `asmile-retrofit` (contro-agente `asmile-costi-scettico`). Il pacchetto che segue
l'intervento va nella corsia H (hardware/zeri) della proposta v3 §3 F4: firma, mock, zeri rifatti con Daniele, giro.
Niente si ordina e niente si smonta senza l'ok di Daniele sul totale (D014). Append-only: una voce fatta si marca [x], non si cancella.

## Quando si apre
Il primo di questi: un altro pezzo da cambiare su #001 (sterzo definitivo con gioco zero D101.4, servo del freno, camere,
alimentazione…), oppure l'IMU che torna nello stato guasto anche con la guardia della v1.3.1 e il «spegni e riaccendi» non basta più.

## Voci

### 1. [ ] Cambiare l'IMU (MPU6050) — DECISO (D106.4), si fa al prossimo intervento
- Perché: la MPU6050 entra da sola nello «stato guasto» (03/12, 24/12, 25/12; campione corrotto 26/12 18:10:37), poi ferma il bus I2C 1
  e con lei l'INA219. Il 25-26/12 è rimasta muta 31 ore. Rapporti: `agents/rapporti/i2c_imu_muta_20261225.md`, `i2c_sblocco_20261224.md`.
  Errore aperto: E138 (hw).
- Fino al cambio si tampona in software, già nella v1.3.1: guardia IMU/I2C nel hub (suono `imu_muta`, stato guasto, riapertura del bus),
  corridoio da encoder sterzo + ruota (D099/D091, giroscopio solo secondario), limiter con riserva senza IMU (D100), mai mollare il freno (D076).
- Da preparare PRIMA dell'intervento (retrofit, con il suo scettico): modulo sostitutivo con fonte (datasheet), stesso montaggio e stessi
  assi o rotazione scritta nella calib per-unità; se cambia indirizzo/bus, l'elenco dei file del hub da toccare; prova sul mock.
- Domanda per il retrofit: modulo nuovo e anche cavo/connettore nuovo (metà dell'ipotesi è il connettore). Proposta di default: tutti e due.

### 2. [ ] Spostare il cicalino dal bus I2C — PROPOSTA, decide Daniele all'intervento
- Era nella stessa domanda dell'IMU (proposta v3 §8.4); Daniele ha deciso solo l'IMU.
- Perché: il cicalino bloccava l'I2C (19/12, 14/14 buchi del hub con il suono; fix v1.2.11 timeout 20 ms) e i suoi glitch durano fino a
  108 ms. Con l'IMU nuova sullo stesso filo il disturbo resta.
- Costo: un filo e un pin; si fa a #001 già aperta. Sulla #002 è già previsto il filo separato.

### 3. [ ] Servo del freno con ritorno di posizione/corrente — DA VALUTARE (D106.3: «lo valutiamo dopo»)
- Già cercato: `agents/ricerche/attuatore_freno_feedback_20261224.md` (Dynamixel XM430-W350-R ~326 €, Feetech STS3250 ~76 €, XW430 IP68,
  piano B: encoder assoluto sulla camma + INA219).
- Prima di scegliere servono le 3 misure del §5 della ricerca (coppia vera alla camma a 20/35/50°, tempo 0->50° sotto carico, ritorno
  della camma senza corrente). Protocollo da `asmile-banco-hw`, la prova la fa Daniele col vai; limite 50° (D105).
- Fino ad allora: posizione del freno = «comandata» (`/run/freno_angolo`), corrente dell'INA219 = ripiego di misura.
- Se si cambia il servo, si cambia nello STESSO intervento dell'IMU (voce 1): una sola apertura, una sola corsia H.

### 4. [ ] Seconda UART per il VESC del BBS02 (D113) — SCELTA, CORRETTA il 28/12: il PAS NON sta su RX/TX
- **Conflitto trovato dal capo (28/12):** `pas_A/B.lisp` leggono il PAS su `pin-rx`/`pin-tx` (come la v4 del 04/12), ma quei due pin sono la UART COMM del VESC su cui il Pi manda il consenso. Non possono fare le due cose. Strada scelta: **PAS su `pin-adc1` + `pin-adc2` (COMM port, stessa presa ma pin diversi), RX/TX liberi per il Pi**; `pin-ppm` resta al sensore ruota (piano 07, DA CABLARE). Ripieghi se ADC1/2 non vanno: `pin-ppm`+`pin-adc1` (ruota allora al Pi/CooSpo), poi `pin-swdio`/`pin-swclk` (a scheda aperta; dopo non funziona il programmatore SWD fino al reset).
- **Fonte Lisp:** vedderb/bldc, tag `release_6_05`, lispBM/README.md: `gpio-configure`/`gpio-read` ESC "6.00+", pin ammessi rx, tx, swdio, swclk, hall1-3, adc1, adc2, ppm; modi `pin-mode-in-pu`/`in-pd`/`in`, "analog solo sui pin ADC" ([README](https://raw.githubusercontent.com/vedderb/bldc/release_6_05/lispBM/README.md), sezione GPIO). `get-adc 0/1` legge ADC1/2 come tensione (6.00+), ma per un PAS a impulsi basta `gpio-read` digitale. Hall1-3: occupati dal motore, non usarli.
- **Tensioni:** la presa COMM porta 5 V e i segnali ADC sono 3,3 V (STM32); su ADC il massimo e' 3,3 V (solo forum vesc-project/esk8, NON primaria; 5 V tolleranza NON VERIFICATA). Il PAS ha girato il 04/12 alimentato a **3,3 V** (07_piano, riga "Rosso 3,3V"): alimentarlo a 3,3 V, mai 5 V (come invece scrive 01_wiring_pin_to_pin). Pull-up interno sui pin ADC/PPM del Flipsky Mini 6.7 Pro e filtro RC in ingresso: NON VERIFICATI (nessuno schema trovato). A 100 rpm sono ~80 fronti/s, un RC da qualche kohm x nF non dovrebbe contare, da misurare a banco.
- **Due punti da non dare per scontati (codice, non hardware):** (1) con `app-to-use 0` (come in pas_A/B) l'app UART e' spenta e il Pi non parla: serve `app-to-use` = UART (3), NON ADC_UART (che accende l'app ADC sui nostri pin); NON VERIFICATO sul fw 7.00 del VESC; (2) il Lisp resta padrone del motore e il Pi manda solo consenso/tetti via `event-data-rx` (COMM_CUSTOM_APP_DATA) con heartbeat 200 ms, come in 07_piano §6: mai due padroni di `set-current`. Serve cambiare in `pas_A/B.lisp` (genera_lisp.py) `pin-rx/tx` -> `pin-adc1/adc2` e rifare il test sul banco del 04/12: lavoro sw, lo fa il capo/pedalata, non ancora fatto.
- **Le tre strade:**
  - **A. PAS su ADC1/2 + UART1 al Pi (raccomandata):** affidabilita' alta (fronti letti dal VESC a ~0,3 ms, anello 2 ms misurati il 04/12; Pi guasto = heartbeat scade = si torna a 0 A); ritardo consenso ~1 ms (UART 115200, calcolato); cablaggio: 2 fili PAS in piu' sulla presa COMM + 3 fili UART (TX, RX, massa) + 100 ohm in serie, 5 V COMM NON collegato; rischio: pull-up/RC dei pin ADC (NON VERIFICATO), cambio di 2 nomi nel Lisp.
  - **B. consenso via USB o CAN, PAS resta su RX/TX:** USB: il 04/12 la connessione CADEVA col motore acceso (EMI, ~15.000 ERPM) e il VESC andava riavviato dalla batteria; ritardo ~1 ms ma sparisce il device; inoltre anello di massa e Arduino gia' su ttyACM0: scartata per il motore. CAN: robusto (differenziale) ma serve scheda MCP2515 o adattatore USB-CAN (10-25 euro, stima di Daniele nel 07_piano) e Daniele ha detto "niente scheda CAN dedicata"; resta come definitivo futuro, non adesso.
  - **C. PAS sul Pi, solo Python:** costo e fili: 2 fili PAS fino al Pi (cavo lungo, 3,3 V sul Pi) e ritardo/jitter di Python non real-time (scheduler, GC) sul giro di controllo; il Lisp gia' misurato (<1% di inseguimento) andrebbe rifatto in Python e tarato di nuovo; un Pi che si pianta toglie l'assistenza ma anche il PAS e' dentro quel guasto. Va bene come ripiego/sim (esiste `pedalata.py`), non come strada di bordo.
- **Risposta ai vecchi punti:** costo ~0 euro (fili/connettore), nulla da ordinare. Scelta UART1 su GPIO0/1 (`dtoverlay=uart1-pi5`, ~`/dev/ttyAMA1`) invariata: UART2 (GPIO4) e UART4 (GPIO12) scartate per cicalino e servo freno. Prima di collegare: tester sul TX del VESC (3,3 V?), pull-up GPIO0/1, nessun HAT sul Pi, e a banco il PAS su ADC1/2 con tester/oscilloscopio. Dopo: overlay in root viva e `/media/root-ro`, riavvio fatto da Daniele, controllo `/dev/serial/by-path`. Dettagli UART: `agents/rapporti/uart_bbs02_001.md`.

### 5. [ ] Altoparlante 8 ohm 2 W al posto/accanto al cicalino (#001 e #002) — PROPOSTA, decide Daniele
- Domanda di Daniele 27/12: stessi suoni di oggi (D107) + voce. Fonte vie e pin: RP-009699 (I2S su Pi SBC, tab. 3-4) e overlay README rpi-6.12.y.
- I2S (MAX98357A): BCLK/WS/DOUT = GPIO18/19/21 (fissi) = CS e MISO/SCLK di SPI1 (encoder/sterzo): SCARTATA su #001. PWM audio: `audremap-pi5` solo GPIO12/13, GPIO12 = servo freno: SCARTATA.
- Scelta: GPIO4 (stessi suoni, stesso codice, stesso lock) -> attenuatore + C di accoppiamento -> ampli classe D mono (PAM8302-class) -> altoparlante; in parallelo ingresso USB audio (dongle) per la voce, sommato con 2 resistenze. Ampli alimentato da Pololu VOUT (prima del supercap), cicalino piezo resta per allarme stacco batteria (safe_shutdown).
- Voce: solo frasi fisse pre-renderizzate sul Mac (WAV), a bordo solo `aplay` a bassa priorita'; mai TTS a bordo durante la guida. Mai allarmi di sicurezza a voce.
- Da misurare prima: attenuazione (onda quadra piena in 8 ohm ~3 W > 2 W), consumo sul supercap, enumerazione USB al boot, ritardo aplay. Dettagli: risposta asmile-hw 27/12 (decisione registrata).
- #002: pin e SPI NON VERIFICATI (asmile2 non raggiungibile 27/12); stesso schema, filo lontano da I2C (voce 2).

### 6. [ ] Modulo ampli per altoparlante 8 ohm (cicalino #001) - R143, offerte pronte, decide Daniele
- Scelta: PAM8302A mono (2 pz, 5,39 euro AliExpress con spedizione; 1,3 W all'1% / 1,5 W al 10% su 8 ohm a 5 V, datasheet Diodes). 2 W puliti su 8 ohm NON si fanno a 5 V: servono ~7-9 V (opzione TPA3110 + MT3608, ~8 euro in piu, da verificare).
- Montaggio: 5 V dal Pololu VOUT (prima del supercap) + 220 uF, GPIO4 -> 10k/2,2k + 1 uF, massa corta; piezo resta per stacco batteria. Concretizza la voce 5 senza voce/dongle.
- CONDIZIONE DI MONTAGGIO (critico-scettico 28/12): il condensatore sul Pololu VOUT rallenta la scarica del bleed 10k che serve al safe_shutdown (<2 ms). Prima di montare misurare VOUT -> GPIO26 LOW con l'ampli collegato; se sale oltre pochi ms usare 100 uF, un diodo in serie al ramo ampli (il condensatore non torna su VOUT) o il pin SHDN. Misurare anche il calo di EXT5V sul picco 0,6 A (I2C).
- Offerte e carrello: `hw/acquisti/ampli_cicalino_20261228/` (carrello.md, sezione TESTO TELEGRAM). Nulla comprato.

## Registro
- 27/12/2026 — lista aperta dal doppio con le risposte di Daniele alla proposta v3 (D106, R126).
- 27/12/2026 — voce 4 (UART BBS02) aggiunta da asmile-hw, D113/F5.
- 27/12/2026 — voce 5 (altoparlante 8 ohm) aggiunta da asmile-hw, domanda di Daniele.

- 28/12 Daniele: «per la voce adesso non mi interessa» -> si monta SOLO ampli classe D (PAM8302A) sul GPIO4 per gli stessi suoni; dongle USB e voce rimandati.
- 28/12/2026 — voce 6 (modulo ampli 8 ohm, offerte) aggiunta da asmile-hw, R143.

## Voce 7 — Sterzo: leveraggio Ackermann ad aste incrociate (Daniele 31/12/2026, R234: «quindi aste incrociate e via. lo facciamo prossimamente»)
- **Biella sul piantone:** due perni a 102,5 mm davanti all'asse e 40 mm a destra e a sinistra (110 dall'asse), uno sopra e uno sotto la biella.
- **Aste:** due da 440 mm, centro snodo a centro snodo, INCROCIATE (la ruota sinistra va al perno destro della biella).
- **Fulcro dell'asta sul fuso:** 155 mm davanti al perno, 5 mm fuori dal perno (a 400 dal centro).
- **Risultato atteso:** errore Ackermann ≤ 0,75°, rapporto 1,52; a 40° di piantone 29° / 22°.
- **Da verificare sul mezzo:** le aste devono passare sopra o sotto il motore DTN085. Dopo il montaggio vanno rifatti gli zeri dello sterzo, perché la corsa delle ruote cambia rispetto al piantone.
- Fonte: `hw/sterzo_geometria/ACKERMANN_110_155.md`, `sintesi_110_155.py --test`.

## Voce 8 — Case nuovo #001: Uno sulla seriale dei pin al posto della USB (31/12/2026, R237/R239, Daniele «finiscilo!!!»)
La USB fra Pi e Uno nel case v11 non ci sta: fra la pila USB del Pi e la presa dell'Uno ci sono 25 mm, e le spine vere sporgono 20–25 + 15 mm.
**Hardware** (scheda fili in `~/progetti/doppio/fusion/tavolo/case-001/MONTAGGIO_v13.md`, che sostituisce la v12):
- **Aggiornato 01/01/2027 (R244, case v13, scheda `MONTAGGIO_v13.md`):** sketch e riga dell'Uno invariati (sull'Uno USB e D0/D1 sono la stessa `Serial`); in più un filo per programmare l'Uno dal Pi.
- Uno D1 (TX) → partitore 1k/2k nella guaina vicino al Pi → **pin 29, GPIO5 = RX di UART2**. Il firmware non legge la seriale: il Pi trasmette all'Uno **solo per la programmazione**.
- **Pin 7, GPIO4 = TX di UART2** → diodo 1N4148 (catodo verso il Pi) nella guaina → **D0 (RX) dell'Uno**, spina Dupont a 2 poli D0+D1. Aggiornare lo sketch: impulso basso su GPIO6, poi `avrdude -c arduino -p m328p -P /dev/ttyAMA2 -b 115200` (da provare a banco [V]).
- **Pin 31, GPIO6** → diodo 1N4148 (catodo verso il Pi) → **RESET dell'Uno**. Prende il posto del reset DTR della USB che usa il watchdog del bridge.
- Uno 5V e GND dalla scheda di distribuzione al pettine alimentazione dell'Uno. Il 5V entra dal pin 5V, quindi il regolatore dell'Uno resta escluso.
- **Cicalino**: il driver passa dal **GPIO4 (pin 7) al GPIO26 (pin 37)**, perché il GPIO4 diventa il TX di UART2 (dalla v13 collegato a D0 dell'Uno tramite diodo, usato solo per la programmazione).
**Software**, da fare PRIMA di accendere #001 col case nuovo:
- `config.txt` (root viva + /media/root-ro + copia in `config/asmile001_hw1/boot`): aggiungere `dtoverlay=uart2-pi5`. Dopo il riavvio va controllato che ttyAMA0 (sterzo), ttyAMA3 (GPS) e ttyAMA1 (BBS02) non cambino nome. Gate come §2.5 di VERIFICA_DENTRO.
- `pi/steering/usb_encoder_bridge.py`:
  - porta `/dev/ttyAMA2` a 500000 baud fra le porte candidate (oggi cerca solo `ttyACM*`/`ttyUSB*`);
  - reset del watchdog: impulso basso di 100 ms su GPIO6 al posto del DTR;
  - NON modificato oggi (01/01): si fa col pacchetto del cambio di case.
  - Padrone: asmile-attuazione, con critico e test.
- **Cicalino**: GPIO4 → GPIO26 in ogni file che lo pilota (hub/guardie/servizi). La v1.2.11 aveva un timeout I2C da 20 ms: il cicalino resta lontano da SDA/SCL.
- **Mock di #001**: porta e pin nuovi, regola D132.
Niente va sul Pi finché il case non è montato: si fa nel pacchetto della versione che accompagna il cambio di case.
