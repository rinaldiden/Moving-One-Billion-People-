# Case #001 v13: definitivo per la stampa (01/01/2027)

Daniele, 01/01 (R244): «devo leggere ardu da pi come adesso senza cambiare niente e se caso poter aggiornare sketch ardu da pi»,
«ricorda che da pi devo collegare anche un nuovo vesc uart per pilotare il motore bafang», «verifica tutto … disegna la definitiva».
Sostituisce `MONTAGGIO_v12.md`, che resta come storia.
**v13 = v12 + un filo:**
- **pin 7 (GPIO4, TX di UART2) → diodo 1N4148 (catodo verso il Pi) → D0 (RX) dell'Uno.** Serve solo per aggiornare lo sketch dal Pi.
  - Il diodo sta nella guaina vicino al Pi, come il partitore e il diodo del reset.
  - Il Pi porta D0 a ~0,7 V quando trasmette 0; quando trasmette 1 il diodo è chiuso e D0 resta alto con la resistenza da 1k
    che l'Uno ha già verso il chip USB (16U2). Così i 5 V dell'Uno non entrano mai nel pin del Pi.
  - Spina Dupont a **2 poli su D0 e D1** (era 1 polo su D1).
- **Tutto il resto come v12:** l'Uno manda la stessa riga di adesso (stesso sketch, stessa `Serial` a 500000 baud: sull'Uno USB e D0/D1
  sono la stessa seriale), il Pi la legge su `/dev/ttyAMA2` invece di `/dev/ttyACM0`.
- **VESC del BBS02:** già nella v12, UART1 sui pin 27/28/30 con 100 Ω in serie nella guaina; nel modello c'è (fasci CQ, camino al 40 %).
- **Guscio identico alla v12**: gli STL e lo STEP del guscio in `stampa_v13/` sono copie di quelli v12. Nuovo solo l'assieme.
- **File di stampa:** `stampa_v13/`. Controllo `interni2/chk_v13.py` (`chk_v13.json`): 0 urti, fili solo ai capi, 15/15 viti.
  Script: `interni2/cavi_def4.py`, `comp_v6.py`, `chk_v13.py`, `stl_v13.py`. Documento Fusion «case 001 elettronica» salvato
  (componenti `spine Uno seriale v2`, `cavi v4`; quelli v12 restano spenti).

## Pin del Pi, mappa completa (v13)
| GPIO | pin | a cosa |
|---|---|---|
| 0 / 1 | 27 / 28 (+ GND 30) | UART1 → VESC BBS02 (TX1 → RX VESC, RX1 ← TX VESC), 100 Ω in serie |
| 2 / 3 | 3 / 5 | I2C1: IMU, INA219 |
| 4 | 7 | TX di UART2 → 1N4148 → Uno D0 (solo per la programmazione) |
| 5 | 29 | RX di UART2 ← partitore 1k/2k ← Uno D1 (lettura degli encoder) |
| 6 | 31 | → 1N4148 → RESET dell'Uno |
| 8 / 9 | 24 / 21 | UART3 → GPS |
| 12 | 32 | PWM servo del freno (via shifter) |
| 14 / 15 | 8 / 10 (+ GND 9) | UART0 → VESC sterzo |
| 17 | 11 (+ GND 14) | master switch (contatto) |
| 22 / 23 / 24 | 15 / 16 / 18 (+ GND 25) | LED di stato KY-016 R / G / B |
| 26 | 37 | driver del cicalino |
| 27 | 13 (+ GND 39) | LED dell'anello del master |

SPI1 (GPIO16–21) libero: gli encoder li legge l'Uno. Niente HAT sul pettine (GPIO0/1 sono i pin dell'ID-EEPROM).

## Aggiornare lo sketch dal Pi (non serve di solito)
1. Fermare il bridge degli encoder (libera `/dev/ttyAMA2`).
2. Impulso basso su GPIO6 (RESET) e subito dopo, entro ~1 s (optiboot parte solo dopo un reset esterno):
   `avrdude -c arduino -p m328p -P /dev/ttyAMA2 -b 115200 -U flash:w:amt22_dual_uno.hex:i`
3. Ripartire il bridge. Da provare a banco la prima volta [V]; se non aggancia, l'Uno si aggiorna come oggi col cavo USB a coperchio aperto.

## Disposizione 3
- **Pi**: PCB a X −73..12, cioè 40 mm più al centro del v10, e 1 mm più in alto.
  - Più al centro non va: fra la pila USB del Pi (X 15) e la presa dell'Uno (X 40,5) restano 25 mm.
    Ci stanno solo i codini del cavo USB fatto a mano (10 + 8,5 mm) e i 4 fili.
  - Si alza di 1 mm perché il pettine non tocchi il bossolo della vite di chiusura in basso a X −41.
  - Colonnine nuove a X −69,5 e −11,5, Z 25,5 e −23,5. Quelle a destra nascono dall'arco del canale.
- **Flat delle camere**: circa **11 cm a sinistra e 15 cm a destra** (prima 7 e 19 cm).
  Salgono dritti dai connettori del Pi e corrono a Y 65..67, sotto il GPS. Non toccano niente.
- **Scheda di distribuzione**: a sinistra, in verticale, 33,5 × 58 mm (X −114,5..−81) [V].
  - Primo piano: Pololu 5 V in alto, Pololu 6 V in basso, una colonna di piazzole a destra per i fili.
  - Secondo piano, su distanziali sopra i Pololu: INA219 e shifter.
  - Sul retro: driver del cicalino.
  - 3 viti M2 a (−84; 27), (−84; −27), (−112,5; 0,5), fuori dall'ingombro dei Pololu.
- **IMU**: dietro la scheda, sulla parete di fondo (X −109..−88, Y 34). Lì c'è il dorso pieno, quindi gli inserti tengono.
  2 viti M2,5 dal davanti, si monta prima della scheda.
- **Cicalino**: sul fondo dietro la scheda, a (−100; 37,6), col foro del suono verso il basso.
  I suoi fili sono lunghi 8 mm fino al driver sul retro della scheda, lontani dal pettine del Pi.
- **Camino dei cavi**: spostato a X 16..33, perché il Pi ci sarebbe andato sopra.
  L'asola dentro passa a 8 × 14 mm (40 % di riempimento con 27 fili sciolti).
  Il camino vecchio e il foro del cicalino vecchio sono richiusi col fondo copiato lì accanto.
- **Restano come nel v10**: Uno, piastrina GPS, LED a (80; 45), spine degli encoder.

## Verifiche (chk_v11, ripetute con chk_v13: stesso esito)
- **0 urti** fra i pezzi, guscio e flat compresi.
- **Fili e flat** toccano solo i loro capi. Unica eccezione l'asola del camino, dove i fili stanno in piano.
  Non toccano il coperchio. Il fascio fa la gobba sopra le colonnine a X ±41.
- **Cacciaviti**: 15 viti su 15 raggiungibili dal davanti nell'ordine sotto. Quelle che obbligano l'ordine:
  - IMU prima della scheda di distribuzione;
  - Uno prima del GPS.
- **Fondo**: camino vecchio e foro del cicalino vecchio chiusi; camino nuovo e foro nuovo aperti.

## Saldature al banco (retro già sul piantone, cavi della bici infilati nel camino e tirati fuori 25 cm)
1. **Scheda di distribuzione completa**:
   - primo piano: Pololu 5 V e 6 V;
   - secondo piano: INA219 e shifter;
   - sul retro: driver del cicalino e bus I2C.
2. **IMU**: 4 fili da 80 mm al retro della scheda. Sono lunghi apposta per il passo 1 del montaggio, quando la scheda sta fuori a lato.
3. **Cicalino**: 2 fili da 80 mm al driver sul retro della scheda.
4. **Pi**: saldature sul pettine (gruppi PD, PE, PG, PL, CP, CQ, tabella sotto), con la guaina fino a 7 mm dalla punta.
5. **GPS** sulla piastrina con 2 fascette, poi PG. **KY-016**: PL.
6. **Cavi della bici**:
   - alle piazzole della scheda: 48 V col fusibile 2 A, servo, alimentazione degli encoder;
   - segnali degli encoder su spine Dupont;
   - VESC sterzo, VESC BBS02 (100 Ω in serie, nella guaina) e master sul pettine.
7. **Uno**: spina Dupont a 2 poli su D0 (RX) e D1 (TX), spine su RESET, 5V e GND. Il partitore 1k/2k e i due diodi 1N4148 (reset e D0) vanno nella guaina vicino al Pi.

## Montaggio, sempre dal davanti e in questo ordine
1. **IMU**: 2 viti M2,5 × 6. Tieni la scheda fuori dal case, a lato.
2. **Cicalino** nella sede, con la colla.
3. **Pi**: 4 viti M2,5. Mentre avviti le due in basso tieni il fascio in basso e in avanti.
4. **Uno**: 4 viti M3, cacciavite con stelo da 3–3,5 mm. Va prima del GPS.
5. **Spine dell'Uno**: D0+D1, RESET, 5V, GND.
6. **Scheda di distribuzione**: 3 viti M2. I fili di IMU e cicalino si piegano dietro.
7. **Piastrina GPS**: 2 viti M2 × 6 nella linguetta.
8. **LED** con la colla.
9. **Spine encoder nell'Uno**: D13 SCLK, D12 MISO, D11 CS sterzo, D10 CS ruota, D2 MOSI.
10. **Posa dei fili**:
    - il tronco corre sul fondo davanti al Pi;
    - la salita alla scheda è a X −83, quelle di GPS e LED a X 44 e X 80.
    Poi rispingi giù dal camino il cavo che avanza.
11. **Coperchio** con le camere. Infili i flat, prima nel Pi e poi nelle camere, e chiudi.

## Fili, uno per uno
Taglio = percorso × 1,15 + 40 mm. IMU e cicalino hanno 80 mm per la manovra. Pettine: pin 1 a X −63,4; i pin dispari sono nella fila interna.

**Pi → scheda di distribuzione**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 2 5V | pin 2 | scheda distribuzione | 20 | 120 |
| pin 4 5V | pin 4 | scheda distribuzione | 20 | 120 |
| pin 6 GND | pin 6 | scheda distribuzione | 20 | 120 |
| pin 1 3V3 | pin 1 | scheda distribuzione | 26 | 120 |
| pin 3 SDA | pin 3 | scheda distribuzione | 26 | 120 |
| pin 5 SCL | pin 5 | scheda distribuzione | 26 | 120 |

**Pi → scheda (servo, cicalino)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 32 GPIO12 servo | pin 32 | scheda distribuzione | 26 | 170 |
| pin 34 GND | pin 34 | scheda distribuzione | 20 | 170 |
| pin 37 GPIO26 cicalino (era GPIO4) | pin 37 | scheda distribuzione | 26 | 170 |

**Pi → GPS**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 17 3V3 | pin 17 | GPS | 26 | 210 |
| pin 20 GND | pin 20 | GPS | 26 | 210 |
| pin 21 GPIO9 RX <- TX GPS | pin 21 | GPS | 26 | 210 |
| pin 24 GPIO8 TX -> RX GPS | pin 24 | GPS | 26 | 210 |

**Pi → LED KY-016**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 15 GPIO22 R | pin 15 | LED KY-016 | 26 | 270 |
| pin 16 GPIO23 G | pin 16 | LED KY-016 | 26 | 270 |
| pin 18 GPIO24 B | pin 18 | LED KY-016 | 26 | 270 |
| pin 25 GND | pin 25 | LED KY-016 | 26 | 270 |

**Pi → cavi della bici (VESC sterzo, master)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 8 GPIO14 TX | pin 8 | VESC sterzo RX (sale da sotto) | 26 | 200 |
| pin 10 GPIO15 RX | pin 10 | VESC sterzo TX (sale da sotto) | 26 | 200 |
| pin 9 GND | pin 9 | VESC sterzo GND (sale da sotto) | 26 | 200 |
| pin 11 GPIO17 | pin 11 | master contatto (sale da sotto) | 26 | 200 |
| pin 14 GND | pin 14 | master contatto (sale da sotto) | 26 | 200 |
| pin 13 GPIO27 | pin 13 | master LED anello + (sale da sotto) | 26 | 200 |

**Pi → cavi della bici (VESC BBS02, anello master)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 27 GPIO0 TX1 | pin 27 | VESC BBS02 RX (sale da sotto) | 26 | 160 |
| pin 28 GPIO1 RX1 | pin 28 | VESC BBS02 TX (sale da sotto) | 26 | 160 |
| pin 30 GND | pin 30 | VESC BBS02 GND (sale da sotto) | 26 | 160 |
| pin 39 GND | pin 39 | master LED anello - (sale da sotto) | 26 | 160 |

**camino → piazzole della scheda**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| 48V + (dopo fusibile 2 A) | camino | scheda distribuzione | 22 | 250 |
| 48V - | camino | scheda distribuzione | 22 | 250 |
| servo +6V | camino | scheda distribuzione | 22 | 250 |
| servo GND | camino | scheda distribuzione | 22 | 250 |
| servo segnale | camino | scheda distribuzione | 26 | 250 |
| AMT22 sterzo 5V | camino | scheda distribuzione | 26 | 250 |
| AMT22 sterzo GND | camino | scheda distribuzione | 26 | 250 |
| AMT22 ruota 5V | camino | scheda distribuzione | 26 | 250 |
| AMT22 ruota GND | camino | scheda distribuzione | 26 | 250 |

**camino → Uno (spine Dupont)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| AMT22 sterzo SCLK | camino | Uno D13 | 26 | 170 |
| AMT22 ruota SCLK | camino | Uno D13 | 26 | 170 |
| AMT22 sterzo MISO | camino | Uno D12 | 26 | 170 |
| AMT22 ruota MISO | camino | Uno D12 | 26 | 170 |
| AMT22 sterzo CS | camino | Uno D11 | 26 | 170 |
| AMT22 ruota CS | camino | Uno D10 | 26 | 170 |

**camino → Uno D2**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| AMT22 sterzo MOSI | camino | Uno D2 | 26 | 200 |
| AMT22 ruota MOSI | camino | Uno D2 | 26 | 200 |

**IMU → retro della scheda (bus I2C)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| IMU VCC 3V3 | IMU | retro della scheda (bus I2C) | 26 | 80 |
| IMU GND | IMU | retro della scheda (bus I2C) | 26 | 80 |
| IMU SCL | IMU | retro della scheda (bus I2C) | 26 | 80 |
| IMU SDA | IMU | retro della scheda (bus I2C) | 26 | 80 |

**cicalino → driver sul retro della scheda**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| cicalino + (5V) | cicalino | retro della scheda (driver) | 26 | 80 |
| cicalino - (collettore 2N2222) | cicalino | retro della scheda (driver) | 26 | 80 |

**Uno → Pi: seriale (solo TX dell'Uno)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 29 GPIO5 RX2 <- Uno D1 TX (partitore 1k/2k vicino al Pi) | pin 29 | Uno D1 | 26 | 230 |

**Pi → Uno: reset**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 31 GPIO6 -> diodo -> Uno RESET | pin 31 | Uno RESET | 26 | 250 |

**Pi → Uno: programmazione (nuovo v13)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 7 GPIO4 TX2 -> diodo 1N4148 (catodo al Pi) -> Uno D0 RX | pin 7 | Uno D0 | 26 | 270 |

Corre col ventaglio a X −57 (accanto a SDA/SCL solo dentro il pettine), poi nel tronco centrale fino a D0 (X 110,4).

**scheda → Uno: alimentazione**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| Uno 5V | scheda distribuzione | Uno 5V | 26 | 390 |
| Uno GND | scheda distribuzione | Uno GND | 26 | 390 |

Totale: 55 fili; 20 AWG 0.5 m, 22 AWG 1.0 m, 26 AWG 9.2 m.


## Conti elettrici
5 V dal Pololu 5,5 A ai pin 2/4 con 2 fili da 20 AWG; l'Uno prende il 5 V dalla scheda (circa 50 mA). 3V3 del Pi largo. Seriale a 500000 baud su UART2 (RP1): 500000 = 16 MHz/32 sull'Uno, esatta. Programmazione a 115200 (optiboot).
I2C corto: scheda → IMU 8 cm. Il cicalino ha il suo giro corto sul retro della scheda.
L'IMU ora sta a circa 8 mm dietro i Pololu: è da guardare la deriva del giroscopio quando si scaldano [V].

## Da misurare a mano [V]
- GY-521, KY-016, modulo GPS.
- Scheda di distribuzione nuova (33,5 × 58 su due piani).
- Lunghezza dei flat che hai: ne servono circa 11 e 15 cm.
- Cavi degli encoder: se hanno la guaina tonda, toglila prima del camino.

## Software
- **Prima di accendere col case nuovo**: voce 8 di `PROSSIMO_INTERVENTO_HW_001.md` (overlay UART2, bridge su `/dev/ttyAMA2`, reset su GPIO6, cicalino su GPIO26).
- **IMU**: in verticale, chip verso il davanti. Vanno rifatti assi e zero in `config/imu_montaggio_001.json`.
- **Servizio per LED di stato e anello del master**: da scrivere.

## Forma esterna: cosa resta del VETO del designer (G8)
- **Colli vicino al morso**: sono la forma del canale R33 del piantone, la tua mezzaluna. Gli spigoli sono già tangenti: Fusion non trova niente da raccordare.
- **Piega di circa 10° fra il cuscino della scatola e il dorso**: il raccordo è fallito per la terza volta (R15, R8, R6). Per toglierla va rifatto il dorso a monte. È una questione estetica e non tocca né acqua né montaggio.
- **Spigolo vivo del cuneo** (chiusura): raccordato R3.

> **01/01/2027 (D153):** l UBEC Hobbywing 10A del servo sta FUORI, sotto il case: il Pololu 6 V sulla scheda di distribuzione non si monta; i fili del servo dall UBEC entrano nel camino. La v14 (UBEC dentro) e superata.
