# Confronto logger <-> #001 per situazione

Aggiornato il 2026-12-18. Regola di Daniele (D042, 17/12): **da nessun logger Asmile impara a guidare**. I logger mostrano le situazioni e cosa fa chi guida; **la verita' e' #001**. Dove logger e #001 si comportano uguale il maestro impara; dove no, o #001 non ha ancora quella situazione, e' un dubbio: lo decide il maestro se le regole lo coprono, altrimenti va a Daniele (max 5).

## Come e' fatto il confronto (in breve)
- Per ogni episodio si guarda una finestra da 1,5 s prima a 1,5 s dopo (max 6 s di durata). Stessa regola per #001 e logger: **frena** = rallentamento di almeno 0.7 m/s2, **rallenta** da 0.4, **curva** = giro oltre 22 gradi/s, **ferma** = sta ferma (la bici ferma non e' guida e non conta nelle percentuali).
- #001: la velocita' viene dalla ruota (encoder) e la curva dal giroscopio. Logger02: tutto dalla IMU (accelerometro in avanti e imbardata); assi gia' calibrati con la visione del 23-24/11.
- "Concordano" = almeno 5 episodi in marcia per lato **e** quote di rallenta/frena e di curva entro 25 punti. Per #001 si usano solo gli episodi nati dalla scena (non quelli nati da una frenata di Daniele, che sono scelti proprio perche' c'e' una frenata: sono riportati a parte).

## Numeri
- Episodi #001 confrontabili (con sensori nella finestra): 503 (senza sensori: 980).
- Episodi logger02: 1313, con reazione dalla IMU: 1197.
- Situazioni: manca_001 = 2, manca_logger = 4, no = 3, si = 3.

## Tabella

| situazione | #001 (verita') | logger02 | concordano | chi decide |
|---|---|---|---|---|
| stop_richiesto | 55 ep: frena forte 22, prosegue 12, si ferma 8, rallenta 6 | 254 ep: prosegue 89, rallenta 33, frena forte + gira a destra 29, bici ferma 21 | no | maestro (regole) |
| pedone_vicino | 67 ep: prosegue 21, frena forte 16, rallenta 10, gira 8 | 106 ep: bici ferma 64, prosegue 13, rallenta + gira a sinistra 6, frena forte + gira a sinistra 5 | si | maestro (impara) |
| bici_pedone_gruppo | 27 ep: prosegue 6, frena forte 6, si ferma 6, rallenta 4 | 77 ep: bici ferma 33, prosegue 10, frena forte + gira a destra 6, rallenta 5 | no | maestro (regole) |
| ostacolo_fermo | 108 ep: prosegue 40, frena forte 17, rallenta 16, gira 11 | 57 ep: bici ferma 17, frena forte + gira a destra 6, rallenta + gira a sinistra 6, prosegue 6 | no | maestro (regole) |
| veicolo_in_arrivo | 11 ep: si ferma 5, prosegue 4, frena forte 1, rallenta 1 | 0 ep: nessun esempio | manca_logger | maestro (regole) |
| incrocio | 0 ep: nessun esempio | 0 ep: nessun esempio | manca_logger | nessuno (pochi dati) |
| curva | 0 ep: nessun esempio | 0 ep: nessun esempio | manca_logger | maestro (regole) |
| cordolo_marciapiede | 59 ep: prosegue 18, frena forte 14, gira 8, si ferma 6 | 129 ep: prosegue 35, rallenta 16, frena forte + gira a sinistra 14, frena forte + gira a destra 13 | si | maestro (impara) |
| auto_ferma_laterale | 0 ep: nessun esempio | 0 ep: nessun esempio | manca_logger | maestro (regole) |
| animale | 2 ep: frena forte 1, si ferma 1 | 21 ep: bici ferma 16, si ferma 1, frena forte 1, gira a destra 1 | manca_001 | **Daniele** |
| semaforo | 2 ep: prosegue 1, frena forte + gira 1 | 13 ep: prosegue 5, frena forte 3, rallenta 2, frena forte + gira a destra 1 | manca_001 | **Daniele** |
| strada_aperta | 73 ep: prosegue 43, frena forte 11, rallenta 10, gira 5 | 396 ep: bici ferma 166, prosegue 115, rallenta 31, frena forte + gira a sinistra 21 | si | maestro (impara) |

## Una situazione per volta

### stop_richiesto — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 75% (#001) contro 52% (logger), curva 9% contro 41%.
- #001 (verita'): 53 episodi in marcia in 14 sessioni; rallenta/frena 75%, frena forte 62%, curva 9%; decelerazione massima mediana 0.9 m/s2 (p90 1.48).
  - esempio #001: session_20261201_151327 t=3624718 ms, v 13.0 km/h, prosegue, decel max 0.14 m/s2
  - esempio #001: session_20261202_144304 t=1301524 ms, v 8.9 km/h, frena forte, decel max 1.04 m/s2
  - esempio #001: session_20261216_170033 t=3371124 ms, v 5.9 km/h, frena forte, decel max 1.06 m/s2
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 2 (reazioni: frena forte + gira 1, rallenta 1). Quando frena, decelerazione massima mediana 1.02 m/s2 su 1 frenate; sul logger quando frena 1.04 m/s2 su 59.
- Logger02: 233 episodi in marcia in 93 sessioni / 6 giorni; rallenta/frena 52%, curva 41%, ferma 8% (sul totale); decel max mediana 0.43 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=21.0 s, frena+curva_sx, decel max 1.18 m/s2, imbardata picco 40.2 dps
  - esempio logger: clip_20261211_111935/A_00004 t_video=47.0 s, rallenta, decel max 0.67 m/s2, imbardata picco -13.6 dps
  - esempio logger: clip_20261217_120623/A_00004 t_video=52.0 s, rallenta+curva_sx, decel max 0.54 m/s2, imbardata picco 33.4 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa stop (46 frenate di Daniele, a_inizio 0,68, ferma a 2,45 m dalla linea).

### pedone_vicino — concordano: **si**
- quote vicine: rallenta/frena 56% (#001) contro 52% (logger), curva 23% contro 45%.
- #001 (verita'): 66 episodi in marcia in 14 sessioni; rallenta/frena 56%, frena forte 39%, curva 23%; decelerazione massima mediana 0.5 m/s2 (p90 1.62).
  - esempio #001: session_20261201_151327 t=3644718 ms, v 12.1 km/h, frena forte, decel max 1.35 m/s2
  - esempio #001: session_20261203_171330 t=5169274 ms, v 11.5 km/h, prosegue, decel max 0.11 m/s2
  - esempio #001: session_20261216_170033 t=3114124 ms, v 6.6 km/h, prosegue, decel max 0.25 m/s2
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 12 (reazioni: frena forte 6, rallenta 3, si ferma 2, prosegue 1). Quando frena, decelerazione massima mediana 0.99 m/s2 su 8 frenate; sul logger quando frena 0.92 m/s2 su 12.
- Logger02: 42 episodi in marcia in 67 sessioni / 8 giorni; rallenta/frena 52%, curva 45%, ferma 60% (sul totale); decel max mediana 0.48 m/s2.
  - esempio logger: clip_20261207_152309/A_00003 t_video=53.0 s, prosegue, decel max 0.06 m/s2, imbardata picco 1.4 dps
  - esempio logger: clip_20261210_113754/A_00000 t_video=1.0 s, prosegue, decel max 0.27 m/s2, imbardata picco 15.0 dps
  - esempio logger: clip_20261217_113731/A_00004 t_video=18.0 s, gira a sinistra, decel max 0.28 m/s2, imbardata picco 30.3 dps
- **Decisione:** il maestro impara: logger e #001 si comportano uguale (verita' = #001).

### bici_pedone_gruppo — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 70% (#001) contro 64% (logger), curva 19% contro 55%.
- #001 (verita'): 27 episodi in marcia in 13 sessioni; rallenta/frena 70%, frena forte 56%, curva 19%; decelerazione massima mediana 0.64 m/s2 (p90 1.88).
  - esempio #001: session_20261201_151327 t=3682718 ms, v 10.1 km/h, prosegue, decel max 0.2 m/s2
  - esempio #001: session_20261203_171330 t=5069274 ms, v 7.7 km/h, gira, decel max 0.22 m/s2
  - esempio #001: session_20261216_170033 t=3371124 ms, v 5.9 km/h, frena forte, decel max 1.06 m/s2
- Logger02: 44 episodi in marcia in 51 sessioni / 5 giorni; rallenta/frena 64%, curva 55%, ferma 43% (sul totale); decel max mediana 0.54 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=0.0 s, rallenta+curva_sx, decel max 0.49 m/s2, imbardata picco 32.7 dps
  - esempio logger: clip_20261211_111935/A_00002 t_video=40.0 s, frena+curva_sx, decel max 1.14 m/s2, imbardata picco 33.1 dps
  - esempio logger: clip_20261217_120623/A_00004 t_video=19.0 s, prosegue, decel max 0.35 m/s2, imbardata picco -7.0 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa persona_bici (16): prudenza, velocita' bassa.

### ostacolo_fermo — concordano: **no**
- quote lontane (>25 punti): rallenta/frena 52% (#001) contro 65% (logger), curva 27% contro 62%.
- #001 (verita'): 107 episodi in marcia in 17 sessioni; rallenta/frena 52%, frena forte 28%, curva 27%; decelerazione massima mediana 0.41 m/s2 (p90 1.32).
  - esempio #001: session_20261201_151327 t=3626718 ms, v 12.8 km/h, prosegue, decel max 0.15 m/s2
  - esempio #001: session_20261203_173452 t=6095277 ms, v 6.3 km/h, gira, decel max 0.32 m/s2
  - esempio #001: session_20261216_170033 t=3326124 ms, v 5.2 km/h, frena forte, decel max 0.86 m/s2
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 7 (reazioni: frena forte 4, frena forte + gira 1, si ferma 1, rallenta + gira 1). Quando frena, decelerazione massima mediana 1.08 m/s2 su 6 frenate; sul logger quando frena 0.93 m/s2 su 14.
- Logger02: 40 episodi in marcia in 36 sessioni / 5 giorni; rallenta/frena 65%, curva 62%, ferma 30% (sul totale); decel max mediana 0.51 m/s2.
  - esempio logger: clip_20261207_152309/A_00002 t_video=57.0 s, frena+curva_dx, decel max 1.73 m/s2, imbardata picco -60.4 dps
  - esempio logger: clip_20261211_111935/A_00001 t_video=60.0 s, prosegue, decel max 0.1 m/s2, imbardata picco 1.1 dps
  - esempio logger: clip_20261217_120623/A_00004 t_video=53.0 s, rallenta+curva_sx, decel max 0.54 m/s2, imbardata picco 29.8 dps
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): REGOLA FERREA frena sempre per evitare la collisione + muro = ostacolo se resta e si avvicina.

### veicolo_in_arrivo — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 11 episodi in marcia in 7 sessioni; rallenta/frena 64%, frena forte 55%, curva 0%; decelerazione massima mediana 0.54 m/s2 (p90 1.23).
  - esempio #001: session_20261203_114254 t=3318837 ms, v 2.8 km/h, prosegue, decel max 0.23 m/s2
  - esempio #001: session_20261216_102929 t=3298690 ms, v 1.7 km/h, prosegue, decel max 0.0 m/s2
  - esempio #001: session_20261216_170033 t=3043124 ms, v 1.5 km/h, si ferma, decel max 1.14 m/s2
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa veicolo (30 frenate).

### incrocio — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001: nessun episodio in marcia con sensori per questa situazione.
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 2 (reazioni: frena forte 1, si ferma 1). Quando frena, decelerazione massima mediana 1.43 m/s2 su 2 frenate.
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.

### curva — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001: nessun episodio in marcia con sensori per questa situazione.
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 74 (reazioni: gira 33, rallenta + gira 19, frena forte + gira 16, si ferma 5). Quando frena, decelerazione massima mediana 1.1 m/s2 su 22 frenate.
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): regole_da_daniele: causa curva (17); curva = sterzata vera, non frenata.

### cordolo_marciapiede — concordano: **si**
- quote vicine: rallenta/frena 54% (#001) contro 58% (logger), curva 27% contro 51%.
- #001 (verita'): 56 episodi in marcia in 13 sessioni; rallenta/frena 54%, frena forte 41%, curva 27%; decelerazione massima mediana 0.54 m/s2 (p90 1.79).
  - esempio #001: session_20261201_151327 t=3806718 ms, v 11.0 km/h, prosegue, decel max 0.27 m/s2
  - esempio #001: session_20261202_144304 t=1718524 ms, v 7.5 km/h, frena+curva, decel max 1.11 m/s2
  - esempio #001: session_20261216_170033 t=3120124 ms, v 6.2 km/h, si ferma, decel max 1.8 m/s2
- Logger02: 119 episodi in marcia in 61 sessioni / 6 giorni; rallenta/frena 57%, curva 51%, ferma 8% (sul totale); decel max mediana 0.46 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=18.0 s, frena+curva_sx, decel max 1.18 m/s2, imbardata picco 40.2 dps
  - esempio logger: clip_20261211_111935/A_00000 t_video=0.0 s, gira a sinistra, decel max 0.36 m/s2, imbardata picco 44.7 dps
  - esempio logger: clip_20261217_120623/A_00004 t_video=54.0 s, rallenta+curva_sx, decel max 0.54 m/s2, imbardata picco 29.8 dps
- **Decisione:** il maestro impara: logger e #001 si comportano uguale (verita' = #001).

### auto_ferma_laterale — concordano: **manca_logger**
- i logger hanno 0 episodi in marcia con reazione misurata in 0 sessioni (servono 5 episodi e 2 sessioni).
- #001: nessun episodio in marcia con sensori per questa situazione.
- Frenate/sterzate di Daniele su #001 etichettate in questa situazione: 2 (reazioni: rallenta 1, rallenta + gira 1)..
- Logger02: nessun episodio in marcia con reazione misurata.
- **Decisione:** il maestro decide da solo con le regole (verita' = #001 + regole): decisione di Daniele 25/11 #25: rallenta e allarga; 'niente se e' ferma e di lato'.

### animale — concordano: **manca_001**
- #001 ha 2 episodi in marcia con sensori in 2 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 2 episodi in marcia in 2 sessioni; rallenta/frena 100%, frena forte 100%, curva 0%; decelerazione massima mediana 0.94 m/s2 (p90 1.01).
  - esempio #001: session_20261202_115849 t=1712526 ms, v 8.1 km/h, frena forte, decel max 1.03 m/s2
  - esempio #001: session_20261202_115849 t=1712526 ms, v 8.1 km/h, frena forte, decel max 1.03 m/s2
- Logger02: 5 episodi in marcia in 13 sessioni / 2 giorni; rallenta/frena 60%, curva 40%, ferma 76% (sul totale); decel max mediana 0.7 m/s2.
  - esempio logger: clip_20261211_143904/A_00006 t_video=2.0 s, si ferma, decel max 1.07 m/s2, imbardata picco 12.8 dps
  - esempio logger: clip_20261217_094149/A_00009 t_video=0.0 s, gira a destra, decel max 0.36 m/s2, imbardata picco -29.8 dps
  - esempio logger: clip_20261217_190838/A_00002 t_video=0.0 s, prosegue, decel max 0.05 m/s2, imbardata picco 0.5 dps
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.
- Dubbio creato: `training/perception_pipeline/casi_dubbi/queue/confronto_b77fb6886490.json`; clip: asmile-loggers/_clip_confronto_logger/b77fb6886490.mp4.

### semaforo — concordano: **manca_001**
- #001 ha 2 episodi in marcia con sensori in 2 sessioni (servono 5 episodi e 2 sessioni).
- #001 (verita'): 2 episodi in marcia in 2 sessioni; rallenta/frena 50%, frena forte 50%, curva 50%; decelerazione massima mediana 0.93 m/s2 (p90 1.55).
  - esempio #001: session_20261201_151327 t=3662718 ms, v 10.6 km/h, prosegue, decel max 0.14 m/s2
  - esempio #001: session_20261201_151327 t=3662718 ms, v 10.6 km/h, prosegue, decel max 0.14 m/s2
- Logger02: 12 episodi in marcia in 9 sessioni / 3 giorni; rallenta/frena 50%, curva 17%, ferma 8% (sul totale); decel max mediana 0.41 m/s2.
  - esempio logger: clip_20261210_111252/A_00008 t_video=0.0 s, rallenta, decel max 0.69 m/s2, imbardata picco -14.4 dps
  - esempio logger: clip_20261211_110705/A_00000 t_video=34.0 s, rallenta, decel max 0.57 m/s2, imbardata picco -18.2 dps
  - esempio logger: clip_20261217_095035/A_00003 t_video=48.0 s, prosegue, decel max 0.07 m/s2, imbardata picco 13.0 dps
- **Decisione:** DUBBIO per Daniele: nessuna regola copre la situazione.
- Dubbio creato: `training/perception_pipeline/casi_dubbi/queue/confronto_f8a7cbc1db43.json`; clip: asmile-loggers/_clip_confronto_logger/f8a7cbc1db43.mp4.

### strada_aperta — concordano: **si**
- quote vicine: rallenta/frena 34% (#001) contro 39% (logger), curva 12% contro 30%.
- #001 (verita'): 73 episodi in marcia in 17 sessioni; rallenta/frena 34%, frena forte 16%, curva 12%; decelerazione massima mediana 0.29 m/s2 (p90 1.32).
  - esempio #001: session_20261201_151327 t=3616718 ms, v 13.0 km/h, prosegue, decel max 0.12 m/s2
  - esempio #001: session_20261203_171330 t=5095274 ms, v 14.1 km/h, rallenta, decel max 0.44 m/s2
  - esempio #001: session_20261216_170033 t=3362124 ms, v 7.5 km/h, prosegue, decel max 0.26 m/s2
- Logger02: 230 episodi in marcia in 105 sessioni / 7 giorni; rallenta/frena 39%, curva 30%, ferma 42% (sul totale); decel max mediana 0.34 m/s2.
  - esempio logger: clip_20261207_152309/A_00000 t_video=37.0 s, frena+curva_sx, decel max 1.12 m/s2, imbardata picco 22.9 dps
  - esempio logger: clip_20261211_113828/A_00002 t_video=51.0 s, prosegue, decel max 0.28 m/s2, imbardata picco -15.9 dps
  - esempio logger: clip_20261217_120623/A_00007 t_video=43.0 s, rallenta+curva_sx, decel max 0.65 m/s2, imbardata picco 41.3 dps
- **Decisione:** il maestro impara: logger e #001 si comportano uguale (verita' = #001).

## Dubbi per Daniele (si guardano insieme quando sono 10, Daniele 18/12)

- semaforo: `training/perception_pipeline/casi_dubbi/queue/confronto_f8a7cbc1db43.json` — clip asmile-loggers/_clip_confronto_logger/f8a7cbc1db43.mp4
- animale: `training/perception_pipeline/casi_dubbi/queue/confronto_b77fb6886490.json` — clip asmile-loggers/_clip_confronto_logger/b77fb6886490.mp4

## Cosa NON e' provato
- La reazione del logger02 viene da una IMU montata su una bici guidata da una persona: dice **cosa ha fatto chi guidava**, non cosa e' giusto fare. Non e' mai una verita' da sola.
- Gli assi della IMU di logger02 sono stati verificati con la visione il 23-24/11. Dopo il 25/11 non c'e' una verifica visiva nuova: si e' solo controllato che il montaggio non sia cambiato (verticale da fermo entro 20 gradi).
- Le soglie (0,7 / 0,4 m/s2, 22 gradi/s) sono un giudizio di mestiere preso da #001; la IMU filtrata a 1 s non vede i rallentamenti brevi e la pedalata puo' sporcare i valori piccoli.
- Curva: su tutte le situazioni insieme, #001 gira nel 20% degli episodi in marcia e logger02 nel 42% (rallenta/frena: 55% contro 52%). Un salto cosi' puo' essere vero (posti diversi) o essere il montaggio: se il logger02 ruota col manubrio vede curve che la bici non fa. Non e' stato verificato.
- #001: molti episodi di scena non hanno i sensori agganciati (sessioni senza aggancio nel set delle manovre: vedi 'senza sensori' in alto); la verita' #001 usa solo gli altri. Un aggancio per orologio sarebbe un lavoro a parte: non l'ho tirato a indovinare.
- Curva: gli episodi logger02 di curva (67) vengono da sessioni vecchie di novembre senza clip/IMU agganciabile: la riga 'curva' non ha esempi logger. Dove il 'no' dipende soprattutto dalla quota di curva (stop_richiesto, ostacolo_fermo) va letto con prudenza: la curva del logger e' la misura meno sicura.
- La situazione dell'episodio logger e' quella della scena (confidenza 0,5): se la scena e' letta male, il confronto lo e' anche.
- Le "quote" su pochi episodi (meno di 20) sono indicative, non statistiche.
