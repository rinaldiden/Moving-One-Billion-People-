# Firmware HW3 sulla JC-ESP32P4-M3-DEV — cosa regge e cosa va cambiato (28/11/2026)

Domanda di Daniele (28/11): «l'ultimo firmware di ieri gira su questa scheda o deve fare modifiche?»
Firmware di ieri: `hw3-def-20261127-calib` (su logger02) e `hw3-def-20261127-sonno` (per le schede nuove, col cavo).
Fatto per la Waveshare ESP32-P4-Module-DEV-KIT. Confronto fatto su `logger02/firmware/` (sdkconfig, `main/logger02.h`,
`main/logger02_sd_ora.c`) contro le fonti pubbliche della JC (ESPHome devices, CNX Software 18/07/2025, repo non
ufficiale p1ngb4ck/unofficial_guition_esp32p4_repo). Scheda NON ancora collegata al Mac: niente letto dal chip.

## Uguale (stesso progetto di riferimento Espressif)
- Flash 16 MB, PSRAM 32 MB hex 200 MHz (sdkconfig: 16MB, HEX, 200M).
- Wifi C6 via SDIO 4 bit: CLK18 CMD19 D0-D3 14-17, reset GPIO54 active high → identici all'sdkconfig.
  Firmware del C6 aggiornabile dall'host (`POST /c6_ota`, esp_hosted 2.13.1).
- Ethernet IP101 su 31/50/51/52: noi teniamo 51 basso (sulla JC è power_pin → PHY spento, va bene).
- Audio ES8311 I2C 7/8, I2S 9-13, PA GPIO53: uguali (fonte: YAML di esempio, da confermare sullo schema).

## Da verificare PRIMA di flashare
1. **Revisione del chip**: il firmware è compilato con minimo v3.01 (`CONFIG_ESP32P4_REV_MIN_301`, IDF 5.5.6).
   Se la JC monta un P4 v1.x il bootloader rifiuta di partire → serve una build con revisione minima v1.x.
   Prova: `esptool.py --chip esp32p4 chip_id` col cavo (lo stampa).
2. **Pettine 26 pin invece di 40**: i 10 GPIO esterni (IMU INT 4, WAKE 5, SYNC 3/21, UART 22/23, ADC batteria 20,
   LED 33/26/48) devono esistere sul pettine JC. Se mancano → nuova tabella PIN per la JC e `logger02.h` aggiornato.
   INT e WAKE devono restare su GPIO LP (0-15) per il risveglio dal deep sleep.
3. **SD**: firmware = slot 0, 4 bit, 39-44, LDO canale 4 + GPIO45 basso = SD alimentata (cosa Waveshare).
   Sulla JC LDO4 c'è; GPIO45 non confermato.
4. **Connettore camera**: CSI 2 lane sulla JC, tipo di connettore (15 o 22 pin) non scritto → flat Inno-Maker giusto.
5. **Batteria a bordo** (connettore Li-ion + interruttore): se la usiamo, cambia il partitore su GPIO20.

Fonte che chiude tutto: schema della JC (cartella `schematics` del repo non ufficiale o download Guition).

## ESITO 09/12/2026 — schede collegate, logger03 A flashata e provata
Differenze vere con la Waveshare (logger02), lette sul chip e sullo schema Guition:
| | Waveshare (logger02) | JC-ESP32P4-M3-DEV (logger03, 04) |
|---|---|---|
| chip P4 | v3.x | **v1.3** → build separata `sdkconfig.defaults.jc` (REV_LESS_V3 + `CONFIG_L02_SCHEDA_JC`), set `rilasci/HW3_JC_20261209` |
| USB | USB-Serial-JTAG nativo (`cu.usbmodem*`) | **CH340** (`cu.wchusbserial*`), console su GPIO37/38 |
| pettine | 40 pin | **26 pin** (JP1): 11 GPIO liberi, tabella in `PIN_logger03_JC.md` |
| seriale A↔B | TX 38 / RX 23 | **TX 46 / RX 47** (38 è la console, 23 la retroilluminazione) |
| SYNC | A 3 → B 21 | **3 → 3** (21 è il touch) |
| LED | 33 / 26 / 48 | **33 / 32 / 2** (26 = RS485, 48 = uscita codec) |
| amplificatore | GPIO53 | **GPIO11** (53 = partitore della batteria di bordo) |
| SD | GPIO45 basso = alimentata | sempre alimentata (GPIO45 non collegato), stessi pin 39-44 |
| C6 wifi, SDIO 14-19, reset 54, PHY 51, I2C camera 7/8 | uguali | uguali |
| C6 di fabbrica | 2.13.1 | 2.3.2 → aggiornato a 2.13.1 con `/c6_ota` |
| JPEG anteprima | YUV420 | il P4 v1.x non lo prende: **grigio** (camera mono, stessa immagine) |
| batteria di bordo | — | IP5306 + CN4 + partitore su GPIO53: **non usata** (spegne il booster a basso carico → niente risveglio dal sonno) |
Prova su logger03 A (scheda nuda, senza camera né IMU): avvio ok (rev v1.3 riconosciuta), wifi ok, C6 2.13.1, SD 64 GB
formattata (`/formatta?si=cancella`, 59,7 GB liberi) e file scritti. Trovato e corretto: senza camera l'IMU faceva
`ESP_ERROR_CHECK` sul bus I2C e la scheda si riavviava all'infinito (commit 89ee5947, vale anche per logger02 al prossimo OTA).
Firmware: ramo logger02-carica-sveglio, commit ea1917e9 + 89ee5947 (stesso codice di batt32e su logger02).
Flash di un logger JC nuovo: `JC=1 bash logger02/flasha_nuovo.sh` (o `PORTA_A=… PORTA_B=…` se le schede sono già attaccate).

## 09/12 pomeriggio — B
- B in crash continuo al boot: `logger02_web.c` stampava l'IP del ruolo, che per la B in DHCP è NULL → strlen in printf.
  Corretto (firmware 396aabea, vale per ogni B nuova anche Waveshare), set HW3_JC_20261209 ricongelato, B riflashata: arriva a "pronto".
- Aperto: le due schede si agganciano a un AP "EOLO_378899" che dà un'altra sottorete (non la LAN del Mac): A col suo IP fisso
  resta senza DNS, la B non è raggiungibile. Formattazione SD B e C6 2.13.1 della B in attesa di rete.
- A: col C6 2.13.1 il BLE non risponde (NimBLE HCI timeout ogni 2 s, "ruota: stack BLE resettato"): da guardare prima del giro.
- Bluetooth della A: non era il C6 2.13.1. Quando la rete resta giù (IP sì, DNS no: le due reti EOLO con lo stesso nome)
  la A fa ripartire il C6, e dopo la ripartenza il controller BT del C6 restava spento → NimBLE "controller unresponsive" per sempre.
  Corretto (fw e8d13f92, vale anche per logger02): dopo il reset del C6 la A lo riaccende. Provato con /rete_prova wifi_off:
  1 solo timeout, poi NimBLE si risincronizza. Set HW3_JC_20261209 ricongelato, A e B riflashate, verify_flash OK su tutte e due.
- B: dorme 3 s dopo l'avvio finché la A non tiene alto WAKE (pin 15): SD e C6 della B si fanno dopo i fili A↔B, passando da /b/ sulla A.
- Senza IMU la A non sente il moto e va a dormire: per tenerla sveglia `curl -X POST "http://<A>/calib?min=60"`.
