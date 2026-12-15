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
- **Pomeriggio 15/12: applicate le decisioni del capo (sezione 6).**
  - Core: guida su 1-3, scrittore e servizi non di guida sul core 0. Il deploy lo installa con `scrittura/installa_d030.sh`.
  - Interruttori: un processo separato copia in /run i 4 file-interruttore di /data. Limiter, backup e sterzo leggono solo la copia, mai più la SD.
  - Audit asmile-sicurezza: nessun BLOCK; i 3 avvisi e 2 note sono corretti.
  - Corsa rifatta sul Mac (2 senza, 2 con carico): niente è peggiorato, 0 righe perse, specchio mai vecchio anche sotto carico.
- **Cosa serve da te.** Al primo ON della v1.2.7: `sudo bash prove/prova_d030_pi.sh`, a bici ferma, ~11 min. È la stessa prova sul Pi vero, con dd sulla SD. L'on-check controlla D030 da solo a ogni ON, ora anche i core e lo specchio degli interruttori.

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

### 2.4 Core del Pi (DECISO dal capo 15/12, applicato: vedi sezione 6)
Il Pi 5 ha 4 core. Applicato: scrittore, flusher del kernel, interrupt della SD e servizi non di guida sul core 0; hub, limiter, brake elector, backup, sterzo e Asmile (processo) su 1-3. Unica eccezione: i thread delle camere/encoder h264 di Asmile restano su 0-1 (motivo e come toglierla nella sezione 6.1).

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
- **Core separati: decisi e messi nel pacchetto (sezione 6.1), non provati sul Pi.** Restano da misurare sul Pi: BFQ presente nel kernel, IRQ della SD spostabile, fotogrammi persi delle camere.
- ~~Restano nei processi di guida delle `stat` su file-interruttore in /data~~: **risolto il 15/12 pomeriggio** con lo specchio in /run (sezione 6.2). Restano solo letture all'avvio (prima del ciclo).

- **Stdout**: hub e brake elector stampano su journald, solo all'avvio e alla fine. Il limiter stampa in /tmp; `controllo_d030` verifica che /tmp sia in RAM ma non l'ho potuto vedere. Il log dello sterzo in /run cresce senza tetto (poche righe per corsa).
- **Librerie in C** (onnxruntime, libcamera, libav) e page fault: l'audit vede solo Python. Il controllo vero sul Pi è `controllo_d030` (fd) + mlockall riuscito (riga `mlock`).
- **Cambi di comportamento da confermare**:
  - `stato_master()` dello sterzo ora legge `/run/asmile_master_on` (vecchio > 5 s = OFF);
  - le righe dello sterzo con `chi=` ora escono con `chi_dato`;
  - i file del hub con nome già usato prendono il suffisso dallo scrittore.

  Visti da asmile-sicurezza il 15/12 (sezione 6.3): nessun BLOCK; `stato_master` corretto per l'orologio che torna indietro.
- **Prova di durata** (20 min, file aperti, memoria dello scrittore con la SD lenta per minuti): non fatta.
- **Il ritardo foto → freno** (D023) qui non cambia: questo lavoro toglie i fermi da SD, non i ms del calcolo.

## 6. Decisioni del capo applicate (15/12 pomeriggio)

Tutto nella cartella privata `pi/autonomous/proposte/asmile_v1_2_7/` (esclusa da git), niente sul Pi.

### 6.1 Core (decisione 1)

| processo | dove | priorità | come |
|---|---|---|---|
| brake elector | core 1-3 | SCHED_FIFO 50, mlock (invariati) | `freno_arbitro/asmile-brake-elector.service` |
| avoid collision backup | core 1-3 | SCHED_FIFO 40 + mlockall dal codice (invariati), LimitMEMLOCK | `freno_arbitro/asmile-avoid-collision-backup.service` |
| master_switch → limiter (FIFO 45), registratore, Asmile | core 1-3 | invariate; LimitMEMLOCK=infinity (mlockall di Asmile) | drop-in `master_switch.service.d/d030.conf` |
| sensor_hub | core 1-3 | Nice -5 (invariato), LimitMEMLOCK | drop-in `sensor_hub.service.d/d030.conf` |
| sterzo (figlio di Asmile) | core 1-3 | invariata | si sposta da solo appena nato (`sterzo_asmile.main`, `ASMILE_CORE_GUIDA`) |
| scrittore_sd | core 0 | SCHED_IDLE, nice 19, I/O idle | `asmile-scrittore-sd.service` |
| asmile-carico, asmile_health | core 0 | SCHED_IDLE, nice 19, I/O idle | unità / drop-in |
| asmile-on-check | core 0 | nice 19, I/O idle, **non** SCHED_IDLE | unità |
| specchio interruttori | core 0 | nice -5, **non** SCHED_IDLE | `asmile-interruttori.service` |
| flusher del kernel, IRQ della SD, BFQ | core 0 | — | `asmile-d030-core.service` → `config/d030_core_e_disco.sh` a ogni avvio |

- **Installazione.** Il deploy chiama `pi/autonomous/scrittura/installa_d030.sh installa <R>` da fermo, prima dei riavvii dei servizi di guida.
  - Installa unità, drop-in, `/etc/security/limits.d/d030-asmile-memlock.conf` e `/etc/sysctl.d/99-asmile-scritture.conf`, sia live sia nella root di sola lettura.
  - Avvia solo i tre servizi nuovi, che non sono di guida. Non tocca GPIO12, master_switch (resta enabled), servofreno e file-interruttore. Niente reboot.
  - Il rollback del deploy deve chiamare `installa_d030.sh ripristina`, da fermo, e poi riavviare i servizi di guida col codice vecchio.
  - Provato sul Mac in una radice finta (installa e ripristina, con systemctl finto). Il deploy v1.2.7 (`~/asmile_sicurezza_privata/`) non esiste ancora: va aggiunta questa chiamata.
- **Tre scelte mie, fuori dalla lettera della decisione.**
  1. **I thread delle camere/encoder h264 di Asmile restano su 0-1.** Il resto di Asmile (depth su 2-3, segmentazione su 1, ciclo, sterzo) sta su 1-3. Il motivo è il registro del carico del 14/12 18:13: Asmile usa il 222 % di un core e i servizi di guida circa il 55 %. Tutto su 3 core farebbe ~92 % di occupazione, quindi code nei cicli. Per togliere anche le camere dal core 0 basta `config/asmile_001.json` → `camere.core = [1]`, da misurare sul Pi (fotogrammi persi).
  2. **on-check non SCHED_IDLE.** Al primo ON manda la richiesta di prova al freno ogni 0,1 s. Senza CPU la richiesta invecchia e una versione sana verrebbe scartata.
  3. **specchio non SCHED_IDLE**, per il motivo della 6.2.
- **Controllo a ogni ON** (`controllo_d030`, blocca la promozione): il thread principale di hub, limiter, brake elector, backup, sterzo e Asmile non può usare il core 0; lo scrittore sta solo sul core 0 in SCHED_IDLE; lo specchio è fresco e uguale a /data.

### 6.2 Interruttori specchiati in /run (decisione 2)

- **Quali file.** Ho cercato i file letti nei cicli; ne restano quattro:
  - `asmile_comanda_ok`: limiter e backup ogni 0,5 s, sterzo ogni 0,2 s e prima di ogni corsa;
  - `limite_velocita_ombra`: limiter e backup ogni 0,5 s;
  - `limiter_ombra`: backup a ogni ciclo (50 Hz), sterzo;
  - `asmile_sterzo_ok`: sterzo.

  Il brake elector legge già solo /run (`/run/asmile_limiter_ombra` del master, `/run/asmile_master_on`). Asmile legge gli interruttori solo all'avvio, prima del ciclo. Il master li legge solo all'ON e al riavvio del limiter.
- **Come funziona.** `scrittura/interruttori.py` gira come `asmile-interruttori.service`, su core 0 con nice -5.
  - Ogni 0,2 s fa `stat` dei 4 file e scrive `/run/asmile_interruttori/stato.json` (tmpfs, sostituzione atomica) con un battito dell'orologio monotono.
  - Non scrive mai in /data.
  - Se una stat dà un errore diverso da "non esiste", il battito non avanza.
  - Se il servizio si ferma, `ExecStopPost` toglie la cartella. Se si appende, il watchdog lo riavvia entro 3 s.
- **Specchio vecchio (> 2 s) o assente: cosa vuol dire "sicuro", caso per caso.** Dopo l'audit A1, i file di ombra tengono l'ultimo valore visto, come faceva la v1.2.6 allo scadere del tetto della stat.

| file | chi | specchio vecchio o assente |
|---|---|---|
| asmile_comanda_ok | limiter, backup | come **mancante**: le richieste di freno di Asmile non si eseguono, il limite di velocità resta. Il limiter suona il buzzer "non attivo" e lo scrive nel registro, ripetuto ogni 10 s (audit A2) |
| asmile_comanda_ok | sterzo | come mancante: sterzo in ombra |
| asmile_sterzo_ok | sterzo | come mancante: la UART resta chiusa e lo sterzo non aziona |
| limite_velocita_ombra | limiter, backup | **ultimo valore visto fresco**; se non l'ha mai visto, come mancante (limite attivo) |
| limiter_ombra | backup | **ultimo valore visto fresco**; se non l'ha mai visto, come mancante (backup non passivo: offre il comando all'arbitro, che resta l'unico padrone di GPIO12) |
| limiter_ombra | sterzo | presente (ombra). Il risultato è comunque "sterzo in ombra", perché mancano anche i permessi |

- **Ritardo.** Togliere `asmile_comanda_ok` si vede nei cicli entro circa 0,2 s, più la cache di 0,5 s del limiter (prima: 0,5 s).
- **Test** (`scrittura/test_interruttori.py`, 81 OK). Usa le stesse funzioni dei processi: `hw.esiste_da_specchio` + `Controllo._file`, il backup e `sterzo.file_ok`.
  - Specchio vivo: le 16 combinazioni dei 4 file danno la stessa decisione della v1.2.6.
  - Specchio fermo: per ogni stato visto prima e ogni stato attuale di /data, i permessi sono spenti e l'ombra resta l'ultima vista.
  - Specchio mai partito: come i file mancanti.
  - Processo vero: propagazione 193-206 ms; SIGSTOP porta allo stato sicuro in 0,51 s (con la soglia di prova a 0,6 s); SIGCONT torna fresco in 0,01 s; SIGKILL porta allo stato sicuro.
  - Avviso solo ai cambi, poi ripetuto. /data mai toccato.
  - Test esistenti di nuovo OK: avoid_collision 10+3+8, test_velocita_asmile, test_controllo_sterzo, test_sterzo_asmile_v127, test_anello.

### 6.3 Audit asmile-sicurezza (15/12, sul diff D030 intero)
**Nessun BLOCK.** GPIO12 resta solo dell'arbitro, freno ≤ 50 invariato, master_switch invariato ed enabled, nessun reboot. Specchio e scrittore non possono scrivere file-interruttore né il pin. Corretti:
- **A1**: i file di ombra con lo specchio vecchio tenevano lo stato "mancante". Rischio: frenata non voluta con #001 in ombra. Ora tengono l'ultimo valore visto.
- **A2**: lo specchio vecchio spegneva il freno di Asmile senza avviso. Ora c'è il buzzer "non attivo" più il registro, ripetuto ogni 10 s.
- **A3**: finestra di 5 s con uno specchio appeso. Ora la soglia è 2 s (le raffiche SD viste arrivano a 1,2 s) e il watchdog è di 3 s.
- **N1**: `stato_master` dello sterzo con l'orologio indietro (data finta all'avvio) dava ON. Ora dà OFF.
- **N2**: lo scrittore poteva seguire un link simbolico messo nell'anello 1777. Ora usa `realpath` e rifiuta i link.

Accettati come sono:
- N3: lo script dei core va lanciato da fermo, ed è già così.
- N4: il ripristino va fatto da fermo, con il riavvio dei servizi di guida.
- N5: le camere sul core 0 con lo specchio. Lo specchio ha nice -5; il controllo vero è il buzzer.

### 6.4 Corsa D030 rifatta sul Mac (15/12, 12:35-12:50)
- **Condizioni.** Stesso albero, congelato in una copia, con le modifiche 6.1-6.2. Lo specchio gira come processo separato e il limiter legge `asmile_comanda_ok` dallo specchio, con il /data finto sul disco sotto carico.
- **Mac.** Niente compilazioni né SAM 3. Girava un rigioco a un core di un altro agente, lo stesso per tutte e 4 le corse. Swap a 4,4 GB, come al mattino.
- **Corse alternate:** senza1, carico1 (726 MB/s, fsync dello scrittore fino a 229 ms), senza2, carico2 (870 MB/s, fsync fino a 139 ms).
- **Prima corsa rifatta.** La prima senza1 è stata contaminata da uno scrittore orfano di un mio avvio fallito, che scriveva nella stessa cartella (righe su disco più di quelle entrate). L'ho scartata e rifatta pulita.

| ms (p50 / p99 / max) | senza1 | senza2 | carico1 | carico2 |
|---|---|---|---|---|
| Asmile, ciclo | 12,61 / 41,56 / 45,37 | 12,61 / 41,35 / 45,36 | 12,62 / 40,45 / 43,94 | 12,85 / 41,36 / 44,79 |
| Asmile, foto → decisione | 36,19 / 66,80 / 69,45 | 36,36 / 66,02 / 69,70 | 36,26 / 65,73 / 69,96 | 36,63 / 66,93 / 70,62 |
| sensor_hub, fra due righe | 19,89 / 29,24 / 29,91 | 19,88 / 29,54 / 29,90 | 19,94 / 29,26 / 29,86 | 19,90 / 29,11 / 29,88 |
| limiter, fra due cicli | 19,79 / 29,19 / 29,92 | 19,89 / 29,33 / 29,93 | 19,93 / 29,65 / 29,95 | 19,92 / 29,46 / 29,91 |

- **Righe perse 0** in tutte e 4 le corse; entrate = su disco per ogni file. **Operazioni su disco nei processi di guida 0.**
- **Specchio mai vecchio, anche sotto carico:** 0 passaggi a "vecchio", `comanda_ok` visto presente fino alla fine.
- **Niente è peggiorato.**
  - Con il carico gli scarti stanno fra -1,4 e +0,9 ms, in tutte e due le direzioni.
  - Il caso peggiore è foto→decisione di carico2: p50 +0,27 ms, max +0,92 ms. È molto dentro il rumore delle 4 corse senza carico del mattino (p50 16,5-17,5, max 48,5-53,9).
  - Nessun fermo come quello di carico4.
  - Con solo 2 corse senza carico, il rumore stimato da `confronto.py` è piccolissimo (0,01 ms su alcune misure). Per questo il criterio formale segna FUORI su scarti di 0,02-0,3 ms (`risultati_mac_1512pm/riassunto.txt`).
- **Rispetto al mattino.** Asmile è più veloce (p50 12,6 contro 16,5-17,5 ms). hub e limiter hanno p99/max 29-30 ms invece di 24,5-25 **anche senza carico**. Il hub non è cambiato e non legge lo specchio: è il Mac di oggi (il rigioco dell'altro agente, i timer di macOS), non D030. Va confermato sul Pi.
- Risultati: `prove/d030/risultati_mac_1512pm/` (analisi.json e corsa.json per corsa, riassunto.txt, corsa_d030.sh).

### 6.5 Cosa NON è provato
- Niente sul Pi. Non sono provati:
  - le unità e le drop-in vere sotto systemd (CPUAffinity, SCHED_IDLE, IOSchedulingClass);
  - `d030_core_e_disco.sh` (BFQ nel kernel del Pi, IRQ mmc spostabile, cpumask del writeback);
  - `limits.d` attraverso `sudo -u asmile`;
  - `installa_d030.sh` su systemd vero;
  - il buzzer "non attivo" dal limiter.
- Le camere su 0-1 con lo scrittore e l'IRQ della SD sullo stesso core 0: effetto sui fotogrammi da misurare con `prova_d030_pi.sh`.
- Lo specchio sotto una vera raffica della SD del Pi (ext4 + video). Sul Mac il disco sotto carico non l'ha mai fatto invecchiare.
- La prova di durata (20 min, ON/OFF ripetuti) con lo specchio, e il riavvio dello specchio a bici in moto: circa 0,5 s di permessi spenti con buzzer.
- Il deploy v1.2.7 che chiama `installa_d030.sh` (installa e ripristina) non è ancora scritto.
- Sul Mac non si fissano i core: la 6.1 non è misurabile qui.

