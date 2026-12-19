# STOP v1.2.11 — rallenta dolce prima della L1 (parametri {'A_INIZIO': 0.68, 'A_PICCO': 1.6, 'D_RES_STOP': 0.05, 'T_LAT_STOP': 0.6, 'STOP_RALL_D': 12.0, 'STOP_RALL_A': 0.3, 'STOP_RALL_A_MIN': 0.2, 'STOP_RALL_A_TIENI': 0.1})

## n1912
- base: L1 rallenta 0 passi (0 episodi, FUORI dagli STOP 0), L1 stop 14 passi (3 episodi, FUORI 1); linea confermata fuori dagli STOP (s): [156, 157, 158]
  - FUORI t 156.3 s 5.2 km/h n 9: STOP a 2.4 m: decel 0.73
- nuova: L1 rallenta 12 passi (3 episodi, FUORI dagli STOP 0), L1 stop 14 passi (3 episodi, FUORI 1); linea confermata fuori dagli STOP (s): [156, 157, 158]
  - FUORI t 156.3 s 5.2 km/h n 9: STOP a 2.4 m: decel 0.73
- decisioni diverse base/nuova: 12 (fuori dagli STOP: 0)
- STOP 152 s: linea confermata {'t': 150.0, 'kmh': 9.2, 'd': 15.31}, primo rallenta {'t': 150.9, 'kmh': 10.4, 'd': 11.44}, prima frenata L1 {'t': 151.7, 'kmh': 11.2, 'd': 8.04}
- STOP piazza 309 s: linea confermata None, primo rallenta None, prima frenata L1 None

## g1912
- base: L1 rallenta 0 passi (0 episodi, FUORI dagli STOP 0), L1 stop 14 passi (2 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- nuova: L1 rallenta 11 passi (3 episodi, FUORI dagli STOP 0), L1 stop 14 passi (2 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- decisioni diverse base/nuova: 11 (fuori dagli STOP: 0)
- STOP 182 s: linea confermata {'t': 177.1, 'kmh': 8.9, 'd': 15.74}, primo rallenta {'t': 178.0, 'kmh': 9.1, 'd': 8.75}, prima frenata L1 {'t': 179.8, 'kmh': 9.5, 'd': 6.21}

## g1637
- base: L1 rallenta 0 passi (0 episodi, FUORI dagli STOP 0), L1 stop 7 passi (1 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- nuova: L1 rallenta 8 passi (3 episodi, FUORI dagli STOP 0), L1 stop 7 passi (1 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- decisioni diverse base/nuova: 8 (fuori dagli STOP: 0)
- STOP 126 s: linea confermata {'t': 121.8, 'kmh': 10.3, 'd': 15.13}, primo rallenta {'t': 122.9, 'kmh': 10.4, 'd': 9.58}, prima frenata L1 {'t': 124.1, 'kmh': 10.4, 'd': 7.88}

## g1642
- base: L1 rallenta 0 passi (0 episodi, FUORI dagli STOP 0), L1 stop 0 passi (0 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- nuova: L1 rallenta 0 passi (0 episodi, FUORI dagli STOP 0), L1 stop 0 passi (0 episodi, FUORI 0); linea confermata fuori dagli STOP (s): []
- decisioni diverse base/nuova: 0 (fuori dagli STOP: 0)
- STOP 44 s: linea confermata None, primo rallenta None, prima frenata L1 None

## Fermo simulato a giro chiuso (residuo = d della L1 al fermo; negativo = oltre)
- taratura 152 s: {'residuo': 0.26, 't': 4.7, 'prima_azione_d': 8.6, 'prima_frenata_d': 8.6, 'v_alla_frenata_kmh': 10.9}
- taratura piazza 309 s: {'residuo': 0.07, 't': 4.1, 'prima_azione_d': 5.6, 'prima_frenata_d': 5.6, 'v_alla_frenata_kmh': 8.6}
| caso | errore d L1 | linea confermata da | base: 1a frenata d / km/h, residuo | nuova: 1a azione d, 1a frenata d / km/h, residuo | guadagno m |
|---|---|---|---|---|---|
| notte 152 s (11 km/h) | 0.0 | 12.0 | 8.5 / 11.0, 0.26 | 11.6, 7.9 / 10.5, 0.38 | 0.12 |
| notte 152 s (11 km/h) | 0.0 | 10.0 | 8.5 / 11.0, 0.26 | 9.7, 8.5 / 11.0, 0.51 | 0.25 |
| notte 152 s (11 km/h) | 0.0 | 8.0 | 7.9 / 11.0, 0.12 | 7.9, 7.9 / 11.0, 0.31 | 0.19 |
| notte 152 s (11 km/h) | 0.0 | 6.0 | 5.5 / 11.0, -0.45 | 5.5, 5.5 / 11.0, -0.45 | 0.0 |
| piazza 309 s (8,6 km/h) | 0.0 | 12.0 | 5.4 / 8.6, 0.05 | 11.6, None / None, 0.46 | 0.41 |
| piazza 309 s (8,6 km/h) | 0.0 | 10.0 | 5.4 / 8.6, 0.05 | 9.7, 3.2 / 6.2, 0.29 | 0.24 |
| piazza 309 s (8,6 km/h) | 0.0 | 8.0 | 5.4 / 8.6, 0.05 | 7.8, 5.4 / 8.4, 0.6 | 0.55 |
| piazza 309 s (8,6 km/h) | 0.0 | 6.0 | 5.4 / 8.6, 0.05 | 5.8, 5.4 / 8.6, 0.47 | 0.42 |
| giorno 16:42 (7,6 km/h) | 0.0 | 12.0 | 4.3 / 7.6, 0.86 | 11.9, None / None, 0.62 | -0.24 |
| giorno 16:42 (7,6 km/h) | 0.0 | 10.0 | 4.3 / 7.6, 0.86 | 9.8, 0.3 / 1.1, 0.27 | -0.59 |
| giorno 16:42 (7,6 km/h) | 0.0 | 8.0 | 4.3 / 7.6, 0.86 | 7.7, 2.8 / 5.6, 0.33 | -0.53 |
| giorno 16:42 (7,6 km/h) | 0.0 | 6.0 | 4.3 / 7.6, 0.86 | 5.6, 4.3 / 7.6, 0.44 | -0.42 |
| giorno 16:37 (10 km/h) | 0.0 | 12.0 | 7.3 / 10.1, 0.11 | 11.8, 5.0 / 8.1, 0.59 | 0.48 |
| giorno 16:37 (10 km/h) | 0.0 | 10.0 | 7.3 / 10.1, 0.11 | 9.5, 7.3 / 10.1, 0.46 | 0.35 |
| giorno 16:37 (10 km/h) | 0.0 | 8.0 | 7.3 / 10.1, 0.11 | 7.8, 7.3 / 10.1, 0.5 | 0.39 |
| giorno 16:37 (10 km/h) | 0.0 | 6.0 | 5.6 / 10.1, 0.45 | 5.6, 5.6 / 10.1, 0.45 | 0.0 |
| 15 km/h | 0.0 | 12.0 | 11.5 / 15.0, 0.28 | 11.5, 11.5 / 15.0, 0.44 | 0.16 |
| 15 km/h | 0.0 | 10.0 | 9.8 / 15.0, 0.49 | 9.8, 9.8 / 15.0, 0.49 | 0.0 |
| 15 km/h | 0.0 | 8.0 | 7.3 / 15.0, -3.08 | 7.3, 7.3 / 15.0, -3.08 | 0.0 |
| 15 km/h | 0.0 | 6.0 | 5.7 / 15.0, -3.02 | 5.7, 5.7 / 15.0, -3.02 | 0.0 |
| notte 152 s (11 km/h) | 1.6 | 12.0 | 8.3 / 11.0, -1.33 | 11.9, 7.2 / 10.0, -1.09 | 0.24 |
| notte 152 s (11 km/h) | 1.6 | 10.0 | 8.3 / 11.0, -1.33 | 9.5, 8.3 / 11.0, -1.06 | 0.27 |
| notte 152 s (11 km/h) | 1.6 | 8.0 | 7.7 / 11.0, -1.42 | 7.7, 7.7 / 11.0, -1.13 | 0.29 |
| notte 152 s (11 km/h) | 1.6 | 6.0 | 5.8 / 11.0, -1.61 | 5.8, 5.8 / 11.0, -1.61 | 0.0 |
| piazza 309 s (8,6 km/h) | 1.6 | 12.0 | 5.5 / 8.6, -1.53 | 11.8, None / None, -1.1 | 0.43 |
| piazza 309 s (8,6 km/h) | 1.6 | 10.0 | 5.5 / 8.6, -1.53 | 9.8, 3.1 / 6.0, -1.24 | 0.29 |
| piazza 309 s (8,6 km/h) | 1.6 | 8.0 | 5.5 / 8.6, -1.53 | 7.9, 5.1 / 8.2, -0.99 | 0.54 |
| piazza 309 s (8,6 km/h) | 1.6 | 6.0 | 5.5 / 8.6, -1.53 | 5.5, 5.5 / 8.6, -0.84 | 0.69 |
| giorno 16:42 (7,6 km/h) | 1.6 | 12.0 | 4.3 / 7.6, -0.78 | 11.8, None / None, -0.92 | -0.14 |
| giorno 16:42 (7,6 km/h) | 1.6 | 10.0 | 4.3 / 7.6, -0.78 | 9.7, None / None, -0.67 | 0.11 |
| giorno 16:42 (7,6 km/h) | 1.6 | 8.0 | 4.3 / 7.6, -0.78 | 7.6, 2.7 / 5.6, -1.12 | -0.34 |
| giorno 16:42 (7,6 km/h) | 1.6 | 6.0 | 4.3 / 7.6, -0.78 | 5.9, 4.3 / 7.5, -1.27 | -0.49 |
| giorno 16:37 (10 km/h) | 1.6 | 12.0 | 7.2 / 10.1, -1.47 | 11.7, 4.9 / 8.1, -1.01 | 0.46 |
| giorno 16:37 (10 km/h) | 1.6 | 10.0 | 7.2 / 10.1, -1.47 | 9.4, 7.2 / 10.1, -1.02 | 0.45 |
| giorno 16:37 (10 km/h) | 1.6 | 8.0 | 7.2 / 10.1, -1.47 | 7.8, 7.2 / 10.1, -1.17 | 0.3 |
| giorno 16:37 (10 km/h) | 1.6 | 6.0 | 5.5 / 10.1, -1.23 | 5.5, 5.5 / 10.1, -1.23 | 0.0 |
| 15 km/h | 1.6 | 12.0 | 11.4 / 15.0, -1.31 | 11.4, 11.4 / 15.0, -1.21 | 0.1 |
| 15 km/h | 1.6 | 10.0 | 9.8 / 15.0, -1.08 | 9.8, 9.8 / 15.0, -1.08 | 0.0 |
| 15 km/h | 1.6 | 8.0 | 7.3 / 15.0, -3.05 | 7.3, 7.3 / 15.0, -3.05 | 0.0 |
| 15 km/h | 1.6 | 6.0 | 5.6 / 15.0, -3.08 | 5.6, 5.6 / 15.0, -3.08 | 0.0 |
