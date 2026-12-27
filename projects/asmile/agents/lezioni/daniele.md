# Decisioni e preferenze di Daniele (le legge OGNI agente nel brief)

- 2026-11-09 Ogni cosa nuova messa su un Pi → commit + push automatico su GitHub con la config che gira davvero: `deploy/registra_deploy.sh <ruolo> "<cosa>" [file]` (già agganciato a deploy_sensor_hub.sh).
- 2026-11-09 OBIETTIVO FISSATO: modello di guida autonoma LEGGERO su Raspberry Pi, allenato sul Mac (o server esterno). Dai video di logger e #001: depth e segmentazione al top sul Mac → poi a bordo: camere + traiettoria proiettata dall'ingombro bici + encoder sterzo + path planner; segmentare a bordo gli ostacoli e stimarne la depth per frenare e sterzare entro i limiti fissati.
- 2026-11-08 Niente oscuratore GDPR / anonimizzazione nelle pipeline.
- Linee rosse sempre: freno ≤60°, niente motore/freno senza "vai" esplicito, niente reboot, niente strada senza firma.
- 2026-11-09 **logger e #001 hanno hardware DIVERSO** — mai trasferire calib, codice camera, frame o conclusioni dall'uno all'altro senza dirlo:
  - asmile-logger: Pi 5 + Arducam **Camarray** (un solo CSI, SBS 2560×800, serve arducam_fix.so), camere a 0.71 m, solo video+sensor_hub, niente attuatori/encoder; codice in /home/asmile-logger/logger (recorder.sh); calib `calib_asmile-logger_metro.json`.
  - asmile #001: Pi 5 + **2 OV9281 Inno-Maker separate** (2 CSI, rpicam --sync, dual_cam_recorder.py, arducam_fix NON serve), pitch 7.4°, cam0=destra; encoder sterzo AMT22 + encoder ruota, VESC sterzo, servofreno GPIO12; repo in /home/asmile/wip/...; calib `calib_asmile-001.json`.
  - Un modello/depth validato sul logger NON è validato su #001 (e viceversa): ogni gate di percezione si chiude per unità.
- 2026-11-09 **Controlli e letture: falli da solo, NON chiedere.** Chiedi a Daniele solo prima di SCRIVERE una modifica al comportamento/funzionamento del Pi (codice, servizi, config, deploy, reboot). Leggere, misurare, registrare clip di prova, verificare = autonomia.
- 2026-11-09 **Sensore nuovo = loggato con tutti gli altri (stesso CSV/t_ms del sensor_hub) e permanente al riavvio**, senza che Daniele lo debba dire: gli agenti lo sanno e lo propongono da soli (regola di mestiere in tutti i 52 agenti). Caso: IMU HW-123 sul logger.
- 2026-11-09 **A cosa serve ogni unità (non chiedere GPS/strada al logger):**
  - **logger** = fonte di VIDEO e SITUAZIONI NUOVE da cui imparare (percezione: ostacoli, depth, casi). Velocità/accel/decel da **IMU + video**; se serve la velocità c'è il **sensore ruota BT** (CooSpo BLE, già fatto e funzionante su asmile2; non primario per il freno, altro discorso). **Strada e posizione NON interessano** a Daniele: niente GPS da aggiungere, niente curriculum "strada per strada" come requisito.
  - **#001** = set COMPLETO di sensori mentre guida Daniele: da qui si imparano **sterzo, accelerazione e frenata** fatti bene (encoder sterzo, encoder ruota, IMU, VESC, freno).
- 2026-11-09 **Ruota #001 misurata col metro: 15.760 mm = 10 giri completi → C = 1.5760 m.** È il riferimento di distanza per l'encoder ruota (non il GPS). Attenzione: il campo `wheel_circum_m` del limiter sono i metri per giro ENCODER (oggi 0.3374), non la ruota: mai scriverci 1.576. Taratura: `agents/rapporti/encoder_taratura_metro.py rotolata` sulla spinta da 10 giri; dettagli e piano in `agents/rapporti/L0.encoder_ruota_metro_20261109.md`.
- 2026-11-09 **Il logger si chiama `asmile-logger001`** (ex "asmile-logger"/"logger"). Usare questo nome per l'unità in rapporti, calib nuove (`calib_asmile-logger001.json`), lavagna e messaggi. Oggi su Pi/Tailscale restano hostname `asmile-logger`, utente `asmile-logger`, cartella Mac `asmile-loggers/asmile-logger`: la rinomina di hostname/Tailscale si fa col prossimo logger acceso (modifica al Pi). Ordine deciso: prima si dimostra la calibrazione su #001, poi lo stesso metodo su asmile-logger001.
- 2026-11-09 **Al rientro di #001 e logger001: tagliare le parti di video con FRAME FERMI** (bici ferma e scena immobile): inutili da elaborare. Strumento `loggers/taglia_fermi.py` (in coda al pull). Eccezione: le sessioni di calibrazione/metro sono ferme APPOSTA → non tagliarle. Bici ferma ma scena che si muove (pedoni, auto davanti) NON è "frame fermo": si tiene.
- 2026-11-09 **Scene non chiare → decide Daniele.** Quando un agente non sa con certezza cosa vede (ostacolo senza classe, distanza incoerente, situazione ambigua) apre un CASO DUBBIO (training/perception_pipeline/knowledge/casi_dubbi_protocol.md): fotogramma + domanda + opzioni a Daniele su Telegram, uno per volta; la sua risposta diventa etichetta/regola. Mai inventare un'etichetta: "unknown" onesto + caso a Daniele.
- 2026-11-09 (dato tecnico per unità) **IMU di asmile-logger001: asse avanti = −ax (frenata → ax POSITIVO)**, X indietro / Y destra / Z su, bias gyro ≈ (−1.57, −0.46, +0.90) dps, |g| 1.20 → scala 0.83. Diverso dalla nota "decelerazione = −ax" del CLAUDE.md di Asmile (altra unità): mai trasferire segni IMU fra unità. Clip del logger ↔ tempo: mapping per mtime fine clip, MAI indice cumulato (clip mancanti → deriva).
- 2026-11-09 **Calibrazione camere: consigli di Daniele passati all'istanza calib** (ChArUco su board RIGIDA, modello adatto al FOV, RMS stereo <0.5-1 px, baseline risultante ~200 mm come controllo, YAML + mappe di rettifica, validazione 1-2-5-10 m al centro E ai lati, WLS + subpixel + filtro confidenza, shutter corto, sync L/R, prima 2 unità poi poche poi automatizza). Applicazione per unità e piano: `agents/rapporti/calib_consigli_daniele_REVISIONE_20261109.md`. Attenzione: i suoi numeri di partenza (RMS 1.27, 7.8%, Camarray 2560x800) sono della linea Camarray, non di #001.
- 2026-11-09 18:50 **Scala 15.000 Asmile (RSA e centri per Persone con disabilità): calibrare unità per unità col metro è infattibile.** Serve un modo intelligente, il più semplice possibile e replicabile. "Lavorate tutti, agenti e contro-agenti." [retro]
- 2026-11-09 20:38 **No alla calibrazione "fatta in casa"** (stazione di fabbrica nostra + modulo oro + cartello fisso in ogni RSA): "va fatto di meglio". Direzione accettata come proposta: per modello + autoregistrazione in strada + collaudo a campione (`agents/rapporti/calib_SOLUZIONE_DEFINITIVA_20261109.md`, DA FIRMARE). [retro]
- 2026-11-09 20:45 **Il MAESTRO (depth+seg) si allena sul Mac adesso; poi si distilla l'allievo per il Pi** (già scritto nel repo). Finché allena: niente pesi grandi né GPU/MPS pesante dagli agenti, prove leggere su CPU. [retro]
- 2026-11-10 07:01 **Mock del set di camere OV9281 di #001 solo DOPO una calibrazione manuale ottima di #001, al centro E ai lati.** Il mock deve simulare/compensare gli errori di montaggio per calibrare via software i set futuri; pipeline di calibrazione automatica sul Mac basata sul mock, gate stretti, iterare in autonomia finché è ottima. Prima di scrivere anche una riga: dire cosa si è capito e cosa si intende fare; se qualcosa non è chiaro, chiedere. [retro]
- 2026-11-10 07:19 **I file allegati da Daniele sono ESEMPI, non la specifica**: seguire il filo logico della sua richiesta iniziale. Il mock di #001 è OV9281; un mock dedicato Arducam (asmile-logger001) si fa allo stesso modo solo se servirà. [retro]
- 2026-11-10 12:05 **Ogni agente tiene il registro delle decisioni su git** (`palla.py decido` → `agents/decisioni/<agente>.md`), anche retroattivo, per imparare e non ripetere gli errori. E il capo deve proporre e portare avanti lo stack di guida autonoma da solo, senza aspettare di essere guidato. [retro]
- 2026-11-11 **Daniele**: calibrazione #001 provvisoria = B30 della 3ª ripresa SENZA correzione (borsa 0.88/0.90, muro 5.11/5.10, manubrio 1.75/1.80). È QUELLA con cui si stima la depth nei video per decidere freno e sterzo. Si rifà su un set definitivo con schema a terra fisso; il mock va testato tutto adesso (esclusi i parametri fini).
- 2026-11-12 **Percezione: il maestro è SAM 3 sul Mac (non YOLO26). Il modello leggero per il Pi lo creiamo NOI** (allievo addestrato sulle etichette del maestro + depth stereo). YOLO26/Depth Anything servono al massimo come idea o come base pre-addestrata; se una base entra nel prodotto, la sua licenza va controllata prima (Ultralytics = AGPL).
- 2026-11-12 **Ostacoli in altezza: tutto quello che c'è DA TERRA A 2 m davanti alla bici è ostacolo**, anche se è a mezz'aria e non tocca terra (sbarra, ramo, insegna). Sopra 2 m non si prende con la testa → ignorato. (Sostituisce la quota 1.4 m stimata dal depth.)
- 2026-11-12 **Muri a bordo strada: opzione A** (risponde al 3° VETO di L1.ostacoli): muri/facciate laterali parallele al percorso NON sono "primo ostacolo"… **MA diventano subito ostacolo se siamo troppo vicini: o si sterza o si frena.** Stessa regola per **cordoli, marciapiede e qualsiasi cosa bassa che delimita la carreggiata / la strada percorsa dalla bici**: sono BORDI del percorso, si misura la distanza laterale dal bordo e sotto il margine scatta l'allarme. Come allenare maestro e allievo del Pi su questo lo vedremo dalle guide.
- 2026-11-12 **asmile #001 è l'INSEGNANTE della flotta.** Le soglie della tabella config/soglie_attuazione_<unità>.json (distanze di frenata/rallentamento, margini dai bordi, decel in frenata, modi di sterzare, velocità di azionamento del manubrio, comportamenti) si ESTRAPOLANO DALLE GUIDE di #001 e le VALIDA UN UMANO (Daniele, all'inizio). Niente valori inventati a tavolino: le formule servono solo come segnaposto finché i dati delle guide non bastano. Le situazioni che #001 non ha visto si decidono quando arrivano video da logger e altre Asmile.
- 2026-11-13 **Video depth: scelta B dopo il 3° VETO (v12)** → filone FERMO; riferimento = versione 10 (training/depth/out_20261112_v10/) finché non arrivano giri nuovi. Da ricordare alla ripartenza: STERZA solo verso un lato MISURATO libero; non misurato = FRENA/RALLENTA.
- 2026-11-13 **Encoder sterzo #001 tolto/smontato → prima di azionare lo sterzo si RIFANNO GLI ZERI** (centro + finecorsa), altrimenti il motore va oltre i finecorsa. Nuovo centro dopo il rimontaggio: 4112 (13/11, rifatto da Daniele; 3244 scartato).
- 2026-11-13 **Autonomia sugli attuatori**: quando sono certo da dati già noti (es. come pilotava asmile2) posso agire senza chiedere, se so di non fare danni.
- 2026-11-13 **Corridoio = largo come la bici** (larghezza dalla tabella soglie), **proiettato dove sta andando la bici** da encoder sterzo + velocità + visione. Deve essere SEMPRE pronto per lo shadow mode (modulo unico pi/autonomous/corridoio.py, causale, tempo reale sul Pi). L'incertezza della previsione si tiene a parte, non allarga il corridoio.
- 2026-11-13 **REGOLA FERREA FRENO — IMPUNTATA: non deve accadere MAI.** Appena l'IMU vede la bici che si alza dietro (beccheggio in avanti in frenata) si RILASCIA SUBITO il freno; quando l'IMU torna in piano si può riprendere a frenare con un po' MENO forza. Vale per ogni codice che comanda il freno (limitatore, policy, prove) e va controllata da asmile-sicurezza. Dato 13/11: 2 frenate forti (15:03:51 a ~10 km/h, 15:08:52 a ~6 km/h) con decel IMU 4 m/s², beccheggio +4–4.5°, velocità di beccheggio 22–26 °/s (rumore in moto p99 12 °/s), az 0.47–1.49 g = impuntata. Causa: bilanciamento della bici sbagliato (Daniele lo corregge).
- 2026-11-15 **Sicurezza/ridondanza (guida: "Tesla insegna")**: un SOLO firmatario = Daniele dal Mac; un controllo di sicurezza indipendente deve poter frenare in sicurezza; ridondanza fisica su schede dedicate (non due Raspberry). Dettaglio solo in locale.
- 2026-11-15 **Il controllo di sicurezza è indipendente solo se il computer di guida non lo può modificare**, e deve fermare la bici da solo (freno entro la linea rossa) se qualcosa non torna. Dettaglio solo in locale.

## 2026-11-23 — freno #001
- Massimo 50°, punto. Master OFF = 0°.
- Comportamento: 12-15 km/h rallenta dolce; >15 riporta a 15 con anello chiuso sulla decel da encoder; impuntata → togli qualche grado subito, poi riprendi dolce; mai a scatti.
- Emergenza / IMU morta: di riserva. Domani 2 frenate forti di Daniele → decelerazione massima obiettivo; il freno comanda i gradi (≤50) per arrivare a quella decel. IMU morta → decel più dolce. Si rivede dopo la prima prova.
- Cancelli: niente "è a posto" senza prove misurate; non far lavorare gli agenti a vuoto.

## 2026-11-24 — scarico = sveglio
- **Regola per TUTTI i logger e le Asmile: mentre si scarica, l'apparecchio resta sveglio, non va in sleep e non si spegne.** Uno scarico in corso non si interrompe mai (nessun tetto di durata); solo la batteria bassa vince.
- 2026-11-24 **Logger ESP32 (logger02 e successivi): niente streaming lungo né letture ripetute della B attraverso la A** — fa cadere la connessione e blocca gli scarichi. "Che non capiti più."
- 2026-11-24 sera **Firmware logger02 di stasera = candidato flotta.** Se fino al 26/11 il logger NON si spegne mentre scarica, il wifi NON va giù e quando è acceso resta sempre raggiungibile, il firmware di stasera diventa quello di TUTTI i logger (ota_flotta.sh con OK_DANIELE, una scheda alla volta). Se succede uno dei tre, no.
- 2026-11-24 sera **logger02: IMU fissata con due viti nel case, immobile** → la rotazione IMU→camera NON cambia aprendo il case (non cercare lì le incoerenze del giroscopio: guardare la scala del giroscopio/beccheggio). **Domani 25/11 foto col metro**; la calibrazione dal primo giro deve funzionare per TUTTI i prossimi logger e Asmile. **Zona basso-destra: deve funzionare come il resto** (si chiude coi prossimi giri, non si accetta peggiore).
- 2026-11-24 sera **logger02: celle a 1,9 V (sovrascarica).** Il modulo step-up/caricatore NON stacca in scarica (lato scarica non protetto) e il firmware non aveva nessuna protezione batteria (la decisione del 18/11 "sotto ~3,3 V chiude i file e dorme" non era mai stata implementata). REGOLA: ogni logger deve proteggere la cella in firmware (chiusura file + sleep sotto ~3,3 V, spegnimento totale sotto ~3,0 V, prioritario su "sveglio mentre scarica") E in hardware (protezione 1S in scarica). Lettura batteria logger02: 2,03 contro 1,9 V misurati da Daniele.
- 2026-11-24 sera **Freno: il controllo è il loop sull'encoder ruota** (velocità, accel/decel da quanto veloce variano i segnali; ultra preciso). Dal loop si sa quando e quanto frena e si aziona più o meno il freno per stare sotto la v max, dolce e fluido. Non servono angoli di contatto a priori: li trova il loop. Va solo tolto il rumore (misurato: sono le PEDALATE, picco 2,5 Hz).

## 2026-11-25 — il Mac non tiene in scacco i logger
- "Se lo vede su Tailscale e ci sono video nuovi, scarica. Punto e fine." — "Il Mac deve scaricare solo i video nuovi che ci sono, e in automatico il logger rimane sveglio da solo, senza che il Mac gli rompa le balle." Il Mac fa UNA lettura di stato per giro; la B solo se la A ha video nuovi. La pausa (.pausa_<nome>) lasciata accesa tiene il logger sveglio 10 min a vuoto: va tolta appena non serve.

- 2026-11-25 **Prova su strada: "fixa e deploy" = fai quello che dico e deploya. Niente simulazioni, test o agenti in mezzo. Quando funziona come dico io, si irrobustisce.**
- 2026-11-25 Freno #001: i primi gradi di corsa non mordono → attesa vicino al morso già da ~6 km/h; poi morso dolce leggendo sempre il loop velocità-decel; quando morde abbastanza rilascia quel micro per non far faticare chi pedala e restare nel range (8-10 km/h in prova).
- 2026-11-25 10:27 **Freno #001: config VALIDA = config/soglie_speed_limiter_v3.VALIDA_20261125_1023.json** (chiude sulla velocità media su una pedalata, rilascia sulla decel). "Da qui sono dettagli": solo ritocchi con freno_regola.py, si torna alla VALIDA se peggiora.
- 2026-11-25 **LOGICA DEL FRENO (ripetuta da Daniele, "sono stufo di ripeterlo"): il servo lo comandano SOLO velocità e decel. Velocità sopra → chiude progressivo; decel oltre la voluta → arretra. Il morso lo impara il loop. Niente angoli, correnti o tetti fissi (unica linea rossa 50°).**
- 2026-11-25 **Calibrazione #001 = logger/depth/calib_asmile-001.json VALIDATA**, distanze verificate fino a 20 m. Il corridoio deve SEGUIRE LE CURVE (pi/autonomous/corridoio.py: sterzo + imbardata), come faceva.
- 2026-11-30 **Secondo canale di emergenza = SOFTWARE NOSTRO, non le leve a mano di chi pedala** ("questa è una stronzata, lo dobbiamo fare noi via sw"). Doppia ridondanza sw sull'attuazione: se avoid_collision salta, un altro livello software frena; tutto in un registro con timestamp.
- 2026-11-30 **Freno contro ostacoli: due frenate** — FRENATA (dolce, va bene ovunque, soglie lunghe) ed EMERGENZA (morde di più, ferma in meno spazio per evitare la collisione). Valgono per QUALSIASI ostacolo (pianta, muro, stop, ...): decel max e spazio di arresto minimo in funzione della velocità; il modello stima la distanza e frena in tempo con quelle decel.
- 2026-11-30 **avoid_collision**: servizio a bordo che prende SEMPRE il comando del freno anche se c'è speed_limiter (con le sicurezze del messaggio "zero sconti", da valutare meglio).
- 2026-11-30 Ogni video nuovo che arriva: il maestro lo lavora (conflitti, frenate, sterzate per evitare ostacoli). Lo sterzo viene dopo, ma il set di apprendimento si prepara già.

## 2026-12-03 pomeriggio (giro in ombra 11:42)
- "Le regole del maestro dalle mie sessioni devono entrare in Asmile": allo STOP (linea vista dalla segmentazione) si frena e ci si ferma. Oggi la linea non arriva alla policy e la regola stop e' solo in 'ombra'.
- "I tombini non sono ostacoli se sono bassi e a livello della strada": piatto a filo strada = strada (buca/griglia/tombino/sfondo), ostacolo solo se sporge o affonda.
- "Se abbiamo allenato corretto Asmile deve segmentare come il maestro qui sul Mac, senza mancare nulla" -> confronto Asmile/SAM 3 sugli stessi fotogrammi (training/virtuale/confronta_seg_maestro.py).
- Video standard dopo ogni giro in ombra: decisioni di Daniele e di Asmile in parallelo, corridoio stimato + percorso vero, segmentazione di bordo e depth colorata nel formato del 09/11.

## 2026-12-03 sera — segmentazione 1 Hz, cose nuove, situazioni coi sensori
"Le segmentazioni dei video guarda solo 1 fps, tanto non cambiano i segmenti in 1 sec. Se ci sono quelli gia' conosciuti non
soffermarti; se vedi segmenti non conosciuti sono interessanti per Asmile. Le situazioni invece il maestro le guarda
nell'insieme e con i sensori per capire come guidare." Vale anche per i prossimi logger con video e situazioni nuove.
-> seg_teacher_student --hz 1 (default), maestro_logger HZ=1, maestro_auto passo cose_nuove (commit 354844e0).

## 2026-12-03 sera — round5 e cose buone
- Internet: tenere SOLO le immagini delle classi dove migliorano (marciapiede, camion, moto, bici, tombino), togliere quelle che
  peggiorano (paletti, linea di stop, persona); generarne altre nello stesso modo per i segmenti che mancano.
- "Non dobbiamo perdere niente delle cose buone ogni giro": tienile da parte (set fisso per classe) o fissale in Asmile, un
  modello nuovo non passa se una classe buona scende davvero.
- Round5 SOLO alla fine di tutto: tutta la segmentazione di tutti i video, tutti i casi del maestro diventati regole, le
  correzioni dell'ombra di oggi (17:13, 17:34).
- Registro delle SITUAZIONI di guida nuove / mancanti -> lista "video da fare" per Daniele.

## 04/12 — quando chiedo una cosa: segnala e falla
- "Quando ti chiedo qualcosa lo devi segnare. E lo devi fare." Il 03/12 aveva chiesto: segmenti gia' conosciuti -> non
  soffermarti, solo i NON conosciuti. Era finito in memoria ma NON nel codice: SAM 3 cercava ancora tutte le 44 classi su
  ogni fotogramma. Ogni richiesta va (1) scritta qui/in memoria, (2) messa nel codice, (3) verificata con un numero.
- Avevo detto "5-6 ore" per la segmentazione: erano le ore di VIDEO, non di lavoro (SAM 3 ~3,3 s per fotogramma al secondo).
  Le stime si danno in ore di Mac misurate, non in ore di video.
- 04/12: "clip di logger02, eliminali tutti, niente di buono da prendere, sono video fermi". Cancellati dal Mac 707 file
  clip_* (27/11-02/12) + la loro segmentazione; 444 fotogrammi fuori dall'allenamento (dataset_corridoio/esclusi.json).
  Restano i giri veri di logger02 del 23/11 e i csv sensori/salute.

## 04/12 — corridoio + sterzo prima del freno (casi dell'ombra)
- "Se migliora il corridoio di Asmile molte emergenze spariscono." Il maestro conosce la traiettoria di Daniele: deve
  proporre ad Asmile di TENERE UN CORRIDOIO a distanze dai muri come nelle guide di esempio e di sterzare leggermente per
  evitare un ostacolo SOLO quando serve (passaggio stretto, ostacolo), se c'e' spazio di manovra; frenare solo quando davvero
  necessario: stop, persone, cani, fioriere, muri e tutto cio' che non si evita sterzando leggermente.
- Ogni caso dell'ombra "Asmile frena, Daniele no" va riproposto con: sterzata+corridoio possibile (quanto, da che parte,
  margini) oppure freno necessario (perche'). Le risposte gia' date da Daniele a casi simili valgono per i simili.
- 04/12 REGOLA: la bici e' larga 1,10 m, ma il CORRIDOIO per avere margine e' 1,30 m, sul Mac e su Asmile, in ogni modulo.
  Un solo valore: larghezza_corridoio_m in config/soglie_attuazione_001.json (policy: mezzo_corridoio_m 0,65).
- 04/12 CONTROLLO "mi sta trascinando?": nella pagina dei casi, 1 caso su 5 (fisso per caso) nasconde la proposta del maestro
  finche' Daniele non risponde. Si confronta l'accordo con proposta vista vs nascosta: se cala da nascosta, il maestro lo
  sta trascinando e le sue proposte non vanno prese come verita' (accordo_proposte.py, riga in testa alla pagina).
- 04/12 REGOLA: da oggi i dubbi a Daniele arrivano SOLO cosi': ombra di Asmile (registro di bordo /data/logging/asmile) confrontata
  con la sua guida e VALUTATA DAL MAESTRO (proposta corridoio+sterzo/freno, regole dalle sue risposte, 1 su 5 a proposta nascosta).
  Niente piu' casi "perche'" del vecchio tipo per le sessioni nuove. Tutto in automatico a ogni giro scaricato.
- 04/12 REGOLA moto relativo, per OGNI cosa nel corridoio: ferma e ci andiamo contro -> agire; ci viene contro -> agire;
  stessa nostra velocita' o si allontana -> allerta senza azionare niente. Esempio: il ciclista sul ponte e poi nella piazzetta.
  Oggi la policy di Asmile usa max(v, vc) ("mai meno della nostra velocita'"): un ciclista davanti alla nostra velocita' e'
  trattato come fermo -> frenata inutile. Da cambiare (con redteam e rigioco).
- 04/12 COME AGIRE (provvisorio, da ricontrollare): priorita' a una FRENATA DRITTA (niente sterzo mentre si frena), DOLCE o
  EMERGENZA in base a quanto decelera l'oggetto in esame davanti nel corridoio. Lo sterzo di evitamento viene dopo. L'ordine
  vero (frena/sterza prima) lo vediamo dalle sessioni #001 di Daniele e si decide a tavolino.
- 04/12 "fermo. il maestro faceva le prime proposte e io le guardavo. nessun controagente. elimina tutto e aprimi la pagina
  delle prime proposte del maestro". Nel giro proposte del maestro -> Daniele il controllo e' DANIELE: niente contro-agente,
  niente rifacimenti a catena senza che lui lo chieda. Tornati alla prima versione (8d926431) di spiega_casi_ombra + pagina.
- 04/12 SEGUIRE CHI PRECEDE: "la frenata di chi ci precede anche bassa, basta che sia rallentamento. noi da dietro dobbiamo
  seguire. teniamo min 3 metri di distanza quando ci fermiamo." -> si reagisce a QUALSIASI rallentamento del leader
  (frenata dosata come la sua, non solo sopra 0,8 m/s2); fermi dietro a qualcuno: distanza minima 3 m.
- 04/12 PASSAGGI STRETTI: "rallenta e si centra. se non ci sta si ferma" -> varco < 1,10 (bici) = STOP; fra 1,10 e 1,30 =
  rallenta e centra (offset al centro del varco, sterzo quando lo avremo); >= 1,30 normale.
- 04/12 VIDEO FERMI: "i pezzi di video fermi in officina o fermi dove non estraiamo niente non li devi passare in
  segmentazione ma eliminare direttamente. ed elaborare solo quelli buoni." -> filtro PRIMA del maestro: sessioni tutte
  ferme = eliminate (niente segmentazione, niente TeraBox); sessioni miste = si lavorano solo i tratti in moto.
- 04/12 Daniele "elimina": 32 sessioni ferme (officina, garage al buio, soffitto) cancellate dal Mac, 37 GB; interruttore
  training/perception_pipeline/filtro_fermi.elimina acceso: da ora le ferme si cancellano da sole. "ok per il deploy" in ombra
  di corridoio 1,30 + policy moto relativo/seguire/varchi (alla prossima accensione di #001).
- 04/12 FILTRO FERMI = IMU: "basta che vedi i video con imu che si muove davvero non con imu ferma". Il moto lo dice l'IMU
  (giroscopio/accelerometro del sensor_hub o del logger), non la differenza di scena del video (persone che passano davanti a
  una bici ferma, buio). Video solo se l'IMU manca.

- 04/12: encoder sterzo #001 smontato da Daniele: prima di qualsiasi azionamento sterzo si rifanno gli zeri (config/zeri_sterzo_001.json). Solo promemoria: "non fermare nulla" (avevo messo blocchi negli script, tolti).

- 05/12 SEGNALETICA: la scritta "STOP" dipinta a terra CONTA come la linea di stop trasversale prima dell'incrocio (stessa classe/regola).
  Giri apposta con stop/linee/cartelli "a breve" (Daniele). I giri con piu' stop (01/12 14:52 e 15:13) si usano per ALLENARE: "vai".
- 05/12 STOP VISTO MA NON FRENA: Asmile vede lo stop (05:06 del 03/12 11:42, linea a ~4,5 m a 11 km/h) ma non ha una regola che lo fa
  frenare, e il come deve dipendere dalla velocita'. Corridoio come la retromarcia Tesla, sensibile a velocita', a quanto resta in quella
  direzione e alla distanza; si pensa INSIEME a Daniele come gestire corridoio -> freno -> poi sterzo.
- 05/12 REGOLE DETERMINISTICHE IN CIMA AD ASMILE: le regole di guida estratte dal maestro (come curva, come frena, a cosa resta
  distante e quanto, situazioni) "sono all'apice del modello Asmile che stiamo mettendo su HF": la rete vede, le regole decidono.
  Raccolta completa: agents/rapporti/REGOLE_DANIELE_dal_maestro_20261205.md. Prima di metterle in Asmile le vede e firma Daniele.

- 05/12 LE 22 CORREZIONI sul video 03/12 11:42 (agents/rapporti/correzioni_daniele_114254/README.md) -> LIVELLO REGOLE DETERMINISTICO
  (training/virtuale/regole_asmile.py, tabella F*/E*/L1/V*/P*/O1/B*/C1/S7/S8/A* in REGOLE_DANIELE_dal_maestro_20261205.md §1c). Lezioni:
  1) A TERRA NIENTE E' OSTACOLO (tombini, porfido, sassi, vetri, macchie, linee) salvo classi grandi note: si decide con la CIMA
     dell'oggetto sul piano strada (<= 0,30 m) + la classe, non col nome della classe da sola.
  2) BORDO != CENTRO: un oggetto che entra poco nel corridoio con posto dall'altra parte = correzione di STERZO leggera, non freno;
     un fermo al centro con un passaggio a lato = passare di lato (rallentando se non e' un muro).
  3) IN CURVA il muro davanti e' la curva: allerta + sterzo; emergenza solo se, finita la sterzata, si va dritti contro il muro.
  4) MURI LONTANI e oggetti appoggiati ai muri lontani: al massimo ALLERTA; un muro davanti conta solo se resta >= 1 s ed e'
     dentro lo spazio di frenata dolce.
  5) STOP = fermarsi SEMPRE (linea, scritta, riga bianca larga trasversale); la riga esce dal basso dell'immagine a ~3 m: si porta
     avanti con l'odometro. Una riga trasversale vale come stop solo se oltre continua la strada (la riga di bordo di una via che si
     attraversa ha subito dietro marciapiede/cordolo: falsi stop sui giri della sera).
  6) LA DISTANZA DI UNA TRACCIA NON SALTA: gating col modello di moto; un blob nuovo vicino non eredita classe e storia; un oggetto
     vicino deve avere dimensioni fisiche da oggetto vero (largo = pixel x distanza / f): una persona di 1-4 cm a 0,7 m e' finta.
  7) UN'AUTO E' FERMA finche' il suo moto non e' confermato per 2 s: la stereo oltre 8 m "accorcia" la distanza mentre ci si
     avvicina e un'auto parcheggiata sembrava venirci contro a 4 m/s (falsa emergenza a 10 m).
  8) "Primi metri diretti sull'encoder" MISURATO PEGGIO del ritorno al dritto (lo sterzo istantaneo contiene i raddrizzamenti): il
     corridoio da solo cambia poco; le emergenze in curva le tolgono le regole di curva.
  9) CONTRO L'ADATTAMENTO: sul giro delle correzioni le emergenze vanno 29 -> 3 (19/22 correzioni OK), ma sui giri della sera
     (mai guardati) si perdono 5 frenate vere su 23 rispetto a prima (stop non visti, persone a lato, varco a 15 km/h): i giri
     nuovi vanno sempre rigiocati e una frenata vera persa pesa piu' di tante in piu'.
- 06/12 FRENO + STERZO (correzione 14): dipende. Se basta: rallenta dolce e sterza piano. Se conviene fermarsi del tutto: rallenta fino a fermarsi.
- 06/12 STOP: Daniele si ferma con le RUOTE pochi cm PRIMA della linea, per avere piu' visuale sull'incrocio e sulle macchine che arrivano.
  (Nei dati sembrava 1-2 m oltre: da controllare la distanza linea-ruota vs linea-camera.) Regola: fermata con le ruote a pochi cm prima della linea.
- 06/12 FATTO (REGOLE_DANIELE_dal_maestro_20261205.md §1d): stop con la punta del muso a 0,05 m dalla linea (ruote ~0,1 m prima,
  geometria NON VERIFICATA col metro); il "1-2 m oltre" era la stima della linea di SAM 3, non Daniele (con la linea di Asmile +
  odometro: -0,2 m in mediana, n 4). Freno + sterzo = regola B3 (sterzo piano, rallenta dolce sopra 10 km/h, fino a fermi solo se non si passa).
- 06/12 LEZIONI dal lavoro:
  1) GUARDARE prima di filtrare: le 125 "persone/auto tolte come false" erano vere (16 su 16 a occhio: persona col bambino a 1,4 m,
     ciclista a 3,5 m). Un filtro anti-falsi non deve mai toccare una traccia seguita nel tempo.
  2) Le linee di stop false erano strisce pedonali, chiazze di luce e una linea gia' passata: plausibilita' (incrocio o cartello,
     niente strisce, ferma nel mondo) le porta da 11 a 2. SAM 3 sbaglia uguale: su 54 'stop line' di SAM 3 solo 21 vere (15 strisce).
  3) PROVA PULITA (giro 01/12 15:13, parametri congelati e committati prima): emergenze 15 -> 2 ma frenate in piu' 13 -> 29 e prese
     8 -> 7 su 10. Sui giri di taratura sembrava meglio: il giro nuovo dice che il nuovo Asmile frena ancora troppo (persone a piedi
     davanti, 'rallenta' per passare di lato). Mai fidarsi dei giri usati per tarare.
  4) Una frenata "presa" per il motivo sbagliato (auto parcheggiata che "taglia", linea falsa) non e' una frenata presa: togliendo i
     motivi sbagliati le prese calano, e va detto.
  5) I file sensori con la data finta (20261030_1800xx) si sovrascrivono fra avvii diversi: la prima ora del 01/12 pomeriggio e' persa
     (ne' Mac ne' TeraBox). Va corretto alla fonte (nome con l'avvio) - da segnalare.
- 06/12 PERSONE DAVANTI: dipende. Se c'e' margine per passare in sicurezza si puo' sterzare. REGOLA: in STRADA mai sorpassare a
  destra. Su MARCIAPIEDE o PISTA CICLABILE, se non passa nessuno (dall'altra parte), si puo' sorpassare rallentando prima (come fa Daniele).
- 06/12 PALI/BIDONI/FIORIERE al centro con passaggio di lato: giusto spostarsi E rallentare: se serve un'emergenza si va piu' piano e
  lo spazio di arresto e' minore.
- 06/12 SUPER IMPORTANTE (ripetuta, TODO 06/12): valutare i segmenti A LATO del corridoio con velocita' propria diversa da zero (che si
  muovono) che possono entrare nel corridoio: tenerli d'occhio e, appena entrano o stanno per entrare, rallentare/attuare. Esempio
  151327 07:55: il camion entra nel corridoio e Asmile vede invece uno STOP che non c'e' (riga trasversale "memoria" a 2,2 m) -> doveva
  rallentare per il camion. Deve esserci nel prossimo video.
- 06/12 SERA FATTO (regole nuove generali, REGOLE_DANIELE_dal_maestro_20261205.md §1e, parametri congelati commit c79eddf6):
  C6 lati in movimento (freccia nel video v4), persone davanti col sorpasso (mai a destra in strada), linea di stop solo se vista da lontano.
  Lezioni dal lavoro:
  1) MOTO PROPRIO DI LATO = il BORDO verso il corridoio, non il centro: un camion che entra viene spezzato in "dentro" e "a lato"
     dal bordo del corridoio e il suo centro sembra fermo; il suo bordo interno va verso di noi a 0,5-1 m/s (151327 07:54).
  2) Il braccio di leva dell'imbardata (camera 1,15 m davanti all'asse posteriore) l'ho messo per teoria e MISURATO PEGGIO: tolto.
     Il segno dell'imbardata invece e' giusto (al contrario i veicoli "si muovono" il doppio). Provare sempre le correzioni "ovvie".
  3) Vicino (< 5 m) il bordo di un'auto parcheggiata a lato "si muove" verso di noi mentre la passiamo (esce dall'immagine): le auto
     parcheggiate della sera 173452 facevano 9 frenate C6 finte. Li' solo "da tenere d'occhio".
  4) Una misura sola di moto e' rumore: C6 agisce con 2 misure in 1 s; ricordare per 1 s si', ma solo da misure vere (la prima versione
     si auto-alimentava e teneva "che entra" per sempre).
  5) GIRO NUOVO: sul Mac l'unico giro con video + sensori mai rigiocato era 30/11 16:00 (155957); 090751, 143413/143711 e 145249 sono
     nella prima ora di un avvio, il cui file sensori (nome con data finta 1800xx) e' stato sovrascritto: letti dentro tutti i 1800xx,
     sono di altri giorni. Il 155957 pero' e' gia' nelle frenate usate per regole_da_daniele (numeri di Daniele): prova "semi-pulita".
  6) Sul giro di prova le regole nuove cambiano pochissimo (23 fotogrammi su 6042): il giro e' lento, in vicoli stretti fra muri di
     pietra, con soste dove ci sono Persone in piedi accanto alla bici (le "persone a 0,6 m" sono vere, guardate a occhio) e auto che
     arrivano contro nel vicolo: li' contano varchi, muri e veicoli davanti, non C6 (1 caso C6 vero-probabile su 4).
  7) Il nuovo Asmile sul giro di prova PERDE frenate di Daniele (prese 19 -> 13 su 24): quasi tutte frenate lente fra i muri senza
     un motivo visibile (maestro: 'nessuna') che la policy di prima "prendeva" con emergenze per muri a 1-2 m. Una frenata vera persa
     pesa piu' di tante in piu': da guardare con Daniele prima di dire che va meglio.
- 06/12 BICI FERMA = NESSUN AZIONAMENTO: "quando la bici e' ferma nessun azionamento chiaramente". Da ferma niente frenate/emergenze/sterzo (es. persone in piedi accanto alla bici durante le soste, 155957 08:53). Si tiene solo il freno di stazionamento gia' previsto dal master.

- 2026-12-08: Daniele CONFERMA S7 "sopra 15 km/h" a 15,5 km/h (rumore ruota) e DA IL VIA a una copia della segmentazione con testa bordi piu fine (+~10% calcolo sul Pi), da allenare come copia e promuovere solo se migliore su tutto.

- 2026-12-10 mattina: «il maestro con questa nuova versione vedeva meglio, quindi deve sapere allenare asmile di conseguenza; riporta tutto al maestro tenendo i ms risparmiati e il minor calcolo sul Pi» → punto fermo M3; studente = distillazione morbida da M3 su molti piu fotogrammi, stessa rete/ms di c1 nhwc_rs o meno.

- 2026-12-10: «deve riconoscere gli stop a terra» … «bene, poi deployamo quella» → la versione da installare è la v1.2.1 con la visione dal maestro che vede lo stop a terra (casi 101, 104), quando passa il critico; la regola L1 della linea di stop esiste già (v1.1e), manca la visione.

- 2026-12-10: «se sem3 vedeva meglio - asmile vede meglio. l'apprendimento dev'essere lineare. smetti di far lavorare agenti e controagenti a cazzo» → se il maestro vede meglio, lo studente che lo copia è il candidato e lo prova Daniele in strada; niente giri di agenti/critici che rimettono in discussione.
- 2026-12-10 Daniele: «il logger2 è calibrato perfetto. abbiamo finito quella parte» (calib_logger02.20261206.json chiusa: niente altri giri di calib logger02). «quello di stamattina elaboralo se val la pena. oggi pomeriggio no» -> 20261210_142217 in .non_salvare_logger02.
- 2026-12-11 14:15 Daniele: «tieni fermo fino a lunedi mattina alle 3.00 am la segmentazione e il lavoro sul video di questa mattina del logger2» -> asmile-loggers/.rimanda_logger02 (20261211_111935, 20261211_113828 fino al 2026-12-14T03:00), letto da maestro_logger.rimandate(); TeraBox aspetta da solo (carica solo a segmentazione finita).

- 2026-12-14 (37 risposte sui video del giro comandato 11/12, training/virtuale/regole_da_daniele_giro_1112.md): R1 lo sterzo non deve MAI tirare contro un muro (vie strette: stare al centro fra i due muri, se non c'e' margine niente sterzo, rallentare); R2 ostacolo nel corridoio davanti = frenata dolce VERA e tenuta, emergenza se lo spazio d'arresto non basta; muro di lato parallelo = niente frenata; R3 stop a terra persi (anche dal maestro); R4 macchine parcheggiate di lato = niente, macchina che viene contro = fermarsi e spostarsi a dx se c'e' margine, incrocio cieco/visuale coperta = rallentare; R5 il maestro deve vedere muri/paletti/transenne come ostacoli.
- 2026-12-14: con velocita' di RISERVA (GPS/BLE/IMU) il freno NON ha piu' il tetto di 15 gradi: «massimo impostato come limiter del freno» (tetto normale del limiter, <=50 su #001). Sostituisce la regola redteam 23/11 (TETTO_FALLBACK_MAX). Asmile prende la velocita' dalla stessa scelta delle fonti del limiter; la frenata la esegue sempre il limiter o il suo backup.
- 2026-12-14 (dubbi v1.2.3, risposte 9501-9511): paletto davanti = FRENARE sempre; macchina ferma e di lato = niente; muro davanti in curva = frenare se e' dentro lo spazio di frenata («freno se durante una curva ci sto andando contro») - prevale sulle correzioni del 05/12; emergenze nuove (PV, E3): vuole vederle prima; visuale coperta / auto parcheggiata: si capisce dai fotogrammi se l'oggetto e' fermo o si muove e se e' a lato o nel corridoio; il limiter deve SEMPRE funzionare (il passaggio al secondo servizio e' solo sicurezza, non normale funzionamento); i test vecchi del regolatore 24/11 non si toccano ("roba vecchia non comanda piu'"); niente prova a banco: si guarda dopo il giro dai registri chi ha comandato; correzione dello zero sterzo in corsa ACCESA ma solo quando l'encoder sterzo e' KO o incoerente, con avviso buzzer prima che intervenga; suoni diversi per ogni avviso.

- 2026-12-17 D043: decisore (rete piccola freno/sterzo) dalla v2, allenato dal maestro solo su #001 quando ci sono più giri; a bordo registro «perché X / perché non Y» per ogni scelta; regole di pavimento sempre sopra. Schema: agents/piani/decisore_v2_schema.md.

- 2026-12-18 D044: obiettivo Asmile intera a ~3.000 € per la Persona («democratizzare il movimento»); tetto per la Fonderia hw; le linee rosse non si barattano col prezzo.

- 2026-12-18 D045: scheda nostra per Asmile (non Pi 5); camera->freno al minimo in ms, 200 è solo il tetto; dettagli di sicurezza solo in locale, audit della Fonderia anche su git.
- 23/12: «stai facendo errori gravissimi» (pacchetti con valori per-versione a mano, rollback sbagliato, fallback mai cercati): ogni valore per-versione va controllato da prepara_versione; il codice vivo si verifica contro il firmato dopo deploy E rollback (D076.7).

- 2026-12-24 D081: camere perse in corsa = niente bip, frena dolce fino a fermi e resta col freno chiuso; bip dello sterzo perfetti cosi.

- 2026-12-24 D082.1 (giro 17:26, dubbio 2): «bisogna valutare in base alla v lo spazio e frenare di conseguenza. pensavo avessimo gia' fatto cosi'» -> in curva il «frena fino a fermi» non ha piu' la soglia fissa di 3,2 m: conta lo spazio di frenata alla velocita' del momento.
- 2026-12-24 D082.2: «la porta dov'e' finita? si la porta trattiamola al meglio» -> porta/portone/cancello = struttura come il muro, F2 non la scarta piu'.
- 2026-12-24 D082.3: «errore nella distanza del muro. guarda i punti attorno» -> la distanza di un muro si confronta coi pezzi attorno; F10 non butta le misure vicine coerenti.
- 2026-12-24 D082.4: «allontanarmi dal muro giusto di un pochino e invece mi ha sbattuto dall'altra tenendomi troppo» -> correzione piccola, gradi che calano con la velocita', molla appena il margine misurato e' tornato.
- 2026-12-24 D082.5: «sistemiamo» -> dubbio 2 chiuso: D020 da k 0,05, S8/B4 mai verso un ostacolo davanti, prima il freno.
- 2026-12-24 D082.6: «questo deve essere cosi per ogni volta che si frena ovviamente!» -> ogni frenata sullo spazio di frenata alla v, nessuna soglia in metri fissi.
- 2026-12-24 D082.4 precisata: «S8 nel resto ha funzionato benino ... miglioriamo quando aziona per distanziare» -> si tocca solo la correzione per distanziarsi (4 corse su 8 troppo), non il centro fra i muri. Lezione per il maestro: prima di proporre di cambiare una regola, misurare dove funziona.
- 2026-12-24 D082.5: «prima il freno poi lo sterzo quando? se non c'era prima non aggiunge» -> non si aggiungono regole nuove se il caso e' gia' coperto.
- 2026-12-24 D082.7: «e' sbagliato i 3 cm. c'era almeno un metro a sx prima dello spigolo» -> il margine laterale si controlla coi punti attorno e con la strada segmentata di lato.
- 2026-12-24 D082.8: «qui doveva essere in emergenza, altro che dolce ... non valutava velocita' e distanza per frenare in tempo» -> se la dolce non basta (decel necessaria > 1,6) emergenza subito, per ogni regola e segmento, anche in curva.
- 2026-12-24 D082.9: «come proponi. veicoli o altri ostacoli da evitare» -> ostacolo/veicolo fermo al centro: fermarsi dritti; di lato solo con la strada vista libera fino oltre, mai di notte alla cieca.
- 2026-12-24 D082.10: «all'inizio di questo pezzo di video ha mancato uno stop» -> cartello STOP + strada che finisce/incrocio a T = stop anche senza linea vista (di notte).
- 2026-12-24 D082.11: «ha sbagliato di netto la depth ... guarda le distanze» -> distanza di un oggetto fermo che cresce mentre la ruota avanza = misura sbagliata; strada che finisce nel corridoio = ostacolo.
- 24/12 sera (D084): «sistemiamo la visione e depth di asmile prima di tutto. ora. [...] da immagine a attuazione [...] meno di 150 ms - questo è obiettivo. [...] non sbagliamo più le distanze, a bordo dobbiamo fare meglio. molto meglio, da ora.»
- 2026-12-24 D085: 10 frenate nuove v1.2.21: giuste 2-5 e 10, la 6 per ora così; la 1 «non frenare qui» (si toglie prima del deploy); 7-9 «sterzerei per allontanarmi invece di frenare» / «rallenta e sterza ... c'è margine» -> regola nuova: col margine laterale ci si allontana sterzando e rallentando invece di frenare soltanto.
- 2026-12-27 D110 (R136): «adesso non andiamo subito alla 3.3. domani e dopo faccio qualche giro, poi accorpiamo qualche uscita e vediamo qualcosa in più e poi deployamo» -> nessun pacchetto nuovo dopo ogni giro: le correzioni si accumulano in agents/rapporti/proposta_prossima_versione.md e la versione si prepara solo sui giri accorpati.
- 2026-12-27 D111 (R137): «uomo morto lo voglio togliere. per questa app e versione che uso solo io è ok. importante è che 001 si accoppi solo con me che ho messo il numero nell'app» -> PILOTA senza dito sullo schermo; la protezione vera è l'abbinamento: un solo telefono (quello col codice di Daniele) può comandare; collegamento perso = fermata dolce come D104.
- 2026-12-27 R138: «c'è un agente che al primo giro di valutazione capisce se il giro merita di essere segmentato o no? come prima, da migliorare. così quando arrivano i video dei logger siamo pronti per il training del decision model» -> prima di segmentare si giudica il valore del giro (valore_giro.py dopo filtro_fermi, maestro); una manovra di Daniele non si scarta mai; deve reggere anche i video dei logger (dati per il decisore D043).
- 2026-12-28 D112 (R139): «per la pilota: usa solo i primari di sensori: se non ci sono non pilota. velocità max 7km/h» -> PILOTA solo con primari freschi, 7 km/h, nel pacchetto 1.3.3
- 2026-12-28 D113 (R140): «pilota azionerà il motore quando lo monteremo ... pedalata assistita su 001: bafang bbs02 via vesc uart» -> motore solo col vai; destinazione autonoma = TODO; BBS02 su secondo UART
- 2026-12-28 D114 (R141-R142): «accelerazione ridicola, la possiamo fare più forte ... 3 codici diversi da testare a banco» + «dev'esserci un contro che mette in dubbio come si possa simulare il torque solo da cadenza» -> livelli piu' forti misurati con l'encoder ruota; A/B/C a banco; lente fissa nel critico-attuazione (generatore)
