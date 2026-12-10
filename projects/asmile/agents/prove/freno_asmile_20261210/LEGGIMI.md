# FRENO DI ASMILE su #001 — 10/12/2026 sera

Preparato sul Mac, controllato sul Pi in sola lettura. **Non installato, non firmato.** Si installa con Daniele.

## Cosa era successo (verificato SUL PI)

- Asmile v1.2.1 (`/data/seg/venv/bin/python -m asmile`, cwd `wip/pi/autonomous`) scriveva bene le richieste in
  `/run/asmile/avoid_collision.json` (`comanda=true`, ~7,5 al secondo, buco massimo misurato 0,24 s).
- Il master lancia `python3 -m speed_limiter_v3.hw` **da `wip/pi/autonomous`**. Lì c'era ancora il limiter del 25/11:
  `controllo.py` senza `_avoid` (md5 613629f…), `hw.py` che non legge il file di Asmile, soglie senza sezione `avoid_collision`,
  e **`avoid_collision/attuazione.py` assente**. Le richieste di Asmile non le leggeva nessuno: il freno non poteva partire.
- Il pacchetto firmato v1.2.1 aveva i file giusti, ma stanno in `/data/asmile/attiva/files`: il master **non** li usa.
  (Lezione: un rilascio deve anche finire nel percorso che il master lancia, oppure il master deve lanciare da `attiva`.)

## Scelta: un solo processo, non due

Basta portare sul Pi il limiter del Mac (che è quello del pacchetto v1.2.1) con l'aggancio di Asmile già dentro, più poche
righe nuove. **Non** separo in due servizi: due processi sul servo vorrebbero dire due padroni di GPIO12, e il lock li farebbe
litigare. Così resta **un solo padrone** (il processo "freno di Asmile", lanciato dal master come prima) con due cervelli dentro:

1. **Asmile (PRIMARIO)**: richiesta `emergenza`/`frenata` con `comanda=true`, fresca (battito 0,5 s). La esegue
   `avoid_collision/attuazione.py` (FrenoDecel): veloce fino a 25° (50°/s), poi chiude a 16,7°/s finché la decelerazione
   misurata dall'encoder ruota arriva a quella chiesta, apre se è troppa, smette quando la ruota è a `v_obiettivo` (+0,1 km/h).
2. **Limite di velocità (SECONDARIO)**: lo stesso regolatore della VALIDA 25/11, soglie traslate a 20 km/h.

**Asmile lento o muto a metà frenata** (correzione asmile-sicurezza 10/12): prima, dopo 0,5 s senza richieste il freno
RILASCIAVA e la "visione persa" entrava solo a 1,0 s. Ora:
- da 0,5 a 1,0 s di silenzio (battito + `visione_persa_dopo_s`) l'angolo resta **TENUTO** (`av_req=muto_tieni`): né rilascio
  né salita;
- dopo 1,0 s: sopra 1,5 m/s (5,4 km/h) **visione persa** (porta a passo d'uomo a 0,8 m/s²); sotto, se stava già frenando,
  **continua l'ultima richiesta** di Asmile fino a `v_obiettivo` (`av_req=muto_continua_emergenza`, regola ferrea);
- se Asmile torna e dice "libero", oppure si toglie `/data/asmile_comanda_ok`, si rilascia.

Il servo va al **più forte dei due** (Asmile vince se chiede di più). **Sopra a tutti e due**: anti-impuntata, tetto 50° (anche
nel codice), PWM 50 Hz, impulso e pin libero, rampa VALIDA 25/11, cane da guardia (loop fermo 0,5 s = freno a 0 ed esce).

## Gli interruttori (un significato per file)

| File | C'è | Non c'è |
|---|---|---|
| `/data/asmile_comanda_ok` | **freno di Asmile attivo** (lo legge Asmile all'avvio E il freno ogni 0,5 s; anche la riserva del master) | Asmile solo registrato: il servo non si muove per Asmile |
| `/data/limite_velocita_ombra` (NUOVO) | il limite dei 20 calcola e registra ma **non frena** | limite a 20 attivo (oggi: non c'è) |
| `/data/limiter_ombra` | **tutto** il freno in ombra all'ON (né Asmile né limite muovono il servo; Asmile manda `comanda=false`) | normale (oggi: non c'è, è `limiter_ombra.tolto_20261210`) |

`/data/limiter_ombra` ha ancora senso come "spegni tutto il freno" (lo legge anche Asmile v1.2.1 firmato, cambiarne il nome
vorrebbe dire un rilascio nuovo di Asmile). Il limite di velocità ha il suo file, così si può spegnere da solo.
Togliere `/data/asmile_comanda_ok` mentre si va ferma le frenate di Asmile entro 0,5 s (rilascio a rampa), anche la tenuta a
Asmile muto e anche la riserva del master (che ora rilegge il file a ogni passo, non solo all'inizio).

## Soglie: prima / dopo (traslate di +9,5 km/h)

Sul Pi non giravano 15 km/h ma la VALIDA 25/11 (prova dolce 8-10 km/h). Ho traslato quelle, che Daniele ha provato, così
le bande restano uguali.

| Soglia | Prima (Pi oggi) | Dopo |
|---|---|---|
| `velocita.v_max_kmh` (limite) | 10,5 | **20,0** |
| `velocita.zona_inizio_kmh` | 9,0 | **18,5** |
| `regolatore.v_obiettivo_kmh` (dove lavora) | 9,5 | **19,0** |
| `decel_obiettivo_ms2.forte_se_sopra_kmh` | 10,0 | **19,5** |
| ingaggio = zona − 2,0 (si prepara: veloce a 25°) | 7,0 | **16,5** (relativo, invariato) |
| disimpegno = zona − 3,0 (torna a 0) | 6,0 | **15,5** (relativo, invariato) |
| `incrementale.banda_kmh` | 0,5 | 0,5 |
| `decel_obiettivo_ms2.mai_oltre` | 2,5 | 2,2 (decisione Daniele 30/11, era già nel v1.2.1 firmato) |
| sezione `avoid_collision` | assente | presente (battito 0,5 s, prepara 25° a 50°/s, chiude/apre 16,7°/s, fine a 0,1 km/h) |

Nessuna altra soglia di velocità nel codice (controllato `freno.py`, `controllo.py`, `fonti.py`): sono tutte nel file.
I limiti di validazione accettano 20 (v_max ≤ 20, zona ≤ 19, obiettivo ≤ 19).

## File da installare (live + `/media/root-ro`, con `.bak_freno_asmile_20261210`)

`deploy/deploy_freno_asmile_001_20261210.sh` (DRY=1 provato sul Pi: tutte le basi corrispondono):

- `pi/autonomous/speed_limiter_v3/controllo.py` — aggancio Asmile + interruttori + `vince` + nota per il log uscite
- `pi/autonomous/speed_limiter_v3/hw.py` — legge `/run/asmile/avoid_collision.json`, colonne nuove nel registro, log uscite
- `pi/autonomous/speed_limiter_v3/fonti.py`, `validazione.py` — campo `avoid` e limiti della sezione (come v1.2.1)
- `pi/autonomous/speed_limiter_v3/servizio.py` — solo il testo dell'avviso "LIMITER CADUTO"
- `pi/autonomous/avoid_collision/attuazione.py`, `riserva.py` — NUOVI in wip
- `config/soglie_speed_limiter_v3.json`
- con `MASTER=1` anche `pi/power/master_switch.py` (riserva livello 3 + registro persistente; entra solo con
  `systemctl restart master_switch`, interruttore OFF). **Non serve** per far frenare Asmile.
- la prova va in `/data/prove_freno/prova_prima_accensione.py`

Non tocca: `freno.py` (VALIDA 25/11), `lock_gpio12.py`, Asmile, unit systemd, file in `/data`. Nessun riavvio.
Diff completo Pi-attuale → nuovo: `diff_pi_attuale_vs_nuovo.patch` (qui accanto).

```
DRY=1 HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh   # controlli
HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh         # installa
# interruttore OFF -> ON: /tmp/speed_limiter_v3.log deve dire
#   [LIMITER] freno di Asmile ATTIVO, limite di velocita' 20.0 km/h ATTIVO
ROLLBACK=1 HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh  # torna al 25/11 (senza freno di Asmile)
```

## Registro (tutto sullo stesso orologio)

- `/data/logging/limiter_v3/attivo_*.csv`, 50 righe/s: colonne vecchie + in coda `fase, lim_target, lim_ombra, vince,
  av_comanda_ok, av_seq, av_t_ms, av_t_mono, av_v_obiettivo, av_a_voluta, av_regola`. `t` = CLOCK_MONOTONIC s,
  `t_ms_reg` = CLOCK_BOOTTIME ms; `av_seq`/`av_t_ms` = gli stessi del registro di Asmile (`asmile_comando_freno`).
  `vince` = `asmile` | `limite` | `anti_impuntata` | `flag_emergenza` | `nessuno`; i tetti stanno in `motivi`.
- `/data/logging/avoid_collision/speed_limiter_*.jsonl`: una riga a ogni cambio (richiesta, applicata sì/no, fase,
  interruttore, seq e t_ms di Asmile, v, decel, angolo, target).
- `/dev/shm/asmile_actuators.log` → sensor_hub: **prima le frenate del limiter non c'erano** (scriveva solo il master).
  Ora ogni impulso/rilascio è una riga `brake,pwm|free,<gradi>,freno_asmile: vince=... av=... fase=... lim=... v=...`,
  quindi compare in `actuators_<sessione>.csv` e nelle colonne `brake_out_*` del CSV unico.

## TEST DI PRIMA ACCENSIONE (ruota sollevata, Daniele alla bici)

Asmile (e avoid in ombra) scrivono lo stesso file 7 volte al secondo: per la prova vanno fermati, se no le richieste finte
si mescolano. La prova se ne accorge da sola e si ferma.

1. Prepara: `sudo mv /data/asmile_bordo /data/asmile_bordo.prova_freno && sudo systemctl stop ombra_giro`
2. Interruttore **OFF → ON** (limiter nuovo, camere come registratore normale). Controlla `/tmp/speed_limiter_v3.log`.
3. Ruota sollevata, mani lontane dal disco. `python3 /data/prove_freno/prova_prima_accensione.py --fase ombra`
   → atteso: servo FERMO, la richiesta compare nel registro ma non applicata.
4. Fai girare la ruota **piano (sotto 5 km/h)** e tienila girando: `python3 /data/prove_freno/prova_prima_accensione.py --fase emergenza`
   → atteso: 25° in ~0,5 s, poi sale a ≤16,7°/s; se la ruota si ferma il freno rilascia (è arrivato: v = 0);
   se Daniele continua a spingere, sale fino a **50 e non oltre**; finita la richiesta torna a 0.
   La prova legge registro del limiter, log uscite e CSV del sensor_hub e scrive OK/NO per ogni punto.
   Alla fine, **anche con Ctrl-C o un errore a metà**, scrive sempre una richiesta "libero" con `comanda=false`: il freno
   rilascia e non scatta la "visione persa".
5. (facoltativo) `--fase dolce`, e `--fase emergenza --prova-interruttore` (toglie `/data/asmile_comanda_ok` per 3 s e lo
   rimette sempre: deve rilasciare entro ~0,5 s).
6. Rimetti: `sudo mv /data/asmile_bordo.prova_freno /data/asmile_bordo && sudo systemctl start ombra_giro`, interruttore OFF → ON.

**Perché sotto i 5 km/h**: a bici ferma sul cavalletto l'IMU non vibra; con l'encoder sopra 1,5 m/s e IMU ferma per 1,5 s il
limiter decide "l'encoder mente" e passa a FERMO_IMU (velocità 0): niente frenata. È una protezione voluta (25/11), non un guasto.
Per lo stesso motivo **il test del limite a 20 km/h a ruota sollevata non si può fare**: si fa su strada (salita/discesa
breve, Daniele pronto sulle leve), poi `python3 /data/prove_freno/prova_prima_accensione.py --analizza-limite` riassume
velocità massima, secondi sopra 20, a che velocità il limite ha preso il comando e con che angolo.
In simulazione (Mac) il limite in discesa tiene sotto 20-21 km/h.

## Prove sul Mac

- `pi/autonomous/avoid_collision/test_freno_asmile.py` (NUOVO, 10 casi): emergenza di Asmile fino a <0,1 km/h e `vince=asmile`;
  senza interruttore non frena; togliere l'interruttore a metà rilascia; ridondanza non scatta senza interruttore;
  limite non frena a 15; tiene in discesa; limite in ombra non frena ma registra; con limite in ombra Asmile frena lo stesso;
  Asmile + limite insieme vince il più forte; Asmile muto 0,6 s a metà frenata (angolo tenuto); muto 1,2 s (tenuto, poi
  visione persa, mai rilasciato); muto sotto passo d'uomo (continua l'ultima richiesta fino a fermo); muto + interruttore tolto
  (rilascia). 14 casi verdi. Più `test_riserva`: interruttore all'inizio e riletto durante la riserva (tolto a metà = rilascio).
- Suite intera limiter+avoid: prima 34 falliti (vecchi test del 23-24/11 scritti per 12-15 km/h e per il regolatore a fascia),
  dopo 36: i 3 nuovi falliti sono test con velocità scritte dentro (discesa "≤17 km/h" a v0 12/15; "zona 16 deve essere
  rifiutata" quando v_max era 10,5), conseguenza diretta dei 20 km/h, non un guasto. Uno vecchio ora passa.
- `hw.main()` provato per intero con hardware finto: registro con colonne nuove, log uscite, registri jsonl.

## Rischi da dire a Daniele

1. **Asmile muto mentre comandava** (processo morto, camera ferma) con la bici sopra 5,4 km/h: dopo ~1 s il freno porta la bici
   a passo d'uomo (0,8 m/s²), anche se Asmile non stava frenando. Era già nel v1.2.1 firmato ("ridondanza 1, PROPOSTA"), ora
   diventa vero. Se stava frenando: angolo tenuto da 0,5 a 1,0 s, poi visione persa o continua la sua frenata (vedi sopra).
2. **DA DECIDERE CON DANIELE (li porta asmile-sicurezza, NON cambiati) — IMU morta o congelata**: il freno toglie il tetto a 0
   (senza IMU l'anti-impuntata è cieca). Unica eccezione: l'**EMERGENZA** di Asmile (e il flag di emergenza) può arrivare a
   **25°**, che morde appena (il morso è a 21-24°). Una **FRENATA normale** di Asmile con IMU morta **NON frena per niente**.
   Nel registro: `motivi` contiene `imu_morta`, `tetto` 0 o 25.
3. **DA DECIDERE CON DANIELE (NON cambiato) — encoder ruota perso o non plausibile** (fonte GPS/BLE/IMU): il tetto scende a
   15°, sotto il morso: **Asmile non frena in pratica** (né frenata né emergenza). Così nel limiter dal 23/11 ("una fonte di
   riserva che mente non deve poter fermare la bici"). Nel registro: `fonte` diversa da `ENC`, `tetto` 15.
4. **Bici ferma**: il freno di Asmile non tiene la bici ferma (comandano solo velocità e decel): arrivato a 0 rilascia.
5. Il limite a 20 si prepara a 25° già da **16,5 km/h** (come prima da 7): 25° non morde, ma si sente il servo muoversi.
6. Se Asmile rallenta molto sotto carico (>0,5 s fra due richieste) la richiesta scade e il freno rilascia fino alla successiva.
7. La vera prova del limite e della frenata in movimento resta su strada, con Daniele pronto sulle leve.
