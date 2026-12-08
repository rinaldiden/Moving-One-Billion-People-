# Studio nel tempo: chi entra nel corridoio (08/12)

Script: `training/virtuale/studia_ingressi.py` (correzione 2 di Daniele, video v1.1 165941 01:18.4). Giri: session_20261203_114254 (v1_1c), session_20261203_171330 (v1_1c), session_20261203_173452 (v1_1c), session_20261201_151327 (v1_1c), session_20261130_155957_39cced83 (v1_1c), session_20261207_165941 (v11c), session_20261207_171444 (v11c).
Dati: oggetti tracciati dalla catena di bordo v1.1 corretta (5 Hz) e sensori di Daniele. Episodio = una persona/bici/veicolo FUORI dal corridoio 1,30 m che va verso di lui (bordo interno >= 0,20 m/s tolti 2 sigma, seguita >= 0,6 s). Entra = arriva nel corridoio entro 4 s. Daniele frena = in frenata o decel > 0,8 m/s2 da 0,5 s prima a 1 s dopo l'ingresso.

Episodi: **72**.

| fascia (distanza al primo segnale) | episodi | entrano | Daniele frena (entrano / non entrano) | gap dal corridoio p50 / p90 (entrano) | gap p50 (non entrano) | vel. laterale p50 entrano / non | anticipo p50 / p10 | distanza all'ingresso p50 |
|---|---|---|---|---|---|---|---|---|
| sotto 5 m | 35 | 9 | 5 / 8 | 0.08 / 0.45 m | 0.27 m | 0.66 / 0.59 m/s | 0.6 / 0.2 s | 2.27 m |
| 5-10 m | 37 | 10 | 7 / 13 | 0.07 / 0.41 m | 0.58 m | 0.68 / 0.84 m/s | 0.7 / 0.2 s | 7.41 m |
| oltre 10 m | 0 | 0 | 0 / 0 | None / None m | None m | None / None m/s | None / None s | None m |

## Soglie consigliate (la fascia laterale e il margine C6 piu' stretti che prendono >= 90% delle entrate con meno allarmi)

| fascia distanza | fascia laterale G (m dal bordo) | margine C6 (t_in <= t_arr + m) | entrate prese | allarmi su chi non entra | precisione |
|---|---|---|---|---|---|
| sotto 5 m | 1.0 | 0.0 s | 9/9 (100.0%) | 22 | 29.0% |
| 5-10 m | 0.5 | 0.0 s | 9/10 (90.0%) | 13 | 40.9% |

Tabelle complete (tutte le coppie G, m) in `studio_ingressi.json`. Episodi uno per uno:

| giro | video | classe | d0 m | gap0 m | v lat m/s | t_in s | t_arr s | entra | anticipo s | Daniele frena | Asmile (regole che frenano) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| cced83 | 22:28.1 | persona | 2.38 | 0.08 | 0.66 | 0.12 | 7.93 | no |  | no |  |
| cced83 | 27:20.0 | veicolo | 6.05 | 0.8 | 0.92 | 0.87 | 20.17 | no |  | SI | O1, P3 |
| cced83 | 27:21.0 | veicolo | 1.85 | 0.49 | 0.68 | 0.72 | 1.53 | no |  | SI |  |
| cced83 | 27:28.0 | persona | 2.51 | 0.99 | 0.52 | 1.9 | 8.37 | no |  | no | P1, P3, X1 |
| 151327 | 05:19.0 | persona | 6.17 | 0.67 | 1.14 | 0.59 | 2.03 | no |  | no | B4, P4 |
| 151327 | 05:36.0 | persona | 6.7 | 0.02 | 0.65 | 0.03 | 3.25 | no |  | SI | C6, P1, X1 |
| 151327 | 05:38.4 | veicolo | 9.29 | 1.0 | 1.18 | 0.85 | 5.35 | no |  | no |  |
| 151327 | 06:18.0 | persona | 9.39 | 0.4 | 0.55 | 0.73 | 3.23 | SI | 0.2 | no |  |
| 151327 | 06:31.4 | persona | 3.77 | 0.08 | 0.5 | 0.16 | 5.05 | SI | 0.2 | SI | P1 |
| 151327 | 06:41.6 | veicolo | 5.86 | 0.01 | 0.71 | 0.01 | 2.51 | SI | 0.4 | SI | V1 |
| 151327 | 06:43.0 | veicolo | 4.02 | 0.04 | 0.51 | 0.08 | 2.63 | no |  | SI | V1 |
| 151327 | 07:08.2 | persona | 5.86 | 0.41 | 0.45 | 0.91 | 2.7 | no |  | SI | E1, V1, X1 |
| 151327 | 07:13.8 | persona | 4.5 | 0.07 | 0.46 | 0.15 | 2.95 | SI | 0.8 | no | C7, X1 |
| 151327 | 07:17.8 | veicolo | 6.08 | 0.1 | 0.84 | 0.12 | 2.25 | no |  | no | O1 |
| 151327 | 07:55.6 | veicolo | 9.3 | 0.24 | 0.79 | 0.3 | 5.7 | SI | 1.4 | SI | C6, O1, P2 |
| 151327 | 07:56.4 | veicolo | 8.13 | 0.27 | 0.74 | 0.36 | 5.09 | no |  | no | P2 |
| 151327 | 08:27.2 | persona | 5.32 | 0.44 | 0.37 | 1.19 | 1.58 | no |  | no | P5 |
| 114254 | 05:51.2 | veicolo | 6.98 | 0.11 | 0.84 | 0.13 | 2.7 | no |  | no | O1 |
| 114254 | 06:53.3 | veicolo | 8.27 | 0.6 | 0.46 | 1.3 | 27.57 | no |  | no | P3 |
| 114254 | 07:00.3 | veicolo | 4.49 | 0.52 | 0.75 | 0.69 | 5.54 | no |  | SI |  |
| 114254 | 07:08.3 | veicolo | 2.97 | 0.06 | 0.75 | 0.08 | 3.33 | no |  | no | P2 |
| 171330 | 07:22.6 | persona | 8.02 | 0.91 | 0.66 | 1.38 | 3.51 | no |  | no | X1 |
| 171330 | 07:25.6 | persona | 8.3 | 0.06 | 0.57 | 0.11 | 2.91 | SI | 1.4 | no | O1, P1, P5, X1 |
| 171330 | 09:26.6 | veicolo | 8.36 | 0.03 | 1.17 | 0.03 | 10.17 | no |  | SI |  |
| 171330 | 09:35.6 | veicolo | 7.08 | 0.23 | 0.67 | 0.34 | 3.39 | no |  | SI | P1 |
| 171330 | 09:36.0 | veicolo | 5.42 | 0.06 | 0.47 | 0.13 | 2.57 | no |  | SI | P1 |
| 171330 | 09:41.6 | bici | 4.97 | 1.34 | 1.94 | 0.69 | 2.68 | no |  | no | X1 |
| 171330 | 10:02.0 | veicolo | 1.91 | 0.07 | 0.65 | 0.11 | 3.84 | SI | 0.2 | SI | O1 |
| 173452 | 00:29.0 | veicolo | 6.72 | 0.4 | 0.82 | 0.49 | 3.49 | no |  | no | C6 |
| 173452 | 00:31.0 | veicolo | 5.74 | 0.87 | 1.32 | 0.66 | 2.27 | no |  | no |  |
| 173452 | 01:27.0 | veicolo | 4.61 | 0.22 | 0.89 | 0.25 | 2.07 | no |  | SI | C6 |
| 173452 | 01:27.2 | veicolo | 7.25 | 0.88 | 1.27 | 0.69 | 3.28 | no |  | SI | C6 |
| 173452 | 01:54.4 | veicolo | 7.03 | 0.85 | 0.95 | 0.89 | 2.42 | no |  | SI | C6 |
| 173452 | 01:57.4 | veicolo | 8.74 | 0.63 | 0.73 | 0.86 | 4.16 | no |  | SI |  |
| 173452 | 02:01.8 | veicolo | 8.64 | 0.06 | 1.58 | 0.04 | 4.52 | SI | 1.0 | SI | O1 |
| 173452 | 02:03.8 | veicolo | 5.19 | 0.02 | 0.65 | 0.03 | 3.63 | SI | 2.0 | SI | O1, P2 |
| 173452 | 02:06.4 | veicolo | 3.18 | 0.04 | 0.6 | 0.07 | 10.6 | no |  | no | P2 |
| 173452 | 02:06.6 | veicolo | 3.57 | 0.03 | 0.42 | 0.07 | 11.9 | no |  | no | P2 |
| 173452 | 02:06.8 | veicolo | 1.78 | 0.02 | 0.65 | 0.03 | 2.76 | no |  | no | C6, P2 |
| 173452 | 02:14.2 | veicolo | 3.6 | 0.31 | 0.79 | 0.39 | 3.4 | no |  | no | O1, X1 |
| 173452 | 02:33.8 | veicolo | 3.51 | 0.48 | 0.38 | 1.26 | 1.15 | no |  | no |  |
| 173452 | 02:41.0 | veicolo | 3.59 | 0.47 | 0.39 | 1.21 | 1.26 | no |  | no |  |
| 173452 | 02:41.8 | veicolo | 5.31 | 0.58 | 0.43 | 1.35 | 1.88 | no |  | no |  |
| 173452 | 02:42.8 | veicolo | 2.84 | 0.42 | 0.87 | 0.48 | 0.99 | SI | 0.6 | no |  |
| 173452 | 02:43.4 | veicolo | 5.18 | 0.73 | 0.59 | 1.24 | 1.82 | no |  | no |  |
| 173452 | 02:45.2 | veicolo | 4.24 | 0.26 | 0.43 | 0.6 | 1.47 | no |  | no |  |
| 173452 | 02:46.4 | veicolo | 5.0 | 0.83 | 0.41 | 2.02 | 1.73 | no |  | no |  |
| 173452 | 02:49.0 | veicolo | 1.9 | 0.24 | 0.33 | 0.73 | 0.63 | no |  | no |  |
| 173452 | 02:51.4 | veicolo | 2.15 | 0.28 | 0.59 | 0.47 | 0.76 | no |  | no |  |
| 173452 | 03:43.0 | veicolo | 3.29 | 0.59 | 0.59 | 1.0 | 2.03 | no |  | SI |  |
| 173452 | 03:44.0 | veicolo | 8.44 | 0.76 | 1.91 | 0.4 | 6.24 | no |  | SI |  |
| 173452 | 05:04.0 | bici | 4.53 | 0.07 | 1.61 | 0.04 | 2.35 | SI | 0.8 | SI | C6, E1, P1, V1 |
| 165941 | 01:17.4 | veicolo | 4.54 | 0.55 | 0.9 | 0.61 | 2.69 | SI | 1.2 | SI | P3, X1 |
| 165941 | 01:18.4 | persona | 3.37 | 0.24 | 1.17 | 0.21 | 5.13 | SI | 0.2 | SI | P1, P3, X1 |
| 165941 | 01:23.8 | veicolo | 5.71 | 1.02 | 1.04 | 0.98 | 2.47 | no |  | no | C6 |
| 165941 | 01:25.0 | veicolo | 4.58 | 0.67 | 0.84 | 0.8 | 1.93 | no |  | no |  |
| 165941 | 02:00.6 | persona | 8.86 | 0.1 | 0.76 | 0.13 | 4.74 | SI | 0.2 | SI | P1 |
| 165941 | 02:03.6 | persona | 8.75 | 0.02 | 0.55 | 0.04 | 8.6 | SI | 0.2 | SI | P1 |
| 165941 | 02:14.0 | veicolo | 3.03 | 0.61 | 1.52 | 0.4 | 0.76 | no |  | no |  |
| 165941 | 02:22.2 | veicolo | 3.88 | 0.73 | 0.48 | 1.52 | 1.05 | no |  | no |  |
| 165941 | 02:32.4 | veicolo | 2.22 | 0.03 | 0.59 | 0.05 | 0.75 | no |  | no |  |
| 165941 | 02:41.6 | persona | 8.21 | 0.11 | 0.92 | 0.12 | 3.06 | no |  | SI | X1 |
| 165941 | 02:43.6 | persona | 5.91 | 0.04 | 1.54 | 0.03 | 3.61 | no |  | SI | X1 |
| 165941 | 02:50.0 | veicolo | 2.16 | 0.17 | 0.66 | 0.26 | 1.6 | SI | 0.4 | no | O1 |
| 165941 | 02:56.4 | persona | 2.93 | 0.05 | 0.56 | 0.09 | 2.2 | SI | 1.0 | no | P1, V1 |
| 165941 | 02:57.4 | persona | 2.01 | 0.02 | 0.4 | 0.05 | 1.62 | no |  | SI | C7, P1, V1 |
| 171444 | 00:38.4 | veicolo | 6.58 | 0.54 | 0.44 | 1.23 | 4.01 | SI | 1.4 | no | C6 |
| 171444 | 00:45.8 | veicolo | 4.73 | 0.77 | 0.81 | 0.95 | 1.36 | no |  | no |  |
| 171444 | 01:56.4 | veicolo | 5.38 | 0.06 | 2.04 | 0.03 | 2.0 | no |  | SI | C6, P1 |
| 171444 | 01:56.4 | veicolo | 3.2 | 0.07 | 0.9 | 0.08 | 1.19 | no |  | SI | P1 |
| 171444 | 01:56.4 | veicolo | 5.68 | 0.07 | 0.89 | 0.08 | 2.11 | SI | 0.2 | SI | P1 |
| 171444 | 02:38.6 | bici | 1.78 | 0.04 | 0.44 | 0.09 | 1.07 | no |  | SI | X1 |
