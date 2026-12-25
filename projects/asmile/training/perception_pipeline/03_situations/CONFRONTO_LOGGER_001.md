# Confronto logger <-> #001 per situazione

Aggiornato il 2026-12-25. Regola di Daniele (D042, 17/12): **da nessun logger Asmile impara a guidare**. I logger mostrano le situazioni e cosa fa chi guida; **la verita' e' #001**. Dove logger e #001 si comportano uguale il maestro impara; dove no, o #001 non ha ancora quella situazione, e' un dubbio: lo decide il maestro se le regole lo coprono, altrimenti va a Daniele (max 5).

## Come e' fatto il confronto (in breve)
- Per ogni episodio si guarda una finestra da 1,5 s prima a 1,5 s dopo (max 6 s di durata). Stessa regola per #001 e logger: **frena** = rallentamento di almeno 0.7 m/s2, **rallenta** da 0.4, **curva** = giro oltre 22 gradi/s, **ferma** = sta ferma (la bici ferma non e' guida e non conta nelle percentuali).
- #001: la velocita' viene dalla ruota (encoder) e la curva dal giroscopio. Logger02: tutto dalla IMU (accelerometro in avanti e imbardata); assi gia' calibrati con la visione del 23-24/11.
- "Concordano" = almeno 5 episodi in marcia per lato **e** quote di rallenta/frena e di curva entro 25 punti. Per #001 si usano solo gli episodi nati dalla scena (non quelli nati da una frenata di Daniele, che sono scelti proprio perche' c'e' una frenata: sono riportati a parte).

## Numeri
- Episodi #001 confrontabili (con sensori nella finestra): 444 (senza sensori: 1361).
- Episodi logger02: 1472, con reazione dalla IMU: 1353.
- Situazioni: manca_001 = 2, manca_logger = 3, no = 4, si = 2.

## Tabella

| situazione | #001 (verita') | logger02 | concordano | chi decide |
|---|---|---|---|---|
| stop_richiesto | 36 ep: frena forte 16, si ferma 9, frena forte + gira 3, prosegue 3 | 285 ep: prosegue 93, rallenta 38, frena forte + gira a destra 33, bici ferma 27 | no | maestro (regole) |
| pedone_vicino | 57 ep: frena forte 17, prosegue 17, rallenta 8, si ferma 6 | 119 ep: bici ferma 76, prosegue 13, rallenta + gira a sinistra 6, frena forte + gira a sinistra 5 | no | maestro (regole) |
| bici_pedone_gruppo | 20 ep: frena forte 10, si ferma 7, frena forte + gira 1, rallenta 1 | 77 ep: bici ferma 33, prosegue 10, frena forte + gira a destra 6, rallenta 5 | no | maestro (regole) |
| ostacolo_fermo | 100 ep: prosegue 33, frena forte 19, gira 15, frena forte + gira 9 | 61 ep: bici ferma 17, frena forte + gira a destra 8, rallenta + gira a sinistra 7, prosegue 6 | no | maestro (regole) |
| veicolo_in_arrivo | 21 ep: si ferma 10, frena forte 5, prosegue 3, rallenta 3 | 0 ep: nessun esempio | manca_logger | maestro (regole) |
| incrocio | 0 ep: nessun esempio | 0 ep: nessun esempio | manca_logger | nessuno (pochi dati) |
| curva | 0 ep: nessun esempio | 0 ep: nessun esempio | manca_logger | maestro (regole) |
| cordolo_marciapiede | 50 ep: gira 14, prosegue 9, frena forte 9, si ferma 8 | 154 ep: prosegue 37, frena forte + gira a sinistra 19, rallenta 18, bici ferma 17 | si | maestro (impara) |
| animale | 1 ep: si ferma 1 | 71 ep: bici ferma 65, prosegue 2, si ferma 1, frena forte 1 | manca_001 | **Daniele** |
| semaforo | 1 ep: frena forte 1 | 13 ep: prosegue 5, frena forte 3, rallenta 2, frena forte + gira a destra 1 | manca_001 | **Daniele** |
| strada_aperta | 64 ep: prosegue 38, rallenta 9, frena forte 6, gira 6 | 426 ep: bici ferma 180, prosegue 116, rallenta 34, frena forte + gira a sinistra 21 | si | maestro (impara) |

## Una situazione per volta

### stop_richiesto — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 88% (#001) contro 55% (logger), curva 15% contro 41%.
- #001 (verita'): 34 episodi in marcia in 9 sessioni; rallenta/frena 88%, frena forte 82%, curva 15%; decelerazione massima mediana 1.12 m/s2 (p90 1.81).
  - esempio #001: session_20261214_181315 t=16135304 ms, v 7.3 km/h, frena forte, decel max 1.43 m/s2
  - esempio #001: session_20261221_100308 t=4104200 ms, v 6.2 km/h, si ferma, decel max 1.81 m/s2
  - esempio #001: session_20261221_165542 t=168946 ms, v 8.2 km/h, frena forte, decel max 1.41 m/s2
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 1 (reazioni: frena forte + gira 1). Quando frena, decelerazione massima mediana 1.0 m/s2 su 1 frenate; sul logger quando frena 1.04 m/s2 su 72.
- Logger02: 258 episodi in marcia in 102 sessioni / 7 giorni; rallenta/frena 55%, curva 41%, ferma 9% (sul totale); decel max mediana 0.45 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=21.0 s, frena+curva_sx, decel max 1.18 m/s2, imbardata picco 40.2 dps
  - esempio logger: clip_20261211_113828/A_00004 t_video=30.0 s, rallenta+curva_dx, decel max 0.5 m/s2, imbardata picco -37.7 dps
  - esempio logger: clip_20261219_195939/A_00002 t_video=58.0 s, frena+curva_sx, decel max 0.72 m/s2, imbardata picco 30.3 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa stop (46 frenate di Daniele, a_inizio 0,68, ferma a 2,45 m dalla linea).

### pedone_vicino — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 65% (#001) contro 53% (logger), curva 16% contro 44%.
- #001 (verita'): 57 episodi in marcia in 9 sessioni; rallenta/frena 65%, frena forte 47%, curva 16%; decelerazione massima mediana 0.66 m/s2 (p90 1.81).
  - esempio #001: session_20261214_181315 t=16103304 ms, v 8.4 km/h, rallenta, decel max 0.56 m/s2
  - esempio #001: session_20261221_100308 t=4070200 ms, v 4.9 km/h, frena forte, decel max 1.23 m/s2
  - esempio #001: session_20261221_165542 t=402946 ms, v 7.0 km/h, frena forte, decel max 0.7 m/s2
- Logger02: 43 episodi in marcia in 75 sessioni / 10 giorni; rallenta/frena 53%, curva 44%, ferma 64% (sul totale); decel max mediana 0.5 m/s2.
  - esempio logger: clip_20261207_152309/A_00003 t_video=53.0 s, prosegue, decel max 0.06 m/s2, imbardata picco 1.4 dps
  - esempio logger: clip_20261210_113754/A_00000 t_video=10.0 s, rallenta+curva_sx, decel max 0.54 m/s2, imbardata picco 31.6 dps
  - esempio logger: clip_20261219_193456/A_00000 t_video=48.0 s, frena forte, decel max 0.75 m/s2, imbardata picco -16.6 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa persona_bici (16) + zone <5/5-10/>10 m di Daniele.

### bici_pedone_gruppo — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 95% (#001) contro 64% (logger), curva 5% contro 55%.
- #001 (verita'): 20 episodi in marcia in 7 sessioni; rallenta/frena 95%, frena forte 90%, curva 5%; decelerazione massima mediana 1.15 m/s2 (p90 1.85).
  - esempio #001: session_20261214_181315 t=16253304 ms, v 3.9 km/h, frena forte, decel max 1.8 m/s2
  - esempio #001: session_20261221_100308 t=4046200 ms, v 4.4 km/h, frena forte, decel max 1.57 m/s2
  - esempio #001: session_20261221_165542 t=404946 ms, v 3.2 km/h, si ferma, decel max 1.17 m/s2
- Logger02: 44 episodi in marcia in 51 sessioni / 5 giorni; rallenta/frena 64%, curva 55%, ferma 43% (sul totale); decel max mediana 0.54 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=0.0 s, rallenta+curva_sx, decel max 0.49 m/s2, imbardata picco 32.7 dps
  - esempio logger: clip_20261211_111935/A_00002 t_video=40.0 s, frena+curva_sx, decel max 1.14 m/s2, imbardata picco 33.1 dps
  - esempio logger: clip_20261217_120623/A_00004 t_video=19.0 s, prosegue, decel max 0.35 m/s2, imbardata picco -7.0 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa persona_bici (16): prudenza, velocita' bassa.

### ostacolo_fermo — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 52% (#001) contro 68% (logger), curva 32% contro 66%.
- #001 (verita'): 100 episodi in marcia in 12 sessioni; rallenta/frena 52%, frena forte 35%, curva 32%; decelerazione massima mediana 0.4 m/s2 (p90 1.36).
  - esempio #001: session_20261214_181315 t=16085304 ms, v 9.2 km/h, rallenta+curva, decel max 0.4 m/s2
  - esempio #001: session_20261219_180454 t=12074269 ms, v 5.6 km/h, gira, decel max 0.39 m/s2
  - esempio #001: session_20261221_170120 t=480323 ms, v 5.7 km/h, rallenta, decel max 0.69 m/s2
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 2 (reazioni: rallenta + gira 1, frena forte 1). Quando frena, decelerazione massima mediana 0.81 m/s2 su 1 frenate; sul logger quando frena 0.95 m/s2 su 17.
- Logger02: 44 episodi in marcia in 39 sessioni / 6 giorni; rallenta/frena 68%, curva 66%, ferma 28% (sul totale); decel max mediana 0.52 m/s2.
  - esempio logger: clip_20261207_152309/A_00002 t_video=57.0 s, frena+curva_dx, decel max 1.73 m/s2, imbardata picco -60.4 dps
  - esempio logger: clip_20261211_113828/A_00001 t_video=10.0 s, prosegue, decel max 0.26 m/s2, imbardata picco -13.6 dps
  - esempio logger: clip_20261219_193456/A_00002 t_video=51.0 s, frena+curva_sx, decel max 1.48 m/s2, imbardata picco 46.5 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): REGOLA FERREA frena sempre per evitare la collisione + muro = ostacolo se resta e si avvicina.

### veicolo_in_arrivo — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 21 episodi in marcia in 9 sessioni; rallenta/frena 86%, frena forte 71%, curva 0%; decelerazione massima mediana 1.14 m/s2 (p90 1.81).
  - esempio #001: session_20261214_181315 t=16124304 ms, v 2.6 km/h, frena forte, decel max 1.32 m/s2
  - esempio #001: session_20261221_100308 t=4216200 ms, v 4.2 km/h, si ferma, decel max 1.81 m/s2
  - esempio #001: session_20261221_170120 t=464323 ms, v 3.4 km/h, frena forte, decel max 0.9 m/s2
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa veicolo (30 frenate).

### incrocio — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001: nessun episodio in marcia con sensori per questa situazione.
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 1 (reazioni: si ferma 1). Quando frena, decelerazione massima mediana 1.84 m/s2 su 1 frenate.
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.

### curva — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001: nessun episodio in marcia con sensori per questa situazione.
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 90 (reazioni: gira 45, rallenta + gira 15, frena forte + gira 15, prosegue 6). Quando frena, decelerazione massima mediana 1.29 m/s2 su 22 frenate.
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa curva (17); curva = sterzata vera, non frenata.

### cordolo_marciapiede — concordano: **si**
- quote vicine: rallenta/frena 51% (#001) contro 61% (logger), curva 36% contro 53%.
- #001 (verita'): 47 episodi in marcia in 7 sessioni; rallenta/frena 51%, frena forte 40%, curva 36%; decelerazione massima mediana 0.52 m/s2 (p90 1.8).
  - esempio #001: session_20261214_181315 t=16314304 ms, v 5.0 km/h, si ferma, decel max 2.14 m/s2
  - esempio #001: session_20261221_100308 t=4343200 ms, v 5.8 km/h, gira, decel max 0.13 m/s2
  - esempio #001: session_20261221_113424 t=720403 ms, v 2.3 km/h, rallenta, decel max 0.56 m/s2
- Logger02: 137 episodi in marcia in 70 sessioni / 7 giorni; rallenta/frena 61%, curva 53%, ferma 11% (sul totale); decel max mediana 0.49 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=18.0 s, frena+curva_sx, decel max 1.18 m/s2, imbardata picco 40.2 dps
  - esempio logger: clip_20261215_143704/A_00015 t_video=55.0 s, rallenta, decel max 0.52 m/s2, imbardata picco 11.1 dps
  - esempio logger: clip_20261219_195939/A_00002 t_video=64.0 s, rallenta, decel max 0.65 m/s2, imbardata picco -14.2 dps
- **Decisione:** il maestro impara: logger e #001 si comportano uguale (verita' = #001).

### animale — concordano: **manca_001**
- #001 ha 1 episodi in marcia con sensori in 1 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 1 episodi in marcia in 1 sessioni; rallenta/frena 100%, frena forte 100%, curva 0%; decelerazione massima mediana 0.85 m/s2 (p90 0.85).
  - esempio #001: session_20261216_152540 t=498288 ms, v 0.7 km/h, si ferma, decel max 0.85 m/s2
- Logger02: 6 episodi in marcia in 30 sessioni / 3 giorni; rallenta/frena 50%, curva 33%, ferma 92% (sul totale); decel max mediana 0.53 m/s2.
  - esempio logger: clip_20261211_143904/A_00006 t_video=2.0 s, si ferma, decel max 1.07 m/s2, imbardata picco 12.8 dps
  - esempio logger: clip_20261217_094149/A_00009 t_video=0.0 s, gira a destra, decel max 0.36 m/s2, imbardata picco -29.8 dps
  - esempio logger: clip_20261218_111841/A_00015 t_video=17.0 s, prosegue, decel max 0.13 m/s2, imbardata picco -5.6 dps
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.
- Dubbio creato: `training/perception_pipeline/casi_dubbi/queue/confronto_b77fb6886490.json`; clip: asmile-loggers/_clip_confronto_logger/b77fb6886490.mp4.

### semaforo — concordano: **manca_001**
- #001 ha 1 episodi in marcia con sensori in 1 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 1 episodi in marcia in 1 sessioni; rallenta/frena 100%, frena forte 100%, curva 0%; decelerazione massima mediana 1.81 m/s2 (p90 1.81).
  - esempio #001: session_20261221_100308 t=4621200 ms, v 4.3 km/h, frena forte, decel max 1.81 m/s2
- Logger02: 12 episodi in marcia in 9 sessioni / 3 giorni; rallenta/frena 50%, curva 17%, ferma 8% (sul totale); decel max mediana 0.41 m/s2.
  - esempio logger: clip_20261210_111252/A_00008 t_video=0.0 s, rallenta, decel max 0.69 m/s2, imbardata picco -14.4 dps
  - esempio logger: clip_20261211_110705/A_00000 t_video=34.0 s, rallenta, decel max 0.57 m/s2, imbardata picco -18.2 dps
  - esempio logger: clip_20261217_095035/A_00003 t_video=48.0 s, prosegue, decel max 0.07 m/s2, imbardata picco 13.0 dps
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.
- Dubbio creato: `training/perception_pipeline/casi_dubbi/queue/confronto_f8a7cbc1db43.json`; clip: asmile-loggers/_clip_confronto_logger/f8a7cbc1db43.mp4.

### strada_aperta — concordano: **si**
- quote vicine: rallenta/frena 31% (#001) contro 42% (logger), curva 17% contro 33%.
- #001 (verita'): 64 episodi in marcia in 12 sessioni; rallenta/frena 31%, frena forte 11%, curva 17%; decelerazione massima mediana 0.29 m/s2 (p90 0.74).
  - esempio #001: session_20261214_181315 t=16116304 ms, v 9.2 km/h, frena forte, decel max 1.32 m/s2
  - esempio #001: session_20261219_180454 t=12331269 ms, v 10.5 km/h, prosegue, decel max 0.18 m/s2
  - esempio #001: session_20261221_170120 t=452323 ms, v 5.9 km/h, prosegue, decel max 0.15 m/s2
- Logger02: 246 episodi in marcia in 115 sessioni / 8 giorni; rallenta/frena 42%, curva 33%, ferma 42% (sul totale); decel max mediana 0.36 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=37.0 s, frena+curva_sx, decel max 1.12 m/s2, imbardata picco 22.9 dps
  - esempio logger: clip_20261215_143704/A_00015 t_video=17.0 s, prosegue, decel max 0.37 m/s2, imbardata picco 11.6 dps
  - esempio logger: clip_20261219_195939/A_00002 t_video=62.0 s, rallenta, decel max 0.65 m/s2, imbardata picco -14.7 dps
- **Decisione:** il maestro impara: logger e #001 si comportano uguale (verita' = #001).

## Dubbi per Daniele (si guardano insieme quando sono 10, Daniele 18/12)

- semaforo: `training/perception_pipeline/casi_dubbi/queue/confronto_f8a7cbc1db43.json` — clip asmile-loggers/_clip_confronto_logger/f8a7cbc1db43.mp4
- animale: `training/perception_pipeline/casi_dubbi/queue/confronto_b77fb6886490.json` — clip asmile-loggers/_clip_confronto_logger/b77fb6886490.mp4

## Cosa NON e' provato
- La reazione del logger02 viene da una IMU montata su una bici guidata da una persona: dice **cosa ha fatto chi guidava**, non cosa e' giusto fare. Non e' mai una verita' da sola.
- Gli assi della IMU di logger02 sono stati verificati con la visione il 23-24/11. Dopo il 25/11 non c'e' una verifica visiva nuova: si e' solo controllato che il montaggio non sia cambiato (verticale da fermo entro 20 gradi).
- Le soglie (0,7 / 0,4 m/s2, 22 gradi/s) sono un giudizio di mestiere preso da #001; la IMU filtrata a 1 s non vede i rallentamenti brevi e la pedalata puo' sporcare i valori piccoli.
- Curva: su tutte le situazioni insieme, #001 gira nel 22% degli episodi in marcia e logger02 nel 43% (rallenta/frena: 59% contro 55%). Un salto cosi' puo' essere vero (posti diversi) o essere il montaggio: se il logger02 ruota col manubrio vede curve che la bici non fa. Non e' stato verificato.
- #001: molti episodi di scena non hanno i sensori agganciati (sessioni senza aggancio nel set delle manovre: vedi 'senza sensori' in alto); la verita' #001 usa solo gli altri. Un aggancio per orologio sarebbe un lavoro a parte: non l'ho tirato a indovinare.
- Curva: gli episodi logger02 di curva (67) vengono da sessioni vecchie di novembre senza clip/IMU agganciabile: la riga 'curva' non ha esempi logger. Dove il 'no' dipende soprattutto dalla quota di curva (stop_richiesto, ostacolo_fermo) va letto con prudenza: la curva del logger e' la misura meno sicura.
- La situazione dell'episodio logger e' quella della scena (confidenza 0,5): se la scena e' letta male, il confronto lo e' anche.
- Le "quote" su pochi episodi (meno di 20) sono indicative, non statistiche.
