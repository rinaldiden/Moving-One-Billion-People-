# Buchi del sensor_hub nel giro v1.2.10 (19/12, D052) — rapporto di asmile-mock-001

Solo diagnosi. Nessun file di bordo, pacchetto o servizio toccato. Su #001 solo letture (ssh, nessun sudo).
Dati: `asmile-loggers.noindex/asmile-001/giro_20261219_1805_registri/` + `dmesg` di #001 letto alle 18:31-18:40 (kernel 6.12.75+rpt-rpi-2712).

## 1. Cosa ho misurato nei registri

- Il CSV del hub (`sensors_20261219_173808.csv`, 128.691 righe) ha **14 passi da ~1,0-1,05 s** invece di 20 ms (1006-1051 ms). Nessun altro passo oltre 60 ms. Tutti nella finestra del giro (dopo l'avvio dello sterzo); nei 7 file di sensori precedenti (18/12-19/12 mattina, 1,1 milioni di righe) **zero**.
- Il buco e' del **processo intero**: tutte le colonne si fermano insieme (encoder, VESC, GPS, ruota). Non e' un sensore solo.
- Riga che precede il buco: in 8 casi su 14 la colonna IMU e' **vuota** (la lettura IMU e' fallita), negli altri 6 IMU e INA219 sono presenti. La riga dopo ha `wall` che salta di ~1,05 s: il hub e' rimasto bloccato dentro `i2c.imu()` / `i2c.ina()` (sensor_hub.py righe 537-538) prima di scrivere la riga.
- **dmesg di #001** (stesso orologio del hub: monotonic, scarto costante 20-90 ms): `i2c_designware 1f00074000.i2c: controller timed out` **14 volte** = 14 stalli, uno a uno. Ogni stallo e' preceduto (1,01-1,05 s prima) da `i2c_dw_handle_tx_abort: lost arbitration` e `SDA stuck at low`. Il kernel ha un timeout I2C di 1 s: e' esattamente la durata del buco. Il hub riprende 64-94 ms dopo il timeout (ripristino del controller).
- Totale glitch I2C: 13 gruppi di abort (uno e' stato recuperato senza timeout: 12218.947, nessun buco nel CSV; uno ha dato 2 timeout).
- L'I2C 1 (GPIO2/3) e' condiviso da: sensor_hub (IMU 0x68 + INA 0x40), master_switch, safe_shutdown (INA, rilevamento perdita di corrente), health_logger, limiter v3 (IMU+INA, con tetto 2 ms che pero' lascia la chiamata viva nel kernel). Se una transazione resta appesa, **tutti** aspettano il timeout da 1 s: il hub e' la vittima piu' visibile.
- `STOP_SERVIZIO "sensor_hub vecchio"` dello sterzo (4 volte) e le 13 entrate `asmile_ombra` "hub fermo da 0,25 s" sono **conseguenze** del buco, non cause (sterzo_asmile.py:622-623, velocita.py:293).

## 2. Ordine stop -> sirena -> buco (orologio sterzo/hub, ms)

I 14 buchi non seguono tutti lo stop. Sirene (9) e glitch I2C (13), corretti per lo scarto di orologio:
- **6 glitch cadono 190-820 ms DOPO l'inizio di una sirena** (277, 819, 673, 530, 187, 350 ms), con corrente motore quasi sempre 0 A in quel momento (0, 3,6, 0, 0, 1,4, 0 A). Una sirena su nove (12218274) ha il glitch ma senza buco.
- **2 glitch coincidono con lo stop** (entro -35 ms e -1 ms dalla decisione di stop, prima che la sirena parta); **1 glitch viene 367 ms PRIMA di uno stop**. Qui la sirena non c'e' ancora.
- **4 glitch senza nessuno stop ne' sirena** (12241714, 12303533, 12325833, 12362495): corrente motore 0,1 / 5,2 / 3,0 / 13,3 A, 3 su 4 col bip normale acceso.
- Mai un glitch con sterzo fermo e muto. Tutti i 13 sono dentro l'attivita' dello sterzo (bip, motore o sirena). Ma sirena, bip e motore **si sovrappongono nel tempo**: dai registri non si separano.
- Prima di questo giro lo sterzo non aveva mai mosso il motore con il VESC attivo (0 righe con corrente >2 A nei file precedenti; 1732 righe in questo giro): i file vecchi senza buchi non provano che il bus fosse sano con il motore.

## 3. Ipotesi, una per una

| ipotesi | esito | prova |
|---|---|---|
| (a) sirena / gpiochip_open / claim / lock bloccano o rallentano il hub | **ESCLUSA come blocco software.** Il hub non tocca ne' il lock ne' GPIO4 (grep sensor_hub.py: nessun buzzer/lock/gpio). Nel mock: hub vero (sha = Pi) + sirena vera 16 volte, 60 s: passo max 25 ms, 0 passi >60 ms (base senza sirena: max 43 ms). Anche col caso peggiore (thread a vuoto che emula il tx_pwm software, ripetuto 16 volte): max 25 ms. | `lib/prova_hub_i2c`, run b0/s1/s2 |
| (a') sirena come **disturbo elettrico** sul bus (GPIO4 = pin 7 accanto a SDA/SCL pin 3-5, tono 2600/1100 Hz al 50% su filo vicino) | **NON ESCLUSA, NON PROVATA.** 6 glitch su 9 sirene dentro la finestra (attesi per caso: ~0,25 in 9 s; il valore p e' bassissimo ma lo stop e il motore arrivano insieme). Contro: 4 glitch senza sirena e 3 prima. Il mock non puo' dirlo. | dmesg + CSV |
| (b) stop del motore (rampa, corrente) disturba alimentazione/I2C | **NON ESCLUSA.** 2 glitch coincidono con lo stop; 4 con corrente alta/bip senza stop; ma 4 delle 6 'dopo sirena' hanno 0 A. `throttled=0x0` da avvio: nessun sotto-voltaggio del Pi, quindi non e' il 5 V del Pi. I disturbi sulla massa/linea restano non misurati. | vcgencmd, CSV |
| (c) carico CPU / scheduling | **ESCLUSA.** Load medio 0,5 su 4 core; CPU di hub 4-6% a +-3 s dai buchi (carico.jsonl), nessun picco, frequenza 1,6-2,4 GHz, 41 C. Il buco e' di 1,00 s netti = timeout del kernel, non un ritardo. Nel mock sotto spin il hub non salta. (Allineamento carico/hub a +-1 s.) | carico_20261219_173822.jsonl, mock s2 |
| (d) il hub legge qualcosa dal VESC/sterzo e si blocca | **ESCLUSA.** `HUB_VESC` non e' impostato in `asmile_id.conf`: il hub non apre la UART del VESC. Legge solo `/dev/shm/asmile_vesc.json` (RAM, non bloccante). Il buco coincide al ms con il timeout del kernel I2C. | asmile_id.conf, codice |
| (e) coincidenza: stop e buco hanno una causa comune | **PIU' PROBABILE per 3-6 casi** (glitch prima o allo stop; lo stop 'VERSO SBAGLIATO' e' un confronto motore/AMT22 che si sporca con lo stesso disturbo). Non distinguibile senza banco. | CSV, dmesg |

**In una riga:** il hub si ferma perche' il bus I2C 1 si blocca (SDA tenuto basso, timeout kernel 1 s). Chi o cosa sporca il bus durante lo sterzo (sirena, bip, corrente del motore, o tutti) **non e' stabilito** dai registri.

## 4. Cosa il mock sa e non sa (D052)

- Riprodotto: la FIRMA. `prova_hub.py t1 12 imu`: passo 1007 ms, IMU vuota, servo_v presente. `t2 ... ina`: passo 1007 ms, IMU e INA presenti. Sono le due varianti viste sul Pi (8 + 6). Il hub vero e il suo scrittore girano.
- NON simulato: SDA bloccato, perdita di arbitraggio, disturbi sulla linea, accoppiamento fra il filo del cicalino e I2C, corrente del VESC, costo vero di `tx_pwm` su RP1 (lgpio finto = nessun costo; ho emulato il caso peggiore con un thread a vuoto), scheduling di Pi 5 (il Mac aveva load 3-8 durante le prove, mai oltre 43 ms di passo).
- Nuovo controllo permanente del mock: `~/asmile_sicurezza_privata/mock_001/lib/prova_hub_i2c/` (prova_hub.py, analizza.py, stub smbus2) + riga nel registro modifiche del LEGGIMI.

## 5. Correzione proposta per la v1.2.11 (NON applicata)

1. **`pi/sensors/sensor_hub.py` righe 537-538 + 107-154**: l'I2C non deve stare nel ciclo a 50 Hz. Mettere IMU+INA in un thread (come `class GPS(threading.Thread)`, riga 173): il ciclo prende l'ultimo campione e scrive la riga **sempre ogni 20 ms**; se il campione e' piu' vecchio di ~40 ms scrive IMU/INA vuote (e idealmente una colonna `i2c_eta_ms`). Anche `write_json_atomic(HUB_STATE_FILE, ...)` (riga 606) resta fresco: niente `STOP_SERVIZIO "sensor_hub vecchio"` ne' `asmile_ombra` "hub fermo" per un guasto I2C. Cosi' il hub davvero non si ferma (D052). Non risolve la perdita di IMU/INA per il tempo del timeout.
2. **Accorciare il timeout**: dopo `smbus2.SMBus(I2C_BUS)` (riga 113) `fcntl.ioctl(self.bus.fd, 0x0702, 3)` (I2C_TIMEOUT, unita' 10 ms = 30 ms) invece di 1 s. Vale per l'intero adattatore (anche master_switch, safe_shutdown, limiter). **NON VERIFICATO sul Pi**: il driver designware dovrebbe usare `adap->timeout` (6.12), da confermare a banco prima di fidarsi. Con (1)+(2) la perdita IMU scende da ~1 s a ~30-60 ms.
3. Stessa idea per **safe_shutdown.py:231** (INA, rilevamento perdita di corrente) e **master_switch.py:106**: oggi bloccati fino a 1 s dallo stesso glitch. Da guardare (non l'ho misurato).
4. La causa elettrica (se e' la sirena o il bip): rimedi fisici, non di codice: cavo del cicalino ritorto/schermato e lontano da SDA/SCL, ferrite, resistenza in serie; pull-up I2C piu' forti o bus piu' corto; oppure spostare il cicalino su altro pin/PWM hardware. Decide il banco.

## 6. Cosa resta da provare su #001 a banco (serve Daniele alla bici; io non tocco GPIO/motore)

Contare gli abort I2C (`dmesg | grep i2c_designware`, sola lettura) e le righe IMU vuote nel CSV del hub in tre prove separate, a bici ferma, ciascuna ripetuta ~20 volte:
- A. **Sola sirena** (`allarme_errore_sterzo.avvisa("STOP", ...)` 20 volte), motore spento e VESC senza corrente.
- B. **Solo bip normale** (1600 Hz, 10%) senza motore.
- C. **Solo motore** (corsa che arriva a 8-13 A e rilascio), **senza** suoni (buzzer disabilitato).
Se A da' glitch: e' la sirena (rimedio fisico/pin). Se solo C: e' la corrente del VESC (cavi, massa). Se B e C: entrambe, o linea comune. Poi, a prescindere, provare l'`ioctl` I2C_TIMEOUT (punto 2) e leggere il tempo di un timeout vero.
Ricordare anche che il giro del 19/12 e' il primo con motore dello sterzo vivo + VESC: i vecchi file non provano che prima andasse bene, solo che non c'era il motore.

## File

- Rapporto: `/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/agents/rapporti/mock_buchi_hub_stop_sterzo_20261219.md`
- Controllo del mock: `/Users/danielerinaldi/asmile_sicurezza_privata/mock_001/lib/prova_hub_i2c/` (privato, fuori da git); dmesg del giro copiato in `dmesg_i2c_giro_20261219.txt` nella stessa cartella.

## Prova a banco su #001 (19/12 18:59-19:03, master OFF, motore spento; chiesta da Daniele)
Conteggio dei «controller timed out» del bus I2C 1 nel dmesg (ogni timeout = bus fermo ~1 s = buco del hub).
- Silenzio: 0 timeout dalle 18:12:36 alle 18:59:50 (47 min, hub che legge IMU+INA) e 0 in 30 s di controllo.
- Primo tentativo: 1 sirena → timeout; 1 bip → timeout.
- Ripetuta: sirena 5 volte → [1, 0, 0, 1, 1]; bip 5 volte → [0, 0, 0, 1, 0].
- Totale: 12 suoni → 6 blocchi del bus; silenzio → 0. **Il buzzer (GPIO4) disturba il bus I2C**, anche col motore spento.
  GPIO4 è il piedino 7 dell'header, accanto a SCL (piedino 5) e vicino a SDA (piedino 3): accoppiamento sui fili o massa comune
  col 2N2222 del cicalino sono i sospetti fisici. Prova motore da sola: da fare con Daniele alla bici.
- Rilettura del giro col dmesg: **14 blocchi su 14 con un suono in corso** (8 durante un bip dello sterzo, 6 entro 0,9 s dall'inizio della
  sirena). Nessun blocco col cicalino zitto, anche col motore che lavora (78 corse). Causa = cicalino; il motore da solo non serve provarlo.
- Prova motore NON fatta: lo script di banco approvato (pi/steering/sterzo_vesc_vel.py, 18/12) legge l'angolo come (raw - centro) e
  assume «AMT22 sale = DX», mentre la calib della v1.2.10 (/data/steering_limits_asmile-001.json) dice «encoder_pos_increases_to: SX».
  Con la calib di oggi lo script vedrebbe il verso al contrario: non va lanciato finché non lo si allinea con Daniele.

## Prova a banco del timeout I2C corto (19/12 sera, master OFF; Daniele: il cicalino non si sposta, si rischia la calib delle camere)
Lettore IMU a 100 Hz sul bus 1 + 6 sirene + 6 bip; ioctl I2C_TIMEOUT sul bus (globale per l'adattatore), rimesso a 100 (1 s) alla fine.
- Timeout 1 s (oggi): 12 errori, letture bloccate 1002-1041 ms, buco massimo **1060 ms**.
- Timeout 20 ms (I2C_TIMEOUT=2): 13 errori, lettura più lenta 35 ms, buco massimo **108 ms**; il bus si riprende ogni volta.
→ Proposta v1.2.11: I2C_TIMEOUT=2 aperto dal sensor_hub (e dal limiter v3) + lettura I2C in un thread che tiene l'ultimo valore con la
sua età; un errore I2C = dato mancante per quel ciclo, mai processo fermo. Il cicalino resta dov'è.
