# logger02, la B smette di scrivere sulla SD dopo /formatta (26/11, 16:15-16:30)

Indagine fatta solo leggendo, senza toccare logger02. Il codice letto è `~/esp/l02_ruota/fw/main`, che ho verificato
identico al ramo `logger02-rete-25nov-5-ruota` per sd_ora, rec, link, imu, web e main.
**Nessuna modifica al firmware: qui ci sono solo proposte.**

## In breve

La formattazione della B è stata **interrotta a metà** e **non è mai stata rifatta**. Al risveglio successivo la B ha
montato una SD con il filesystem lasciato a metà: le cartelle vecchie c'erano ancora, mentre la tabella dei cluster era
nuova o azzerata in parte. Scrivendo i video nuovi ha sovrascritto la cartella `rec/`. Da lì in poi `fopen` falliva
senza dare errore, `/api/files` restituiva `[]`, e poi anche il contatore `scritti` si è fermato.
Rifare `/formatta` direttamente sulla B, mentre la A restava accesa, ha completato la formattazione e la B è guarita.

## La catena, con le righe di codice

1. **Il flag "formatta" si cancella PRIMA di formattare.**
   `logger02_sd_ora.c:60-61` legge il flag e lo azzera con `nvs_commit`. Solo dopo, a `:65-67`, partono
   `monta(true)` e `esp_vfs_fat_sdcard_format`. Se la scheda si spegne o dorme durante `f_mkfs`, il riavvio dopo trova
   il flag già a 0, monta con `format_if_mount_failed=false` (`:44`) e il montaggio riesce, perché il settore di avvio
   è valido. **La formattazione non viene ripresa e nessuno se ne accorge.**

2. **La B si addormenta per WAKE basso proprio nella finestra in cui formatta.**
   - Alla B la formattazione parte a ~8-15 s dall'avvio: `logger02_main.c:118` aspetta il wifi fino a 15 s, poi viene
     `:122 logger02_sd_monta()`. `f_mkfs` su 64 GB (FAT32, cluster da 64 KB, 2 FAT da ~4 MB ciascuna, scritte a blocchi
     da 4 KB) dura alcuni secondi.
   - Il guardiano WAKE della B (`logger02_link.c:95-103`) parte dopo **20 s esatti dall'avvio** (`:98`). Se trova
     WAKE basso per 3 s (`:102`) chiama `logger02_dormi`. Questa toglie corrente alla SD (`logger02_imu.c:369`,
     `L02_PIN_SD_PWR=1`) e fa deep sleep (`:395`) **senza sapere che una formattazione è in corso**.
     `logger02_rec_stop()` non serve a niente, perché la registrazione non è ancora partita.
   - Oggi: `/b/formatta` alle ~16:15:40, la B riparte alle ~16:15:41. **Circa 20 s dopo** arriva `/formatta` sulla A,
     che va giù (`logger02_web.c:297-299`, `esp_restart` dopo 500 ms) e abbassa WAKE finché non arriva a `link_init`.
     Dal registro errori della A: avvio app alle ~16:16:01, wifi su a 8,7 s, SD alle 16:16:09.8. Quindi WAKE resta basso
     proprio quando il guardiano della B si arma (avvio B + 20 s ≈ 16:16:01), o subito prima.
   - La B riparte da zero alle 16:16:10, quando la A rialza WAKE. Il passaggio da deep sleep e i due riavvii della B
     tornano con questa sequenza.
   - Una cautela: `ultimo_riavvio=deep_sleep` **non è una prova**. Anche la A, che è ripartita con `esp_restart`, ha
     scritto `deep_sleep` nella salute (`salute_20261126_161608_00000.csv`, riga 1, avvii 438 invariato). Sul P4 il
     motivo di riavvio dopo un deep sleep sembra restare "appiccicato". Lo prova invece il punto 3.

3. **La prova più forte è `da_scaricare: 113` sulla B "appena formattata".**
   `s_da_scaricare` viene da `conta_pezzi_sd()` (`logger02_rec.c:544-573`), che all'avvio conta i `.h264` presenti in
   `rec/`. Dopo una formattazione completa sarebbero 0, poi +1 per ogni pezzo chiuso. 113 vuol dire che **la cartella
   `rec/` vecchia era ancora lì**: la radice e le cartelle non erano state azzerate. Per la stessa ragione i marcatori
   in `moto/` erano vecchi (ipotesi 3): sono un **sintomo**, non la causa.

4. **Cosa succede su un filesystem lasciato a metà.**
   Le voci delle cartelle vecchie puntano a cluster che la FAT nuova dà per **liberi**. La B apre
   `clip_..._B_00000.h264` e scrive, e i cluster "liberi" assegnati al video possono essere proprio quelli di `rec/`
   o della radice. Dopo un po' la cartella è spazzatura. Il pezzo successivo non si apre più (`fopen` fallisce) e
   `readdir` non restituisce nulla, da cui `/api/files` = `[]` (`logger02_web.c:111-130`, che salta in silenzio anche
   quando `opendir` fallisce). Al risveglio delle 16:28:45 il filesystem era ancora lo stesso, rotto: per questo la B
   non è guarita.

5. **Perché `file:""`.**
   `apri_segmento` (`logger02_rec.c:230-248`) non controlla `fopen`: a `:238` riempie `s_file` anche se `s_vid` è NULL,
   e a `:247` scrive pure "nuovo pezzo". Lo stato mostra `s_vid ? s_file : ""` (`:618`), quindi stringa vuota.
   `pezzi: 1` torna: il primo pezzo si è chiuso al giro dei 60 s (`chiudi_segmento`, `s_seg++`, `:280`) e quello dopo
   non si è mai aperto. A ogni fotogramma `!s_vid` (`:389`) rilancia `apri_segmento`, cioè un `fopen` per fotogramma
   su una cartella rotta, **senza pause e senza una riga negli errori**.

6. **Perché `scritti` si ferma mentre `fotogrammi` cresce.**
   `s_scritti++` (`:399`) sta dentro il ramo che riesce a fare `VIDIOC_QBUF` + `VIDIOC_DQBUF` sull'encoder H.264
   (`:380`), e cresce anche quando `fwrite` non scrive nulla. Si ferma solo se l'encoder smette di rispondere.
   Il buco che vedo: se `QBUF(eo)` riesce e `DQBUF(ec)` fallisce, il `DQBUF(eo)` di `:405` non viene eseguito. L'unico
   buffer di ingresso (`req.count=1`, `:469`) resta in coda per sempre e ogni `QBUF` successivo fallisce in silenzio.
   L'innesco più probabile è il task `rec` rimasto bloccato a lungo dentro `fopen`/`fwrite` su una FAT incoerente.
   Questo **non l'ho verificato** perché mancano i log della B, ma spiega 5371 scritti fermi, con fotogrammi che
   continuano a crescere, e anche gli 11 scritti della sessione 162845.

7. **`sd_libero_mb` non indica se la scheda scrive.**
   Anche sulla A, che scriveva ~8 MB al minuto, resta fisso a 59533 per tutta la sessione 161608 (`salute_*.csv`).
   Non usatelo per capire se la SD sta scrivendo.

## Le ipotesi di partenza, una per una

| # | Ipotesi | Verdetto |
|---|---|---|
| 1 | Riavvio della A → WAKE basso → la B dorme durante il formato | **Causa più probabile**, aggravata dal flag cancellato prima del formato (sd_ora:60-61) |
| 2 | Format con file aperti, o controller SDMMC condiviso con la C6 | **Improbabile**: il format gira all'avvio prima di `rec_start` e `salute_start` (main:122-124), quindi senza file aperti. La A ha fatto la stessa identica strada, wifi C6 compreso, e le è andata bene |
| 3 | `rec/` e marcatori `moto/` incoerenti | **Sintomo**: 113 = cartella vecchia sopravvissuta. Non causa il blocco |
| 4 | `apri_segmento` non controlla `fopen` | **Vero, e spiega `file:""`**. Non è la causa prima, ma rende il guasto muto e lo ripete a ogni fotogramma |
| 5 | `fwrite` mai controllato, nessun rimontaggio | **Vero** (`:393`, `:395`, `:396`, `fclose :268`). Nessuna riga negli errori, nessun allarme |

## Correzioni proposte (piccole e sicure, da fare insieme)

**A. Formattazione che si riprende da sola (logger02_sd_ora.c)**: il fix chiave, poche righe.
- Azzerare il flag NVS **solo dopo** che `esp_vfs_fat_sdcard_format` ha restituito `ESP_OK` e `mkdir(rec)` è riuscito.
  Se la scheda cade a metà, al riavvio riformatta.
- Subito dopo il format, controllare: `opendir(rec)` funziona e non ci sono `.h264`. Se fallisce, `ESP_LOGE("SD: formattazione non riuscita")` (finisce negli errori) e flag lasciato a 1.
- Esporre `bool logger02_sd_formatto(void)`, vero mentre il format è in corso.

**B. Nessuno spegne la scheda mentre formatta.**
- `logger02_dormi` e `logger02_riavvio_pulito` (logger02_imu.c:352, ~:120): se `logger02_sd_formatto()` è vero,
  aspettano che finisca (massimo 60 s) prima di togliere corrente alla SD.
- `wake_task` (logger02_link.c:98): i 20 s di tolleranza partono **da quando la SD è montata**, non dall'avvio.
  Oppure si salta il controllo finché `logger02_sd_formatto()` è vero.
- Regola d'uso, da scrivere nel runbook finché il fix non c'è: **una scheda alla volta, prima la B, poi la A solo
  quando la B registra di nuovo** (stato `file` non vuoto e `scritti` in crescita). Mai la A entro un minuto dalla B.
- Opzionale: `h_formatta` (logger02_web.c:288) rifiuta se la scheda sta registrando, con "metti in pausa prima",
  oppure fa `logger02_rec_stop()` prima di `esp_restart` (oggi la B si riavvia con i file aperti: si perde la coda
  del pezzo).

**C. Errori di scrittura visibili e gestiti (logger02_rec.c).**
- `apri_segmento`: se `fopen` fallisce, `ESP_LOGE("SD: non apro %s (errno %d)")`, `s_file[0]=0`, contatore
  `s_err_sd++` e **nuovo tentativo dopo 1 s**, non a ogni fotogramma. Dopo 5 fallimenti di fila, `s_sd_rotta=true`.
- `fwrite`: controllare che il valore restituito sia uguale alla lunghezza. Se è corto, stessa strada:
  `ESP_LOGE`, chiudere il pezzo, `s_err_sd++`.
- Rimontaggio: farlo solo come passo successivo, perché il controller è condiviso con la C6 (commento sd_ora:74).
  Al posto di un remount a caldo rischioso, con `s_sd_rotta` per più di 30 s si fa un `logger02_riavvio_pulito("SD non scrive")` **una volta sola** (contatore in RTC/NVS per evitare il ciclo di riavvii). Se non basta, si aspetta che decida Daniele.
- Encoder (`:380-405`): se `QBUF(eo)` riesce e `DQBUF(ec)` fallisce, fare comunque `DQBUF(eo)` e scrivere una riga
  negli errori. Così un singolo inciampo non ferma la registrazione per sempre.

**D. Lo stato dice la verità (`logger02_rec_stato`, :613).**
- Aggiungere `"sd_scrive": true/false`: vero se `s_vid != NULL` e `s_scritti` è cresciuto negli ultimi 5 s mentre
  `registra=true`.
- Aggiungere `"errori_sd": N`.
- In `/api/files`, se `opendir` fallisce, rispondere `{"errore":"rec/ illeggibile"}` invece di `[]`.

**E. Avvisi.**
- La A legge già lo stato della B. Se la B ha `sd_scrive=false` per più di 30 s mentre registra, la A scrive negli
  errori `"B: SD non scrive"`.
- `asmile-logger-ingest` controlla `sd_scrive` per A e B a ogni passaggio. Se è falso, avvisa Daniele con
  `scrivi_a_daniele.py` ("la B non scrive sulla SD: rifare /formatta diretto sulla B, a scheda in pausa").
- Ordine consigliato: A + C(fopen/fwrite con log) + D per primi, poi B, poi E. Un solo OTA, **solo su logger02** e solo
  quando Daniele ha finito il video di calibrazione, una scheda alla volta (prima B, poi A), come da regola OTA.

## Cosa manca per chiudere al 100%

- Il registro errori della B della sessione 161610 non c'è sul Mac. Con quello si vedrebbe se c'è un
  `deep sleep: la A ha abbassato WAKE` vicino alle 16:16:0x, e gli errori FATFS di `fopen`. Se la B tiene ancora
  `errori_*` di quella sessione, scaricarlo **dopo** il video di Daniele.
- Il motivo esatto per cui l'encoder si blocca (punto 6) resta un'ipotesi ragionata, non misurata.
