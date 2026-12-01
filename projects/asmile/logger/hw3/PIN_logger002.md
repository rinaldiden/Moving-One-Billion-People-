# Logger002 (HW3) — pin definitivi su Waveshare ESP32-P4-Module-DEV-KIT (17/11/2026)

Fonte: tabella GPIO + pinout del pettine Waveshare (docs.waveshare.com/ESP32-P4-Module-DEV-KIT).
Pettine 40 pin: pin 1 = 3V3 in alto a sinistra, dispari a sinistra, pari a destra.
Già occupati sulla scheda: GPIO7/8 I2C (camera SCCB + ES8311), 9-13 audio I2S, 53 PA audio, 14-19 + 6 + 54 C6 (wifi/BT),
39-45 SD, 28-31/34/35/49-52 Ethernet, 37/38 console, 24/25 USB, 35 BOOT.

## IMU MPU6050 → A
VCC→pin1 (3V3) · GND→pin9 · SDA→pin3 (GPIO7) · SCL→pin5 (GPIO8) · INT→pin18 (GPIO4, LP: sveglia dal deep sleep)

## Batteria → A
Per contatto (3 nodi):
- Batteria+ (dopo interruttore): capo 1 R 100 kΩ (+ IN+ buck in scatola)
- Nodo centrale: capo 2 R 100 kΩ + capo 1 R 33 kΩ + pin13 A (GPIO20, ADC1_CH4)
- GND: capo 2 R 33 kΩ + batteria− + pin25 A (GND)  ← batteria− su GND della A OBBLIGATORIO (riferimento ADC)
Prima di collegare pin13: nodo ≈ batteria/4, mai > 3,3 V. Satura sopra ~12,4 V (ok: interessa la soglia bassa).

## A ↔ B (come cablato da Daniele 17/11, per GPIO)
GND↔GND · SYNC A GPIO3 (pin 19) → B GPIO21 (pin 11) · WAKE A GPIO5 → B GPIO5 (pin 16, LP su B) ·
UART incrociata: A pin 10 → B pin 7 (GPIO23, RX), B pin 10 → A pin 7. **01/12: il pin 10 è GPIO38, non GPIO22** (GPIO22 = pin 12; le schede del 17/11 erano cablate per GPIO, quelle del 29/11 per pin) → firmware TX = GPIO38 da hw3-def-20261201-uart38.
(Schema Waveshare P6, letto 20/11: loro numerano a specchio, loro pin 1 = 5V, 2 = 3V3; qui pin 1 = 3V3. Pin 17 = secondo 3V3.)

## Dopo (prova 4)
TRIG camere: A pin19 (GPIO3) → J3 TRIG camera SX + DX; J3 GND → GND.

## Alimentazione
B: buck USB-C. A: Mac via USB per le prove; in scatola buck su pin2 (5V) + pin6 (GND). Mai due alimentazioni sulla stessa scheda.

## LED batteria che respira → A (firmware `logger02_led.c` caricato su logger02 dal 26/11; cablaggio completo: CABLAGGIO_HW3_v6.md)
KY-016 (LED RGB a catodo comune, piedini R · G · B · −). Pin dal pinout ufficiale Waveshare (immagine "Pin Definitions"),
stessa numerazione di questo file. Quattro pin vicini, in fondo al pettine, tutti liberi sulla A:
Per contatto:
- KY-016 **R** → pin 29 A (GPIO33)
- KY-016 **G** → pin 31 A (GPIO26)
- KY-016 **B** → pin 33 A (GPIO48)
- KY-016 **−** → pin 30 A (GND) (+ GND comune: già lo stesso nodo)
Resistenze: il modulo comprato (AliExpress SZHJW, 28/11) ha **3 SMD «151» = 150 Ω** già saldate → fili diretti. Su un modulo senza: Se non le ha: **150 Ω** in serie su R,
**100 Ω** su G e su B (a 3,3 V circa 8 mA per colore; il firmware ne usa al massimo il 60 %).
Scartati: GPIO36 (strapping), GPIO0/1 (quarzo 32 kHz), GPIO45/53/54 (SD, audio, C6), GPIO21 (SYNC della B), 24/25 (USB).
Colori: respiro lento 4 s + 4 s · **verde** 3,6-4,2 V (anche in carica) · **arancione** 3,3-3,6 V · **rosso** sotto 3,3 V (da
ricaricare; a 3,0 V il logger si spegne da solo) · spento = batteria non leggibile o logger che dorme.
