# logger02: cosa può lasciarlo morto o scarico, e cosa lo copre

Aperto il 02/12/2026 dopo il caso delle 18:12. Ogni voce dice: cosa succede, cosa lo copre oggi, cosa manca.

## Il caso del 02/12
- La A va a dormire pulita alle 18:12:42 (riga «deep sleep: bici ferma da 2 minuti» nel registro).
- Alle 18:42 Daniele la scuote forte e non parte. Non era in carica, e l'IMU di solito la sveglia con uno sfioro.
- Solo il bottone di reset la riprende: `ultimo_riavvio: accensione`, nessuna riga «SONNO INTERROTTO».
- Causa esatta non nota: nessun registro copre il sonno e i risvegli a tempo. Il chip era bloccato, oppure era in sonno e non si svegliava più.
- Nessuno lo riprendeva: il task WDT avvisa soltanto (`CONFIG_ESP_TASK_WDT_PANIC` spento) e il RWDT del bootloader viene spento all'avvio.
- **Fix hw3-def-20261202-cane** (`main/logger02_cane.c`): cane da guardia hardware RWDT, nel dominio LP, che conta anche nel deep sleep.

| Fase | Tempo | Cosa succede se si pianta |
|---|---|---|
| avvio fino a "pronto" (dentro c'è il risveglio a tempo) | 90 s | riavvio |
| sveglia, un task a priorità 1 lo nutre ogni 5 s | 60 s | riavvio se il sistema è piantato |
| logger02_dormi fino al deep sleep | 120 s | riavvio |
| deep sleep A (i risvegli a tempo da 120 s lo riarmano) | 300 s | riavvio entro 5 minuti se non si sveglia più |
| deep sleep B | spento | la sveglia la A col filo WAKE |
| modo carica (nutrito a ogni giro) | 60 s | riavvio |

- Stadio 0: reset di sistema, la RTC resta. Stadio 1, dopo 10 s: reset completo.
- Al riavvio scrive nel registro una riga `cane:` (`RIAVVIO DAL CANE DA GUARDIA` in rosso se è stato lui) con dove era e quanti risvegli a tempo ha fatto nel sonno. La prossima volta sapremo se dormiva e da quanto.
- Prova sulla scheda: `POST /cane_prova?modo=blocco` e `POST /cane_prova?modo=sonno`. Tutte e due devono ripartire da sole in circa 30 s.
- Consumo: zero in più. Gira sull'orologio lento, già acceso nel sonno per i risvegli a tempo.

## Altre cose che possono succedere (da guardare)
1. **IMU morta o bloccata sull'I2C.** Il chip è sano, i risvegli a tempo vanno, ma il movimento non lo sveglia più. Stesso sintomo di stasera, e il cane non aiuta perché nessuno è piantato.
   - Proposta: al risveglio a tempo, se il pin INT è alto (moto latched che ext1 ha perso), avvio normale. Una volta ogni N risvegli, avvio normale breve per ricontrollare l'IMU (costa batteria: da pesare).
2. **Pin INT alto entrando nel sonno.** Ext1 lo risveglia subito e si crea un giro sveglia-dormi che scarica la batteria.
   - Coperto in parte: arma_imu legge INT_STATUS e resta acceso se si muove.
   - Manca un tetto sui riavvii di fila.
3. **Crash a ogni avvio** (SD rotta, camera che non risponde, memoria). La scheda si riavvia per sempre e scarica la batteria.
   - Proposta: contatore in RTC dei riavvii non puliti di fila. Dopo 5, deep sleep con solo l'IMU e una riga nel registro.
4. **Brownout a batteria bassa.** `protezione_3v` è "spenta (fermata da Daniele)". Sotto i 3,3 V la LiPo si scarica troppo e il brownout può fare un giro di riavvii.
   - Oggi brownout = 0.
   - Da decidere con Daniele se riaccendere la protezione con soglia 3,4 V a riposo.
5. **B bloccata nel sonno.** La A registra da sola e la B non c'è.
   - Il cane B è spento nel sonno, apposta per non svegliarla ogni 5 minuti.
   - Proposta: la A segnala nel registro se la B non risponde entro 30 s dalla sveglia (forse già visibile in `sync.uart.rx_righe`).
6. **Cane che scatta per sbaglio da sveglia.** Il task a priorità 1 resta senza CPU per 60 s (scritture SD lunghe, OTA).
   - Mai visti avvisi task_wdt nei 45 registri di oggi, quindi improbabile.
   - Da guardare: righe `RIAVVIO DAL CANE` senza un blocco vero.
7. **OTA cattiva.** La guardia OTA di 4 minuti fa rollback; un riavvio del cane durante la verifica riporta alla versione prima (voluto).
8. **Reset da bottone: la RTC sopravvive?** Non lo sappiamo. Stasera non c'era la riga del passo del sonno, quindi forse no. Con la riga `cane:` lo vediamo al prossimo reset.
9. **Nessun avviso a Daniele.** Oggi crash e riavvii stanno solo nel registro errori scaricato sul Mac.
   - Proposta: pull_from_loggers.py cerca `RIAVVIO DAL CANE`, `SONNO INTERROTTO` e `crash` nei file nuovi e avvisa con avvisa.py.

## Registro
- 02/12 18:57-19:02: hw3-def-20261202-cane su A e B (sha bin 4a2f7b40…).
- 02/12 19:03 prova «blocco» da sveglia: **ok**. La A è ripartita da sola in circa 35 s, `RIAVVIO DAL CANE DA GUARDIA (riavvio 7): era in "sveglio"`.
- 02/12 19:04 prova «sonno» senza sveglie: **fallita**. Dopo 3 minuti non era ripartita, ed è rimasta morta (LED rosso) fino al reset di Daniele.
  - Motivo: il PMU del P4 mette in pausa i WDT nel sonno (`dig_pause_wdt = 1`, pmu_param.c).
  - Errore mio: la prova non aveva sveglie di scorta e non teneva il LED a massa.
- 03/12 07:48: reset da bottone. La riga `cane:` dice «prima era in "?"», quindi **il reset da bottone cancella la RTC**. Per questo il 02/12 non c'era la riga del passo del sonno.
- 03/12 07:52-07:54, cane su A: dorme, fa 1 risveglio a tempo, al tocco si sveglia dall'IMU (causa 3, pin). Ok.
- 03/12: B mai sveglia fra le 18:13 e le 18:42 del 02/12 (la sua sessione dopo è delle 18:42, dopo il reset). Quindi la A non era arrivata nemmeno a logger02_link_init. Restano due ipotesi:
  - (a) dormiva e il tocco non l'ha svegliata;
  - (b) svegliata dal tocco, piantata all'avvio prima del LED (carica_risveglio, salute, camera).
- 03/12 Daniele: «semplice semplice», «devi sapere il motivo». **hw3-def-20261203-traccia** (sha bin 7014b0ef…):
  - Tolto il risveglio a tempo ogni 120 s nel sonno: dorme e si sveglia solo con l'IMU, come prima del 02/12.
  - Watchdog solo da sveglio; nel sonno spento.
  - **Traccia in flash** (namespace NVS `traccia`, chiave `fase`): dorme / svegliata / camera ok / rete ok / pronta. Al primo avvio dopo, riga `TRACCIA:` nel registro errori. Se ricapita e serve il bottone, la riga dice se dormiva (= il tocco non l'ha svegliata) o dove si è piantata.
  - La prova cane «sonno» è tolta; resta solo «blocco».
- 03/12 08:24, LED rosso lampeggiante senza cavo: la carica «vista da sveglio» era falsa.
  - Registrando, la media di 10 s balla fino a 0,06 V (3,719 → 3,782) e la soglia era 0,04 V.
  - Fix **traccia2**: il salto relativo vale solo da ferma; registrando vale solo la soglia assoluta 4,24 V.
  - Test con le medie vere: la regola vecchia ci cade, la nuova no.
- 03/12 08:42: la B ha perso il wifi (risponde sul filo UART, non in rete), quindi niente OTA della B. Rischio nuovo, **voce 10**: la B non ha una rete di sicurezza per il wifi (ce l'ha solo la A). Oggi la riprende il prossimo sonno e risveglio.
- 03/12 09:15: **la A non andava a dormire**, sveglia da 48 min e ferma da 15.
  - I pezzi in moto della B (irraggiungibile) la tenevano sveglia: il Mac ogni 2 min scaricava i file piccoli della A e questo contava come «il Mac sta scaricando», fino al tetto di 3 h.
  - Fix **traccia3**: resta sveglia per lo scarico solo se i pezzi in moto CALANO. Dopo 10 min senza calo dorme, e i pezzi restano sulla SD.
  - Test: con la regola vecchia non dorme in 3 h, con la nuova dorme a 725 s dal fermo.
- 03/12 10:36: **A e B su hw3-def-20261203-traccia4.** Giro verificato: si addormenta da sola (09:45:33), si sveglia dall'IMU al tocco (10:26:18, causa 3 pin), traccia «dorme», 0 risvegli a tempo.
- 03/12 SD piena (verificato dal firmware):
  - ~500 MB/h per scheda e 59,5 GB liberi, quindi ~118 h di registrazione.
  - Piena: niente pezzi nuovi, un solo riavvio pulito, poi tutto il resto funziona e la registrazione riprende quando il Mac scarica. Nessuna cancellazione automatica e nessun avviso.
  - Senza Mac: dorme dopo 3 min (wifi giù) o 5 min (niente scarico) e i file restano.
  - **Daniele: va bene così.**

## 17-18/12 notte: risvegli ogni ~30 min in officina, bici ferma e in carica (Daniele 18/12: «non deve capitare»)
Visto dai file scaricati (salute_*, errori_*), 10 avvii dalle 19:08 alle 00:00, ogni 24-44 min:
- causa del risveglio: **timer** (`imu: risveglio: causa 4 (timer) ... IMU INT_STATUS 0x01 (moto 0)`), e prima dell'avvio
  il cane diceva `prima era in "controllo batteria"`. Non e' l'IMU: e' la **ripartenza dopo la protezione batteria** (07/12,
  `logger02_batt_risveglio`: ogni 300 s legge la batteria e fa un avvio normale completo se 3 letture di fila > 3,30 V).
- ciclo: batteria quasi vuota in carica -> a riposo sale sopra 3,30 V -> avvio completo (camere, wifi, registrazione, scarico
  del Mac che la tiene sveglia) -> consuma piu' di quanto il caricatore da' -> scende sotto 3,20 V per 10 s -> protezione,
  dorme col timer -> dopo 10-20 min di carica di nuovo sopra 3,30 -> riparte. Tensioni: inizio 3,23-3,37 V, fine 3,05-3,20 V.
- effetto: in 5 ore di carica la batteria non si e' caricata (sempre 3,2-3,3 V), 2 pezzi di video inutili per avvio, scarico di notte.
- correzione proposta (firmware: solo col si' di Daniele, OTA una scheda alla volta): dopo la protezione batteria la ripartenza
  NON fa l'avvio completo: arma solo la sveglia IMU e dorme (si accende e registra solo se la bici si muove, come sempre);
  in piu' ripartenza a una soglia piu' alta (es. 3,6 V veri) per non riaccendersi con la cella ancora vuota.
- 18/12 confronto col 13/12 (Daniele: «l'ultima volta si e' caricato regolare»): il 13/12 e' ripartita UNA volta a 3,33 V, e' rimasta
  accesa 7 min, si e' addormentata normalmente (bici ferma) a 3,40 V e ha continuato a caricare. Il 17/12 la cella era piu' vuota e
  dopo ogni ripartenza il Mac scaricava i video: 10-30 min accesa col wifi, sotto 3,20 V prima di addormentarsi -> protezione -> giro.
  Regola di Daniele 18/12: «se era sopra e si stava caricando mica si deve svegliare»: il controllo a tempo guarda solo la tensione,
  senza servizi; sopra soglia NON fa l'avvio completo, resta a dormire con la sveglia IMU (e il modo carica). Si accende solo col moto.
- 18/12 Daniele: «verifica se c'e' altro che lo fa svegliare, non deve esserci. deve dormire. per tutti, anche il 3 e il 4».
  Fonti di risveglio nel firmware (A): moto IMU (voluta); timer del ricontrollo batteria (la causa della notte); timer di 1 s
  della guardia del sonno se l'IMU non era armata (riavvio completo per riprovare); timer di 1 s col cavo attaccato da sveglia
  (solo modo carica, LED, niente servizi: va bene); g_dormi_prova_s (solo prove dal web). B: solo il pin WAKE dalla A.
  Nei registri 07-18/12 (44 avvii): 11 dal timer della batteria (13/12 e notte 17-18/12) e **14 dal moto IMU con la bici
  ferma** (10/12 12:13, 14:22, 16:38; 11/12 07:54, 14:39, 18:31, 21:16; 13/12 18:42, 19:50; 16/12 11:39, 12:12, 15:59,
  16:12, 17:56, 19:39, 19:42 — nessun campione sopra 5 gradi/s per tutta l'accensione, 7 min ciascuna): la soglia al minimo
  (MOT_THR 2, 1 campione) sente un colpo al banco.
  Correzione (ramo logger02-carica-sveglio, commit firmware del 18/12, compila logger02 e JC 03/04, NON caricata):
  ripartenza dopo la batteria = IMU armata e sonno; ogni risveglio dal moto o dalla guardia guarda l'IMU 8 s prima di camere,
  wifi, saluto e B: parte solo con 0,5 s di moto vero, se no riarma l'IMU e ridorme. Rigiocata sui sensori dei 44 avvii:
  tutte le accensioni a vuoto ridormono, le partenze vere partono a 0,5 s; dove la bici e' stata ferma 8-90 s prima di
  partire ridorme e la sveglia il moto successivo. Da caricare solo col si' di Daniele, una scheda alla volta.
