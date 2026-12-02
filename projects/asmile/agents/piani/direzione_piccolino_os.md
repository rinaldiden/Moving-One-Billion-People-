# Direzione: il piccolino come "sistema operativo" di Asmile, senza Linux (Daniele 02/12)

Daniele: "pensa se il piccolino lo facciamo diventare il vero OS che gira sul raspi e togliamo del tutto Linux. Prendiamo
spunto. Marca giu' come direzione per quando avremo fatto funzionare il piccolino e andremo avanti per le 15.000 Asmile."
Spunti (post X non leggibili senza login; cercato): NightRun, modelli che partono da UEFI su Raspberry Pi 5 senza OS
(hackster.io, 2026); AEG, framework bare-metal per acceleratori (arXiv 2604.09565); ExecuTorch su microcontrollori (FOSDEM 2026).

## Fattibilita' (02/12)
- **Sul Pi 5, togliere Linux del tutto: no.** Il modello da solo si', ma Asmile usa camere CSI via RP1 + ISP, encoder SPI,
  IMU I2C, PWM del freno, UART del VESC, scrittura dei registri: driver che oggi da' Linux. Riscriverli bare-metal sul Pi 5
  (RP1 documentato in parte) costa piu' di quanto rende.
- **Per le 15.000: si', su un microcontrollore con NPU.** Esempio STM32N6: Cortex-M55 800 MHz, NPU Neural-ART 600 GOPS,
  CSI-2 a 2 linee con ISP che passa le immagini all'NPU via DMA, ~4,2 MB di RAM interna (dati ST, da verificare sul datasheet).
  Parte in millisecondi, niente sistema da aggiornare o da corrompere (spariscono overlay, supercap, riavvii a 4,69 V),
  comportamento deterministico, costo basso. Il "sistema" diventa un solo programma: piccolino + policy + registro.
- **Condizioni per arrivarci:**
  1. la distanza dentro il piccolino (candidato B4): un microcontrollore non regge la stereo SGBM, deve bastare la rete;
  2. pesi che stanno nella memoria: DDRNet-23-slim INT8 ~5-6 MB > 4,2 MB interni -> flash/PSRAM esterna o rete piu' piccola;
  3. una sola porta CSI-2: stereo come modulo affiancato su un solo flusso (come la Camarray del logger) o mono + distanza;
  4. la REGOLA vale anche li': ogni decisione e azione registrata con timestamp (scheda SD/flash), ispezionabile;
  5. il freno resta su un guardiano indipendente (ESP32 del piano A->B) che ferma alla prima divergenza.

## Passi (in ordine, dopo che il piccolino funziona sul Pi)
1. Ora: il piccolino + policy in ombra sul Pi, confronto continuo con Daniele (in corso).
2. Linux minimo (Buildroot/Yocto, sola lettura, solo i nostri servizi, kernel PREEMPT_RT, avvio 2-3 s, A/B): meta' dei
   vantaggi subito, stessi driver.
3. Banco di prova: piccolino + policy compilati per NPU (ST Edge AI / ExecuTorch) su una scheda di sviluppo STM32N6,
   ms/fotogramma e mIoU INT8 contro il Pi sullo stesso test fisso.
4. Scheda Asmile: MCU+NPU + guardiano freno, progettata da asmile-hw-pcb (Stagno) col suo contro-agente.
