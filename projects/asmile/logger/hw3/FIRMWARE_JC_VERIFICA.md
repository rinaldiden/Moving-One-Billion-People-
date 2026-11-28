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
