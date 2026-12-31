# Case #001 v12: definitivo per la stampa (31/12/2026)

Daniele, 31/12:
- «riusciamo a metere il pi in centero che è meglio per i cavi flat delle cam?» (R223)
- «disponi il pi più in centro che puoi con tutto il resto funzionante con cavi usb e tutto il resto» (R224)

Daniele, 31/12: «presa usb tra pi e ardu non ci sta» (R237), «finiscilo!!!» (R239).
Sostituisce `MONTAGGIO_v11.md`, che resta come storia.
**v12 = v11 + queste modifiche:**
- **Uno sulla seriale dei pin, senza USB:**
  - D1 (TX) dell'Uno → partitore 1k/2k → pin 29 (GPIO5, RX di UART2);
  - pin 31 (GPIO6) → diodo 1N4148 → RESET dell'Uno;
  - 5V e GND dell'Uno dalla scheda di distribuzione;
  - spine Dupont su D1 e sul pettine alimentazione dell'Uno.
  Così sparisce il cavo USB, che non ci stava.
- **Cicalino:** dal GPIO4 (pin 7) al GPIO26 (pin 37).
- **Retro:** R3 sullo spigolo di chiusura del cuneo.
- **Software:** voce 8 di `PROSSIMO_INTERVENTO_HW_001.md`. Va fatto PRIMA di accendere #001 col case nuovo: overlay UART2, porta e reset del bridge, pin del cicalino.
- **File di stampa:** `stampa_v12/`. Controllo `interni2/chk_v12.py`: 0 urti, fili solo ai capi, 15/15 viti.
File (v11, superati dal v12): `stampa_v11/` contiene retro, fronte, piastrina GPS v2, STEP e viste dell'interno (`int_davanti_camere.png` mostra anche i flat).
Script in `interni2/`: `comp_v4.py`, `guscio_v11.py`, `cavi_def2.py`, `chk_v11.py`.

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

## Verifiche (chk_v11, in Fusion)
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
7. **Uno**: spine Dupont su D1 (TX), su RESET, 5V e GND. Il partitore 1k/2k e il diodo vanno nella guaina vicino al Pi.

## Montaggio, sempre dal davanti e in questo ordine
1. **IMU**: 2 viti M2,5 × 6. Tieni la scheda fuori dal case, a lato.
2. **Cicalino** nella sede, con la colla.
3. **Pi**: 4 viti M2,5. Mentre avviti le due in basso tieni il fascio in basso e in avanti.
4. **Uno**: 4 viti M3, cacciavite con stelo da 3–3,5 mm. Va prima del GPS.
5. **Spine dell'Uno**: D1, RESET, 5V, GND.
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

**scheda → Uno: alimentazione**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| Uno 5V | scheda distribuzione | Uno 5V | 26 | 390 |
| Uno GND | scheda distribuzione | Uno GND | 26 | 390 |

Totale: 54 fili; 20 AWG 0.5 m, 22 AWG 1.0 m, 26 AWG 8.9 m.


## Conti elettrici
5 V dal Pololu 5,5 A ai pin 2/4 con 2 fili da 20 AWG; l'Uno prende il 5 V dalla scheda (circa 50 mA). 3V3 del Pi largo. Seriale a 500000 baud su UART2 (RP1): 500000 = 16 MHz/32 sull'Uno, esatta.
I2C corto: scheda → IMU 8 cm. Il cicalino ha il suo giro corto sul retro della scheda.
L'IMU ora sta a circa 8 mm dietro i Pololu: è da guardare la deriva del giroscopio quando si scaldano [V].

## Da misurare a mano [V]
- GY-521, KY-016, modulo GPS.
- Scheda di distribuzione nuova (33,5 × 58 su due piani).
- Lunghezza dei flat che hai: ne servono circa 11 e 15 cm.
- Cavi degli encoder: se hanno la guaina tonda, toglila prima del camino.

## Software
- **IMU**: in verticale, chip verso il davanti. Vanno rifatti assi e zero in `config/imu_montaggio_001.json`.
- **Servizio per LED di stato e anello del master**: da scrivere.

## Forma esterna: cosa resta del VETO del designer (G8)
- **Colli vicino al morso**: sono la forma del canale R33 del piantone, la tua mezzaluna. Gli spigoli sono già tangenti: Fusion non trova niente da raccordare.
- **Piega di circa 10° fra il cuscino della scatola e il dorso**: il raccordo è fallito per la terza volta (R15, R8, R6). Per toglierla va rifatto il dorso a monte. È una questione estetica e non tocca né acqua né montaggio.
- **Spigolo vivo del cuneo** (chiusura): raccordato R3.
