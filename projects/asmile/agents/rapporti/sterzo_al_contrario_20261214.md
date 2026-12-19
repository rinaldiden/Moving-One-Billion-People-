# Perché Asmile sterza dalla parte opposta (giro 14/12, v1.2.3, sterzo in ombra) — 14/12

## Risposta semplice per Daniele

**Nessun errore di segno.** Destra e sinistra sono giuste in tutta la catena: camera, regole, comando, servizio sterzo, encoder, motore VESC (controllato col giroscopio, coi fotogrammi e coi tach del VESC, anche quelli di oggi).
**Lo zero non è scivolato durante il giro.** Andando dritto l'encoder legge **7680, non 7451**: circa **+2,2° a destra**, fermo per tutto il giro (14:32-14:35, ±0,5°). Lo spostamento c'era già da fermo prima di partire (7651). Correggerlo non cambia il lato di nessuna delle 27 sterzate.
Delle 27 «al contrario», il maestro (giroscopio + ruota + encoder + fotogrammi) dice dove sei passato davvero rispetto al corridoio di Asmile. Le cause:
- **12 = una regola sbaglia** (d). La più grave è la **B3 (6 casi)**: col muro davanti in curva sterza sempre *verso dove stai già girando*, invece che verso dove c'è il passaggio. Esempi: 14:34:06 (muro davanti, tu giri a destra, Asmile chiede sx), 14:34:16 e 14:33:50 (tu giri a sinistra, Asmile chiede dx). Poi **S8 (4)**: nei vicoli tu passi a 0,1-0,4 m dal muro e vai dritto, mentre S8 ne vuole 0,42. Infine 1 O2 e 1 B1.
- **8 = manovre a passo d'uomo** (e): sotto 2 km/h, la bici a mano o una svolta stretta voluta. La «persona a 0,6 m» sei tu davanti alla bici. Esempi: 14:35:19, 14:33:33.
- **4 = corridoio curvo** (c): il corridoio prolunga la curva che stai facendo proprio mentre tu raddrizzi, e il muro finisce dalla parte sbagliata. Esempi: 14:33:35, 14:34:50.
- **3 = Asmile aveva ragione**: il manubrio è tornato un po' indietro, ma la bici è andata dalla parte chiesta da Asmile (14:33:12, la strada che piega a sinistra).
- **(a) segno: 0. (b) zero in corsa: 0.**

Le correzioni per la v1.2.5 sono 3, nel §5:
1. B3 sterza solo verso il passaggio libero.
2. Niente sterzo sotto 1 m/s.
3. S8 non giudica il margine sul corridoio curvo quando curvi forte.

La soglia di S8 nei vicoli la decidi tu.

---

## 1. Segno e convenzioni (a): nessun errore

| controllo | risultato |
|---|---|
| encoder sterzo contro giroscopio, tutto il giro in moto (v > 1,5 m/s, 5181 campioni) | correlazione **-0,97**: manubrio + (destra) ↔ gz negativo (destra). Vale `sale_verso: DX` dell'epoca 14/12 e `gz_segno -1` di corridoio.py |
| curvatura del corridoio delle regole (rigioco) contro manubrio e giroscopio | +0,99 col manubrio, -0,94 con gz: il corridoio curva dalla parte giusta |
| lato chiesto → target del servizio sterzo | `sterzo_scelta` 14:32:24: sx 4,21° → target 5589 da pos 6020 (−431 passi = −4,21° × 2,25 / 0,02197): sx = encoder che scende, giusto per `sale_verso DX` |
| camera sinistra contro asse bici (fotogrammi) | 14:33:12: muro sul bordo destro della foto → «bordo dx»; 14:34:32: muro a sinistra → «margine sx». Nessuno scambio |
| regole | S8: margine sx piccolo → sterzo dx (regole_asmile.py:979-982); B1/O2/B4 dal segno di xr: coerenti |
| **VESC: tach contro encoder, OGGI** (motore trascinato dal manubrio, servizio a riposo, `sterzo_asmile_loop_20261214_142604.csv`) | correlazione Δtach/Δencoder **-0,97** (745 passi): quando l'encoder sale (DX) il tach scende. Stessa relazione dell'11/12 (-0,87), quindi l'encoder rimontato oggi legge il motore nello stesso verso |
| **VESC: corrente contro verso, 11/12** (sterzo attivo, 83 corse con movimento > 30 passi) | `i_cmd` + (convenzione dello script = «fai salire l'encoder», inviata al VESC × `SEGNO_VESC -1`) → encoder su in 30 corse su 35; `i_cmd` − → encoder giù in 46 su 48. Al VESC arriva quindi: **corrente positiva → encoder scende → SX**, come dichiarato in `motore.corrente_positiva_porta_a: "SX"`. Le 7 eccezioni sono corse bloccate o contrastate dalla mano. Corse 11/12 per lato: dx→su ARRIVATO/SUPERATO/STOP_SERVIZIO 37, sx→giù 48 |

## 2. Zeri (b): spostati di +2,2° ma fermi durante il giro

- Il centro segnato (epoca «14/12 pomeriggio zero riscivolato») è 7451. **Andando dritto** (gz ≈ 0 col bias da fermo 1,96 °/s tolto, v > 1,5 m/s, manubrio stabile; 364 campioni) l'encoder legge in mediana **7680 = +229 passi = +2,2°** (p25-p75: +1,6 / +2,5°).
- Nel tempo: 14:32:51 7695 · 14:33:06 7602 · 14:33:21 7707 · 14:34:21 7653 · 14:34:36 7666 · 14:34:51 7656. **Nessuno scivolamento durante il giro.** Con lo stesso stimatore di controllo_sterzo (scarto fra encoder e angolo dal giroscopio, finestre da 10 s) lo scarto resta fra −0,2 e +3,2° (mediana +1,5°). Mai un salto ≥ 5°: è coerente col fatto che il controllo non ha dato allarmi.
- Da fermo prima di partire (14:26-14:32) l'encoder leggeva già **7651** (+200). Lo spostamento quindi c'era dall'avvio: o lo zero delle 14:10 non era a ruote dritte, o si è spostato fra le 14:10 e le 14:26.
- Finecorsa: in moto l'encoder è arrivato a **2400** (sotto lo SX segnato, 2786, di 386 passi = 3,8°) e a 12301 (dentro il DX, 12354). Anche questo fa pensare a un fine corsa elastico o a uno zero spostato di ~+2°.
- **Effetto sulle sterzate**: rigiocate le regole v1.2.3 con il centro a 7676, **nessuna delle 27 cambia lato**. 2 (14:34:16 e 14:34:50) spariscono: chiedevano dx e tu sei andato a sx. 14:34:49 passa da dx a sx: lì tu eri andato a dx.
- Da fare: lo zero da 7451 a ~7680 lo decidi e lo segni tu, col manubrio dritto (lo zero non lo scrivo io).

## 3. Come il maestro ha stabilito il lato giusto

Il «tu nei 1,5 s dopo» della pagina episodi misura **di quanto si muove il manubrio**, non dove va la bici. Alla fine di una curva tu raddrizzi: il manubrio va «al contrario» anche quando la bici va dalla parte chiesta da Asmile.

Verità del maestro, per ogni sterzata:
- **percorso vero** da ruota + giroscopio (bias da fermo tolto);
- **corridoio di Asmile** in quell'istante (rigioco delle regole v1.2.3 del pacchetto, stessi sensori e visione di bordo);
- confronto fra i due da 1,5 a 4,5 m: se sei passato > 0,10 m a destra del corridoio, la verità è «dx».

Poi i fotogrammi della pagina episodi per vedere dove stava davvero il muro.

Delle 27 «al contrario»:
- in **10** sei davvero passato dalla parte opposta;
- in **7** sei andato dritto lungo il corridoio (la correzione non serviva o tu tieni meno margine);
- in **2** sei andato proprio dalla parte chiesta da Asmile;
- in **8** sei andato a meno di 1,5 m (manovra a passo d'uomo).

Varianti rigiocate (`rig_{bordo,zero,giro}.json`, vedi §6):
- **zero corretto** (centro 7676): nessun lato cambia;
- **corridoio dal solo giroscopio**: 14:32:47 diventa dx e 14:32:52 diventa dx (la verità era dx), 14:33:33 non chiede più nulla. Gli altri casi di B3 restano sbagliati: lì il problema è la regola, non il corridoio.

Il rigioco riproduce il bordo nel **79%** delle decisioni (1761/2232). La differenza viene dallo stato di tenuta/isteresi, che dipende dall'ordine dei fotogrammi. Per i lati uso quelli **registrati a bordo**.

## 4. Le 46 sterzate

| # | ora | regola | chiesto | km/h | manubrio prima→dopo (° dal dritto vero) | tu (Δ manubrio 1,5 s) | verità maestro: dove sei passato rispetto al corridoio di Asmile (m a 1,5-4,5 m) | col corridoio da giroscopio | causa | motivo |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 14:32:24 | P3 | sx | 1.7 | -16→-6 | al contrario (+9.7°) | non misurabile (<1,5 m percorsi) | sx | (e) manovra a passo d'uomo / svolta voluta | collisione con persona 0.6 m: dolce non basta (inf) + sterzo sx 0.11 m (B1) |
| 2 | 14:32:27 | E1 | dx | 1.1 | -7→-15 | al contrario (-8.0°) | non misurabile (<1,5 m percorsi) | dx,sx | (e) manovra a passo d'uomo / svolta voluta | collisione con persona 0.6 m: dolce non basta (inf) + sterzo sx 0.12 m (S8) |
| 3 | 14:32:33 | B1 | sx | 1.0 | -4→+5 | al contrario (+8.6°) | dx (+0.21) | sx | (e) manovra a passo d'uomo / svolta voluta | persona 0.6 m sul bordo dx: sterzo 0.50 m |
| 4 | 14:32:42 | S8 | dx | 3.0 | +21→-10 | al contrario (-30.8°) | dritto (-0.08) | niente | (c) corridoio curvo estrapolato mentre raddrizzi | margine sx 0.14 m < 0.34 |
| 5 | 14:32:43 | B1 | dx | 4.2 | -1→-12 | al contrario (-11.6°) | non misurabile (<1,5 m percorsi) | dx | (d) B1 varco stretto a 1,3 m | varco 0.96 m < 1,10 a 1.3 m (tenuta 0.9 s, causa sparita) / prima: margine sx 0. |
| 6 | 14:32:47 | B3 | sx | 2.6 | -38→+1 | al contrario (+38.7°) | non misurabile (<1,5 m percorsi) | dx | (d) B3 sceglie il lato dal segno della curva | muri 1.8 m davanti in curva dentro lo spazio di frenata (1.8 <= 2.1 m): frena |
| 7 | 14:32:49 | B3 | sx | 3.9 | -30→-33 | stesso verso (-2.2°) | dx (+1.76) | sx | - | muri 1.8 m davanti in curva dentro lo spazio di frenata (1.8 <= 2.8 m): frena |
| 8 | 14:32:52 | B3 | sx | 2.9 | -33→+9 | al contrario (+41.2°) | dx (+3.20) | dx | (d) B3 sceglie il lato dal segno della curva | muri 1.7 m davanti in curva dentro lo spazio di frenata (1.7 <= 2.3 m): frena |
| 9 | 14:33:01 | S8 | dx | 8.6 | +1→-6 | al contrario (-6.4°) | dritto (-0.07) | dx | (d) S8 soglia: Daniele tiene il muro piu' vicino | margine sx 0.23 m < 0.42 |
| 10 | 14:33:03 | B1 | dx | 8.0 | -7→+4 | stesso verso (+10.4°) | dritto (+0.07) | niente | - | muri 2.6 m sul bordo sx: sterzo 0.40 m |
| 11 | 14:33:04 | S8 | dx | 8.2 | +1→-4 | al contrario (-5.5°) | dritto (+0.06) | dx | (d) S8 soglia: Daniele tiene il muro piu' vicino | muri 2.0 m sul bordo sx: sterzo 0.40 m |
| 12 | 14:33:08 | S8 | dx | 8.3 | +2→+5 | stesso verso (+3.3°) | dritto (-0.00) | niente | - | margine sx 0.10 m < 0.42 |
| 13 | 14:33:09 | S8 | sx | 9.2 | +3→-1 | stesso verso (-4.9°) | sx (-0.45) | sx | - | margine dx 0.13 m < 0.42 |
| 14 | 14:33:12 | B4 | sx | 10.3 | -1→+1 | al contrario (+2.1°) | dritto (-0.09) | niente | Asmile aveva il lato giusto (misura del manubrio ingannevole) | muri 6.5 m al centro, passaggio a sx: sposta 0.87 m |
| 15 | 14:33:13 | S8 | sx | 8.9 | -1→-19 | stesso verso (-17.2°) | sx (-0.16) | sx | - | margine dx 0.39 m < 0.42 |
| 16 | 14:33:15 | B3 | sx | 9.9 | -19→-17 | manubrio quasi fermo (+1.9°) | sx (-0.39) | sx | - | muri 5.3 m davanti in curva dentro lo spazio di frenata (5.3 <= 7.7 m): frena |
| 17 | 14:33:16 | B3 | sx | 9.5 | -19→-15 | al contrario (+3.8°) | sx (-0.28) | sx | Asmile aveva il lato giusto (misura del manubrio ingannevole) | muri 3.5 m davanti in curva dentro lo spazio di frenata (3.5 <= 7.7 m): frena |
| 18 | 14:33:23 | O2 | sx | 8.1 | +9→+2 | stesso verso (-6.7°) | sx (-0.16) | dx,sx | - | paletto 8.1 m sul bordo dx: sterzo 0.50 m |
| 19 | 14:33:28 | O2 | sx | 2.0 | +2→+2 | manubrio quasi fermo (-0.1°) | non misurabile (<1,5 m percorsi) | sx | - | fioriera 1.8 m dentro la sagoma sul bordo dx: frena |
| 20 | 14:33:33 | B2 | dx | 1.3 | +32→-32 | al contrario (-64.1°) | sx (-2.94) | niente | (e) manovra a passo d'uomo / svolta voluta | fioriera 1.9 m sul bordo sx: sterzo 0.40 m |
| 21 | 14:33:35 | S8 | sx | 3.0 | -39→+1 | al contrario (+39.6°) | dx (+0.56) | niente | (c) corridoio curvo estrapolato mentre raddrizzi | margine dx 0.14 m < 0.34 |
| 22 | 14:33:44 | O2 | sx | 9.3 | -9→+4 | al contrario (+13.0°) | dritto (-0.02) | niente | (d) O2 fioriera lontana | fioriera 5.8 m dentro la sagoma sul bordo dx: frena (tenuta 0.6 s, causa sparita |
| 23 | 14:33:46 | S8 | sx | 8.5 | +2→+13 | al contrario (+11.2°) | sx (-0.41) | sx | Asmile aveva il lato giusto (misura del manubrio ingannevole) | margine dx 0.18 m < 0.41 |
| 24 | 14:33:50 | B3 | dx | 5.9 | +17→+6 | al contrario (-11.2°) | sx (-1.27) | dx | (d) B3 sceglie il lato dal segno della curva | muri 2.1 m davanti in curva dentro lo spazio di frenata (2.1 <= 4.2 m): frena |
| 25 | 14:33:55 | S8 | dx | 0.5 | -6→-35 | al contrario (-28.2°) | sx (-1.19) | dx | (e) manovra a passo d'uomo / svolta voluta | margine sx 0.11 m < 0.31 |
| 26 | 14:34:06 | B3 | sx | 9.0 | -11→+31 | al contrario (+42.0°) | dx (+0.91) | sx | (d) B3 sceglie il lato dal segno della curva | muri 6.5 m davanti in curva dentro lo spazio di frenata (6.5 <= 6.8 m): frena |
| 27 | 14:34:16 | B3 | dx | 8.8 | +8→-24 | al contrario (-32.1°) | sx (-0.44) | dx | (d) B3 sceglie il lato dal segno della curva | muri 5.2 m davanti in curva dentro lo spazio di frenata (5.2 <= 6.7 m): frena |
| 28 | 14:34:32 | S8 | dx | 11.7 | +0→-3 | al contrario (-3.1°) | dritto (-0.05) | dx | (d) S8 soglia: Daniele tiene il muro piu' vicino | margine sx 0.41 m < 0.46 |
| 29 | 14:34:38 | S8 | dx | 9.3 | -2→+20 | stesso verso (+22.5°) | dx (+0.13) | dx | - | margine sx 0.14 m < 0.43 |
| 30 | 14:34:41 | B3 | dx | 10.4 | +8→+3 | al contrario (-4.6°) | sx (-0.32) | dx | (d) B3 sceglie il lato dal segno della curva | muri 3.3 m sul bordo sx: sterzo 0.22 m |
| 31 | 14:34:45 | S8 | dx | 4.2 | +3→+2 | manubrio quasi fermo (-0.7°) | dritto (-0.04) | dx | - | margine sx 0.33 m < 0.36 |
| 32 | 14:34:47 | S8 | dx | 3.0 | -2→-12 | al contrario (-9.6°) | dritto (-0.03) | dx | (d) S8 soglia: Daniele tiene il muro piu' vicino | margine sx 0.18 m < 0.33 |
| 33 | 14:34:49 | B3 | dx | 7.9 | -9→+8 | stesso verso (+16.3°) | dx (+0.96) | dx | - | muri 2.7 m davanti in curva dentro lo spazio di frenata (2.7 <= 5.7 m): frena /  |
| 34 | 14:34:50 | S8 | dx | 6.5 | +12→-8 | al contrario (-20.6°) | sx (-0.17) | niente | (c) corridoio curvo estrapolato mentre raddrizzi | muri 1.7 m sul bordo sx: sterzo 0.14 m |
| 35 | 14:34:52 | S8 | dx | 8.7 | -8→+4 | stesso verso (+12.4°) | dx (+0.20) | dx | - | margine sx 0.21 m < 0.42 |
| 36 | 14:34:53 | B1 | dx | 9.8 | -4→+1 | stesso verso (+5.1°) | dritto (+0.06) | niente | - | muri 9.9 m sul bordo sx: sterzo 0.28 m / sterzo ridotto a 0.10 m (muro dx) |
| 37 | 14:34:56 | S8 | dx | 9.9 | -4→+1 | stesso verso (+4.5°) | dx (+0.32) | dx | - | margine sx 0.27 m < 0.44 |
| 38 | 14:34:59 | B1 | dx | 9.7 | -4→-1 | stesso verso (+3.3°) | dx (+0.28) | dx | - | bici 7.1 m sul bordo sx: sterzo 0.44 m |
| 39 | 14:35:00 | S8 | sx | 8.3 | -3→-7 | stesso verso (-4.4°) | sx (-0.39) | niente | - | margine dx 0.31 m < 0.42 |
| 40 | 14:35:02 | B1 | dx | 7.0 | -7→+28 | stesso verso (+35.0°) | dx (+0.11) | dx | - | bici 3.1 m a lato a 0.02 m dal corridoio + sterzo dx 0.28 m (S8) |
| 41 | 14:35:08 | S8 | dx | 3.2 | +21→-1 | al contrario (-23.7°) | non misurabile (<1,5 m percorsi) | dx | (c) corridoio curvo estrapolato mentre raddrizzi | margine sx 0.12 m < 0.34 |
| 42 | 14:35:16 | S8 | sx | 0.9 | +1→+4 | al contrario (+2.4°) | non misurabile (<1,5 m percorsi) | dx | (e) manovra a passo d'uomo / svolta voluta | margine dx 0.28 m < 0.30 |
| 43 | 14:35:19 | P3 | dx | 0.1 | +18→-18 | al contrario (-36.0°) | non misurabile (<1,5 m percorsi) | dx | (e) manovra a passo d'uomo / svolta voluta | persona 0.6 m davanti troppo vicino + sterzo dx 0.04 m (S8) |
| 44 | 14:35:22 | E1 | dx | 2.0 | +16→-9 | al contrario (-24.6°) | non misurabile (<1,5 m percorsi) | niente | (e) manovra a passo d'uomo / svolta voluta | collisione con persona 0.6 m: dolce non basta (inf) + sterzo dx 0.12 m (S8) |
| 45 | 14:35:25 | SG | dx | 1.3 | -16→+3 | stesso verso (+21.0°) | non misurabile (<1,5 m percorsi) | dx | - | persona 0.6 m davanti a 0.6 m, chiudo a 0.4 m/s: tengo 2.9 m (decel 1.60) + ster |
| 46 | 14:35:29 | P3 | dx | 0.7 | -0→-0 | manubrio quasi fermo (-0.1°) | non misurabile (<1,5 m percorsi) | dx | - | collisione con persona 0.6 m: dolce non basta (inf) + sterzo dx 0.44 m (B1) |

Riassunto delle 27 «al contrario» per causa:
| causa | n | sterzate |
|---|---|---|
| (a) segno/convenzione | 0 | — |
| (b) zero scivolato nel giro | 0 | (zero spostato di +2,2° dall'avvio, ma fermo e senza effetto sui lati) |
| (c) corridoio curvo estrapolato mentre raddrizzi | 4 | 4 (14:32:42), 21 (14:33:35), 34 (14:34:50), 41 (14:35:08) |
| (d) regola sceglie il lato sbagliato | 12 | **B3 lato = segno della curva**: 6, 8, 24, 26, 27, 30 · **S8 soglia** (vai dritto a 0,1-0,4 m dal muro): 9, 11, 28, 32 · O2 fioriera a 5,8 m: 22 · B1 varco 0,96 m a 1,3 m a 4 km/h: 5 |
| (e) manovra / svolta voluta, bici a mano o < 2 km/h | 8 | 1, 2, 3, 43, 44 (la «persona 0,6 m» sei tu davanti alla bici: fotogramma 14:35:19), 20 (14:33:33, giri a sx attorno alla fioriera a 1,3 km/h), 25 (14:33:55, 0,5 km/h, svolta a sx di 76°), 42 |
| Asmile aveva il lato giusto | 3 | 14 (14:33:12 B4 sx: la via piega a sinistra, tu poi giri a sx di 26°), 17 (curva lunga a sx), 23 (sei passato a sx del corridoio) |

Fotogrammi guardati: `asmile-loggers/_clip_casi_001/session_20261214_142603/ep_e{25480,25707,25851,25962,26300,26505,26605,26765,27229}_*.jpg`.
- **14:34:06 (26)**: muro bianco davanti per tutta la larghezza, via a destra fuori campo. Manubrio −8° → B3 chiede sx, tu giri a destra di 93° in 3 s.
- **14:34:16 (27)**: muro davanti che si allontana a destra, la via è a sinistra. Manubrio +10° → B3 chiede dx, tu giri a sx di 53°.
- **14:33:01 (9)**: vicolo col muro di pietra a sinistra e l'arco davanti. Tu tieni il muro a ~0,2 m e punti all'arco, S8 vuole 0,42 m.

## 5. Correzioni proposte per la v1.2.5 (`~/asmile_rilasci/_albero_v1_2_5/training/virtuale/regole_asmile.py`)

Non sono errori di segno. Sono errori di **regola** (comparto 7) e di **corridoio** (comparto 6). Le regole qui sotto vanno rigiocate (muro + giro) prima del vai.

1. **B3 sterza verso il passaggio, non verso la curva** (6 casi su 27). Riga 517: `lato = 1 if k > 0 else -1` decide il lato dello sterzo dalla curvatura attuale.
   - Proposta: il lato dello sterzo è il segno di `sp = scanso(o, contati, st, strada=False)` (riga 523, già calcolato). **Se `sp is None`: nessuno sterzo** (solo rallenta/frena, come già fa il ramo «niente passaggio» alle righe 535-538).
   - Si cambiano le tuple `("dx" if lato > 0 else "sx", sm)` alle righe 534, 541, 543 in `("dx" if sp > 0 else "sx", min(abs(sp), P["STERZO_MAX"])) if sp is not None else None`.
   - Effetto atteso sui 6 casi B3: sterzo tolto o girato dalla parte del varco. Va verificato col rigioco su 14:33:50, 14:34:06, 14:34:16 e sulle correzioni 5, 6, 14 del 05/12 (B3 approvata il 06/12).
2. **Niente sterzo a passo d'uomo** (8 casi). Sotto 1,0 m/s (3,6 km/h) le richieste di sterzo vengono da manovre, dalla bici a mano o da te davanti alla bici.
   - Proposta: nuovo `V_STERZO_MIN=1.0` in P (vicino a `STERZO_MAX`, riga 64). Alla fine di `decidi()`, accanto al blocco R1 (righe 984-995): `if v < P["V_STERZO_MIN"]: best["sterzo_lato"], best["sterzo_m"] = None, 0.0` con il motivo «sterzo tolto: passo d'uomo». Il freno resta come ora.
3. **S8 e B1 non sul corridoio curvo quando curvi forte** (4 casi). Con |k| > 0,15 1/m (raggio < 6,7 m) il margine a 1,5-4 m è misurato su un corridoio che prolunga la curva. Quando raddrizzi, il muro esterno risulta «vicino» dalla parte sbagliata.
   - Proposta: S8 solo con `abs(st.get("k", 0)) <= 0.15`, nel ciclo alla riga 979.
   - Sulle 15 sterzate «stesso verso» giuste nessuna aveva |k| > 0,15, quindi nessuna perdita su questo giro.
   - In alternativa (comparto 6): misurare i margini sul corridoio dal giroscopio (`parametri_corridoio("giroscopio")`, asmile_v1_ombra.py:41), che ha corretto 2 dei casi a bassa velocità.
4. **Soglia S8 nei vicoli: la decidi tu** (4 casi). Con 0,30 + 0,05·v (riga 108: 0,42 m a 8 km/h) S8 chiede dx dove tu vai dritto a 0,1-0,4 m dal muro (14:33:01, 14:33:04, 14:34:32, 14:34:47). Non è un errore di lato: S8 vuole più margine di quello che tieni tu. Domanda: nei vicoli col muro da un lato solo, quanto margine vuoi?
5. **Zero sterzo** (comparto 6, non regole): andando dritto l'encoder legge 7680, non 7451. Da risegnare con te, manubrio dritto (`config/epoche_sterzo_001.json`, epoca «14/12 pomeriggio zero riscivolato»). Non cambia i lati, ma toglie al corridoio una curva finta a destra di ~0,02 1/m.

## 6. Come rifarlo (solo Mac, niente SAM 3, niente Pi)

Script nello scratchpad della sessione: `rigioca_varianti.py` (rigioco regole v1.2.3 bordo/zero/giro, dump di k, corridoio XC, margini, oggetti), `episodi_sens.py` (manubrio dal dritto vero e imbardata per le 46), `verita.py` (percorso vero contro corridoio). Usano `training/virtuale/rigioca_giro_1412.py` (NPZ di bordo già fatto) e `asmile-loggers/_maestro_giro_1412/sensori.npz`. I lavori pesanti sono stati fatti uno alla volta, ~5 min l'uno.
