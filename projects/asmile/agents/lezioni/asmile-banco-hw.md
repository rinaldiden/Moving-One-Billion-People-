# Lezioni di asmile-banco-hw

Scritte da palla.py dai VETO dei contro-agenti. Leggile prima di ogni lavoro.

- 2026-11-09 **VETO** di asmile-banco-critico su `agents/rapporti/protocollo_sterzo_freno_001.md`: VETO parziale: A/B/D ok con correzioni, C no. 1) vesc_return_centro_001: i_motor letto con query_tach 150 ms DOPO stop() -> legge ~0, il limite imax non scatta mai; se t e' None (VESC muto) il controllo e' saltato: leggere corrente DURANTE l'impulso e abortire se t None. 2) manca check salto encoder (|delta|>200 count per passo = abort) e bici ferma (/tmp/encoder_wheel=0, altrimenti rifiuta). 3) fermare power_steering/altri che usano la UART VESC prima del test (conflitto) e scriverlo nel pre-test. 4) MCCONF: layout a memoria non basta: prima COMM_FW_VERSION e rifiuto se non 5.2 (loggare), controllare signature e lunghezza blob = backup; ripristina deve controllare stessa signature/lunghezza; round-trip float e' test debole. Alternativa piu' sicura: Daniele abbassa i limiti con VESC Tool (versione giusta, backup XML) e lo script resta solo 'leggi'. Non scrivere mcconf da script finche' leggi non e' validato con VESC Tool. 5) power_steering MAX_CURRENT=15 va portato a 5 A (con vai, modifica codice) prima di abilitarlo. 6) Freno D: gradini 0->15->30 ok, aggiungere abort se servo_ma alto con deg fermo; grep BRAKE_*ANGLE da fare su #001 a Pi acceso (NON VERIFICATO). Ripresentare dopo le correzioni 1-3.
  - 2026-11-09 risolto: PASSA di asmile-banco-critico dopo 1 veto. Riletti protocollo+script: i 6 punti corretti nel codice (corrente durante impulso con stop se manca, salto encoder>200, bici ferma, fuser UART, MCCONF solo lettura+FW5.2+signature/lunghezza+VESC Tool

## 2026-11-09 — sterzo #001: prime prove motore
- Duty 0.03 (valore di asmile2) su #001 = ~600 deg/s al manubrio e verso opposto: MAI copiare duty/segno da asmile2.
  Su #001 corrente POSITIVA fa SCENDERE l'encoder sterzo (verso SX).
- Lento si fa in CORRENTE regolata sull'encoder (sterzo_vel_001.py): stacco ~5-9 A, in moto 7-10 A; velocità obiettivo
  dai log di guida reale di Daniele (media 14 deg/s -> 10).
- Lettura GET_VALUES con attesa fissa = 90 ms di loop: leggere il frame esatto (8 ms).
- Scatti residui = hall a gradini (79 count encoder per passo tach, foc_hall_interp_erpm 500 > 20-150 ERPM di lavoro):
  si sistema nel VESC, non nel Pi.
- Controllo di stallo: tarato sul tetto deciso da Daniele (30 A), non 5 A, altrimenti ferma prove valide.

## 2026-11-09 17:30 — "stai facendo disastri: invece che muoversi martella e vibra" (Daniele)
- La metrica di regolarità guardava solo le prove riuscite: le prove fermate da "corrente 27 A" (oscillazione violenta
  ±25 A, verso SX) restavano fuori o contavano poco -> ho scelto KD 0.75 che in metà prove martellava. Ogni prova
  interrotta (corrente, verso sbagliato, superato) = configurazione BOCCIATA, non scartata dalla media.
- Prima di una serie automatica sul motore: max 2 prove per configurazione nuova e STOP alla prima prova violenta.
- KD alto amplifica il rumore della velocità stimata: oltre 0.5 serve un filtro velocità migliore, non più guadagno.
- pkill -f dentro ssh uccide anche la sessione ssh (il pattern è nella riga di comando).

## 2026-11-09 19:05 — coppia bassa sullo sterzo #001 (Daniele: "non sterza", "il vesc non mente")
- Probabile colpa mia: ho abbassato foc_hall_interp_erpm 500 -> 20 per la fluidità. Codice bldc 5.02 (mcpwm_foc.c ~3978):
  sotto quella soglia il VESC usa l'hall più vicino; sopra INTERPOLA, e il commento avverte "might get stuck at 60
  degrees off if a direction change happens". Con manubrio trattenuto/stick-slip (ERPM -74..+129 rumorosi) l'angolo può
  stare fino a 60° fuori -> Iq dichiarata 45 A ma coppia vera molto minore (cos 60° = 0.5 o peggio). Tutte le prove di
  resistenza (15/20/30/45 A) sono state fatte DOPO il cambio. asmile2 aveva 500 e coppia piena con 8-18 A.
- Prossima volta: rimettere 500 (valore di asmile2) e ripetere la resistenza a 30 A. Mai cambiare un parametro FOC
  di commutazione per la fluidità senza ripetere una prova di COPPIA.
- Non accusare l'hardware ("il VESC mente") prima di aver escluso i parametri cambiati da me.

## 2026-11-10 — coppia bassa #001: confrontare Nm/A, non ampere
Rimesso hall_interp 500: coppia invariata (Daniele "niente da fare"). Gli ampere non si confrontano fra unità: conta
1.5 x flux x (giri elettrici per giro di piantone). asmile2 ~0.54 Nm/A, #001 ~0.07 Nm/A (flux 1.32 vs 5.04 mWb, 35 vs ~72 giri el.).
Prima di cambiare parametri VESC per "più coppia", calcola Nm/A dai dati di detection e dal tach/encoder misurato.
Report: agents/rapporti/sterzo_001_vs_asmile2_coppia_20261110.md
- 2026-11-11 SBAGLIATO (26/10): detection FOC (foc_detect_apply_all) fatta col motore attaccato al piantone 1:5: il flux openloop è uscito 1.318 mWb invece di ~5.4 (motore gemello libero: measure_linkage_openloop 5.43). Regola: flux SOLO a motore libero; sulla bici si misurano solo R e L (motore fermo). R/L uguali entro 5% = motori gemelli → si usa il flux del gemello.
- 2026-11-11 SBAGLIATO (10/11): il confronto "0.07 vs 0.26 Nm/A" usava il flux sbagliato della config. Prima di dedurre coppia da un parametro di config, misurarlo.
- 2026-11-11 SBAGLIATO (capo): ho detto che il VESC sul banco USB era quello di #001 perché la config gli somigliava. Il UUID (hw_status) era diverso. Regola: identificare un VESC SEMPRE dal UUID, mai dalla config.
- 2026-11-11 GIUSTO: tabella hall confrontata su scala fw (200 = 360°) cercando permutazione fili + specchio + offset: #001, motore prova e asmile2 coincidono entro 3-5° el. Gli hall non sono la causa.
- 2026-11-11 GIUSTO: R efficace a rotore fermo (handbrake, |V|/|I|) uguale banco (50 mOhm) e bici (47 mOhm a 30 A): a velocità zero niente di elettricamente anomalo. Resta aperta la coppia debole a stallo: prossime prove multimetro DC batteria + bilancia al manubrio.
- 2026-11-11 NOTA: misurare il flux dentro i fermi encoder non serve: a 30°/s di manubrio la bemf è ~0.1 V, sotto l'errore di tensione del VESC.
- 2026-11-11 FATTO: servo freno comandato a mano su richiesta di Daniele (0° → 60° → 0°) con impulso 1.5-3 s poi hi-Z, INA219 per vedere se si muove (picco 150-450 mA = movimento). Mai oltre 60°. Solo con speed_limiter spento (master switch OFF).
- 2026-11-24 GIUSTO (`agents/protocolli/freno_contatto_001_20261124.md`): Script con backend iniettabile e test a secco 7/7 (contatto, nessun contatto, corrente alta, Ctrl-C, tetti, INA muto); riuso Encoder/ServoLgpio/lock del limiter v3; riferimento decel misurato in ogni passo
- 2026-11-24 SBAGLIATO (`agents/protocolli/freno_contatto_001_20261124.md`): Prima versione: loop infinito nel simulatore quando la frenata forte ferma la ruota prima dei 2 s (gradino mai completato, rilancio all'infinito): trovato col test a secco, ora tentativi max 2 + gradino troncato valido da 1,2 s + tetto 40 passi. Limite fisico non aggirabile: 2 m/s2 a 12 km/h su ruota sollevata puo' non essere misurabile
- 2026-11-24 **VETO** di asmile-banco-critico su `agents/protocolli/freno_contatto_001_20261124.md`: Test 7/7 ok ma a secco. Sicurezza fisica ok (tetto 30/50, rilascio 1,5 s, lock, stop corrente, vai). MANCA: 1) sfiora_da_corrente usa ina a pin LIBERO: dai tuoi log 24/11 a pin libero I=27 mA fisso (pwm attivo 52->146 mA da 0 a 15 gradi): servo senza segnale non carica il motore, il criterio e' cieco -> usare ina_pwm (dopo 0,5 s) vs ina_pwm a 1-3 gradi in aria. 2) rif misurato solo PRIMA a 3,3 m/s, i gradini a velocita' piu' bassa: dec dipende da v, delta falsato -> aggiungere rif a 0 gradi anche DOPO ogni passo (o fit dec(v) a 0) e delta alla stessa v. 3) nessuna discesa ne' ripetizione: isteresi non misurata, ogni angolo 1 volta -> dopo la salita scendere 30->0 e ripetere >=2 salite, sfiora=mediana. 4) Ctrl-C sul prompt 'vai' ignorato (handler solo flag): installare handler dopo il vai. 5) NON VERIFICATO che v3 sia l'unita' attiva e che servizio si chiami cosi (hw.py gira in ombra): dare output systemctl prima. Poi ripresentare.
- 2026-11-24 GIUSTO (`agents/protocolli/freno_contatto_001_20261124.md`): Veto 1/3 corretto punto per punto: corrente con PWM attivo, riferimento decel(v) a inizio e fine passata con scarto del rilancio, 2 salite + discesa con mediana e isteresi, Ctrl-C al prompt, sequenza di stop letta dal codice (master senza handler SIGTERM, figlio limiter chiuso da systemd). Test 9/9
- 2026-11-24 SBAGLIATO (`agents/protocolli/freno_contatto_001_20261124.md`): v1 usava la corrente a pin libero (27 mA nei log reali, inutile) e un solo riferimento a 3,3 m/s: dovevo guardare i log di 24/11 prima di scegliere la grandezza da misurare; v1 aveva anche protocollo con un servizio limiter separato che non esiste
  - 2026-11-24 risolto: PASSA di asmile-banco-critico dopo 1 veto. v2: 5 punti chiusi (corrente PWM-attivo vs aria 1-3 gradi, rif decel(v) inizio+fine passata, 2 salite+discesa con mediana/isteresi, Ctrl-C pre-vai senza pin, stop letto dal codice). Test 9/9 rifatti O
- 2026-12-09 GIUSTO: fotografia golden PRIMA di toccare sterzo_calib: le epoche vecchie verificate identiche al bit
- 2026-12-09 GIUSTO: test con bus SPI finto e VESC finta hanno trovato 3 bug prima del Pi (verso dell'impulso invertito, sterzo fermo col salto 16383->0, DEG 0,02197 al posto di 360/16384)
- 2026-12-09 GIUSTO: pinout del Pi verificato sulla documentazione ufficiale e SPI1 gia' attivo su #001: niente config.txt ne' riavvio
- 2026-12-09 GIUSTO: --scala resa obbligatoria sulla 1:5 invece di applicare in silenzio il 5/rapporto che c'era gia'
- 2026-12-09 SBAGLIATO: primo git add con lista in variabile zsh non divisa: niente commit, rifatto con array
- 2026-12-09 SBAGLIATO: la vecchia lettura Pi (amt22_reader) rialzava il CS fra i due byte: mai funzionata, scoperto solo ora
- 2026-12-23 GIUSTO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): Protocollo dalle fonti vere (rapporto 23/12, piano 15, D076/D077, tetto 15); gate F0/F1/F2 legati a V-03 e firma di Daniele; segnalate incoerenze scheda HF (tetto 20, sterzo)
- 2026-12-23 SBAGLIATO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): Niente di verificato sul campo: parametri geometrici e spazio d'arresto sono miei calcoli (proposto, NON VERIFICATO); script di registro non scritto
- 2026-12-23 GIUSTO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): Letti e applicati tutti i punti dei due verdetti, tabella correzione->dove
- 2026-12-23 SBAGLIATO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): v1: conti d'arresto a 4 km/h sbagliati, cordino a terra, S2 geometricamente impossibile, 8 km/h ammessi senza V-01, scheda con ~200 ms: non avevo rifatto i tempi di S2 ne' il cono; da ora ogni scenario col trigger calcolato e l'allestimento valutato per rischio fisico
- 2026-12-23 **VETO** di asmile-sicurezza-redteam su `fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`: Passate comandate: VETO. TIENI: struttura, lista chiusa, ombra v1.2.14. CORREGGI: battito fresco e dell'attuatore (kill sul mock), prove D076 5 casi, ripetere #4/#7 tra passate, controllo a cono+1,4 s, niente riarmo. Dettaglio in VERDETTO_redteam_demo_v2.md
  - 2026-12-23 risolto: PASSA di asmile-banco-critico dopo 2 veto. v2: conti d'arresto 4/5/6 km/h e S2 (trigger 8/10/12) giusti; senza indicatore solo ombra = abbastanza. CORREGGI A: cono sulla sola richiesta lascia il pilota cieco al morso mancato (a=0,37 contatto a
- 2026-12-23 GIUSTO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): Applicati tutti i punti dei due verdetti; ho notato che il controllo cono+1,4 s del red team cade dopo la linea 2 e l'ho dichiarato
- 2026-12-23 SBAGLIATO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): v2: il cono sulla richiesta non copriva il freno che non morde ne' il battito del solo processo; non avevo pensato a riga troncata, /tmp svuotato, valore bloccato: per ogni controllo chiedermi 'puo' essere verde e falso?'
