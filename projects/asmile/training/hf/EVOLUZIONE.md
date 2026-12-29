# Asmile: evoluzione, versione per versione

Questa pagina segue la crescita di Asmile, dalla prima versione reale a oggi:
- cosa è cambiato in ogni versione;
- cosa è successo davvero su strada;
- le decisioni di Daniele che l'hanno guidata (D0xx, registro delle decisioni del progetto).

Ogni versione nuova aggiunge una riga in cima. I dettagli della parte di sicurezza (firma, aggiornamento A/B, riserva del freno,
controlli all'accensione, deploy) restano fuori di proposito.

Legenda:
- **strada** = provata su #001 con Daniele in sella;
- **rigioco** = provata al computer sui giri registrati;
- **ombra** = decide e registra, non comanda.

## In una riga

| data | versione | cosa porta | dove è arrivata |
|---|---|---|---|
| 29/12 sera | **v1.3.4a** | **PILOTA dal telefono** (frecce e FRENA, un solo telefono, video solo con la scheda PILOTA aperta, mai in marcia finché non c'è il banco), **tensione della batteria e camere per il video a bici spenta**, app 0.13, correzioni a mano del 29/12 rese ufficiali (E542, E608, E609); freno, sterzo, regole e percezione della v1.3.3 | **installata su #001 il 29/12 17:39**, attiva dalla prossima accensione; video con camera vera, batteria a bici spenta e prova a ruota alzata ancora da fare |
| 29/12 mattina | **v1.3.3** | correzioni ai giri del 27-28/12: sterzo (richiesta scartata scritta, giudizio del motore), muro fermo fuori corridoio = frenata dolce (E236), paletto tenuto 1,2 s (E256), **varco fra paletti e frenare un po' prima** (D119, D120), sirena e cicalino a volume 50 (E381, D128), semaforo confermato da 3 fotogrammi, **camera che conferma lo sterzo** (E382), **pendenza dall'IMU per le fermate corte** (E375), **rete di segmentazione nuova per gli stop mancati** (E374 v5) | **installata su #001 il 29/12 mattina**, poi assorbita nella v1.3.4a la sera; nessun giro su strada con la v1.3.3 |
| 27/12 pomeriggio | **v1.3.2** | **comparto 8**: voto di ogni frenata dalla decelerazione e controllo dello sterzo (comando, encoder, motore), smorzatore dello sterzo dalla visione, regole dei muri del maestro (D091, D101, D103), suoni come la v1.2 (D107), Bluetooth di sola lettura più chiuso, app 0.10 | **installata su #001 il 27/12 16:11**; giri 27 e 28/12 su strada |
| 27/12 | **v1.3.1** | **corridoio che curva anche senza giroscopio** (encoder sterzo + ruota, D099), **freno con la ruota come primario** (GPS/IMU in disaccordo non abbassano il freno, D094), guardia dell'IMU, sentinella dello stadio 2 (frena se la parte che decide si blocca), riga `st` per il decisore v2 (D089), anello di registrazione senza fotogrammi persi; rete, ciclo e regole della v1.3.0 | **installata su #001 il 27/12 mattina**, attiva dalla prossima accensione; rigioco + banco sul Pi a bici ferma; frenata fino al servo, suoni e prima uscita da provare |
| 25/12 sera | **v1.3.0** | rete stereo piccola **S3n** (metro 1,7% → 1,5%) e **ciclo a due stadi**: dal fotogramma alla richiesta al freno 125-142 → **38-55 ms** a metà dei casi, 207-244 → 85-187 ms nel 99%; regole della v1.2.22 (D088, D090) | **installata su #001 il 25/12 22:34**; strada 26/12 15:42 col giroscopio muto (troppe sterzate e frenate, corrette nella v1.3.1) |
| 25/12 | **v1.2.22** | regole circa **4 volte più veloci** con le **stesse decisioni** della v1.2.21 (D084.2), vecchio avoid tolto da dentro Asmile (D087), regole della v1.2.21 | **installata su #001 il 25/12**, attiva dalla prossima accensione; PASSA di asmile-regressione (al computer) |
| 24/12 sera | v1.2.21 | frenata sullo spazio di frenata alla velocità del momento con un ostacolo ricordato, emergenza subito se la frenata dolce non basta, portoni come muri, fine della strada nel corridoio, correzioni dai muri più piccole sopra 10 km/h (D082, D085) | rigioco; mai installata da sola (entra nella v1.2.22) |
| 24/12 | v1.2.17-v1.2.20b | canale dello sterzo che si riapre, battiti letti ogni 30 ms (D079), zeri dello sterzo rifatti con Daniele, stato in sola lettura per l'app Android | strada 24/12 17:26 (v1.2.18); 1.2.19 e 1.2.20b solo app, guida non toccata |
| 23-24/12 | v1.2.14-v1.2.16 | dopo il ritorno alla v1.2.11 voluto da Daniele (23/12): sterzo, regole, sensori; conferme e battito (D077) | v1.2.14 installata il 23/12 18:50 (giri 23/12 19:06 e 19:11), v1.2.15 e 15b il 24/12 |
| 22/12 sera | **v1.2.13** | durata delle correzioni dai muri come Daniele (muso max 6 gradi), ritorno via dal muro non tolto, frena se la curva la fa lo sterzo di Asmile, STOP in curva preso e niente STOP dallo specchio, sterzo che non si spegne per una sbandata | pronta (rigioco + giro chiuso), firma e giro il 23/12 |
| 21-22/12 | v1.2.12 | correzioni dai muri «più decise» con memoria dei lati, centro fra i muri, angoli fino a 45 gradi sotto 8 km/h, punto di fermata allo STOP | **strada 22/12 16:00: sbagliata** (sterzo troppo lungo, muretto, STOP mancato e falso, sterzo spento) |
| 19/12 sera | **v1.2.11** | sensori mai fermi (il cicalino bloccava il bus dell'IMU), sterzo che arriva all'angolo con velocità scelta da Asmile, più margine dai lati, auto ferma in curva, STOP da più lontano, suono d'emergenza, ombra dello sterzo dalla strada vista (D053) | **su #001** dal 19/12 23:12, primo giro da fare |
| 19/12 | v1.2.10 | verso dell'AMT22 corretto (D049), sterzo fino a 20 gradi a max 20 gradi/s (D047, D051), bip udibile, oggetti bassi (D048) | strada, giro 19/12 18:05 |
| 18-19/12 | v1.2.9 (era la v1.2.8d) | sterzo con encoder sul motore e AMT22 sul piantone (D041) | strada 19/12: sterzo spento dopo 6 s (verso AMT22 al contrario) |
| 16/12 sera | v1.2.8c | buzzer dello sterzo che suona davvero, meno frenate inutili in curva e davanti al muro in fondo alla via | firmata, non installata (sensori sterzo cambiati) |
| 16/12 | **v1.2.8b** | sterzate mai verso il muro, correzioni brevi come Daniele, buzzer scelto da Daniele | **su #001 oggi**, giri 16:37 e 16:42 |
| 16/12 | v1.2.8 | sterzo che arriva all'angolo e lo tiene (35 A), margini dai lati scelti dal maestro, mancati del 10:29 corretti | strada (15:25) |
| 15-16/12 | v1.2.7 | scrittura su SD fuori dalla guida (D030), distanza veloce, sterzo 35 A / 8 gradi, pre-carica 24 gradi | strada (10:29), dopo un primo deploy fallito |
| 14/12 sera | v1.2.6 | corretto il freno che non riceveva le richieste, regole in curva, nomi nuovi dei servizi | strada (18:13) |
| 14/12 | v1.2.5 | frenata in curva nel tempo (D020), sterzo al contrario corretto, pre-carica del freno | rigioco + deploy |
| 14/12 | v1.2.4 | corretto un crash dopo 9 minuti (file aperti), sterzo che leggeva l'interruttore sbagliato | strada (16:38) |
| 14/12 | v1.2.3 | segue chi ti precede, frenata tenuta, encoder dello sterzo controllato dal giroscopio, freno con arbitro e riserva | strada (14:26) |
| 11/12 | v1.2.2 | **primo sterzo comandato** da Asmile (servizio a 400 Hz, tetto 6 gradi) | strada, primo giro comandato |
| 11/12 | v1.2.1 | **primo freno comandato** da Asmile (regole v1.2) | strada |
| 10/12 | v1.2 | segmentazione nuova insegnata dal maestro, stop a terra, regole dalle correzioni di Daniele | ombra |
| 07/12 | v1.1 | una sola fonte per il centro e i finecorsa dello sterzo, per periodo | ombra |
| 06/12 | v1 | prima versione reale fissata: 7 comparti, regole deterministiche | ombra |
| 03/12 | (Asmile a bordo) | Asmile gira sul Pi di #001: camere, distanza, segmentazione, decisioni | ombra |

## Le versioni nel dettaglio

### v1.3.4a: installata il 29/12 sera (attiva dalla prossima accensione)

- **PILOTA (D104, D111, D112, D135-D137).** Comandi e video dal telefono: un solo telefono abbinato, solo le frecce e il tasto FRENA.
  Il video si apre solo con la scheda PILOTA in primo piano e si chiude da solo se si esce dalla scheda, si mette l'app in
  background o si spegne lo schermo. Con il telefono in tasca (sensore di prossimità coperto) i comandi sono ignorati; la prima
  attivazione chiede un tocco tenuto 0,6 s. In marcia il video resta vietato finché non si fa il banco a bici ferma.
  Se il collegamento col telefono cade con la bici in moto, il freno è dolce.
- **Batteria e camere a bici spenta.** La tensione della batteria si legge 1 volta al secondo a bici ferma e la linea torna allo
  sterzo appena si accende (R176, E558). Le camere si accendono a bici spenta solo se la scheda PILOTA le chiede, senza scrivere
  sulla SD (R177, E554).
- **App 0.13**, aggiornamento dall'app via Bluetooth a bici spenta.
- **Correzioni a mano del 29/12 rese ufficiali** (E542, E608, E609).
- **Freno, sterzo, regole, corridoio e percezione: come la v1.3.3.** Rete stereo S3n come dalla v1.3.0.
- **Non provato:** video con una camera vera e p99 della catena col video acceso; batteria a bici spenta sul Pi vero; sensore di
  prossimità e aggiornamento dell'app su un telefono vero; prova a ruota alzata con Daniele; primo giro su strada.

### v1.3.3: installata il 29/12 mattina, assorbita nella v1.3.4a

- **Sterzo.** Una richiesta scartata nella pausa di 0,5 s lascia una riga nel registro, la bici non cambia (E242; la pausa a 0,3 s,
  D123, non è entrata). Il motore non resta «non disponibile» se gira; se è guasto per più di 2 s suona un bip (E244: 28 decisioni
  del 28/12 tornano disponibili).
- **Regole.** Muro o ostacolo fermo fuori dal corridoio = frenata dolce, non emergenza (E236: tolte 2 emergenze false di Daniele,
  0 vere perse). Paletto tenuto 1,2 s invece di 0,6 s (E256). **Varco fra due paletti e frenare un po' prima** (D119, D120, Daniele
  28/12): sul giro del 28/12 51 righe diverse, 2 frenate nuove, 0 emergenze perse.
- **Semaforo confermato**: serve una traccia di almeno 3 fotogrammi per zittire la linea di STOP (il 28/12 prima ne bastava 1 e
  si erano persi 20 cicli di STOP vero).
- **Suoni.** Sirena che sta sopra il bip dello sterzo (E381); bip dello sterzo da volume 10 a 50 (D128).
- **La camera conferma lo sterzo (E382).** Sfasamento dell'imbardata 0,48 → 0,01 s (12 giri, correlazione 0,98): «camera non segue»
  col giroscopio 54 → 1, ombre false senza giroscopio 55 → 2.
- **Fermate corte (E375).** Pendenza dall'IMU a bici ferma: la fermata alla linea di STOP è onorata e non c'è la seconda frenata
  alla ripartenza solo con IMU sana e pendenza almeno -1%; altrimenti come la v1.3.2. 10 692 casi per modo: 0 peggio.
- **Stop mancati recuperati (E374 v5).** Rete di segmentazione nuova con le stesse classi (0 pixel diversi) e un'uscita per la
  linea di stop; sul 28/12 scatta solo sugli stop veri. Sul Pi il tempo mediano sale del 2-3%.
- **Non provato:** p99 sul Pi con tutto acceso, semaforo vero, E375 e E382 su strada, suoni col volume nuovo.

### v1.3.2: installata il 27/12 pomeriggio

- **Comparto 8, verifica delle attuazioni (D095, D096).** Ogni frenata riceve un voto (ok, poca, niente) dalla decelerazione
  misurata; lo sterzo si controlla confrontando comando, encoder del manubrio e motore. Il voto scrive e avvisa, non abbassa mai
  il freno (D094).
- **Smorzatore dello sterzo dalla visione (D100.7).** Può solo far mollare prima una correzione già decisa; sui giri veri 0 smorzi.
- **Vista e muri (D091, D101, D103).** Rigioco 26/12: emergenze 13 → 11, sterzate 71 → 69, gradi massimi 45 → 12,9; 0 vere perse.
- **Suoni come la v1.2 (D107).** Spenti i 4 suoni nati dopo la v1.2; l'avviso resta nel registro e nell'app.
- **App 0.10** e Bluetooth di sola lettura più chiuso.

### v1.3.1: installata il 27/12 mattina (attiva dalla prossima accensione)

- **Cosa è successo il 26/12 (v1.3.0, giro 15:42).** Il giroscopio era muto da più di un giorno senza un avviso. Senza giroscopio il
  corridoio restava dritto anche in curva: i muri della curva finivano davanti, 66 sterzate e 70 frenate. Allo stop della piazza il
  freno è restato a zero per 3,5 s mentre Asmile chiedeva di fermarsi, perché il GPS non era d'accordo con la ruota e l'IMU taceva.
- **Corridoio senza giroscopio (D099, D091).** La curva viene dall'encoder dello sterzo e dalla ruota; il giroscopio è secondario e,
  se manca, Asmile lo scrive e suona. Rigioco del 26/12: frenate 70 → 55, curva non valida 53 → 0; sterzate 66 → 72 ed emergenze
  11 → 13 (le regole che seguono la curva ora lavorano; le 2 emergenze in più vengono dalla vista, non dal corridoio). Col giroscopio
  (24/12): 3 284 decisioni, 1 diversa di 1 cm.
- **Freno con la ruota come primario (D094).** Velocità e decelerazione sempre dall'encoder della ruota; GPS e IMU in disaccordo si
  segnalano e basta. Test coi sensori veri dello stop della piazza: con la v1.3.0 il freno restava a zero, con la v1.3.1 no.
- **Guardia dell'IMU.** Valori impossibili scartati, suono di avviso, il bus dei sensori si prova a sbloccare da solo (solo software).
- **Sentinella dello stadio 2 (D090.1).** Se la parte che decide si blocca o si ferma mentre arrivano i fotogrammi, Asmile suona e
  chiede il freno (dolce o d'emergenza secondo lo spazio). Al banco sul Pi: bloccata vista in 0,35 s, ferma in 0,06 s.
- **Riga `st` (D089).** Tutto quello che le regole hanno visto, a ogni decisione, per allenare il decisore v2. Decisioni identiche;
  non ritarda la richiesta al freno (banco sul Pi, 99% dei casi 108 contro 143 ms).
- **Anello di registrazione.** Sotto carico 117 e 71 fotogrammi persi → 0.
- **Non provato ancora.** Frenata vera fino al servo e catena sentinella → servo, guardia dell'IMU sul bus vero, suoni nuovi sul
  cicalino, il gesto all'interruttore, la prima uscita.
- **Non dentro.** Regole di distanza dai muri (D093, D101) e comparto 8 «verifica delle attuazioni» (D095, D096): nella v1.3.2.

### v1.3.0: installata il 25/12 sera (attiva dalla prossima accensione)

- **Rete stereo piccola S3n (D084, D088).** Distillata dal maestro, 143 M MAC contro 490, stesso ingresso e uscita. Esame del metro
  1,7% → 1,5%; esame con la ruota su 6 giri tenuti fuori meglio fra 2 e 10 m, di giorno e di notte; frenate a vuoto 14,8 → 13,0
  al minuto. Sul Pi fermo, durante l'installazione, 15,5 ms contro 38 della rete di prima.
- **Ciclo a due stadi (D084.2).** La distanza del fotogramma dopo si calcola mentre le regole decidono quello di adesso; velocità,
  sensori e orologio si rileggono freschi quando si decide. La distanza gira a priorità piena e la guida su un core suo.
- **Banco sul Pi con le regole vere** (6 corse alternate, asmile-bordo-misura PASSA): fotogramma → richiesta al freno 125-142 →
  38-55 ms a metà dei casi, 207-244 → 85-187 ms nel 99%; decisioni su 450 fotogrammi 260-301 → 428-443; CPU per core 64-81%
  contro 70-95%.
- **Cosa peggiora (deroga di Daniele, D090).** Sotto 2 m "più lontano del vero" un fotogramma in più per fascia; dallo scatto della
  camera al freno nel 99% 150-227 ms (obiettivo 150). Regole uguali alla v1.2.22.
- **Prossima (v1.3.1).** Se il secondo stadio si blocca, Asmile se ne accorge subito, suona e frena dolce.

### v1.2.22: installata il 25/12 (attiva dalla prossima accensione)

- **Regole più veloci, decisioni uguali (D084.2).** Oggetti, macchie e percentili si calcolano una volta per fotogramma. Sul Mac un passo
  della guida passa da 11,0 a 2,3 ms a metà dei casi e da 19,5 a 5,3 ms nel 99% (giro del 24/12 17:26); le sole regole da 7,5/12,3 a
  2,3/5,2 ms. Su 4 giri veri di #001 (24/12 17:26, 23/12 19:06, 21/12 11:34 e 16:55) frenate, emergenze e sterzate sono **identiche**
  alla v1.2.21, con tolleranza zero. Il controllore asmile-regressione ha dato **PASSA** (solo al computer).
- **Vecchio avoid tolto da dentro Asmile (D087).** Non gira più a ogni fotogramma (Daniele: «è uno zombie»).
- **Regole della v1.2.21 (D082, D085)** dalle risposte di Daniele sul giro del 24/12 17:26 e sulle 10 frenate nuove.
- **Non ancora misurato:** i ms veri sul Pi. Si leggono dal primo giro (stima ~85 ms nel 99%; il tetto di 40 ms non è sicuro).

**Candidati D084 (IN PROVA, non sono nella v1.2.22).**
- Rete stereo piccola **S3n**, distillata dal maestro (143 M MAC contro 490, stesso ingresso e uscita): esame del metro 1,7% → 1,5%;
  esame con la ruota su 6 giri tenuti fuori: meglio in tutte le fasce 0-10 m, di giorno e di notte (giorno 6-10 m: 1,11 → 0,71 m);
  frenate a vuoto 14,8 → 13,0 al minuto. La notte persa dalla prima versione (S3) si è recuperata con notte finta sul solo studente.
- **Ciclo a due stadi**: al banco sul Pi a pieno carico la distanza passa da 93-111 a 30-40 ms a metà dei casi (~3 volte più veloce),
  dal fotogramma alla decisione da 238-295 a 112-142 ms nel 99%.
- Entrano a bordo solo dopo il PASSA dei loro critici e un giro vero.

### v1.2.13: pronta il 22/12 sera (non ancora su strada)

Dalle 8 risposte di Daniele sul video del giro v1.2.12 e dal confronto v1.2.11 / v1.2.12 sullo stesso giro (D075).
- **Durata.** La correzione dura quanto serve a spostarsi dei metri chiesti, poi raddrizza (D074.1); il muso non gira oltre 6 gradi
  (D075.10, trovato con la prima prova a giro chiuso). Muro oltre il bordo bici sul giro del 22/12: 28 → 9 (Daniele 9).
- **Muri.** Corregge solo se un muro si avvicina, poco; dritti fra due muri niente (Daniele: «il centro non vuol dire continua a
  sterzare per tenermi in centro. vuol dire che non devo passare troppo vicino ai muri»). Il ritorno via da un muro già vicino non lo
  toglie più un muro ricordato dall'altro lato. Le distanze dai muri non si abbassano (D075.9: «asmile meglio più distante»).
- **Muretto.** Se la curva la sta facendo lo sterzo di Asmile e il muro è entro 3,6 m, frena e sterza (D075.3).
- **Auto ferme lontane.** Prima rallenta, frena più vicino se restano nel corridoio (D075.4).
- **STOP.** Linea presa anche in curva (misurata sull'arco, D075.5); uno specchio non è più un cartello STOP (D075.6); fermi da soli
  entro 2 m dalla linea = fermata fatta (D075.8).
- **Sterzo spento.** In sbandata il controllo encoder-giroscopio non giudica; dopo un falso allarme lo sterzo torna da solo (D075.7).
- **Provato e scartato:** togliere del tutto la memoria dei muri e il centro (rimetteva il ping-pong sui giri del 21/12, 0 → 5-9 serie).

### v1.2.12: su strada il 22/12 16:00 (sbagliata)

- Cosa è successo: sterzate tenute 2-3 s su una misura del muro ricordata (la v1.2.11 mollava in 0,3 s), ping-pong nei vicoli, bici
  girata di 55-60 gradi verso un muretto e correzione di ritorno tolta da una «via stretta» fatta col muro ricordato; linea di STOP in
  curva non vista; STOP falso da uno specchio (bici ferma in strada); sterzo spento da un falso allarme durante una sbandata.
- Perché: la v1.2.12 = regole della v1.2.11 + uno strato nuovo per i muri, provato solo a giro aperto e senza confronto con la v1.2.11
  sullo stesso giro. Ha rimesso un errore corretto il 16/12 (v1.2.8b). Da allora ogni versione nuova deve non tenere né cambiare lato più
  della precedente sullo stesso giro vero, e passare la prova a giro chiuso.


### v1.2.11: su #001 dal 19/12 23:12

Dal giro della v1.2.10 del 19/12 18:05 (notte, porfido bagnato). Tutti i numeri sono **rigioco** sui giri veri, notte e giorno.

**Sensori mai fermi (D052).** Ogni suono del cicalino disturbava il bus dei sensori e il registro dei sensori si fermava per 1 s
(14 buchi su 14 con un suono in corso; al banco 6 blocchi su 12 suoni, 0 in silenzio). Ora i sensori si leggono a parte e la riga
esce sempre ogni 20 ms; un blocco del bus dura al massimo ~0,1 s invece di 1 s. Il sensore di corrente del freno lo legge un solo
programma (D054).

**Sterzo che arriva (D051, D052).**
- Asmile sceglie la velocità della sterzata, fra 6 e 20 gradi/s (il tetto resta duro).
- La corsa tiene finché il manubrio arriva: gradi fatti 3,1 → 6,3 su 6,5 chiesti (simulato).
- Il «verso sbagliato» si giudica solo dopo che il motore si è mosso: stop falsi 8 → 1.
- Più margine dai lati: Jeep corretta 0,3 s prima fino a 12 gradi (prima 7,3); pilastro fino a 11,7 (prima 6,1).

**Regole.**
- Auto ferma che resta nel corridoio curvo (D020): rallenta da 14,2 m (prima niente).
- STOP: «rallenta» dolce da 9-11 m, nessun falso stop.
- Pre-carica del freno a 20 gradi e solo con un ostacolo vero: di notte 66 → 41 % del tempo in marcia.
- Suono nuovo all'inizio di ogni frenata d'emergenza.

**Ombra dello sterzo dalla strada vista (D053).** L'angolo viene solo dalle camere, prima che Daniele giri: stesso verso del
manubrio 61 % di notte, 77 % di giorno, anticipo fino a 0,5 s. Non basta ancora per comandare.

**Non entrato.** Furgone fermo di lato (la distanza del bordo è sbagliata), cordolo di sbieco di notte (le camere non lo vedono),
linea dello STOP in piazza ancora sbagliata di ~1,6 m.

### v1.2.10 (19/12)

- Verso dell'AMT22 corretto (D049): sterzo vivo per tutto il giro, 78 corse, 63 finite bene, sempre dal lato giusto.
- Sterzo fino a **20 gradi**, al massimo 20 gradi/s (D047, D051); bip a ogni sterzata.
- Oggetti bassi sulla strada (D048). Zero righe di emergenza del freno (v1.2.9: 556).
- Mancati del giro 18:05 (notte): uno STOP in piazza preso tardi, un furgone fermo preso tardi, un cordolo non visto, un'auto
  ferma in curva non frenata. Correzioni nella v1.2.11.

### v1.2.9 (18/12)

Era la v1.2.8d. Su strada il 19/12 lo sterzo si è spento dopo 6 s: l'AMT22 rimontato sotto il piantone saliva dalla parte
opposta a quella scritta, e il controllo incrociato col giroscopio ha spento lo sterzo. Corretto nella v1.2.10.

### v1.2.8d: in preparazione (17-18/12)

**Hardware dello sterzo (D041).**
- Un encoder AS5048A sull'albero del motore pilota il motore: FOC a encoder al posto dei sensori hall, con un moto più fluido.
- Rilevazione nel VESC:
  - offset 73,63, rapporto 7, verso normale;
  - backup della configurazione prima e dopo;
  - motore sano (R 29 mΩ, L 17 µH).
- L'AMT22 è passato sotto il piantone, 1:1 col manubrio: centro, finecorsa a +50,4 e -49,2 gradi, controllo incrociato col
  motore (11,25 giri di motore per giro di manubrio).

**Software.**
- Un solo adattatore all'ingresso riporta la lettura nuova nei numeri con cui lo sterzo è stato tarato e provato su strada.
  Fisica identica, niente ritaratura alla cieca.
- Lo zero dello sterzo si ricalcola in marcia:
  - se l'encoder scivola, lo sterzo va in ombra;
  - poi cerca due tratti dritti concordi e riprende;
  - nel rigioco del giro 16/12 17:00 lo zero nuovo era a 0,16 gradi da quello vero, confermato 22 s dopo il salto.

**Prossimi passi.**
- Banco con Daniele alla bici:
  - verso;
  - passi di ±3 e ±8 gradi;
  - rilascio a 35 A;
  - controllo incrociato.
- Poi firma e deploy.

### v1.2.8c: firmata, non installata (16/12 sera)

**Buzzer dello sterzo.**
- Sul Pi si è misurato che il pin non si muoveva mai (0 campioni alti su 88): il suono partiva senza prima "prendere" il pin.
- Ora suona nello stesso ciclo in cui Asmile chiede la correzione e tace quando smette.
- Gli altri suoni sono identici.

**Meno frenate inutili.**
- Muro davanti in curva (B3): oltre 3,2 m rallenta, e frena solo se il muro resta nel percorso curvo e si avvicina.
- Muro in fondo alla via (O1): fra 4 e 8 m rallenta soltanto.

**Rigioco di 5 giri.**
- Nessuna frenata vera persa, nessuna frenata nuova.
- Sterzate verso il muro: 0.

**Non installata.** Il 17/12 sono cambiati i sensori dello sterzo, quindi entra nella v1.2.8d.

### v1.2.8b: su #001 (16/12)

**Cosa cambia.**
- Direzione: le correzioni dall'altro lato vincono subito e lo sterzo non va mai verso un lato sotto il margine minimo.
  - Nel rigioco, correzioni verso il muro: 6 → 0, 4 → 0, 2 → 0.
- Durata come Daniele: mediana da 0,57 s a 0,30-0,37 s.
- Buzzer di sterzo: 1600 Hz, duty 3, 90/30 ms, scelto da Daniele.

**Su strada (16:37 e 16:42).**
- Sterzo:
  - 44 corse, mai dalla parte sbagliata;
  - il buzzer non suonava (corretto nella v1.2.8c).
- Frenate prese:
  - due stop;
  - una persona davanti;
  - una fioriera;
  - un paletto;
  - un muro a 2,1 m nell'angolo stretto e uno a 1,2 m in curva;
  - una bici davanti.
- Frenate di troppo in curva e davanti al muro in fondo alla via.
- Il controllo all'accensione l'ha promossa a versione buona.

### v1.2.8 (16/12)

**Sterzo (D038).**
- Arriva all'angolo chiesto e lo tiene.
- Rilascio per forza solo a 35 A.
- Niente falso "verso sbagliato" né falso "encoder saltato" dopo una fermata.

**Margini dai lati (maestro).**
- Minimo: 0,20 + 0,03 × v m.
- Comodo: il minimo più 0,15 m.
- Se lo sterzo non c'è, frena.

**Mancati del giro 10:29.**
- Spigolo: frenata tenuta, 0,8 s prima di Daniele.
- Stop preso a 5,5 m.
- Paletto: senza sterzo frena.
- Persona vicina: non più scartata dai filtri.

**Su strada (15:25).** Le sterzate a volte erano lunghe e verso il muro, e il buzzer era muto: da qui la v1.2.8b.

### v1.2.7 (15-16/12)

**Cosa cambia.**
- **La scrittura su SD non rallenta più la guida (D030).**
  - I processi di guida mettono le righe in memoria; le scrive su SD un processo a parte, con la priorità più bassa.
  - Prima la scheda bloccava fino a 0,6 s ogni 31 s, e Asmile restava muto fino a 1,2 s.
- **Distanza veloce:** il 47% di calcolo in meno, con decisioni identiche.
- **Sterzo (D029):**
  - tetto 35 A con rilascio immediato e ripresa dopo 0,2 s;
  - fino a 8 gradi;
  - niente limite di 2 s;
  - ombra larga fino a 40 gradi.
- **Pre-carica del freno a 24 gradi (D036):** pastiglie a contatto in allerta. In futuro il valore si correggerà da solo durante
  le guide.

**Su strada.**
- **Il primo deploy del 16/12 è fallito: il freno non mordeva.** Un errore riportava il freno a 0 ogni 0,5 s, e un ciclo
  nell'avvio dei servizi impediva al freno di partire dopo un riavvio.
- Lezione (D035): cancelli obbligatori prima di ogni firma.
  - Nomi non definiti: 0.
  - Prova della catena intera del freno con tutti i registri letti.
  - Prova dell'avvio a freddo.
- La versione corretta ha girato il 16/12 alle 10:29. Daniele: «buono».
  - Ha mancato uno stop, una persona da vicino e lo spigolo di un muro.
  - Le sterzate si sentivano poco.

### v1.2.6 (14/12 sera)

**Il freno non lo prendeva in mano nessuno.**
- Una richiesta del giro prima, rimasta in memoria, oscurava tutte le nuove.
- Corretto, e provata la catena intera sul Mac: 19 frenate chieste su 19, massimo 23 ms dalla richiesta al primo comando.

**Il resto.**
- Regole in curva (D025/D026): in una curva fatta bene niente correzioni. Se il corridoio curvo porta contro un ostacolo che
  resta, frena e sterza via.
- Nomi nuovi dei servizi del freno (D019).

**Su strada (18:13).** Note di Daniele sul video: D028.

### v1.2.5 (14/12)

**Frenata in curva nel tempo (D020).**
- Un ostacolo che esce dal corridoio curvo mentre giri è la curva: niente frenata.
- Un ostacolo che resta e si avvicina: frena.

**Sterzo al contrario.** Era colpa delle regole, non del segno: sterzate dal lato opposto da 11 a 4 su 24.

**Il resto.**
- Centro dello sterzo dal giroscopio (D022).
- Pre-carica del freno sotto il morso.
- Misura del ritardo di ogni richiesta.

### v1.2.4 (14/12)

- Il processo dell'interruttore apriva un file 10 volte al secondo senza chiuderlo e dopo 9 minuti cadeva. Ora il file si apre
  una volta sola.
- Lo sterzo leggeva l'interruttore vecchio e restava in ombra.
- Tolto il ramo "frena in ogni curva".

### v1.2.3 (14/12)

**Sterzo.** Non tira più contro i muri: passi verso un muro vicino da 352 a 1.

**Freno.**
- Frenata tenuta finché la causa c'è.
- Segue chi ti precede: la persona che cammina davanti viene presa 5,6 s prima invece di 0,2 s prima.

**Encoder.**
- Lo sterzo si accorge da solo se l'encoder salta (giroscopio e camere).
- L'encoder della ruota fermo con la bici in moto viene riconosciuto in 1,5 s.

**Il servizio del freno.** L'11/12 era rimasto muto per 5 minuti e mezzo senza che nessuno se ne accorgesse. Da qui un unico
padrone del pin del freno e una riserva che prende il comando.

### v1.2.2 (11/12): primo sterzo comandato

**Il servizio dello sterzo.**
- Gira a 400 Hz e usa lo script provato a mano con Daniele.
- Tetto di 6 gradi.
- Sul banco finto: dalla richiesta al primo comando al motore 1,6 ms (massimo 3,6 ms).

**Primo giro comandato con freno e sterzo.**
- Persi alcuni stop.
- Lo zero dello sterzo è scivolato.
- Il servizio del freno è rimasto muto per alcuni minuti.

Tutto questo ha portato alla v1.2.3.

### v1.2.1 (11/12): primo freno comandato

Il freno viene comandato dalle regole della v1.2 attraverso il limitatore. Lo sterzo è in ombra.

### v1.2 (10/12)

**Segmentazione dal maestro (DINOv2 grande, 23 691 fotogrammi).**
- Linea di stop a terra: da 0,43 a 0,53.
- Stop presi entro 10 m: da 4 a 6 su 8.
- Riflessi di notte: da 293 a 14 pixel.

**Regole.**
- Stop: scritta e linea perpendicolare.
- Persone sulle strisce: si decide in base al tempo alla velocità di quel momento.
- Veicoli con i fari.

### v1.1 (07/12) e v1 (06/12)

**v1.** Prima versione reale fissata:
- 7 comparti;
- regole scritte;
- distanza sempre dalle due camere, tarata col metro (esame fisso a 5 distanze).

**v1.1.** Una sola fonte per il centro e i finecorsa dello sterzo, per periodo. Decisioni identiche alla v1.

## Come cambia l'hardware dello sterzo

| periodo | sensore del manubrio | motore |
|---|---|---|
| 04/12 → 17/12 | AMT22 sull'uscita del riduttore 1:5 (×2,25 rispetto al manubrio) | sensori hall (con un ripple per giro elettrico) |
| dal 17/12 | **AMT22 sotto il piantone, 1:1** | **AS5048A sull'albero, FOC a encoder** |

## Regole che restano sempre sopra a tutto

- Distanza sempre dalle **due camere**.
- **Frena sempre** per evitare una collisione, anche a 0,1 km/h. A bici ferma non si aziona niente.
- **Freno mai oltre 50 gradi.**
- **Mai sterzare verso un lato più vicino del margine minimo.**
- **Ogni decisione a bordo viene registrata** con il suo ms, e il perché si può controllare.
- Il motore dello sterzo si prova al banco solo con Daniele alla bici e il suo "vai".
- Ogni versione nuova passa i cancelli D035, poi la firma di Daniele.
