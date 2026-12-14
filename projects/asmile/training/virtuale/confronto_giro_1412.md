# Primo giro comandato 11/12 (Asmile v1.2.2 freno + sterzo) - confronto maestro / Asmile / Daniele

Generato da `training/virtuale/confronto_giro_1412.py analisi` (dati locali in asmile-loggers/_maestro_giro_1412/, mai su git).
Pagina fotogramma per fotogramma: http://localhost:8765/casi/session_20261214_142603/

## Numeri

- tratti in moto: 1 (3.2 min)
- frenate richieste da Asmile: 31; eseguite davvero (angolo >= 35 gradi, dove il freno comincia a frenare): 11; chieste mentre lo speed_limiter era MUTO (14:35:32-14:36:36): 0
- interventi di Daniele sul FRENO (decelerazione che l'angolo del freno di Asmile non spiega, ruota e IMU d'accordo): 4 (di cui 0 col limiter muto, 1 con Asmile che non chiedeva di frenare)
- corse di sterzo: 0 (); interventi di Daniele sullo STERZO: 0 ()
- stop visti dal maestro: 0, visti anche da Asmile (L1): 0, persi: 0
- emergenze mancate: 0; frenate di Asmile senza motivo per il maestro: 0; correzioni a destra senza motivo per il maestro (B1/B4/V3/P5/O1, non S8): 0
- zero dello sterzo (manubrio a ruota dritta, giroscopio ~0): salti 

## Interventi di Daniele sul freno

| ora | durata s | km/h | decel picco | angolo freno Asmile | Asmile in quel momento |
|---|---|---|---|---|---|
| 14:32:49 | 0.3 | 4.4 -> 2.6 | 1.14 | 28.3 | frena_dolce [B3] muri 1.8 m davanti in curva dentro lo spazio di frenata (1.8 <= 3.0 m) |
| 14:33:17 | 0.8 | 8.3 -> 3.4 | 1.39 | 48.4 | frena_dolce [B3] muri 4.1 m davanti in curva dentro lo spazio di frenata (4.1 <= 6.5 m) |
| 14:33:27 | 0.7 | 7.4 -> 2.5 | 1.49 | 44.4 | frena_dolce [O2] paletto 1.7 m dentro la sagoma sul bordo dx: frena (tenuta 1.3 s, caus |
| 14:34:38 | 0.7 | 11.0 -> 8.0 | 0.91 | 0.0 | sterzo_correzione [S8] margine sx 0.19 m < 0.42 |

## Fermate di Daniele (ruota quasi a zero)

3 fermate; con stop visto dal maestro 0, con L1 di Asmile 0, stop del maestro E L1 0

| ora | stop per il maestro | distanza | persone/veicoli per il maestro | Asmile L1 | regole frenata Asmile | eseguita | Daniele frena | limiter muto |
|---|---|---|---|---|---|---|---|---|
| 14:33:28 | - | - | - | False | O1, O2 | True | True | False |
| 14:33:51 | - | - | - | False | B3, O2 | True | False | False |
| 14:35:04 | - | - | - | False | P5, SG | True | False | False |

## Stop del maestro

| ora | cosa | distanza min | Asmile L1 | frenata eseguita | Daniele frena | v min km/h |
|---|---|---|---|---|---|---|

## Emergenze mancate

| ora | fonte | perche' | Asmile |
|---|---|---|---|

## Sterzo: interventi di Daniele (primi 60)

| ora | lato | regola | fatti | dopo 2 s | esito | A | lettura |
|---|---|---|---|---|---|---|---|
