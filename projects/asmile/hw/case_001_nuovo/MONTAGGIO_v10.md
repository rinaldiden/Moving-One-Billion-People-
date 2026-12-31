# Case #001 v10: saldature e montaggio (31/12/2026)

Daniele, 31/12: «le cam le fisso al coperchio come faccio nei logger, ho il cavo che attacco al pi … controlla montaggio e immagina di
saldare tutti i componenti prima su raspi o cavi che salgono da sotto e poi montare nella giusta sequenza. verifica che tutto funzioni
e di riuscire con i cavi siliconici a girarti» (R222).

File: `stampa_v10/` contiene retro, fronte, piastrina GPS v2, STEP del guscio e dell'assieme, viste dell'interno `int_*.png`.
Script in `interni2/`: `comp_v3.py` (pezzi, fasci, cacciaviti), `guscio_v10.py`, `cavi_def.py` (percorsi e lunghezze), `chk_v10.py`.

## Cosa ho cambiato per poter montare tutto dal davanti
Il case si apre solo davanti, quindi ogni vite deve essere raggiungibile da lì.
- **IMU**: prima stava sul fondo con viti verticali, raggiungibili solo con un cacciavite da meno di 6 cm infilato sotto la scheda.
  Ora è in verticale davanti alla parete ad arco del canale (X −14..7, Z −19,5..−3), su 2 colonnine con inserto M2,5 e 2 appoggi.
  Le viti sono sul lato lungo opposto alle piazzole [V].
- **Piastrina GPS**: prima aveva bossoli verticali nel tetto e il cacciavite toccava il jack dell'Uno.
  Ora ha una linguetta dietro con 2 viti M2 orizzontali, dal davanti, in 2 bossoli attaccati a tetto e parete.
  È 0,5 mm più bassa, così la testa della vite va a battuta.
- **Colonnina della scheda di distribuzione in alto a destra**: da (40,5; 28) a (40,5; 21).
  Il cacciavite sbatteva sul bossolo della vite di chiusura del retro, e questo c'era già nel v8 e nel v9.
  **Il foro della scheda va spostato anche sulla scheda.**
- **LED**: da (80; 52) a (80; 45), così il PCB del KY-016 (15 × 19 [V]) non tocca la linguetta del GPS. Il foro vecchio è richiuso.
- **Cavo USB Pi–Uno fatto a mano**: con le spine stampate restano circa 20 mm fra spina e spina, e un cavo da 10–15 cm lì non gira.
  Usa spine da saldare senza guscio (con la guaina sui codini) e 4 fili da 100 mm, con D+ e D− attorcigliati.
- **Cicalino**: resta sul fondo a (65; 54). Si monta dopo l'Uno, perché copre una sua vite.
  I suoi fili vanno alla scheda dal ramo X 25, lontano da SDA/SCL: il 19/12 il cicalino aveva bloccato l'I2C.

## Verifiche fatte nel modello (chk_v10, tutto in Fusion)
- **0 urti** fra tutti i pezzi, guscio compreso.
- **Fasci di fili** disegnati come tubi del diametro vero del fascio (1,15 × √Σd²) toccano solo dove finiscono: pin, morsetti, spine, piazzole.
  Unica eccezione l'asola del camino, dove i fili stanno schiacciati in piano.
  Non toccano il coperchio quando si chiude. Il tronco passa sopra le colonnine di chiusura X ±41 e sopra il dentino di battuta (Z −31,8).
- **Cacciaviti**: 16 viti su 16 raggiungibili dal davanti nell'ordine sotto (stelo Ø4,5 per M2,5, Ø4 per M2, Ø3,5 per M3).
  Quelle che obbligano l'ordine:
  - le viti dell'Uno a (62,1; −24,1) e (60,9; 24,1) sono coperte dopo dal cicalino e dal GPS, quindi l'Uno va prima di loro;
  - l'IMU va prima della scheda di distribuzione.
- **Camino**: 27 fili, sezione 40 mm² su 115 mm² di asola = **34 %**. Si infilano uno alla volta, ma solo fili sciolti:
  se i cavi degli encoder hanno la guaina tonda, la guaina va tolta prima del camino.
- **Pieghe**: il punto più stretto è l'uscita dal camino, che curva in avanti sopra il bordo alto 13 mm. Lì c'è circa R 6 per il fascio.
  Va bene col siliconico da 26 e 22 AWG. Per questo il 48 V è da 22 AWG (assorbe meno di 1 A), non da 18.

## Saldature al banco (case già sul piantone, cavi della bici infilati nel camino)
0. Chiudi il retro sul piantone. Infila dal camino, uno alla volta, i cavi che salgono dalla bici e tirali fuori dal davanti per circa 25 cm:
   48 V, servo, encoder sterzo, encoder ruota, VESC sterzo, VESC BBS02, master.
   Il di più a fine montaggio torna giù nel canale.
1. **Scheda di distribuzione** completa: Pololu 5 V, INA219, driver del cicalino, morsetti; al secondo piano Pololu 6 V e shifter.
   Foro in alto a destra a (40,5; 21).
2. **IMU**: 4 fili da 80 mm (3V3, GND, SCL, SDA) al bus della scheda. Sono lunghi apposta: al passo B1 la scheda sta fuori a lato.
3. **Pi**: saldature sulle punte del pettine, con la guaina fino a 7 mm dalla punta. I gruppi sono PD, PG, PL e CP (tabella sotto).
   I fili escono in avanti e scendono subito verso il fondo, così la ventola resta libera.
4. **GPS** sulla piastrina con 2 fascette; poi saldi PG.
5. **KY-016**: saldi PL sui 4 pin.
6. **Cicalino**: 2 fili da 150 mm.
7. **Cavi della bici**:
   - ai morsetti: 48 V col fusibile 2 A sul +, servo, 5 V e GND dei 2 encoder;
   - segnali degli encoder su spine Dupont, con 2 fili nella stessa spina per SCLK, MISO e MOSI;
   - VESC sterzo, VESC BBS02 (con 100 Ω in serie su TX e RX, nella guaina) e master: saldati sul pettine del Pi (passo 3).
8. **Cavo USB fatto a mano**.

## Montaggio, sempre dal davanti e in questo ordine
1. **IMU** sulle 2 colonnine: 2 viti M2,5 × 6. Il polpo resta fuori, con la scheda a lato a destra.
2. **Pi**: 4 viti M2,5. Mentre avviti quella in basso a destra (−51; −24,5) tieni il fascio in basso e in avanti.
3. **Uno**: 4 viti M3, cacciavite con stelo da 3–3,5 mm. Va **prima** di cicalino e GPS.
4. **Cavo USB**: la A nella porta alta della pila USB bassa del Pi, la B nell'Uno.
5. **Scheda di distribuzione**: 4 viti M2; i fili dell'IMU si piegano dietro.
6. **Piastrina GPS**: 2 viti M2 × 6 dal davanti nella linguetta.
7. **LED** nella sede del tetto, con una goccia di colla a caldo (come nel logger).
8. **Cicalino** nella sede sul fondo, col foro del suono verso il basso, e colla.
9. **Spine encoder nell'Uno**: D13 SCLK, D12 MISO, D11 CS sterzo, D10 CS ruota, D2 MOSI.
10. **Posa dei fili**:
    - il tronco corre sul fondo davanti al Pi (Y 58..67, Z −31..−23) e fa la gobba sopra le colonnine a X ±41;
    - due rami salgono alla scheda: a X −5 dal Pi e a X 25 dalla bici e dal cicalino;
    - la salita del GPS è a X 44, quella del LED a X 80.
    Poi rispingi giù dal camino il cavo della bici che avanza.
11. **Coperchio**: le camere sono già fissate, come nei logger. Infili i flat nel Pi e chiudi con le 8 viti.

## Fili, uno per uno
Taglio = percorso × 1,15 + 40 mm per guaina e saldature. L'IMU ha 80 mm per la manovra.
Pettine del Pi: pin 1 a X −104,1 (lontano dalle USB); i pin dispari sono nella fila interna.

**Pi → scheda di distribuzione**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 2 5V | pin 2 | scheda distribuzione | 20 | 210 |
| pin 4 5V | pin 4 | scheda distribuzione | 20 | 210 |
| pin 6 GND | pin 6 | scheda distribuzione | 20 | 210 |
| pin 34 GND | pin 34 | scheda distribuzione | 20 | 210 |
| pin 1 3V3 | pin 1 | scheda distribuzione | 26 | 210 |
| pin 3 SDA | pin 3 | scheda distribuzione | 26 | 210 |
| pin 5 SCL | pin 5 | scheda distribuzione | 26 | 210 |
| pin 7 GPIO4 cicalino | pin 7 | scheda distribuzione | 26 | 210 |
| pin 32 GPIO12 servo | pin 32 | scheda distribuzione | 26 | 210 |

**Pi → GPS**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 17 3V3 | pin 17 | GPS | 26 | 260 |
| pin 20 GND | pin 20 | GPS | 26 | 260 |
| pin 21 GPIO9 RX <- TX GPS | pin 21 | GPS | 26 | 260 |
| pin 24 GPIO8 TX -> RX GPS | pin 24 | GPS | 26 | 260 |

**Pi → LED KY-016**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 15 GPIO22 R | pin 15 | LED KY-016 | 26 | 330 |
| pin 16 GPIO23 G | pin 16 | LED KY-016 | 26 | 330 |
| pin 18 GPIO24 B | pin 18 | LED KY-016 | 26 | 330 |
| pin 25 GND | pin 25 | LED KY-016 | 26 | 330 |

**Pi → cavi della bici (salgono dal camino)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| pin 8 GPIO14 TX | pin 8 | VESC sterzo RX (sale da sotto) | 26 | 230 |
| pin 10 GPIO15 RX | pin 10 | VESC sterzo TX (sale da sotto) | 26 | 230 |
| pin 9 GND | pin 9 | VESC sterzo GND (sale da sotto) | 26 | 230 |
| pin 11 GPIO17 | pin 11 | master contatto (sale da sotto) | 26 | 230 |
| pin 14 GND | pin 14 | master contatto (sale da sotto) | 26 | 230 |
| pin 13 GPIO27 | pin 13 | master LED anello + (sale da sotto) | 26 | 230 |
| pin 39 GND | pin 39 | master LED anello - (sale da sotto) | 26 | 230 |
| pin 27 GPIO0 TX1 | pin 27 | VESC BBS02 RX (sale da sotto) | 26 | 230 |
| pin 28 GPIO1 RX1 | pin 28 | VESC BBS02 TX (sale da sotto) | 26 | 230 |
| pin 30 GND | pin 30 | VESC BBS02 GND (sale da sotto) | 26 | 230 |

**camino → morsetti della scheda**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| 48V + (dopo fusibile 2 A) | camino | scheda distribuzione | 22 | 140 |
| 48V - | camino | scheda distribuzione | 22 | 140 |
| servo +6V | camino | scheda distribuzione | 22 | 140 |
| servo GND | camino | scheda distribuzione | 22 | 140 |
| servo segnale | camino | scheda distribuzione | 26 | 140 |
| AMT22 sterzo 5V | camino | scheda distribuzione | 26 | 140 |
| AMT22 sterzo GND | camino | scheda distribuzione | 26 | 140 |
| AMT22 ruota 5V | camino | scheda distribuzione | 26 | 140 |
| AMT22 ruota GND | camino | scheda distribuzione | 26 | 140 |

**camino → Uno (spine Dupont)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| AMT22 sterzo SCLK | camino | Uno D13 | 26 | 190 |
| AMT22 ruota SCLK | camino | Uno D13 | 26 | 190 |
| AMT22 sterzo MISO | camino | Uno D12 | 26 | 190 |
| AMT22 ruota MISO | camino | Uno D12 | 26 | 190 |
| AMT22 sterzo CS | camino | Uno D11 | 26 | 190 |
| AMT22 ruota CS | camino | Uno D10 | 26 | 190 |

**camino → Uno D2**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| AMT22 sterzo MOSI | camino | Uno D2 | 26 | 220 |
| AMT22 ruota MOSI | camino | Uno D2 | 26 | 220 |

**IMU → scheda (bus I2C)**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| IMU VCC 3V3 | IMU | scheda distribuzione | 26 | 80 |
| IMU GND | IMU | scheda distribuzione | 26 | 80 |
| IMU SCL | IMU | scheda distribuzione | 26 | 80 |
| IMU SDA | IMU | scheda distribuzione | 26 | 80 |

**cicalino → scheda**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| cicalino + (5V) | cicalino | scheda distribuzione | 26 | 150 |
| cicalino - (collettore 2N2222) | cicalino | scheda distribuzione | 26 | 150 |

**cavo USB fatto a mano**

| filo | da | a | AWG | taglio mm |
|---|---|---|---|---|
| USB D+ | Pi USB-A | Uno USB-B | 26 | 100 |
| USB D- | Pi USB-A | Uno USB-B | 26 | 100 |
| USB VBUS | Pi USB-A | Uno USB-B | 26 | 100 |
| USB GND | Pi USB-A | Uno USB-B | 26 | 100 |

Totale: 54 fili; 20 AWG 0.8 m, 22 AWG 0.6 m, 26 AWG 9.0 m.

## Funziona? (conti elettrici)
- **5 V**: Pi 5 fino a circa 3 A di punta, più Uno, encoder, GPS, IMU e LED. Il Pololu D42V55F5 dà 5,5 A e arriva ai pin 2/4 con 2 fili da 20 AWG.
  Le USB del Pi restano a 600 mA (alimentato dai pin): all'Uno bastano circa 50 mA.
- **3V3 del Pi** (pin 1 e 17): GPS circa 30 mA, IMU 4 mA, INA219 1 mA, lato basso dello shifter. È molto sotto quello che regge.
- **I2C**: Pi → scheda circa 20 cm, scheda → IMU 8 cm. IMU (0x68) e INA219 (0x40) non litigano sull'indirizzo.
- **LED KY-016** su GPIO22/23/24 con le sue resistenze da 150 Ω, come nel logger: il rosso a circa 9 mA, verde e blu più deboli.
- **Anello LED del master** su GPIO27: serve la resistenza giusta per il pulsante vero [V]. Se l'anello è a 5 V o più, va pilotato con un transistor.
- **Pin usati**: tutti gli 8 GND del pettine. Restano liberi 12, 19, 22, 23, 26, 29, 31, 33, 35–38, 40.

## Da misurare a mano [V]
- GY-521: fori e piazzole.
- KY-016: misure.
- Modulo GPS: misure e posizione dei pin.
- Scheda di distribuzione: misure.
- Quale pila USB del Pi è USB 2.
- Diametro dei cavi degli encoder.

## Software (prima di usare l'IMU)
L'IMU ora è in verticale con il chip verso il davanti della bici, quindi l'asse avanti dovrebbe essere la z del chip [V].
Vanno rifatti mappa degli assi e zero in `config/imu_montaggio_001.json`, con le 6 posizioni e la frenata della ruota.
Il LED di stato e l'anello del master non hanno ancora un servizio su #001: va scritto.
