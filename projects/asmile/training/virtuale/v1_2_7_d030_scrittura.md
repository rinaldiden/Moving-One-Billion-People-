# v1.2.7 — D030: la scrittura su SD separata da Asmile (15/12)

## In breve, per Daniele

- **Cosa hai chiesto (D030).** La scrittura su SD non deve rallentare Asmile in nessun modo: devono essere cose separate. Con il carico di scrittura i tempi di Asmile e del sensor_hub devono essere **indistinguibili** da quelli senza carico, cioè dentro il rumore che c'è fra due corse uguali senza carico. Nessuna riga persa.
- **Cosa ho fatto.** I processi di guida non scrivono più sulla SD, nemmeno con un thread. Sono Asmile (con il video delle camere), sensor_hub, avoid collision/limiter, brake elector e sterzo.
  - Mettono le righe in una **coda in RAM** (/dev/shm): è una copia in memoria, senza mai aspettare.
  - Su SD le porta **un processo separato**, lo scrittore: gira sul core 0, con la priorità più bassa per il disco e per la CPU.
  - Se lo scrittore resta indietro, i processi di guida non lo sanno nemmeno. La coda tiene **minuti** di registro: 3,4 min di video, oltre 20 min di sensori. Solo oltre quel limite le righe si scartano, e vengono contate.
  - Anche il **video** è passato allo scrittore: prima lo scriveva Asmile stesso, con un thread dell'encoder dentro il suo processo.
- **Altre cose trovate e tolte dal ciclo.**
  - Asmile leggeva ogni secondo dalla SD il file della tensione 5V.
  - Lo sterzo leggeva ogni 0,2 s dalla SD il registro dell'interruttore. Leggere un file che cresce fa scrivere il journal: è lo stesso blocco del video.
  - Asmile caricava due moduli Python dalla SD durante la guida (al primo passo e alla prima sterzata).
  - Bug vecchio: 4 tipi di righe dello sterzo (encoder_saltato, salto, zero_fuori, non_segue) **non sono mai state scritte**, per un errore di nome. Ora ci sono.
- **Prova sul Mac.** Ho usato Asmile vero, con stereo, segmentazione e regole, sul video del 07/12 a tempo vero, il sensor_hub vero, il limiter vero e lo scrittore vero. Le corse:
  - 4 senza carico;
  - 4 con un carico di scrittura enorme sullo stesso disco: ~900 MB/s con fsync fino al disco;
  - 2 con lo scrittore **fermato per 10 s**.

| ms (p50 / p99 / max) | senza carico (4 corse: rumore) | con carico (corse 1-3) | carico 4 (Mac occupato da altro) | scrittore fermo 10 s |
|---|---|---|---|---|
| Asmile, ciclo | 16,5–17,5 / 45,1–49,0 / 48,5–53,9 | 16,3–16,8 / 44,5–45,8 / 47,6–48,8 | 18,9 / 212,6 / **760** | 16,4–16,5 / 44,5–45,3 / 48,6–48,8 |
| Asmile, foto → decisione | 36,7–37,9 / 66,0–69,8 / 69,0–74,9 | 36,5–36,7 / 65,3–65,4 / 68,6–69,8 | 40,1 / 277,6 / **833** | 36,5 / 64,9–65,4 / 69,6–69,8 |
| Asmile, fra due decisioni | 67,2–68,5 / 97,9–100,6 / 101,5–105,4 | 66,5–67,1 / 97,9–98,6 / 101,7–104,1 | 68,4 / 273 / **1777** | 67,0–67,2 / 96,9–97,9 / 102,8–103,7 |
| sensor_hub, fra due righe | 20,0 / 24,5–24,7 / 24,9–25,0 | 20,0 / 24,5–24,6 / 24,9–25,0 | 20,0 / 30,8 / **688** | 20,0 / 24,6–24,7 / 25,0–25,8 |
| limiter, fra due cicli | 20,0 / 24,6–24,7 / 25,0–26,4 | 20,0 / 24,6 / 24,9–25,0 | 20,0 / 30,0 / **678** | 20,0 / 24,6–24,7 / 25,0 |

- **Righe perse: 0 in tutte le 11 corse.** Registro di Asmile, sensor_hub, limiter, frames_*.csv e video sono uguali byte per byte fra quello che è entrato in RAM e quello che è finito sul disco. **Operazioni su disco nei processi di guida dopo l'avvio: 0** (registrate con un audit di Python a ogni open/rename/mkdir).
- **Il verdetto, detto chiaro.**
  - Corse con carico 1-3: p50, p99 e max di tutto stanno **dentro il rumore** fra le 4 corse senza carico. Solo il p50 di hub e limiter si sposta di 0,01-0,03 ms, sul limite della misura.
  - Lo scrittore fermo 10 s **non cambia niente**: nei 10 s di fermo i tempi stanno dentro quelli senza carico, e la coda in RAM si è riempita solo al 4,7 %.
  - **Ma il criterio pieno "indistinguibili" sul Mac NON è raggiunto**, per due motivi:
    1. il confronto delle distribuzioni intere (test KS) vede una differenza piccola. Va nel verso opposto: con il carico Asmile è un po' **più veloce** (p50 16,3-16,8 contro 16,5-17,5). Penso al clock della CPU del Mac più alto sotto carico, ma non è dimostrato;
    2. nella corsa **carico4** tutti e tre i processi si sono fermati insieme per 0,6-0,7 s, due volte. Si è fermato anche il sensor_hub, che sul disco non fa niente (audit = 0). In quel momento sul Mac girava una compilazione Rust di un altro lavoro (~400 % di CPU) e c'erano 4,4 GB di swap. Sul Mac `mlockall` non esiste. È un fermo di tutto il sistema operativo, non una scrittura dei processi di guida. **Sul Mac non lo posso escludere né dimostrare**: è la ragione per cui sul Pi servono mlockall, i core separati e la prova sul Pi.
- **Cosa serve da te.** Al primo ON della v1.2.7: `sudo bash prove/prova_d030_pi.sh`, a bici ferma, ~11 min. È la stessa prova sul Pi vero, con dd sulla SD. L'on-check controlla D030 da solo a ogni ON. Poi le decisioni sui core (sezione 2.4).

## 1. Inventario: ogni operazione su file dentro i processi di guida (v1.2.6 → v1.2.7 D030)

SD = scheda (ext4 su /data e /home). RAM = tmpfs (/dev/shm, /run; /tmp solo se è in RAM, lo controlla l'on-check). Righe della v1.2.6 (`~/asmile_rilasci/asmile-v1.2.6/files`).

### Asmile (`python -m asmile`, lanciato dal registratore; camere, visione, guida in un processo)

| operazione | file:riga (v1.2.6) | dove | nel ciclo? | ora (D030) |
|---|---|---|---|---|
| **video h264** delle 2 camere: `FileOutput` di picamera2, lo scrive il **thread dell'encoder dentro Asmile** | camere.py:72 | SD | sì, 30 pacchetti/s | pacchetti copiati nell'anello `video` (256 MB in RAM, ~3,4 min); `video_*.h264` li scrive lo scrittore |
| pts_*.txt (una riga per fotogramma, stesso FileOutput) | camere.py:72 | SD | sì | anello `video`, scritto dallo scrittore |
| frames_*.csv: `write()` nella callback della camera (v1.2.7 prima: thread `camere_csv` nello stesso processo) | camere.py:46 | SD | sì, 30 righe/s | `FileAnello` → anello `asmile` |
| `mkdir` della cartella della sessione | camere.py:31 | SD | avvio | la crea lo scrittore al primo record |
| registro `asmile_*.jsonl`: write + flush a ogni riga, **fsync** su stretto/emergenza/frenata e ogni 50 righe (v1.2.7 prima: thread nello stesso processo) | registro.py:18, 30, 34 | SD | sì | `Registro` su `FileAnello`: niente thread, niente fsync nel processo (il fsync lo chiede allo scrittore) |
| `os.makedirs` della cartella del registro | registro.py:16 | SD | avvio | dallo scrittore |
| stdout del servizio sterzo (figlio) aperto da Asmile | __main__.py:90 | SD (`/data/logging/vesc/…log`) | il figlio ci scrive a ogni evento | `/run/asmile/sterzo_asmile_servizio.log` (RAM), lo scrittore lo copia su SD ogni 2 s |
| **lettura** di `/data/asmile_health.csv` ogni 1 s (5V del Pololu) | ritmo.py:14 | SD | sì | `/dev/shm/asmile_health_ultima.csv` scritta da health_logger. Leggere dalla SD un file che cresce aggiorna atime (relatime), cioè una scrittura nel journal ext4: può aspettare il video |
| **import pigri** nel ciclo: `numpy.ma` al primo passo, `asmile.sterzo` alla prima correzione (4 s dopo) | trovati dall'audit sul Mac | SD (.pyc) | sì, una volta | `preimporta()` all'avvio (+ `asmile.suoni`, `sterzo_calib`, `freno_arbitro.buzzer`, …) |
| page fault su codice/.so/modelli | — | SD | sì, se la RAM è sotto pressione | `mlockall` (current+future+onfault) all'avvio; serve `config/d030-asmile-memlock.conf` (utente asmile) |
| richiesta al limiter `scrivi_atomico` | servizio.py:49 | RAM (/run/asmile) | sì | invariato |
| stato del hub letto (Veicolo, 100 Hz) | guida.py:138 | RAM (/dev/shm) | sì | invariato |
| `/sys/.../thermal`, flag `/run/asmile/*` | ritmo.py:25, velocita.py:400 | RAM/sysfs | sì | invariato |
| letture `/data/asmile_comanda_ok`, `limiter_ombra`, `/data/steering_limits_*`, modelli, manifesto | __main__.py:220-310 | SD | solo all'avvio | invariato (prima del ciclo) |

### sensor_hub (`pi/sensors/sensor_hub.py`, 50 Hz, root)

| operazione | file:riga (v1.2.6) | dove | nel ciclo? | ora |
|---|---|---|---|---|
| sensors_*.csv + actuators_*.csv: write a ogni riga, **flush+fsync ogni 50 righe** (v1.2.7 prima: thread `hub_scrittore` nello stesso processo) | 450-477 | SD | sì | anello `hub` (32 MB, ~20 min); fsync ogni 50 righe chiesto allo scrittore |
| apertura/rotazione oraria, `os.path.exists` per il nome unico, .json meta (json atomico) letto e riscritto | 434-481 | SD | sì (1/ora) | record `N` (nome unico deciso dallo scrittore, stesso schema `_<boot>_k`) e `R` (json atomico) |
| `os.makedirs(OUT_DIR)` | 432 | SD | avvio | dallo scrittore |
| `/tmp/gps_state.json` (json atomico a ogni campione GPS) | 580 | /tmp | sì | invariato; l'on-check verifica che /tmp sia in RAM |
| letture `/tmp/encoder_*`, `/tmp/bike_speed.json`, `/dev/shm/asmile_vesc.json`, `/dev/shm/asmile_limiter.json`, actuators.log in /dev/shm (+ rename per rotazione) | 305-409 | /tmp e RAM | sì | invariato |
| stato live `/dev/shm/asmile_hub.json` | 600 | RAM | sì | invariato |
| `print` alla rotazione (journald) | 459 | socket di journald | 1/ora | tolto dal ciclo |
| mlockall | — | — | — | aggiunto (meta `mlock`) |

### avoid collision / limiter (`speed_limiter_v3.hw`, 50 Hz, SCHED_FIFO 45, lanciato dal master)

| operazione | file:riga (v1.2.6) | dove | nel ciclo? | ora |
|---|---|---|---|---|
| `attivo_/ombra_*.csv` (RegistroOmbra, una riga per ciclo), write+flush nel thread `scrittore_sd` del limiter | hw.py:355-375 | SD | sì | `FileAnello` → anello `limiter`; la coda diventa `CodaInline` (nessun thread) |
| registri `speedlimiter_*.jsonl` e `avoid_collision_*.jsonl` (RegistroAsync: write, flush, fsync sugli importanti, nel thread) | hw.py:545-552, scrittore.py:71 | SD | sì | Registro su anello; fsync chiesto allo scrittore |
| `/data/freno_angolo` (scrivi_angolo, nel thread) | hw.py:159 | SD | a ogni cambio | `/run/freno_angolo` subito + record `R` allo scrittore |
| copia dei registri in RAM di arbitro e backup su SD (CopiaRegistro, ogni 2 s, nel thread) | hw.py:583, copia_registro.py:22-28 | SD | sì | la fa lo scrittore (`COPIE`) |
| contatto del freno (json atomico, nel thread) | hw.py:499 | SD | 1/20 s | record `R` (oggi nel limiter `stato_contatto` è None: non scrive) |
| `os.path.exists(/data/asmile_comanda_ok, /data/limiter_ombra)` ogni 0,5 s, con tetto 1 ms (IoConTimeout) | controllo.py:95, hw.py:570 | SD (solo stat) | sì | **invariato** (vedi "non fatto") |
| letture `/tmp/encoder_wheel_cum`, `/tmp/gps_state.json`, `/tmp/bike_speed`, `/run/asmile/avoid_collision.json`, battito/stato/fault/stallo su /run | hw.py:422-471, 506-623 | /tmp e RAM | sì | invariato |
| `print` di log_ciclo → stdout = `/tmp/speed_limiter_v3.log` | hw.py:563 | /tmp | sì | invariato (in RAM se /tmp è tmpfs: controllato) |

### brake elector (`freno_arbitro.arbitro_main`, SCHED_FIFO 50)

| operazione | file:riga | dove | nel ciclo? | ora |
|---|---|---|---|---|
| `/data/freno_angolo`: **un thread nuovo a ogni angolo** che apre e scrive sulla SD | arbitro_main.py:67 | SD | sì | record `R` nell'anello `arbitro` (1 MB) |
| `/run/freno_angolo` (pwrite), `/run/brake_elector.log` (RegistroRun), token, canali /dev/shm | arbitro_main.py:74, arbitro.py:87-90 | RAM | sì | invariato |

### backup (`freno_arbitro.backup_main`)
Nessuna scrittura su SD. `os.path.exists` di `/data/asmile_comanda_ok`, `/data/limiter_ombra` con tetto 10 ms (backup_main.py:39): solo stat, **invariato**. Legge `/data/speed_limiter_v3_contatto.json` una volta all'avvio.

### sterzo_asmile (`pi/steering/sterzo_asmile.py`, figlio di Asmile, loop 400 Hz)

| operazione | file:riga (v1.2.6) | dove | nel ciclo? | ora |
|---|---|---|---|---|
| registro `sterzo_*.jsonl` (Registro: write, flush, fsync importanti) | 98 | SD | sì | anello `sterzo` |
| `sterzo_asmile_*.csv` (buffering a riga) | 103 | SD | sì | `FileAnello` |
| `sterzo_asmile_loop_*.csv` (una riga per ciclo in corsa, 400 Hz) | 305 | SD | sì | `FileAnello` |
| **lettura del registro dell'interruttore su SD ogni 0,2 s** (`stato_master`, file che cresce → atime → journal) | 125-140 | SD | sì | `/run/asmile_master_on` fresco < 5 s (lo stesso file che arma il brake elector); vecchio/assente = OFF |
| stdout (print a ogni evento) | — | era SD | sì | /run (vedi Asmile) |
| `os.path.exists` di `/data/asmile_sterzo_ok`, `comanda_ok`, `limiter_ombra` ogni 0,2 s e prima di ogni corsa | 243, 526 | SD (solo stat) | sì | **invariato** (vedi "non fatto") |
| `/dev/shm/asmile_vesc.json`, hub da /dev/shm | 227, 313 | RAM | sì | invariato |

### Il video: chi lo scriveva
Lo scriveva **Asmile stesso**: picamera2 `LibavH264Encoder` + `FileOutput` girano in thread dentro il processo di Asmile (camere.py:72); con `/data/asmile_bordo` il vecchio `dual_cam_recorder.py` non c'è. Ora l'encoder è ancora in Asmile (CPU), ma i byte non toccano la SD: `UscitaAnello` li copia nell'anello `video`, `video_*.h264` e `pts_*.txt` li scrive lo scrittore.

## 2. Cosa cambia (cartella privata `pi/autonomous/proposte/asmile_v1_2_7/`, non su git)

### 2.1 Nuovi (pi/autonomous/scrittura/)
| file | cosa |
|---|---|
| `anello.py` | coda in RAM fra un processo di guida e lo scrittore: file mappato in /dev/shm/asmile_scrittura, record con CRC (ordine della memoria su ARM), pagine toccate tutte all'avvio, `metti()` non aspetta mai (pieno = scarta e conta). `FileAnello` (oggetto file per csv.writer/Registro), `usa(nome)`, `mlock()`. Taglie: video 256 MB, asmile/hub/limiter/sterzo 32 MB, arbitro 1 MB |
| `scrittore_sd.py` | l'unico processo che scrive su SD: legge gli anelli, scrive, fa i fsync chiesti, nomi unici del hub (`_<boot>_k` come prima), json atomici, copie dei registri /run (arbitro, backup, sterzo) che prima faceva un thread del limiter. Scrive solo sotto /data/logging e /home/asmile/training_sessions (+ /data/freno_angolo e il contatto, solo da anelli di processi root: mai i file-interruttore). Registro "ritardi da SD" ogni minuto: `/data/logging/scrittura/scrittore_<boot>.jsonl`; stato live in RAM `stato.json` |
| `asmile-scrittore-sd.service` | core 0, `CPUSchedulingPolicy=idle`, `Nice=19`, `IOSchedulingClass=idle`, `MemoryHigh=256M`, riparte da solo |
| `controllo_d030.py` | per on-check e prova sul Pi: scrittore vivo, persi = 0, **nessun file aperto in scrittura su SD dai processi di guida** (/proc/PID/fd + fdinfo), /tmp in RAM, niente swap su disco |
| `test_anello.py` | 4 test (avvolgimento, pieno senza attese, thread + scrittore, nome unico + radici): OK |
| `systemd/*.service.d-d030.conf` | PROPOSTA: hub, master (limiter), brake elector, backup su core 1-3 |

### 2.2 Cambiati
| file | cambio |
|---|---|
| `asmile/__main__.py` | `anello.usa("asmile")` + anello `video` prima delle camere; `RegistroSicuro` senza thread (Registro su anello); `preimporta()`; `mlock()`; riga `scrittura` ogni 10 s e nella `fine` (persi, quanto pieno, età dello scrittore); stdout dello sterzo in /run |
| `asmile/camere.py` | frames_*.csv su `FileAnello`; video e pts con `UscitaAnello` (Output di picamera2, stessa logica di FileOutput: dal primo fotogramma chiave, pts `%.3f` ms; anello pieno = scarta fino al prossimo chiave e conta); niente mkdir; `salute()` riporta `anello_persi` |
| `asmile/ritmo.py` | 5V da `/dev/shm/asmile_health_ultima.csv` |
| `power/health_logger.py` | scrive anche l'ultima riga in /dev/shm |
| `avoid_collision/registro.py` | con l'anello del processo: `FileAnello`, fsync chiesto allo scrittore; chiavi riservate rinominate `<chiave>_dato` (le righe perse dello sterzo) |
| `sensors/sensor_hub.py` | `Writer` riscritto: anello `hub`, nessun thread, nessun file aperto; stesse righe/file/rotazione/json; `mlock` |
| `speed_limiter_v3/hw.py`, `scrittore.py` | `usa("limiter")` + `CodaInline` (niente thread); RegistroOmbra su `FileAnello`; `/data/freno_angolo` e contatto via anello; copie dei registri allo scrittore; riga `stop` con lo stato dell'anello |
| `freno_arbitro/arbitro_main.py` | `/data/freno_angolo` via anello `arbitro` (prima: un thread nuovo per ogni angolo) |
| `steering/sterzo_asmile.py` | `usa("sterzo")` + `mlock` quando parte da Asmile; csv su `FileAnello`; `stato_master()` da `/run/asmile_master_on` fresco < 5 s (vecchio = OFF, lo sterzo non aziona) invece del registro su SD |
| `freno_arbitro/on_check.py` | controllo D030: se KO la versione non viene promossa (motivi `D030: ...`) |
| `config/99-asmile-scritture.conf` | tenuto (scritture piccole e continue) + nota D030 |
| `config/d030_core_e_disco.sh` | PROPOSTA: flusher del kernel e interrupt della SD sul core 0, scheduler BFQ (l'unico che rispetta I/O idle) |
| `config/d030-asmile-memlock.conf` | PROPOSTA: memlock illimitato per l'utente asmile (senza, mlockall di Asmile fallisce: riga `mlock` del registro) |

### 2.3 Funzioni: elenco prima, controllo dopo
Ogni file che si scriveva prima si scrive ancora, con lo stesso nome e le stesse righe. Contato sul Mac: registro di Asmile, sensors_*.csv + .json, ombra/attivo_*.csv, frames_*.csv, video_*.h264, pts_*.txt. Non esercitati sul Mac, ma stesso codice (`FileAnello`/`R`): actuators_*.csv, registri jsonl del limiter, `/data/freno_angolo`, csv dello sterzo, copie dei registri di arbitro, backup e sterzo. Test esistenti tutti OK: test_velocita_asmile, test_controllo_sterzo, avoid_collision (decisione 10, riserva 3, limiter_avoid 8), test_sterzo_asmile_v127 (10).

### 2.4 Core del Pi (DA DECIDERE con le misure del Pi)
Il Pi 5 ha 4 core e Asmile li usa tutti: camere ed encoder su 0-1, segmentazione su 1, depth su 2-3. **Un core tutto libero per lo scrittore non c'è** senza togliere qualcosa ad Asmile.
- Proposta: scrittore, flusher del kernel e interrupt della SD sul core 0. Lo scrittore è SCHED_IDLE, quindi prende solo la CPU che avanza e mai quella delle camere.
- Hub, limiter, brake elector e backup vanno su 1-3.
- Togliere del tutto il core 0 ad Asmile (camere su 1) costerebbe CPU all'encoder h264 software: non l'ho fatto.

## 3. Prova sul Mac

Script in `pi/autonomous/proposte/asmile_v1_2_7/prove/d030/`:
- `prova_d030_mac.py`: corse;
- `riassunto_mac.py` + `confronto.py`: criterio;
- `campiona_lsof.sh`: file aperti.

Risultati in `prove/d030/risultati_mac/`: `riassunto_tutte.json`, `riassunto_senza_carico4.json`, `*/risultati/analisi.json`, `lsof_disco_riassunto.txt`.

**Cosa gira (domanda: Asmile vero o un processo che lo imita?).** Gira l'**Asmile vero**, con processi separati come sul Pi:
- **Asmile**: `asmile.__main__.main()` del pacchetto `pi/autonomous/asmile` della v1.2.7, cioè ingresso + depth stereo ONNX + segmentazione ONNX + guida con le regole v1.2, Asmile v1 in ombra, policy e richiesta al limiter. Va in modo `--replay`, sulla sessione `session_20261207_171444` (120 s, 15 fps a tempo vero, in modo COMANDA).
  - Imitate sono solo **le camere**: un thread dentro il processo di Asmile consegna a 15 fps i pacchetti h264 veri della sessione e le righe frames_*.csv alla stessa `UscitaAnelloBase`/`FileAnello` del Pi. La parte picamera2 (`UscitaAnello(Output)`) gira solo sul Pi.
  - La sessione 14/12 18:13 sul Mac non ha i video (solo `.riscarico` parziale): ho usato quella del 07/12.
- **sensor_hub**: `main()` vero. Sul Mac non ci sono sensori: righe a 50 Hz con le colonne vuote.
- **limiter**: `Controllo` vero a 50 Hz con il `RegistroOmbra` vero, con i sensori della sessione e il servo finto. Non è `hw.main()`: niente GPIO, niente arbitro.
- **scrittore**: `scrittore_sd.py` vero, con `taskpolicy -b` (CPU e I/O in background sul Mac).
- Gli anelli stanno su un disco in RAM (/Volumes/asmile_ram, come /dev/shm); la "SD" è il disco del Mac.

**Carico**: un processo scrive blocchi da 8 MB di continuo sullo stesso disco, con `F_FULLFSYNC` ogni 64 MB: 730-940 MB/s. Lo scrittore aveva fsync fino a 194 ms (363 ms in carico4) e scritture fino a 2,1 s. **Arresto dello scrittore**: SIGSTOP per 10 s a 40-50 s di video (anche con il carico).

**Corse**: senza1, carico1, senza2, carico2, stop10, carico_stop10, senza3, carico3, senza4, carico4 (alternate, 120 s); più carico_lsof (60 s).

**Criterio D030** (`confronto.py`):
- rumore = differenza fra le corse senza carico (4);
- una corsa con carico è "dentro il rumore" se p50/p99/max non escono dall'intervallo delle corse senza di più del rumore stesso;
- per la distribuzione intera: test KS con carico ≤ il KS peggiore fra coppie senza.

| | con carico (1-3) | con carico (1-4) | scrittore fermo 10 s |
|---|---|---|---|
| Asmile ciclo p50/p99/max | dentro / dentro / dentro | FUORI / FUORI / FUORI (carico4) | dentro / dentro / dentro |
| Asmile foto→decisione | dentro / dentro / dentro | FUORI (carico4) | dentro / dentro / dentro |
| Asmile fra decisioni | dentro / dentro / dentro | FUORI (carico4) | dentro / dentro / dentro |
| hub fra righe | p50 +0,01 ms FUORI / dentro / dentro | FUORI (carico4) | p50 +0,01 / dentro / max +0,76 ms (a 72,8 s, NON durante il fermo) |
| limiter fra cicli | p50 +0,03 ms FUORI / dentro / dentro | FUORI (carico4) | dentro / dentro / dentro |
| distribuzione intera (KS) | FUORI per 4 misure su 5 (foto→decisione dentro) | FUORI | FUORI per 4 su 5 |

Lettura onesta:
- **Con carico (corse 1-3): p50, p99 e max dentro il rumore.** Asmile è anzi leggermente più veloce con il carico, ed è questo che fa scattare il KS. Il confronto appaiato fotogramma per fotogramma lo conferma: con carico la media va da -1,6 a +0,5 ms, fra corse senza da -1,3 a +1,6 ms.
- **Il criterio pieno (anche la distribuzione intera) sul Mac non è raggiunto**: le distribuzioni sono un po' diverse, nel verso "più veloce". Causa non dimostrata: il clock della CPU del Mac sotto carico.
- **carico4**: fermi di 0,6-0,75 s **contemporanei** in Asmile, hub e limiter (a 52,3 s e 85,8 s di video), più 18 s di Asmile lento (fotogrammi saltati: 278 contro 60).
  - Il hub e il limiter non hanno fatto nessuna operazione su disco (audit 0, coda 0 persi).
  - Subito dopo sul Mac girava `rustc` di un altro lavoro (7 processi, ~400 % di CPU) e lo swap era di 4,4 GB. Sul Mac `mlockall` non c'è (errno 78), quindi i processi possono andare in page-in dallo swap.
  - È un fermo del sistema intero, non delle scritture. **Non è dimostrato quale delle due cause** (CPU o page-in).
- **Scrittore fermo 10 s**: nella finestra del fermo Asmile (ciclo p50 13,7-13,9 ms, max 40,8-41,9), hub e limiter stanno dentro o sotto le stesse finestre delle corse senza (p50 14,0-17,2, max 41,5-48,3); hub e limiter p50 20,0, max 24,8-25,0 come senza. Coda in RAM piena al 4,7 % al massimo (video 256 MB: reggerebbe ~3,5 min), 0 righe perse.
- **Righe**: entrate = su disco per ogni file, in tutte le 11 corse (es. senza1: registro di Asmile 4593/4593, hub 5960/5960, limiter 6019/6019, frames 1801/1801, video 75 130 516/75 130 516 byte). `persi` = 0 in ogni anello. `rifiutati` = 0, `errori` = 0.

**Nessuna operazione su SD nei processi di guida: due controlli.**
1. **Audit di Python** in Asmile, hub e limiter, dal primo ciclo alla fine: ogni `open`, `os.*` (rename, replace, mkdir, remove, listdir) e `subprocess` su un percorso non in RAM. **0 in tutte le 11 corse.** Prima della correzione ne aveva trovati: gli import pigri di `numpy.ma` e `asmile.sterzo`. Limite: vede solo Python, non le librerie C (onnxruntime, libcamera).
2. **`fs_usage`/`dtruss` richiedono root e sul Mac la password sudo non c'è.** Ho usato `lsof` ogni 1 s sui PID di guida durante una corsa con carico (`campiona_lsof.sh`, 42 campioni), cercando file regolari aperti in scrittura fuori dal disco in RAM:
   - hub e limiter: solo stdout/stderr (redirezione della prova; nel ciclo non stampano);
   - Asmile: stdout/stderr e, **solo sul Mac**, i database sqlite della telemetria di onnxruntime per macOS (`~/Library/Application Support/Microsoft/DeveloperTools/.onnxruntime/onnxruntime.db*`) e le cache di CFNetwork (`~/Library/Caches/org.python.python/Cache.db*`, `HTTPStorages`). Le apre la libreria in C, non il codice di Asmile; sul Pi (Linux) non esistono. Non so se ci scriva durante il ciclo: sul Pi lo dice `controllo_d030.py` (fd in scrittura sui dischi veri dei processi di guida).

## 4. Prova sul Pi e controllo a ogni ON

`prove/prova_d030_pi.sh` (da `pi/autonomous/proposte/asmile_v1_2_7/prove/`, sul Pi va con il deploy). Come root, bici ferma sul cavalletto, master ON, Daniele alla bici. ~11 min.
1. `controllo_d030`:
   - scrittore vivo;
   - 0 perse;
   - nessun file in scrittura su SD nei PID di Asmile, hub, limiter, brake elector, backup e sterzo;
   - /tmp in RAM;
   - niente swap su disco.
2. Cinque fasi da 120 s: senza1, carico1, senza2, carico2, stop. Carico = `dd` da 1 GB con `conv=fsync` su /data, ripetuto, sul core 0. Stop = SIGSTOP dello scrittore per 10 s.
3. Di nuovo `controllo_d030` (persi deve restare 0).
4. `d030/analizza_d030_pi.py`: legge i registri veri nelle finestre di ogni fase, sullo stesso orologio:
   - Asmile: foto→decisione e intervallo dalle righe `policy`, ciclo da `campione.ms.totale`;
   - hub: `t_ms` del sensors_*.csv;
   - limiter: colonna `t`.

   Poi applica lo stesso criterio del Mac (`confronto.py`) e stampa le ultime righe "ritardi da SD" dello scrittore. Esce 0 solo se tutto è dentro il rumore e 0 perse.

Non tocca freno, sterzo, servizi o file di guida: fa solo dd su /data (che poi cancella), SIGSTOP/SIGCONT dello scrittore e letture. Con la bici ferma non ci sono comandi.

**A ogni ON (on-check)**: `on_check.osserva()` chiama `scrittura.controllo_d030.controlla()`; un KO (`D030: ...`) blocca la promozione della versione.

**Registri di ogni giro ("ritardi da SD")**:
- `/data/logging/scrittura/scrittore_<boot>.jsonl`: una riga al minuto con scrittura/fsync massimi, anello più pieno in %, persi per processo, corrotti ed errori;
- nel registro di Asmile, una riga `scrittura` ogni 10 s e nella `fine`;
- nel .json orario del hub: `righe_perse`, `coda_max`, `mlock`;
- nella riga `stop` del limiter: lo stato del suo anello.

## 5. Cosa NON è provato / non fatto

- **Niente sul Pi** (spento): nessuna misura vera. picamera2 `UscitaAnello(Output)`, cioè firma di `outputframe`, attributo `recording` e formato dei pts, non è mai girata: sul Mac gira solo la sua logica (`UscitaAnelloBase`).
- **Criterio D030 pieno sul Mac non raggiunto**:
  - KS FUORI (con il carico Asmile è più veloce: causa non dimostrata);
  - carico4 con fermi di sistema di 0,6-0,75 s in tutti i processi, anche quelli senza I/O, mentre il Mac aveva rustc e 4,4 GB di swap.

  Sul Mac non si possono fissare i core (niente taskset) e `mlockall` non esiste: l'effetto CPU e quello I/O non si separano come chiede la prova. Sul Pi lo script mette il dd sul core 0.
- **Core separati: proposti, non installati e non decisi.** Sul Pi 5 non c'è un core libero senza togliere CPU all'encoder h264 software di Asmile (sezione 2.4). Anche `d030_core_e_disco.sh` (flusher, IRQ della SD, BFQ) e `d030-asmile-memlock.conf` sono proposte non provate. Senza BFQ, `IOSchedulingClass=idle` dello scrittore vale poco.
- **Restano nei processi di guida delle `stat` (solo lettura dei metadati, niente atime, niente journal) su file-interruttore in /data**:
  - limiter ogni 0,5 s con tetto 1 ms;
  - backup con tetto 10 ms;
  - sterzo ogni 0,2 s e prima di ogni corsa.

  Spostarli in RAM cambia il "cosa succede se il segnale è vecchio" dei file di sicurezza: è da decidere con te e asmile-sicurezza.
- **Stdout**: hub e brake elector stampano su journald, solo all'avvio e alla fine. Il limiter stampa in /tmp; `controllo_d030` verifica che /tmp sia in RAM ma non l'ho potuto vedere. Il log dello sterzo in /run cresce senza tetto (poche righe per corsa).
- **Librerie in C** (onnxruntime, libcamera, libav) e page fault: l'audit vede solo Python. Il controllo vero sul Pi è `controllo_d030` (fd) + mlockall riuscito (riga `mlock`).
- **Cambi di comportamento da confermare**:
  - `stato_master()` dello sterzo ora legge `/run/asmile_master_on` (vecchio > 5 s = OFF);
  - le righe dello sterzo con `chi=` ora escono con `chi_dato`;
  - i file del hub con nome già usato prendono il suffisso dallo scrittore.

  Da far vedere ad asmile-sicurezza.
- **Prova di durata** (20 min, file aperti, memoria dello scrittore con la SD lenta per minuti): non fatta.
- **Il ritardo foto → freno** (D023) qui non cambia: questo lavoro toglie i fermi da SD, non i ms del calcolo.
