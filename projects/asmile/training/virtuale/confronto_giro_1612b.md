# Giro del 16/12 15:25 (Asmile v1.2.8 su #001): i numeri del giro

Generato da `training/virtuale/confronto_giro_1612b.py md` (passi tratti, analisi, perse, corse; dati locali in asmile-loggers/_maestro_giro_1612b/, mai su git). Solo numeri dai registri e dai sensori: il giudizio a occhio del maestro (giudizi_maestro.json, dubbi) per questo giro **non c'e' ancora**. Niente segmentazione SAM 3 su questa sessione.
Video completo: http://localhost:8765/casi/session_20261216_152540/rivedi.html - episodi: .../episodi.html

Sessione session_20261216_152540, registri giro_20261216_1525_registri. Zero sterzo 7680 (riga sterzo_calib del registro, epoca 14/12 15:37). Tratti in moto: 15:25:45-15:25:49, 15:27:30-15:29:53.
Saltato: latenze del limiter (speedlimiter_*.jsonl non scaricato per questo giro), caso del muro (solo 1612a), rigioco v1.2.8 sul Mac (non fatto), giudizi a occhio.

## In breve

- **Freno**: 20 frenate chieste da Asmile in moto (B3 8, O2 5, V1 3, E1 2, E4 1, SG 1); ricevute dal limiter 20; servo >= 35 gradi in 3. Limiter: 12739 cicli, richiesta viva in 12358, chi comanda: {'nessuno': 9001, 'asmile': 586, 'anti_impuntata': 16, 'precarica': 3136}, angolo max 50 gradi.
- **Tue frenate** (oltre il freno di Asmile, ruota e IMU d'accordo): 5: 15:27:53 4.6->0.8 km/h (2.06 m/s2); 15:29:08 7.5->0.4 km/h (3.17 m/s2); 15:29:36 12.1->10.5 km/h (1.0 m/s2); 15:29:46 10.2->7.4 km/h (1.27 m/s2); 15:29:47 4.9->0.8 km/h (1.59 m/s2).
- **Muri/persone nel corridoio vero** (passo perse): 6: TARDI/POCO 4, presa 1, PERSA 1; comparto delle non prese: regole 2, tracce 2, corridoio 1.
- **Emergenze mancate** (frenata forte tua senza emergenza di Asmile): 2: 15:29:08 decel 3.17 m/s2 da 7.5 km/h (Asmile frena_dolce, sterzo_correzione); 15:29:47 decel 1.55 m/s2 da 5.0 km/h (Asmile allerta, frena_dolce, niente, rallenta, sterzo_correzione).
- **Sterzo**: 37 corse in moto (35 col motore mosso). Ottenuto contro chiesto: troppo poco 14, troppo (va oltre) 7, tenuto troppo (arrivato ma continua a spingere) 6, non arriva 6, giusto 4. Lato contro dove sei passato (script, deriva 0,2): giusto 15, non serviva (sei andato dritto lungo il corridoio) 14, non misurabile (meno di 4,5 m percorsi) 3, lato sbagliato 3. Tuoi interventi visti: 19.
- **Tabella di verita' del lato** (corse_verita.csv, tutte le 38 corse del registro, deriva del giroscopio misurata da fermo): lato coerente 12 (n 7, 9, 10, 12, 14, 23, 24, 26, 27, 31, 34, 35); contrario 2 (n 15, 22); dubbio 24 (n 1, 2, 3, 4, 5, 6, 8, 11, 13, 16, 17, 18, 19, 20, 21, 25, 28, 29, 30, 32, 33, 36, 37, 38).
- **Attenzione deriva giroscopio**: da fermo il giroscopio legge circa +1,9 gradi/s (anche nel giro delle 10:29), lo script ne toglie 0,2. Il percorso vero tende quindi a piegare a sinistra di ~0,1 m a 4,5 m: i giudizi 'lato' dello script (pagine) vanno letti con questo margine; corse_verita.csv li da' con entrambe.
- Carico del Pi nel giro: load max 6.64 (mediana 5.5), temperatura max 50.1 gradi, frequenza min 2400 MHz.
- On-check (2026-12-16 15:27:21): ok=True, promossa a buona=True.
- Ritardo lato Asmile (in moto, 843 campioni): foto->decisione 113 ms (p95 155, max 201), catena di bordo 87 ms (p95 112, max 162).

## Muri e persone nel corridoio vero

| ora | cosa | d inizio -> min | km/h | decel richiesta | esito | regole freno | angolo | decel misurata | causa | tu freni |
|---|---|---|---|---|---|---|---|---|---|---|
| 15:27:51 | muri | 4.82 -> 1.98 | 8.4 | 2.22 | TARDI/POCO | B3, E1, O1, V1 | 49.7 | 2.06 | regole (O1: muri 2.1 m al centro: decel 1.60 + sterzo dx 0.30 m (S8)) | si |
| 15:28:15 | muri | 5.07 -> 2.85 | 7.7 | 1.12 | presa | O2, V1 | 31.0 | 0.49 | - | no |
| 15:28:34 | muri | 2.47 -> 1.89 | 8.5 | 3.06 | TARDI/POCO | O2 | 25.7 | 0.53 | tracce (F10: traccia non matura) | no |
| 15:29:07 | muri | 2.97 -> 2.0 | 7.6 | 2.54 | TARDI/POCO | O2 | 24.0 | 3.17 | tracce (F10: traccia non matura) | si |
| 15:29:23 | muri | 5.28 -> 5.28 | 10.8 | 1.17 | PERSA |  | 24.0 | 0.48 | corridoio (Asmile lo mette sul bordo/fuori) | no |
| 15:29:47 | muri | 1.71 -> 1.69 | 5.8 | 1.75 | TARDI/POCO | O2, V1 | 25.0 | 1.59 | regole (B3: muri 1.7 m davanti in curva, nessun passaggio libero: niente sterzo (f) | si |

## Frenate chieste da Asmile in moto

| ora | s | regola | motivo | Asmile km/h | seq Asmile | doveva fare il freno | limiter legge | freno fatto | tu | km/h 2 s dopo |
|---|---|---|---|---|---|---|---|---|---|---|
| 15:27:34 | 0.0 | B3 | muri 1.7 m davanti in curva, niente passaggio: frena fino a fermi | te | 4.2 | 916-916 | frenare a 1.60 m/s2 fino a 0 km/h: 0.7 s, 0.4 m (freno sopra 35 gradi) | viva | 30 gradi (asmile, precarica) | - | 0.0 |
| 15:27:40 | 0.0 | B3 | muri 1.2 m RESTA nel corridoio curvo e si avvicina (0.44 m/s su 1.2 s, | 3.7 | 964-964 | frenare a 1.60 m/s2 fino a 0 km/h: 0.6 s, 0.3 m (freno sopra 35 gradi) | viva | 41 gradi (asmile) | - | 0.1 |
| 15:27:52 | 1.33 | E1 | collisione con muri 3.8 m + sterzo dx 0.50 m (S8) | 8.1 | 1055-1064 | frenare a 2.50 m/s2 fino a 0 km/h: 0.9 s, 1.0 m (freno sopra 35 gradi) | viva | 50 gradi (asmile, precarica) | - | 0.0 |
| 15:28:16 | 0.27 | O2 | muri 3.9 m dentro la sagoma sul bordo dx: lo sterzo non basta, frena + | 7.4 | 1235-1237 | frenare a 1.60 m/s2 fino a 0 km/h: 1.3 s, 1.3 m (freno sopra 35 gradi) | viva | 29 gradi (asmile, nessuno, precarica) | - | 7.2 |
| 15:28:34 | 0.0 | O2 | fioriera 5.3 m al centro, passaggio a dx: frena e sterza (paletto) | 7.5 | 1374-1374 | frenare a 0.68 m/s2 fino a 0 km/h: 3.1 s, 3.2 m (freno sopra 35 gradi) | viva | 19 gradi (nessuno, precarica) | - | 6.5 |
| 15:28:38 | 0.67 | O2 | muri 2.4 m dentro la sagoma sul bordo sx: lo sterzo non basta, frena | 6.9 | 1401-1404 | frenare a 1.60 m/s2 fino a 0 km/h: 1.2 s, 1.1 m (freno sopra 35 gradi) | viva | 35 gradi (asmile, precarica) | - | 4.5 |
| 15:28:47 | 0.6 | V1 | varco 0.99 m < 1,10 a 1.7 m | 3.3 | 1461-1465 | frenare a 1.60 m/s2 fino a 0 km/h: 0.6 s, 0.3 m (freno sopra 35 gradi) | viva | 0 gradi (nessuno) | - | 0.0 |
| 15:28:51 | 0.0 | V1 | varco 0.85 m < 1,10 a 5.8 m in curva: rallenta (il muro lo giudica B3  | 3.7 | 1487-1487 | frenare a 0.50 m/s2 fino a 0 km/h: 2.1 s, 1.1 m (freno sopra 35 gradi) | viva | 28 gradi (asmile, precarica) | - | 5.2 |
| 15:28:52 | 2.47 | E1 | collisione con veicolo 3.2 m: dolce non basta (inf) + sterzo dx 0.50 m | 5.6 | 1494-1510 | frenare a 2.50 m/s2 fino a 0 km/h: 0.6 s, 0.5 m (freno sopra 35 gradi) | viva | 50 gradi (asmile, nessuno, precarica) | - | 0.0 |
| 15:28:55 | 1.27 | V1 | collisione con ostacolo (non auto: forma) 0.5 m | 1.9 | 1514-1520 | frenare a 2.50 m/s2 fino a 0 km/h: 0.2 s, 0.1 m (freno sopra 35 gradi) | viva | 29 gradi (nessuno) | - | 0.0 |
| 15:28:58 | 1.13 | E4 | veicolo 1.6 m al centro: decel 1.60 | 3.2 | 1533-1541 | frenare a 2.50 m/s2 fino a 0 km/h: 0.4 s, 0.2 m (freno sopra 35 gradi) | viva | 31 gradi (asmile, nessuno, precarica) | - | 4.7 |
| 15:29:00 | 0.0 | B3 | muri 1.5 m RESTA nel corridoio curvo e si avvicina (0.98 m/s su 1.1 s, | 4.7 | 1549-1549 | frenare a 1.60 m/s2 fino a 0 km/h: 0.8 s, 0.5 m (freno sopra 35 gradi) | viva | 30 gradi (asmile, precarica) | - | 4.7 |
| 15:29:05 | 0.0 | B3 | muri 4.1 m davanti in curva, niente passaggio: frena fino a fermi | CC | 6.6 | 1583-1583 | frenare a 0.50 m/s2 fino a 2 km/h: 2.8 s, 3.2 m (freno sopra 35 gradi) | viva | 30 gradi (asmile, precarica) | - | 6.6 |
| 15:29:06 | 0.0 | B3 | muri 4.0 m davanti in curva, niente passaggio: frena fino a fermi | CC | 6.3 | 1594-1594 | frenare a 0.50 m/s2 fino a 1 km/h: 2.8 s, 2.9 m (freno sopra 35 gradi) | viva | 24 gradi (nessuno, precarica) | 15:29:08 7.5->2.3 km/h (3.17 m/s2) | 6.7 |
| 15:29:08 | 0.0 | O2 | muri 1.9 m dentro la sagoma sul bordo dx: lo sterzo non basta, frena | 5.9 | 1608-1608 | frenare a 1.43 m/s2 fino a 0 km/h: 1.1 s, 0.9 m (freno sopra 35 gradi) | viva | 24 gradi (anti_impuntata, precarica) | 15:29:08 7.5->2.3 km/h (3.17 m/s2) | 0.0 |
| 15:29:26 | 0.0 | B3 | muri 8.7 m davanti in curva: rallenta dolce e sterza piano sx (passagg | 11.4 | 1735-1735 | frenare a 0.50 m/s2 fino a 6 km/h: 2.8 s, 6.9 m (freno sopra 35 gradi) | viva | 24 gradi (precarica) | - | 12.3 |
| 15:29:33 | 0.0 | B3 | muri 8.6 m davanti in curva: rallenta dolce, nessun passaggio: niente  | 11.8 | 1780-1780 | frenare a 0.50 m/s2 fino a 7 km/h: 2.8 s, 7.2 m (freno sopra 35 gradi) | viva | 26 gradi (asmile, precarica) | - | 11.9 |
| 15:29:34 | 0.0 | B3 | muri 8.5 m davanti in curva, niente passaggio: frena fino a fermi | te | 12.3 | 1788-1788 | frenare a 1.60 m/s2 fino a 0 km/h: 2.1 s, 3.6 m (freno sopra 35 gradi) | viva | 29 gradi (asmile, precarica) | - | 12.1 |
| 15:29:43 | 0.67 | SG | bici 7.6 m davanti a 7.6 m, chiudo a 3.0 m/s: tengo 5.5 m (decel 1.60) | 10.9 | 1858-1862 | frenare a 1.60 m/s2 fino a 0 km/h: 1.9 s, 2.9 m (freno sopra 35 gradi) | viva | 30 gradi (asmile, nessuno, precarica) | 15:29:46 10.2->7.4 km/h (1.25 m/s2) | 8.2 |
| 15:29:47 | 0.67 | O2 | muri 1.7 m dentro la sagoma sul bordo sx: lo sterzo non basta, frena | | 5.4 | 1884-1889 | frenare a 0.71 m/s2 fino a 0 km/h: 2.1 s, 1.6 m (freno sopra 35 gradi) | viva | 25 gradi (asmile, nessuno, precarica) | 15:29:47 5.0->2.3 km/h (1.55 m/s2) | 0.4 |

## Tue frenate (decelerazione che il freno non spiega, ruota e IMU d'accordo)

| ora | s | km/h | decel picco | angolo freno | Asmile in quel momento |
|---|---|---|---|---|---|
| 15:29:08 | 0.5 | 7.5 -> 2.3 | 3.17 | 24.0 | sterzo_correzione [B1] muri 5.4 m sul bordo dx: sterzo 0.50 m |
| 15:29:46 | 0.4 | 10.2 -> 7.4 | 1.25 | 24.0 | allerta [S8] tenuta laterale dx (S8, 0.4 s): margine sx non misurato < comodo 0.43  |
| 15:29:47 | 0.3 | 5.0 -> 2.3 | 1.55 | 25.0 | allerta [B3] muri 1.8 m davanti in curva: sterza piano dx (passaggio) + sterzo dx 0 |

## Corse di sterzo (tutte; 'vera' = il motore ha spinto e l'encoder si e' mosso)

Manubrio in gradi dal dritto (zero 7680, + = destra). Giroscopio: gz medio nella corsa e 2 s dopo (negativo = destra). Scarto vero: di quanto sei passato a destra (+) del corridoio di Asmile fra 1,5 e 4,5 m.

| ora | lato | regola | perche' | km/h | vera | chiesti | VESC fatti | esito | A max | manubrio prima->fine->2 s | gira | scarto vero m | giudizio | tu | causa |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 15:27:34 | sx | CC | curva, accanto sx - dx -0.44 m dal bordo bici: c'e' passaggi | 4.2 | si | 8.0 | -7.54 | STOP_SERVIZIO | 4.93 | -33.3 -> -40.6 -> +10.0 | sx (+8) | - | non misurabile (meno di 4,5 m percorsi) | riporta il manubrio dopo la correzione | - |
| 15:27:45 | dx | S8 | margine sx 0.22 m < 0.25 | 6.2 | si | 4.2 | 4.46 | FINE_RICHIESTA | 14.09 | -0.5 -> +3.6 -> +2.6 | dritto (+0) | 0.07 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:27:51 | dx | S8 | margine sx 0.13 m < 0.27 | 8.0 | si | 7.8 | 8.01 | FINE_RICHIESTA | 10.35 | -7.8 -> +0.4 -> +3.4 | sx (+4) | -0.11 | lato sbagliato | - | (c) corridoio curvo: prolunga la curva mentre tu raddrizzi |
| 15:28:01 | dx | S8 | margine sx 0.13 m < 0.27 | 7.9 | si | 5.8 | 6.45 | FINE_RICHIESTA | 1.62 | -4.8 -> +1.7 -> +7.3 | dritto (+2) | 0.03 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:28:02 | dx | S8 | tenuta laterale dx (S8, 0.6 s): margine sx 0.29 m < comodo 0 | 7.8 | si | 5.0 | 1.68 | FINE_RICHIESTA | 4.05 | +0.0 -> +1.7 -> +13.3 | dx (-4) | -0.04 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:28:04 | dx | B3 | muri 5.3 m davanti in curva: sterza piano dx (passaggio) | 7.2 | si | 8.0 | 5.24 | FINE_RICHIESTA | 21.9 | +8.7 -> +14.0 -> -1.1 | dx (-5) | 0.23 | giusto | riporta il manubrio dopo la correzione | - |
| 15:28:15 | dx | B4 | muri 8.1 m al centro, passaggio a dx: sposta 0.99 m | 7.7 | si | 8.0 | 2.63 | FINE_RICHIESTA | 21.88 | +2.2 -> +4.9 -> -9.6 | sx (+8) | -0.07 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) regola B4: correzione non necessaria |
| 15:28:17 | sx | B3 | muri 3.4 m davanti in curva: sterza piano sx (passaggio) | 6.9 | si | 8.0 | -4.55 | FINE_RICHIESTA | 9.61 | -13.0 -> -17.5 -> +2.1 | sx (+12) | -0.42 | giusto | riporta il manubrio dopo la correzione | - |
| 15:28:19 | dx | S8 | margine sx 0.22 m < 0.26 | 7.3 | si | 6.2 | 5.28 | FINE_RICHIESTA | 5.52 | -4.3 -> +1.8 -> +1.3 | dritto (+0) | 0.25 | giusto | - | - |
| 15:28:26 | dx | S8 | margine sx 0.13 m < 0.27 | 8.2 | si | 5.3 | 5.16 | FINE_RICHIESTA | 7.41 | -0.4 -> +4.7 -> -7.0 | dritto (+2) | 0.05 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:28:28 | sx | B1 | tenuta laterale sx (B1, 1.1 s): margine dx non misurato < co | 7.7 | si | 4.0 | -2.26 | FINE_RICHIESTA | 21.22 | -3.7 -> -5.8 -> +6.5 | sx (+4) | -0.29 | giusto | riporta il manubrio dopo la correzione | - |
| 15:28:31 | dx | S8 | tenuta laterale dx (S8, 1.2 s): margine sx non misurato < co | 7.6 | si | 7.3 | 4.49 | FINE_RICHIESTA | 32.89 | +5.0 -> +8.9 -> -1.9 | sx (+5) | 0.08 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:28:34 | dx | S8 | margine sx 0.11 m < 0.27 | 8.5 | si | 8.0 | 7.97 | FINE_RICHIESTA | 16.19 | -2.4 -> +5.6 -> -2.3 | dritto (-0) | 0.1 | giusto | riporta il manubrio dopo la correzione | - |
| 15:28:36 | dx | S8 | tenuta laterale dx (S8, 2.7 s): margine sx non misurato < co | 6.5 | si | 5.0 | 1.16 | FINE_RICHIESTA | 11.56 | +2.2 -> +3.3 -> +1.1 | sx (+6) | -0.2 | lato sbagliato | - | (d) regola S8: lato sbagliato |
| 15:28:38 | dx | S8 | margine sx 0.11 m < 0.26 | 7.1 | si | 8.0 | 12.08 | FINE_RICHIESTA | 7.31 | -9.6 -> +2.5 -> +32.9 | dx (-4) | 0.03 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:28:43 | dx | CC | curva, accanto sx -0.30 dx - m dal bordo bici: c'e' passaggi | 4.4 | si | 8.0 | 3.46 | FINE_RICHIESTA | 18.12 | +34.3 -> +37.8 -> +26.5 | dx (-6) | - | non misurabile (meno di 4,5 m percorsi) | riporta il manubrio dopo la correzione | - |
| 15:28:52 | dx | E1 | collisione con veicolo 3.2 m: dolce non basta (inf) + sterzo | 5.4 | no | 8.0 | -0.05 | FINE_RICHIESTA | 20.98 | +19.6 -> +19.7 -> +10.9 | dx (-6) | - | non misurabile (meno di 4,5 m percorsi) | - | motore fermo (FINE_RICHIESTA) |
| 15:28:53 | dx | E1 | collisione con veicolo 0.7 m: dolce non basta (inf) + sterzo | 2.5 | si | 8.0 | 0.24 | STOP_SERVIZIO | 7.91 | +10.2 -> +10.5 -> -3.8 | dritto (+2) | 3.14 | giusto | - | (e) passo d'uomo: sotto 1 m/s (la v1.2.8 non doveva sterzare) |
| 15:29:01 | dx | B3 | muri 1.5 m RESTA nel corridoio curvo e si avvicina (0.98 m/s | 5.0 | si | 8.0 | 2.73 | FINE_RICHIESTA | 30.33 | +26.6 -> +29.4 -> -13.5 | dx (-4) | 0.06 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) regola B3: correzione non necessaria |
| 15:29:04 | sx | CC | curva, accanto sx - dx 0.12 m dal bordo bici: c'e' passaggio | 6.6 | si | 7.7 | -1.78 | FINE_RICHIESTA | 28.69 | -14.6 -> -16.6 -> +11.3 | sx (+5) | -0.17 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:05 | sx | S8 | margine sx 0.13 m < 0.25 | sterzo dx tolto: correzione sx ap | 6.1 | si | 8.0 | 2.77 | STOP | 19.64 | -0.8 -> +1.3 -> +0.3 | dx (-4) | 0.41 | lato sbagliato | sterza lui dall'altra parte | (d) regola S8: lato sbagliato |
| 15:29:06 | sx | B3 | muri 4.0 m davanti in curva, niente passaggio: frena fino a  | 6.3 | si | 8.0 | -16.46 | STOP_SERVIZIO | 17.28 | +13.9 -> -2.8 -> -3.6 | dritto (+0) | -0.2 | giusto | - | - |
| 15:29:15 | dx | S8 | centro fra i muri (sx 0.17 dx 1.11): sposta 0.47 m | 5.4 | si | 6.7 | 6.56 | FINE_RICHIESTA | 2.9 | -5.7 -> +0.8 -> +3.2 | dritto (+1) | 0.19 | giusto | - | - |
| 15:29:16 | dx | S8 | tenuta laterale dx (S8, 0.9 s): margine sx non misurato < co | 6.7 | si | 5.8 | 1.97 | FINE_RICHIESTA | 10.23 | -1.9 -> +0.9 -> -5.0 | sx (+4) | -0.1 | non serviva (sei andato dritto lungo il corridoio) | riporta il manubrio dopo la correzione | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:29:18 | sx | S8 | tenuta laterale sx (S8, 0.5 s): margine dx non misurato < co | 7.4 | si | 7.0 | -7.53 | FINE_RICHIESTA | 4.14 | +1.2 -> -6.0 -> +12.4 | dritto (-2) | -0.28 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:20 | dx | S8 | tenuta laterale dx (S8, 0.9 s): margine sx non misurato < co | 8.5 | si | 6.8 | 4.94 | FINE_RICHIESTA | 20.42 | +7.4 -> +12.4 -> -2.5 | dritto (+1) | 0.25 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:22 | sx | S8 | tenuta laterale sx (S8, 0.7 s): margine dx non misurato < co | 10.4 | si | 6.3 | 0.72 | FINE_RICHIESTA | 20.76 | -8.0 -> -7.3 -> +3.4 | sx (+8) | -0.09 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:29:23 | sx | B4 | muri 8.3 m al centro, passaggio a sx: sposta 0.79 m | 11.2 | si | 8.0 | -1.88 | FINE_RICHIESTA | 15.67 | -5.1 -> -6.8 -> +0.3 | dritto (-2) | -0.14 | giusto | - | - |
| 15:29:25 | dx | S8 | tenuta laterale dx (S8, 1.1 s): margine sx non misurato < co | 10.8 | si | 8.0 | -1.97 | STOP | 18.41 | +9.8 -> +8.1 -> +9.2 | dritto (-2) | -0.08 | non serviva (sei andato dritto lungo il corridoio) | sterza lui dall'altra parte | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:29:27 | dx | B1 | muri 9.0 m sul bordo sx: sterzo 0.42 m | 12.0 | si | 3.99 | 5.87 | FINE_RICHIESTA | 4.26 | +2.2 -> +7.9 -> -0.2 | dx (-7) | 0.24 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:28 | dx | B1 | tenuta laterale dx (B1, 0.4 s): margine sx non misurato < co | 12.3 | si | 4.66 | -0.44 | FINE_RICHIESTA | 9.13 | +5.8 -> +6.0 -> +1.2 | dritto (-2) | 0.02 | non serviva (sei andato dritto lungo il corridoio) | - | (d) regola B1: correzione non necessaria |
| 15:29:32 | sx | B4 | muri 11.3 m al centro, passaggio a sx: sposta 0.51 m | 13.1 | si | 3.74 | -1.92 | FINE_RICHIESTA | 10.97 | +0.0 -> -2.0 -> -3.9 | sx (+9) | -0.08 | non serviva (sei andato dritto lungo il corridoio) | - | (d) regola B4: correzione non necessaria |
| 15:29:33 | sx | B4 | muri 6.3 m al centro, passaggio a sx: sposta 0.95 m | 12.2 | si | 8.0 | -5.27 | FINE_RICHIESTA | 18.8 | -1.8 -> -7.1 -> +5.4 | sx (+12) | -0.25 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:40 | sx | S8 | margine dx 0.28 m < 0.29 | 11.7 | si | 5.7 | -2.89 | FINE_RICHIESTA | 20.68 | -3.5 -> -6.0 -> +5.9 | dritto (+3) | -0.23 | giusto | riporta il manubrio dopo la correzione | - |
| 15:29:43 | dx | S8 | tenuta laterale dx (S8, 1.1 s): margine sx 0.42 m < comodo 0 | 10.6 | si | 3.4 | 0.65 | FINE_RICHIESTA | 18.56 | +4.5 -> +5.2 -> +3.1 | sx (+4) | 0.09 | non serviva (sei andato dritto lungo il corridoio) | - | (d) S8 soglia: tu tieni il muro piu' vicino |
| 15:29:45 | sx | B1 | tenuta laterale sx (B1, 0.7 s): margine dx non misurato < co | 10.8 | no | 7.5 | -0.03 | FINE_RICHIESTA | 30.72 | -8.3 -> -7.9 -> +14.7 | dx (-5) | -0.13 | giusto | - | motore fermo (FINE_RICHIESTA) |
| 15:29:46 | sx | B2 | muri 3.8 m sul bordo dx: sterzo 0.21 m + sterzo sx 0.50 m (C | 7.2 | si | 8.0 | -3.18 | FINE_RICHIESTA | 12.72 | +14.5 -> +11.3 -> +3.3 | dx (-7) | - | non misurabile (meno di 4,5 m percorsi) | - | - |

## Ritardo per frenata (lato Asmile)

| ora | regola | seq | foto->decisione ms | catena ms | letta dal limiter |
|---|---|---|---|---|---|
| 15:27:34 | B3 | 916 | 87.0 | 71.3 | si |
| 15:27:40 | B3 | 964 | 120.0 | 70.3 | si |
| 15:27:52 | E1 | 1055 | 125.0 | 104.2 | si |
| 15:28:16 | O2 | 1235 | 116.0 | 96.9 | si |
| 15:28:34 | O2 | 1374 | 141.0 | 81.6 | si |
| 15:28:38 | O2 | 1401 | 160.0 | 140.1 | si |
| 15:28:47 | V1 | 1461 | 106.0 | 65.2 | si |
| 15:28:51 | V1 | 1487 | 139.0 | 88.1 | si |
| 15:28:52 | E1 | 1494 | 72.0 | 75.9 | si |
| 15:28:55 | V1 | 1514 | 119.0 | 70.1 | si |
| 15:28:58 | E4 | 1533 | 125.0 | 81.9 | si |
| 15:29:00 | B3 | 1549 | 78.0 | 64.5 | si |
| 15:29:05 | B3 | 1583 | 84.0 | 72.5 | si |
| 15:29:06 | B3 | 1594 | 131.0 | 100.7 | si |
| 15:29:08 | O2 | 1608 | 152.0 | 121.4 | si |
| 15:29:26 | B3 | 1735 | 149.0 | 110.6 | si |
| 15:29:33 | B3 | 1780 | 96.0 | 93.4 | si |
| 15:29:34 | B3 | 1788 | 135.0 | 104.2 | si |
| 15:29:43 | SG | 1858 | 121.0 | 87.9 | si |
| 15:29:47 | O2 | 1884 | 80.0 | 86.5 | si |
