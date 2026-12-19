# Velocita' di Asmile dalle fonti del limiter (fallback) — 14/12

Lavoro solo sul Mac: Pi #001 spento, niente deploy, niente Pi, niente motore. Codice in COPIA, non installato:
`pi/autonomous/proposte/velocita_asmile_20261214/`. `speed_limiter_v3` e i file attivi NON sono toccati.

Decisione di Daniele 14/12: «sulla velocita' ok», ma «la frenata con lo stesso sistema del limiter va effettuata dalla
fallback». Correzione del 14/12: con la velocita' di riserva il freno ha il **tetto normale del limiter** («massimo impostato
come limiter del freno», ≤ 50 gradi su #001), **non** i 15 gradi.

## 1. Il problema (verificato)

- Il codice ATTIVO su #001 e' il pacchetto **v1.2.2** (`~/asmile_rilasci/asmile-v1.2.2/files/pi/autonomous/asmile/`), non
  `pi/autonomous/asmile/` del repo (che e' rimasto alla 0.1, senza freno ne' sterzo). La proposta parte dalla v1.2.2.
- Asmile prende la velocita' SOLO dall'encoder ruota: `guida.Veicolo.aggiorna` -> `corridoio.VelRuota` (conteggi su 0,2 s),
  e solo se `enc_steer_raw`, `enc_wheel_cum`, `imu_gz_dps` ci sono tutti. Anche Asmile v1 (`asmile_v1_ombra.sensore`, il
  corridoio `corridoio_due_letture`, la bici ferma) ricava la velocita' da `enc_wheel_cum`.
- Encoder ruota fermo ma fresco -> v = 0 -> spazio di frenata 0, tempo al contatto infinito, e le regole con `v > 0,3`
  (linea di stop L1, varco V1/V2) non partono.
- `__main__.py` (v1.2.2 righe 321-323, repo 246-248): `ritardo = t_hub - t_s > 0,5` scarta solo fotogrammi VECCHI rispetto al
  hub; un hub FERMO da' ritardo negativo e passa: Asmile decide con una velocita' vecchia.

## 2. Cosa cambia (proposta)

| # | richiesta | come | dove |
|---|---|---|---|
| 1 | v e fonte dall'Arbitro del limiter | `FonteVelocita` = `Encoder`, `ImuLong`, `Fusione`, `Arbitro` di `speed_limiter_v3/fonti.py` **importati, non riscritti**, con lo stesso file soglie (`config/soglie_speed_limiter_v3.json`, validato da `validazione.leggi`) e la stessa colla di `Controllo.passo` passi 1-3. Test: stessa fonte e stessa v del `Controllo` del limiter **campione per campione** (6200 campioni del giro con encoder fermo 30 s: 0 differenze). | `asmile/velocita.py` |
| 1 | il corridoio riceve quella v | `ContatoreRuota`: con fonte ENC passa i conteggi VERI (Asmile identico alla v1.2.2), con una riserva i conteggi avanzano di v·dt/m_per_count. Cosi' `corridoio.py`, `VelRuota`, `corridoio_due_letture.py` e Asmile v1 ricevono la v di riserva senza toccarli. | `velocita.py`, `guida.Veicolo.riga` |
| 1 | registro | `asmile_fonte_v` a ogni cambio di fonte (da, a, motivo dell'Arbitro); `fonte_v` e `ombra` in ogni riga `asmile_comando_freno` e nelle righe di decisione; `asmile_velocita_avvio` | `guida.py`, `__main__.py` |
| 2 | encoder fermo/implausibile in moto | `AvvisiVelocita`: `encoder_ruota_fermo` (encoder fresco a 0, non in retromarcia, con GPS > 1,5 m/s o IMU che vibra > 3x soglia, per 2 s), `encoder_ruota_muto`, `encoder_ruota_implausibile`, `velocita_ignota` (1 s). Una riga `asmile_avviso_velocita` + avviso una volta per episodio. La riserva e' quella dell'Arbitro. | `velocita.py` |
| 2 | buzzer (proposto, spento) | `velocita.avviso_buzzer`: flag `/run/asmile/avviso_velocita` + due bip acuti su GPIO 4 **solo se `ASMILE_BUZZER_PIN` e' impostato** (oggi no), stesso schema di `controllo_sterzo.avviso_buzzer`; suono diverso da sterzo (3 discendenti), master (sweep), sicurezza (3 bassi). | `velocita.py` |
| 3 | sensori fermi > 0,3 s = ombra dichiarata | `GuardiaHub`: eta' dell'ultima riga del hub rispetto all'orologio (Pi: `time.monotonic()` = orologio di `t_ms` del hub, `hub_client.now_ms`; rigioco: tempo del fotogramma) > 0,3 s -> `gui.ombra = motivo`: Asmile continua a vedere e decidere (registro) ma **non scrive al limiter ne' allo sterzo**; riga `asmile_ombra` (entra/esce, motivo, eta' hub, fonte) + avviso; esce dopo 1 s di dati freschi. Anche fonte `NESSUNA` da oltre 0,3 s = ombra. | `velocita.py`, `__main__.Visione.passo`, `guida.Guida.passo/_sterzo` |
| 4 | nessuna nuova esecuzione del freno | le richieste vanno come oggi in `/run/asmile/avoid_collision.json` (stesso `richiesta_v1`, stesso battito). In ombra Asmile e' **muto** verso il limiter, esattamente come gia' oggi quando la decisione v1.2 e' vecchia: decide il limiter. | — |

Se `FonteVelocita` non parte (file soglie illeggibile, import), Asmile torna esattamente alla v1.2.2 (solo encoder) e lo
scrive nel registro (`errore`).

### Come il limiter (o il suo backup) esegue una richiesta quando la velocita' e' di riserva

- Il limiter NON usa la v di Asmile: esegue la richiesta (`v_obiettivo`, `a_voluta`) con `FrenoDecel` sulla **sua** v e la
  **sua** fonte (`controllo.py` `_avoid` -> `self.av_fd.passo(v, dec, ...)`), calcolate dallo **stesso Arbitro** sulle sue
  letture dirette (file encoder, IMU su I2C, GPS `/tmp/gps_state.json`): non dipende dal sensor_hub. Con l'encoder fermo
  limiter e Asmile passano alla stessa riserva con la stessa logica (stesse soglie, stessa riammissione solo in movimento).
- Tetti: `tetto = min(freno.tetto_deg 50, TETTO_ASSOLUTO 50)`; poi anti-impuntata (sopra a tutto), IMU morta (0, in emergenza
  25), loop lento. **Con la fonte di riserva vale il tetto del limiter (≤ 50 su #001)**, come ha deciso Daniele il 14/12.
  ATTENZIONE: il codice attivo oggi su una fonte di riserva fa ancora `min(tetto, fallback.tetto_deg, TETTO_FALLBACK_MAX)`
  = `min(50, 35, 15)` = **15 gradi** (`controllo.py:21` e `:211`, piu' `fallback.tetto_deg: 35` in
  `config/soglie_speed_limiter_v3.json`). La modifica la fa l'altro agente nella sua copia del limiter: va tolto **anche**
  il 35 del file soglie, altrimenti il tetto sulla riserva resta 35.
- Asmile muto (ombra, o decisione vecchia) mentre comandava: il limiter **tiene** l'angolo per `battito_max_s` +
  `visione_persa_dopo_s` = 1,0 s, poi se la SUA v > 1,5 m/s frena da solo fino a passo d'uomo (0,8 m/s², "visione persa"),
  altrimenti continua l'ultima richiesta fino a `v_obiettivo`. Tutto gia' esistente.
- Backup del freno (proposta `limiter_muto_20261211/freno_fallback`): e' lo **stesso `Controllo`** del limiter in standby
  caldo, quindi stesso Arbitro, stessa fonte di riserva e stessi tetti; Asmile non cambia nulla per lui.

## 3. Prova sul giro 11/12 (registri veri, 50 Hz)

`prova_giro_1112.py`: codice = pacchetto v1.2.2 con `guida.py` e `velocita.py` della proposta; visione = `bordo_g1112_*.npz`
(classi + distanza stereo dei 3868 fotogrammi in cui a bordo Asmile v1 ha deciso). Tre Asmile sugli stessi fotogrammi:
**vero** (v1.2.2, sensori veri), **oggi** (v1.2.2, encoder fermo), **prop** (proposta, encoder fermo). Guasto = 7 finestre
da 30 s in moto con encoder ruota fermo ma fresco (`enc_t_ms` avanza, `enc_wheel_cum` fermo), 90 s puliti fra una e l'altra.
Risultati completi: `risultati_giro_1112.json`, fotogramma per fotogramma: `righe_frenate_giro_1112.json`.

### 3.1 Velocita' (errore rispetto alla v dell'encoder vero, bici sopra 0,5 m/s, 8981 campioni)

| encoder ruota fermo 30 s | media | p50 | p95 | max |
|---|---|---|---|---|
| oggi (v1.2.2) | 2,46 m/s | 2,63 | 3,84 | 4,29 |
| proposta, tutta la finestra | 0,57 m/s | 0,27 | 1,99 | 2,87 |
| **proposta, da quando e' sulla riserva** (7277 campioni) | **0,33 m/s (1,2 km/h)** | 0,20 | 1,25 | 2,81 |
| encoder ruota MUTO 30 s (enc_t fermo), proposta | 0,33 m/s | 0,22 | 1,14 | 2,07 |

Tempi: con l'encoder **fermo** l'Arbitro passa alla riserva GPS_IMU dopo 2,2 s (mediana; 1,6-3,1 s in 5 finestre su 7,
9,4 s e 21 s nelle altre due); con l'encoder **muto** dopo 0,27 s. Primo avviso: mediana 2,2 s (max 9,4 s).
Il ritardo lungo e' il limite del controllo di plausibilita' del limiter: deve vedere `|v_enc - v_GPS| > 1,2 m/s` per 1,5 s
di fila; a bici lenta (~1,5 m/s, 5 km/h) e col GPS rumoroso non succede subito (nella finestra da 21 s l'errore e' rimasto
quello di oggi, 1,5 m/s, fino alla riserva). Va bene cosi' perche' e' la STESSA logica del limiter (Daniele: stessa scelta);
se si vuole piu' svelto si cambia nel limiter (`plausibilita.tol_v_gps_ms`, `tempo_s`) e Asmile segue da solo.

Senza GPS (stesso guasto, colonne GPS tolte): nessuna riserva vera (IMU_SOLO 1,5 s poi NESSUNA), errore come oggi.
E' il limite del limiter stesso (fail-open, avviso `velocita_ignota`); con la proposta Asmile va in **ombra dichiarata**
dopo 0,3 s di NESSUNA invece di frenare con v = 0 senza saperlo.

Senza guasti la v di Asmile e' identica alla v1.2.2 con fonte ENC (test). Unica differenza voluta: nei 0,1 s dopo un salto
irreale dell'encoder (l'Arbitro esce da ENC per 0,1 s: succede anche nel limiter vero, registro 11/12 a 2635,1 e 2665,9 s) la
v1.2.2 prendeva il salto come velocita', la proposta usa la riserva.

Avvisi sul giro senza guasto: 1 solo fuori dalle finestre, un vero giudizio dell'Arbitro (2277,2 s: encoder 2,7 m/s contro GPS
0,8 m/s, encoder giudicato non plausibile; il limiter vero era gia' morto a quell'ora, il 1853,3 s lo stesso Arbitro a bordo
aveva dato "encoder in disaccordo con GPS"). Tolti in corsa due falsi allarmi: `encoder_ruota_fermo` in RETROMARCIA (bici
spinta indietro a 2050 e 2320 s: conteggi che calano, `enc.v` = 0 -> ora `not enc.indietro`) e `velocita_ignota` su un buco di
0,1 s senza fonte a 1175,7 s (ora serve 1 s; e l'ombra per NESSUNA scatta solo dopo 0,3 s).

### 3.2 Frenate di Asmile (richieste al limiter, `guida.richiesta_v1`, sui fotogrammi di decisione)

Le frenate di Asmile restano **richieste** al limiter come oggi (stessa `richiesta_v1`, stesso file): cambia solo la v con cui
Asmile decide. Nelle finestre di guasto (873 fotogrammi di decisione, 114 richieste di frenata/emergenza dell'Asmile "vero"):

| | richieste del vero riprese (stesso livello) | richieste in piu' |
|---|---|---|
| oggi (v1.2.2, v = 0) | 24 / 114 (21 %) | 4 |
| **proposta** | **79 / 114 (69 %)** | 15 |
| proposta, dopo il passaggio alla riserva (701 fotogrammi) | **79 / 104 (76 %)** — oggi 24 / 104 | 15 — oggi 4 |
| prima che l'Arbitro veda il guasto (172 fotogrammi) | 0 / 10 — oggi 0 / 10 | 0 |

- Le 10 richieste perse da entrambi sono nei secondi prima del passaggio alla riserva (Arbitro ancora su ENC con v ≈ 0): fra
  queste le **2 emergenze** del giro (regola E1 a 2190,0 e 2190,3 s), nella finestra lenta (~1,5 m/s) dove la riserva arriva
  solo dopo 21 s. E' il limite di 3.1, non della proposta.
- Riferimento del rumore del rigioco: fuori dalle finestre, dove oggi e vero hanno lo stesso codice, "oggi" riprende 460/474
  richieste con 42 in piu' (la storia delle tracce e degli stati diverge dopo un guasto); la proposta 452/474 con 11 in piu'.
  Le 15 richieste in piu' della proposta nel guasto sono dello stesso ordine.
- Esempio (1589,4-1589,9 s, regola B3, frena_dolce): vero v 1,58-1,64 m/s -> frenata; oggi v 0,00 -> solo "allerta", nessuna
  richiesta; proposta v 1,46-1,61 (GPS_IMU) -> frenata richiesta.
- Al limiter queste richieste arrivano come sempre; lui le esegue con la sua v di riserva e il **tetto del limiter (≤ 50)**.

### 3.3 sensor_hub fermo 1 s (20 punti in moto, fotogrammi a 15 Hz)

Ombra dichiarata in **0,345 s** dall'ultima riga del hub (p95 0,352, max 0,353), sempre (20/20); cioe' appena l'eta' supera
0,3 s, al primo fotogramma (≤ 67 ms dopo). Ritorno a comandare 1,1-1,2 s dopo che il hub riparte. In ombra: nessun messaggio al
limiter ne' allo sterzo, la guida continua a decidere e scrivere nel registro (test 7 e 8). Per stare *dentro* 0,3 s dal fermo
del hub (non da quando e' "fermo da 0,3 s") basta `HUB_MAX_S = 0,23`: da decidere.

## 4. Test unitari

`~/.asmile_vlm_venv/bin/python -m unittest -v test_velocita_asmile` (dalla cartella della proposta): 11 test, tutti OK.
Campioni dal hub (encoder/GPS solo se nuovi, fix booleano o qualita'), contatore ruota, guardia hub (entrata e riammissione),
encoder fermo sulla bici simulata del limiter (riserva GPS_IMU < 2,5 s, errore < 0,6 m/s, avviso una volta, riammissione),
stessa scelta del limiter campione per campione sul giro vero, identita' con la v1.2.2 senza guasti, errore della riserva sul
giro vero, Guida in ombra muta per freno e sterzo, Visione.passo (ombra entro 0,3 s + 1 fotogramma, NESSUNA solo dopo 0,3 s).

## 5. Da decidere (Daniele)

1. **Ombra = muto** verso il limiter (scelto: il limiter tiene 1 s, poi "visione persa" se > 1,5 m/s; e' la strada che esiste
   gia'). L'alternativa, mandare `comanda=false`, RILASCEREBBE subito una frenata in corso: scartata.
2. Fonte `NESSUNA` da oltre 0,3 s = ombra anche lei (proposto).
3. `HUB_MAX_S` 0,30 (misurato dall'ultima riga) o 0,23 (per stare dentro 0,3 s dal fermo).
4. Buzzer: agganciare `velocita.avviso_buzzer` impostando `ASMILE_BUZZER_PIN=4` nel servizio (oggi spento).
5. Il ritardo di riconoscimento dell'encoder fermo (mediana 2,2 s, a bici lenta fino a 21 s) dipende dalle soglie di
   plausibilita' del LIMITER: se si cambiano li', cambiano per entrambi.

## 6. Per l'installazione (dopo la firma, NON fatta)

- `asmile/velocita.py` -> `pi/autonomous/asmile/velocita.py`; `asmile/guida.py` e `asmile/__main__.py` sostituiscono quelli
  della v1.2.2 (diff: `guida.diff`, `__main__.diff`). Usa `speed_limiter_v3/fonti.py` e `validazione.py` GIA' sul Pi (sola
  lettura, nessuna copia): e' identico a quello del pacchetto v1.2.2 (verificato).
- Si incrocia con la proposta `controllo_sterzo_20261214` (stesso `Veicolo.aggiorna` in `guida.py`): vanno fuse a mano; qui
  `aggiorna` resta com'era e il lavoro nuovo e' in `Veicolo.riga`.
- Prima del "vai": rigioca muro + giro con la catena di bordo (regola RIGIOCA prima del vai).

## File

- `pi/autonomous/proposte/velocita_asmile_20261214/asmile/velocita.py` — FonteVelocita, CampioneDaHub, ContatoreRuota, AvvisiVelocita, GuardiaHub, avviso_buzzer
- `pi/autonomous/proposte/velocita_asmile_20261214/asmile/guida.py`, `asmile/__main__.py` — copie della v1.2.2 con l'aggancio
- `pi/autonomous/proposte/velocita_asmile_20261214/guida.diff`, `__main__.diff` — differenze rispetto alla v1.2.2 attiva
- `pi/autonomous/proposte/velocita_asmile_20261214/test_velocita_asmile.py` — 11 test
- `pi/autonomous/proposte/velocita_asmile_20261214/prova_giro_1112.py`, `risultati_giro_1112.json`, `righe_frenate_giro_1112.json` — prova sul giro 11/12
