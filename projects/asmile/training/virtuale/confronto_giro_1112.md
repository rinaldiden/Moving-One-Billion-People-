# Primo giro comandato 11/12 (Asmile v1.2.2 freno + sterzo) - confronto maestro / Asmile / Daniele

Generato da `training/virtuale/confronto_giro_comandato.py analisi` (dati locali in asmile-loggers/_maestro_giro_1112/, mai su git).
Pagina fotogramma per fotogramma: http://localhost:8765/casi/session_20261211_143045/

## Numeri

- tratti in moto: 5 (15.6 min)
- frenate richieste da Asmile: 151; eseguite davvero (angolo >= 35 gradi, dove il freno comincia a frenare): 21; chieste mentre lo speed_limiter era MUTO (14:46:21-14:51:49): 74
- interventi di Daniele sul FRENO (decelerazione che l'angolo del freno di Asmile non spiega, ruota e IMU d'accordo): 37 (di cui 18 col limiter muto, 24 con Asmile che non chiedeva di frenare)
- corse di sterzo: 213 (STOP 89, STOP_SERVIZIO 56, BLOCCATO 35, SUPERATO 27, ARRIVATO 6); interventi di Daniele sullo STERZO: 96 (riporta il manubrio dopo la correzione 18, si_oppone 78)
- stop visti dal maestro: 7, visti anche da Asmile (L1): 2, persi: 5
- emergenze mancate: 35; frenate di Asmile senza motivo per il maestro: 6; correzioni a destra senza motivo per il maestro (B1/B4/V3/P5/O1, non S8): 2
- zero dello sterzo (manubrio a ruota dritta, giroscopio ~0): salti 14:45:56 da +7.8 a -14.0 gradi, 14:50:41 da -10.2 a +4.2 gradi

## Interventi di Daniele sul freno

| ora | durata s | km/h | decel picco | angolo freno Asmile | Asmile in quel momento |
|---|---|---|---|---|---|
| 14:39:17 | 1.1 | 7.7 -> 3.4 | 1.14 | 0.0 | sterzo_correzione [S8] margine sx 0.10 m < 0.41 |
| 14:39:26 | 0.4 | 5.0 -> 2.5 | 1.73 | 0.0 | allerta [A1] muri 6.3 m sul bordo, niente spazio dall'altro lato |
| 14:39:49 | 0.8 | 9.2 -> 2.3 | 2.47 | 12.2 | sterzo_correzione [B3] muri 3.0 m davanti in curva: sterza piano dx |
| 14:40:03 | 1.1 | 9.2 -> 4.9 | 1.02 | 0.0 | sterzo_correzione [S8] margine sx 0.14 m < 0.43 |
| 14:41:09 | 1.4 | 15.9 -> 9.4 | 3.53 | 0.0 | niente [-] libero |
| 14:41:13 | 1.1 | 9.0 -> 2.6 | 1.68 | 0.0 | allerta [B3] muri 11.7 m davanti ma si sta curvando (k +0.08) |
| 14:41:21 | 0.7 | 7.7 -> 2.7 | 2.12 | 29.3 | niente [-] libero |
| 14:41:40 | 0.4 | 19.0 -> 12.4 | 3.1 | 0.0 | niente [-] libero |
| 14:42:18 | 0.4 | 12.3 -> 12.7 | 0.77 | 0.0 | niente [-] libero |
| 14:42:42 | 0.5 | 12.7 -> 4.9 | 4.0 | 0.0 | sterzo_correzione [B3] muri 2.0 m davanti in curva: sterza piano dx |
| 14:42:57 | 0.8 | 6.9 -> 2.6 | 1.57 | 44.7 | emergenza [E1] collisione con paletto 2.0 m: dolce non basta (1.9) |
| 14:43:39 | 1.4 | 9.6 -> 2.4 | 1.6 | 49.4 | stop_linea [L1] STOP a 4.0 m: decel 1.52 |
| 14:46:10 | 1.2 | 10.3 -> 11.2 | 2.25 | 12.4 | niente [-] libero |
| 14:46:13 | 1.15 | 11.4 -> 1.4 | 3.21 | 0.0 | niente [-] libero |
| 14:46:21 | 4.2 | 14.9 -> 9.6 | 3.37 | 7.3 | sterzo_correzione [S8] margine sx 0.26 m < 0.40 |
| 14:46:27 | 1.2 | 10.8 -> 10.4 | 4.0 | 0.0 (limiter muto) | rallenta [B3] muri 5.3 m davanti in curva: rallenta dolce e sterza piano sx |
| 14:46:32 | 1.2 | 12.0 -> 11.8 | 4.0 | 0.0 (limiter muto) | rallenta [C1] curva raggio 6.6 m: max 11 km/h |
| 14:46:36 | 1.0 | 11.6 -> 11.6 | 1.56 | 0.0 (limiter muto) | rallenta [C1] curva raggio 7.1 m: max 11 km/h |
| 14:46:52 | 0.3 | 12.2 -> 8.5 | 1.88 | 0.0 (limiter muto) | niente [-] libero |
| 14:46:57 | 0.8 | 7.2 -> 2.4 | 1.64 | 0.0 (limiter muto) | sterzo_correzione [S8] margine sx 0.12 m < 0.40 |
| 14:47:38 | 1.0 | 9.8 -> 2.0 | 2.74 | 0.0 (limiter muto) | sterzo_correzione [B3] muri 2.6 m davanti in curva: sterza piano sx |
| 14:47:50 | 0.5 | 6.0 -> 2.2 | 2.18 | 0.0 (limiter muto) | sterzo_correzione [S8] margine dx 0.32 m < 0.38 |
| 14:48:03 | 1.0 | 9.2 -> 2.8 | 2.06 | 0.0 (limiter muto) | stop_linea [L1] STOP a 5.4 m: decel 0.83 |
| 14:48:10 | 0.5 | 5.6 -> 2.4 | 1.39 | 0.0 (limiter muto) | frena_dolce [B3] muri 2.3 m davanti in curva, niente passaggio: frena fino a fermi |
| 14:48:20 | 0.4 | 6.3 -> 2.8 | 2.14 | 0.0 (limiter muto) | niente [-] libero |
| 14:48:28 | 0.4 | 5.6 -> 2.4 | 1.73 | 0.0 (limiter muto) | stop_linea [L1] STOP a 1.6 m: decel 1.60 + sterzo dx 0.46 m (B1) |
| 14:48:45 | 0.3 | 4.6 -> 2.5 | 1.38 | 0.0 (limiter muto) | sterzo_correzione [B1] muri 3.6 m sul bordo dx: sterzo 0.11 m |
| 14:49:06 | 0.4 | 5.5 -> 2.1 | 1.99 | 0.0 (limiter muto) | allerta [A1] muri 1.8 m sul bordo, niente spazio dall'altro lato |
| 14:49:25 | 1.5 | 7.3 -> 2.2 | 1.53 | 0.0 (limiter muto) | niente [-] libero |
| 14:50:15 | 1.1 | 7.2 -> 2.6 | 1.14 | 0.0 (limiter muto) | frena_dolce [B3] alberi 3.8 m davanti in curva, niente passaggio: frena fino a fermi +  |
| 14:50:24 | 0.4 | 5.2 -> 2.0 | 1.97 | 0.0 (limiter muto) | sterzo_correzione [S8] margine sx 0.14 m < 0.37 |
| 14:50:41 | 0.3 | 7.1 -> 5.7 | 0.72 | 0.0 (limiter muto) | niente [-] libero |
| 14:51:05 | 1.3 | 6.3 -> 2.8 | 0.95 | 0.0 (limiter muto) | sterzo_correzione [S8] margine sx 0.12 m < 0.39 |
| 14:55:52 | 0.9 | 8.2 -> 2.1 | 2.16 | 0.0 | niente [-] libero |
| 14:57:35 | 1.8 | 11.0 -> 4.4 | 1.18 | 0.0 | allerta [A1] muri 8.4 m davanti: muro non ancora contro (S2) |
| 14:57:51 | 0.3 | 9.6 -> 8.4 | 0.69 | 0.0 | niente [-] libero |
| 14:58:00 | 1.0 | 7.2 -> 4.9 | 0.82 | 27.4 | rallenta [P5] bici 2.7 m a lato a 0.03 m dal corridoio + sterzo dx 0.28 m (S8) |

## Fermate di Daniele (ruota quasi a zero)

20 fermate; con stop visto dal maestro 11, con L1 di Asmile 4, stop del maestro E L1 4

| ora | stop per il maestro | distanza | persone/veicoli per il maestro | Asmile L1 | regole frenata Asmile | eseguita | Daniele frena | limiter muto |
|---|---|---|---|---|---|---|---|---|
| 14:39:27 | - | - | - | False | B3 | False | True | False |
| 14:39:50 | - | - | - | False | B3 | False | True | False |
| 14:41:15 | linea (Mask2Former) | - | - | False | C1 | False | True | False |
| 14:41:23 | linea (Mask2Former) | - | - | False | B3 | False | True | False |
| 14:42:58 | stop sign | 99 | car a 5.2 m | False | V1 | True | True | False |
| 14:43:41 | linea (Mask2Former) | - | bicycle a 2.7 m; person a 4.3 m; person a 5.7 m; person a 6. | True | C1, L1 | True | True | False |
| 14:45:48 | linea (Mask2Former) | - | - | True | L1 | True | False | False |
| 14:46:14 | linea (Mask2Former) | - | car a 2.2 m; car a 3.1 m; car a 5.3 m | False | B3, O1 | False | True | False |
| 14:46:58 | - | - | - | False | B3 | False | True | True |
| 14:47:39 | - | - | - | False | B3, O1, P3 | False | True | True |
| 14:48:04 | stop line, linea (Mask2Former) | 6.14 | - | True | B3, L1 | False | True | True |
| 14:48:29 | stop line, linea (Mask2Former) | 12.74 | - | True | L1 | False | True | True |
| 14:48:45 | - | - | car a 1.5 m; car a 2.5 m | False | O1, V1 | False | True | True |
| 14:49:07 | - | - | - | False | B3, V1 | False | True | True |
| 14:49:27 | - | - | car a 3.3 m; person a 2.1 m; person a 2.3 m | False | O1, P5 | False | True | True |
| 14:50:16 | linea (Mask2Former) | - | person a 1.9 m | False | B3, P1 | False | True | True |
| 14:51:08 | linea (Mask2Former) | - | - | False | P1, V1 | False | True | True |
| 14:55:54 | - | - | car a 4.6 m; car a 6.8 m | False | - | False | True | False |
| 14:56:23 | stop line, linea (Mask2Former) | 99 | - | False | O1 | True | False | False |
| 14:58:03 | - | - | animal a 1.8 m; animal a 4.6 m; cat a 3.1 m | False | P5 | False | True | False |

## Stop del maestro

| ora | cosa | distanza min | Asmile L1 | frenata eseguita | Daniele frena | v min km/h |
|---|---|---|---|---|---|---|
| 14:44:00 | stop sign | 8.68 | 0 | False | False | 7.3 |
| 14:44:03 | stop sign | 1.8 | 0 | False | False | 9.4 |
| 14:44:45 | stop line | 1.63 | 0 | False | False | 6.6 |
| 14:44:58 | stop line | 2.3 | 0 | False | False | 7.6 |
| 14:45:39 | stop sign | 4.77 | 13 | False | False | 12.0 |
| 14:47:57 | stop line | 6.14 | 2 | False | False | 6.0 |
| 14:48:18 | , stop line | 2.33 | 0 | False | True | 0.0 |

## Emergenze mancate

| ora | fonte | perche' | Asmile |
|---|---|---|---|
| 14:39:26 | frenata forte di Daniele | decel 1.73 m/s2 da 5.0 km/h | allerta, frena_dolce, niente, sterzo_correzione [-, A1, B1, B3, S8] |
| 14:39:49 | frenata forte di Daniele | decel 2.47 m/s2 da 9.2 km/h | frena_dolce, sterzo_correzione [B3, S8] |
| 14:41:02 | maestro | car a 4.0 m | allerta, niente [-, A1, C6] |
| 14:41:09 | frenata forte di Daniele | decel 3.53 m/s2 da 15.9 km/h | niente [-] |
| 14:41:13 | frenata forte di Daniele | decel 1.68 m/s2 da 9.0 km/h | allerta, niente [-, B3] |
| 14:41:21 | frenata forte di Daniele | decel 2.12 m/s2 da 7.7 km/h | allerta, frena_dolce, niente, sterzo_correzione [-, A1, B3, V1] |
| 14:41:40 | frenata forte di Daniele | decel 3.1 m/s2 da 19.0 km/h | niente, sterzo_correzione [-, S8] |
| 14:42:05 | maestro | car a 4.4 m | niente [-] |
| 14:42:18 | maestro | car a 5.0 m | niente, rallenta [-, C1] |
| 14:42:25 | maestro | car a 8.6 m | niente [-] |
| 14:42:42 | maestro | car a 7.9 m | niente, sterzo_correzione [-, B3] |
| 14:43:39 | frenata forte di Daniele | decel 1.6 m/s2 da 9.6 km/h | niente, stop_linea [-, L1] |
| 14:43:47 | maestro | bicycle a 1.5 m | allerta, sterzo_correzione [A1, A2, B1, B3, B4] |
| 14:43:54 | maestro | person a 2.7 m | frena_dolce, rallenta, sterzo_correzione [B1, O1, P5, V1] |
| 14:44:39 | maestro | car a 1.5 m | niente, sterzo_correzione [-, B1] |
| 14:45:20 | maestro | car a 2.6 m | niente [-] |
| 14:46:07 | maestro | car a 2.2 m | allerta, frena_dolce, rallenta, sterzo_correzione [A1, B1, B4, O1] |
| 14:46:10 | maestro | car a 5.3 m | allerta, frena_dolce, niente, sterzo_correzione [-, A2, B1, O1] |
| 14:46:13 | frenata forte di Daniele | decel 3.21 m/s2 da 11.4 km/h | niente, sterzo_correzione [-, B2] |
| 14:46:21 | frenata forte di Daniele | decel 3.37 m/s2 da 14.9 km/h | allerta, frena_dolce, sterzo_correzione [A2, O1, S8] |
| 14:46:27 | frenata forte di Daniele | decel 4.0 m/s2 da 10.8 km/h | niente, rallenta, sterzo_correzione [-, B2, B3, B4, C1] |
| 14:46:32 | frenata forte di Daniele | decel 4.0 m/s2 da 12.0 km/h | niente, rallenta, sterzo_correzione [-, B3, B4, C1] |
| 14:46:36 | frenata forte di Daniele | decel 1.56 m/s2 da 11.6 km/h | niente, rallenta, sterzo_correzione [-, B3, B4, C1] |
| 14:46:52 | frenata forte di Daniele | decel 1.88 m/s2 da 12.2 km/h | niente [-] |
| 14:46:57 | frenata forte di Daniele | decel 1.64 m/s2 da 7.2 km/h | allerta, frena_dolce, sterzo_correzione [B1, B2, B3, S8] |
| 14:47:38 | frenata forte di Daniele | decel 2.74 m/s2 da 9.8 km/h | allerta, frena_dolce, sterzo_correzione [A1, B3] |
| 14:47:50 | frenata forte di Daniele | decel 2.18 m/s2 da 6.0 km/h | niente, sterzo_correzione [-, B1, S8] |
| 14:48:03 | frenata forte di Daniele | decel 2.06 m/s2 da 9.2 km/h | niente, sterzo_correzione, stop_linea [-, B1, L1] |
| 14:48:20 | frenata forte di Daniele | decel 2.14 m/s2 da 6.3 km/h | niente, sterzo_correzione [-, B3, S8] |
| 14:48:28 | frenata forte di Daniele | decel 1.73 m/s2 da 5.6 km/h | niente, sterzo_correzione, stop_linea [-, B4, L1] |
| 14:48:44 | maestro | car a 1.5 m | allerta, niente, sterzo_correzione [-, B1, B3, B4] |
| 14:49:06 | frenata forte di Daniele | decel 1.99 m/s2 da 5.5 km/h | allerta, frena_dolce, niente, sterzo_correzione [-, A1, B4, S8, V1] |
| 14:49:26 | maestro | person a 2.3 m | niente, rallenta, sterzo_correzione [-, B1, P5] |
| 14:50:24 | frenata forte di Daniele | decel 1.97 m/s2 da 5.2 km/h | allerta, sterzo_correzione [B1, B3, S8] |
| 14:55:52 | frenata forte di Daniele | decel 2.16 m/s2 da 8.2 km/h | niente [-] |

## Sterzo: interventi di Daniele (primi 60)

| ora | lato | regola | fatti | dopo 2 s | esito | A | lettura |
|---|---|---|---|---|---|---|---|
| 14:32:34 | sx | S8 | -6.9 | 34.2 | SUPERATO | 5.66 | riporta il manubrio dopo la correzione |
| 14:39:15 | sx | S8 | -2.3 | 32.8 | STOP_SERVIZIO | 29.29 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:39:18 | dx | B3 | 5.9 | -3.2 | SUPERATO | 6.21 | riporta il manubrio dopo la correzione |
| 14:39:26 | dx | S8 | 1.2 | -3.7 | STOP_SERVIZIO | 10.57 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:39:34 | sx | B4 | -2.4 | 5.8 | STOP_SERVIZIO | 16.98 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:39:38 | dx | S8 | 4.2 | -4.1 | SUPERATO | 5.64 | riporta il manubrio dopo la correzione |
| 14:39:44 | sx | B4 | -4.1 | 7.6 | STOP_SERVIZIO | 10.96 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:39:47 | dx | B4 | 2.8 | -4.6 | STOP_SERVIZIO | 17.86 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:39:59 | sx | S8 | -6.4 | 7.6 | SUPERATO | 7.9 | riporta il manubrio dopo la correzione |
| 14:40:01 | sx | B1 | -3.8 | 21.1 | STOP_SERVIZIO | 12.21 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:40:07 | sx | B4 | -3.6 | 2.6 | STOP_SERVIZIO | 11.09 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:40:12 | dx | P5 | 1.9 | 0.7 | STOP_SERVIZIO | 10.36 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:40:17 | sx | B4 | -3.3 | 8.6 | STOP_SERVIZIO | 16.14 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:40:21 | sx | B1 | -4.7 | 3.1 | SUPERATO | 1.08 | riporta il manubrio dopo la correzione |
| 14:40:24 | sx | B4 | -3.7 | 6.7 | STOP_SERVIZIO | 11.49 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:40:32 | sx | V1 | -3.1 | 30.6 | STOP_SERVIZIO | 9.88 | riporta il manubrio dopo la correzione |
| 14:40:41 | sx | B1 | -5.1 | 13.3 | SUPERATO | 7.01 | riporta il manubrio dopo la correzione |
| 14:40:43 | dx | B1 | 3.6 | -7.4 | SUPERATO | 5.58 | riporta il manubrio dopo la correzione |
| 14:40:45 | dx | B3 | 0.9 | -1.2 | BLOCCATO | 16.38 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:41:04 | sx | B4 | -3.3 | 8.4 | STOP_SERVIZIO | 14.25 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:41:14 | dx | B4 | 2.0 | -1.6 | STOP_SERVIZIO | 13.1 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:41:19 | dx | B3 | 1.7 | -2.2 | STOP_SERVIZIO | 19.33 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:41:29 | sx | B3 | -2.4 | 31.9 | STOP_SERVIZIO | 11.9 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:42:41 | dx | B3 | 0.6 | 1.3 | STOP_SERVIZIO | 30.05 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:42:44 | dx | V1 | 2.0 | -4.0 | BLOCCATO | 21.18 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:42:47 | sx | B1 | -5.5 | 10.9 | STOP_SERVIZIO | 15.82 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:42:56 | dx | O1 | 3.7 | -0.0 | STOP_SERVIZIO | 15.65 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:43:15 | sx | B4 | -5.5 | 4.3 | ARRIVATO | 10.26 | riporta il manubrio dopo la correzione |
| 14:43:23 | sx | B1 | -3.5 | 3.6 | SUPERATO | 5.66 | riporta il manubrio dopo la correzione |
| 14:43:24 | sx | S8 | -4.1 | 4.0 | SUPERATO | 6.3 | riporta il manubrio dopo la correzione |
| 14:43:31 | sx | B4 | -4.4 | 7.9 | STOP_SERVIZIO | 9.52 | riporta il manubrio dopo la correzione |
| 14:43:38 | sx | L1 | -2.8 | 5.1 | SUPERATO | 3.47 | riporta il manubrio dopo la correzione |
| 14:43:46 | sx | B1 | -2.0 | 21.0 | STOP_SERVIZIO | 10.51 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:43:54 | sx | V1 | -6.5 | 3.5 | SUPERATO | 2.82 | riporta il manubrio dopo la correzione |
| 14:44:04 | sx | B1 | -2.5 | 2.3 | STOP_SERVIZIO | 8.08 | riporta il manubrio dopo la correzione |
| 14:44:12 | sx | P5 | -3.0 | 2.2 | STOP_SERVIZIO | 11.8 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:44:16 | dx | V3 | 3.5 | -12.8 | STOP_SERVIZIO | 13.17 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:44:23 | sx | C6 | -1.3 | 9.5 | BLOCCATO | 16.59 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:44:29 | sx | B4 | -2.2 | 9.2 | STOP_SERVIZIO | 8.35 | riporta il manubrio dopo la correzione |
| 14:45:37 | sx | B4 | -5.4 | 4.6 | SUPERATO | 5.86 | riporta il manubrio dopo la correzione |
| 14:45:38 | sx | B4 | -2.5 | 2.5 | ARRIVATO | 7.06 | riporta il manubrio dopo la correzione |
| 14:45:52 | sx | B3 | -0.1 | 13.6 | BLOCCATO | 30.28 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:45:56 | sx | B3 | -3.9 | 7.0 | STOP_SERVIZIO | 18.55 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:46:04 | dx | B4 | 1.6 | -0.0 | STOP_SERVIZIO | 16.35 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:46:23 | dx | B4 | 2.1 | -5.3 | BLOCCATO | 16.75 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:46:27 | dx | B4 | 3.1 | -0.9 | STOP_SERVIZIO | 12.28 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:46:35 | sx | B3 | -2.8 | 0.3 | STOP_SERVIZIO | 11.54 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:46:40 | sx | B3 | -2.0 | 1.1 | STOP_SERVIZIO | 12.4 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:15 | sx | S8 | -2.9 | -4.7 | STOP_SERVIZIO | 30.49 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:20 | sx | B3 | -1.6 | 5.8 | BLOCCATO | 22.2 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:23 | dx | S8 | 2.7 | -7.4 | STOP_SERVIZIO | 20.25 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:27 | dx | B3 | 2.3 | 1.9 | STOP_SERVIZIO | 16.38 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:31 | dx | O1 | 2.3 | 0.1 | STOP_SERVIZIO | 10.07 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:36 | sx | B1 | -0.1 | -0.1 | BLOCCATO | 30.0 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:48 | dx | S8 | 1.0 | -0.0 | STOP_SERVIZIO | 30.4 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:47:56 | dx | B4 | -0.0 | 0.0 | BLOCCATO | 30.1 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:48:00 | dx | B1 | 0.3 | -0.1 | BLOCCATO | 30.4 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:48:08 | sx | S8 | -0.3 | 0.0 | BLOCCATO | 30.34 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:48:17 | sx | S8 | -0.5 | 0.3 | BLOCCATO | 30.56 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |
| 14:48:19 | dx | S8 | -0.0 | -0.3 | BLOCCATO | 30.01 | si_oppone (corsa bloccata/troppo lunga con corrente alta) |

## Errori: causa, comparto, proposta (da confermare con Daniele sulla pagina)

1. **Freno non comandato per 5 min e mezzo (14:46:21-14:51:49)** — dopo "loop lento: 748 ms" lo speed_limiter_v3 smette di scrivere
   (attivo_*.csv e speed_limiter_v3_*.jsonl finiscono) e nel registro attuatori non c'e' piu' nessun comando al servo fino al master OFF;
   Asmile intanto chiede 74 frenate (B3, V1, O1, P1, L1, ...). In quel tratto cadono 18 dei 37 interventi di freno di Daniele e 14
   delle 35 "emergenze mancate". Comparto: NESSUNO dei 7 (servizio di attuazione sul Pi, speed_limiter_v3). Proposta: watchdog sul
   limiter (battito < 200 ms, altrimenti avviso sonoro + Asmile in ombra dichiarata), registrare la causa (traceback / blocco I/O) e
   capire il blocco prima del prossimo giro. Da guardare a Pi acceso, col vai di Daniele (qui il Pi non e' stato toccato).
2. **Lo zero dello sterzo slitta durante il giro** — a ruota dritta (giroscopio ~0) l'encoder legge +6..+8 gradi fino alle 14:45:56,
   poi -12..-14 (salto di 22 gradi dopo una corsa BLOCCATO a 30 A sx), poi +4 dalle 14:50:41, ~0 nel secondo giro. Il manubrio e
   l'encoder (uscita della 1:5) non restano legati: a 30 A la cinghia/pulegge salta. Effetti: il corridoio di bordo (curvatura per meta'
   dallo sterzo, k = tan(0,55 x gradi)/1,15) piega di ~0,04 1/m (1 m a 7 m) dalla parte sbagliata, e i target delle correzioni sono
   in gradi "sbagliati". Comparto 6 (corridoio) + meccanica sterzo. Proposta: finche' non ci sono AS5047P sul motore + pulegge 20 denti,
   corridoio col solo giroscopio (peso_imu 1,0) e zero stimato in corsa (mediana dell'encoder quando gz ~0 e v > 1,5 m/s), con
   allarme se lo zero salta > 3 gradi; corrente massima della corsa sotto la soglia di salto della cinghia.
3. **Stop persi** — 20 fermate di Daniele: 11 con uno stop visto dal maestro (cartello o linea), Asmile L1 solo in 4. Dove il maestro vede
   la linea di stop a terra, la segmentazione di bordo (s4m) sullo stesso fotogramma la colora quasi sempre 'strada' (frazione stop 0-0,07
   nel riquadro del maestro; solo alle 14:48:20 0,86 e li' L1 scatta). Comparto 1 (segmentazione: classe 'linea di stop a terra' e
   'cartello stop'), non la regola L1. Proposta: casi stop di questo giro (maestro + risposte di Daniele) nel set della linea di stop,
   allenare una COPIA e misurare classe per classe prima di toccare Asmile; la regola L1 resta.
4. **Emergenze non scattate / frenate tardive** — 35 casi (22 frenate forti di Daniele >= 1,5 m/s2 senza emergenza di Asmile, 13 dove il
   maestro vede auto/persone a 1,5-5 m nel percorso vero e Asmile dice niente/allerta). Negli oggetti di bordo di quei momenti molte
   macchie vicine sono scartate da F10 (meno di 2 misure coerenti in 0,3 s) o F2/F4: l'oggetto c'e' ma non diventa traccia. Comparti 4
   (tracce) e 5 (filtri), poi 7 (E1 chiede 3 misure in 0,4 s e il centro del corridoio, che col corridoio storto del punto 2 sbaglia).
   Proposta: misurare sui casi della pagina quante volte la traccia giusta muore per F10; F10 per persone/veicoli dentro 5 m su 2 misure
   in 0,4 s; rifare il conto dopo aver sistemato il corridoio (punto 2).
5. **Sterzo: correzioni che non servono e che Daniele contrasta** — 213 corse: 88 annullate da "VERSO SBAGLIATO" con 10-17 passi di
   encoder (0,1 gradi: il tremolio del manubrio in mano a Daniele, non il motore), 31 a 28-31 A (25 senza muoversi: Daniele tiene o
   meccanica bloccata), 18 riportate da Daniele entro 2 s. Delle 43 corse fatte (>= 3 gradi) 29 sx e 14 dx; il maestro non trova motivo
   per 2 correzioni dx B1/B4 (muri lontani 10-11 m letti "al centro"); le S8 (margine dal muro) restano da giudicare a occhio. La
   sensazione "tira a destra" coincide col tratto in cui lo zero era +7 gradi (punto 2). Comparto 7 (B4/B1 su muri lontani: lato
   giusto ma oltre lo spazio di frenata non serve) + attuazione (soglia VERSO SBAGLIATO, target dal p_rif vecchio: una corsa ha chiesto
   26,7 gradi dal punto in cui era il manubrio, il tetto 6 vale solo da p_rif). Proposta: B1/B4 solo entro 1,5 x spazio di frenata;
   soglia VERSO SBAGLIATO >= 1 grado; target = posizione ATTUALE +- gradi (tetto vero), mai oltre.
6. Frenate di Asmile eseguite senza motivo per il maestro nei 2 s: 6 (le 3 L1 delle 14:45:44 sono lo stop che il maestro vede 4 s prima:
   giuste; 2 P3 "bici a 0,7-1,3 m" a bici quasi ferma alle 14:32; 1 B3 muro in curva alle 14:40:46),
   e 151 richieste ma solo 21 hanno davvero frenato (angolo >= 35 gradi: sotto 35 la pinza non morde; misurato su questo giro).


## Risposta a Daniele 14/12: perche' Asmile non ha fatto quello che ho fatto io

- **Sterzo sempre a sinistra = zero sbagliato.** Correzioni B1+B4 (muri lontani 8-14 m "al centro"): fino alle 14:45:56 (zero +7 gradi)
  39 a sinistra e 11 a destra; dopo il salto a -12 gradi (14:46-14:50:41) si girano: B4 14 a destra e 3 a sinistra; con zero ~0
  (secondo giro) pari. Il corridoio piega dalla parte sbagliata, un muro che e' di lato finisce "al centro" e Asmile ti sposta
  verso l'altro lato, cioe' verso l'altro muro nelle vie strette. In piu' B4 reagisce a muri a 8-14 m, oltre lo spazio di frenata.
- **Freno:** dei 37 interventi di Daniele 18 col limiter muto (14:46:21-14:51:49, Asmile chiedeva ma nessuno eseguiva); 20 con Asmile
  su "niente/libero" o solo correzione di sterzo (muro vicino di lato trattato con S8/B1 = sterzo, non freno; B3 "si sta curvando"
  zittisce il muro davanti); quando chiede "frena dolce" l'angolo resta 12-30 gradi e la pinza morde solo da 35.
- **Macchine viste dal maestro e Asmile niente:** 14:41:02 (4,0 m), 14:42:05 (4,4), 14:42:18 (5,0), 14:44:39 (1,5), 14:45:20 (2,6),
  14:46:07 (2,2), 14:48:44 (1,5): l'oggetto c'e' nella segmentazione ma non diventa traccia (filtro F10) o cade fuori dal corridoio storto.
- **Stop persi:** 14:44:00 e 14:44:03 (cartello, 8,7 e 1,8 m), 14:44:45 e 14:44:58 (linea, 1,6 e 2,3 m), 14:48:18 (linea 2,3 m, frenavi tu);
  visti: 14:45:39 (cartello) e 14:47:57 (linea). La regola L1 c'e', la segmentazione di bordo colora la linea come strada.
