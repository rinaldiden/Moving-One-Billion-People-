# Regole di guida di Daniele estratte dal maestro (#001) — raccolta del 05/12/2026

Daniele 05/12: "queste regole deterministiche sono all'apice del modello Asmile che stiamo mettendo su HF".
Quindi stanno SOPRA la parte imparata: la rete vede (segmentazione, distanza, corridoio), le regole decidono.
Nessuna di queste è ancora sul Pi come regola attiva, salvo quanto già nella policy in ombra. Da firmare prima di Asmile.

Fonti (tutte sul Mac / nel repo):
- risposte di Daniele ai casi: `training/perception_pipeline/knowledge/regole_maestro_ombra.json`, `agents/lezioni/daniele.md`,
  `training/perception_pipeline/casi_dubbi/decisioni_daniele.jsonl`
- manovre dai sensori: `training/set_manovre/manovre_001.csv` (frenate, sterzate, 13/11 → 03/12)
- lettura dei video: `asmile-loggers/_maestro_video/*.jsonl` (23 giri, 1,7 h in moto, perché delle frenate)
- distanze di frenata per velocità: `config/soglie_attuazione_001.PROPOSTA_guide.json` (13/11, mai validata)
- margini laterali: `training/perception_pipeline/knowledge/margini_guide_daniele.json`
- curve: `training/traiettoria/curva_salis_profilo.json`, `curva_casa_sx.json`, `sterzo_curvatura_001.json`
- sterzate di evitamento: `training/freno/sterzate_evitamento_001.csv`
- situazioni: `training/perception_pipeline/03_situations/registro_situazioni.jsonl`

## 1. Regole dette da Daniele (casi e lezioni)
| id | regola | azione |
|---|---|---|
| R1 | Tombino, carta, macchie a terra a filo strada NON sono ostacoli (ostacolo solo se sporge o affonda) | niente |
| R2 | Buca ≥ 20 cm: evitare con lo sterzo se gli ingombri lo permettono, altrimenti frenare | sterzo / freno |
| R3 | Moto relativo, per OGNI cosa nel corridoio: ferma e ci andiamo contro → agire; ci viene contro → agire; stessa velocità o si allontana → allerta senza agire | allerta / agire |
| R4 | Il corridoio segue la traiettoria e il raggio di sterzata: un oggetto che esce dal corridoio perché curvi non è un ostacolo | corridoio |
| R5 | Spigoli, archi, pali, muri a lato o lontani non contano se non ci vai dritto; negli stretti sterzo per restare dritti | corridoio / sterzo |
| R6 | Se c'è spazio per passare a lato (anche fra paletti, piano): rallenta e passa di lato con lo sterzo invece di frenare | sterzo |
| R7 | Situazione "quasi": pronto in allerta, ma non eseguire se non serve | allerta |
| R8 | STOP (cartello, linea a terra, e da 05/12 anche la scritta STOP a terra) e incroci/precedenze: si frena e ci si ferma, sempre | freno |
| R9 | Si frena davvero per: persone che si avvicinano o lavorano in strada, veicoli davanti che si avvicinano, cani/animali, fioriere, muri davanti, tutto ciò che non si evita sterzando leggermente | freno |
| R10 | Oggetto a < 1 m davanti in moto senza frenata di Daniele = guaina/manubrio davanti alla camera | niente |
| C1 | Corridoio 1,30 m ovunque (bici 1,10 m solo sagoma) | geometria |
| C2 | Seguire chi precede: reagire a QUALSIASI rallentamento del leader, frenata dosata come la sua; fermi dietro qualcuno minimo 3 m | freno |
| C3 | Passaggi stretti: varco < 1,10 m = STOP; 1,10-1,30 m = rallenta e centra; ≥ 1,30 normale | freno / sterzo |
| C4 | Come agire (provvisorio): priorità a una frenata DRITTA, dolce o emergenza secondo quanto decelera l'oggetto davanti; sterzo di evitamento dopo | ordine |
| C5 | Prima corridoio e sterzo leggero, freno solo quando serve davvero ("se migliora il corridoio molte emergenze spariscono") | ordine |
| C6 | Segmenti ai lati con velocità propria che possono entrare nel corridoio: tenerli d'occhio senza agire, pronti se entrano (TODO 06/12) | allerta |

## 1b. Regole dette da Daniele che nella prima raccolta avevo SALTATO (rilette in lezioni/daniele.md e nelle memorie)
| id | regola (condizione → azione) | da |
|---|---|---|
| S1 | Frena SEMPRE per evitare una collisione, da 0,1 km/h in su (regola ferrea) | memoria frena_sempre_collisione |
| S2 | Muro/facciata laterale parallela al percorso NON è ostacolo; DIVENTA ostacolo subito se ci andiamo contro (resta nel corridoio e la distanza cala), non in curva né per un attimo | 12/11, memoria muro_ostacolo |
| S3 | Altezza: da terra a 2 m davanti = ostacolo anche se sospeso; sopra 2 m si ignora | 13/11 |
| S4 | IMPUNTATA mai: appena l'IMU vede il dietro che si alza (beccheggio in avanti in frenata) si rilascia subito il freno, poi si riprende dolce | 13/11 regola ferrea |
| S5 | Due frenate per qualsiasi ostacolo: FRENATA dolce (soglie lunghe) ed EMERGENZA (morde di più, ferma in meno spazio) | 30/11 |
| S6 | Il freno lo comandano SOLO velocità e decelerazione (loop sull'encoder ruota), niente angoli fissi; servo mai oltre 50° | 24-25/11 |
| S7 | Velocità: 12-15 km/h rallenta dolce; sopra 15 riporta a 15 con anello chiuso sulla decel; mai a scatti | 23-25/11 |
| S8 | Margine laterale minimo da muro/cordolo/marciapiede = 0,30 m + 0,05 m per ogni m/s; sotto → sterza via dal bordo, se non c'è spazio frena | 12-13/11 tabella soglie |
| S9 | Secondo canale di emergenza: software nostro, doppia ridondanza sull'attuazione (non le leve di chi pedala) | 30/11 |
| S10 | Corridoio sempre pronto, proiettato dove va la bici (sterzo + velocità + visione), largo 1,30 m | 13/11 + 04/12 |


## 1c. LIVELLO REGOLE DETERMINISTICO dalle 22 correzioni (05/12 pomeriggio) — PROPOSTA, NON a bordo

Codice (copia in training/, pi/ NON toccato): `training/virtuale/regole_asmile.py` (due funzioni pure: `filtra(oggetto, stato)` e `decidi(stato)` -> azione + id della regola), `training/virtuale/tracce_asmile.py` (tracce con modello di moto), `training/virtuale/asmile_nuovo.py` (oggetti ricchi, linea trasversale, varco, rigioco, misure), `training/traiettoria/corridoio_curva.py` (corridoio nuovo). Azioni: niente < allerta < sterzo_correzione < rallenta < frena_dolce < stop_linea < emergenza; vince la piu' grave, a parita' quella che viene prima in tabella; lo sterzo si somma a rallenta/frena_dolce. Tempo: mediana 6-7 us, p99 21-26 us per chiamata (Python sul Mac, tre giri); sul Pi NON VERIFICATO.

| id | condizione (misurabile) | azione | fonte |
|---|---|---|---|
| F1 | cima dell'oggetto <= 0,30 m dal piano strada e classe non grande nota | non e' ostacolo | R1, #3, #7, #9, #13 |
| F2 | vetro/vetrina piu' piccolo di 1 m x 1 m (vetro a terra, riflesso) | non e' ostacolo | #7, #13, #19 |
| F3 | (sotto 3 m) largo fisico (pixel x distanza stereo / f) sotto il minimo della classe (persona 0,12 m, veicolo 0,30 m: anche visto di sbieco o a meta') | falso (distanza sbagliata) | #16, #17, #21 |
| F4 | (sotto 4 m) occlusione impossibile: sotto l'oggetto si vede strada piu' lontana di 1,6 x la sua distanza stereo + 0,5 m | falso (stereo vicino finto: luci, vetri) | #12, #13, #16, #17, #19, #21 |
| F5 | oggetto a < 1,5 m in moto (> 0,5 m/s) che non arriva da una traccia piu' lontana ne' da un lato | falso vicino | #16, #17, #21 |
| F6 | < 1 m davanti, sospeso (non tocca il fondo immagine), in moto | guaina/manubrio | R10 |
| F7 | animale largo > 1,6 m, o attaccato a un muro (>= 30% del contorno) e fermo | falso (muretto) | #20 |
| F8 | (sotto 5 m) persona con la cima sotto 0,8 m dal piano strada e non tagliata dal fondo immagine | falso (persona a terra) | #16 |
| F10 | traccia con meno di 2 misure coerenti in 0,3 s | al massimo allerta | S1, #17 |
| E1 | oggetto confermato (3 misure, 0,4 s, e al centro del corridoio negli ultimi 3 fotogrammi) nella sagoma, non scansabile, e la frenata dolce non basta (decel necessaria > 1,6 m/s2 con latenza 1,2 s); un MURO solo se resta >= 1 s, non in curva e lo sterzo non gira via | EMERGENZA | S1, S2, S5, R9 |
| E2 | dopo una curva (|k| >= 0,12 negli ultimi 2 s) lo sterzo e' dritto e un muro resta al CENTRO del corridoio da >= 1 s, la frenata dolce non basta | EMERGENZA (dritti contro il muro a meta' curva) | #6 |
| B3 | muro al centro ma si sta curvando (curvatura encoder >= 0,05 1/m o encoder che ruota >= 5 gradi/s): il muro davanti e' la curva | allerta (+ sterzo), niente freno, mai emergenza | #5, #6, #14 (frenata dolce in #14: DA DECIDERE) |
| L1 | linea di STOP / scritta STOP / riga bianca larga trasversale alla via, vista in 2 degli ultimi 3 fotogrammi, decel necessaria >= 0,68 | stop_linea con decel = necessaria (0,68-1,6), fino a fermi | R8, #12, #22, regola stop di Daniele |
| V1 | varco confermato < 1,10 m | frena_dolce fino a fermi prima del varco | C3 |
| P1 | persona/bici/animale nel corridoio (al centro, o sul bordo senza posto per scansarla dall'altra parte, o gia' in frenata per lei e ancora dentro), che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,5 s) | frena_dolce presto (decel di Daniele) | R3, R9, #21 |
| P2 | veicolo (anche fermo: si resta a 3 m) al CENTRO del corridoio che non va come noi, decel necessaria per restare a 3 m >= 0,68 (o TTC <= 1,3 s) | frena_dolce | R3, R9, C2 |
| P3 | chi ci precede va come noi o si allontana ma e' sotto max(2 m, 1 s) | frena_dolce | R3 rete |
| P4 | persona/veicolo FUORI dal corridoio che ci entra (vx >= 0,4 m/s verso di noi, seguito 0,6 s) prima che ci passiamo (< 2 s) | frena_dolce | C6, #18 |
| O1 | ostacolo fermo al CENTRO del corridoio (non in curva coerente), decel necessaria per fermarsi a 1 m >= 0,68; se e' un MURO solo se resta >= 1 s ed e' dentro lo spazio di frenata dolce | frena_dolce | R9, S2, #4 |
| V2 | varco 1,10-3,0 m e piu' veloci di Daniele in quel varco (sotto 1,30 m: 9,3 km/h; sopra: la velocita' che Daniele supera solo 1 volta su 4) | rallenta + centra con lo sterzo | C3, #9, #15, #19, stretto |
| P5 | persona/bici FUORI dal corridoio ma a meno di 0,30 m dal bordo, che si avvicina, entro lo spazio di frenata | rallenta | R9 (giro sera 09:20) |
| C1 | curva: v > sqrt(1,31 / |k|) | rallenta | curve di Daniele (a_lat p90 1,31) |
| S7 | v > 15 km/h | rallenta | S7 |
| B1 | oggetto (anche muro, veicolo fermo, palo) sul BORDO: entra < 0,45 m da un lato e dall'altro lato c'e' spazio | sterzo_correzione dal lato libero (+ rallenta se varco < 1,6 m) | R5, R6, #2, #10, #11, #13, #15, #17 |
| B4 | ostacolo FERMO al centro (anche auto parcheggiata) ad almeno 4 m e a lato c'e' posto per tutto il corridoio spostandosi <= 1 m | sterzo verso il passaggio (+ rallenta a 9 km/h se non e' un muro ed e' entro 1,5 x spazio di frenata), non frena | R6, #9, #10, #15, #17 |
| B2 | in curva coerente (|k| >= 0,12) muro/oggetto fermo nel corridoio ma non al centro | sterzo_correzione, niente freno | #6, #14 |
| S8 | margine laterale dal muro sotto 0,30 + 0,05 v | sterzo_correzione via dal muro | S8 |
| A1 | oggetto confermato nel corridoio, lontano (oltre 1,5 x spazio di frenata) o senza direzione netta contro | allerta | R7, #4, #8 |
| A2 | persona/veicolo a lato, fuori dal corridoio, entro 1 m dal bordo | allerta (tenuto d'occhio) | C6, #13, #18 |

Numeri principali (in `regole_asmile.P`, ognuno con la fonte nel codice): a terra = cima <= 0,30 m; frenata: latenza 1,2 s (0,3 s se si sta gia' frenando), inizio quando la decel necessaria arriva a 0,68 m/s2, picco 1,6 (oltre = emergenza 2,5); persone e veicoli fermi a 3 m, ostacoli a 1 m; STOP: fermi 0,5 m prima della linea (06/12: 0,05 m, ruote pochi cm prima, vedi §1d), latenza 0,6 s, linea vista 2 volte su 3 e poi portata avanti con l'odometro quando esce dal basso dell'immagine; sul bordo = entra < 0,45 m; correzione di sterzo = quanto entra + 0,10 m, max 0,5 m (passaggio di lato B4 fino a 1 m); un'auto e' ferma finche' il suo moto non e' confermato per 2 s; velocita' propria solo da traccia >= 1 s ridotta di 2 sigma; curva = |k| >= 0,12 1/m; si sta curvando = |k| >= 0,05 o encoder >= 5 gradi/s.

### Rigioco (catena di bordo, stessa segmentazione e stereo; PRIMA = policy di oggi col corridoio arancione)

| giro | Daniele prese | frenate di Asmile in moto | emergenze | in piu' | in piu'/min |
|---|---|---|---|---|---|
| 114254 PRIMA | 4/8 | 31 | 29 | 25 | 6.02 |
| 114254 DOPO | 5/8 | 18 | 3 | 9 | 2.17 |
| 171330 PRIMA | 7/11 | 20 | 19 | 15 | 3.91 |
| 171330 DOPO | 5/11 | 37 | 2 | 31 | 8.09 |
| 173452 PRIMA | 11/12 | 41 | 39 | 33 | 6.11 |
| 173452 DOPO | 8/12 | 37 | 2 | 25 | 4.63 |
| TRE GIRI PRIMA | 22/31 | 92 | 87 | 73 | 5.45 |
| TRE GIRI DOPO | 18/31 | 92 | 7 | 65 | 4.85 |

- 114254 (il giro delle correzioni): emergenze 29 -> 3, frenate in piu' 25 -> 9, frenate di Daniele prese 4 -> 5 su 8; 19 correzioni su 22 OK (vedi correzioni_daniele_114254/README.md). Prese 'per il motivo giusto': 05:05.7 STOP (L1), 06:01.4 veicolo (P2), 04:45.6 stretto (B4 rallenta); 06:39.8 (stop non visto) e 08:07.8 (stop non visto) sono prese per un altro motivo (P4 veicolo, C1 curva).
- GIRI DELLA SERA (171330 + 173452, mai guardati da Daniele): emergenze 58 -> 4, ma frenate di Daniele prese 18 -> 13 su 23 e frenate in piu' 48 -> 56. **Frenate vere PERSE** rispetto a prima: 171330 07:13.0 (stretto, 15 km/h), 09:20.6 (persona sul marciapiede a 0,2-0,5 m dal corridoio), 173452 00:21.7 (stop: linea mai vista), 03:38.5 (veicolo a lato: visto solo come pezzi), 04:46.8 (persone/bici a lato a 9-11 m). Prima 4 di queste 5 erano 'prese' per motivi sbagliati (emergenza tenuta da prima, veicolo finto a 0,57 m), ma per Daniele una frenata vera persa e' peggio di tante in piu': segnalato. Le frenate in piu' della sera vengono da L1 (11: linee di stop della segmentazione dove Daniele non si ferma, da guardare), P4/P5 (persone e auto a lato), O1, S7 (sopra 15 km/h, regola di Daniele).
- CONTRO L'ADATTAMENTO: i numeri sono generali (fonti nel codice) ma alcune soglie le ho scelte guardando 114254 E i giri della sera (P5 0,30 m fra #18 e la sera 09:20; F3/F4/F8 solo vicino perche' sulla sera toglievano persone vere lontane). I giri della sera NON sono quindi piu' del tutto 'mai visti' per queste soglie: serve un quarto giro nuovo per una prova pulita.

### Corridoio nuovo (correzioni 4, 5, 6, 7, 11)

Griglia S_diretto x K_soglia x L_curva x uscita sui file di train (26386 campioni). T4 (oggi): 5 m 14.6 cm, 10 m 49.8 cm (mediana). Migliore: soglia curva |k| >= 0,12, L 3 m in curva, uscita ferma a zero: 5 m 14.3 cm, 10 m 49.2 cm = guadagno PICCOLO. 'Primi metri diretti sull'encoder' (3 m) MISURATO PEGGIO ovunque (dritto 5 m 8,5 -> 11,5 cm; uscita 38 -> 66 cm): lo sterzo istantaneo contiene i raddrizzamenti. Sui tre giri:

| giro | corridoio | 5 m | 10 m | meta' curva 10 m | uscita 10 m | entrata 10 m |
|---|---|---|---|---|---|---|
| 114254 | bordo_oggi | 12.4 | 40.9 | 63.1 | 140.3 | 360.5 |
| 114254 | ARANCIONE_T4 | 12.3 | 43.3 | 55.7 | 125.0 | 363.1 |
| 114254 | NUOVO | 11.6 | 41.6 | 55.7 | 130.8 | 363.1 |
| 171330 | bordo_oggi | 11.6 | 44.5 | 210.7 | 109.6 | 316.9 |
| 171330 | ARANCIONE_T4 | 11.7 | 44.8 | 216.8 | 135.6 | 315.1 |
| 171330 | NUOVO | 11.2 | 43.8 | 206.3 | 112.8 | 353.5 |
| 173452 | bordo_oggi | 13.2 | 39.5 | 193.4 | 151.3 | 280.7 |
| 173452 | ARANCIONE_T4 | 13.7 | 40.1 | 169.1 | 146.5 | 265.6 |
| 173452 | NUOVO | 13.3 | 39.6 | 169.1 | 151.9 | 269.1 |

(cm, mediana dell'errore laterale contro il percorso poi fatto). Rigioco delle regole con corridoio T4 invece del nuovo: prese 17/31 (nuovo 18), frenate in piu' 62 (nuovo 65), emergenze 6 (nuovo 7), correzioni OK 19 su 22 in entrambi: il corridoio da solo cambia poco; quello che ha tolto le emergenze in curva sono le regole B2/B3/E2. Geometria del corridoio sull'immagine (#11): al 04:46.5 corridoio e percorso vero passano a DESTRA del paletto, che resta appena fuori dal bordo sinistro; piano strada del montaggio contro stereo sulla strada: rapporto 0,99-1,06 fra 3 e 6 m (171330: entro il 2%): la proiezione e' coerente.

### Tracce e falsi vicini (correzioni 16, 17, 21)

- 114254: oggetti dentro il corridoio a < 1,5 m 490, tolti 455 ({'F3': 394, 'F4': 60, 'F10': 1}); persone/veicoli/bici/animali tolti dai filtri 636, di cui 98 che il maestro (SAM 3) vede li' (tutti sotto 5 m: pezzi vicini di auto/persone vere, controllo da fare a occhio).
- 171330: oggetti dentro il corridoio a < 1,5 m 134, tolti 122 ({'F3': 105, 'F4': 15, 'F5': 1, 'F10': 1}); persone/veicoli/bici/animali tolti dai filtri 276, di cui 22 che il maestro (SAM 3) vede li' (tutti sotto 5 m: pezzi vicini di auto/persone vere, controllo da fare a occhio).
- 173452: oggetti dentro il corridoio a < 1,5 m 193, tolti 188 ({'F3': 179, 'F5': 9}); persone/veicoli/bici/animali tolti dai filtri 533, di cui 5 che il maestro (SAM 3) vede li' (tutti sotto 5 m: pezzi vicini di auto/persone vere, controllo da fare a occhio).
- Misure che saltavano di distanza scartate dal gating (diventano tracce nuove senza storia): 1400 (114254), 1480, 2154 (sera).
- Variante --lr (controllo destra-sinistra della stereo): prese 18/31, in piu' 63, emergenze 6, correzioni OK 20 su 22: appena meglio (costa una seconda SGBM a bordo): da decidere.

### Cosa resta sbagliato / da decidere
- #15 auto ferma al centro del corridoio: frenata dolce (non piu' emergenza); Daniele ci passa di lato ma il passaggio a lato (<= 1 m) non c'e' nei dati.
- #16 la persona FINTA e' tolta, ma Asmile frena dolce per le persone vere a 6-7 m sul bordo sinistro (Daniele no).
- #21 frena dolce da 10 m ma a 4,2 m e 7,6 km/h scatta l'emergenza: con 1,2 s di latenza dell'attuatore la dolce non basta piu' (fisica, non errore di distanza).
- #14 freno + sterzo: oggi allerta (B3); la frenata dolce e il rilascio vanno decisi a tavolino.
- Stop non visti dalla segmentazione (06:39.8, sera 00:21.7): la regola c'e', manca la percezione.
- Linee di stop della segmentazione dove Daniele non si ferma (L1 in piu'): da guardare se sono vere (allora Asmile fa bene) o false.
- La riga trasversale (#22) si distingue dalla riga di bordo di una strada che si attraversa solo se dietro continua la strada per 3 m: euristica, da validare su piu' incroci.


## 1d. 06/12 — correzioni, decisioni di Daniele e PROVA PULITA su un giro nuovo (01/12 15:13)

Decisioni di Daniele (06/12) messe nelle regole (`training/virtuale/regole_asmile.py`, `asmile_nuovo.py`; pi/ NON toccato):
- **Freno + sterzo (correzione 14)**: "dipende: rallenti dolce e sterzata piano ok; se conviene fermarsi del tutto rallenta fino a
  fermarsi" -> B3: muro davanti mentre si curva = la curva, mai emergenza; oltre lo spazio di frenata allerta; dentro: sterzo piano verso
  dove si gira, + rallenta dolce se sopra 10 km/h (la velocita' di Daniele in un passaggio da 1,30 m); frena fino a fermi solo se non c'e'
  nessun passaggio e ormai ci si ferma appena (frenata piena 1,6 m/s2).
- **STOP pochi cm prima con le ruote**: fermata con la punta del muso a 0,05 m dalla linea (`D_RES_STOP` 0,5 -> 0,05). Geometria:
  muso 0,30 m davanti alla camera (misurato), camera sopra l'asse anteriore [presunto], gomma davanti all'asse ~0,2-0,3 m -> le ruote
  stanno ~0,05 m dietro la punta del muso (NON VERIFICATO col metro). Il "1-2 m oltre" dei dati veniva dalla STIMA della linea (SAM 3,
  avvistamenti fino a 15 m, anche col cartello): con la linea vista da Asmile + odometro (`training/virtuale/geometria_stop.py`) il
  residuo e' -0,2 m in mediana (n 4: -1,7 / -0,4 ... +0,8), cioe' Daniele si ferma alla linea entro l'errore della misura (~1 m).
- **Scritta STOP e riga bianca larga trasversale all'incrocio = stop**: gia' dal 05/12; in piu' la PLAUSIBILITA' (sotto).

Correzioni (regole generali, non per il singolo caso):
- **Linea di stop plausibile**: niente strisce pedonali (classe tolta dalla riga trasversale; bande parallele >= 3 per >= 2 m di
  profondita' o classe strisce >= 40%); stretta lungo la via (<= 0,6 + 0,08 z m sul piano strada); a un INCROCIO (oltre la linea la
  strada si apre di lato di >= 1,5 m) oppure con un cartello STOP visto negli ultimi 3 s; ferma nel mondo (odometro + distanza) in 3 degli
  ultimi 5 fotogrammi; dimenticata quando il muso l'ha raggiunta. Le 11 linee false della sera: guardate a occhio, 6 erano strisce
  pedonali, 3 chiazze di luce/segni sul porfido, 1 la memoria di una linea gia' passata, 1 senza niente di visibile (buio) -> ora **2** (171330 08:04.6, 09:32.8).
- **Falsi vicini (F3/F4)**: controllo a occhio di 16 delle 125 persone/auto tolte e confermate dal maestro: **16 su 16 VERE** (persona col
  bambino in braccio ferma davanti a 1,4 m, ciclista a 3,5 m, auto a 3 m, furgone a 1,4 m). Corretto: F3/F4 non toccano una traccia
  MATURA (>= 5 misure coerenti in >= 1 s) e F3 misura la larghezza dell'oggetto intero, non del pezzo tagliato dal bordo del corridoio.
  Le persone/auto finte delle correzioni 16, 17, 21 restano tolte (nascono di colpo vicine, senza storia).
- **#15** auto non confermata in moto = ostacolo FERMO: si passa di lato col varco di Daniele (>= 1,30 m; 1,10-1,30 piano), fermi a 3 m
  solo se non ci si passa. **#16** persona sul BORDO che non taglia verso il centro: rallenta e passa piano, non frena. **#21** se Asmile
  sta GIA' frenando la latenza e' 0,3 s (pinza gia' in contatto), non 1,2 s: niente emergenza a 4,2 m. **P6** (sera 09:20): chi viene
  CONTRO a lato piu' veloce di 2 m/s (corre o pedala) entro 1 m dal corridoio e si incrocia entro 2,5 s -> rallenta. **P4**: un'auto
  parcheggiata non "taglia la strada" (si avvicina di lato solo perche' ci spostiamo noi): serve il moto confermato; una persona
  >= 0,6 m/s. Varco confermato in 2 degli ultimi 3 fotogrammi.
- ATTENZIONE adattamento: V_CONTRO 2,0 m/s e la soglia di P4 per le persone le ho scelte guardando i giri della sera (gia' usati per
  tarare). I parametri di tutte le regole sono stati CONGELATI prima della prova pulita: `training/virtuale/parametri_congelati_20261206.json`
  (commit 465a6c88, con lo sha256 dei file).

Copia veloce (cartello e linea di stop) col giro nuovo **01/12 14:52** (145249: sensori mancanti, solo visione; il 151327 FUORI perche'
e' il giro di prova): etichette dagli oggetti SAM 3 gia' fatti (nessun SAM 3 nuovo) + controllo a occhio di tutti i ritagli
(`training/segmentation/copia_veloce/occhio_145249.json`: 34 cartelli STOP veri su 83 scatole 'stop sign' di SAM 3 - gli altri erano
divieti d'accesso tondi, il retro di uno stop, foglie; 21 linee/scritte STOP vere su 54 'stop line' - 15 erano strisce pedonali, 18
scritte BUS/frecce/triangoli). Pezzi per il classificatore del tipo: 1219 cartelli (21 stop), 129 segni a terra. Test vero
(`CRITERIO_AL_TOP.md`), cartello STOP entro 15 m: c1 + classificatore v2 0,61 (giorno, n 18) / 0,13 (sera, n 15) -> v3 0,56 / 0,07;
copia c2_stop_neg + v2 0,61 / 0,27 -> + v3 **0,78** / 0,13 (falsi 0,009 -> 0,016 per immagine). Linea di stop: falsi 0,011 -> 0,084 per
immagine; sulle 11 linee false della sera il classificatore terra v3 chiama linea 5 fotogrammi su 44 (v2: 0). **Non al top** (n < 20, e
di sera peggiora): **NON adottato**; la catena del rigioco resta con la segmentazione in uso. Il guadagno sulle linee false viene dalle
regole di plausibilita', non dalla rete. Numeri in `training/segmentation/copia_veloce/risultati_segnaletica.csv`.

### Rigioco: giri di taratura e PROVA PULITA (`training/virtuale/confronto_asmile_0612.json`)

Frenate di Asmile contate in due modi: 'ogni' = ogni azione che frena (anche 'rallenta', come il 05/12); 'forti' = senza 'rallenta'
(la policy di prima conta solo STOP/EMERGENZA). Prese = frenata di Daniele con Asmile che frena da 2 s prima a 0,5 s dopo.

| giro | min in moto | Daniele | PRIMA prese / emerg / in piu' (/min) | IERI 05/12 ogni | OGGI 06/12 ogni | OGGI forti |
|---|---|---|---|---|---|---|
| **151327 PROVA PULITA** | 4,3 | 10 | 8 / 15 / 13 (3,05) | 7 / 3 / 31 (7,27) | **7 / 2 / 29 (6,80)** | 7 / 2 / 20 (4,69) |
| 114254 (correzioni) | 4,2 | 8 | 4 / 29 / 25 (6,02) | 5 / 3 / 9 (2,17) | 4 / 1 / 11 (2,65) | 2 / 1 / 11 (2,65) |
| 171330 (sera) | 3,8 | 11 | 7 / 19 / 15 (3,91) | 5 / 2 / 31 (8,09) | 6 / 1 / 27 (7,04) | 3 / 1 / 18 (4,70) |
| 173452 (sera) | 5,4 | 12 | 11 / 39 / 33 (6,11) | 8 / 2 / 25 (4,63) | 5 / 1 / 14 (2,59) | 4 / 1 / 11 (2,04) |

- **La prova pulita e' davvero pulita?** Si', per le regole: 151327 non era mai stato rigiocato, i parametri sono congelati e committati
  prima (465a6c88), la segmentazione round4 c1 non l'ha mai visto in allenamento (sessione 'prova' anche in split_distanza), le regole di
  Daniele (regole_da_daniele.json) non lo usavano (non aveva il maestro). Limiti: misurabile solo da 15:18:09 (sensori della prima ora di
  quell'avvio persi: il file con la data finta 20261030_180024 e' stato sovrascritto da un altro avvio, non c'e' ne' sul Mac ne' su
  TeraBox) = 4,3 minuti in moto e 10 frenate di Daniele: pochi numeri. Il perche' delle sue frenate viene dal VLM.
- **Risultato onesto sul giro nuovo**: emergenze 15 -> 2 (vere ridotte), frenate di Daniele prese 8 -> 7 (persa 05:29.3 'veicolo': un
  furgone lontano a sinistra, Asmile non vede niente nel corridoio), frenate in piu' 13 -> 29 (3,05 -> 6,80/min; 20 e 4,69/min senza
  'rallenta'): **il nuovo Asmile frena piu' spesso della policy di prima sul giro nuovo**. Rispetto a ieri il 06/12 cambia poco sul giro
  nuovo (31 -> 29 in piu', 3 -> 2 emergenze). Le frenate in piu' vengono da P1 (8: persone a piedi davanti nella zona pedonale che vanno
  nel nostro verso o attraversano le strisce a 4 m: Asmile frena, Daniele no - da decidere con Daniele se e' prudenza giusta), B4 (8:
  'rallenta' per passare di lato a pali, panchine, bidoni a 9-13 m), O1 (6: auto/camion fermi davanti a 3-10 m), P5 (3), B3 (2), V1/V2.
  Tutte con minuto e regola nel video: `asmile-loggers/_confronti_arancione/session_20261201_151327_v2.md`.
- Stop: 6 frenate 'stop' di Daniele sul giro nuovo; prese 4, ma solo 1 per la linea (07:21.4 L1); 05:55.3, 06:29.4, 06:40.0 prese per
  altri motivi (persona sul bordo, bidone, porta); **07:50.0 e 08:35.0 perse** (anche dalla policy di prima): la segmentazione non vede ne'
  linea ne' cartello (07:50 la linea e' oltre 15 m; 08:35 zona pedonale con cartelli tondi).
- Giri della sera: linee false 11 -> 2, emergenze 4 -> 2, in piu' 56 -> 41 (ogni), ma prese 13 -> 11 su 23.
- **Frenate vere PERSE rispetto alla policy di prima** (una persa pesa piu' di tante in piu'): 151327 05:29.3 (veicolo lontano); 114254
  06:39.8 (stop mai visto: prima la prendeva per un'auto parcheggiata che 'tagliava'); 171330 07:13.0 (stretto a 15 km/h: il varco
  sfarfalla e S7 scatta sopra 15,0), 09:59.9 (veicolo); 173452 00:21.7 (STOP scritto a terra sbiadito: la segmentazione non lo vede),
  01:23.4, 01:55.9, 03:17.3 (persone/bici: prima prese per un'auto parcheggiata che 'tagliava' e per una linea falsa), 03:38.5 (veicolo
  visto a pezzi), 04:46.8 (persone/bici a lato a 9-11 m). Molte erano prese da prima per il motivo sbagliato, ma restano perse.

### Cosa resta (06/12)
- Sul giro nuovo frena piu' spesso di Daniele (persone a piedi davanti, passaggi di lato con 'rallenta'): serve il parere di Daniele
  sulle 29 frenate in piu' (video v2), prima di toccare altre soglie.
- Stop non visti dalla segmentazione (scritte sbiadite, linee oltre 15 m): la copia veloce non basta ancora (non al top).
- #15 (passaggio di lato misurato chiuso per un fotogramma), varchi che sfarfallano a 15 km/h, veicoli visti a pezzi.
- Geometria ruote-muso da misurare col metro (raggio delle ruote anteriori e posizione dell'asse rispetto alla camera).


## 1e. 06/12 sera — regole nuove di Daniele (C6, persone davanti, linea vista da lontano) e prova su un giro nuovo (30/11 16:00)

Regole messe in `training/virtuale/regole_asmile.py` / `tracce_asmile.py` / `asmile_nuovo.py` (pi/ NON toccato), parametri
CONGELATI prima della prova: `training/virtuale/parametri_congelati_20261206_sera.json`, commit **c79eddf6** (con gli sha256).
- **C6 (SUPER IMPORTANTE)**: persona/bici/veicolo A LATO o che sta entrando, seguito >= 0,6 s, col BORDO rivolto al corridoio che si
  muove DA SOLO verso di noi: velocita' laterale propria = pendenza (1,5 s) del bordo in camera + lo scivolamento dovuto alla nostra
  imbardata, >= 0,20 m/s tolti 2 sigma, in 2 fotogrammi nell'ultimo secondo. Stato "da tenere d'occhio" con il tempo d'ingresso
  (nel video v4: cerchio + freccia GIALLA). Se e' gia' dentro o entra prima che passiamo (+0,5 s) -> ARANCIO e si attua con le
  regole: veicolo = frena_dolce come P2 (fermi a 3 m, TTC 1,3 s), rallenta se ci arriviamo entro 6 s; persona = come P1 (frena solo
  quando serve, rallenta entro 1,5 x spazio di frenata); persona gia' nel corridoio: decide P1. Un veicolo che entra non e' piu' un
  "ostacolo fermo da scansare" (B4). Sotto 5 m un'auto a lato e' solo tenuta d'occhio (il suo bordo vicino non e' affidabile: le
  auto parcheggiate della sera 173452 02:33-02:48 "entravano" a 0,4-1,6 m/s, tutte a 1,6-4,7 m); li' frenano P4/E1 se si muove davvero.
- **Persone davanti (#23)**: se c'e' margine si sorpassa rallentando prima: posto con 0,60 m dal bordo bici (Daniele dagli 'altri'
  tiene 0,61-0,72 m in mediana), spostamento <= 1,5 m, persona ancora oltre 3,5 m, niente altro a +-3 m e nessuno che viene contro
  entro d + 8 m da quella parte. In STRADA solo a sinistra della persona (mai sorpasso a destra); su MARCIAPIEDE (classe sotto il
  corridoio a 1,5-5 m) da entrambi i lati. Pista ciclabile: la segmentazione non ha la classe -> vale strada (scelta prudente).
  Se non si passa: persona lontana = tenuta d'occhio; frenata dolce solo quando la decel per fermarsi a 2,5 m (Daniele) arriva a
  1,6 m/s2 o il TTC a 1,5 s (prima frenava gia' a 10-13 m). Se sta gia' frenando per lei continua finche' serve 0,68.
- **Pali/bidoni/fioriere al centro (#24)**: sposta E rallenta (B4) confermato, invariato.
- **Linea di stop (#25)**: vale, anche in memoria, solo se CONFERMATA almeno una volta a >= 3,5 m (il cartello vale da solo). 151327
  07:55: la 'riga trasversale' nasceva a 2,8 m sotto il camion -> niente piu' stop finto; Asmile rallenta per il camion (C6) da 07:54.6.
- Restano tutte le regole gia' approvate (stop con la punta a 0,05 m = ruote pochi cm prima, B3 freno + sterzo dolci, F*, B4, ...).

### Taratura (giri gia' usati, 151327 compreso: NON piu' pulito, Daniele l'ha guardato) — `risultati_asmile_nuovo_c6b.json`

| giro | Daniele | PRIMA prese / emerg / in piu' | 06/12 | 06/12 sera |
|---|---|---|---|---|
| 151327 | 10 | 8 / 15 / 13 | 7 / 2 / 29 | 7 / 2 / 31 |
| 114254 | 8 | 4 / 29 / 25 | 4 / 1 / 11 | 4 / 1 / 11 (21/22 correzioni ok, resta #15) |
| 171330 | 11 | 7 / 19 / 15 | 6 / 1 / 27 | 6 / 1 / 25 |
| 173452 | 12 | 11 / 39 / 33 | 5 / 1 / 14 | 6 / 1 / 17 |
| totale | 41 | 30 / 102 / 86 | 22 / 5 / 81 | 23 / 5 / 84 |

Frenate C6 (azioni) sui giri di taratura: 151327 7, 114254 1, 171330 2, 173452 7 episodi. 173452 01:55.9 (persone/bici) torna presa
(C6 su un veicolo che entra). Perse rispetto alla policy di prima (invariate dal 06/12 tranne quella): 151327 05:29.3; 114254 06:39.8;
171330 07:13.0, 09:59.9; 173452 00:21.7, 01:23.4, 03:17.3, 03:38.5, 04:46.8.

### Prova su un giro NUOVO: 30/11 16:00 (`session_20261130_155957_39cced83`) — `risultati_asmile_nuovo_prova155957.json`

- **Perche' questo giro**: sul Mac l'unico giro con video + sensori mai rigiocato col nuovo Asmile. Gli altri video senza manovre
  (30/11 09:07, 14:34, 14:37; 01/12 14:52) non hanno sensori: sono nella prima ora di un avvio, il cui file sensori ha la data finta
  20261030_1800xx ed e' stato sovrascritto; letti dentro tutti i 1800xx sul Mac: sono di altri giorni (11/11, 25/11, 26/11, 27/11,
  30/11 11:17, 01/12 sera, 02/12). Le manovre di questo giro c'erano gia' (sensors_20261130_151937 + 161937, 24 frenate di Daniele,
  servo 0 = tutte sue) e il maestro_video pure (04/12): NON ho rigenerato le manovre (niente agganci persi).
- **Quanto e' pulito**: parametri congelati prima (c79eddf6); mai rigiocato prima; mai visto da Daniele nei video del nuovo Asmile.
  MA le sue 24 frenate sono fra le 258 usate per `regole_da_daniele.json` (i numeri di Daniele: 0,68 m/s2, velocita' nei varchi,
  TTC) ed era 'val' nella scelta del modello di segmentazione: prova **semi-pulita**. Le coppie stereo sono fatte per tempo (t_ms,
  scarto mediano 0 ms), quindi lo "sfasamento di 1 fotogramma" di split_distanza non tocca questo rigioco.
- **Che giro e'** (guardato a occhio nei fotogrammi): vicoli stretti fra muri di pietra, lento (3-11 km/h), soste con Persone in
  piedi accanto alla bici, auto che arrivano contro nel vicolo. 20,1 minuti di tratti del maestro, **6,2 minuti con la ruota >= 0,5 m/s**.

| | frenate di Daniele | prese | emergenze | in piu' | in piu'/min (20,1 min / 6,2 min in moto) | perse rispetto a prima |
|---|---|---|---|---|---|---|
| PRIMA (policy di oggi, arancione) | 24 | 19 | 44 | 25 | 1,24 / 4,0 | - |
| Asmile nuovo 06/12 (commit 465a6c88) | 24 | 13 | 6 | 10 | 0,50 / 1,6 | 6 |
| **Asmile nuovo 06/12 sera (congelato c79eddf6)** | 24 | **13** | **6** | **10** | **0,50 / 1,6** | **6** |

- Le regole nuove cambiano solo 23 fotogrammi su 6042 (C6 13 fotogrammi): stessi totali del 06/12. Su questo giro contano muri,
  varchi e veicoli davanti, non i lati in movimento.
- **Frenate vere PERSE** (prima le prendeva): 08:57.7 (3,8 km/h, 'nessuna'), 25:41.3 (3,4, 'nessuna'), 26:08.7 (4,3, curva),
  26:53.3 (9,1, 'nessuna'), 26:59.3 (8,3, 'nessuna'), 28:24.0 (11,6, 'stretto': persona/bici a 12 m sul bordo sx + muri, Asmile
  fa solo sterzo B1/B4). La policy di prima le prendeva quasi tutte con EMERGENZE per muri/oggetti a 0,5-2 m (motivo dubbio),
  ma restano perse: **una frenata vera persa pesa piu' di 15 frenate in piu' tolte**. Da guardare con Daniele.
- Emergenze del nuovo Asmile (6 contate in moto; fra queste): auto contro nel vicolo a 1,7-3,7 m (27:12, 27:32, 28:40), muro a
  6,2 m (28:18), Persone accanto alla bici a 0,6 m mentre si riparte piano (08:53 guardato a occhio: vera; 28:51 NON VERIFICATO). Da fermi ci sono altre E1 per le Persone accanto alla bici
  (19:46-22:31, v = 0): non contano come frenate ma a bordo andrebbero tolte (a v = 0 non serve frenare).
- **C6 sul giro nuovo**: 305 fotogrammi con oggetti "da tenere d'occhio", 4 episodi C6, 3 con azione: 26:26.9 rallenta (veicolo
  13,8 m), **27:10.4 frena_dolce (veicolo 8,8 m nel vicolo "entra fra 0,1 s") 1,5 s prima della frenata di Daniele 27:11.9
  'veicolo'** (un fotogramma guardato: l'auto c'e' davvero davanti a sinistra; che si muova di lato NON VERIFICATO), 28:52.6 rallenta
  (persona 2,6 m). Ingressi veri visti prima: **1 probabile su 3** (gli altri 2 NON VERIFICATI a occhio).
- Sul 151327 (taratura): C6 vede il camion entrare da 07:53.6 (freccia gialla), rallenta da 07:54.6, nessuno stop finto; Daniele in
  quel momento frena davvero (la striscia rossa nel video).

Video (h264, resa v3 + C6: cerchio e freccia GIALLA = a lato e si muove verso di noi; ARANCIO = entra prima che passiamo; scritta
"riga non confermata" grigia per le linee non confermate): `asmile-loggers/_confronti_arancione/session_20261130_155957_39cced83_v4.mp4`
e `session_20261201_151327_v4.mp4` (+ .md); copie leggere in `~/Desktop/asmile_v3_video/`.

### Cosa resta (06/12 sera)
- Le 6 frenate perse sul giro nuovo (lente fra i muri, 'nessuna'): serve il parere di Daniele (prudenza giusta o no?).
- E1 da fermi per Persone accanto alla bici: togliere le emergenze a v < 0,3 m/s (regola nuova, NON fatta: avrebbe cambiato i parametri congelati).
- C6: un solo caso vero-probabile sul giro nuovo; serve un giro con traffico che entra (incroci, auto che escono dai parcheggi).
- Serve un giro NUOVO di Daniele mai usato da nessuna parte (neanche per regole_da_daniele) per una prova davvero pulita.

## 2. Come frena Daniele (sensori, 13/11 → 03/12)
| tipo | n | parte da (mediana, p10-p90) | decel media | decel picco | spazio | durata |
|---|---|---|---|---|---|---|
| fino a fermarsi | 126 | 8,3 km/h (3,9-12,8) | 0,61 m/s² (0,34-0,92) | 1,10 m/s² (0,62-1,73) | 4,4 m (1,1-12,1) | 3,4 s |
| rallentamento | 301 | 10,7 km/h (7,8-13,8) → 6,6 | 0,41 m/s² (0,26-0,66) | 0,71 m/s² (0,42-1,26) | 5,7 m | 2,4 s |

Daniele frena DOLCE: anche il p90 del picco è sotto 1,8 m/s². Le soglie della proposta del 13/11 (1,5 m/s² di frenata) e
quelle proposte da me il 05/12 (0,8/1,5) sono più forti di lui.

Perché (296 frenate lette dai video): stop 47, passaggio stretto 37, veicolo 34, curva 17, persona/bici 16, nessuna causa visibile 145.
→ Regole per causa coi numeri di Daniele FATTE (05/12, commit a6680d1c): training/freno/regole_da_daniele.md/.json (stop: inizio quando la decel necessaria ≥ 0,68 m/s², tenuta 0,68-1,6; veicolo TTC 1,3 s; persona 1,5 s; varchi 1,10-1,30 a 2,57 m/s; curve a_lat p90 1,31 m/s²)


## 3. A che distanza frena per velocità (proposta 13/11, mai validata)
| km/h | frena entro | rallenta entro | solidità (n) |
|---|---|---|---|
| 3 | 3,0 m | 4,5 m | debole (3) |
| 5 | 4,5 m | 6,7 m | media (8) |
| 8 | 6,7 m | 10,1 m | debole (3) |
| 10 | 8,4 m | 12,6 m | segnaposto (2) |
| 12-25 | 10-21 m | 15-32 m | segnaposto (0) |
Sopra 9,5 km/h non c'erano dati puliti: da rifare con le 427 frenate di oggi.

## 4. A che distanza resta dalle cose di lato (dal bordo bici)
| velocità | muri: p10 / mediana | altri oggetti: p10 / mediana | n |
|---|---|---|---|
| 4-9 km/h | 0,20 / 0,99 m | -0,03 / 0,61 m | 162 / 176 |
| 9-14 km/h | 0,42 / 1,15 m | -0,05 / 0,72 m | 600 / 683 |
| 14-22 km/h | 0,51 / 1,15 m | 0,03 / 0,60 m | 131 / 69 |
Dai muri sta più lontano quando va più veloce (p10 da 0,20 a 0,51 m); dagli oggetti tiene circa 0,6-0,7 m.

## 5. Come curva (163 sterzate)
- Sterzo tipico 26° (9-46°), girato a 32 °/s (19-58), imbardata 33 °/s, raggio mediano 4 m.
- Velocità per raggio: < 5 km/h raggio 2,6 m; 5-10 km/h 4,0 m; 10-15 km/h 6,5 m.
- Accelerazione laterale che tiene: 0,6 m/s² piano, 1,0 a 5-10 km/h, 1,6 a 10-15 km/h; p98 1,9 m/s² → regola v_max(curva) = √(a_lat / k).
- Curva verso piazza Salis (8 passaggi): entra a 13 km/h, scende a ~9,4 km/h nel punto più stretto, esce a ~11 km/h.
- Curva casa a sinistra: ~60° in 8 s a 10-11 km/h, minimo 7-9 km/h, sterzo max 10-16°.
- Sterzo → curva (linea Tesla di #001): dritto vero +55 passi, rapporto 0,70 a destra e 0,645 a sinistra, a sinistra oltre 15° curva meno.

## 6. Come evita sterzando (41 casi)
Sterza a 8 km/h (4,5-11), quando l'ostacolo dritto è a 1,55 m (1,25-3,6), con 28° di sterzo (17-49).
Frena insieme: no 23, poco 13, forte 5 → di solito evita SENZA frenare.

## 7. Situazioni coperte dai video
Coperta: curva (15 giri). Scarse: ostacolo fermo 6, stop 5, pedone vicino 4, strada aperta 4, bici/pedoni in gruppo 2,
incrocio/stretto/veicolo in arrivo/curva cieca/manovra/auto ferma/arrivo 1. Mancanti: precedenza, semaforo, animale, cordolo,
sorpasso, persona al lavoro, inversione, poca luce.

## 8. Cosa manca / da decidere
- Regole per causa con i numeri di Daniele (in corso) e tabella del §3 rifatta con tutte le frenate.
- Dare precedenza, semafori, rotonde: non ci sono ancora né regole né abbastanza video.
- Ordine frena/sterza (C4) "provvisorio": da decidere a tavolino coi dati del §6.
- Tutte le regole vanno firmate da Daniele prima di entrare in Asmile (policy) e nella scheda del modello su HF.
