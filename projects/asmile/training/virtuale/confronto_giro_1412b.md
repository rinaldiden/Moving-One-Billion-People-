# Giro delle 16:38 del 14/12 (Asmile v1.2.5 su #001) - cosa dice il maestro a Daniele

Generato da `training/virtuale/confronto_giro_1412b.py analisi` (dati locali in asmile-loggers/_maestro_giro_1412b/, mai su git). Niente segmentazione SAM 3 (Daniele: tralasciarla): registri di bordo, sensori, VESC e video.
Episodi coi video: http://localhost:8765/casi/session_20261214_163805/episodi.html

## In parole semplici

**1. Freno: hai ragione, il freno non l'ha preso in mano nessuno.**
Asmile ha chiesto di frenare 39 volte in moto (B3 12, O1 9, SG 9, C1 5, S7 1, P5 1, P1 1, E3 1). Il limiter non ne ha ricevuta **nessuna**: per tutto il giro (13358 cicli) ha letto la richiesta come scaduta (av_vivo=False), sempre la stessa: numero 2615, quella delle 14:35:32 del giro di prima. Asmile intanto scriveva le sue, numerate da 1 a 1505.
Perche': nella v1.2.5 il limiter ha un filtro nuovo sulle richieste (freno_arbitro/stato_controllo.py, QosRichieste.filtra, righe 95-109). Il filtro tiene il numero piu' alto visto e scarta come 'fuori ordine' ogni richiesta con numero piu' basso; al suo posto rimette la vecchia. Il file delle richieste (/run/asmile/avoid_collision.json) era rimasto in memoria dalle 14:35 col numero 2615. Il limiter l'ha letto appena partito, 4 s prima della prima richiesta di Asmile (16:38:08); in piu' nel primo secondo comandava il backup (arbitro: sorgente 2 dalle 16:38:04,4 alle 16:38:05,5) e il suo stato del filtro passa al limiter. Asmile, ripartito, conta da 1, e 1..1505 e' sempre meno di 2615: tutte scartate. La richiesta vecchia era scaduta, quindi niente frenata. Il freno si e' mosso solo per il limite di velocita' del limiter (massimo 25 gradi; la pinza morde da 35).
Le frenate le hai fatte tu: 7 tue frenate viste dai sensori; 7 frenate chieste da Asmile hanno una tua frenata entro 2 s. Tabella sotto.
Da correggere (proposta, niente toccato sul Pi): il filtro deve ripartire quando riparte Asmile (numero piu' basso ma t_mono piu' nuovo = sessione nuova), e all'ON il file vecchio va tolto.

**2. Sterzo: interviene male, e si vede perche'.**
Asmile ha chiesto 40 corse. Il motore si e' mosso davvero in 26; le altre 14 si sono fermate in pochi millisecondi con 'VERSO SBAGLIATO': l'encoder si muove di 10-40 passi (0,1-0,4 gradi) dall'altra parte, per la mano o una vibrazione, e il servizio molla subito.
Delle 26 corse vere, confrontate con dove sei passato davvero (ruota + giroscopio contro il corridoio di Asmile, zero 7680): giusto 14, non serviva (sei andato dritto lungo il corridoio) 9, non misurabile (meno di 4,5 m percorsi) 2, lato sbagliato 1.
Cause delle corse non giuste: (d) S8 soglia: tu tieni il muro piu' vicino: 7; (d) regola S8: lato sbagliato: 1; (d) regola B3: correzione non necessaria: 1; (d) regola SG: correzione non necessaria: 1.
In 6 corse il motore ha spinto per 2 s con corrente alta senza arrivare: il manubrio lo tenevi tu (o attrito). Il servizio ha mollato da solo dopo 2 s.
Tabella corsa per corsa sotto.

**3. Ritardo, carico, on-check.**
- Ritardo per richiesta: righe `latenza_richiesta` del limiter = 0. Il limiter le scrive solo quando riceve una richiesta viva, quindi oggi nessuna: decisione->letta, letta->comando e comando->morso **non misurabili**. Lato Asmile (in moto, 1022 campioni): foto->decisione 136 ms (p95 177, max 210), catena di bordo 110 ms (p95 134, max 176) (segmentazione 182 ms (p95 218, max 322), distanza 107 ms (p95 131, max 172)).
- Carico del Pi nel giro: load fino a 6.65 (mediana 4.56), temperatura max 63.9 gradi, frequenza min 2400 MHz. CPU per servizio (mediana/max %): asmile 222/247, backup 17/67, sterzo_asmile 11/18, limiter 10/12, arbitro 8/13, sensor_hub 6/8, master 0/2, on_check 0/1, registratore 0/0.
- On-check (2026-12-14 16:39:43, 100.0 s): ok=True, promossa a buona=True. Ha promosso perche' guarda solo che i processi siano vivi e fermi (master, limiter, arbitro armato, sorgente master, servizi attivi, sterzo legge ON, file aperti piatti). Non guarda se il limiter **riceve** le richieste di Asmile (av_vivo, av_seq che sale): il freno sordo per lui era 'tutto a posto'. Proposta: on-check con 'almeno una richiesta viva letta dal limiter e av_seq uguale al seq di Asmile' nei 100 s.

## Frenate chieste da Asmile in moto

| ora | s | regola | motivo | Asmile km/h | seq Asmile | doveva fare il freno | limiter legge | freno fatto | tu | km/h 2 s dopo |
|---|---|---|---|---|---|---|---|---|---|---|
| 16:38:52 | 0.0 | B3 | muri 1.8 m davanti in curva, niente passaggio: frena fino a fermi + st | 2.6 | 257-257 | frenare a 1.60 m/s2 fino a 0 km/h: 0.5 s, 0.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 0.0 |
| 16:39:02 | 0.0 | B3 | muri 1.8 m davanti in curva, niente passaggio: frena fino a fermi + st | 2.4 | 308-308 | frenare a 1.60 m/s2 fino a 0 km/h: 0.4 s, 0.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 0.0 |
| 16:39:03 | 0.0 | B3 | muri 1.9 m davanti in curva, niente passaggio: frena fino a fermi | 2.8 | 312-312 | frenare a 1.60 m/s2 fino a 0 km/h: 0.5 s, 0.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 0.0 |
| 16:39:16 | 0.0 | O1 | griglia 1.8 m al centro: decel 1.60 | 6.8 | 399-399 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 5.9 |
| 16:39:17 | 0.0 | O1 | griglia 1.8 m al centro: decel 1.60 (tenuta 1.0 s, causa sparita) | pr | 5.3 | 404-404 | frenare a 1.60 m/s2 fino a 0 km/h: 0.9 s, 0.7 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 8.4 |
| 16:39:26 | 0.0 | S7 | sopra 15 km/h | 15.6 | 452-452 | frenare a 0.50 m/s2 fino a 11 km/h: 2.8 s, 10.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 8 gradi (limite, nessuno) | - | 9.9 |
| 16:39:29 | 0.2 | C1 | curva raggio 5.5 m: max 10 km/h | 10.7 | 469-470 | frenare a 0.50 m/s2 fino a 6 km/h: 2.9 s, 6.5 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:39:29 10.3->10.7 km/h (1.47 m/s2) | 11.0 |
| 16:39:30 | 0.67 | B3 | muri 3.7 m davanti in curva, niente passaggio: frena fino a fermi (ten | 10.9 | 475-479 | frenare a 1.60 m/s2 fino a 0 km/h: 1.9 s, 2.9 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 10.3 |
| 16:39:40 | 0.67 | B3 | muri 5.0 m davanti in curva, niente passaggio: frena fino a fermi + st | 8.1 | 539-543 | frenare a 1.60 m/s2 fino a 0 km/h: 1.4 s, 1.6 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.0 |
| 16:39:43 | 0.0 | O1 | bidone 4.6 m al centro: decel 1.60 | 7.2 | 552-552 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.7 |
| 16:39:44 | 0.0 | O1 | bidone 3.5 m al centro: decel 0.94 (tenuta 1.1 s, causa sparita) | pri | 6.9 | 558-558 | frenare a 0.94 m/s2 fino a 0 km/h: 2.0 s, 2.0 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 6.8 |
| 16:39:50 | 0.0 | B3 | muri 3.5 m davanti in curva, niente passaggio: frena fino a fermi | 7.3 | 599-599 | frenare a 1.60 m/s2 fino a 0 km/h: 1.3 s, 1.3 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:39:51 7.3->2.2 km/h (2.38 m/s2) | 0.2 |
| 16:39:51 | 0.0 | O1 | muri 2.9 m al centro: decel 1.18 | 6.5 | 605-605 | frenare a 1.18 m/s2 fino a 0 km/h: 1.5 s, 1.4 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:39:51 7.3->2.2 km/h (2.38 m/s2) | 0.0 |
| 16:39:58 | 0.0 | C1 | curva raggio 3.6 m: max 8 km/h | 8.8 | 642-642 | frenare a 0.50 m/s2 fino a 4 km/h: 2.8 s, 4.9 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 10.0 |
| 16:39:59 | 0.0 | C1 | curva raggio 3.7 m: max 8 km/h | 9.3 | 650-650 | frenare a 0.50 m/s2 fino a 4 km/h: 3.1 s, 5.6 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 9.9 |
| 16:40:00 | 0.0 | C1 | curva raggio 4.4 m: max 9 km/h | 10.1 | 657-657 | frenare a 0.50 m/s2 fino a 4 km/h: 3.5 s, 6.8 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 9.2 |
| 16:40:01 | 0.0 | C1 | curva raggio 4.6 m: max 9 km/h | 9.6 | 662-662 | frenare a 0.50 m/s2 fino a 4 km/h: 3.3 s, 6.0 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 8.4 |
| 16:40:07 | 1.53 | P5 | varco 0.08 m < 1,10 a 1.5 m | 5.0 | 696-704 | frenare a 1.60 m/s2 fino a 0 km/h: 0.9 s, 0.6 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.8 |
| 16:40:15 | 0.6 | O1 | paletto 8.3 m al centro: decel 1.15 | 10.9 | 745-748 | frenare a 1.15 m/s2 fino a 0 km/h: 2.6 s, 4.0 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 10.3 |
| 16:40:23 | 0.0 | B3 | muri 5.5 m davanti in curva, niente passaggio: frena fino a fermi + st | 9.7 | 787-787 | frenare a 1.60 m/s2 fino a 0 km/h: 1.7 s, 2.3 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:40:24 9.5->6.1 km/h (1.05 m/s2) | 5.9 |
| 16:40:24 | 0.2 | B3 | muri 3.3 m davanti in curva, niente passaggio: frena fino a fermi (ten | 8.7 | 793-794 | frenare a 1.60 m/s2 fino a 0 km/h: 1.5 s, 1.8 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:40:24 9.5->6.1 km/h (1.05 m/s2) | 7.1 |
| 16:40:26 | 0.0 | O1 | vetrina 4.5 m al centro: decel 0.74 | 5.5 | 800-800 | frenare a 0.74 m/s2 fino a 0 km/h: 2.1 s, 1.6 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 8.0 |
| 16:40:27 | 0.0 | O1 | vetrina 4.5 m al centro: decel 0.74 (tenuta 1.1 s, causa sparita) | pr | 7.1 | 806-806 | frenare a 0.74 m/s2 fino a 0 km/h: 2.7 s, 2.6 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.6 |
| 16:40:35 | 0.0 | B3 | muri 3.2 m davanti in curva, niente passaggio: frena fino a fermi | 7.8 | 852-852 | frenare a 1.60 m/s2 fino a 0 km/h: 1.4 s, 1.5 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 5.1 |
| 16:40:36 | 0.0 | B3 | muri 2.8 m davanti in curva, niente passaggio: frena fino a fermi (ten | 7.3 | 858-858 | frenare a 1.60 m/s2 fino a 0 km/h: 1.3 s, 1.3 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 6.3 |
| 16:40:41 | 0.0 | P1 | bici 11.9 m sul bordo, niente posto di lato: passa piano | 7.5 | 883-883 | frenare a 0.50 m/s2 fino a 2 km/h: 2.8 s, 3.9 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.6 |
| 16:40:47 | 0.0 | SG | persona 11.0 m davanti a 11.0 m, chiudo a 2.3 m/s: tengo 4.8 m (decel  | 8.3 | 916-916 | frenare a 0.79 m/s2 fino a 0 km/h: 2.9 s, 3.4 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 8.0 |
| 16:40:48 | 0.0 | SG | bici 8.2 m davanti a 8.2 m, chiudo a 2.2 m/s: tengo 4.7 m (decel 0.85) | 7.9 | 923-923 | frenare a 0.85 m/s2 fino a 0 km/h: 2.6 s, 2.8 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 6.9 |
| 16:40:49 | 0.0 | SG | persona 8.7 m davanti a 8.7 m, chiudo a 2.2 m/s: tengo 4.7 m (decel 0. | 7.9 | 929-929 | frenare a 0.78 m/s2 fino a 0 km/h: 2.8 s, 3.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 6.9 |
| 16:40:50 | 2.93 | SG | persona 6.5 m davanti a 6.5 m, chiudo a 1.9 m/s: tengo 4.4 m (decel 1. | 7.1 | 934-948 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 0.0 |
| 16:40:57 | 0.0 | SG | persona 1.2 m davanti a 1.2 m, chiudo a 1.0 m/s: tengo 3.5 m (decel 1. | 3.2 | 969-969 | frenare a 1.60 m/s2 fino a 0 km/h: 0.6 s, 0.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 2.8 |
| 16:41:06 | 0.0 | O1 | muri 3.1 m al centro: decel 1.60 | 6.9 | 1020-1020 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 6.1 |
| 16:41:19 | 0.4 | B3 | muri 2.9 m davanti in curva, niente passaggio: frena fino a fermi | 6.8 | 1088-1090 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 3.7 |
| 16:41:21 | 0.0 | B3 | muri 2.0 m davanti in curva, niente passaggio: frena fino a fermi | 4.6 | 1096-1096 | frenare a 1.60 m/s2 fino a 0 km/h: 0.8 s, 0.5 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 4.4 |
| 16:41:58 | 0.0 | SG | bici 13.3 m davanti a 13.3 m, chiudo a 2.7 m/s: tengo 5.2 m (decel 0.7 | 9.8 | 1313-1313 | frenare a 0.77 m/s2 fino a 0 km/h: 3.5 s, 4.8 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 8.7 |
| 16:41:59 | 0.0 | SG | persona 9.6 m davanti a 9.6 m, chiudo a 2.6 m/s: tengo 5.6 m (decel 0. | 9.2 | 1318-1318 | frenare a 0.99 m/s2 fino a 0 km/h: 2.6 s, 3.3 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (anti_impuntata, nessuno) | - | 8.5 |
| 16:42:00 | 0.0 | SG | bici 7.8 m davanti a 7.8 m, chiudo a 2.4 m/s: tengo 4.9 m (decel 1.37) | 8.7 | 1324-1324 | frenare a 1.37 m/s2 fino a 0 km/h: 1.8 s, 2.1 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | - | 7.4 |
| 16:42:01 | 0.2 | E3 | freno tenuto 3.0 s: con la decel misurata 0.00 m/s2 si ferma in 59.0 m | 8.7 | 1328-1329 | frenare a 2.50 m/s2 fino a 0 km/h: 1.0 s, 1.2 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:42:03 7.4->2.8 km/h (2.62 m/s2) | 5.2 |
| 16:42:02 | 0.2 | SG | persona 1.9 m davanti a 1.9 m, chiudo a 2.1 m/s: tengo 4.6 m (decel 1. | 7.5 | 1334-1335 | frenare a 2.50 m/s2 fino a 0 km/h: 0.8 s, 0.9 m (freno sopra 35 gradi) | scaduta, seq 2615 | 0 gradi (nessuno) | 16:42:03 7.4->2.8 km/h (2.62 m/s2) | 0.0 |

## Tue frenate (decelerazione che il freno non spiega, ruota e IMU d'accordo)

| ora | s | km/h | decel picco | angolo freno | Asmile in quel momento |
|---|---|---|---|---|---|
| 16:39:29 | 1.19 | 10.3 -> 10.7 | 1.47 | 0.0 | niente [-] libero |
| 16:39:51 | 0.5 | 7.3 -> 2.2 | 2.38 | 0.0 | frena_dolce [B3] muri 3.5 m davanti in curva, niente passaggio: frena fino a fermi (ten |
| 16:40:04 | 0.7 | 8.4 -> 2.0 | 2.77 | 0.0 | allerta [S8] margine dx 0.10 m < 0.41 | sterzo sx tolto: dx 0.7 s fa (isteresi) |
| 16:40:24 | 0.9 | 9.5 -> 6.1 | 1.05 | 0.0 | frena_dolce [B3] muri 3.7 m davanti in curva, niente passaggio: frena fino a fermi |
| 16:40:30 | 0.7 | 7.6 -> 3.5 | 1.66 | 0.0 | niente [-] libero |
| 16:41:35 | 0.7 | 6.0 -> 2.8 | 1.76 | 0.0 | niente [-] libero |
| 16:42:03 | 0.7 | 7.4 -> 2.8 | 2.62 | 0.0 | emergenza [E1] collisione con persona 1.5 m: dolce non basta (6.1) |

## Corse di sterzo (tutte; 'vera' = il motore ha spinto e l'encoder si e' mosso)

Manubrio in gradi dal dritto (zero 7680, + = destra). Giroscopio: gz medio nella corsa e 2 s dopo (negativo = destra). Scarto vero: di quanto sei passato a destra (+) del corridoio di Asmile fra 1,5 e 4,5 m.

| ora | lato | regola | perche' | km/h | vera | chiesti | VESC fatti | esito | A max | manubrio prima->fine->2 s | gira | scarto vero m | giudizio | tu | causa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 16:38:50 | dx | S8 | margine sx 0.21 m < 0.37 | 4.6 | no | 5.94 | -0.11 | STOP | 0.0 | +11.9 -> +10.8 -> +16.0 | dritto (-0) | - | non misurabile (meno di 4,5 m percorsi) | - | non partita: nei primi 3 cicli l'encoder si e' mosso di -11 passi (0.11 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:39:14 | dx | S8 | margine sx 0.19 m < 0.40 | 7.5 | si | 5.19 | 3.96 | STOP_SERVIZIO | 14.43 | -5.2 -> -1.1 -> +11.8 | dritto (-1) | -0.15 | lato sbagliato | si_oppone | (d) regola S8: lato sbagliato |
| 16:39:16 | dx | S8 | margine sx 0.15 m < 0.40 | 7.0 | si | 6.0 | 6.24 | SUPERATO | 5.98 | +8.6 -> +14.9 -> -3.5 | dx (-7) | 0.3 | giusto | riporta il manubrio dopo la correzione | - |
| 16:39:18 | dx | O1 | griglia 1.8 m al centro: decel 1.60 (tenuta 1.2 s, causa spa | 4.6 | no | 4.51 | -0.11 | STOP | 0.0 | +11.8 -> +11.6 -> -4.6 | sx (+3) | -0.48 | lato sbagliato | - | non partita: nei primi 10 cicli l'encoder si e' mosso di -11 passi (0.11 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:39:25 | sx | S8 | margine dx 0.34 m < 0.38 | 12.1 | si | 1.44 | -1.65 | SUPERATO | 8.39 | +0.2 -> -1.2 -> -0.1 | sx (+4) | -0.14 | giusto | - | - |
| 16:39:27 | sx | S7 | sopra 15 km/h + sterzo sx 0.24 m (S8) | 11.1 | no | 1.34 | 0.13 | STOP | 0.15 | -1.9 -> -1.6 -> -17.7 | sx (+10) | -0.05 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 22 cicli l'encoder si e' mosso di +13 passi (0.13 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:39:29 | sx | B3 | muri 3.8 m davanti in curva: rallenta dolce e sterza piano s | 10.9 | si | 6.0 | -1.98 | STOP_SERVIZIO | 22.1 | -20.0 -> -21.6 -> -1.0 | sx (+15) | -0.61 | giusto | si_oppone | - |
| 16:39:36 | dx | S8 | margine sx 0.28 m < 0.41 | 10.0 | no | 2.84 | -0.18 | STOP | 0.0 | +0.3 -> -0.0 -> +3.6 | dritto (-0) | -0.09 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 5 cicli l'encoder si e' mosso di -18 passi (0.18 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:39:41 | sx | B3 | muri 5.0 m davanti in curva, niente passaggio: frena fino a  | 7.9 | si | 5.93 | -6.26 | SUPERATO | 2.92 | +4.1 -> -2.4 -> -18.1 | sx (+12) | -0.37 | giusto | - | - |
| 16:39:51 | sx | B3 | muri 3.5 m davanti in curva, niente passaggio: frena fino a  | 7.1 | si | 6.0 | -4.26 | STOP_SERVIZIO | 8.5 | +3.0 -> -0.9 -> +12.5 | dritto (+2) | - | non misurabile (meno di 4,5 m percorsi) | riporta il manubrio dopo la correzione | - |
| 16:39:58 | sx | B2 | muri 8.1 m sul bordo dx: sterzo 0.50 m | 7.5 | no | 6.0 | 0.4 | STOP | 0.0 | -10.8 -> -9.8 -> -32.3 | sx (+35) | - | non misurabile (meno di 4,5 m percorsi) | - | non partita: nei primi 2 cicli l'encoder si e' mosso di +41 passi (0.40 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:40:04 | dx | B3 | muri 4.3 m davanti in curva: sterza piano dx (passaggio) | 8.3 | no | 6.0 | -0.13 | STOP | 0.0 | +14.3 -> +14.1 -> -1.0 | dx (-3) | -0.61 | lato sbagliato | - | non partita: nei primi 16 cicli l'encoder si e' mosso di -13 passi (0.13 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:40:05 | dx | S8 | margine sx 0.34 m < 0.39 | 3.9 | no | 1.65 | -0.1 | STOP | 0.0 | -1.2 -> -1.2 -> +3.8 | sx (+3) | -2.34 | lato sbagliato | - | non partita: nei primi 6 cicli l'encoder si e' mosso di -10 passi (0.10 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:40:15 | dx | B1 | fioriera 11.0 m sul bordo sx: sterzo 0.43 m | 10.4 | no | 5.49 | -0.11 | STOP | 0.47 | -1.9 -> -2.0 -> +5.5 | dritto (+2) | -0.1 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 38 cicli l'encoder si e' mosso di -11 passi (0.11 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:40:19 | dx | S8 | margine sx 0.18 m < 0.44 | 10.5 | si | 3.59 | 2.63 | ARRIVATO | 10.88 | -2.3 -> +0.2 -> +2.3 | dritto (+1) | 0.03 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:40:24 | dx | B3 | muri 5.5 m davanti in curva, niente passaggio: frena fino a  | 9.5 | si | 4.58 | 4.18 | ARRIVATO | 6.1 | -4.9 -> -0.8 -> +22.8 | dx (-5) | 0.02 | non serviva (sei andato dritto lungo il corridoio) | - | (d) regola B3: correzione non necessaria |
| 16:40:25 | dx | B1 | muri 1.9 m sul bordo sx: sterzo 0.38 m | 6.0 | si | 6.0 | 6.2 | SUPERATO | 3.56 | +0.5 -> +7.2 -> +18.6 | dx (-19) | 0.75 | giusto | - | - |
| 16:40:28 | dx | B3 | muri 2.3 m davanti in curva: sterza piano dx (passaggio) | 7.9 | si | 6.0 | 2.22 | STOP_SERVIZIO | 17.37 | +17.9 -> +19.9 -> -22.0 | dx (-8) | 0.72 | giusto | si_oppone | - |
| 16:40:33 | dx | S8 | margine sx 0.20 m < 0.37 | 5.9 | si | 6.0 | 6.22 | SUPERATO | 3.91 | +3.0 -> +9.4 -> -17.8 | dritto (-1) | 0.12 | giusto | riporta il manubrio dopo la correzione | - |
| 16:40:36 | dx | B3 | muri 2.8 m davanti in curva, niente passaggio: frena fino a  | 7.8 | si | 5.98 | 6.24 | SUPERATO | 6.08 | -3.8 -> +3.2 -> +15.8 | dx (-13) | 0.7 | giusto | - | - |
| 16:40:39 | sx | S8 | margine dx 0.11 m < 0.39 | 6.5 | si | 6.0 | -6.25 | SUPERATO | 9.6 | +7.8 -> +2.5 -> -5.9 | sx (+12) | -0.74 | giusto | - | - |
| 16:40:49 | dx | SG | bici 4.8 m davanti a 4.8 m, chiudo a 2.2 m/s: tengo 4.7 m (d | 7.3 | si | 5.56 | 5.84 | SUPERATO | 6.91 | -2.7 -> +3.0 -> -3.8 | dritto (+0) | 0.25 | giusto | riporta il manubrio dopo la correzione | - |
| 16:40:57 | sx | SG | persona 1.2 m davanti a 1.2 m, chiudo a 1.0 m/s: tengo 3.5 m | 3.8 | si | 2.46 | -2.71 | SUPERATO | 3.7 | -0.3 -> -3.4 -> -0.6 | sx (+6) | -0.54 | giusto | riporta il manubrio dopo la correzione | - |
| 16:41:02 | dx | S8 | margine sx 0.31 m < 0.39 | 6.3 | si | 2.61 | 2.9 | SUPERATO | 3.77 | +0.1 -> +2.6 -> +0.4 | dritto (-1) | 0.03 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:04 | dx | S8 | margine sx 0.18 m < 0.40 | 7.4 | no | 6.0 | -0.18 | STOP | 0.0 | -1.7 -> -2.0 -> +4.0 | sx (+4) | -0.23 | lato sbagliato | - | non partita: nei primi 2 cicli l'encoder si e' mosso di -18 passi (0.18 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:06 | dx | S8 | margine sx 0.12 m < 0.40 | 7.3 | si | 6.0 | 3.25 | STOP_SERVIZIO | 8.85 | +0.5 -> +3.6 -> -1.2 | dritto (+0) | 0.02 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:14 | dx | S8 | margine sx 0.10 m < 0.40 | 6.6 | si | 6.0 | 2.61 | STOP_SERVIZIO | 14.38 | +2.8 -> +3.9 -> +3.4 | dritto (+1) | 0.06 | non serviva (sei andato dritto lungo il corridoio) | si_oppone | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:16 | dx | S8 | margine sx 0.19 m < 0.37 | 5.7 | si | 6.0 | 3.76 | STOP_SERVIZIO | 9.26 | +0.5 -> +3.7 -> +3.2 | dritto (-1) | 0.07 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:19 | dx | S8 | margine sx 0.21 m < 0.39 | 6.3 | si | 5.86 | 6.1 | SUPERATO | 7.68 | +5.6 -> +11.1 -> +10.6 | dx (-5) | 0.2 | giusto | - | - |
| 16:41:22 | dx | S8 | margine sx 0.11 m < 0.36 | 3.9 | si | 6.0 | 6.31 | SUPERATO | 7.21 | +3.9 -> +11.3 -> +1.1 | dritto (-2) | 0.13 | giusto | riporta il manubrio dopo la correzione | - |
| 16:41:23 | dx | S8 | margine sx 0.28 m < 0.36 | 5.1 | no | 3.04 | -0.14 | STOP | 0.01 | +1.7 -> +1.2 -> +1.4 | dritto (+2) | -0.25 | lato sbagliato | - | non partita: nei primi 8 cicli l'encoder si e' mosso di -14 passi (0.14 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:24 | dx | S8 | margine sx 0.24 m < 0.37 | 5.4 | si | 4.95 | 1.74 | STOP_SERVIZIO | 15.52 | +1.0 -> +1.7 -> -0.4 | sx (+5) | -0.03 | non serviva (sei andato dritto lungo il corridoio) | si_oppone | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:32 | dx | B1 | muri 3.0 m sul bordo sx: sterzo 0.17 m | 4.2 | no | 6.0 | -0.2 | STOP | 0.0 | -1.8 -> -4.3 -> +42.4 | dx (-16) | - | non misurabile (meno di 4,5 m percorsi) | - | non partita: nei primi 2 cicli l'encoder si e' mosso di -20 passi (0.20 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:42 | dx | B3 | muri 4.0 m davanti in curva: sterza piano dx (passaggio) | 6.8 | no | 6.0 | -0.1 | STOP | 0.02 | +8.3 -> +8.0 -> +0.4 | dx (-4) | -0.1 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 4 cicli l'encoder si e' mosso di -10 passi (0.10 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:46 | dx | S8 | margine sx 0.36 m < 0.44 | 9.0 | si | 1.09 | 1.31 | SUPERATO | 1.39 | +1.8 -> +3.0 -> -10.3 | sx (+5) | -0.01 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 16:41:47 | sx | B4 | muri 6.4 m al centro, passaggio a sx: sposta 0.88 m | 9.0 | si | 6.0 | -5.15 | STOP_SERVIZIO | 9.49 | -5.3 -> -10.4 -> -0.3 | sx (+12) | -0.34 | giusto | riporta il manubrio dopo la correzione | - |
| 16:41:54 | dx | B1 | muri 8.3 m sul bordo sx: sterzo 0.36 m | 9.3 | no | 6.0 | -0.1 | STOP | 0.0 | -0.2 -> +0.1 -> -3.3 | dritto (-1) | 0.05 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 2 cicli l'encoder si e' mosso di -10 passi (0.10 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:57 | dx | S8 | margine sx 0.28 m < 0.44 | 10.1 | no | 2.19 | -0.12 | STOP | 0.0 | -5.2 -> -5.0 -> -2.6 | dritto (+3) | 0.01 | non serviva (sei andato dritto lungo il corridoio) | - | non partita: nei primi 4 cicli l'encoder si e' mosso di -12 passi (0.12 gradi) dall'altra parte e il servizio si ferma ('VERSO SBAGLIATO') |
| 16:41:59 | dx | SG | persona 9.6 m davanti a 9.6 m, chiudo a 2.6 m/s: tengo 5.6 m | 8.2 | si | 6.0 | 1.49 | STOP_SERVIZIO | 21.97 | +1.4 -> +2.3 -> -11.8 | sx (+6) | 0.05 | non serviva (sei andato dritto lungo il corridoio) | si_oppone | (d) regola SG: correzione non necessaria |
| 16:42:03 | sx | E1 | collisione con persona 1.0 m: dolce non basta (inf) + sterzo | 6.2 | si | 6.0 | -0.62 | STOP_SERVIZIO | 15.35 | -11.4 -> -12.0 -> -4.9 | sx (+4) | - | non misurabile (meno di 4,5 m percorsi) | - | - |

## Ritardo per frenata (lato Asmile)

| ora | regola | seq | foto->decisione ms | catena ms | letta dal limiter |
|---|---|---|---|---|---|
| 16:38:52 | B3 | 257 | 155.0 | 91.3 | no (scartata) |
| 16:39:02 | B3 | 308 | 188.0 | 115.8 | no (scartata) |
| 16:39:03 | B3 | 312 | 155.0 | 100.2 | no (scartata) |
| 16:39:16 | O1 | 399 | 141.0 | 89.2 | no (scartata) |
| 16:39:17 | O1 | 404 | 141.0 | 103.0 | no (scartata) |
| 16:39:26 | S7 | 452 | 95.0 | 86.3 | no (scartata) |
| 16:39:29 | C1 | 469 | 141.0 | 121.1 | no (scartata) |
| 16:39:30 | B3 | 475 | 103.0 | 86.7 | no (scartata) |
| 16:39:40 | B3 | 539 | 136.0 | 102.7 | no (scartata) |
| 16:39:43 | O1 | 552 | 123.0 | 89.7 | no (scartata) |
| 16:39:44 | O1 | 558 | 136.0 | 99.0 | no (scartata) |
| 16:39:50 | B3 | 599 | 143.0 | 92.8 | no (scartata) |
| 16:39:51 | O1 | 605 | 129.0 | 132.3 | no (scartata) |
| 16:39:58 | C1 | 642 | 136.0 | 107.8 | no (scartata) |
| 16:39:59 | C1 | 650 | 122.0 | 114.3 | no (scartata) |
| 16:40:00 | C1 | 657 | 182.0 | 127.0 | no (scartata) |
| 16:40:01 | C1 | 662 | 129.0 | 106.2 | no (scartata) |
| 16:40:07 | P5 | 696 | 176.0 | 141.1 | no (scartata) |
| 16:40:15 | O1 | 745 | 136.0 | 116.5 | no (scartata) |
| 16:40:23 | B3 | 787 | 102.0 | 93.0 | no (scartata) |
| 16:40:24 | B3 | 793 | 115.0 | 123.5 | no (scartata) |
| 16:40:26 | O1 | 800 | 142.0 | 120.5 | no (scartata) |
| 16:40:27 | O1 | 806 | 135.0 | 115.0 | no (scartata) |
| 16:40:35 | B3 | 852 | 123.0 | 115.8 | no (scartata) |
| 16:40:36 | B3 | 858 | 136.0 | 115.4 | no (scartata) |
| 16:40:41 | P1 | 883 | 116.0 | 105.1 | no (scartata) |
| 16:40:47 | SG | 916 | 103.0 | 98.4 | no (scartata) |
| 16:40:48 | SG | 923 | 115.0 | 111.4 | no (scartata) |
| 16:40:49 | SG | 929 | 131.0 | 117.0 | no (scartata) |
| 16:40:50 | SG | 934 | 122.0 | 103.6 | no (scartata) |
| 16:40:57 | SG | 969 | 135.0 | 89.9 | no (scartata) |
| 16:41:06 | O1 | 1020 | 137.0 | 114.6 | no (scartata) |
| 16:41:19 | B3 | 1088 | 157.0 | 107.1 | no (scartata) |
| 16:41:21 | B3 | 1096 | 184.0 | 128.9 | no (scartata) |
| 16:41:58 | SG | 1313 | 120.0 | 101.6 | no (scartata) |
| 16:41:59 | SG | 1318 | 133.0 | 125.2 | no (scartata) |
| 16:42:00 | SG | 1324 | 166.0 | 117.5 | no (scartata) |
| 16:42:01 | E3 | 1328 | 120.0 | 96.1 | no (scartata) |
| 16:42:02 | SG | 1334 | 126.0 | 92.6 | no (scartata) |
