# Cablaggio logger03 / logger04 — Guition JC-ESP32P4-M3-DEV (09/12/2026)

Fonte: schema Guition (repo non ufficiale p1ngb4ck/unofficial_guition_esp32p4_repo, `JC-ESP32P4-M3-Dev/schematics`,
fogli 2 "EXPAND_IO&BAT", 3 "8311&TFCARD", 4 "ESP32P4", 6 "MIPI_CSI"). Pin nel firmware: `logger02/firmware/main/logger02.h`
(ramo logger02-carica-sveglio, `CONFIG_L02_SCHEDA_JC`). Numeri = piedini del pettine **JP1** (26 pin, 2,54 mm).

## Pettine JP1 (come sta sulla scheda)
| pin | segnale | pin | segnale |
|---|---|---|---|
| 1 | 3V3 | 2 | 5V |
| 3 | 3V3 | 4 | 5V |
| 5 | GND | 6 | GND |
| 7 | GPIO1 (libero) | 8 | — (non collegato) |
| 9 | GPIO2 = **LED B** | 10 | GPIO47 = **UART RX** |
| 11 | GPIO3 = **SYNC** | 12 | GPIO46 = **UART TX** |
| 13 | GPIO4 = **IMU INT** (solo A) | 14 | GPIO45 — **lasciare libero** |
| 15 | GPIO5 = **WAKE** | 16 | GND |
| 17 | GPIO20 = **batteria ADC** (solo A, partitore 100k/33k) | 18 | 3V3 |
| 19 | GPIO32 = **LED G** | 20 | C6_U0RXD (solo per riflashare il C6) |
| 21 | GPIO33 = **LED R** | 22 | C6_U0TXD |
| 23 | I2C SDA (GPIO7) = **IMU SDA** | 24 | C6_IO9 |
| 25 | I2C SCL (GPIO8) = **IMU SCL** | 26 | C6_CHIP_PU |

## Fili fra A e B (stessi numeri di pin su tutte e due le schede)
| da A | a B | cosa |
|---|---|---|
| pin 12 (TX) | pin 10 (RX) | seriale A→B |
| pin 10 (RX) | pin 12 (TX) | seriale B→A (incrociata) |
| pin 11 (SYNC) | pin 11 (SYNC) | impulso al secondo |
| pin 15 (WAKE) | pin 15 (WAKE) | sveglia la B |
| pin 5 o 6 (GND) | pin 5 o 6 (GND) | massa comune |

## Solo sulla A
- **MPU6050**: VCC → pin 1 (3V3), GND → pin 6, SDA → pin 23, SCL → pin 25, INT → pin 13.
  Sullo stesso bus ci sono già la camera (0x60) e il codec ES8311 (0x18): l'MPU deve stare a 0x68 (AD0 a massa).
- **Partitore batteria** 100k/33k → pin 17, come logger02.
- **LED KY-016**: R → pin 21, G → pin 19, B → pin 9, "-" → pin 5.

## Camere
- Connettore **J3 a 15 pin** (stesso standard Raspberry Pi del flat Inno-Maker), I2C della camera sul bus GPIO7/8.
- CSI_IO0 tirato a 3V3 da 10k (camera sempre accesa), nessun GPIO di reset/power.

## Cose della JC da sapere
- **Chip ESP32-P4 rev v1.3** (letto con esptool): firmware compilato a parte (`sdkconfig.defaults.jc`), il .bin della Waveshare non parte.
- **Console USB** su CH340 (GPIO37/38): per questo la seriale A↔B non usa più GPIO38 come su logger02.
- **SD sempre alimentata** (GPIO45 non collegato alla SD: R10 non montata). Stessi pin 39-44.
- **Batteria di bordo**: la JC ha un caricatore/booster IP5306 col connettore CN4 e un partitore 68k/100k su GPIO53. **Non lo usiamo**:
  l'IP5306 spegne il booster a basso carico, e col P4 in deep sleep il logger non si risveglierebbe più. Alimentazione e batteria come logger02.
- **C6 (wifi/BT)**: arriva con esp_hosted 2.3.x; va portato a 2.13.1 con `POST /c6_ota?conferma=si` (fatto su logger03 A il 09/12).
- GPIO da NON usare: 21-23 (touch, retroilluminazione), 26/27 (RS485), 48 (uscita del codec), 53 (partitore di bordo), 11 (amplificatore).
