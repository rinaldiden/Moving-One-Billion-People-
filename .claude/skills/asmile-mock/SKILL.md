---
name: asmile-mock
description: "Il MOCK di asmile #001 (e poi di ogni unità della flotta) sul Mac: Pi, carico, sensori, freno e sterzo simulati come sono oggi sul Pi vero. Serve per provare OGNI cosa prima del Pi: deploy e firma (D046), migliorie della flotta, confronto fra versioni di Asmile (anche Asmile v2) sugli stessi giri. Usa quando Daniele dice /asmile-mock, \"mock\", \"prova sul mock\", \"aggiorna il mock\", dopo ogni deploy o cambio di hardware/servizi/firmware, e prima di ogni firma."
---

# /asmile-mock — il mock di #001 sul Mac

Il lavoro lo fa l'agente **`asmile-mock-001`** (Agent, `subagent_type: asmile-mock-001`). Tu gli passi cosa
serve; lui legge il LEGGIMI del mock, che sta SOLO in locale nella cartella privata di sicurezza (fuori da git).
Qui niente dettagli dei meccanismi di sicurezza: il repo è pubblico.

## Cosa fa il mock (Daniele 18/12: «deve fare tutto»)
1. **Uguale a #001 di oggi.** Rilegge #001 in sola lettura dopo ogni deploy o cambio di hardware, servizi o firmware,
   e aggiorna inventario, sensori e attuatori finti. Mock e Pi diversi = niente firma e niente deploy (controllo automatico).
2. **Carico del Pi.** I tempi del Mac non sono quelli del Pi: il mock riproduce i tempi misurati su #001 (per blocco di
   Asmile, p50 e p99, scatti della SD) e lo dichiara nel rapporto. Ogni tempo ha la sua misura e la sua data.
3. **Freno come sul Pi.** Il codice vero comanda il servo come lo comanda sul Pi; un servo finto con la sua fisica
   (velocità, contatto, stallo, corrente) risponde. I limiti del freno si controllano sul segnale, non sulla parola del codice.
4. **Sterzo come sul Pi.** Il codice vero parla al VESC sulla seriale con il protocollo vero; un VESC finto con motore,
   encoder, PID di velocità, trasmissione con gioco e AMT22 risponde come quello montato oggi.
5. **Prove.** Deploy, avvio a freddo, primo ON, ON/OFF, ritorno indietro, giri registrati rigiocati. Esito VERDE/ROSSO
   con l'elenco di cosa NON è simulato.
6. **Confronti.** Due versioni (es. Asmile attuale e Asmile v2) sugli stessi giri, stesso carico, stessi attuatori finti:
   frenate, sterzate, tempi, errori. Il vero giudice resta la prova su #001 e Daniele.
7. **Flotta.** Un profilo per unità (#001 oggi; le altre quando arrivano): mai la calibrazione o l'hardware di
   un'unità su un'altra.

## Regole
- Su #001 solo letture, senza sudo; mai servizi, GPIO, VESC o /data. Mai reboot.
- Se mock e Pi non sono d'accordo si corregge il mock, non il pacchetto.
- Ogni sorpresa sul Pi vero non vista dal mock diventa un controllo nuovo del mock.
- Alla fine: rapporto in italiano semplice a Daniele + `palla.py bilancio`.
