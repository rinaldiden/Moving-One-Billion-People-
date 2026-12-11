# Cablaggio logger04 — MONO (una Guition JC-ESP32P4-M3-DEV, una camera) — 11/12/2026

Case: v15 mono (`~/progetti/doppio/fusion/progetti/case-logger-hw3/STAMPA_v15.md`, documento Fusion «case logger4»).
Firmware: set `logger02/rilasci/HW3_JC_20261209` (ruolo A, la B non c'è). Pin del pettine JP1 dallo schema Guition:
`PIN_logger03_JC.md` (stessi pin; qui **niente fili verso la B**). Alimentazione come logger02 (`CABLAGGIO_HW3_v6.md`).

## Pezzi
| # | pezzo | q.tà | dove sta nel case v15 |
|---|---|---|---|
| 1 | Guition JC-ESP32P4-M3-DEV (ruolo A) | 1 | in piedi dietro la camera, 3 colonnine M2 |
| 2 | OV9281 Inno-Maker + flat 15 pin passo 1 (corto, ~60-80 mm: misura sul pezzo) | 1 | camera sulla visiera, flat → J3 della JC |
| 3 | 18650 × 2 in parallelo (2P) + **BMS 1S DW01A+8205 attaccato al pacco** | 1 | culla sopra la JC |
| 4 | HW-775 (carica 1 cella) | 1 | guide sulla parete davanti, lato antenna |
| 5 | MT3608 step-up tarato a **5,1 V** | 1 | sopra la presa USB-C, lato antenna |
| 6 | presa USB-C a pannello (VBUS, GND) | 1 | nel fondo, sotto il rialzo camera |
| 7 | MPU6050 GY-521 (AD0 a massa → 0x68) | 1 | in piedi su 2 colonnine, davanti lato antenna |
| 8 | KY-016 LED RGB (resistenze 150 Ω già sul modulo) | 1 | guide v8 al tetto, sotto il foro luce |
| 9 | altoparlante Waveshare 2030 8 Ω 2 W, spina PH/MX1.25 2 pin | 1 | dietro la griglia sul fronte, staffa M2 |
| 10 | resistenze 100 kΩ + 33 kΩ (partitore batteria) | 1 + 1 | sui fili |
| 11 | fusibile 3 A in linea | 1 | sul + del pacco |
| 12 | filo AWG 22 rosso/nero (potenza), AWG 28 colori (segnali), guaina | – | |

## Ogni nodo e tutto quello che ci arriva
Prima di accendere: continuità riga per riga col tester e **PACCO+ / BAT+ non devono suonare con GND**.

| nodo | cosa ci arriva (tutto) |
|---|---|
| **PACCO+** | + delle due 18650 → **B+ del BMS** (il BMS sta sul pacco) |
| **BAT+** | **P+ (OUT+) del BMS** · capo 1 del fusibile 3 A |
| **BAT+ dopo fusibile** | capo 2 del fusibile · **B+ dell'HW-775** · **IN+ dell'MT3608** · capo 1 della R 100 kΩ |
| **ADC batteria** | capo 2 della R 100 kΩ · capo 1 della R 33 kΩ · **JP1 pin 17 (GPIO20)** |
| **USB 5V** | VBUS della presa USB-C · **IN+ (5 V) dell'HW-775** |
| **5V SCHEDA** | **OUT+ dell'MT3608 (5,1 V)** · **JP1 pin 2 (5V)** |
| **GND comune** | − delle 18650 → B− del BMS · **P− (OUT−) del BMS** · B− e IN− dell'HW-775 · GND presa USB-C · IN− e OUT− dell'MT3608 · capo 2 della R 33 kΩ · **JP1 pin 6** · GND del GY-521 · piedino **−** del KY-016 (JP1 pin 5) |
| **3V3 IMU** | **JP1 pin 1 (3V3)** · VCC del GY-521 (solo lui su questo filo) |
| **SDA** | **JP1 pin 23 (GPIO7)** · SDA del GY-521 |
| **SCL** | **JP1 pin 25 (GPIO8)** · SCL del GY-521 |
| **INT IMU** | **JP1 pin 13 (GPIO4)** · INT del GY-521 — filo corto, lontano dai fili del LED |
| **LED R** | **JP1 pin 21 (GPIO33)** · R del KY-016 |
| **LED G** | **JP1 pin 19 (GPIO32)** · G del KY-016 |
| **LED B** | **JP1 pin 9 (GPIO2)** · B del KY-016 |
| **altoparlante** | spina 2 pin nella presa **CN1** della JC (MX1.25 2P, amplificatore NS4150 a bordo) |
| **camera** | flat 15 pin nel connettore camera **J3** della JC (CSI, verso del flat da guardare sulla scheda) |
| non collegare | JP1 pin 10/12 (seriale verso la B), 11 (SYNC), 15 (WAKE): niente B in logger04 · pin 14 libero · GPIO 21-23, 26/27, 48, 53, 11 vietati (vedi PIN_logger03_JC.md) · connettore batteria della JC (IP5306) **non usato** · USB-C della JC solo per flash/prove al banco, **mai insieme all'MT3608** |

Le lettere R · G · B · − sul KY-016 cambiano fra lotti: leggi quelle stampate sul TUO modulo.

## Percorso del flat (nel case v15)
Dal dorso della camera verso il bordo antenna della JC, U attorno al bordo (1,5 mm), poi sul lato componenti 7 mm sopra il PCB
(sopra i JST) fino a J3. La culla del pacco e il pacco stanno 3 mm sopra il flat: non schiacciarlo montando la culla.

## Ordine di lavoro
1. **MT3608 da solo** sul pacco (con BMS e fusibile): trimmer a **5,1 V** a vuoto col tester. Solo dopo alla JC.
2. Partitore: prima di saldare il filo al pin 17 misura il nodo ADC: **≈ batteria × 0,25** (4,2 V → 1,04 V), mai sopra 3,3 V.
3. USB-C → HW-775: col caricatore attaccato il LED dell'HW-775 si accende.
4. IMU, LED, altoparlante, flat camera. Poi 5V SCHEDA.
5. Prova: pacco → saluto «Narmadé Har» → LED che respira (verde 3,6-4,2 V, arancione 3,4-3,6, rosso sotto) → stato dal Mac
   (IMU con campioni, batteria letta ≈ tensione del pacco, camera che registra) → fermo 2 min (col wifi: dopo lo scarico) →
   dorme → scossone → si sveglia.
