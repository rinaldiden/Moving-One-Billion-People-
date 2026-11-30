# Case logger v8 sulla JC-ESP32P4-M3-DEV

> **AGGIORNAMENTO 30/11/2026 — DISEGNATA in Fusion** (componenti «case HW3 v8» + «ingombri HW3 v8», documento
> «case logger HW3 (2x ESP32-P4)», NON salvato: lo salva Daniele). Dettaglio, ordine di stampa e viti:
> `~/progetti/doppio/fusion/progetti/case-logger-hw3/STAMPA_v8.md`; STL in `stl_v8/`; controlli a zero in `controlli_v8_esito.txt`.
>
> | | v7 | v8 disegnata | bozza 28/11 |
> |---|---|---|---|
> | scatola senza flangia | 203 × 64,3 × 52 | **205,7 × 69,4 × 49,5** | 213 × 70,3 × 52 |
> | con flangia | 221,2 | **223,9** | 231,2 |
> | O-ring coperchio | 164 × 2 | **169 × 2** | 175 × 2 |
>
> Più corta della bozza perché con la B girata la RJ45 di una sta davanti alle USB-C dell'altra (94,7 + 93 + 3 di aria),
> la U del flat è a pieghe strette (5 mm) e il foro sotto il flat resta senza colonnina. Due JC (una per camera), come qui sotto.
> **IPOTESI da verificare con la scheda in mano prima di stampare**: posizione e altezza della RJ45, posizione di J2
> (camera) e verso d'ingresso del flat, altezze dei componenti (tutto dalla foto quotata del venditore, niente CAD).
> Servono flat da 150 mm, distanziali 9,0 e viti M2×16 per il supporto A.

---


Richiesta di Daniele (28/11): «Rifai con Asmile/capo il case del logger v8 sull'ingombro della scheda JC-ESP32P4-M3-DEV.
Dimensioni totali 62x93, dal CAD. Vai che rifacciamo il case definitivo su queste.»

Base: case HW3 v7 (`~/progetti/doppio/fusion/progetti/case-logger-hw3/STAMPA_v7.md`, interasse 150, viti M2.5 esterne,
aggancio basso). La v8 tiene la v7 e cambia solo quello che la scheda nuova obbliga a cambiare.
Calcolo: `~/progetti/doppio/fusion/progetti/case-logger-hw3/dimensioni_v8.py` (gira senza Fusion, riprende i numeri della v7).

## 1. Cosa cambia con la scheda nuova

| | v7 (Waveshare ESP32-P4-Module-DEV-KIT) | v8 (Guition JC-ESP32P4-M3-DEV) |
|---|---|---|
| ingombro scheda | 88 × 56 (PCB 85 × 56 + USB-A/RJ45 sporgenti) | **93 × 62** totale (CAD di Daniele; CNX Software scrive 92 × 62) |
| due schede in fila + 6 mm | 182 | **192** |
| interno (lungo × alto) | 198 × 59,3 | **208 × 65,3** |
| scatola senza flangia (lungo × alto × profondo) | 203 × 64,3 × 52 | **213 × 70,3 × 52** (profondo provvisorio, vedi §3) |
| con flangia | 221,2 × 82,5 | **231,2 × 88,5** |
| O-ring coperchio | 164 × 2 NBR 70 | **175 × 2** NBR 70 (stiramento 0,6 %; 174 × 2 va bene, 1,1 % come la v7) |
| viti coperchio | 12 × M2.5×6 su inserti M2.5×4 | **12 × M2.5×6**, uguali (passo sul lato lungo 74,7 invece di 71,3) |
| camere | interasse 150, davanti alle P4, girate 180° | **uguale**: centro a Z −150, la scatola cresce 5 mm per parte |

Come cresce: **in lunghezza 5 mm per parte** (le camere restano a ±75 dal centro, quindi la calibrazione v7 non si sposta
per colpa del case) e **in altezza 6 mm verso l'alto**: fondo, nicchia USB-C, asola bassa e sella dell'aggancio restano
dove sono, il coperchio si allunga in su di 6 mm.

Sempre due schede: la P4 ha **un solo ricevitore CSI** (la porta DSI trasmette, non riceve: già scritto il 17/11 in
`agents/TODO_capo.md`), quindi una JC per camera come in logger02.

## 2. Cosa la JC può togliere (da verificare sul suo schema, NON deciso)

Dalle schede tecniche pubbliche (CNX Software 18/07/2025, ESPHome) la JC ha a bordo cose che nella v7 sono moduli a parte:

| sulla JC | nella v7 c'è | se confermato |
|---|---|---|
| connettore Li-ion + interruttore («Lithium battery interface & switch») | HW-775 + MT3608 + presa USB-C a pannello | fuori 2-3 moduli e la loro saldatura; resta da capire **quanta corrente carica** (2P 18650 = 5-7 Ah) e se dà i 5 V alla B |
| uscita altoparlante 8 Ω 2 W (ES8311 + amplificatore) | altoparlante sulla SPK della Waveshare | uguale, cambia solo il connettore |
| microfono a bordo | — | gratis |
| I2C e UART su connettori MX1.25 | IMU saldata a filo sul pettine | IMU con cavetto, niente saldatura |
| pettine 26 pin 2,54 | pettine 40 pin | **i pin cambiano: `PIN_logger002.md` e il firmware vanno rifatti per la JC** |
| RJ45 (CNX) | RJ45 sulla Waveshare | non serve al logger: se è sul bordo del pacco, decide la profondità |

Se la carica a bordo regge il pacco, la zona davanti alle P4 si libera (caricatore e step-up via) e la v8 può
accorciarsi ancora in profondità. Non lo do per buono finché non vedo lo schema: è il punto 1 da firmare.

## 3. Cosa serve dal CAD della scheda (per disegnare, non per decidere)

Il CAD da cui hai preso 62 × 93 non l'ho trovato: non è sul Mac (Downloads, Desktop, Documents, progetti) né fra i
documenti aperti in Fusion, e la ricerca nell'hub va in timeout. **Mandamelo su Telegram (STEP) o dimmi il nome del
file Fusion** e parto. Da lì leggo da solo:

1. i 4 fori (diametro, posizione dal bordo) → colonnine M2 con inserto, come v7;
2. il connettore camera (tipo, passo, posizione, verso del flat) → percorso flat e lunghezza (in v7 ~104 mm);
3. altezza dei componenti alti (RJ45, USB, connettore batteria, altoparlante) e su quale bordo → **profondità vera**
   della scatola e posto del pacco (in v7 il pacco sta 2 mm sopra RJ45/USB-A);
4. dove sono pettine, interruttore, BOOT/EN, LED di accensione → finestre o tasti passanti se servono;
5. lato dell'antenna ceramica → niente fili né metallo sopra;
6. sotto la scheda: altezza delle saldature → aria per i fili sotto (in v7 6 mm).

## 4. Come la disegno (quando c'è il CAD)

Stessa catena della v7, versioni nuove, la v7 resta spenta e non toccata: `hw3v8_lib.py` → `geom_v8.py` →
`raccordi_v8.py` → `controlli_v8.py` (urti ingombri↔pezzi, viti, flat ≥ 3 mm d'aria, pacco ≥ 2 mm, inserti parete
1,6, punte visiera raccordate r8, campo visivo libero) → foto → STL → `STAMPA_v8.md` con l'ordine di stampa e la lista
viti/O-ring (carrello preparato, non comprato). Componenti «case logger v8» e «ingombri v8» nel documento
«case logger HW3 (2x ESP32-P4)», **non salvato: lo salvi tu**. Attacco camere, visiera r8, aggancio basso, asole
fascette e tacche: copiati dalla v7.

## Da firmare (Daniele)

- **D-CASE-v8-1**: la v8 cresce come al §1 (lungo +5 per parte, alto +6 verso l'alto, camere ferme a interasse 150).
- **D-CASE-v8-2**: due JC (una per camera) come logger02, non una sola.
- **Q**: la carica del pacco la fa la JC (via HW-775/MT3608/presa a pannello) o restano i moduli della v7?
- **Q**: il CAD della scheda (STEP o nome file Fusion).

Fonti: [CNX Software, 18/07/2025](https://www.cnx-software.com/2025/07/18/14-development-board-features-guition-esp32-p4-esp32-c6-module/),
[ESPHome devices](https://devices.esphome.io/devices/guition-esp32-p4-m3-dev/). Dimensione che vale: quella del CAD di Daniele.
