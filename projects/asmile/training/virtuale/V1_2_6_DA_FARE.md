# Asmile v1.2.6 — da fare (Daniele 14/12 sera: «marca giù, più le altre correzioni che facciamo per domani»)

La v1.2.5 si chiude così com'è (deploy). Nella v1.2.6, con tutte le prove obbligatorie (durata, integrazione, rigioco per regola e tratto, sicurezza):

1. **Catena veloce (D023, D024):** togliere il vecchio avoid dal ciclo di Asmile (~58 ms); stereo del fotogramma dopo in parallelo alle regole (8-9 decisioni/s); stereo a 3 thread se non disturba i servizi del freno; regole più veloci (numpy); stereo solo nella fascia del corridoio solo dopo l'esame del metro. Obiettivo: azionamento MAX 0,2 s dopo il fotogramma (misurato nel registro di ogni richiesta). Rapporto: agents/ricerche/bordo_snello/catena_veloce_20261214.md.
2. **Servizi del freno con i nomi nuovi (D019):** brake elector (oggi "arbitro"), avoid collision + avoid collision backup, speedlimiter separato (20 km/h, velocità encoder + riserva); con due richieste vince la frenata più forte.
3. **Stop a terra (D021):** maestro autonomo sugli stop (etichette corrette: scritta STOP, zebrature, cartello, mappa, comportamento di Daniele) + testa separata stop riallenata in automatico quando cresce il set, entra solo senza falsi stop davanti. Rapporto: agents/ricerche/bordo_snello/stop_maestro_autonomo_20261214.md (in corso).
4. **Dalle risposte di Daniele ancora aperte (pagina ultimi5 del giro 14/12):** le 4 sterzate col passaggio libero a destra (14:33:50, 14:34:16, 14:34:41, 14:34:50); il 9000 (spazio di frenata con più margine in curva?); 9005/9006 con lo zero 7680.
5. **Dopo il primo giro con la v1.2.5:** leggere registro del carico, ritardo per richiesta (max), passaggi alla riserva del freno in marcia (= 0), pre-carica (quante volte, quanto guadagna), on-check e promozione a buona, buzzer (si sente?), memoria del backup sul Pi, zero sterzo in marcia (7680?).
6. **Controllo di partenza nella schermata di firma:** mostrare anche i BLOCK aperti (fonderia D2).
7. **Fonderia aperti:** cambio password dei Pi (D8) diversa per unità e solo chiave, riallineare il repo del Pi.

## Per la v1.2.7 (Daniele 14/12 sera, dopo il deploy della 1.2.6)
- **Il deploy NON deve mai rilasciare il freno**: oggi il riavvio del brake elector porta il servo a 0 (porta_a_zero) prima che il master lo riparcheggi a 50 gradi. Il freno di stazionamento deve restare tirato per tutto il deploy.
- Bip di prova di Asmile nel deploy (il comando di prova fallisce: `ASMILE_BUZZER_PIN=4` passato come comando).
- Divisione dello speedlimiter in servizio a parte (D019), rinomina dei pacchetti Python interni se utile.
- Scaricatore dei logger: riconoscere da solo le sessioni con bici ferma (IMU immobile) e cancellarle da Mac e scheda (Daniele 14/12: «dovresti accorgerti»).

### Sterzo v1.2.7 (D027 + D029, Daniele 15/12)
- [x] (Mac 15/12) Tetto 35 A di fase: a 35 A rilascio immediato, ripresa dopo 0,2 s se il bisogno resta.
- [x] (Mac 15/12) Ampiezza attiva max 8 gradi (era 6), controllo che il verso sia sempre giusto prima di attivare (i 5 "scatti" da ~1 grado all'avvio non contano come verso sbagliato).
- [x] (Mac 15/12) Togliere TIMEOUT_CORSA_S = 2 s fisso: correzione rapida per i muri; in curva ampia la corsa dura quanto la curva.
- [x] (Mac 15/12) Controllo di posizione al target (arriva, molla), modello dell'attuatore dalle 59 corse (gradi/s per A, tempo morto).
- [x] (Mac 15/12, confronto con Daniele ancora da fare) OMBRA larga: fino a 40 gradi, tempo illimitato in curva, registrata accanto al comando vero e confrontata con lo sterzo di Daniele.
- [x] (Mac 15/12) Rilascio morbido e comando senza gradini (il "clac"). Rapporto: training/virtuale/sterzo_v1_2_7.md; modello: modello_attuatore_sterzo_001.md. Da provare alla bici con Daniele.

### Pausa dei sensori ogni ~31 s (causa verificata 15/12 sui registri del giro 14/12 18:13)
- Causa: sensor_hub fa flush+fsync ogni 50 righe DENTRO il ciclo a 50 Hz; ogni ~31,2 s il kernel scarica sulla SD i ~30 s di video tenuti in RAM e il fsync aspetta (0,1-0,6 s). I buchi cadono sempre subito dopo la riga del fsync (17 su 17).
- Asmile va in ombra dopo 0,25 s di hub fermo e torna a comandare solo dopo 1,0 s di dati freschi -> muto ~1,2 s (caso della signora 18:21:50).
- Nella seconda metà del giro Asmile è muto 0,5-0,8 s ogni ~31 s anche senza buco dell'hub: anche il suo ciclo si blocca sulla SD (da trovare).
- [ ] v1.2.7: scritture su SD in thread a parte (sensor_hub e Asmile), riammissione ~0,2 s, kernel con scritture piccole e continue.
- [ ] v1.2.7: tempi fotogramma -> comando accorciati (obiettivo D023 0,2 s), misurati prima/dopo per tratto.
- [ ] v1.2.7: stacco del motore dello sterzo morbido (niente "clac"), movimento fluido (Daniele 15/12).
- [ ] **D030 (Daniele 15/12, OBBLIGATORIO per la v1.2.7): zero I/O su SD nei processi di guida**; scrittore separato a bassa priorità; prova con/senza carico di scrittura: differenza < 1 ms per ciclo, zero fotogrammi persi; poi sul Pi; poi repo e HF in pari con la v1.2.7.
- [ ] **DOPO D030 (Daniele 15/12): limare i tempi foto -> comando il più possibile.** Base giro 14/12 18:13: foto->decisione 178 ms, regole 48, lettura freno 9, foto->primo comando servo 241 (p95 286), foto->morso ~1 s (p95 1,8). v1.2.7: ~205 ms. Prossimi: distanza stereo (106 ms), regole (44 ms), depth del fotogramma dopo in parallelo, pre-carica (proposte a/b/c in v1_2_7_pausa_e_ritardi.md §4, decide Daniele).

### STATO v1.2.7 a fine sessione (15/12, limite d'uso raggiunto)
- FATTO sul Mac (albero privato pi/autonomous/proposte/asmile_v1_2_7/): sterzo D027/D029 (35 A, 8 gradi, niente 2 s, stacco morbido, ombra 40 gradi); D030 scrittura fuori dai processi di guida + core + interruttori in /run (audit senza BLOCK); distanza stereo veloce (-47%, decisioni identiche); regole/filtri D028 (18/18 prove).
- FERMATI A META' (da rilanciare): (1) correzioni D031 (E4 col moto vero 9952, frenata proporzionale 9953, sterzo nel corridoio 9950, pre-carica a+b) su regole_asmile.py/asmile_nuovo.py; (2) deploy v1.2.7: ~/asmile_sicurezza_privata/deploy_v1_2_7_001.sh + on-check con D030 + freno MAI rilasciato al deploy + bip + prove a secco, catena intera, durata 20 min + PREPARA_v1_2_7.md.
- POI: rigioco del giro 14/12 18:13 (video in riscarico da TeraBox), firma, deploy, prova D030 e distanza sul Pi, repo e HF in pari con la v1.2.7, limare ancora i tempi (regole 44 ms).
- [ ] D032: valutare dopo il giro v1.2.7 la ridondanza di avoid collision (backup) e se serve una ridondanza per lo sterzo (Daniele 15/12).
- [ ] **D033 (v1.2.8):** tutti i controlli dell'on-check dentro il deploy (da fermo, master OFF, freno tenuto) e promozione a fine deploy; all'ON si parte subito (Daniele 15/12).
- [ ] **D033 integrazione (v1.2.8):** controllo all'ON < 1 s che non ferma la partenza: servo freno risponde, VESC risponde a corrente zero, AMT22 legge; se no buzzer + freno e sterzo di Asmile rilasciati.
- [ ] **D034 APERTA (Daniele 16/12):** decidere cosa fa Asmile se all'ON o in marcia un attuatore (servo freno, VESC sterzo, AMT22) non risponde: non si può contare sul 'guida come una bici normale'.
- [ ] **TODO PRODUZIONE (D036, Daniele 16/12):** pre-carica del freno che si corregge da sola: il maestro rilegge sensori, frenate e comandi di ogni guida, stima il contatto delle pastiglie e prepara un piccolo pacchetto firmato che aggiorna SOLO freno.precarica_deg.
- [ ] **D037 (v1.2.8):** sterzo che tiene meglio la distanza dai lati; buzzer al massimo per tutta la durata di ogni comando di sterzo al VESC, zitto altrimenti.

### v1.2.8 (Daniele 16/12: un solo deploy dopo il maestro)
- Base = la v1.2.7 corretta del 16/12, non firmata (tenuta da parte): io_stat, limiter con errori ripetuti -> backup, contatto 24 ritirato + pre-carica 24 gradi (D036), avvio a freddo senza cicli, on-check senza falsi allarmi (overlay in RAM, memfd, lgpio), giudizio "freno tenuto" >= 46. Albero privato pi/autonomous/proposte/asmile_v1_2_8/ (copia).
- In più: D037 (buzzer durante lo sterzo, distanza dai lati) + correzioni del maestro dal giro 16/12 10:29 (stop, persona vicina, spigolo).
- Cancelli D035 prima della firma.
- [ ] **D040 (maestro):** ombra dello sterzo dalla strada vista (non dal giroscopio/encoder); confronto con le curve di Daniele; oltre 8 gradi attivi solo se coincide.

### DOMANI (Daniele 16/12 sera)
- **Encoder sterzo scivolato di ~16 gradi alle 17:04** (a manubrio dritto legge 6006, centro segnato 7680): controllare fissaggio encoder/cinghia con Daniele, poi rifare il centro (manubrio dritto) e i finecorsa spostati della stessa quantità; nuova epoca in config/epoche_sterzo_001.json.
- **v1.2.8c pronta e firmata** (~/asmile_rilasci/asmile-v1.2.8c, cancelli verdi, buzzer provato sul Pi): dopo gli zeri nuovi va rifatto il pacchetto con l'epoca nuova (gli zeri stanno nel pacchetto) e rifirmato; poi deploy. Togliere /run/asmile/encoder_saltato solo dopo gli zeri nuovi (o riavvio del Pi da parte di Daniele).
- **v1.2.9:** se l'encoder sterzo scivola in marcia, lo sterzo non va in ombra: ricalcola lo zero da giroscopio + camera quando si va dritto e continua a sterzare (Daniele 16/12: «doveva proseguire senza encoder, da visione e altro»).
- **Domani (Daniele 16/12):** AS5048A con magnete letto dal VESC + AMT22 attuale = gradi del piantone -> doppio controllo incrociato motore/sterzo. Scheda: projects/asmile/hw/sterzo/cablaggio_as5048a_vesc.pdf. Da decidere alla bici: magnete sull'albero MOTORE (il VESC lo usa per le fasi) o sulla riduzione (solo controllo, motore a hall/sensorless).
- **v1.2.8c:** dentro anche lo zero dello sterzo ricalcolato in marcia (giroscopio + camera nei tratti dritti) invece dell'ombra (in lavorazione).

### STATO 17/12 sera (limite d'uso: riprende il 21/12 alle 2)
- FATTO: VESC sterzo pilota il motore con l'AS5048A (offset 73,63, rapporto 7, verso normale), backup prima/dopo; AMT22 sotto il piantone 1:1, epoca nuova centro 12800 DX 15096 SX 10561 (anche nell'albero v1.2.8).
- DA FARE per la prossima versione (v1.2.8d/v1.2.9): pacchetto con epoca nuova + /data/steering_limits aggiornato dal deploy + rapporto 1:1 nello sterzo (controllare ogni uso di rapporto_encoder_manubrio / 2.25 nel codice) + prova del controllo di posizione con il motore a encoder (Daniele alla bici); poi riattivare /data/asmile_sterzo_ok (ora .pausa_encoder_20261217). L'agente "sterzo encoder motore D041" si è fermato per il limite settimanale: riprenderlo (SendMessage) dopo il 21/12.
- v1.2.8c firmata ma NON installata (zeri vecchi): va rifatta con l'epoca nuova.

### INTERFACCIA SU CELLULARE (Daniele 18/12: «dobbiamo trovare un modo di segnalare gli errori a bordo ... interfaccia su cell, dove poi pilotiamo anche il motore della pedalata», forse settimana prossima)
- [ ] App/pagina sul cellulare di Daniele collegata a #001: stato in tempo reale (versione attiva, freno/sterzo attivi o in ombra, sonde, encoder, VESC, batteria), ERRORI a bordo con il perche' (es. "sonda motore staccata: sterzo fermo"), storico del giro.
- [ ] Comandi dal cellulare per il motore della pedalata (VESC + Bafang, livelli di assistenza): solo comandi non di sicurezza; freno e sterzo restano fuori dal cellulare.
- [ ] Nel frattempo (prossima versione): suono apposta per "sonda motore staccata/caldo" e per "sterzo fermo per errore", diverso da quelli esistenti (i suoni che ci sono NON si toccano).
- Da decidere con Daniele: collegamento (Bluetooth LE diretto dal Pi o Wi-Fi/hotspot), solo lettura all'inizio. Sicurezza: niente porta aperta senza autenticazione (fonderia D8).
- [ ] PASSO DELLA WEB APP (Daniele 18/12: «telecomandare asmile per farti venire a prendere ... solo come telecomandata e con la visione dalle cam sul cell. tutto qui»): #001 TELECOMANDATA dal cellulare (avanti/sterzo/stop dati da Daniele) con il video delle camere sul cellulare; Asmile resta sopra con freno ed evitamento delle collisioni (vince la frenata). Niente guida da sola verso un punto. Prima in aree private, a passo d'uomo, stop sempre sul cellulare, collegamento perso = si ferma. Serve il motore della pedalata comandato.

### PIANO STERZO CON AMT22 SUL PIANTONE (deciso 17/12 sera, da fare alla ripresa)
Trasmissione (Daniele 17/12): motore (AS5048A sull'albero) -> riduttore 1:5 -> cinghia 20:45 (x2,25) -> piantone (AMT22 diretto, 1:1). Motore:piantone = 11,25.
Il loop dello sterzo (sterzo_fluido_001_1a5.py + sterzo_loop_001.py + sterzo_asmile.py) è tarato in passi dell'AMT22 sulla 1:5 (x2,25 rispetto al manubrio): vel 45, kp/kd, WRONG_COUNTS 102, EREV = 16384/35, finecorsa a 910 passi dal salto, soglie "/ 2.25".
Via SICURA (niente ritaratura alla cieca): un ADATTATORE unico all'ingresso: passi_virtuali = 8192 + (raw - centro_epoca) * 2.25 / rapporto_epoca, e lo stesso per finecorsa e target; con l'epoca 1:1 il loop vede gli stessi numeri di prima (fisica identica: 1 passo virtuale = 1 passo della 1:5). Prove: (1) rigioco dei giri vecchi con l'epoca 2,25: comandi identici bit per bit; (2) VESC finto con AMT22 1:1: stesse corse in gradi di manubrio; (3) pyflakes, test sterzo/buzzer/zero in marcia verdi. Ripple per giro elettrico (EREV) probabilmente inutile ora che il VESC va a encoder: lasciarlo, misurare al banco, togliere solo se serve.
Poi BANCO con Daniele (manubrio libero, master OFF, suo "vai"): passi ±3, ±8 gradi, ritorno al centro, rilascio a 35 A tenendo il manubrio, controllo incrociato angolo motore / 11,25 contro AMT22. Poi pacchetto (epoca nuova + /data/steering_limits dal deploy + riattivare /data/asmile_sterzo_ok) -> firma -> deploy.
- **17/12 sera FATTO sul Mac (albero v1.2.8, privato):** adattatore encoder_virtuale.py (passi letti -> passi della 1:5, centro 8192; con l'epoca 1:1 il controllo vede gli stessi numeri per lo stesso manubrio), rd_enc()/limiti() di sterzo_fluido_001_1a5.py lo usano; zero in marcia coerente (centro grezzo, offset convertito); sorgente "amt22_piantone_1to1" in sterzo_calib; limiti nuovi nel pacchetto (fleet/001/data nel ramo v1.2.8). Test: sterzo/buzzer/zero in marcia 39 passati, controllo sterzo 22/22, regole 54/54, nuovo test_encoder_virtuale 5/5, pyflakes 0.
- **Banco:** ~/asmile_sicurezza_privata/banco_sterzo_d041.sh <gradi> [imax] [vel]: copia lo sterzo nuovo in /tmp sul Pi e lancia lo script provato "vai" (kp 0,4 kd 0,12) senza installare niente. Ordine: +1 a 5 A (verso), +3, -3, +8, -8, 0 a 10 A; poi tieni il manubrio per il rilascio. Se il verso è sbagliato lo script si ferma da solo (VERSO SBAGLIATO).

### Maestro — stile di guida anche da logger02 (Daniele 17/12 sera)
Daniele: «da queste situazioni però non impari lo stile di guida per asmile con il maestro». Giusto: le situazioni di logger02 sono solo scena.
- [ ] Agganciare l'IMU di logger02 (sensors_*.csv, stesso orologio t_us dei fotogrammi) a ogni episodio: reazione di Daniele = rallenta/frena (decelerazione), curva (giroscopio z), si ferma (vibrazioni a zero). Episodi con reazione = candidati per lo stile, non più solo scena.
- [ ] Velocità: oggi niente ruota BLE nei giri di logger02 → stima solo dalla vibrazione/IMU (grezza). Per lo stile vero (a che distanza frena, quanto rallenta vicino alle Persone) restano i giri di #001 finché logger02 non ha ruota + calib validata (calib_logger02.json manca, c'è solo il candidato).
- [ ] Sessioni serali in officina (17/12 19:08, 19:52, 20:23, 20:47): controllare che il filtro dei fermi le tolga da solo; se no, in .non_salvare_logger02.
