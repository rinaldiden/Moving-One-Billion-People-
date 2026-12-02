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

## Spunti presi dai due progetti di Daniele (letti 02/12)
- **llm.asm** (github.com/alesha-pro/llm.asm, MIT): Qwen3-0.6B in assembly x86-64, sistema avviabile da 22-27 KB, parte in
  74-94 ms. Il dato che conta: anche la sua versione **sotto Linux** (ELF da 15 KB, kernel INT8 AVX2 scritti a mano) va
  +18% su llama.cpp a 16 thread (121,9 contro 103,0 token/s). Il guadagno viene soprattutto dai **kernel specializzati**,
  non dal togliere Linux. Verifica numerica seria: uscita identica fra numeri di thread, coseno 0,99965 contro PyTorch FP32.
  Solo x86 (porta ARM esterna solo per la parte sotto Linux); driver minimi (VGA, tastiera, seriale): niente camere.
- **I-Deleted-Linux-ZeroApp-2B** (Hugging Face, Apache-2.0): kernel da 113 KB, un modello da 2B scrive giochi x86 a runtime
  e il kernel ripara il codice quando va in errore. Per Asmile e' un ANTIPATTERN sul freno: un modello che riscrive codice
  in marcia non si certifica. Va bene solo fuori dal ciclo di sicurezza.

## Cosa cambia nei passi
- **2b (nuovo, si puo' fare gia' sul Pi, con Linux):** kernel INT8 specializzati per il piccolino sul Cortex-A76 del Pi 5
  (istruzioni dot-product NEON): prima strade pronte (XNNPACK, ARM Compute Library, TVM che compila per l'A76), misurate
  contro onnxruntime di oggi (90 ms da solo, 150 ms con avoid) sullo stesso test fisso; assembly a mano solo se resta
  margine. Stessa verifica di llm.asm: uscita identica a ogni esecuzione e accordo con FP32 misurato.
- **Avvio:** il loro 74-94 ms conferma l'obiettivo per la scheda MCU; sul Pi il passo realistico resta Linux minimo (2-3 s).
- **Regola invariata:** qualunque sistema, ogni decisione e azione registrata con timestamp e ispezionabile.
