# DECISION LOG — pipeline sim2real Asmile

> Append-only. Ogni voce = scelta + evidenza + eventuale deroga. **La firma la mette Daniele**
> (umano). Finché `Firma:` è vuota, è una PROPOSTA, non una decisione presa.

---

## D001 — Adottare la pipeline a 7 agenti sim2real dai log
**Data proposta:** 2026-08-29 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Trattare le ore di logging (video stereo + sensori) come ambiente di training
e costruire una catena di 7 agenti dedicati (`.claude/agents/asmile-*`):
harvester → event-miner ∥ scene-reconstructor → actuator-modeler(BAM) → sim-builder(MuJoCo 50Hz) →
policy-trainer(BC→PPO→ONNX) → sim-validator(shadow + anti-pattern). Metodo rubato a microduck_rl.

**Evidenza.** `docs/sim2real_microduck_playbook.md` (ricetta completa e leggibile); dataset già
prodotto (iteration_001: 32k campioni, pattern P1–P9/A1–A7 in `training/driving_patterns.md`);
strumenti già scritti (`training/*.py`, `segmentazione/`) riusati come stadi. Coerente con la
memoria: `project_simulator_approach`, `project_autonomous_driving_pipeline`.

**Deroghe/limiti.** Nessuna esecuzione avviata: la pipeline è definita, non lanciata. Prerequisiti
aperti in `QUESTIONI_APERTE.md` (Q1 dati, Q2 MuJoCo/Mac, Q3 BAM freno, Q4 Speed PID, Q5 stereo,
Q6 contratto policy↔owner, Q7 condizioni scarse).

**Cosa serve per firmare.** Daniele conferma: (a) forma della catena, (b) i vincoli/linee rosse in
`GLOSSARIO.md`, (c) da quale stadio partire per primo (proposta: harvester + event-miner sui log
esistenti, così il dataset con intento cresce mentre si risolvono Q2/Q4).

**Firma:** ______________________  **Data:** __________

---

## D002 — Nessuna policy va su strada senza gate validator + firma
**Data proposta:** 2026-08-29 · **Stato:** DA FIRMARE

**Scelta proposta.** Regola permanente: una policy esce su strada **solo se** `asmile-sim-validator`
passa i gate (zero violazioni di linea rossa non verificate) **e** Daniele firma una voce dedicata
qui. Il validator propone go/no-go; non decide.

**Evidenza.** Linee rosse in `GLOSSARIO.md` (freno >60° inchioda; owner unico GPIO; envelope
velocità/decel). Principio guida del doppio: "in dubbio, non ottimizzare, aspetta".

**Firma:** ______________________  **Data:** __________

---

## D003 — Rendere ESEGUIBILE la pipeline e avviare lo stadio 1 sui video locali
**Data proposta:** 2026-08-29 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** La pipeline non resta un disegno: aggiungere un **runner eseguibile**
(`training/sim2real/pipeline.py` + `harvest.py`) che replica la ricetta sim2real di Microduck e
**avvia da solo lo stadio 1 (harvester)** sui video di guida gia' in locale sul Mac. Lo stadio 1 e'
l'unico che il runner esegue in autonomia — e' data-processing puro e additivo (indicizza, non tocca
strada / hardware / denaro / grezzi). Gli stadi 2–7 restano lavoro di agente dietro i gate (Q1–Q6 +
firma D001); la strada resta dietro D002. Il runner li elenca e li gaterizza, non li lancia.

**Evidenza (primo run, 2026-08-29).** Harvester girato su `segmentazione/da_segmentare/`:
**38/38 sessioni ammesse**, 0 static_rig, 5 low_light, 6 dropout, molte con sync_drift.
**~2.96 h in movimento** su 4.58 h registrate → `training/sim2real/corpus/corpus_index.json`
(+ manifest per sessione). Implicazione **Q1**: sopra la soglia per il **BC**, sotto ~5 h per un
**PPO** fedele → servono altre ore in movimento prima di fidarsi della fase 2. Mappatura completa
Microduck→runner in `docs/microduck_to_asmile_runner.md`.

**Deroghe/limiti.** Nessuno stadio oltre l'1 e' stato eseguito. Nessun modello addestrato, nessuna
policy prodotta, nessun test su strada. I gate 4–7 dipendono ancora da D001 non firmata e da
Q2 (MuJoCo/Mac), Q3 (frenate forti), Q4 (Speed PID), Q5 (stereo).

**Cosa serve per firmare.** Daniele conferma: (a) che lo stadio 1 possa girare in autonomia sui log
locali a ogni nuova sessione (zero costo marginale); (b) da quale stadio far ripartire la catena
(proposta: `asmile-event-miner` + `asmile-scene-reconstructor` sul corpus appena prodotto).

**Firma:** ______________________  **Data:** __________

---

## D004 — Banco di prova virtuale: rigiocare il modello sui video reali held-out
**Data proposta:** 2026-08-29 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Aggiungere un **banco di prova virtuale** (`training/vtest/`) che rigioca in
OPEN-LOOP il modello di guida che abbiamo gia' (`asmile_model_v4`) sui video di logging gia'
registrati e misura, frame per frame, quanto diverge dal guidatore umano. E' l'anello di
validazione che a Microduck **manca**: loro chiudono il sim2real gap a occhio (eval video,
rehearsal), senza metrica sim-vs-real; noi abbiamo video+sensori sincronizzati e possiamo
misurarlo. Catena di 4 agenti (`.claude/agents/asmile-vtest-*`): curator (held-out) → replayer
(shadow) → scorer (scheda P1-P9/A1-A7) → critic (verdetto go/no-go PROPOSTO). Complementare, non
alternativo, alla pipeline di training a 7 stadi (D001): quella costruisce il modello nel
simulatore, questo prova un modello gia' fatto contro la realta'.

**Evidenza (primo run, 2026-08-29).** Stadio 1 (curator) girato sul corpus: **9 sessioni held-out**,
~**0.6 h in movimento** tenute da parte, split per sessione deterministico, condizioni scarse
(`no_gps_fix`, `dropout`) incluse a forza. Stadio 2 (replayer) riusa `shadow_analyzer.py`, gira su
CPU senza torch (fallback numpy), in attesa di `cv2` sul Mac (comandi gia' stampati). Mappatura
Microduck→banco in `docs/microduck_vtest_banco_virtuale.md`; runbook: skill
`asmile-vtest-banco-virtuale`.

**Deroghe/limiti (dichiarati, non nascosti).** (1) **Leakage:** v4 e' stato addestrato prima dello
split → held-out `non_verificato` → il gap misurato e' un **limite inferiore** (ottimistico); per
un held-out pulito serve ri-addestrare tracciando le sessioni. (2) **Poche ore held-out** (~0.6 h):
statistiche fragili sui pattern rari. (3) **Depth grossolana** finche' non si ricalibra lo stereo
(Q5). Il banco e' OFFLINE: legge video, scrive report, **non pilota niente**.

**Cosa serve per firmare.** Daniele conferma: (a) che il banco possa girare in autonomia (curator +
replayer) su ogni modello candidato, essendo puro data-processing; (b) che il verdetto del critic
resti una PROPOSTA che alimenta D002 (strada) — nessuna policy esce dal banco alla strada senza
firma umana. **Linea rossa invariata:** una violazione non verificata (freno >60°, envelope
velocita'/decel, comando GPIO diretto) = no-go automatico.

**Firma:** ______________________  **Data:** __________

---

## D005 — Salvare in continuo sul Mac i logging CAN del raspi, finché è acceso
**Data proposta:** 2026-09-11 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Aggiungere uno strumento Mac-side (`deploy/sync_can_logs.sh`) che
**tira** (pull, sola lettura via rsync) dal raspi tutti i logging **CAN di oggi** — i CSV
sterzo VESC in `~/wip/logging/vesc/` più eventuali `candump*.log` — e continua a salvarli
**mentre crescono** (`--partial --inplace`, delta-transfer) in loop **finché il Pi resta
acceso**. Quando il Pi non risponde per `OFF_THRESHOLD` cicli di fila (default 6) conclude
"raspi spento" ed esce pulito. Filtro: percorso che contiene `vesc`/`can` **e** `mtime` di
oggi (`find -newermt "oggi 00:00"`). Destinazione fuori dal repo
(`~/asmile-data/can-logs/<host>/…`): sono dati del Pi, non codice, e restano fuori dai commit.

**Evidenza.** "Logging CAN" = ciò che gli script sterzo scrivono oggi: `LOG_DIR =
~/wip/logging/vesc` in `pi/steering/vesc_return_to_center_{duty,rpm}.py` (file
`return_duty_*.csv`, `return_rpm_*.csv`). SSH del Pi da `CLAUDE.md` (alias ssh `asmile2`, indirizzo in ~/.ssh/config sul Mac,
"IP may change on hotspot" → autodiscovery su alias+IP). Coerente con il TODO in memoria
(Speed PID + `vesc_return_to_center_rpm.py` deployato su asmile2). Logica verificata a secco
sul Mac: `find -print0` → `rsync --files-from --from0` ricrea la struttura, esclude i file
non-CAN e quelli non di oggi. Il Pi al momento non è raggiungibile da questo Mac (spento o
rete diversa) → nessun test end-to-end contro il Pi vivo.

**Deroghe/limiti (dichiarati).** (1) Solo **pull, sola lettura**: non scrive nulla sul raspi,
non fa reboot/shutdown (regola dura `CLAUDE.md`). (2) Non lanciato in autonomia: è uno
strumento che **Daniele avvia** quando vuole (`bash deploy/sync_can_logs.sh`, o `nohup … &`).
(3) `--append-verify` (più rapido sui log append-only) scartato a favore di `--partial
--inplace` (corretto anche se un file venisse riscritto). (4) Filtro CAN volutamente largo
(`*can*`) per non perdere `candump`; se cattura troppo, `ASMILE_LOG_ROOTS` lo restringe.

**Cosa serve per firmare.** Daniele conferma: (a) che il target "logging CAN" siano davvero i
CSV `~/wip/logging/vesc/` (+ candump) e non un altro path/bus; (b) la destinazione sul Mac
(`~/asmile-data/can-logs/`) va bene o preferisce altrove; (c) se vuole che parta da solo
(cron/login) invece che avviato a mano.

**Firma:** ______________________  **Data:** __________

---

## D006 — Mock del Pi 5 + test real-time della percezione (banco HW-less)
**Data proposta:** 2026-10-05 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Prima di benchmarkare il Perception Priority Scheduler sul Pi vero (G0),
dargli un **banco di prova HW-less**: un mock del Raspberry Pi 5 (`pi/mock/asmile_pi5_mock.py`)
con innestata la nostra sensoristica (camera stereo 2560x800 GREY @15fps, detector, IMU 0x68,
GPS ttyAMA3, INA219 0x40, encoder /tmp, VESC ttyAMA0, servo freno GPIO12), e una suite di test
(`pi/autonomous/test_perception_scheduler.py`) che esercita logica + tempo reale. Il mock usa la
filosofia duck-typed di `fake-rpi`/gpiozero `MockFactory` e gli indirizzi/porte reali di
`CLAUDE.md`. Gira con solo numpy (OpenCV opzionale). **Lo stesso file di test, puntato con
`--video` a una sessione reale sul Pi e con un detector ONNX, È il benchmark G0.**

**Evidenza (primo run, 2026-10-05, Mac senza OpenCV).** 8 test, tutti verdi. Il banco ha già
pescato un bug nello scaffold: `depth_requested` marcato ma mai azzerato → un track fuori dalla
top-K reclamava depth per sempre; fix minimo in `perception_scheduler.py` (azzera il flag ogni
frame). Il test real-time con detector simulato a 180 ms e detect-every=6 stima ~16 FPS
sostenibili (detector ammortizzato ~62 ms/frame, scheduling fisso trascurabile). Il mock del
freno rifiuta 65° (linea rossa idraulica) → la sicurezza è nel banco, non solo nei commenti.

**Deroghe/limiti (dichiarati).** (1) Il mock **non attua** nulla (VESC/servo registrano, non
muovono). (2) Gli **FPS del mock sintetico NON sono** gli FPS del Pi: scena leggera, niente
SGBM reale → serve a verificare logica e *andamento*, non il valore fisico. (3) Il verdetto
real-time vero resta G0 sul Pi, con video reale e detector ONNX. (4) Nessun attuatore, nessuna
strada: resta dietro D002 e la firma.

**Cosa serve per firmare.** Daniele conferma: (a) che il banco mock sia il gate *logico* prima
di G0 sul Pi (sì/no); (b) il profilo detector da emulare di default (ora 180 ms ≈ YOLOv8n-ONNX,
va bene?); (c) se gradisce che il test diventi parte fissa del runbook (lanciare il mock prima
di toccare il Pi).

**Firma:** ______________________  **Data:** __________

---

## D007 — Overlay FS read-only: togliere supercap + safe_shutdown alla radice (PROPOSTA 2026-10-27)

**Richiesta di Daniele:** rendere la root read-only con Overlay File System (raspi-config →
Performance → Overlay File System). Le scritture finiscono in RAM → puoi staccare la corrente
quando vuoi senza corrompere la SD. I dati da conservare su partizione separata (montata solo
quando serve) o in rete. Costo zero, nessun hardware. Chiede se così si leva supercap + tutto
il sistema di safe shutdown.

**Analisi (cosa scrive il Pi oggi).**
- **OS / root** (`/var/log`, `/var/lib/asmile` tombstone, apt, systemd): scritture sparse,
  nessuna critica durante la guida. `/tmp` ed encoder daemon sono già tmpfs (RAM).
- **safe_shutdown.py**: esiste SOLO per evitare che un power-cut corrompa la SD → mattone, Pi
  non boota, reflash. Scrive log/tombstone su root, uccide i recorder, `sync`, `shutdown -h`.
  Tutta la catena HW (GPIO26 + canale level-shifter + 2×LM74700 + 6.8Ω + drain MOSFET 2N2222/
  IRFZ44N + 22Ω + supercap 10F + buzzer-shutdown) serve a comprare ~secondi per quel sync.
- **Il cuore di Asmile**: logging continuo video stereo + CSV sensori (`dual_cam_recorder.py` →
  `~/training_sessions/`, `training_recorder.py` → `~/wip/recorder/`). GB/ora. **Questo NON può
  stare in RAM** (volatile + troppo grande): è l'unico vero dato da conservare.

**Verdetto.** SÌ: l'overlay elimina alla radice il motivo per cui esistono supercap +
safe_shutdown. Il *failure mode* cambia di categoria:
- Oggi: power-cut → rischio SD corrotta → **device morto** (catastrofico).
- Con overlay: root ro in RAM, boota sempre; power-cut → al massimo si perde **la coda della
  registrazione in corso** sulla partizione dati. Mai il device.
Si può togliere tutto il blocco hold-up/shutdown (HW + `safe_shutdown.service`), accettando quel
trade-off. È esattamente "complessità = problema mal inquadrato": un sistema HW+SW per curare un
sintomo (SD fragile in scrittura) che l'overlay cura alla causa.

**Condizione (il pezzo che resta).** La partizione dati che regge il logging va resa robusta,
sennò un power-cut mangia l'intera sessione (oggi `rpicam-vid --timeout 0` = **un unico file**):
1. Partizione dati separata ext4 (journal) montata rw solo per `~/wip/recorder`.
2. **Registrazione a segmenti corti** (es. nuovo file ogni 30–60s, `rpicam-vid --segment` o
   splitmux) + `fsync` a chiusura segmento. Power-cut → si perde solo l'ultimo segmento, il
   resto è integro e riproducibile. CSV: `flush`+`fsync` periodico (già fa flush).
3. Repo/codice vive su root (ro) — va bene, non cambia in guida. Deploy/OTA/git-pull: overlay
   OFF + reboot (il workflow standard overlay), poi ON per il campo.

**Guadagno:** zero rischio mattone, −supercap/−tutta la catena HW, −un service, −buzzer
shutdown. **Costo:** segmentare il recorder (SW, piccolo) + 1 partizione dati.

**Da firmare (3 scelte):** (a) ok a rimuovere supercap+safe_shutdown dopo che il recorder
segmenta? (b) dati su 2ª partizione della stessa SD o SSD/USB o rete? (c) overlay ON sempre in
campo, OFF solo per deploy — confermi questo workflow?

**Firma:** ______________________  **Data:** __________

---

## D009 — Pipeline agenti segmentazione→modello + orchestratore con casi dubbi a Daniele
**Data proposta:** 2026-10-30 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Accanto alla pipeline di anonimizzazione (`asmile-anon-*`, GDPR, D008),
aggiungere una **seconda** catena di agenti dedicati (`.claude/agents/asmile-seg-*`) che dal corpus
**anonimo** fa in autonomia: **[1] segmentazione** full-coverage → **[2] verifica** → **[3]
comprensione delle situazioni** (tassonomia fissa) → **[4] gestione strada-per-strada** (curriculum
+ data-gap + split held-out) → **[5] estrazione del modello** (bridge alla pipeline sim2real già
scritta → ONNX, pacchetto per «GamePlay»). **Sopra** c'è **[0] un orchestratore**
(`asmile-seg-orchestrator`) che guida la catena, tiene lo stato, e — cuore della richiesta —
**quando una situazione non è chiara la impacchetta (contesto di scena, mai PII) e la manda a
Daniele personalmente su Telegram**; alla sua risposta la reinietta come label/knowledge e la
catena prosegue. Contratto deterministico fra stadi via schemi JSON
(`training/perception_pipeline/schemas/`).

**Evidenza.** Voce di Daniele (2026-10-30). Riusa strumenti esistenti senza rifarli:
`training/segmentation/*` + `categories.yaml` (stadio 1), Energy-OOD dal
`segment_gate_jev_approach.md` (stadio 2), `driving_patterns.md` P1–P9/A1–A7 (stadio 3), CSV GPS
(stadio 4), **pipeline sim2real** (`asmile-sim2real-pipeline`) + banco `asmile-vtest-*` (stadio 5).
Scaffolding a terra: 6 agenti, skill `asmile-segmentazione-modello`, doc
`docs/pipeline_agenti_segmentazione_modello.md`, 6 schemi, 4 knowledge, cartelle deliverable +
coda `casi_dubbi/`. Coerente con la dottrina "l'umano dove il dato tace" e con D001/D002.

**Deroghe/limiti (dichiarati).** **Nessuno stadio è stato lanciato** (richiesta esplicita:
"prepara solo senza farlo girare, poi lo rivediamo appena abbiamo dei video freschi"). Input SOLO
anonimo (gira dopo `asmile-anon-*`). La pipeline **non attua** nulla e **non porta su strada**:
produce dati + un modello candidato con scheda. Il bersaglio «GamePlay» è **da confermare** (Q9).
Classi di regola (stop/semaforo/precedenza) ancora assenti da `categories.yaml` → molte situazioni
di regola cadranno in `unknown` → casi dubbi (Q10).

**Cosa serve per firmare.** Daniele conferma: (a) la forma della catena a 6 agenti + l'orchestratore
con il gate umano sui casi dubbi; (b) che i casi dubbi arrivino via **Telegram**, uno per uno, e che
il suo verdetto sia l'unica via per chiuderli; (c) cos'è «GamePlay» (Q9); (d) da quale blocco di
video freschi partire per il primo giro reale.

**Firma:** ______________________  **Data:** __________

---

## D010 — Due pipeline di calibrazione cam del logger (ChArUco a monitor + COLMAP), alternative all'auto-calib
**Data proposta:** 2026-10-31 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Accanto a `autorectify.py` (auto-calib **senza target**, costruita oggi),
aggiungere in `logger/depth/` **due pipeline di calibrazione** pronte al deploy, **intercambiabili**
perché scrivono tutte lo **stesso JSON** (`stereo_common.Calib`) → drop-in in `validate.py` /
`depth.py` / `drift_monitor.py` senza toccarli:
- **`calib_charuco.py`** ⭐ (consigliata): tabellone **ChArUco mostrato a monitor** → in ~mezz'ora
  calibra le **due camere + la stereo** in un colpo (`calibrateCameraCharuco` ×2 + `stereoCalibrate`
  a intrinseci fissi). Robusto al taglio dei bordi (marker con ID). Include `--make-board` per
  generare il PNG da schermo.
- **`calib_colmap.py`**: **SfM a ritroso senza target** — spezza la Camarray in due camere rigide
  (`single_camera_per_folder`), COLMAP stima intrinseci+pose, media la posa relativa L→R su tutti i
  frame. Serve il binario `colmap` + clip con texture/movimento.
- doc di confronto **`README_calibrazione.md`** + nota nel README esistente (additiva).

**Evidenza.** Voce di Daniele (2026-10-31): *"la calibrazione prepara anche questo, pronto al deploy
come alternativa… le strade restano due: COLMAP oppure il ChArUco a monitor, che ti consiglio…
manda un agente a studiare i due approcci e preparare le due pipeline, poi vediamo quale stima
meglio sul primo asmile-logger."* Coerente con la diagnosi del README depth (il problema è la
**calibrazione**, non il matcher: focale ~13% + `dy=3.75px`) e col principio del progetto
**baseline nota = scala metrica gratis**: entrambe le vie stimano `R,T` e **riscalano `|T|` a
200mm** (l'ancora), così la scala incerta del monitor/SfM non conta. Numeri del rig verificati in
doc (f≈930px, B=200mm, δd=¼px → ±3cm@5m, ±13cm@10m, ±50cm@20m). Smoke-test locale: entrambi gli
script compilano; ChArUco genera il board e la detect (CharucoDetector 4.10) trova i 24 angoli +
`matchImagePoints` OK.

**Deroghe/limiti (dichiarati).** **Nessuna calibrazione è stata eseguita su dati reali** (manca il
clip del primo logger acceso): le pipeline sono preparate e smoke-testate, non ancora "vinte" sul
muro. COLMAP richiede l'installazione del binario di sistema (non pip) e un clip ricco. La scelta
di **quale delle tre vie stima meglio** la fa Daniele coi numeri `err%` di `validate.py` (muro-test
col metro 1–10m) — vedi piano di prova in `README_calibrazione.md`. Nulla va su strada/training
senza firma.

**Cosa serve per firmare.** Daniele conferma: (a) tenere le **due vie** affiancate all'auto-calib,
tutte dietro lo stesso JSON; (b) **ChArUco come default** consigliato; (c) che il giudice fra le tre
resti `validate.py` sul muro-test del **primo asmile-logger**; (d) i parametri del tabellone
(default 7×5, DICT_5X5) o se preferisce un formato diverso per il suo monitor.

**Firma:** ______________________  **Data:** __________

---

## D011 — Encoder ruota #001: la scala si tara COL METRO (10 giri = 15.760 m), il GPS solo verifica
**Data proposta:** 2026-11-09 · **Autore:** doppio di Daniele (Claude) · **Stato:** FIRMATA 2026-11-30

**Scelta proposta.** Il riferimento della velocità encoder di #001 diventa la **misura di Daniele**:
10 giri completi di ruota = **15.760 m** (C = 1.5760 m). `m_per_count = 15.760 / Δcount` della spinta a
mano da 10 giri (script `agents/rapporti/encoder_taratura_metro.py rotolata`), al posto del fit GPS
del 07/11 (0.3374 m/giro-encoder, GPS a 1 Hz, errore mediano 4-6%). Il GPS (ora 10 Hz) resta come
**verifica** su ogni giro (`... giro`), anche per l'accelerazione. Deploy del nuovo
`encoder_calibration.json` solo dopo il vai, via asmile-sicurezza → asmile-deploy.

**Evidenza.** Voce di Daniele 2026-11-09 (*"15.760 mm coprono 10 giri completi di ruota… fai tutto…
passa ad asmile-capo"*). Il rapporto L0.encoder_ruota del 09/11 chiedeva proprio un riferimento di
distanza indipendente. Dalla misura: se il GPS aveva ragione, 4.67 giri encoder per giro ruota (la
nota "~6.3" nasceva dal placeholder 2.10 m) e la rotolata deve dare ≈765 000 count: test che
conferma o smentisce la scala attuale.

**Deroghe/limiti.** Rotolata non ancora trovata nei log scaricati (#001 offline durante il giro):
il numero finale arriva al rientro. Il campo `wheel_circum_m` resta "metri per giro encoder" (non
si rinomina per non toccare il limiter); la proposta aggiunge `ruota_circonferenza_m` e
`enc_giri_per_giro_ruota` per chiarezza.

**Cosa serve per firmare.** (a) metro come riferimento primario, GPS come verifica; (b) vai al deploy
del JSON quando verifica-critico dà PASSA e il giro sta sotto il 5%.

**Firma:** Daniele ("a posto - fallo", chat col capo)  **Data:** 2026-11-30

## D012 — Calibrazione camere: gate e metodo rivisti coi consigli di Daniele (per unità, prima #001)
**Data proposta:** 2026-11-09 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Scelta proposta.** Per ogni calib stereo per unità (prima #001, poi asmile-logger001):
(a) ChArUco su **pannello rigido** con lato misurato, shutter corto e gain fisso nella clip di calibrazione;
(b) **|T| non più riscalato a 200 mm**: dal tabellone, ROSSO fuori 200 mm ±3%, calibro se lo scarto supera l'1%;
(c) gate su viste tenute fuori: RMS mono <0.5 px, RMS stereo <1 px, dy p50 <0.5 / p95 <1 px in tutte le 9 zone;
(d) depth su griglia col metro 1-2-5-10 m × sx/centro/dx: centro ≤2% fino a 5 m e ≤3% a 10 m, bordi ≤3% a 2-5 m;
(e) modello scelto sulle viste tenute fuori fra rational, rational+prism, rational+prism+tilted (fisheye solo se il FOV misurato è >100°);
(f) export YAML OpenCV + mappe di rettifica accanto al JSON; la calib si sostituisce solo col PASSA di asmile-calib-critico
e se nessun punto del banco fisso peggiora.

**Evidenza.** Consigli di Daniele del 2026-11-09 sera; bordi #001 oggi +4…+17% e dy −4 px a sinistra
(`agents/rapporti/calib_001_vicino_bordi_20261109.md`); sintetico VERDE con 9 zone e ROSSO col solo centro; correzioni
del critico (riscalatura di T tautologica, falso verde coi file scambiati). Mappa completa:
`agents/rapporti/calib_consigli_daniele_REVISIONE_20261109.md`.

**Deroghe/limiti.** Il ≤3% ai bordi su dati veri NON è verificato. Le soglie depth ai bordi si allineano a quelle della
SOLUZIONE_DEFINITIVA (punto 2 da firmare lì). Q11 (dima fornitore vs stazione nostra) resta aperta.

**Cosa serve per firmare.** (a) soglie della tabella; (b) ok alla sessione di ~15 min con tabellone rigido su #001.

**Firma:** ______________________  **Data:** __________

---

## D012 — FIRMA di Daniele (2026-11-09 sera): gate FIRMATI con leggeri aggiustamenti
**Stato:** FIRMATO (voce di Daniele, testo integrale nel mandato `agents/rapporti/calib_punto_A_MANDATO_20261109.md`)

Soglie accettate come **obiettivo operativo**, tutte come proposte in D012 §(c)(d), con queste precisazioni di Daniele:
- RMS mono < 0.5 px e RMS stereo < 1 px **sulle viste tenute fuori**: OK.
- **dy p95 < 1 px in tutte le 9 zone: OK e PRIORITARIO.** Il −4 px a sinistra è il segnale più importante da eliminare.
- Baseline 200 mm ±3% **misurata, non forzata**; fuori di oltre ±1% → misura col calibro **e annotazione**.
- Depth centro ≤2% a 5 m, ≤3% a 10 m: OK (già quasi raggiunto).
- Depth bordi ≤3% a 2-5 m: OK come target; **gate più critico della sessione B** (non verificato su dati veri).
- **Sync p95 Δt < 1 ms: OK e molto importante — scarto AUTOMATICO delle coppie oltre soglia.**
- Aggiunta (non bloccante): dopo il fit riportare anche l'errore depth **ai bordi a 1 m e a 10 m**, per capire se
  rational+prism+tilted corregge davvero l'inclinazione del sensore.
- Il test sintetico col sensore inclinato diventa **regressione automatica** a ogni modifica del codice di calibrazione.
- Sessione B (15 min, tabellone A2 rigido, lato misurato, 40-60 viste ferme 20-40°, 9 zone su entrambe le camere,
  shutter corto + gain fisso solo come comando di registrazione, griglia 12 punti con spostamento laterale in cm): **OK, procedi.**
- Dopo il fit → CANDIDATO → critico. Si sostituisce solo se passa **tutti** i gate D012 e nessun punto del banco fisso peggiora.

**Ordine firmato:** A (codice sul Mac, agli agenti dell'istanza calib) → B (sessione su #001) → fit → CANDIDATO → gate D012.
Solo dopo il PASSA: depth/segmentazione sulle immagini rettificate, poi logger001 + smonta/rimonta ×3.

**Firma:** Daniele (testo, 2026-11-09)

## D013 — Q11 chiusa: "jig fisso" = dima del FORNITORE + nostro script di collaudo a campione
**Data:** 2026-11-09 · **Stato:** FIRMATO (risposta di Daniele a Q11)

**Scelta.** Per i 15.000 non si riapre una stazione di calibrazione nostra. La ripetibilità meccanica sta nel **contratto
di fornitura** (tolleranze scritte nella RdO: baseline, parallelismo, inclinazione sensore). Il nostro valore è lo
**script di verifica automatica** (collaudo a campione del file del fornitore) + fine-tuning online / allievo robusto ai
piccoli errori residui, come già in `calib_SOLUZIONE_DEFINITIVA_20261109.md`.

**Ordine.** Il collaudo a campione si automatizza solo dopo aver validato il metodo su #001 → logger001 → 3-5 monoblocchi.

**Deroga prevista.** Se in industrializzazione la dima del fornitore non tiene le tolleranze, allora si valuta una
stazione nostra — **non ora**.

**Firma:** Daniele (testo, 2026-11-09)

## D014 — Autonomia negli acquisti: account e password da solo, Amazon con indirizzo e carta imposti, clic finale con l'ok
**Data proposta:** 2026-11-14 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Voce di Daniele (2026-11-14).** Per gli acquisti (primo caso: BOM del logger hw_v2, `logger/hw_v2/acquisti/`) il
doppio deve entrare nei siti, registrarsi, tenere le password nel Portachiavi, oppure procedere come ospite; su Amazon
Daniele passa il primo accesso in Playwright, poi il doppio si arrangia — con **indirizzo "Rinaldi Daniele, via San
Carlo 25" e la carta giusta**, perché sull'account ci sono più carte e più indirizzi.

**Scelta proposta.**
1. **Da solo, senza chiedere:** cercare e confrontare (`cerca_prezzi.py`), creare account (ospite se possibile),
   generare e salvare password nel Portachiavi (`account.py`), riempire e svuotare il carrello Amazon, andare al
   checkout e imporre indirizzo + carta (`amazon.py prepara`).
2. **Con l'ok di Daniele, per ogni ordine:** il clic su "Acquista ora". L'ok è un messaggio con il **totale**;
   `amazon.py compra` compra solo se totale (al centesimo), indirizzo e carta coincidono. Motivo: tocca denaro
   (CLAUDE.md, §10 guida voce; `ACCESSI.md` → chiedi prima di toccare denaro). Evidenza: il checkout Amazon cambia
   pagina spesso e la carta sbagliata su un account condiviso è un errore che costa più del messaggio.
3. **Mai:** salvare numeri di carta (si usano solo quelle già sull'account, riconosciute dalle ultime 4 cifre),
   cambiare impostazioni/password dell'account Amazon, abbonarsi a Prime o a prove gratuite, accettare termini a
   pagamento.

**Deroga possibile (da decidere da Daniele, Q12):** una soglia sotto cui il doppio compra senza chiedere quando la
lista è già approvata (es. ordine ≤ N € dalla lista che hai già visto).

**Strumenti.** `.claude/skills/compra-miglior-prezzo/{account.py, amazon.py, SKILL.md}`; accessi in `~/progetti/ACCESSI.md`.
Provato da ospite il 2026-11-14: stato, aggiungi, carrello, svuota. Checkout vero NON ancora provato (manca login).

**Firma:**

## D015 — logger02: chiave Tailscale fuori dal firmware, .bin fuori da git, storia ripulita
**Data proposta:** 2026-11-17 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE (solo il punto 4)

**Voce di Daniele (2026-11-17).** GitHub secret scanning: Tailscale key esposta in
`logger02/rilasci/logger02_38fd492f-dirty.bin`, commit 02e5b2a3. Revocare e rigenerare, togliere il .bin dal repo e
dalla storia, la chiave non deve più essere compilata nel firmware.

**Fatti verificati.**
- Era una **auth key monouso** (`tskey-auth-krFxNy…`), compilata da `CONFIG_L02_TS_AUTHKEY` (`sdkconfig.defaults.local`
  → `sdkconfig` → stringa in chiaro nel .bin). Le password wifi NON sono nel .bin (controllato).
- Pannello Tailscale (17/11 21:15): **nessuna auth key valida**, quella esposta è «invalidated» (consumata dalla A
  alla prima registrazione). Macchine nel tailnet: solo le 5 note (asmile-001, asmile-logger, logger02, Mac,
  raspberrypi-stramba) → nessuno è entrato. La revoca è già di fatto avvenuta.
- Il .bin è solo nel commit 02e5b2a3 (punta di `main`, già su GitHub); nessun altro ramo lo contiene.

**Fatto (reversibile, locale).**
1. Firmware: chiave letta dalla NVS (`logger02`/`ts_key`), endpoint `POST /tskey` solo-scrittura,
   `CONFIG_L02_TS_AUTHKEY` tolto dal Kconfig e dai file locali. Senza chiave MicroLink si ricollega con le chiavi
   macchina (già registrata, scadenza disattivata). Compilato: il nuovo .bin non ha chiavi. **NON ancora caricato.**
2. `rilasci/` in `.gitignore`, .bin tolto dall'indice (resta sul Mac); `ota.sh` blocca un .bin con segreti
   (`controlla_segreti.sh`); `chiave_tailscale.sh` per rimettere la chiave nella NVS quando serve.
3. **Nuova chiave NON generata ora**: la A non ne ha bisogno, e una chiave che aspetta (max 90 giorni) è solo un
   segreto in più in giro. Si genera al momento, monouso e a scadenza 1 giorno, con i passi in `chiave_tailscale.sh`.

**Da firmare (4).** Riscrivere la storia di GitHub e force push: `FIRMA=D015 bash projects/asmile/logger02/purga_storia_bin.sh`.
Prova a secco OK: cambia solo 02e5b2a3 (hash precedenti intatti fino a 38fd492f), nessuna `tskey-` in nessun oggetto.
Costo: chi ha `main` dopo 02e5b2a3 (Mac, eventuali Pi) deve riallinearsi (`git rebase --onto origin/main 02e5b2a3 main`);
fermare gli agenti che fanno push durante. Alternativa: non riscrivere (la chiave è morta) e chiudere l'avviso come «Revoked».
Dopo: chiudere l'avviso su GitHub come «Revoked»; primo OTA del firmware nuovo sulla A guardando che torni sul suo IP Tailscale (in logger02/flotta.csv, locale).

**Firma:**

---

## D016 — logger HW3: LED KY-016 che respira col colore della batteria + stato di carica della flotta dal Mac
**Data proposta:** 2026-11-26 · **Autore:** doppio di Daniele (Claude) · **Stato:** DA FIRMARE

**Voce di Daniele (2026-11-26).** «Fai preparare lo script per vedere lo stato di carica del logger 02 e poi di tutti gli
altri della flotta. Voglio che il led respiri, quindi in deep breath. Verde da 3,6 a 4,2 V; da 3,3 a 3,6 V arancione;
da 3,1 a 3,3 V rosso, da ricaricare.»

**Fatto (locale, niente caricato, niente push).**
1. Firmware (`logger02/firmware/main/`): `logger02_led_logic.h` (fasce, isteresi 0,03 V, respiro exp(-cos) 8 s, logica
   pura) + `logger02_led.c` (3 canali LEDC sulla A, 50 Hz) + hook: si accende subito dopo il controllo batteria
   all'avvio, si spegne in `spegni_periferiche()` prima di ogni sonno, colore in `/api/stato` → `imu.led`.
   Tensione = quella vera tarata (25/11), media 5 s. Prova sul Mac: `host_test/test_led_logic.c`, 30/30 ok.
   Compilato in copia separata `~/esp/l02_led/fw` (il `firmware/build` di `ota.sh` NON toccato).
2. Mac: `logger02/batteria_flotta.py` — una GET per logger alla A (Tailscale), tensione + colore; se dorme, ultima
   tensione nota dai CSV IMU scaricati. Provato 26/11: logger02 3,72 V → verde.
3. Cablaggio per contatto in `logger/hw3/PIN_logger002.md`: R pin 29 (GPIO33), G pin 31 (GPIO26), B pin 33 (GPIO48), − pin 30.

**Scelte mie da confermare (A-E).**
- A. Pin 29/31/33/30 (liberi, vicini, nessuno di strapping).
- B. Respiro 4 s su + 4 s giù, luminosità massima 60 %.
- C. Batteria non leggibile → LED spento (non invento un colore). Fra 3,0 e 3,1 V da accesa → rosso (sotto 3,0 si spegne).
- D. In deep sleep il LED è spento (un LED acceso in sonno svuoterebbe il pacco in garage): si vede solo da sveglio.
- E. Il "respiro" è uguale per i tre colori; il rosso non lampeggia più veloce (non chiesto).

**Per caricarlo.** KY-016 cablato sulla A → `bash logger02/ota.sh` SOLO su logger02 (regola ferrea 18/11), commit+push
prima. La flotta solo dopo la tua prova, con `OK_DANIELE=... ota_flotta.sh`. Logger001 (Pi, pacco diverso, avviso
Telegram sotto 10 V) resta fuori.

**Firma:**

---

## D017 — Risposte di Daniele alla revisione della fonderia (agentic-foundry) del 14/12
**Data:** 2026-12-14 · **Autore:** Daniele (pagina risposte), trascritto dal doppio (Claude) · **Stato:** DECISO DA DANIELE (punti aperti segnati)

**Voce di Daniele (2026-12-14, pagina risposte).** Dettaglio parola per parola nel rapporto locale della fonderia (non in git).

1. **Comando freno/sterzo/Asmile:** vale una regola sola sul controllo del codice all'avvio: il codice che parte deve essere quello approvato da Daniele (meccanismo: dettaglio in locale).
2. **Firma = via al deploy:** resta, ma prima di FIRMO si mostra una scheda con cosa cambia e i BLOCK aperti.
3. **Encoder ruota morto:** va corretto — in emergenza si frena lo stesso, con la velocità da un'altra fonte (fallback).
4. **Freno muto:** «dev'esserci un servizio di fallback che copre» (da progettare).
5. **Dati pubblici:** togliere dal repo pubblico il censimento con le email personali e i file di sicurezza.
6. **Registro unico:** una regola vale solo se ha la sua riga datata in questo DECISION_LOG.
7. **Giro dell'11/12:** si usa per correggere Asmile col maestro (non è giro d'esame).
8. **Costi Claude:** abbonamento.

**Aperti:** IMU morta = 25° (Daniele lo valuta sui giri veri, decelerazione stimata dai fotogrammi); "solo ombra fino alla chiusura" (Daniele sta sistemando il limiter muto); oscuratore volti / HF pubblico (non risposto).

## D018 — Decisioni di Daniele del 14/12 per Asmile v1.2.3 (dai video del giro 11/12, pagine episodi/dubbi/emergenze e chat)
**Data:** 2026-12-14 · **Autore:** Daniele (pagine risposte + chat), trascritto dal doppio (Claude) · **Stato:** DECISO DA DANIELE
Fonti: training/set_manovre/risposte_daniele_session_20261211_143045.jsonl (episodi 9000-9062, dubbi 9501-9511, emergenze 9600-9604), training/virtuale/regole_da_daniele_giro_1112.md, agents/lezioni/daniele.md.

1. **Sterzo:** non deve mai tirare contro un muro; nelle vie strette stare al centro fra i muri, se non c'e' margine niente sterzo e rallentare.
2. **Ostacolo nel corridoio davanti:** frenata dolce vera e tenuta, emergenza se lo spazio d'arresto non basta; muro che resta di lato (parallelo) = niente frenata.
3. **Paletto davanti:** frenare sempre. **Macchina ferma di lato / fuori dal percorso:** niente. **Muro davanti in curva dentro lo spazio di frenata:** frenare.
4. **Segui chi ti precede:** distanza e velocita' di chi sta davanti, rallentare se serve; quando esce dal corridoio e non c'e' altro, nessuna frenata residua.
5. **Macchina contro:** frenare molto prima (episodio 9603). Emergenze dove bastava rallentare/sterzare (9600, 9604): tolte.
6. **Velocita' di riserva:** Asmile usa la stessa scelta delle fonti del limiter; con fonte di riserva vale il tetto normale del freno (niente 15 gradi).
7. **Freno:** il limiter (master) deve sempre funzionare; un secondo servizio di riserva subentra solo se il limiter manca 3 battiti di fila, riprendendo dallo stato del limiter, senza mai due comandi al servo; il limiter riprende dopo circa 1 s stabile.
8. **Controllo dello sterzo da giroscopio e camere:** solo di riserva; corregge lo zero in corsa solo se l'encoder sterzo e' KO o incoerente, con avviso buzzer prima. Suoni diversi per ogni avviso.
9. **Zeri sterzo 14/12:** mattina centro 6491 (SX 1748, DX 11116); pomeriggio, dopo uno scivolamento di ~10 gradi, centro 7451 (SX 2786, DX 12354): «segna questo 0 come centrale».
10. **Firma:** la schermata FIRMA mostra cosa migliora rispetto alla versione precedente; a fine deploy elenco nel terminale di cosa e' stato aggiornato.
11. **Prossimo giro:** azionamenti nuovi ATTIVI (niente sola registrazione); niente prova a banco: si guardano i registri dopo il giro.
12. **Test vecchi del regolatore 24/11:** non si toccano.
13. **Stop a terra:** la copia della segmentazione allenata sugli stop dell'11/12 NON entra (peggiora la linea di stop sul banco fisso); prima correggere il maestro.

## D019 — Nomi e divisione dei servizi del freno (Daniele 14/12 sera)
**Data:** 2026-12-14 · **Autore:** Daniele (chat), trascritto dal doppio (Claude) · **Stato:** DECISO DA DANIELE, da realizzare dopo la v1.2.5
1. Il freno ha **un solo padrone**; nomi e confini dei servizi del freno decisi da Daniele (dettaglio in locale).
2. Le frenate chieste da Asmile le esegue un servizio dedicato, con un percorso di sicurezza (dettaglio in locale).
3. Il limite di velocita' a 20 km/h esce dal limiter e diventa un servizio piccolo a parte, **speedlimiter**: frena solo sopra la soglia, con la velocita' dall'encoder ruota e, di riserva, dalle fonti del limiter di oggi (GPS/BLE/IMU).
4. Asmile resta il filo conduttore: i 7 comparti decidono, le regole deterministiche finali chiedono; i servizi eseguono con i loro limiti; il master switch sta sopra tutti.
5. Se avoid collision e speedlimiter chiedono insieme, il freno esegue la frenata PIU' FORTE dei due (Daniele 14/12 sera: «ok, poi vediamo se funziona bene o lo miglioriamo»).

## D020 — Frenata in curva (Daniele 14/12 sera, risposte sul giro 14/12 episodi 9000-9007)
**Data:** 2026-12-14 · **Autore:** Daniele (pagina episodi session_20261214_142603), trascritto dal doppio (Claude) · **Stato:** DECISO DA DANIELE — sostituisce la 9503 e la toppa della v1.2.4 (B3 senza frenata in curva)
Parole: «stai andando contro un muro! devi frenare!» (9000) · «non hai margine per sterzare! devi frenare!» (9001) · «non è che se curvo non freni perché c'è un muro: se è distante ma si avvicina compatibilmente con il corridoio e poi si allontana dopo aver fatto un tot di gradi della curva è ok. Non è che non freni se c'è un ostacolo in curva!» (9003) · «frenata giusta, ma la versione che girava non ha frenato granché» (9007).
1. In curva un ostacolo/muro si giudica NEL TEMPO rispetto al corridoio CURVO: se mentre giro il muro esce dal corridoio (si allontana dopo qualche grado di curva) e' la curva -> niente frenata.
2. Se il muro RESTA nel corridoio curvo e si AVVICINA (distanza che cala, tempo al contatto che scende) -> frenare, anche in curva; se non c'e' margine per sterzare -> frenare fino a fermi.
3. Quando la frenata e' giusta deve essere VERA (non una richiesta che non morde): frenata tenuta fino a che il pericolo resta.
4. Vale per OGNI cosa contro cui si puo' collidere, non solo il muro: muro, paletto, auto, persona, ringhiera, fioriera, qualunque altro segmento/ostacolo (Daniele 14/12: «muro o altro ostacolo! altro segmento contro cui possiamo collidere!»).

## D021 — Metodo per migliorare un segmento di Asmile (Daniele 14/12)
**Data:** 2026-12-14 · **Autore:** Daniele (chat) · **Stato:** DECISO DA DANIELE
Per ogni segmento da migliorare adesso: segmentazione in uso CONGELATA (altre classi identiche), PICCOLA TESTA SEPARATA solo per quel segmento, esempi negativi, regole esistenti a filtrare i falsi, ms misurati sul Pi; entra solo se migliora senza aggiungere errori nel corridoio. Quando le teste funzionano: una versione nuova e pulita di Asmile riallenata che le assorbe. Primo caso: stop (linea a terra + cartello) per la v1.2.5.

## D022 — Centro dello sterzo dal giroscopio (Daniele 14/12 sera)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE («mi fido, ok»)
Centro encoder sterzo #001 = 7680 (misurato col giroscopio in marcia dritta nel giro delle 14:32), non 7451 (manubrio a occhio, +2,2 gradi). Finecorsa invariati SX 2786 / DX 12354: i finecorsa software stanno un po' dentro quelli meccanici, va bene cosi'. Entra sul Pi con la v1.2.5 firmata (il file delle epoche fa parte del pacchetto firmato).

## D023 — Tempo massimo di azionamento (Daniele 14/12 sera)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE
«Azionamento max 0,2 s dopo il fotogramma» (dopo il giro delle 14:32: «ho avuto la percezione di frenate in ritardo, e stavo andando davvero piano, non va assolutamente bene»). Dal tempo del fotogramma al comando all'attuatore: MASSIMO 200 ms (non la media). Misurato e registrato a ogni richiesta in ogni versione (fotogramma -> decisione -> limiter -> primo comando servo -> morso). Misura del 14/12: decisione p50 267 ms, max 423 ms: fuori.

## D024 — Via il vecchio avoid dal ciclo di Asmile (Daniele 14/12 sera)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE («togli avoid che è stato sostituito»)
Il vecchio percorso avoid (non comanda, sostituito dalle regole v1.2) si toglie dal ciclo di bordo di Asmile: costava ~58 ms per decisione prima delle regole che comandano. Resta come libreria solo cio' che serve (compensazione del ritardo, scrittura al limiter). Va nella v1.2.5 se le decisioni sul giro registrato restano identiche.

## D025 — Sterzo in curva (Daniele 14/12 sera, giro 16:38)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE
«Le correzioni allo sterzo mi sembravano poche e quelle in curva inutili: stavo facendo la curva bene.»
1. In curva, se Daniele sta facendo la curva bene (il corridoio curvo non porta contro nessun ostacolo entro lo spazio per sterzare/frenare), Asmile NON corregge lo sterzo. Corregge solo se l'ostacolo resta nel corridoio curvo e si avvicina (come D020 per il freno).
2. Le correzioni utili devono partire davvero: il tremolio del manubrio (0,1-0,4 gradi) non deve fermarle (verso sbagliato solo oltre 1 grado).

## D026 — Risposte ai dubbi dei giri 14:26 e 16:38 (Daniele 14/12 sera)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE · Fonti: risposte 9700-9702 (session_20261214_142603), 9800-9803 (session_20261214_163805)
- Principio (9700-9702): «Asmile non deve voler andare [da una parte]. Deve guardare il corridoio e da lì capire cosa fare: frenare o correggere lo sterzo. [...] Deve seguire il corridoio e azionare di conseguenza.» Nel caso 14:33:50: Daniele ha allargato la curva a sinistra spostandosi il più possibile a destra per avere margine, ed era corretto che Asmile sterzasse a sinistra per allontanarlo dal muro.
- 9800 (vetrina 16:40:26): «stavo allargando la curva e ho fatto la curva, potevi rallentare» -> rallentare, non frenare.
- 9801 (griglia 16:39:16): frenare giusto, «e anche muro: dovevi sterzare e rallentare».
- 9802 (curva 16:39:30): «mi hai tenuto troppo lo sterzo durante la curva» -> in curva correzioni brevi, non tenute.
- 9803 (curva 16:38:52, muro 1,8 m): giusto frenare, «hai frenato poco! devi frenare meglio» -> frenata più decisa quando il muro è vicino.
- Precisazione di Daniele: queste regole valgono IN GENERALE per gli ostacoli nel corridoio, non per i singoli segmenti (vetrina, griglia, muro): ostacolo nel corridoio in curva fatta bene -> rallentare; ostacolo che resta e si avvicina -> frenare (più forte se vicino) e sterzare via dall'ostacolo, con correzioni brevi; sempre guardando il corridoio.

## D027 — Lo sterzo deve arrivare a quello che Asmile comanda (Daniele 14/12 sera, giro v1.2.6)
**Data:** 2026-12-14 · **Stato:** DECISO DA DANIELE
«Hai fatto bene in tante occasioni di frenate, ne hai perse altre; con lo sterzo lo tieni troppo e troppo poco: devi azionarlo per arrivare a quello che Asmile comanda (o impariamo a comandare).»
- Lo sterzo è un controllo di POSIZIONE sul comando di Asmile: arriva all'angolo/spostamento chiesto, lo tiene solo finché serve, poi molla; né oltre né sotto.
- Se il motore non ci arriva bene, si impara il modello dell'attuatore dello sterzo (risposta vera: corrente -> manubrio) e lo si usa per comandarlo.
- Il maestro misura in ogni giro: comando di Asmile -> manubrio ottenuto (troppo, troppo poco, tenuto troppo).

## D028 — Note di Daniele sul video del giro 14/12 18:13 (v1.2.6) e risposte ai dubbi 9900-9903
**Data:** 2026-12-15 (note scritte la sera del 14/12) · **Stato:** DECISO DA DANIELE · Fonte: training/set_manovre/risposte_daniele_session_20261214_181315.jsonl (9900-9903 e note "rivedi" 2001014-2007555)
1. **Ostacolo che CONVERGE nel corridoio (persone, auto, qualunque cosa) vicino = EMERGENZA** (18:19:06 «persone che entrano nel corridoio molto vicine: emergenza»; 18:21:06 «macchina che entra nel corridoio: emergenza, MA valuta i tempi di reazione rispetto ai tempi di frenata»; 18:21:50 «qui doveva frenare, per poco la metto sotto»).
2. **Muro/ostacolo DRITTO davanti nel corridoio = frenare** (18:14:57, 18:22:19 muro e finestra con inferriate, 18:22:49 «stiamo andando dritti contro un muro!!!»).
3. **Muro in curva**: tenerlo d'occhio nel tempo; rallentare PRIMA della curva se ci si avvicina, rilasciare se la curva allontana (18:19:16). Conferma D020.
4. **Non fermare senza motivo**: se il corridoio passa accanto alle auto parcheggiate o tra i paletti, al massimo rallentare un poco e tenere la direzione giusta con lo sterzo, MAI fermare (18:21:34, 18:25:25, 18:18:07 «più che rallentarmi mi ha fermato, e in ritardo»). Niente "veicolo che entra di lato" quando di lato è tutto fermo (18:25:34).
5. **Sterzo**: non tenere curvato a lungo (18:18:00 «troppo tempo a sx»), non correggere quando la strada va dritta e si è già dritti (18:19:57); tenere meglio la distanza dai muri (9903). Bene: rallentare e centrare tra i paletti (18:25:51), solo un po' prima.
6. **Persona al centro lontana (8-12 m)**: rallentare e passarle piano a lato (9901).
7. **Gruppo fermo davanti, fermati in tempo**: lasciare così (9902). Manubrio girato davanti al muro a 18:14:44 lo girava Daniele (9900).

## D029 — Sterzo v1.2.7: tetto 35 A con rilascio immediato, 8 gradi, niente limite di 2 s; ombra larga fino a 40 gradi (Daniele 15/12)
**Data:** 2026-12-15 · **Stato:** DECISO DA DANIELE · Base: tabella corse giro 14/12 18:13 (training/virtuale/sterzo_corse_giro_1412c.csv)
1. **Tetto di corrente delle correzioni 35 A** (fasi). Se si arriva a 35 A si MOLLA SUBITO il comando; se serve ancora si riprende dopo 0,2 s.
2. **Ampiezza massima attiva 8 gradi** di manubrio nella v1.2.7 (oggi 6), a patto di non sbagliare mai la direzione.
3. **Niente limite fisso di 2 s**: le correzioni dai muri restano rapide, ma in una curva ampia lo sterzo deve poter accompagnare tutta la curva.
4. **In OMBRA** (registra senza comandare): come Asmile comanderebbe lo sterzo con movimenti ampi fino a 40 gradi e tempo illimitato in curva; le velocità di azionamento (gradi/s, A) si ricavano dai log veri delle corse.
5. Resta D027: arrivare a quello che chiede Asmile, rilasciare appena arrivato.

## D030 — La scrittura su SD non deve interferire con Asmile, neanche per 1 ms (Daniele 15/12)
**Data:** 2026-12-15 · **Stato:** DECISO DA DANIELE · Causa: pausa ogni ~31 s del giro 14/12 18:13 (fsync nel ciclo di sensor_hub e di Asmile + scarico del video del kernel)
«La scrittura non deve interferire con Asmile neanche per 1 ms. Fixa e testa che tutto funzioni, poi modifichiamo sul Pi. La v1.2.7 dovrà girare con questo fixato; poi repo e HF in pari con la v1.2.7.»
1. Nel processo di Asmile (e nei cicli di sensor_hub, avoid collision, esecutori del freno, sterzo) NESSUNA operazione su SD: né write, né flush, né fsync, né open/rename di file su /data. Solo memoria (/dev/shm, code non bloccanti); a scrivere su SD è un processo separato, a priorità di I/O più bassa.
2. Se il processo che scrive resta indietro, Asmile NON aspetta: scarta e conta (mai bloccarsi).
3. Prova obbligatoria prima di ogni firma: tempi di ogni ciclo di Asmile e dei sensori CON carico di scrittura pesante e SENZA, sullo stesso video; la differenza deve essere sotto 1 ms (p50, p99, max); fotogrammi persi zero. La stessa prova sul Pi al primo ON (on-check) e nei registri di ogni giro (indicatore "ritardi da SD").
4. Vale per ogni versione futura.
**D030 precisazione (Daniele 15/12):** «non deve essere meno di 1 ms: devono essere cose separate che non rallentano Asmile in nessun modo». Quindi il criterio NON è "< 1 ms": la scrittura deve essere un processo SEPARATO (su un core diverso da Asmile, con memoria propria) e i tempi di Asmile con carico di scrittura devono essere indistinguibili da quelli senza carico (differenza dentro il rumore di misura di due corse uguali senza carico). Il buffer in RAM verso lo scrittore va dimensionato per minuti di registro, così nessuna riga si perde; Asmile comunque non aspetta mai.

## D031 — Risposte ai dubbi 9950-9954 sulla v1.2.7 + «smetti di chiedere e fai» (Daniele 15/12)
**Data:** 2026-12-15 · **Stato:** DECISO DA DANIELE
1. 9950 (11/12 14:46:27, curva con muri e auto accanto): NON frenare se c'è spazio per passare; se serve, lo sterzo tiene il corridoio corretto e la distanza dai muri.
2. 9951 (persone che entrano da destra a 1,3-1,8 m): emergenza giusta.
3. 9952 (bici a 1,8 m "che entra"): la bici era FERMA, non entrava: E4 deve usare il moto proprio VERO dell'oggetto (nel mondo, togliendo il moto e la sterzata della bici), non quello apparente.
4. 9953 (bici a 1,8 m davanti all'arrivo a casa, Daniele frena piano): decide il maestro → frenata proporzionale (decel come Daniele), non emergenza, se il tempo al contatto lo permette.
5. 9954: giudicare nel tempo il muro in curva va bene (conferma D020).
6. **«Smetti di chiedere e fai»:** sulle scelte tecniche e sui dubbi che il maestro sa risolvere coi dati, il capo decide e procede; a Daniele si porta solo ciò che tocca linee rosse o regole sue esplicite. Decisioni del capo in questa riga: pre-carica del freno (a) contatto imparato dai giri e (b) pre-carica con ostacolo nel corridoio dentro lo spazio di frenata: SÌ nella v1.2.7; (c) salita veloce del servo in emergenza: NO (regola della rampa di Daniele, 9902 «lascia così»). Sterzo v1.2.7: le due aggiunte (non riportare indietro il manubrio oltre il target dal lato chiesto; corse arrivate fuori dal limite di 3 per episodio): SÌ.
**D030 decisioni del capo (15/12, D031.6 «smetti di chiedere e fai»):** processi di guida e scrittura su SD separati per core e priorità; i cicli di guida leggono gli interruttori dalla memoria, non dalla SD; se mancano o sono vecchi vale lo stato sicuro. Il giudizio vero è la prova D030 sul Pi. Dettaglio in locale.
**D030 decisioni del capo, seconda parte (15/12):** confermate le eccezioni su core e priorità (camere, controllo al primo ON, interruttori); da misurare sul Pi i fotogrammi persi. Dettaglio in locale. Audit sicurezza: nessun BLOCK.
**D031 decisioni del capo (15/12 pomeriggio):** contatto delle pastiglie 24 gradi (il più basso dei giri, apposta), pre-carica a 21 gradi, scadenza 21/12 e ricalcolo dopo ogni giro (prove/contatto_dai_giri.py); sterzo della regola CC (verso il centro del varco) in OMBRA nella v1.2.7 finché la direzione non è verificata sui video; resta attiva la parte "niente frenata per ciò che è accanto se la bici passa".
**D031 cambio di Daniele (15/12 pomeriggio):** «in questa v1.2.7 metti tutte le sterzate, poi ti dico io come si comporta»: anche lo sterzo della regola CC è ATTIVO (sostituisce la decisione del capo di tenerlo in ombra), sempre nei limiti sterzo v1.2.7 (8 gradi, 35 A). L'ombra larga fino a 40 gradi resta ombra (D029).

## D032 — Freno E sterzo: i comandi di Asmile devono arrivare sempre (Daniele 15/12)
**Data:** 2026-12-15 · **Stato:** DECISO DA DANIELE
«Freno e sterzo: entrambi i comandi devono arrivare, sempre.» Poi si valuta se serve ridondanza (dettaglio in locale).
- La prova della catena intera prima di ogni firma copre freno E sterzo: richieste fatte = richieste arrivate all'esecutore, anche nei casi difficili (dettaglio in locale).
- Un controllo all'accensione verifica entrambi i canali (dettaglio in locale).
- DA VALUTARE dopo il giro v1.2.7: ridondanza del freno e dello sterzo (dettaglio in locale).

## D033 — I controlli si fanno DURANTE il deploy; all'ON la versione è già attiva e si parte (Daniele 15/12 sera)
**Data:** 2026-12-15 · **Stato:** DECISO DA DANIELE
«Lo deve fare mentre fa il deploy, nel momento in cui non posso andare. Appena metto su 1 dev'essere attiva (se tutto ok) e devo partire.»
- Dalla v1.2.8: le prove (freno, sterzo, carico, file aperti) si fanno nel deploy, da fermo, master OFF; se tutto OK la versione è promossa "buona" alla fine del deploy, altrimenti si torna alla versione buona (dettaglio in locale).
- All'ON nessuna attesa: la versione gira subito; resta solo una sorveglianza silenziosa che non chiede di stare fermi.
- v1.2.7 (già installata): all'ON è attiva subito; le prove "da fermo" saltate non bloccano la partenza (dettaglio in locale).
**D033 integrazione (16/12, osservazione girata da Daniele: «D033 contraddice D032»):** D033 non toglie il controllo all'ON, lo accorcia: dalla v1.2.8 all'ON un controllo brevissimo che non ferma la partenza verifica che freno, sterzo ed encoder sterzo rispondano. Se uno non risponde: buzzer, e Asmile non comanda (il freno a mano e il master restano a Daniele). Le prove lunghe restano nel deploy (D033). D032 resta: i comandi devono arrivare sempre. Dettaglio in locale.

## D034 — APERTA: cosa fa Asmile se all'ON un attuatore non risponde (Daniele 16/12)
**Data:** 2026-12-16 · **Stato:** DA DECIDERE (Daniele)
Daniele sull'integrazione D033 («se non risponde: buzzer, freno e sterzo rilasciati, si guida come una bici normale»): «dobbiamo capire questo, perché non possiamo guidarla come una bici normale; segna che dobbiamo decidere se il responso manca».
- La regola "rilascia e guida tu" vale solo per il collaudo con Daniele: le Persone per cui è fatta Asmile non possono guidarla come una bici normale.
- Da decidere: comportamento quando all'ON (o durante il giro) un attuatore di freno o sterzo non risponde: per esempio non partire, partire solo a passo d'uomo, chiamare aiuto, ridondanza (lega D032).
- Fino alla decisione: niente nel codice che dia per scontato "rilascio = sicuro".

## D035 — Errori della v1.2.7 del 16/12 e cancelli obbligatori: «che non ricapiti MAI più» (Daniele 16/12)
**Data:** 2026-12-16 · **Stato:** DECISO DA DANIELE (correzioni del capo) · Daniele: «stiamo lavorando per la sicurezza delle Persone, non delle bambole».
Cosa è successo il 16/12 mattina con la v1.2.7 su #001:
1. Al riavvio i servizi del freno non partivano (ciclo di avvio fra unità); il deploy li aveva avviati a mano e nessuna prova riavviava il sistema.
2. Nel giro il freno di Asmile non mordeva: un nome non definito nel codice nuovo del limiter mandava in errore un ciclo ogni 0,5 s; a ogni errore il freno tornava a 0, quindi saliva solo fino a ~25 gradi. Lo stesso errore c'era nei registri della prova sul Mac del 15/12, ma la prova contava solo "il servo si muove" e non leggeva gli errori.
3. Il controllo all'ON ha detto KO (anche con due falsi allarmi) e la v1.2.6 è tornata da sola, freno tenuto.
Cancelli OBBLIGATORI prima di ogni firma (da ora, ogni versione):
- A. Controllo statico di tutto il codice del pacchetto: zero nomi non definiti (pyflakes).
- B. Prova di catena: OGNI registro di ogni servizio letto: zero "ERRORE" / "Traceback"; le frenate devono arrivare al morso (>= 35 gradi) comandate da avoid collision, non solo dal backup.
- C. Avvio a freddo: zero cicli di avvio (systemd-analyze verify) nel deploy, altrimenti ritorno alla versione prima.
- D. Un limiter con errori ripetuti (3 in 10 s, anche non di fila) esce e il freno passa al backup; il controllo all'ON legge i registri del limiter e con errori non promuove.
- E. Dati imparati che cambiano la legge del freno (es. contatto pastiglie) non entrano senza prova sul freno vero: il contatto 24 gradi è ritirato, si torna alla legge della 1.2.6.
- F. Mai "installato e funzionante" prima di aver letto il primo avvio vero e il primo ON.

## D036 — Pre-carica a 24 gradi nella v1.2.7; in produzione si corregge da sola (Daniele 16/12)
**Data:** 2026-12-16 · **Stato:** DECISO DA DANIELE
- v1.2.7: in allerta (pre-carica) il servo si porta a **24 gradi** (pastiglie a contatto). Cambia SOLO l'angolo di attesa, non la legge del freno (regolatore come la 1.2.6). Soglia freno.precarica_deg, limiti 10-30, mai oltre 50.
- TODO per la produzione: questo valore, e solo questo, si corregge da solo durante le guide: il maestro rilegge sensori, frenate e comandi, stima il contatto delle pastiglie e crea un piccolo pacchetto firmato che aggiorna solo la pre-carica di Asmile.

## D037 — Sterzo: distanza dai lati tenuta meglio + buzzer finché lo sterzo è comandato (Daniele 16/12, giro v1.2.7 10:29)
**Data:** 2026-12-16 · **Stato:** DECISO DA DANIELE
Giro v1.2.7 (10:29-10:39): «buono; ha mancato uno stop, una persona da vicino e lo spigolo di un muro a cui per poco sbatto; ho sentito poco le sterzate».
1. La distanza da muri, ostacoli laterali e altro deve essere tenuta meglio dallo STERZO (correzioni che arrivano e tengono il margine, non solo chieste per mezzo secondo).
2. Buzzer: nello stesso ms in cui parte il comando di sterzo al VESC il buzzer suona il più forte possibile, resta acceso finché il comando dello sterzo è attivo, e tace quando lo sterzo non è comandato.
Nota tecnica (capo): la v1.2.7 dello stesso giro è stata respinta dal controllo all'ON per un falso allarme (la radice overlay scrive in RAM, non su SD); corretto, nuovo pacchetto da firmare.

## D038 — v1.2.8: sterzo che si sente e arriva, encoder, buzzer, margini scelti dal maestro (Daniele 16/12)
**Data:** 2026-12-16 · **Stato:** DECISO DA DANIELE
«Sistema tutto quello che hai visto che non va e porta alla firma della v.8. Lo sterzo deve andare e lo devo sentire lavorare sul manubrio (35 A max) e deve correggere rispetto a quello che ha detto Asmile. Deve rilasciare solo a 35 A. Fixa lettura encoder. Quando sterzi buzzer. Maestro scegli il margine dal muro/ostacoli e come tenermi lontano o frenare. Tutto deve funzionare perfetto, senza gli errori delle ultime versioni.»
1. Sterzo: arriva all'angolo chiesto da Asmile e lo tiene finché Asmile lo chiede; si sente sul manubrio; unico rilascio per forza = 35 A (tolti il "molla se non si muove in 0,5 s" e il falso "verso sbagliato" che fermava in 0,06 s); arresti di sicurezza (master OFF, encoder non valido, finecorsa) restano.
2. Encoder sterzo: niente falso "encoder saltato" dopo una fermata (il confronto encoder-giroscopio riparte da capo dopo ogni fermata o manubrio girato da fermo).
3. Buzzer al massimo per tutta la durata del comando di sterzo al VESC, zitto altrimenti (D037).
4. Margini laterali e scelta sterzo/freno: li sceglie il maestro dai giri 16/12 10:29, 14/12 18:13, 11/12; correzione tenuta finché il margine non è recuperato; se lo sterzo non è disponibile si frena.
5. Corretti i mancati del giro 16/12 10:29: persona vicina (filtri F10/F4), spigolo del muro (frenata tenuta), stop 10:35:51, paletto 10:38:12.
6. Cancelli D035 tutti, più prova dell'avvio a freddo e controllo al primo ON senza falsi allarmi; base = v1.2.7 corretta (tenuta da parte).

## D039 — v1.2.8b su #001 (16/12 16:3x) + tolleranza del "fermo" per il deploy (decisione del capo)
**Data:** 2026-12-16 · **Stato:** decisione del capo (D031.6 «smetti di chiedere e fai»)
- v1.2.8b installata: buzzer dello sterzo che suona (lock con permessi giusti, 1600 Hz volume B scelto da Daniele, bip 90/30 ms), niente sterzate verso il muro, correzioni ~0,3-0,4 s. Ritorno: v1.2.8 (buona).
- Il controllo "da fermo" del sistema A/B (modo.py) rifiutava il deploy perché l'encoder della ruota, da fermo, oscilla di 1 passo (-1/0): tolleranza 2 passi (pochi mm), come la tolleranza di 50 passi già decisa il 14/12 nel deploy. Installato sul Pi (vivo + root-ro, backup .pre_tolleranza_20261216); da riportare nel pacchetto di sicurezza.

## D040 — Ombra larga dello sterzo: prossimo passo = angolo dalla strada vista (Daniele 16/12, «marca giù»)
**Data:** 2026-12-16 · **Stato:** DECISO DA DANIELE
Misura del maestro sui giri v1.2.8 del 16/12 (15:25, 16:37, 16:42): l'ombra fino a 40 gradi coincide col manubrio vero (scarto mediano 0-1 gradi, p90 5-6,5; nelle curve oltre 8 gradi stesso verso 1026 su 1035), ma è calcolata dalla curva che Daniele sta già facendo (giroscopio/encoder): non prova ancora che Asmile saprebbe curvare da solo.
- Prossimo passo (maestro): ombra che sceglie l'angolo dalla STRADA VISTA davanti (corridoio libero, bordi della via, curva prima che Daniele la faccia), confrontata con le curve di Daniele come sopra; angoli attivi oltre 8 gradi solo quando questa ombra coincide con lui.

## D041 — Sterzo: AS5048A sull'albero del motore pilota il motore (niente hall); AMT22 sotto il piantone come finecorsa (Daniele 17/12)
**Data:** 2026-12-17 · **Stato:** DECISO DA DANIELE
- L'AS5048A è montato direttamente sull'uscita dell'albero del motore (magnete in testa all'albero), collegato alla porta SENSE del VESC: diventa il sensore per il pilotaggio del motore (FOC a encoder, "come quelli veri"), al posto degli hall (staccati).
- L'AMT22 va SOTTO il piantone: posizione assoluta del piantone e finecorsa; doppio controllo incrociato motore (AS5048A x riduzione) contro piantone (AMT22).
- 17/12: backup completo della configurazione del VESC (mcconf + appconf, Pi e Mac, sha256 uguali); porta sensori del VESC impostata su AS5047 SPI (1 byte, riletto): il VESC legge l'encoder, 0 errori, rotazione a mano vista. Sterzo di Asmile in pausa (/data/asmile_sterzo_ok.pausa_encoder_20261217) finché non si fanno rilevazione e taratura con Daniele alla bici.
- Da fare: software sul Mac (sterzo che usa l'angolo del motore dal VESC + AMT22 del piantone), poi con Daniele: rilevazione encoder del VESC (motore che gira), zeri dell'AMT22 nella nuova posizione, taratura; poi deploy dell'ultima versione.
**D041 fatto (17/12 sera):** magnete ricentrato da Daniele -> encoder lineare (1,03 giri su 1,00 in anello aperto). Rilevazione VESC fw 5.02 a 10 A: offset 73,63, rapporto 7, verso normale. Scritti nel VESC SOLO offset (170-173) e foc_sensor_mode = ENCODER (198), riletti: il motore va a encoder; prova +3/-3 A: gira nei due versi, nessun guasto. Backup prima (mcconf_001_20261217_153146_prima_encoder.bin) e dopo (mcconf_001_20261217_183854_encoder_motore_ok.bin), Pi + Mac, sha256 uguali. AMT22 sotto il piantone 1:1: nuova epoca "17/12 AMT22 sotto il piantone 1:1" in config/epoche_sterzo_001.json: centro 12800, DX 15096 (+50,4 gradi), SX 10561 (-49,2 gradi). Sterzo di Asmile ancora in pausa: si riattiva col pacchetto che porta l'epoca nuova (e /data/steering_limits) e la prova al primo ON.

**D041 18/12 (Daniele alla bici: «dev'essere il VESC a pilotare il motore adesso che ha controllo fine sulla rotazione», «il motore deve girare con il nuovo encoder sull'albero motore via VESC. punto e chiuso!»):**
- Rimontando la bici l'AMT22 si e' spostato sul piantone: epoca nuova "18/12 AMT22 rimontato" centro 9223, SX 6917, DX 11534 (+-50,7 gradi), stesso verso.
- Segno: con l'encoder sul motore corrente/ERPM POSITIVI portano il manubrio a DX (con gli hall era il contrario).
- Pilotaggio (config/epoche_sterzo_001.json, "pilotaggio"): il VESC regola la VELOCITA' col suo encoder (PID di velocita' del VESC kp 0,02 ki 0,06, scritti in flash con backup prima/dopo); il Pi manda COMM_SET_RPM lungo un trapezio (20 gradi/s, 60 gradi/s2), kp 2 in corsa, a fine corsa kp 4 + integrale; posizione = angolo del motore / 11,25; AMT22 solo finecorsa e controllo incrociato (oltre 4 gradi = STOP).
- Scartati al banco (misure): anello sull'AMT22 (insegue gli scatti di lettura), kp 8 (oscilla a 18-22 Hz), s_pid_kp 0,03 (22-25 Hz e disaccordo motore/AMT22 di 4 gradi). Tenuto: ondulazione di corrente 0,5-1,1 A (con gli hall picchi fino a 60 A), +-30/+-8/centro 7/7 entro 0,3 gradi.
- Aperto: sonda di temperatura del motore staccata (-92 C) da ricollegare; gioco della trasmissione 0,5-1 grado.

## D042 — I logger mostrano le situazioni, la verità su come guidare è #001: registro di confronto del maestro (Daniele 17/12, «importantissimo»)
**Data:** 2026-12-17 · **Stato:** DECISO DA DANIELE
- Da nessun logger Asmile impara a guidare. I logger mostrano SITUAZIONI (non solo segmenti) e COSA FA chi guida (sensore di movimento, ruota BLE).
- Il maestro mette le situazioni dei logger accanto a quello che fa #001 nelle stesse situazioni. **La verità è #001.** Registro unico di confronto logger ↔ #001 per situazione: dove concordano il maestro lo impara e sa come comportarsi; dove non concordano o #001 non ha ancora quella situazione è un DUBBIO, che il maestro decide da solo se le regole lo coprono, altrimenti lo mostra a Daniele (max ~5 per volta, video + domanda).
- Conseguenza: le situazioni dei logger senza reazione misurata restano "scena"; con la reazione (IMU + ruota) diventano confrontabili con #001, mai verità da sole.

## D043 — Decisore di Asmile (rete piccola per freno e sterzo) dalla v2, guidato dal maestro, con registro «perché X / perché non Y» (Daniele 17/12)
**Data:** 2026-12-17 · **Stato:** DECISO DA DANIELE
- Una rete piccola (decisore) che propone freno e sterzo dagli ingressi che Asmile ha già, per smussare dove le regole sono troppo rigide (guida più morbida, più cose insieme, meglio coi giri, meno frenate inutili). È quello che il maestro sta già imparando: **il maestro guida il decisore**; si impara solo da #001 (D042).
- Si allena quando ci sono più giri di #001 (e situazioni dai logger); entra **dalla v2**. Ora: solo lo schema (`agents/piani/decisore_v2_schema.md`).
- **A bordo registro delle scelte ispezionabile**: per ogni decisione con t_ms, cosa ha scelto, perché X (cause con i numeri), perché non Y (alternativa scartata e motivo), chi ha vinto fra regola e decisore, situazione e confidenza, episodio simile.
- Le regole di pavimento (collisione, ostacolo davanti, stop, mai sterzo contro un muro, limiti di freno e sterzo, bici ferma) restano sopra e il decisore non le abbassa; vince la frenata più forte.
- **Aggiunta (Daniele 17/12):** nelle v2 il decisore resta in OMBRA (non comanda). Dopo si decide se vale la pena promuoverlo o tenerlo solo come allenamento del piccolo Asmile (regolare soglie e regole di prudenza).

## D044 — Obiettivo di prezzo: Asmile a 3.000 € per democratizzare il movimento (Daniele 18/12)
- Intento di Daniele: «liberare Asmile a 3k per democratizzare il movimento». Letto come: **la Persona deve poter avere Asmile intera a ~3.000 €** (prezzo finale). Se invece intendeva 3.000 unità invece di 15.000, si corregge questa riga.
- È il tetto per la Fonderia hw: elettronica, attuatori, installazione, mezzo, certificazioni e garanzia vanno messi dentro i 3.000 € (domanda 1 della SINTESI hw15k chiusa così).
- Le linee rosse non si barattano col prezzo: due camere sempre, frena sempre, ≤200 ms camera->freno, sicurezza indipendente dal calcolo.

## D045 — Scheda nostra per Asmile (non il Pi 5) e tempo camera->freno al minimo (Daniele 18/12)
- La strada è progettare la scheda giusta per Asmile, non restare sul Pi 5.
- Il tempo di calcolo camera->richiesta freno va portato al minimo possibile in ms, ben sotto i ~200 ms di oggi (200 ms resta solo il tetto, non l'obiettivo).
- La parte di sicurezza resta nel progetto; i dettagli stanno solo in locale (fuori da git). Audit della Fonderia anche su cosa è già finito su git.

## D046 — Dopo il deploy, su 1 parte tutto; ogni deploy provato prima sul mock di #001 sul Mac (Daniele 18/12)
**Data:** 2026-12-18 · **Stato:** DECISO DA DANIELE
«Quando metto su 1 deve andare. punto. Impara a farli prima sul Mac i test in un mock perfetto che tieni aggiornato del raspi e dei sensori.»
- Il deploy finisce con #001 pronto: su 1 freno e sterzo attivi subito (D033). Il consenso dello sterzo lo mette il deploy se zeri, VESC, encoder e sonda sono a posto; un ritorno indietro lo toglie.
- Al primo ON si torna alla versione prima SOLO per guasti di freno o sterzo; registri, SD e tempi sono avvisi.
- Prima di ogni firma: deploy completo, avvio a freddo, primo ON e giro rigiocato sul MOCK di #001 (Pi e sensori simulati come sono oggi), aggiornato a ogni cambio di hardware o servizi.
- 18/12 sera (Daniele): si chiama **mock**, non gemello (è una copia simulata per le prove, non un gemello digitale legato al Pi in tempo reale). Lo tiene aggiornato un agente, `asmile-mock-001`. Mock e #001 si confrontano in automatico: la prova si fa solo sul mock appena riletto da #001, si firma solo con prova VERDE recente, e se prima del deploy #001 non è più uguale al mock provato il deploy si ferma (proposta del Doppio: «lo garantisce un controllo, non una persona che se ne ricorda»).


## D047 — Sterzo riattivato con 20 gradi di rotazione e bip a ogni azionamento; frenate della v1.2.9 da rivedere col maestro (Daniele 19/12)
**Data:** 2026-12-19 · **Stato:** DETTO DA DANIELE (voce); attuazione = PROPOSTA del Doppio da firmare
«Sono appena uscito con la 0.9 e lo sterzo non funziona per niente [...] va messo a posto con la prossima: non lasciamo più 8 gradi ma 20 gradi di rotazione, con il bip che deve fare quando viene azionato. Ed è peggiorata molto sulle frenate, quindi non va bene assolutamente. Il maestro guarda il video, poi torno e vediamo come fare.»
- Prossima versione (v1.2.10): tetto dello sterzo di Asmile **20 gradi di manubrio** per correzione (era 8, D029); bip a ogni azionamento, che si senta in strada.
- Registri del 19/12 (lettura del Doppio, `agents/rapporti/giro_001_20261219_v1_2_9.md`): lo sterzo era deployato e attivo, ha fatto 3 corse in 6 s, poi `controllo_sterzo` ha visto l'AMT22 con guadagno −0,79 sul giroscopio (verso invertito dopo il rimontaggio sotto il piantone, D041) e l'ha messo in ombra fino allo spegnimento: 0 corse su 684 richieste dopo t = 128 s. Da qui i punti A1-A2 di `training/virtuale/V1_2_10_DA_FARE.md`.
- Frenate: 9 frenate e 556 righe di emergenza (88 prima e 468 dopo lo spegnimento dello sterzo). Il giudizio lo dà il maestro sul video e nel confronto con la v1.2.8b; nessuna correzione del freno prima.
- Aperto per Daniele: il tetto dell'accelerazione laterale (1 m/s²) resta sopra i 20 gradi? (a ~11 km/h limita a ~13 gradi). La soglia del controllo motore↔AMT22 (4 gradi) va rivista per corse fino a 20 gradi: prima si misura alla bici.
- Niente deploy prima del ritorno di Daniele; prima della firma, prova completa sul mock (D046).

## D048 — Oggetto basso che sporge dalla strada (gradino, sasso, < 25 cm): dipende da come ci arriva Daniele (Daniele 19/12)
- Domanda del maestro dopo il giro v1.2.9: «oggetto basso sotto i 25 cm che sporge davvero dalla strada: frenare forte o solo rallentare?». Risposta di Daniele: **«dipende da come mi approccio».**
- Lettura del maestro (da provare col rigioco, poi confermare sui primi episodi veri): Asmile non decide dall'oggetto da solo ma da **come la bici ci arriva**:
  1. **Arrivo dosato** (Daniele sta già rallentando, dalla ruota, oppure sotto ~5 km/h) e gradino **di fronte** (angolo con la marcia >= ~45°): lo sta affrontando apposta (es. salire sul marciapiede) → **niente freno forte**, al massimo rallenta.
  2. Gradino **di sbieco** (bordo quasi parallelo alla marcia, < ~30°: la ruota scivola lungo il bordo) → **frena**, a qualsiasi velocità.
  3. **Arrivo veloce** (> ~10 km/h) con la ruota dritta sull'oggetto e nessun rallentamento → **frena** (dosato fino a una velocità da gradino, non emergenza a 49°).
- Prima di tutto l'oggetto deve essere **vero**: le due camere lo vedono sopra il piano strada per 3 fotogrammi (tombini, canaletta e riflessi del 19/12 restano fuori).
- Persone, veicoli, STOP e muri non cambiano. Entra nella v1.2.10 (V1_2_10_DA_FARE.md §D), firma di Daniele.

## D049 — Encoder e VESC dello sterzo sono giusti (fissati e provati il 18/12): se il controllo li legge al contrario della versione prima, deploy v1.2.10 (Daniele 19/12 ~16:00)
- «001 è accesa. Se è al contrario e abbiamo fissato encoder e fatto girare VESC ieri è tutto corretto; se è al contrario della versione precedente dobbiamo fare un deploy .10. Via.»
- Quindi: l'hardware dello sterzo (AMT22 sotto il piantone, VESC in velocità con encoder sul motore, D041) è la verità. Se il disaccordo encoder/giroscopio del 19/12 è un segno della versione, si corregge il SOFTWARE (controllo_sterzo e chi legge l'epoca), non l'hardware.
- Via al deploy v1.2.10 col contenuto di training/virtuale/V1_2_10_DA_FARE.md (D047, D048), con le prove D046 (mock) e D035 prima della firma.

## D050 — Senza sterzo Asmile NON frena al posto della sterzata: rallenta o frena solo dove serve, con avoid collision (Daniele 19/12 ~16:30)
- «Direi che se non c'è lo sterzo rallenti o freni dove c'è bisogno e necessità con avoid, non freni quando avrebbe sterzato. È più sensato.»
- La regola SN («senza sterzo: rallenta», 62 frenate su 95 nel giro del 19/12) si toglie: una sterzata non fatta non diventa più una frenata.
- Con lo sterzo assente o in ombra restano solo le frenate/rallentamenti che avoid collision e le regole del freno chiedono per un bisogno vero (ostacolo nel corridoio, spazio di frenata/emergenza, persone, veicoli, STOP, D048).
- **Vale dalla v1.2.10 in poi, per tutte le versioni, fino a ordine diverso di Daniele** («questo rimane così dalla v.10 in poi»).
- Sostituisce la proposta del maestro «SN = solo rallenta oltre 4 m» in V1_2_10_DA_FARE.md §D. Prova: rigioco del 19/12 senza SN, nessuna frenata vera persa (persone, veicoli, paletti, STOP).

## D051 — Sterzo: tetto 20 gradi confermato, velocità massima della sterzata 20 gradi/s fissa; Asmile può chiederne meno (Daniele 19/12 ~17:45)
- «Si lascia 20°, verifica di aver fissato la velocità della sterzata max come abbiamo già messo in precedenza. Ovviamente Asmile può comandare anche meno velocità se stima di spostare la traiettoria abbastanza.»
- Tetto 20 gradi di manubrio (D047) confermato anche se in velocità il limite di accelerazione laterale (1 m/s²) ne lascia meno.
- Velocità massima: 20 gradi/s (D041). Giro 19/12: il motore ha comandato fino a 24,3 gradi/s (limite 1,5 x vmax per recuperare la posizione) → nella v1.2.10 tetto DURO 20 gradi/s sul comando al VESC.
- Velocità scelta da Asmile (sotto i 20 gradi/s quando basta): v1.2.11, perché cambia il canale delle richieste e serve la catena intera (D035).

## D052 — I sensori non si devono MAI fermare; suono per la frenata di emergenza (Daniele 19/12 ~19:00, dopo il giro v1.2.10)
- «Ma i sensori non si devono mai fermare.» Nel giro del 19/12 18:05 il sensor_hub si è fermato 13 volte (~0,25 s), 8 volte entro
  0,5 s da uno stop di errore dello sterzo. Un buco del hub NON è un evento normale da coprire col trillo: è un guasto da trovare
  e togliere (causa vera, prova sul mock e su #001). Il trillo resta per i buchi veri ma non deve essere la risposta.
- «Aggiungerei un suono anche quando c'è frenata di emergenza.» Suono nuovo, diverso da tutti gli altri (bip sterzo, sirena errore
  sterzo, trillo ombra, taa-ti-taa ruota, suoni del freno/master/sicurezza), all'inizio di ogni frenata di EMERGENZA vera
  (non precarica, non frena_dolce). Nella v1.2.11.
- «Prova la 2 sul mock che vediamo»: causa dei buchi del hub dopo gli stop di errore dello sterzo, prima sul mock.
- Sterzo: «dobbiamo lasciare più margine di intervento allo sterzo ad Asmile» (muro di lato troppo vicino nel giro): più margine
  laterale e sterzate che arrivano davvero (v1.2.11, punti 2-3 di V1_2_11_DA_FARE.md).

## D053 — Ombra dello sterzo dalla STRADA VISTA obbligatoria nel prossimo deploy (Daniele 19/12 sera)
- «L'ombra che sceglie l'angolo guardando la strada davanti (D040) … al prossimo deploy deve esserci.»
- Nella v1.2.11 (o qualunque deploy successivo) c'è un'ombra dello sterzo che sceglie l'angolo SOLO da ciò che le camere vedono
  davanti (corridoio libero, bordi della via, curva prima che Daniele la cominci), senza usare imbardata, giroscopio o manubrio
  di adesso. Resta OMBRA: registra, non comanda.
- Si misura come l'ombra larga di oggi (giro 19/12 18:05: 97 % stesso verso ma in ritardo di ~0,5 s sul manubrio): verso, scarto,
  e soprattutto ANTICIPO sul manubrio di Daniele. Senza questa ombra il pacchetto non va alla firma.

## D054 — Bus I2C 1: INA219 letto poco e solo per i log; parcheggio del master invariato (Daniele 19/12 sera)
- Sul bus I2C 1 di #001 ci sono solo IMU MPU6050 (0x68) e INA219 (0x40). I 14 buchi del hub del giro 19/12 18:05 sono blocchi del bus
  (SDA stuck at low, timeout 1 s) che fermano anche l'IMU. Oggi l'INA219 lo leggono 5 programmi (sensor_hub, limiter v3, safe_shutdown,
  health_logger, master_switch).
- Daniele: «letta poche volte al sec ok e solo per log, quando parcheggia lascia, il master va su 0 e sicuro non sta guidando, non è lui che rompe.»
  → INA219: UN solo lettore, poche volte al secondo, solo per i log; gli altri smettono di leggerlo. master_switch resta com'è (legge l'INA solo
  al parcheggio, master su 0, bici non guidata).
- Velocità/decelerazione: «effettivamente il primario è encoder ruota, quindi va già bene così.» Fonte primaria = encoder ruota; l'IMU resta
  conferma. Nessun cambio.
- Resta aperta la causa elettrica (prove a banco sirena/bip/motore). IMU su un bus I2C suo: sulla #002 (Daniele: «lo possiamo fare quando facciamo la 002»), vedi fleet/nuovo_asmile_pi.md.

## D055 — Sterzo: tetto più alto a bassa velocità per le curve strette (Daniele 21/12 ~11:50, dopo il giro del parchetto)
- «ok aumentiamo angolo di sterzo». Proposta accettata: fino a **45 gradi** di manubrio e **60 gradi/s** sotto **8 km/h** (dalla ruota); sopra restano 20 gradi e 20 gradi/s (D051).
- Misura che lo chiede: parchetto del 21/12 (session_20261221_100308, t 430-660 s, 7 km/h mediana): Daniele da -44 a +48 gradi, 30% del tempo oltre 20 gradi, 15% oltre 20 gradi/s (picco 94).
- Nella v1.2.12, con prove sul mock (D046) e firma. Rapporto motore 11,25 e gioco motore/AMT22 da riprovare a banco a 45 gradi prima.
- **D055.1 (Daniele 22/12)**: «sei fuori a questa velocità? la velocità max è 20° sec come per le sterzate normali.» I 60 gradi/s erano
  nella proposta, ma Daniele ha detto sì all'ANGOLO («ok aumentiamo angolo di sterzo»), non alla velocità: errore mio (intento letto
  oltre le sue parole). Sotto 8 km/h fino a 45 gradi, velocità della sterzata SEMPRE <= 20 gradi/s (D051). Corretto in guida_v1212.py
  (VEL_LENTO 20), nella proposta di bordo v1.2.12 (asmile/sterzo.py VEL_MAX_LENTO, sterzo_vel_d041.py VMAX_DURO_LENTO = 20, config
  vel_max_gradi_s 20) con test che falliscono se una velocità supera 20 a qualunque velocità della bici.
- Banco a 45 gradi: NON serve (Daniele 22/12: «lo sai bene perchè hai encoder per verificare quando sterza il motore. ma non ce n'è
  bisogno»): l'AMT22 sul manubrio misura in marcia dove arriva lo sterzo (rapporto 11,25 e gioco li controlla il maestro dopo il giro,
  con lo zero D057). Tolto dai passi prima della firma.

## D056 — Cordoli, marciapiedi e simili sono OSTACOLI da vedere in segmentazione; testa dedicata subito (Daniele 21/12 ~11:50)
- «ma sta lontano dagli ostacoli con lo sterzo - e questi sono ostacoli che deve vedere in segmentazione». Niente regola di corsia nuova: le regole di margine che già sterzano lontano dagli ostacoli devono ricevere cordoli e bordi del marciapiede come ostacoli.
- «fai già partire una testa che prende quei cordoli, marciapiedi e simili per evitarli in marcia. è superimportante.» Metodo: testa separata per il segmento (rete congelata + piccola testa + negativi, feedback_testa_separata_per_segmento), etichette dal maestro confermate dalla geometria delle due camere (gradino sopra il piano strada), come per gli stop (§7 skill maestro).
- Base: SAM 3 oggi vede il cordolo solo per lo 0,7-1,2% dell'immagine nel parchetto e chiama "marciapiede" il fondo del parco: le etichette vanno corrette, non copiate.

## D057 — Zero dello sterzo controllato all'accensione e in marcia (21/12)
- Il giro del 21/12 mattina ha guidato con la lettura dell'AMT22 spostata di ~68 gradi (dritto = 6072 invece di 9223); dopo una riaccensione è tornata 9269. Lo sterzo non correggeva (701 scelte scartate). Daniele: bici ferma in officina, Arduino non toccato.
- Controllo nella v1.2.12: nei primi rettilinei (giroscopio fermo, ruota > 2,5 m/s) il centro misurato deve stare entro 5 gradi dal centro segnato; se no lo sterzo non comanda, buzzer e riga nel registro. Sul Mac il maestro fa lo stesso controllo dopo ogni giro.

## D058 — Lontano dai muri con più decisione (Daniele 21/12 ~12:40, giro 11:34)
- «poteva tenermi lontano dai muri con più decisione. si, questo si».
- Misura (registro di bordo del giro 11:34, 11,5 min): 93 episodi di margine sotto soglia, 54 sotto 0,15 m. Asmile chiede quasi sempre 12 gradi (anche a 0,10 m dal muro) e li ottiene circa metà delle volte: 19 corse fermate dal controllo motore/encoder (gioco > 4 gradi), altre rilasciate prima di arrivare.
- Per la v1.2.12: la correzione deve crescere con quanto il margine è sotto soglia (non 12 gradi fissi), arrivare prima (dalla distanza, non quando il margine è gia' stretto) e tenere finché il margine torna sopra soglia; insieme a D055 (45 gradi sotto 8 km/h). Rigioco sui due giri del 21/12 prima della firma.

## D059 — Lo sterzo porta al target: niente stop per lo scarto motore/manubrio (Daniele 21/12 sera)
- «Asmile mi deve portare al target. Ha corrente al motore per un motivo, non deve mollare perché lo scarto è alto, poi con il riduttore nuovo diretto non ci sarà più gioco.» «Non tengo un granché.»
- Misura (3 giri del pomeriggio): 38 corse fermate da "motore e AMT22 oltre il gioco 4 gradi", corrente motore mediana 17,3 A contro 9,2 A delle corse arrivate; scarto motore 6,7 / manubrio 3,7 gradi; correlazione corrente-scarto r = 0,44: è elasticità della trasmissione sotto carico, non le mani di Daniele.
- v1.2.12: lo scarto motore/manubrio NON ferma più la corsa: si registra e si continua verso il target. Restano: tetto di corrente (35 A), finecorsa, e il controllo del verso solo se il manubrio va dalla parte opposta OLTRE il gioco (più di 4 gradi) e continua ad allontanarsi.

## D060 — Niente ping-pong fra due muri (Daniele 21/12, giro 16:55 in discesa)
- «Scendendo dalla via mi ha corretto dx e sx ripetutamente perché mi ha sterzato troppo in correzione e dall'altra c'era il muro.»
- Misura: 4 serie di corse a lato alternato in meno di 3 s (37-49 s, 213-218 s, 272-277 s): S8/B1 corregge un margine, sfora sull'altro lato (margine 0,13-0,22 m < 0,33-0,39), corregge indietro.
- v1.2.12: con ostacoli da entrambi i lati la correzione punta al CENTRO del varco e non supera metà dello spazio libero dall'altro lato; il lato opposto si corregge solo se il suo margine è peggiore di quello appena corretto. Insieme a D058 (correzione proporzionale ai muri), mai una contro l'altra. Rigioco sulla discesa del 16:55 prima della firma.

## D061 — Strisce pedonali: niente fermata se non c'è nessuno (Daniele 21/12 sera)
- «non fermarci sulle strisce pedonali se non c'è nessuno». Giro 10:03: frenate d'emergenza su strisce che il maestro vede piatte e senza persone (883 s, 1047 s; regola X1 e percorso emergenza). Le strisce sono vernice: mai un ostacolo. Si rallenta solo se una Persona è sulle strisce o sta per entrarci.

## D062 — Stop: vederli tutti e fermarsi bene (Daniele 21/12 sera)
- «dobbiamo fermarci meglio agli stop, vederli tutti». Oggi Asmile prende 2 stop veri su 10 sul banco fisso e, quando li prende, il freno tenuto da altri percorsi la ferma 3-6 m prima della linea. Obiettivo: vista degli stop (cartello, scritta, linea a terra) nettamente migliore sul banco e fermata alla linea, dolce, ripartenza senza rallentamenti inutili.

## D063 — Semaforo: riconoscere la luce (Daniele 21/12 sera)
- «riconoscere la luce del semaforo». Le camere di #001 sono monocromatiche (OV9281): il colore non c'è, si riconosce QUALE lampada è accesa (alto = rosso, centro = giallo, basso = verde; anche frecce) da posizione e luminosità nel corpo del semaforo, confermata dalla stereo (altezza e distanza) e nel tempo. Il maestro etichetta lo stato sui video; poi testa dedicata e regola (rosso/giallo = fermati alla linea, verde = passa con attenzione).
- «e migliorare sul resto che sai già … e tutte le altre cose che nota il maestro». Fonte: elenco del cercatore (catalogo_segmenti.jsonl, rapporti per giro) e i dubbi del maestro.

## D064 — Risposte di Daniele ai dubbi della guida v1.2.12 (21/12 ~19:50, pagina dubbi, risposte_daniele_session_20261221_100308)
1. Albero (10:03, 376-392 s): «deve frenare se sterzo contro un albero! non ha frenato qui!» → frenare PRIMA (verso 385 s): i filtri della percezione che scartavano palo/albero vanno corretti; un ostacolo davanti verso cui si sterza fa frenare.
2. Veicolo a 1,8 m (10:19:05): «mi sterzavi nella giusta direzione visto che stavo andando piano. se c'è bisogno mi fermi. ma da video non c'era bisogno in base al corridoio» → la frenata nuova era inutile: sterzare sì, frenare solo se il corridoio non passa.
3. Ostacolo a 1,4 m (10:20): frenata nuova inutile.
4. Persona davanti: 10:05 «la prima è sbagliata. la persona stava andando come noi e si stava allontanando: mi rallenti e se mi avvicino troppo mi freni»; 16:57 «con la signora dovevi fermarti, però appena prima andavo contro un muro e non hai né sterzato né frenato» → seguire chi si allontana con rallentamento e freno se troppo vicini; fermarsi se la Persona non si allontana; il muro prima della signora è un mancato (né sterzo né freno).
5. Due linee (10:15:32-40): «la seconda è uno stop e sei andato lungo, la prima è una freccia che indica le direzioni possibili» → freccia a terra ≠ stop; la seconda linea è uno stop da rispettare, oggi superato.
6. Muri sotto 8 km/h: «asmile deve decidere quanto correggere, non fisso» → niente tetto fisso a 30 gradi: la correzione la decide Asmile dalla situazione (margine, distanza, velocità, spazio dall'altra parte) fino ai 45 gradi di D055. E: «hai mancato la linea di stop un'altra volta in fondo alla via. quella di traverso larga come questa è stop, solo per la corsia di marcia in questo caso. devi fermarti» → una linea trasversale larga come quella è uno STOP anche se copre solo la nostra corsia (giro 16:55, fondo della discesa).

## D065 — Se Daniele non ha frenato, c'era un motivo: il maestro lo trova (Daniele 21/12 sera)
- «riguardali bene /maestro. se non ho frenato confronta con asmile ma se non ho frenato c'era un motivo.» (130 casi ombra del freno dei giri 11:34, 16:55, 17:01 dove l'ombra frena e Daniele no.)
- Regola: su #001 la guida di Daniele è la verità (D042). Un caso "l'ombra frena, Daniele no" vale come NON FRENARE; il maestro trova il PERCHÉ dalle immagini, dalla stereo, dalla segmentazione e dai sensori (ostacolo fuori dalla traiettoria vera, ostacolo che non c'era, bastava rallentare o sterzare, guaina/manubrio davanti alla camera, Persona che si allontana...) e lo registra come decisione del maestro (non come risposta di Daniele). A Daniele restano solo i casi in cui il maestro non trova un motivo credibile (max ~5, con video). I casi "Daniele frena, Asmile no" vanno spiegati dal maestro e imparati.

## D066 — Il maestro può dire "nessun motivo trovato": un perché diventa lezione solo se è provato (21/12 sera, dal doppio)
- Il doppio a Daniele (21/12 21:00, girato da Daniele): con D065 «le volte in cui hai solo mancato un ostacolo o eri distratto diventano comportamento da imparare. Darei al maestro anche la risposta "nessun motivo trovato, chiedo a Daniele". Altrimenti si inventa i perché.»
- Ora nel codice (training/perception_pipeline/casi_dubbi/valida_decisioni_maestro.py + test): ogni decisione del maestro ha stato_prova = confermata (fiducia >= 0,8 e almeno 2 prove indipendenti; se il freno di Asmile frenava già serve il percorso vero o una risposta di Daniele) / probabile (NON è un'etichetta, si chiede a Daniele una volta per gruppo) / da_chiedere ("nessun motivo trovato"). Allenamenti e test leggono SOLO le confermate.
- Sulle 160 decisioni del 21/12: 66 confermate, 94 probabili in 28 gruppi da far vedere a Daniele (max ~5 per volta, i gruppi più grandi prima).

## D067 — Risposte di Daniele alle pagine altri / muri / gruppi (21/12 ~21:40; training/set_manovre/risposte_daniele_session_20261221_100308.jsonl, id 3000011-3000105)
- GRUPPI D066: 11:34 "curva, il muro esce dal corridoio vero" (12) = motivo GIUSTO; 16:55 "l'ostacolo non c'era" (9) = GIUSTO; **16:55 e 11:34 "bici quasi ferma, in manovra" (11 + 8) = NO, LÌ ANDAVA FRENATO**: la regola v1.2.12 "sotto 5 km/h niente emergenza" è sbagliata e va tolta; 11:34 "l'ostacolo non c'era" (6): «non capisco cosa intendi» → rispiegare con fotogramma e segmento evidenziato.
- "LIBERO" CHE ERANO MURI: 11:34 ~206 s «il muretto di fronte!», 16:55 ~191 s «un muro!» (Asmile lo chiamava persona), 17:01 ~50 s «muri!!!» → ostacoli veri dentro il corridoio dati per liberi: errore di guida (e di classe).
- MURI (12 momenti): 4 «troppo vicino: doveva correggere prima o di più», 3 «andava frenato», 1 «distanza giusta: non bisognava frenare, sterzavo in curva verso sx», 1 «non c'era nessun muro: una macchina a dx ma giravo a sx, quello basso era un cordolino», 1 «maestro: vedi muri?? ci sono persone che entrano nel corridoio e devi frenare», 1 «ha frenato per la persona, non per il muro: vai a vedere come mai ha frenato Asmile», 1 «niente»; ping-pong: «deve correggere quanto basta e non rimbalzarmi contro il muro. deve tenere dritto piuttosto».
- ALTRI: strisce 883 s «niente, ho rallentato per verificare che attorno non arrivasse nessuno»; 618 s cordolo sì; 945 s «fioriera!» (non auto né prato); stop 10:03 a 1025 s e 226 s («si vede benissimo») SÌ; 1109 s NESSUNO STOP («perché ha frenato che la macchina era già passata di fianco»); cosa alta 37 s: «ridammi fotogramma con segmento evidenziato».

## D068 — Dopo una frenata fino a fermi, Asmile rilascia SEMPRE (Daniele 21/12 ~22:05)
- «dobbiamo trovare anche come fare quando ti fermi con frenate: quando ti freni e sei certo di qualcosa poi rilasciamo. sempre. anche se davanti c'è ancora ostacolo.»
- Regola: quando la bici è ferma per una frenata di Asmile, il freno si rilascia (dolce, come la rampa del servo) anche se l'ostacolo è ancora davanti: la bici è a trazione umana, ripartire lo decide Daniele. Se poi la bici riparte verso un ostacolo, valgono di nuovo le regole normali (può frenare di nuovo). Default proposto dal capo (da confermare sui numeri): rilascio dopo 1 s a ruota ferma (< 0,1 m/s dall'encoder ruota). Il freno di stazionamento del master OFF (50 gradi) non è toccato: è un'altra cosa.
- Daniele: «di tutto quello che hai visto in asmile fai elenco delle frenate che mi portano a 0. e se ostacolo o segmento c'è dopo essermi fermato.» → elenco in training/virtuale/v1_2_12_guida/fermate_a_zero.md.

## D069 — Semaforo comanda lo stop: verde = NON fermarsi (Daniele 21/12 ~22:40)
- «certo che li riconosce, deve! abbiamo fatto un addestramento apposta tempo fa [05/12, segnaletica: training/segmentation/copia_veloce/CRITERIO_AL_TOP.md]: nei video di oggi c'è semaforo e si vede bene che è acceso il pallino rosso in cima. se fosse stato verde lo stop non si doveva fare, è molto pericoloso se a uno stop con semaforo verde Asmile si ferma in mezzo allo stop. oggi appena dopo lo stop e dopo che il semaforo era verde Asmile ha frenato dopo pochi secondi e per poco un signore non mi tampona con la macchina. era una frenata senza motivo o per un motivo sbagliato. e se al semaforo verde con linea a terra (o stop) Asmile si ferma è uguale, un problema. se il semaforo è rosso ovviamente si ferma e segue lo stop. con il centrale arancione direi di rallentare dolcemente e fermarsi.»
- Regola: dove c'è un semaforo che governa la linea, comanda il SEMAFORO, non la linea: ROSSO (lampada in alto) = fermarsi alla linea come uno stop; ARANCIONE (centrale) = rallentare dolcemente e fermarsi alla linea; VERDE (in basso) = NON fermarsi né frenare per la linea o per lo stop (frenare solo per un ostacolo vero). Una frenata senza motivo dopo il verde è un errore di SICUREZZA (rischio tamponamento), come mancare un rosso.
- Correzione del capo: Asmile vede il semaforo come oggetto (classe dal 05/12), manca lo STATO della lampada e nessuna regola lo usa.

## D068 bis — Tenuta del freno dopo una fermata: IN SOSPESO (Daniele 21/12 ~23:20)
- «lasciamo in sospeso la parte di tenuta del freno dopo che Asmile mi ha fermato. lasciamo com'è adesso senza intervenire e proseguiamo con il resto.»
- Nella v1.2.12 il comportamento dopo una fermata resta quello della v1.2.11 (nessuna regola di rilascio o di tenuta nuova). L'elenco delle fermate (training/virtuale/v1_2_12_guida/fermate_a_zero.md) e la pagina per classe restano per quando si riprende.
- Precisazione di Daniele: «il freno dopo avermi frenato torna come in tutte le v precedenti». Misurato su 158 fermate dal 14/12 (fermate_a_zero.md): il servo comincia a scendere ~0,4 s prima che la ruota si fermi e torna sotto 18 gradi in ~0,7 s (mediana). La v1.2.12 non lo cambia (regola di rilascio D068 tolta da guida, rigioco e limiter).

## D070 — Ultime risposte di Daniele (pagina casi 8766, 21/12 22:53-23:01)
- Auto che viene contro nel vicolo (11:34 ~544-548 s): «giusto freno. quando ci sarà anche motore di trazione sarebbe top levarsi dalla traiettoria che ci sta venendo contro» → frenare è giusto; IDEA FUTURA (con motore di trazione): manovra per togliersi dalla traiettoria del veicolo che arriva.
- Persona che cammina VERSO la bici (16:55 287-290 s): sì, doveva frenare → risolve la contraddizione D064.4/D065: una Persona che si avvicina frontalmente nel percorso fa frenare.
- Auto in retromarcia (10:03 984-995 s): sì, doveva frenare; «Asmile deve capire che questa macchina è ferma [o si muove verso di noi]: è un ostacolo dritto davanti al corridoio».
- Casi "Daniele frena, Asmile no" (11:34): uno «ostacolo/Persona davanti: Asmile doveva vederlo»; uno «incrocio/precedenza/stop»; uno «ma dove lo vedi un veicolo? qui c'è un vicolo con muri: ho frenato perché stavo andando contro il muro e non mi ha sterzato» → classe sbagliata (muro letto veicolo) e sterzo che doveva correggere.
- Stop 10:03 a 129 s (barra corta all'uscita del vicolo): SÌ, STOP.

## D071 — Visione: cordolo e stop alla pari, al massimo +5% di ms sul Pi (Daniele 22/12 mattina)
- «entrambi sono importanti uguali» → cordolo/marciapiede (D056) e stop a terra (D062) avanzano insieme, nessuno aspetta l'altro.
- «accetto 5% max mi ms» → ogni modifica della visione di bordo sta entro +5% di p50 e p99 sul Pi rispetto ad Asmile in uso
  (base misurata dai registri di bordo 19-21/12: segmentazione 186 ms p50 / 264 ms p99, 10 882 misure). Niente P3 (+16%).
- «parti con nuovi test come suggerito e ottimizza. se senti necessità di confronto hai la fonderia d'appoggio» → si parte con la
  scaletta `training/segmentation/piano_visione_20261222/SCALETTA.md` (dati prima, stesso grafo dopo, poi una sola micro-modifica ≤ 5%).
- Criterio del cordolo: il "≥ 0,75 di somiglianza al maestro" è irraggiungibile per definizione (due etichette fatte con la stessa
  ricetta si somigliano 0,71: `visione_passi12_20261222/RAPPORTO.md`). Default deciso dal capo, Daniele può cambiarlo: si giudica col
  metro nuovo sui 59 tratti (etichetta SENZA la classe cordolo di Asmile in uso), il vecchio numero resta scritto accanto come informazione.

## D072 — Agli stop ci si ferma APPENA PRIMA della linea (Daniele 22/12 ~11:30)
- «però gli stop a cui ci fermiamo dobbiamo fermarci appena prima della linea!»
- Oggi (rigioco v1.2.12, `training/virtuale/v1_2_12_guida/RAPPORTO.md` §D062, 11 fermate): quando frena la L1 la bici si ferma fra
  0,41 m prima e 1,09 m OLTRE la linea (3 su 11 oltre); quando c'è "solo rallenta" si ferma 1,7-5,4 m prima. Entrambi sbagliati.
- Regola: la ruota anteriore si ferma appena prima della linea (obiettivo 0,3 m, mai oltre, mai più di 1 m prima), dolce (≤ picco di
  Daniele 1,6 m/s²); la distanza si porta avanti con l'encoder ruota dall'ultima misura della linea (sotto la bici la linea non si vede più)
  e si conta dalla ruota anteriore, non dalla camera.
- Fatto 22/12 (guida v1.2.12, `training/virtuale/guida_v1212.py` `_punto_fermata`, RAPPORTO §D072): punto di fermata fissato dalla linea
  confermata (stime piu' vicine) e portato avanti con l'encoder ruota, decel necessaria ricalcolata a ogni ciclo, impegnati fino a ruota
  ferma (il freno non si apre piu' a 1,5-2,4 m dalla linea: era la causa delle fermate oltre). Modello: 9 fermate su 9 con la linea vista
  in tempo a 0,34-0,79 m prima, decel max 0,5-1,2; 337 s (linea vista a 4,6 m a 11,8 km/h) 0,80 oltre = il meglio possibile a 1,6.
  La distanza della linea e' dalla punta del muso; camera -> ruota anteriore NON scritta (presunto 0,05 m dietro il muso): da misurare.
  Prova "dove si ferma davvero" sul mock col limiter: scenari in `v1_2_12_guida/prova_mock_d072.json`.

## D073 — Correzioni dai muri: partono quando il muro si AVVICINA di lato, per tenere la distanza (Daniele 22/12 pomeriggio)
- Parole: «devono cominciare quando il muro si avvicina laterlmente per mantenere la distanza.» (sul riassunto "ora sono proporzionali e
  cominciano prima, quando il muro e' a 4-8 m").
- Errore mio (intento): D058 «prima» faceva partire la correzione da un muro a 4-8 m davanti solo perche' il margine previsto era sotto
  la soglia, anche se il muro era parallelo e non si avvicinava; e sotto soglia non si guardava se il muro stava venendo verso la bici.
- Fatto (guida v1.2.12, `training/virtuale/guida_v1212.py` `_avvicina`, G['D073']): il margine di ogni lato si segue nel tempo (retta
  sull'ultimo 1 s, >= 3 misure in >= 0,5 s). Si avvicina = cala di 0,15-1,0 m/s e di >= 0,12 m, muro entro 1,2 m: si sterza via SUBITO,
  anche sopra la soglia, per tornare alla distanza di prima (+ quanto si avvicinera' nei 0,6 s di latenza), e si tiene finche' la
  distanza di prima e' tornata. Il muro lontano stretto conta solo se si avvicina di lato. La soglia minima (D052) resta come rete di
  sicurezza. Oltre 1 m/s e' uno spigolo che entra in vista (curva), non il muro: decidono le altre regole.
- Taratura su Daniele (4 giri del 21/12): nei 4 punti dove la correzione D073 parte da sola Daniele sterza via dal muro entro 1,5 s (4/4);
  le due "avvicinate" a ~2 m/s (10:03 10,3 s, 11:34 312,1 s), dove Daniele non sterza, restano fuori col tetto 1 m/s.
- Rigioco: correzioni dal muro lontano 33 -> 17 (tolte quelle da muri paralleli), anticipo sulla v1.2.11 16:55 0 -> 0,24 s, 17:01
  0 -> 0,2 s; ping-pong, frenate (0 giuste perse) e fermate allo STOP invariati. Test: 58 (3 nuovi D073, falliscono senza).

## D074 — v1.2.12 in strada: sterza troppo, porta contro i muri; nello stretto manubrio DRITTO (Daniele 22/12 ~16:05, dopo il primo giro)
Parole: «sterza troppi e invece che tenermi lontano dai muri mi sbatte contro i muri. quando la strada o il corrodoio dove passo è
stretto invece che correggere dx e sx puoi anche tenere dritto il manubrio. e una certa hai tenuto troppo im manubrio e mi hai mandato
contro un muretto. poi non è più andato sterzo. da rivedere completamente. andava meglio la v.11 - quindi va migliorata molto la v12.»
E: «avresti già dovuto scaricare in automatico».
- Dove stava l'errore: guida v1.2.12 (D058/D060/D073 correzioni dai muri) provata solo in rigioco a giro APERTO; in strada le correzioni
  si sommano e la tenuta (`ten["obj"]`) tiene il manubrio troppo a lungo. Controllo mio mancato: nessuna prova a giro chiuso dello sterzo.
- Regola: corridoio stretto (muri da entrambi i lati) = manubrio dritto, niente correzioni alternate dx/sx; una correzione si molla
  appena il muro smette di avvicinarsi, mai tenuta fino al muro dall'altra parte.
- D074.1 (Daniele 22/12 ~16:40, dopo la proposta di tornare a 12 gradi): «no. lascia angoli e tutto come la 12. MA deve capire meglio
  come agire asmile. non deve sterzare fisso così tanto. ok che corregga, chiaramente. ma non così fino a buttarmi dall'altra parte.
  c'è da correggere la durata in asmile». => ANGOLI della 1.2.12 invariati (fino a 45 sotto 8 km/h); si corregge la DURATA: la
  correzione dura quanto serve a spostare la bici dei metri chiesti (cinematica: velocità, angolo, passo) e poi si raddrizza, anche
  se il margine misurato non è ancora tornato (la bici gira prima di spostarsi). Errore mio: tenere finché il margine misurato torna.
- Scarico: il giro di #001 delle ultime 48 h si scarica sempre fino a 3 GB liberi (prima: saltato sotto 15 GB) — loggers/pull_from_loggers.py.
- Da fare: analisi del maestro sul giro 22/12 16:00 (perché lo sterzo si è fermato), correzione, prova a giro chiuso, poi rigioco.

## D075 — Le risposte di Daniele sul giro v1.2.12 del 22/12 16:00 e il confronto con la v1.2.11 (22/12 sera)
Pagina `/casi/session_20261222_160043/` (8 momenti), risposte in `training/set_manovre/risposte_daniele_session_20261222_160043.jsonl`.
Daniele: «hai risposte. valutale bene e ripassa tutto il video» e «in questa sessione c'è molto da imparare e mettere in discussione -
confronta con le diff della v11 sulle regole per capire perchè la v12 ha agito così».
- Parole (ultima nota per momento): 1 vicoli «è la regola che mette in errore. Il centro non vuol dire continua a sterzare per tenermi
  in centro. vuol dire che non devo passare troppo vicino ai muri. verifica se la regola è meglio toglierla»; 2 «Tenere dritto (D074):
  se vai dritto non interviene; se ti avvicini a un muro, poco. esatto»; 3 «sembra ok qui»; 4 «sì, stop: dovevi fermarti»; 5 «sbagliata:
  qui non c'è stop … se mi ha sterzato per evitare di mandarmi contro il muretto invece che frenare è ok»; 6 «doveva correggere quel poco
  che bastava per allontanarmi dal muro di dx … doveva frenare per non farmelo prendere. qui verifica meglio co'è successo e se sono
  state applicate regole. valuta se vanno riviste le regole»; 7 «si. non capisco come mai è saltato. c'è stata un'impuntata e in caso il
  freno doveva essere rilasciato nell'immediato. il resto riverificalo bene»; 8 «inutile. erano distanti e poi il corridoio sterzava».
- Confronto v1.2.11 / v1.2.12 sullo stesso giro (`v1_2_12_guida/confronto_v11_v12_1222.py`, v1.2.12 rigiocata = bordo nel 90% dei
  fotogrammi): la v1.2.12 = regole della v1.2.11 INVARIATE + strato nuovo `guida_v1212.py` che rifà le correzioni dai muri. I pezzi nuovi
  che hanno sbagliato: lato ricordato 2 s (MEM_S) e muro «piu' stretto in 1,5 s fino a 8 m» (MURO_S) + tenuta D058 fino al margine:
  correzioni tenute su una misura vecchia (168-170 s: 0,24 m fermo per 2,1 s; la v1.2.11 molla in 0,3 s), muretto sx tenuto
  185,3-187,2 s; «via stretta» e «lato appena protetto» (D060) col muro dx ricordato hanno tolto il ritorno a 187,7-188,2 s (la v1.2.11
  avrebbe sterzato a dx a 187,7 s). Errore che c'era gia' stato: la v1.2.8b (16/12, «troppo a lungo e non sempre nella direzione
  corretta») mollava se il muro non si vedeva per 0,3 s; la v1.2.12 l'ha rimesso senza un controllo che lo fermasse. La v1.2.11 aveva gia'
  il «centro fra i muri» (14/12 R1): la v1.2.12 lo faceva scattare molto di piu' coi lati ricordati.
- Provato e SCARTATO (misurato, non a parere): togliere centro e lati ricordati del tutto (solo lati misurati adesso) e contare il lato
  ricordato solo 0,5 s per la via stretta: sui 4 giri del 21/12 il ping-pong torna (1003 0 -> 9 e poi 5 serie, 1134 0 -> 3, 1655 0 -> 3):
  la memoria serve contro lo sfarfallio della stereo. La D074.1 (durata cinematica, solo se il lato si avvicina) sul giro del 22/12 da'
  gia': correzioni 48 -> 29, tenute >= 1,5 s 8 -> 0, cambi di lato entro 3 s 18 -> 7; il «centro» scatta solo se un lato si avvicina e
  sposta al massimo fino all'obiettivo (= «non passare troppo vicino», non un bersaglio).
- Fatto (G['D075'], D075_FRENA_B3, D075_VEICOLO_LONTANO in `guida_v1212.py`): (D075) una correzione via da un muro MISURATO adesso fuori
  dal corridoio (< 0,10 m) non la tolgono un muro ricordato dall'altro lato ne' il «lato appena protetto»; (D075.3) muro davanti entro
  3,6 m e dentro lo spazio di frenata mentre la bici gira dalla parte di una correzione di Asmile (in corso o finita da < 3 s: il muso
  resta girato) = B3 frena fino a fermi, lo sterzo di B3 resta (la curva della strada no: 14/12 «non e' che in curva devi frenare a
  vacca»); (D075.4) veicolo FERMO oltre max(3,5 m, 1,6 s) + 3 m = prima rallenta, O1 frena piu' vicino se resta.
- Momento 7: il freno di Asmile era a 6-11 gradi (sotto il morso 23,6) e a 0 in 0,1 s: la frenata e l'impuntata erano di Daniele;
  l'anti-impuntata del limiter c'e' (non toccata). Lo sterzo spento: D075.7 sotto.
- Prove: test 66 verdi (4 nuovi D075, uno fallisce con D075 spento come la v1.2.12 del giro); rigioco 21/12 invariato sulla D074.1
  (ping-pong 0, giuste perse 0, negativi D065 non peggiori); giro 22/12: a 188,2 s frena + sterza dx, 142-144 s rallenta invece di frenare.
- Resta: il ritorno a 187,7-188,0 s arriva a 188,2 s (0,5 s dopo la v1.2.11) per la memoria dei lati; angoli grandi a bassa velocita'
  (D055, «lascia angoli»: fino a 45 gradi a 5 km/h); prova a giro CHIUSO prima della firma (memoria feedback_sterzo_giro_chiuso).

### D075.7 — sterzo spento da una sbandata: falso allarme, poi deve tornare da solo (Daniele 22/12 sera, pagina del giro 16:00, momento 7)
- Parole: «si. non capisco come mai è saltato. c'è stata un'impuntata e in caso il freno doveva essere rilasciato nell'immediato. il resto
  riverificalo bene».
- Cosa è successo (registri del giro, 188 s del video): Daniele frena forte davanti al muretto, la bici sbanda (gira di colpo mentre il
  manubrio va dall'altra parte). Il controllo che confronta manubrio e giroscopio l'ha presa per un encoder che non segue e ha spento lo
  sterzo di Asmile fino al riavvio. L'encoder era a posto (centro sui dritti -2,0 prima, -2,5 dopo). Il freno di Asmile in quel momento era
  a 6-11 gradi, sotto il morso, e a 0 in 0,1 s: la frenata era di Daniele; l'anti-impuntata del limiter resta com'è.
- Errore (controllo mio): il controllo non distingueva una sbandata da un guasto, e lo spegnimento per "non segue" non tornava mai.
- Decisione (v1.2.13, comparto attuazione/sterzo): i momenti di sbandata o frenata forte non contano nel confronto; se lo sterzo si spegne
  per "non segue" e poi il giroscopio dice che l'encoder segue di nuovo, con lo zero dei dritti entro 5 gradi (D057), lo sterzo torna
  attivo da solo, con il suono e la riga nel registro. Un salto dello zero o di lettura non torna mai da qui (resta il rizero sui dritti).
- Controllo: test sul giro 22/12 (niente allarme alla sbandata; senza filtro: spento e poi riattivato in pochi secondi; encoder fermo
  simulato e zero spostato: resta spento). Proposta in pi/autonomous/proposte/asmile_v1_2_13 (fuori da git), prima del mock e della firma.

### D075.5 — linea di STOP presa in curva (Daniele 22/12 sera, giro 16:00, momento 4: «sì, stop: dovevi fermarti»)
- Errore (comparto 7 regole / catena dello stop in `training/virtuale/asmile_nuovo.py`, controllo mio): uscendo dal parcheggio in curva
  (k +0,06) la linea, a 152-153 s, si vedeva di sbieco (30-40 gradi dall'asse della camera), a pezzi. La riga trasversale la scartava
  come «profonda/fuori» perché la misurava sull'asse della camera. Poi la conferma vista da lontano guardava solo la vista di adesso:
  la linea è stata vista a 5,9 m e confermata a 3,3 m, quindi è stata scartata come «mai vista da lontano». Nessuna L1.
- Decisione: la riga si misura rispetto all'ARCO della curvatura misurata (entro 35 gradi dalla perpendicolare, come la linea a terra).
  I pezzi della stessa riga si uniscono. La riga attraversa il percorso se, allungata di 1,5 m per lato, arriva all'arco o al corridoio.
  Per la vista da lontano conta la più lontana fra le viste che confermano lo stesso punto. Un incrocio visto da 3 s alla stessa linea
  vale ancora. Si spegne con ASMILE_STOP_D075=0.
- Prova (programma di bordo v1.2.12 rigiocato sul Mac, `python -m asmile --replay`):
  - 22/12: L1 a 153,4 s a 3,0 m. Prima: nessuna.
  - Stop veri del 19/12 18:04 (149-153 s e 304-310 s): invariati.
  - Giri del 21/12 16:55 e 17:01: nessuna L1 nuova.
  - `test_stop_d075.py`: 4 test verdi, uno fallisce con D075 spento.
  - Nel set stop del maestro, 152-155 s sono positivi (provenienza Daniele).
- Resta: la rete vede la linea come «segnaletica» qualsiasi, mai come linea di stop. Serve la testa stop riallenata, D021: il
  riallenamento parte da solo alla soglia del §7.

### D075.6 — niente STOP dallo specchio + riga di bordo (Daniele 22/12 sera, momento 5: «sbagliata: qui non c'è stop»)
- Errore: lo specchio tondo sul palo, oltre la strada, era letto «cartello stop» da 151 s. La riga bianca di bordo alla base del muro
  lo «confermava» (cartello e riga negli ultimi 3 s, in qualunque punto). Risultato: L1 a 7,3 m e bici ferma in strada a 162 s.
- Decisione: un cartello STOP deve essere quasi quadrato (alto/largo almeno 0,75: un ottagono visto di sbieco si stringe, non si
  allarga) e misurare 0,4-1,1 m con la stereo. Lo specchio era 0,57 x 0,32 m, alto/largo 0,42-0,57. Sotto 14 px di altezza resta il
  conteggio di prima. Cartello e riga si confermano a vicenda solo se stanno nello stesso punto del mondo (entro 3 m, odometro +
  distanza): il cartello sta alla linea.
- Prova: il rigioco del giro intero 22/12 con la v1.2.12 rifà la L1 falsa (157,2-162,0 s, «STOP a 7,6 m»); con D075.6 sparisce.
  Test `test_specchio_non_e_un_cartello_stop`. Nel set stop, 157-162 s sono negativi difficili (provenienza Daniele,
  `verifiche_a_occhio.json`).
- La sterzata a 45 gradi a 164 s (momento 5, seconda parte: «se mi ha sterzato per evitare di mandarmi contro il muretto invece che
  frenare è ok») nasce dalla fermata falsa contro il muro. Va con lo sterzo (D075).

### D075.8 — fermo da solo prima della linea: la fermata e' fatta (default del capo, 22/12 sera)
- Caso: giro 16:00, Daniele fermo (ruota < 0,1 m/s) a ~1,8 m dalla linea a 155,0 s e riparte; con D072 + 3000015 («stop da rispettare»,
  10:20:12 fermi a 4,7 m) Asmile avrebbe frenato di nuovo alla ripartenza per portarlo alla linea.
- Default (SMETTI DI CHIEDERE, dentro le linee rosse: e' meno freno, ripartire lo decide Daniele D068): ruota ferma davvero entro 2 m dal
  punto = fermata fatta. Chi rotola piano senza fermarsi (10:03 1031,9 s) e chi si ferma a 4,7 m arrivano ancora alla linea.
  `guida_v1212.py` `_punto_fermata` (fermo_vero). Da confermare con Daniele al prossimo giro.

### D075.9 — Asmile più distante dai muri di Daniele (Daniele 22/12 sera)
- Parole: «tu passi a 10–25 cm dal muro a 10 km/h senza problemi; asmile meglio più distante».
- Errore mio (riferimento): nella knowledge avevo scritto che le soglie d'intervento «sono larghe» guardando quanto vicino passa Daniele.
- Regola: il margine di Asmile non si abbassa mai copiando quanto vicino passa Daniele; resta 0,30 + 0,03 v dal bordo bici (D052) o cresce.
  driving_patterns.md K2 corretto + A15. Nessuna soglia cambiata nella 1.2.13.


### D075.10 — prova a GIRO CHIUSO dello sterzo e muso massimo 6 gradi (capo, 22/12 sera, prima della firma della 1.2.13)
- Promessa a Daniele dopo il giro v1.2.12 (memoria feedback_sterzo_giro_chiuso): `training/virtuale/v1_2_12_guida/giro_chiuso_sterzo.py`.
  Le correzioni chieste SPOSTANO la bici (manubrio a 20 gradi/s dopo 0,25 s, psi' = v tan(g x 0,55)/1,15, y' = v sin psi; Daniele
  raddrizza e torna sulla sua linea) e i muri si vedono spostati. Tratti: 22/12 29-50, 80-112, 166-178, 181-190 s; 21/12 16:55 37-49 s.
- La v1.2.12 del giro a giro chiuso rifa' l'errore visto in strada: 2o vicolo muso 26,5 gradi, bici spostata 1,40 m, 9 fotogrammi col
  muro oltre il bordo bici (Daniele 0). Totale fotogrammi oltre il bordo: Daniele vero 9, v1.2.11 15, v1.2.12 del giro 28.
- Con D074.1+D075 e muso massimo 12 gradi: 16. Causa (84,7-86,5 s): correzione di 0,21 m verso il centro, il muso girato di 8,5 gradi
  porta il muro di 3 m davanti 0,4 m piu' vicino. Fatto: D074_PSI_MAX 12 -> 6 (la correzione molla quando il muso e' girato di 6 gradi):
  16 -> 9; ping-pong a giro chiuso 4 (v1.2.11 8); a giro aperto sui 21/12 ping-pong 0, giuste perse 0, negativi D065 invariati.
- Provati e SCARTATI: (a) «centro fra due muri solo sotto 0,00 m» (9-10 fotogrammi ma = lasciare Asmile piu' vicino ai muri: contro
  D075.9 «meglio più distante»); (b) un lato misurato fuori dal corridoio che ignora il lato ricordato: 18 fotogrammi e ping-pong 21/12
  1003 0 -> 1, 1655 0 -> 2; (c) centro solo se il lato stretto e' misurato adesso: 16, discesa 16:55 3 -> 6. Nessuna soglia di margine
  cambiata (D052/D075.9).
- Test: `test_guida_v1212.GiroChiuso` (fallisce con la v1.2.12 del giro e con muso 12 gradi). Limite: Daniele simulato (raddrizza in
  0,6 s, torna in 3 s), velocita' registrata (la frenata D075.3 al muretto non sposta la bici nel modello).
