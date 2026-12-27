# Prossimo intervento hardware su #001 — lista unica (aperta il 27/12/2026, D106)

Daniele 27/12: «Tamponiamo; poi, quando c'è da cambiare anche altro, segna che cambiamo l'IMU.»

Regola della lista: **un intervento solo**, quando c'è da aprire #001 per qualcosa d'altro. Le voci si sommano qui, non si
fanno una alla volta. Padrone: `asmile-retrofit` (contro-agente `asmile-costi-scettico`). Il pacchetto che segue
l'intervento va nella corsia H (hardware/zeri) della proposta v3 §3 F4: firma, mock, zeri rifatti con Daniele, giro.
Niente si ordina e niente si smonta senza l'ok di Daniele sul totale (D014). Append-only: una voce fatta si marca [x], non si cancella.

## Quando si apre
Il primo di questi: un altro pezzo da cambiare su #001 (sterzo definitivo con gioco zero D101.4, servo del freno, camere,
alimentazione…), oppure l'IMU che torna nello stato guasto anche con la guardia della v1.3.1 e il «spegni e riaccendi» non basta più.

## Voci

### 1. [ ] Cambiare l'IMU (MPU6050) — DECISO (D106.4), si fa al prossimo intervento
- Perché: la MPU6050 entra da sola nello «stato guasto» (03/12, 24/12, 25/12; campione corrotto 26/12 18:10:37), poi ferma il bus I2C 1
  e con lei l'INA219. Il 25-26/12 è rimasta muta 31 ore. Rapporti: `agents/rapporti/i2c_imu_muta_20261225.md`, `i2c_sblocco_20261224.md`.
  Errore aperto: E138 (hw).
- Fino al cambio si tampona in software, già nella v1.3.1: guardia IMU/I2C nel hub (suono `imu_muta`, stato guasto, riapertura del bus),
  corridoio da encoder sterzo + ruota (D099/D091, giroscopio solo secondario), limiter con riserva senza IMU (D100), mai mollare il freno (D076).
- Da preparare PRIMA dell'intervento (retrofit, con il suo scettico): modulo sostitutivo con fonte (datasheet), stesso montaggio e stessi
  assi o rotazione scritta nella calib per-unità; se cambia indirizzo/bus, l'elenco dei file del hub da toccare; prova sul mock.
- Domanda per il retrofit: modulo nuovo e anche cavo/connettore nuovo (metà dell'ipotesi è il connettore). Proposta di default: tutti e due.

### 2. [ ] Spostare il cicalino dal bus I2C — PROPOSTA, decide Daniele all'intervento
- Era nella stessa domanda dell'IMU (proposta v3 §8.4); Daniele ha deciso solo l'IMU.
- Perché: il cicalino bloccava l'I2C (19/12, 14/14 buchi del hub con il suono; fix v1.2.11 timeout 20 ms) e i suoi glitch durano fino a
  108 ms. Con l'IMU nuova sullo stesso filo il disturbo resta.
- Costo: un filo e un pin; si fa a #001 già aperta. Sulla #002 è già previsto il filo separato.

### 3. [ ] Servo del freno con ritorno di posizione/corrente — DA VALUTARE (D106.3: «lo valutiamo dopo»)
- Già cercato: `agents/ricerche/attuatore_freno_feedback_20261224.md` (Dynamixel XM430-W350-R ~326 €, Feetech STS3250 ~76 €, XW430 IP68,
  piano B: encoder assoluto sulla camma + INA219).
- Prima di scegliere servono le 3 misure del §5 della ricerca (coppia vera alla camma a 20/35/50°, tempo 0->50° sotto carico, ritorno
  della camma senza corrente). Protocollo da `asmile-banco-hw`, la prova la fa Daniele col vai; limite 50° (D105).
- Fino ad allora: posizione del freno = «comandata» (`/run/freno_angolo`), corrente dell'INA219 = ripiego di misura.
- Se si cambia il servo, si cambia nello STESSO intervento dell'IMU (voce 1): una sola apertura, una sola corsia H.

## Registro
- 27/12/2026 — lista aperta dal doppio con le risposte di Daniele alla proposta v3 (D106, R126).
