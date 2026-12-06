# Asmile — architettura di sicurezza e ridondanza (punto di partenza per irrobustire)

Raccolta del 2026-11-15 di tutto quello che è stato detto su sicurezza, separazione online/offline e ridondanza dei segnali.
Fonti: verifica del Doppio del 14/11 (agents/TODO_capo.md, sezione 14/11, commit 60a2f0bb), discussione di Daniele con "zio" (14/11 e 15/11), prove del capo su freno e sterzo del 13/11.
**Guida di Daniele: "Tesla insegna".**
Stato: **niente è ancora installato sul Pi** (aggiornato 06/12: passi 1, 2 e 4 fatti e provati a banco sul Mac, vedi §9). Ogni passo segue la palla (produttore → contro-agente), passa da asmile-sicurezza, e va sul Pi solo col vai di Daniele.

## 1. Stato vero di #001 (14/11)
- Una sola rootfs (p2) in overlay di sola lettura + /data (p3) scrivibile. Protegge la SD dagli stacchi di corrente, **non** da chi entra dalla rete.
- Wifi e Tailscale sempre accesi; root via ssh può fare `remount,rw` e cambiare il codice di guida. Niente lo impedisce e niente se ne accorge.
- `fleet/001/codice_sul_pi.sha256` è una foto manuale scattata dal deploy, non un controllo a runtime; `differenze_dal_repo.txt` mostra già file diversi dal repo (speed_limiter solo sul Pi).
- Scheletro A/B firmato (RAUC + cosign: `deploy/rauc`, `deploy/ota_update.sh`, `deploy/verify_release.sh`, `deploy/asmile-ota.service`) mai installato; lo slot B era p3, che oggi è /data → da riprogettare.
- Regole del 30/10 (guida offline, aggiornamenti spenti in guida, watchdog indipendente) rimaste sulla carta.
- Freno (13/11): unico padrone GPIO12 = speed_limiter, ma oggi **speed_limiter è disabled e servofreno.service è enabled** (contro la regola); su Pi 5 `gpio_free` lascia il pin OUTPUT LOW (serve `pinctrl set 12 ip pn`). Il servo SER0062 tiene la posizione da solo anche senza segnale (175 mA a 60°, ~0.6 A a 80°). **Servizio del freno da rifare da zero.**

## 2. Decisioni di Daniele (14-15/11)
1. **Un solo firmatario: Daniele dal Mac, OTA solo in IDLE**, sia per il computer di guida sia per l'ESP32. La chiave privata sta solo sul Mac, mai sul Pi.
2. **L'ESP32 deve poter prendere il controllo** del servofreno, e dello sterzo, per frenare in sicurezza quando serve.
3. **Ridondanza fisica: 2 schede di calcolo + ESP32.** Non due Raspberry: **due schede dedicate su cui gira direttamente il sistema operativo Asmile** (stesso software firmato). Una primaria e una secondaria che può subentrare se la prima si brucia.

## 3. I 5 passi (ordine proposto; priorità: 1 e 2 prima)
1. **DRIVE / IDLE** come target systemd. In DRIVE: `rfkill block all`, Tailscale e `asmile-ota.service` mascherati, nessun demone di rete; rete solo a bici ferma in IDLE. (asmile-deploy + asmile-sicurezza)
2. **Manifest firmato del codice di guida**: sha256 di ogni file + modello ONNX, firmato cosign sul Mac. All'armo il Pi verifica hash e firma: se cambia una riga la guida non parte, buzzer + Telegram. Chiude il buco "file ≠ repo". (asmile-deploy, contro: asmile-rollback-guardian)
3. **Watchdog esterno su ESP32** (dominio di sicurezza separato, vedi §4).
4. **A/B vero**: due copie immutabili della guida (dir + symlink su /data, oppure rpi tryboot) con rollback automatico all'ultima versione buona; rifare la config RAUC. Più avanti **dm-verity** (root hash firmato) e **secure boot del Pi 5 legato a una chiave di Daniele scritta nell'OTP**.
5. **Chiudere la porta**: niente sudo senza password per l'utente di rete, ssh solo con chiave di deploy, scrittura sul sistema solo in IDLE e solo via update firmato.

## 4. ESP32 come safety MCU
- **Firmware firmato, aggiornabile solo da Daniele** in IDLE (mai dal Pi, mai da solo). Il watchdog non deve poter essere disabilitato o riscritto da chi controlla il Pi.
- **Collegamento Pi ↔ ESP32**: UART dedicata (heartbeat ogni 50-100 ms: t_ms, hash del manifest, armato sì/no, velocità, ultimi comandi freno/sterzo) + 2-3 GPIO discrete: ALIVE (Pi→ESP32), FAULT/ESTOP_REQUEST (ESP32→Pi), OVERRIDE (ESP32 → arbitraggio attuatori). Alimentazione ESP32 separata o filtrata, massa comune.
- **Interviene se**: heartbeat mancante per N cicli, hash del manifest diverso, comando oltre le linee rosse (freno >60°, corrente sterzo oltre tetto, ecc.).
- **Freno (prioritario)**: arbitraggio hardware del PWM del servo (mux/OR con priorità all'ESP32 quando OVERRIDE è attivo) → l'ESP32 porta il freno a una posizione sicura **≤60°** senza passare dal Pi. In più l'ESP32 comanda l'**EN del Pololu D24V55F6** (6 V del servo): serve anche al freno di stazionamento a corrente zero (master su 0: freno chiuso, poi 6 V tolti — da verificare che il freno resti chiuso senza alimentazione).
- **Sterzo**: niente controllo fine dall'ESP32 (il VESC FOC è complesso). L'ESP32 può **togliere potenza al VESC** (EN o MOSFET/relè sull'alimentazione) e, solo come ultima risorsa, mandare uno stop via UART. Da decidere con Daniele, che chiede la presa di controllo anche dello sterzo: cosa fa il manubrio a VESC spento (libero?) mentre si frena, e se serve un "tieni dritto" minimo.
- **Coerenza con le regole di frenata**: la frenata d'emergenza dell'ESP32 deve rispettare la **regola ferrea anti-impuntata** (rilascio appena il posteriore si alza, ripresa con meno forza) → l'ESP32 ha bisogno della sua IMU o di un segnale IMU indipendente dal Pi. Soglie in `config/soglie_attuazione_001.json` → "anti_impuntata" (proposta, n=2 impuntate).
- Va aggiornata la regola "GPIO12 padrone unico": diventa "un solo padrone per livello" (Pi in guida normale, ESP32 con priorità hardware in emergenza).
- Esiste già `esp32/esp32_wifi/` nel repo (firmware wifi): verificare se è lo stesso ESP32 a bordo e se è troppo intrecciato col resto; se sì, micro dedicato (STM32/RP2040).

## 5. Separazione online/offline e futuro a 2 schede (stile Tesla)
- Nella Tesla l'A/B serve ad aggiornare e tornare indietro; **la separazione vera è fisica**: computer di guida e computer connesso sono schede diverse.
- Finché è un solo Pi: chi entra dalla rete con root può modificare anche un watchdog software sullo stesso processore → per questo il watchdog va sull'ESP32 e la rete va spenta in DRIVE.
- Da valutare: **rete solo sul router 4G o su un secondo processore**, con la scheda di guida senza credenziali di rete.
- Architettura obiettivo: **scheda A (primaria: percezione, guida, controllo fine) + scheda B (secondaria: monitor e subentro) + ESP32** con autorità fisica ultima su freno d'emergenza e taglio potenza. Heartbeat reciproco A↔B e verso l'ESP32; arbitraggio degli attuatori in hardware.

## 6. Domande ancora aperte (da Daniele)
- **Q-A** offline in DRIVE = rete spenta del tutto? Proposta (zio): sì, rete spenta del tutto (rfkill); solo in IDLE torna.
- **Q-B** ESP32 a bordo o micro dedicato? Proposta: quello a bordo se è isolabile come dominio di sicurezza, altrimenti dedicato.
- **Q-C** risposta di Daniele: sì, 2 schede dedicate + ESP32 (§2.3); tempi e scelta delle schede da definire.
- Sterzo con l'ESP32: solo taglio potenza o anche "tieni dritto"?

## 7. Collegamenti
- TODO del capo: `agents/TODO_capo.md` (sezione 2026-11-14).
- Linee rosse: `.claude/agents/asmile-sicurezza.md` (freno ≤60°, anti-impuntata, GPIO12, vai, firma, reboot).
- Memoria: `project_asmile001_overlay_watchdog_arch.md`.
- Freno: `agents/prove/sterzo_001/REGISTRO_20261112.md` (corrente di tenuta, pin hi-Z), `pi/autonomous/speed_limiter.py` (classe Servo).
- Schema HW del logger v2 (stesso tema accensione/spegnimento/autoritenuta): `logger/hw_v2/README.md`.

## 8. Nota di Daniele (15/11) — l'ESP32 è indipendente solo se il Pi non lo può riprogrammare
Passata dal Doppio al capo, da aggiungere all'irrobustimento. **Proposta da firmare**: affina §4, non lo sostituisce.

**Il buco.** Se l'ESP32 è collegato al Pi via USB o UART con EN e IO0 cablati, chi entra dalla rete nel Pi lo riflasha con esptool in pochi secondi (EN basso + IO0 basso = download mode) e il guardiano non c'è più. Un watchdog che il sorvegliato può riscrivere non è un watchdog.

**Le tre cose da scrivere nei 5 passi (passo 3):**
1. **Solo un filo dati fra Pi ed ESP32**: UART TX/RX + massa, nient'altro. Niente EN, niente IO0, niente USB del Pi sull'ESP32, nessun piedino di strapping (IO0, IO2, IO12, IO15) cablato al Pi. Il battito (t_ms, hash del manifest, armato, velocità, ultimi comandi) viaggia tutto sulla UART. Il flash si fa solo da un connettore sull'ESP32, a mano, da Daniele.
2. **Secure Boot v2 con la chiave sul Mac**: l'ESP32 esegue solo firmware firmato da Daniele (stesso principio del firmatario unico, §2.1). Da accompagnare con: UART download mode disattivato o in "secure download mode" (altrimenti il Pi, pur senza poter flashare firmware valido, potrebbe ancora cancellarlo = guardiano morto lo stesso), JTAG disattivato, nessun wifi/OTA nel firmware di sicurezza. Richiede un chip che supporti Secure Boot v2: ESP32 classico solo da rev v3.0 (ESP32-D0WD-V3), oppure ESP32-S3/C3.
3. **Arresto autonomo sul battito mancante**: se dal Pi non arriva il battito per N cicli (o arriva con hash diverso), l'ESP32 da solo porta il freno alla posizione sicura **≤60°** rispettando l'anti-impuntata (serve IMU propria, §4) **e taglia il motore** (alimentazione/EN del VESC; Bafang se montato). Non chiede conferma al Pi.

**Cosa abbiamo oggi (verificato nel repo il 15/11):**
- `esp32/esp32_wifi/esp32_wifi.ino` ha **ArduinoOTA via wifi**, password **in chiaro** in `esp32/flash_ota.sh` / `.bat` (03/12: tolta dal repo, ora nel Portachiavi del Mac `asmile-esp32-ota` e in `esp32_wifi/secrets.h` locale; era pubblica, va cambiata sulla scheda): riflashabile da chiunque sia sulla rete, senza nemmeno passare dal Pi. **Così com'è non può essere il guardiano.**
- L'Arduino Uno del ponte encoder si flasha dal Pi (`pi/steering/flash_encoder_arduino.sh`, /dev/ttyACM0). Accettabile finché è solo sensore; regola proposta: **nessun micro con autorità su freno o motore è flashabile dal Pi.**

**Domande per Daniele:**
- **Q-D** Solo UART, o teniamo anche le linee discrete di §4 (ALIVE, FAULT, OVERRIDE) purché su piedini non di strapping e lontane da EN/IO0? Proposta: solo UART verso l'ESP32; l'OVERRIDE è un'uscita dell'ESP32 verso il mux degli attuatori, non un filo col Pi.
- **Q-E** Quale ESP32 è a bordo (revisione chip)? Se è < v3.0 niente Secure Boot v2 → micro nuovo (S3/C3 o dedicato, cfr. Q-B).
- **Q-F** Bruciare gli eFuse (Secure Boot, download mode) è **irreversibile**: prima su un ESP32 di prova, poi su quello di bordo, solo col vai.
- Se muore l'ESP32 stesso: il Pi deve vederne l'assenza (risposta al battito) e **non armare la guida**.

## 9. Stato 06/12 — cosa è fatto A BANCO (Mac) e cosa resta (Daniele: "OTA già in uso, manca la firma e la struttura di sicurezza")
Scelte: **ssh-keygen -Y (ed25519, "SSHSIG")** al posto di cosign/minisign/RAUC: già sul Pi e sul Mac, verifica **senza rete**, nessun software da installare né da firmare; chiave privata cifrata con passphrase e tenuta nel Portachiavi (voce `asmile-firma-rilascio`). Cosign (`deploy/install_cosign.sh`, `verify_release.sh`) e RAUC (`deploy/rauc`, slot B = p3 = /data: sbagliato) **abbandonati**: RAUC serve a scrivere partizioni intere con 2 slot, qui con un solo Pi e /data scrivibile bastano cartelle immutabili + collegamento atomico; cosign vuole rete/Rekor o un bundle in più. Solo un Pi: A/B su cartelle.

| Passo | Stato | Dove |
|---|---|---|
| 1 DRIVE/IDLE (guida/fermo) | **fatto a banco, da installare** | `pi/sicurezza/modo.py`, `systemd/asmile-{guida,fermo}.target`, `asmile-modo-avvio.service`; legame al master: `pi/sicurezza/patch/master_switch_modo.patch` (proposta, `pi/` vivo non toccato) |
| 2 Manifest firmato | **fatto a banco, da installare** | `deploy/firma/{crea_chiave,prepara_versione,firma_versione}`, `pi/sicurezza/verifica_versione.py`, drop-in `systemd/*.conf` (ombra_giro, speed_limiter_v3) |
| 3 Watchdog ESP32 | **solo progetto (sotto)** | nessun firmware |
| 4 A/B | **fatto a banco (cartelle immutabili + symlink su /data), da installare** | `pi/sicurezza/ab.py` / `installa_versione.sh`, `asmile-ab-guardiano.service` |
| 4b dm-verity / secure boot Pi 5 | da fare | dopo |
| 5 Chiudere la porta (sudo, ssh solo chiave) | da fare | `deploy/firma` non lo tocca |

Prova a banco: `deploy/firma/test_banco_firma.sh` → 64/64 (firma falsa rifiutata; file cambiato → guida non si arma; versione che crasha / servizio riavviato / troppi avvii → ritorno alla "buona"; installazione solo da fermo con ruota ferma; segreti nel pacchetto bloccano; guida/fermo con comandi finti).

**Per installarlo sul Pi (in ordine, ognuno col vai di Daniele, da FERMO, root in lettura/scrittura via IDLE):** (1) `crea_chiave.sh` sul Mac e commit della pubblica; (2) copia di `pi/sicurezza/*` in `/usr/local/lib/asmile-sicurezza` e pubblica in `/etc/asmile/` (sia root viva sia `/media/root-ro`); (3) unità systemd + drop-in (nessun `enable` finché non provato), `/data/asmile`, `/data/sicurezza`; (4) primo pacchetto firmato, `installa` da fermo, conferma dopo 10 min; (5) patch del master (controllo + modo) — è il pezzo che tocca il freno: rigioco + guardian prima; (6) `touch /etc/asmile/controllo_obbligatorio` solo quando tutto è provato (da lì senza versione valida la guida non si arma); (7) deploy futuri solo via `installa_versione.sh`, non più `deploy_*.sh` che scrivono nel repo vivo.
Nota di rischio da decidere: se il controllo fallisce, il limiter dei 15 km/h non parte (bici manuale, si frena a mano). Scelta presa: meglio nessun automatismo che un automatismo non firmato.

### Cosa resta per l'ESP32 (watchdog esterno) — solo PROGETTO, nessun firmware oggi
- Battito Pi→ESP32 su UART (solo TX/RX+massa, vedi §8): ogni 50-100 ms `t_ms`, **sha256 del manifest.json attivo** (il Pi lo legge da `/data/sicurezza/stato.json`, campo `manifest_sha256`, scritto da `verifica_versione.py`), `armabile` sì/no, velocità, ultimi comandi freno/sterzo.
- L'ESP32 conosce l'elenco degli hash ammessi? No: firma il **manifest** con la stessa chiave pubblica (ed25519 è in mbedTLS/libsodium): Daniele firma anche un breve "elenco versioni ammesse"; l'ESP32 riceve dal Pi manifest+firma all'armo, verifica da solo e poi confronta l'hash nel battito. Così non si fida del Pi.
- Interviene su: battito mancante per N cicli, hash diverso, armabile=false con attuatori in moto, comandi oltre le linee rosse. **Override PWM freno** (mux hardware, posizione sicura ≤ 60°, regola anti-impuntata → IMU propria) e **taglio VESC** (EN/relè), senza chiedere al Pi.
- Firmware firmato (Secure Boot v2, download mode disattivato, fusibili irreversibili solo con vai, prima su una scheda di prova), flash solo a mano da Daniele (§8).
- Se il Pi non riceve risposta dell'ESP32: non arma (aggiungere a `verifica_versione.py` come hook, oggi non c'è).
