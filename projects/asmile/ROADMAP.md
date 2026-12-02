# Asmile — Roadmap

> **Asmile: la guida autonoma che democratizza la libertà di movimento.**
> Asmile è il modello a bordo (prima chiamato "piccolino"); il maestro, sul Mac, allena Asmile.

## Dove siamo

Scala dei livelli (agents/piani/autopilot_A_B.md): L0 registra -> L1 ombra -> L2 freno -> L3 sterzo -> L4 autonomia.

**Oggi (02/12/2026) siamo a L1, in ombra** (Asmile calcola e registra, il freno lo comanda solo Daniele; limiter in ombra).

| Pezzo | Stato 02/12/2026 |
|---|---|
| Camere #001 | due OV9281, calibrazione stereo tarata col metro dopo il rimontaggio del 02/12: 1,6% su 5 punti (1,69-11,85 m); montaggio per unità stimato dai video (config/montaggio_camera_001.json), epoche per rimontaggio |
| Asmile — cosa vede | segmentazione 61 classi (DDRNet-23-slim INT8, ~150 ms sul Pi); classi deboli: persone, animali, segnaletica a terra -> immagini da internet nella nostra visuale + giro di allenamento in corso |
| Asmile — a che distanza | **in costruzione: Asmile STEREO** (le due camere, non una: la distanza da una camera sola sbagliava 16-18% all'esame del metro). Esame: training/depth/esame_metro.py. Obiettivo: depth perfetta, ritardo minimo |
| Asmile — oggetti nel corridoio | pi/autonomous/piccolino/oggetti.py: corridoio 1,30 m curvo fino a 15 m, chi entra/esce, fermo/contro/via |
| Frenata | prossimo passo: il maestro insegna ad Asmile come frena Daniele (perché, oggetti, traiettoria, velocità + decelerazione), prova in ombra contro Daniele |
| Sterzo | prova pianificata: curva a sinistra di 90 gradi conosciuta, sterzo azionato via VESC, solo col "vai" di Daniele |

## Dopo il software: hardware dedicato

> Da nota "inbox-zio" del 2026-11-03 (Claude voce, su richiesta di Daniele).

**Quando lo sviluppo software di Asmile è completato: progettare hardware dedicato.**

Oggi Asmile gira su componenti general purpose (Raspberry Pi 5, ESP32, sensori off-the-shelf).
Il passo successivo, a software maturo e stabile, è un hardware disegnato su misura per il suo compito.

### Riferimenti

- **RISC-V** — set di istruzioni aperto, senza licenze (RISC-V International, <https://riscv.org>).
  Base candidata per il chip dedicato.
- **TSMC** — principale produttore (foundry) di chip, Taiwan.
- **ASML** — produttore olandese delle macchine litografiche per i chip avanzati.

### Da chiarire quando si arriva qui

- Cosa conviene integrare (inferenza visione, controllo attuatori sterzo/freno, power management, safe shutdown).
- Strada intermedia prima del chip custom: SoC RISC-V esistenti / FPGA / board custom.
- Volumi, costi NRE, certificazioni.
