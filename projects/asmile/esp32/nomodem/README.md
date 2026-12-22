# NoModem in casa — BOZZA da firmare (21/12/2026)

Richiesta di Daniele (21/12): «Prepara il firmware per provarlo su un ESP32-P4, la stessa versione di quelli che ho
usato per il logger3 e il logger4. Domani lo flashiamo, lo voglio usare come test qui in casa.»
Fonte: https://github.com/jonathanmuller/NoModem (letto al commit `bb4ea1a8d78e`, 21/12/2026 21:29), AGPL-3.0.

## Cos'è NoModem
LTE su un ESP32 **senza modem e senza SIM**: la radio Wi-Fi del chip fa da radio software (SDR, da esp-sdr), sopra
c'è lo stack LTE (pezzi di srsRAN) e una SoftSIM. Due firmware:
- **`apps/cell_scan`** — solo ricezione: elenca le celle LTE che la scheda sente (banda, PCI, operatore, segnale) e
  misura il quarzo della scheda. Niente SIM, niente laboratorio. Il build controlla l'immagine e si ferma se dentro
  c'è codice di trasmissione (`no_tx.cmake`).
- `apps/lte_sockets` — si collega e trasmette: **solo in laboratorio, su una cella di prova autorizzata**.
  Trasmettere sulle frequenze LTE degli operatori senza licenza è vietato. In casa: no.

## Il punto: sul P4 delle JC non può girare
Le schede di logger03/logger04 sono **Guition JC-ESP32P4-M3-DEV, ESP32-P4 rev v1.3** (`logger/hw3/FIRMWARE_JC_VERIFICA.md`).
- **L'ESP32-P4 non ha radio.** Il Wi-Fi delle JC lo fa l'ESP32-C6 accanto, via SDIO (esp_hosted).
- NoModem scrive **direttamente sui registri della banda base Wi-Fi dell'ESP32-S3** (`components/esp_sdr/src/esp_sdr_priv.h`:
  `DUMP_CTRL_REG 0x60033d5c`, `DAC_TRIG_REG 0x60033d64`, `AGC_FORCE_REG 0x6001c02c`, più `librftest` di Espressif)
  e fissa `CONFIG_IDF_TARGET="esp32s3"` (`components/lte_netif/sdkconfig.lte`). Il README: «Any ESP32-S3 should do»,
  nessun altro chip.
- **Il C6 della JC neanche**: radio diversa, registri diversi, nessun porting esistente; e sul C6 gira il firmware
  esp_hosted che dà il Wi-Fi al logger: toccarlo vuol dire rompere il logger. Portare esp-sdr sul C6 è ricerca
  (registri non documentati), non un flash di domani.

Quindi la prova di domani si fa su un **ESP32-S3**, non su una scheda dei logger.

## Proposta (da firmare)
1. **Comprare un ESP32-S3 DevKitC-1** (WROOM, ≥ 4 MB flash; meglio la versione **-1U** con connettore per antenna
   esterna: in casa sente più celle). Costo ~10-15 €, Amazon in un giorno. Non l'ho comprato: serve il tuo ok sul
   totale (skill `compra-miglior-prezzo`). Se in casa c'è già un ESP32-S3 qualunque, va bene quello.
2. **Firmware: solo `cell_scan` (ricezione).** Lo prepara `prepara.sh`, che rifiuta di costruire altro.
3. **Prova in casa**: `scan 1` (~1,5 min), poi `scan` (~7 min), `lock <MHz>` sulla cella più forte, `xtal`.
   Esito da scrivere qui sotto (le celle dicono dove sei: niente PCI/TAC/operatore fuori da questo file privato).

## Come si fa (domani)
```sh
cd projects/asmile/esp32/nomodem
bash prepara.sh            # 1a volta ~20-30 min: ESP-IDF v6.1.1 a parte + NoModem al commit fissato + build
bash prepara.sh --uart     # se la scheda ha solo USB-UART (CH343/CP2102) e non l'USB nativo dell'S3
bash flasha.sh             # controlla che il chip sia un ESP32-S3, poi flash + monitor
bash prova_guardie.sh      # le guardie fanno quello che dicono (niente rete, niente scheda)
```
Poi al prompt `lte>`: `selftest`, `scan 1`, `scan`, `lock 2140.0` (o la frequenza trovata), `xtal`. Uscita dal monitor: `Ctrl+]`.

Dove va la roba (fuori da git): ESP-IDF in `~/esp/esp-idf-611` (la 5.5.6 dei logger **non si tocca**), NoModem in
`~/esp/nomodem`, build in `~/esp/nomodem/apps/cell_scan/build`. Il codice AGPL non entra nel repo.

## Guardie (struttura, non regole scritte)
- `prepara.sh` costruisce **solo** `apps/cell_scan`; si ferma se trova `LTE_SOCKETS_LAB` nell'ambiente.
  Il build di NoModem ricontrolla da sé (`no_tx.cmake`): niente simboli `esp_sdr_dac_*`/`esp_sdr_tx_*`.
- `flasha.sh` legge il chip con esptool **prima** di scrivere: se non è un ESP32-S3 si ferma. Una JC dei logger
  (ESP32-P4) attaccata per sbaglio non viene toccata.
- Il commit di NoModem è fissato (`NOMODEM_COMMIT` in `prepara.sh`): domani si flasha quello letto oggi.

## Cosa può dare ad Asmile (dopo, se la prova va)
Oggi solo curiosità tecnica in casa. Spunto per dopo, da non inseguire ora: un S3 da pochi euro che sente le celle
LTE è un sensore di copertura per i giri dei logger (dove c'è rete per lo scarico). La connessione vera (SoftSIM,
`lte_sockets`) resta da laboratorio finché trasmettere non è autorizzato.

## 22/12 — strada vera sulla JC: il C6, con esp-sdr (non NoModem)
Daniele (22/12): «giura sicuro sulla versione dei nostri logger 3 e 4 con BLE e wifi 5 o 6. Vai a verificare spec e fallo
e sistema firmware ad hoc». Verificato: BLE 5 e Wi-Fi 6 delle JC li fa l'**ESP32-C6** (il P4 non ha radio, esp-sdr lo
segna «no radio»). NoModem resta solo S3, ma **esp-sdr** (ESPARGOS, GPL-3.0, la base da cui NoModem è nato) gira sul C6:
Adafruit lo usa proprio sul C6 coprocessore di una scheda P4 (Metro ESP32-P4). Fonti: README e `docs/rx-controls.md` di
https://github.com/ESPARGOS/esp-sdr (commit `3ab3b65`), https://learn.adafruit.com/esp-sdr-on-metro-esp32-p4.

Cosa sa fare il C6 (misure di esp-sdr): PLL agganciato ~1950-2850 MHz → **banda 1 (2110-2170) e banda 7 (2620-2690) sì,
banda 3 (1800) no**; 16 MS/s, raffiche da 16380 campioni (~1 ms) con buchi, niente flusso continuo su UART; solo ricezione.
NoModem vuole il flusso continuo e lo stack LTE sul chip: sul C6 non sta. Quindi il pezzo «ad hoc» è sul Mac:
`c6/lte_c6.py` prende le raffiche e ci cerca i sincronismi LTE (PSS → N_ID_2, SSS → N_ID_1) su tutta la griglia a 100 kHz:
esce frequenza e PCI delle celle. `--prova` lo controlla senza scheda (cella sintetica trovata fino a ~-3 dB SNR, niente
celle nel solo rumore).

Il C6 si raggiunge dal pettine **JP1** della JC (`logger/hw3/PIN_logger03_JC.md`): pin 20 C6_U0RXD, 22 C6_U0TXD,
24 C6_IO9 (boot), 26 C6_CHIP_PU (reset). Serve un **adattatore USB-UART 3,3 V** (CP2102/CH340/FTDI): il CH340 della JC parla
col P4, non col C6.

```sh
cd projects/asmile/esp32/nomodem/c6
bash prepara_c6.sh                        # fatto il 22/12: IDF al commit di esp-sdr in ~/esp/esp-idf-sdr, build in ~/esp/esp-sdr/build-c6
# fili: adattatore TX→pin 20, RX→pin 22, GND→pin 5; JC alimentata dal suo USB-C; P4 tenuto in boot (BOOT+RST) così non resetta il C6
# C6 in boot: pin 24 a GND, tocca pin 26 a GND e stacca
PORTA=/dev/cu.usbserial-XXXX bash flasha_c6.sh   # 1) copia intera della flash del C6 in ~/esp/c6_copie/ 2) solo dopo, esp-sdr
# stacca pin 24, tocca pin 26 (riavvio)
~/esp/lte-venv/bin/python lte_c6.py --porta /dev/cu.usbserial-XXXX --banda 1   # poi --banda 7
PORTA=/dev/cu.usbserial-XXXX bash ripristina_c6.sh   # C6 come prima: torna esp_hosted, Wi-Fi e BLE del logger
```
Guardie: `flasha_c6.sh` scrive solo se risponde un ESP32-C6 (un P4 o una porta muta → stop) e solo dopo una copia intera
verificata della sua flash; `ripristina_c6.sh` rimette quella copia byte per byte (riserva: `c6_esp_hosted_2.13.1.bin`
via `/c6_ota`). Usare una JC che non deve uscire in giro: col C6 su esp-sdr il logger non ha Wi-Fi né BLE.

## 22/12 sera — tutto su logger4, senza fili e col Wi-Fi che resta
Daniele: «trova il modo di farlo su questa scheda». Fatto così, una radio sola che fa a turno:
- **C6**: firmware = esp_hosted 2.13.1 di oggi (Wi-Fi 6 + BLE del logger, uguale) **+ esp-sdr dentro**
  (`c6/hosted/`, `prepara_c6_lte.sh`). I comandi di esp-sdr passano sul canale peer data di esp_hosted (SDIO), non su
  una UART: niente pin 20/22, niente adattatore. Si installa come ogni aggiornamento del C6: `POST /c6_ota`.
- **P4** (`logger02/firmware/main/logger02_lte.c`): `POST /lte_scan?conferma=si&mhz=...&n=...` (solo A, a bici
  ferma) → ricerca BLE in pausa → Wi-Fi in modo NULL → raffiche controllate col CRC su SD (`/sd/lte/`) → reset del C6
  (GPIO54, come la rete di sicurezza) → Wi-Fi e BLE ripartono puliti. La rete di sicurezza non conta quel tempo.
  `GET /lte_stato`, `GET /lte_iq?f=...`.
- **Mac**: `lte_c6.py --logger <logger4> --banda 1` fa tutto (avvia, aspetta, scarica, trova le celle); `--file` rilegge.

Memoria del C6: la cattura vuole il blocco SRAM 0x40840000-0x40860000 (128 KB) fisso; il firmware Wi-Fi sta sotto
(controllo del linker), ma la memoria libera all'avvio scende da ~243 a ~96 KB. **Da misurare su logger4**: `HEAP?`
(finisce in `/lte_stato` come `heap_c6`: libera, minima, blocco più grande) e la velocità di scarico video via Wi-Fi
rispetto a oggi. Se non basta: blocco riservato solo durante la scansione (riavvio del C6 in "modo LTE"), più delicato.

Guardie (struttura): sul C6 passano solo comandi di ricezione (niente GPIO: sulla JC sono l'SDIO; niente SPEC/anello:
il loro blocco 0x40820000 resta al Wi-Fi); la radio va a esp-sdr solo col Wi-Fi in modo NULL; si torna al Wi-Fi solo
col reset del C6; esp-sdr non ha codice di trasmissione.

### Passi su logger4 (quando c'è la scheda)
```sh
# 0. una volta: build già fatte il 22/12
#    P4: logger02/rilasci/logger02_jc_lte_20261222.bin  (sha256 ec8ae816…)  — build JC (sdkconfig.defaults.jc)
#    C6: ~/esp/c6_lte/rilasci/c6_esp_hosted_2.13.1_lte_20261222.bin  (sha256 5e2b7267…)
BIN=logger02/rilasci/logger02_jc_lte_20261222.bin LOGGER=logger04 bash logger02/ota.sh        # 1. P4
curl -X POST --data-binary @$HOME/esp/c6_lte/rilasci/c6_esp_hosted_2.13.1_lte_20261222.bin \
     "http://<logger04>/c6_ota?conferma=si"                                                    # 2. C6 (poi la A si riavvia)
# 3. controlla che Wi-Fi e ruota BLE vadano come prima (/api/stato, /rete_prova?azione=versione)
~/esp/lte-venv/bin/python esp32/nomodem/c6/lte_c6.py --logger <logger04> --banda 1 --raffiche 20   # 4. banda 1
~/esp/lte-venv/bin/python esp32/nomodem/c6/lte_c6.py --logger <logger04> --banda 7 --raffiche 20   #    banda 7
```
Indietro: C6 con `~/esp/l02_rete/rilasci/c6_esp_hosted_2.13.1.bin` via `/c6_ota`; P4 con `POST /rollback`.

## 22/12 pomeriggio — prova su logger04
1. **Blocco fisso nel programma unico: NO.** Col firmware unico (esp_hosted + esp-sdr col blocco riservato sempre) il C6
   resta con ~96 KB: il Wi-Fi non si collega (motivo 2) e a ~45 s l'accensione del BLE manda in crash il C6 → l'SDIO cade →
   la A si riavvia, in giro. Recuperato col cavo: build di soccorso del P4 (`logger02/rilasci/SOCCORSO_C6_20261222/`,
   sorgente nello scratch, non nel repo) che, se il C6 risponde a SYNC, gli rimanda esp_hosted 2.13.1 incorporato via SDIO.
   Immagine scartata: `~/esp/c6_lte/rilasci/NON_USARE_blocco_fisso_crash_ble_c6_20261222.bin`.
2. **Due programmi nelle due partizioni OTA del C6: SI'.** `c6/hosted/modo_lte.c`, `prepara_c6_lte.sh` (ora costruisce i due):
   normale = 2.13.1 + comando `LTE_MODO` (memoria come oggi: 214 KB fissi); `2.13.1-lte` = esp-sdr, niente BLE, buffer
   Wi-Fi piccoli (166 KB fissi, **76 KB liberi misurati** nel modo LTE). Il -lte rimette d'avvio il normale appena parte.
   Installati su logger04 (prima il normale, poi il lte): dopo ogni riavvio torna il normale, Wi-Fi e BLE ok.
3. **Scansione: funziona da capo a fondo.** `lte_148.iq` (2132/2152 × 10) e `lte_94.iq` (2412, 2437, 2630, 2650, 2140 × 10):
   50/50 raffiche col CRC giusto in ~2 s, Wi-Fi giu' ~14 s, poi Wi-Fi e BLE ripartiti. File in `asmile-loggers/lte/` (locale).
4. **Celle: ancora nessuna.** A 2412 MHz si vedono i pacchetti Wi-Fi (raffiche 17× la mediana): la catena riceve. A 2140/
   2630/2650 spettro piatto e segnale al livello del rumore (AC ~7 LSB su 8 bit, DC ~35): PSS max 0,11 (soglia 0,25).
   Da provare: guadagno manuale al massimo (`GAIN MANUAL`, oggi AGC hardware che senza Wi-Fi resta basso), CAP20 (10 bit),
   piu' raffiche; e guardare l'antenna del C6 sulla JC (PCB o connettore u.FL?): filtro/antenna a 2,4 GHz tagliano 2,1 GHz.
5. **Da sistemare: AP sbagliato dopo il reset.** Dopo il reset del C6 la A si e' agganciata 2 volte su 2 al canale 6 (l'altra
   rete EOLO con lo stesso nome, problema del 9/12): IP fisso fuori sottorete, irraggiungibile, e la rete di sicurezza non
   se ne accorge. Recuperata col reset da USB (RTS). Rimedio: dopo la scansione ricollegarsi allo stesso BSSID di prima.

## Esito della prova
_(da riempire dopo il flash: scheda usata, `selftest`, celle trovate per banda, valore `xtal`)_
