# Elenco componenti Asmile #001 col case nuovo v13 (01/01/2027)

Fonti: `MONTAGGIO_v13.md`, `COMPONENTI.md`, `VERIFICA_DENTRO.md`, `PROSSIMO_INTERVENTO_HW_001.md`, `acquisti/20261230_cavi_inserti/SCELTA.md`.
Quello che non e' nelle fonti e' [DA VERIFICARE]. Stato: GIA' C'E' = dalle fonti e' gia' su #001 o in casa; DA COMPRARE = non comprato; DA STAMPARE/COSTRUIRE = da fare.

| # | zona | componente | modello esatto | q.ta | dove | stato | note / fonte |
|---|---|---|---|---|---|---|---|
| 1 | dentro il case | Computer | Raspberry Pi 5 | 1 | dentro, PCB a X -73..12 | **GIA' C'E'** | alimentato dai pin 2/4, non dalla USB-C |
| 2 | dentro il case | Dissipatore del Pi | [DA VERIFICARE] | 1 | sul Pi | **DA VERIFICARE** | il disegno parte dal Pi col dissipatore montato (COMPONENTI 2.1) |
| 3 | dentro il case | Scheda encoder | Arduino Uno R3, sketch amt22_dual_uno v2 (2026-11-07 t_us) | 1 | dentro, 4 viti M3 | **GIA' C'E'** | nessun firmware nuovo; oggi su ttyACM0, col case nuovo su ttyAMA2 |
| 4 | dentro il case | Camera | Inno-Maker CAM-MIPI9281RAW V2 (OV9281 mono) | 2 | coperchio | **GIA' C'E'** | baseline 200 mm; montaggio e calibrazione da rifare nel case |
| 5 | dentro il case | Flat camera | 15 -> 22 pin, 0,5 mm (circa 11 cm sinistra, 15 cm destra) | 2 | Pi <-> camere | **DA VERIFICARE** | lunghezza da misurare; se quelli che hai sono diversi serve comprarli (MONTAGGIO da misurare a mano) |
| 6 | dentro il case | Convertitore 5 V | Pololu D42V55F5 (#5571), 25,4 x 25,4 x 9 mm, Vin 5-60 V | 1 | scheda di distribuzione, primo piano | **DA VERIFICARE** | serigrafia del pezzo montato su #001 da leggere: se D24V va sostituito (Vin max 38 V < 54,6 V) |
| 7 | dentro il case | Convertitore 6 V servo | Pololu D42V55F6 (#5573), Vin 6-60 V, 5,5 A | 1 | scheda (v12/v13) o scatola di potenza (COMPONENTI 2.5) | **DA VERIFICARE** | discordanza fra le fonti su dove sta |
| 8 | dentro il case | Sensore corrente servo | INA219 breakout 0x40, shunt 0,1 ohm (marca non nota) | 1 | scheda, secondo piano | **GIA' C'E'** | fondo scala 3,2 A; marca [DA VERIFICARE] |
| 9 | dentro il case | Level shifter servo | modulo 4 canali BSS138 (BOM #23) | 1 | scheda, secondo piano | **GIA' C'E'** | LV 3V3, HV 6 V, canale 1 = GPIO12; modello [DA VERIFICARE] |
| 10 | dentro il case | Driver cicalino | transistor 2N2222 + resistenza 1 kohm (BOM #22) | 1 + 1 | retro della scheda | **GIA' C'E'** | GPIO26; diodo di ricircolo: [DA VERIFICARE] |
| 11 | dentro il case | Cicalino | modello [DA VERIFICARE] | 1 | sul fondo dietro la scheda, suono in basso | **GIA' C'E'** | oggi pilotato da GPIO4, dal case v12 da GPIO26 |
| 12 | dentro il case | IMU | Adafruit LSM6DS3TR-C #4503 (0x6A), 25,3 x 17,8 x 4,6 mm | 1 | parete di fondo dietro la scheda, 2 viti M2,5 | **DA COMPRARE** | proposta: modulo e spesa decisi da Daniele (14,57 EUR Robot-Italy / 9,95 USD Adafruit, da PROPOSTA guardiano_c6). Vecchia: MPU6050 GY-521 0x68 |
| 13 | dentro il case | GPS | u-blox NEO-M10 (modulo/breakout [DA VERIFICARE]) | 1 | piastrina GPS, 2 fascette | **GIA' C'E'** | UART3 ttyAMA3 38400 |
| 14 | dentro il case | LED di stato | KY-016 RGB | 1 | a (80; 45) | **DA VERIFICARE** | presente su #001? [DA VERIFICARE] |
| 15 | dentro il case | Scheda di distribuzione | millefori/PCB 33,5 x 58 mm, due piani + retro, piazzole per i fili | 1 | a sinistra del Pi, 3 viti M2 | **DA COSTRUIRE** | da costruire (F-41); stato [DA VERIFICARE] |
| 16 | dentro il case | Partitore seriale | resistenza 1 kohm + resistenza 2 kohm | 1 + 1 | guaina vicino al Pi | **DA VERIFICARE** | potenza/tipo [DA VERIFICARE]; 5 V x 2/3 = 3,33 V |
| 17 | dentro il case | Diodo | 1N4148 (catodo verso il Pi) | 2 | guaina vicino al Pi | **DA VERIFICARE** | uno sul RESET (pin 31), uno su D0 (pin 7, novita' v13) |
| 18 | dentro il case | Resistenza UART BBS02 | 100 ohm | 2 | guaina, verso il VESC BBS02 | **DA VERIFICARE** | una su TX (pin 27), una su RX (pin 28), da uart_bbs02_001.md; tipo/potenza [DA VERIFICARE] |
| 19 | dentro il case | Fusibile | 2 A, lato 48 V | 1 | prima della scheda | **DA COMPRARE** | non esiste oggi (COMPONENTI 2.3) |
| 20 | dentro il case | Portafusibile | per >= 63 V DC | 1 | lato 48 V | **DA COMPRARE** | modello [DA VERIFICARE] |
| 21 | dentro il case | TVS sui 48 V (opzionale) | tensione di lavoro >= 58 V | 0 o 1 | ingresso 48 V | **DA VERIFICARE** | serve solo se il picco misurato supera 55 V |
| 22 | dentro il case | Spine Dupont | sull'Uno: D0+D1 (2 poli), RESET, 5V, GND; D13, D12, D11, D10, D2 | [DA VERIFICARE] | Uno | **DA VERIFICARE** | numero e tipo di spine [DA VERIFICARE] |
| 23 | dentro il case | Morsetti/piazzole | piazzole sulla scheda; morsetti a vite per 48 V e servo | [DA VERIFICARE] | scheda / camino | **DA VERIFICARE** | modello [DA VERIFICARE] |
| 24 | dentro il case | Viti M2,5 x 6 | IMU 2 + Pi 4 | 6 | dentro | **DA VERIFICARE** | lunghezza delle 4 del Pi [DA VERIFICARE] |
| 25 | dentro il case | Viti M3 | Uno | 4 | dentro | **DA VERIFICARE** | lunghezza [DA VERIFICARE] |
| 26 | dentro il case | Viti M2 | scheda di distribuzione 3 + piastrina GPS 2 (M2 x 6) | 5 | dentro | **DA VERIFICARE** | lunghezza delle 3 della scheda [DA VERIFICARE] |
| 27 | dentro il case | Viti di chiusura coperchio | M3 con inserti in ottone (COMPONENTI) | [DA VERIFICARE] | coperchio | **DA VERIFICARE** | numero [DA VERIFICARE] |
| 28 | dentro il case | Inserti in ottone | M2 / M2,5 / M3 | [DA VERIFICARE] | colonnine, IMU, coperchio | **DA COMPRARE** | SCELTA.md 30/12: kit 300 pz viti 9,99 EUR Amazon, oppure 400 pz inserti 3,63 EUR AliExpress; NON comprato |
| 29 | dentro il case | Colonnine e distanziali | colonnine Pi a X -69,5/-11,5; distanziali sopra i Pololu | [DA VERIFICARE] | Pi, scheda | **DA VERIFICARE** | parte delle stampe o acquistati: [DA VERIFICARE] |
| 30 | dentro il case | Guscio: retro, fronte, piastrina GPS v2 | stampa_v13 (STL/STEP, guscio = v12) | 3 pezzi | case | **DA STAMPARE** | stampati? [DA VERIFICARE] |
| 31 | dentro il case | Cavo 20 AWG | silicone, per 5 V e GND del Pi | 4 fili, 0.53 m | pin 2, 4, 6, 34 | **DA VERIFICARE** | somma dei tagli; scorta [DA VERIFICARE] |
| 32 | dentro il case | Cavo 22 AWG | silicone, 48 V e servo | 4 fili, 1.00 m | camino -> scheda | **DA COMPRARE** | SCELTA.md: HuaSheng 22 AWG 6 colori x 10 m, 15,99 EUR Amazon B0F892PSQK; NON comprato |
| 33 | dentro il case | Cavo 26 AWG | segnali, Dupont, IMU, I2C, UART | 47 fili, 9.14 m | ovunque | **DA VERIFICARE** | somma dei tagli; AWG26 in casa [DA VERIFICARE] |
| 34 | fuori dal case | Batteria | 13S, 48 V nominali (54,6 V carica) | 1 | bici | **GIA' C'E'** |  |
| 35 | fuori dal case | Servo freno | DFRobot SER0062 (la BOM vecchia dice PDI-6221MG: leggere l'etichetta) | 1 | sul freno | **GIA' C'E'** | PWM 50 Hz, limite 50 gradi |
| 36 | fuori dal case | VESC sterzo | Flipsky FSESC famiglia 6.x (modello preciso [DA VERIFICARE]) | 1 | scatola vicino al motore sterzo | **GIA' C'E'** | UART0 3,3 V |
| 37 | fuori dal case | Motore sterzo | modello [DA VERIFICARE] | 1 | sterzo | **GIA' C'E'** | limiti 60/35/80 A |
| 38 | fuori dal case | VESC BBS02 | Flipsky Mini 6.7 Pro (PROSSIMO_INTERVENTO voce 4) | 1 | bici | **DA VERIFICARE** | UART1 al Pi; PAS su ADC1/ADC2; in bici oggi o da comprare? [DA VERIFICARE] |
| 39 | fuori dal case | Motore | Bafang BBS02 | 1 | bici | **GIA' C'E'** |  |
| 40 | fuori dal case | Sensore PAS | quello del Bafang, alimentato a 3,3 V | 1 | bici | **GIA' C'E'** | pin ADC1/ADC2 del VESC |
| 41 | fuori dal case | Encoder sterzo | CUI/Same Sky AMT22 (12 bit SPI) | 1 | piantone | **GIA' C'E'** |  |
| 42 | fuori dal case | Encoder ruota | AMT22 | 1 | ruota | **GIA' C'E'** | 0,3374 m/giro |
| 43 | fuori dal case | Cavo encoder | LAPP UNITRONIC LiYCY 6x2x0,25 schermato | [DA VERIFICARE] | encoder -> case | **DA VERIFICARE** | metri [DA VERIFICARE] |
| 44 | fuori dal case | Connettori encoder | Molex CLIK-Mate 502578-0600 + terminali 502579-0000 | 2 + 12 | lato encoder | **DA VERIFICARE** | quantita' dalla memoria encoder ruota; [DA VERIFICARE] |
| 45 | fuori dal case | Master switch | interruttore a contatto + LED anello | 1 | manubrio | **GIA' C'E'** | GPIO17 (contatto), GPIO27 (LED); resistenza LED [DA VERIFICARE] |
| 46 | fuori dal case | Connettori VESC/master verso il case | JST-GH/PH 3-4 poli (COMPONENTI 4) | [DA VERIFICARE] | case | **DA VERIFICARE** | scelta e quantita' [DA VERIFICARE] |
| 47 | fuori dal case | Passacavi / pressacavi | sul fondo del case (camino a X 16..33) | [DA VERIFICARE] | guscio | **DA VERIFICARE** | a misura del guscio: [DA VERIFICARE] |

Fili: 55 fili da MONTAGGIO_v13 (20 AWG 0.53 m, 22 AWG 1.00 m, 26 AWG 9.14 m: somma dei tagli, senza scorta).
Fili dei VESC di potenza (48 V ai VESC), cavi fasi, cavo servo e cavo batteria non sono nelle tabelle del MONTAGGIO: [DA VERIFICARE].
