# Sterzo #001: encoder sulla 1:5, cablaggio e prova con Daniele (preparato il 09/12)

Montaggio nuovo (deciso da Daniele il 07-08/12):
- catena: motore → riduzione 1:5 → puleggia da 20 denti → cinghia → puleggia da 45 denti sul piantone. In totale 1:11,25.
- l'unico AMT22 passa dal piantone all'albero della 20 denti. Sul manubrio non resta nessun encoder.
- angolo del manubrio = angolo dell'encoder / 2,25.
- corsa del manubrio circa 100°, cioè circa 225° di encoder, sotto un giro.

Il software è pronto sul Mac. Sul Pi **non c'è ancora niente**. **Ogni passo che muove il motore richiede la domanda "sei alla bici?" e il "vai" scritto da Daniele.**

## Cablaggio AMT22 ↔ Pi 5 (SPI1, già attivo su #001)

Il bus SPI1 è già acceso su #001: `dtoverlay=spi1-2cs,cs1_pin=16` (fleet/001/boot_config.txt del 07/12). Il dispositivo è `/dev/spidev1.0` con CE0 su GPIO18. Quindi:
- niente modifiche a config.txt;
- niente riavvio.

SPI0 non si può usare, per due motivi:
- i suoi piedini GPIO8 e GPIO9 sono presi da UART3 (GPS);
- SPI0 non è attivo.

Pinout del Pi verificato su raspberrypi.com/documentation (tabella del pettine a 40 pin). Pinout del connettore AMT22 dal datasheet Same Sky, pagina 5.

Contatto per contatto. Per ogni piedino trovi tutto quello che ci arriva.

| Dove | Piedino | Cosa ci va | Note |
|---|---|---|---|
| **AMT22 pin 1** | +5 V | filo → **Pi pin 4 (5V)** | Vdd 3,8–5,5 V, 16 mA. Il pin 2 del Pi di solito porta già l'alimentazione (nodo A): uso il **4**. Se il 4 è occupato va bene anche il 2. |
| **AMT22 pin 2** | SCLK | filo → **Pi pin 40 (GPIO21, SPI1 SCLK)** | |
| **AMT22 pin 3** | MOSI | filo → **Pi pin 38 (GPIO20, SPI1 MOSI)** | Serve per il set-zero (0x00 0x70). |
| **AMT22 pin 4** | GND | filo → **Pi pin 39 (GND)** | Qualunque GND va bene: 6, 9, 14, 20, 25, 30, 34, 39. |
| **AMT22 pin 5** | MISO | **resistenza 1 kΩ in serie** → **Pi pin 35 (GPIO19, SPI1 MISO)** | Vedi "Tensioni" qui sotto. |
| **AMT22 pin 6** | CS | filo → **Pi pin 12 (GPIO18, SPI1 CE0)** | |
| **Pi pin 4** | 5V | ← AMT22 pin 1 | |
| **Pi pin 12** | GPIO18 / CE0 | ← AMT22 pin 6 | |
| **Pi pin 35** | GPIO19 / MISO | ← 1 kΩ ← AMT22 pin 5 | GPIO19 deve restare libero: il vecchio TODO "power sense su GPIO19" **non si fa** (resta su GPIO26). |
| **Pi pin 38** | GPIO20 / MOSI | ← AMT22 pin 3 | |
| **Pi pin 39** | GND | ← AMT22 pin 4 | |
| **Pi pin 40** | GPIO21 / SCLK | ← AMT22 pin 2 | |
| **Resistenza 1 kΩ** | capo A | AMT22 pin 5 (MISO) | |
| **Resistenza 1 kΩ** | capo B | Pi pin 35 | |

Colori del cavo ufficiale AMT-06C-1-036, nell'ordine dei pin 1→6: bianco/verde, blu/bianco, bianco/blu, verde/bianco, arancio/bianco, bianco/arancio. **Lo switch sotto l'encoder va su RUN (a destra) prima di dare corrente.**

Cosa resta collegato e cosa no:
- GPIO16 (CE1 dell'overlay) resta libero.
- GPIO17 (master switch) non è toccato dall'overlay, perché il CE1 è spostato su GPIO16.
- Il ponte Arduino resta collegato per la **ruota**. Il CS dello sterzo dell'Arduino (D11) rimane scollegato. Lo sketch leggerà -1 per lo sterzo e girerà un po' più lento, ma la ruota funziona.

### Tensioni (datasheet AMT22, pagina 1)

| Lato | Cosa dice il datasheet | Cosa vuol dire per noi |
|---|---|---|
| Alimentazione | 3,8–5,5 V | Va a **5 V**, non a 3,3 V. |
| Ingressi dell'AMT22 (SCLK, MOSI, CS) | alto ≥ 2,0 V | I 3,3 V del Pi bastano. |
| Uscita MISO | alto **3,3 V tipico** | È compatibile col Pi. I GPIO del Pi lavorano a 3,3 V e **non tollerano i 5 V** (documentazione Raspberry Pi). |

**Il traslatore di livello non serve.** Il datasheet però non dà un massimo per l'uscita, quindi metto **1 kΩ in serie sul MISO**. Se un giorno uscissero 5 V, nel Pi entrerebbe al massimo circa 1,4 mA, senza danni. A 500 kHz la resistenza non disturba.

Prima di collegare il MISO, se si vuole, si può misurare col tester fra il pin 5 e GND con l'encoder alimentato: deve essere ≤ 3,4 V.

## Protocollo della prova, passo per passo

Comandi da `~/wip/Moving-One-Billion-People-/projects/asmile/pi/steering` sul Pi.

| # | Passo | Chi | Motore? |
|---|---|---|---|
| 0 | Deploy dei file nuovi sul Pi: solo copia, nessun servizio abilitato. Poi `touch /data/sterzo_encoder_spi_001` e `sudo systemctl restart usb_encoder_bridge`: da qui il ponte scrive solo la ruota. | asmile-deploy, col via di Daniele | no |
| 1 | **Montaggio a mano.** AMT22 sull'albero della 20 denti, switch su RUN, cavo come nella tabella sopra, cinghia tesa. | Daniele | no |
| 2 | **Prima lettura, con le camere accese:** `python3 amt22_spi_sterzo.py prova`. Deve dare circa 0% di checkbit sbagliati, valori multipli di 4 (encoder a 12 bit) e frequenza sopra 1000 Hz. Gira il manubrio a mano e rilancia: i valori devono cambiare. | Daniele gira, io leggo | no |
| 3 | **Set-zero fuori corsa.** (a) Manubrio spinto a mano a **fine corsa SINISTRA** e tenuto fermo, poi `python3 amt22_set_zero_sterzo.py` e si scrive `ZERO`. (b) Prima di allentare: con la cinghia tesa porta il manubrio verso destra e guarda **in che verso gira la puleggia da 20 denti**. Riporta il manubrio a fine corsa SX. (c) Allenta la cinghia e tieni fermo il manubrio. Gira la puleggia da 20 denti di **4 denti (72°)** nel verso visto in (b) e ritendi la cinghia. Così lo zero sta 72° di encoder fuori dalla corsa, e la corsa (~225°) finisce ~63° prima del salto dall'altra parte. | Daniele | no |
| 4 | **Lettura a mano senza motore.** Terminale 1: `python3 amt22_spi_sterzo.py daemon`. All'inizio scrive "POSIZIONE NON OK: calib non valida", ed è normale. Terminale 2: `python3 amt22_spi_sterzo.py leggi`. Porta il manubrio da un finecorsa all'altro: il raw cambia con continuità **senza mai passare da 16383 a 0**. Segnare **da che parte SALE il raw** (DX o SX). | Daniele gira, io segno | no |
| 5 | **Centro e finecorsa spinti a mano:** `python3 calibrate_steering_limits.py`. Le fasi sono dritto → tutto SX → tutto DX → dritto. Scrive `/data/steering_limits_asmile-001.json` con `rapporto_encoder_manubrio` 2,25 e i gradi di manubrio, e stampa l'epoca da copiare. Rifiuta se la corsa attraversa il salto. Ci si aspetta circa ±50° di manubrio e circa 10.200 count in tutto. | Daniele gira | no |
| 6 | **Scrittura dell'epoca.** Nel repo, epoca "08/12 encoder su 1:5": `dal` = ora vera del montaggio (e lo stesso valore come `al` dell'epoca precedente), poi `centro`, `dx_max`, `sx_max`, `sale_verso`, `ripetibilita_centro_deg`. Commit e copia sul Pi. Controllo: `python3 -c "import sterzo_calib as SC; print(SC.calib_bordo('asmile-001')['epoca'])"` non deve rifiutare. | io sul Mac, Daniele guarda | no |
| 7 | **Ultima posizione.** Riavvia il daemon da fermo. Scrive "NON OK: nessuna posizione salvata", ed è normale la prima volta. Daniele guarda il manubrio, poi `python3 sterzo_posizione.py conferma` e scrive `confermo`. | Daniele | no |
| 8 | **Micro-impulso per il verso del motore.** Prima chiedo "sei alla bici?". Poi `python3 impulso_verso_001.py --i 3`: 3 A per al massimo 60 ms verso il centro, si ferma dopo 2°, e Daniele scrive `vai`. Deve dire **TORNA**. Se il manubrio non si muove: si rilancia a mano con `--i 4`, poi 5, poi 6 (tetto), ogni volta con un nuovo "vai". Se dice NON TORNA ci fermiamo e si corregge l'epoca insieme. | Daniele alla bici + vai | **sì** |
| 9 | **sterzo_fluido.** Si decide `--scala` (vedi sotto). Prima `python3 sterzo_fluido_001.py vai --target <centro> --vel 5 --scala X --dry-run`. Poi lo stesso senza `--dry-run`, partendo da circa 10° dal centro, ogni volta con "sei alla bici?" e "vai". Poi `--vel 10`, poi 15. Log in `/data/logging/vesc/`. | Daniele alla bici + vai | **sì** |
| 10 | **Dopo la prova.** Servizio `encoder_spi_sterzo.service` abilitato. Nel sensor_hub che gira sul Pi (che è la patch del 24/11) va messa la stessa riga `steer_spi()` del repo. Va rimisurato il numero di giri elettrici per giro (tach contro encoder) e il dritto vero dai primi giri. | asmile-deploy col via | no |

Se qualcosa non torna, a qualunque passo: ci si ferma e si guarda insieme. Nessun parametro si ritocca da solo.

## Cosa resta da decidere con Daniele

1. **`--scala` di sterzo_fluido.** Con 1:11,25 la stessa corrente dà al manubrio 2,25 volte la coppia del 09/11 (quando era 1:5 diretto). Le scelte sono due:
   - `--scala 1`: i guadagni del 09/11 com'erano, quindi sterzo 2,25 volte più rigido;
   - `--scala 0.444`: i guadagni ridivisi per 2,25, cioè lo stesso comportamento al manubrio del 09/11.

   Sulla 1:5 lo script rifiuta finché `--scala` non viene scritto a mano. I tetti di corrente (`--imax`) non sono toccati.
2. **Soglia del ricontrollo all'avvio:** oggi è 5° di manubrio (`SOGLIA_GRADI` in sterzo_posizione.py). Se Daniele gira spesso il manubrio a Pi spento, ogni volta servirà "conferma".
3. **4 denti di spostamento** al passo 3. Con una corsa vera diversa da 225° si può scegliere 3 o 5 denti. calib_bordo rifiuta se un finecorsa resta a meno di 20° di encoder dal salto.
4. **Corrente del micro-impulso:** si parte da 3 A, con un tetto di 6 A.
5. **Sigla dell'encoder sull'etichetta.** I valori multipli di 4 fanno pensare a un AMT222**A** (12 bit, single-turn), che ha il set-zero. Se fosse una versione multi-turn (C/D) il set-zero non esiste e lo script lo segnala ("zero NON confermato").
