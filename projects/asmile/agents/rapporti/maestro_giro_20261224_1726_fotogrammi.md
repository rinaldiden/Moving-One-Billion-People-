# Giro 24/12 17:26 — i 5 dubbi FOTOGRAMMA PER FOTOGRAMMA (maestro, dopo le risposte di Daniele)

Sessione `session_20261224_172619`, Asmile v1.2.18. Secondi = secondi del video (0 = 17:26:23,6). Ogni riga e' un fotogramma DECISO da
Asmile (la v1 decide a ~5 Hz: un fotogramma ogni >= 0,19 s). Finestra -4 / +2,5 s dal momento del dubbio.
Generato da `training/virtuale/frenate_giro_2412.py fotogrammi 10000 10001 10002 10003 10004` (dati in `asmile-loggers/_maestro_giro_2412/fotogrammi.json`).
Codice citato = quello che gira su #001: `training/virtuale/regole_asmile.py`, `guida_v1212.py`, `asmile_nuovo.py` della cartella
`pi/autonomous/proposte/asmile_v1_2_16/` (sha256 uguali a quelli scritti in `fleet/001/codice_sul_pi.sha256`; la 1.2.17 e la 1.2.18 non toccano le regole).
Lo sterzo (`pi/steering/sterzo_asmile.py`) sul Pi e' una versione che nel repo non c'e' (1.2.17, canale che si riapre): i suoi limiti
qui sotto vengono dal registro del Pi (`parametri` scritti a ogni corsa), non dal file.

**Come leggere le colonne**
- *oggetti tenuti*: classe, distanza (m), [xr0, xr1] = da dove a dove sta di lato rispetto al centro del corridoio (+ = destra). Il corridoio e' largo 1,30 m: dentro = fra -0,65 e +0,65.
- *scartati*: classe, distanza, filtro. F1 = alto <= 0,30 m dalla strada; F2 = "vetro" piu' piccolo di 1 m x 1 m; F4 = vicino (< 4 m) e impossibile (strada vista sotto);
  F7 = "animale" attaccato a un muro; F8/F5 = persona finta vicina; F10 = meno di 2 misure coerenti in 0,3 s (al massimo allerta).
- *corridoio*: la curvatura che usa Asmile NON e' scritta nel registro. Scrivo k dal manubrio (tan(angolo)/1,10 m, stima) e k vera (giroscopio / ruota);
  quando il motivo di Asmile la riporta ("k +0,14") la scrivo. k > 0 = curva a destra. R = raggio.
- *al limiter*: la richiesta di freno scritta da Asmile in quel fotogramma (livello, velocita' obiettivo, decelerazione voluta); "(stessa del fotogramma prima)" = nessuna riga nuova.
- *servo eseguito*: angolo massimo del servo del freno nei 0,3 s dopo la decisione (hub), e chi comandava nel limiter. Le pastiglie mordono da ~35°; 20° = precarica.
- *VESC*: corrente del motore (il hub la scrive SENZA segno) e giri elettrici (erpm: negativi = verso destra, positivi = verso sinistra).
- *Daniele*: "frena" = decelerazione della ruota che il servo non spiega (servo < 33°); "tiene il manubrio contro" = motore >= 15 A e manubrio che non va dove Asmile chiede.


## Dubbio 2 — Fondo della via contro il muro a 13 km/h, l'impuntata (411-417 s, 17:33:14-21) — episodio 10001

**Daniele:** «come vedi mi ha tenuto troppo a lungo la sterzata. infatti il corridoio puntava il muro ed ero troppo vicino e ho dovuto
impuntare! quindi doppio errore: troppo sterzo e ha mancato di frenare contro il muro a cui ci stavamo avvicinando troppo! oppure sterzare
verso sx per evitare il muro mentre finiva l'altra curva.»

**Cosa e' successo, in ordine**
1. 411,3 s, 12,9 km/h: Asmile vede il fondo della via (muri a 7,1-8,6 m e una porta a 9,4 m al centro [-0,61,+0,50]). Regola **B3**
   «davanti in curva: rallenta dolce» (decel 0,5): al limiter va «frenata, obiettivo 7,8 km/h, 0,5 m/s²» = servo 14-26°, cioe' precarica, non morde.
   Lo spazio di frenata a 13 km/h e' 11 m: il muro e' gia' dentro.
2. 411,9-413,3 s: la bici sta girando a DESTRA (manubrio +5/+9°, giroscopio fino a +17°/s). Il muro di sinistra si avvicina (margine dal bordo
   bici -0,22 m previsto a 7,6 m, poi 0,14 m) e **S8** chiede DESTRA 2,4°; la correzione resta aperta 1,0 s (412,3 -> 413,3) perche' **D074**
   la tiene finche' il muso non e' girato di 6° (calcolato dai gradi chiesti, non misurato). Freno: precarica 20°, poi 0.
3. 413,3-414,3 s: «allerta» / «libero» e una nuova **S8 DESTRA 9°** a 414,0 s (margine sx -0,03 m). Qui tu tieni il manubrio: 18 A di motore
   per 0,3-0,6 s col manubrio fermo (414,6-414,9 s). Arrivano solo 2,4° dei 9 chiesti.
4. 414,6 s **«libero»**, 414,9 s B3 «muri 7,2 m davanti in curva, niente passaggio: rallenta (frena se resta nel corridoio curvo e si avvicina, D020)»,
   415,3 e 415,6 s di nuovo **«libero»**. Il muro di fondo intanto e' a 4-6 m. Il limiter mette 25° (precarica).
5. 415,6 s freni tu (1,9 m/s², poi 3,46 m/s² a 415,9 s col servo a 0) e giri a SINISTRA (giroscopio -30°/s). Il limiter vede l'impuntata
   dall'IMU e molla (anti_impuntata, tetto 14°). Solo ORA S8 chiede SINISTRA 17,2° («centro fra i muri»). Fermi a 417,1 s.

**Perche' ha tenuto la sterzata a destra.** S8 guarda il margine dal muro VICINO di sinistra (0,14 / -0,03 m: sotto il minimo di intervento
0,30 + 0,03 x v = 0,41 m, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:375-380`) e sposta verso il centro, cioe' a destra (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1500-1527`, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/guida_v1212.py:438-451`). Non sa che la via finisce
a destra contro il muro: S8 non guarda cosa c'e' DAVANTI dal lato verso cui sposta. D074 (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/guida_v1212.py:118-125`) la tiene finche' il muso e' girato di
6°, e dopo il rilascio blocca lo stesso lato 1,5 s: la seconda S8 a destra (414,0 s) e' arrivata perche' il margine era sotto 0,10 m (MB_DURO).

**Perche' non ha frenato.** Tre cose insieme:
- B3 in curva (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:737-797`) con un passaggio possibile o col muro oltre 3,2 m da **solo «rallenta» (0,5 m/s²)**: «frena fino a fermi» subito solo
  entro **B3_SUBITO_D = 3,2 m** (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:290`, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:783-789`). A 13 km/h da 3,2 m servirebbero 2,9 m/s²: troppo tardi per frenare dolce.
- La frenata «se resta nel corridoio curvo e si avvicina» (D020, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1745-1764` e `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1686-1704`) vuole **3 fotogrammi di fila** in 1,2 s col muro
  nel corridoio curvo e una curvatura **>= 0,12 1/m** (K_CURVA, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:110`, raggio <= 8 m). Qui la storia si rompe: il muro c'e' a 414,9 s e
  sparisce a 415,3 s («libero», il muro a [+0,85,+1,56] e' fuori dal corridoio a destra), e la curvatura e' fra 0,05 e 0,12 (R 8-16 m).
  Risultato: la frenata D020 non scatta mai.
- Il portone in fondo e' «porta», che nelle classi del Pi e' un **vetro** (`training/segmentation/modello_pi/classi_pi.json:361-369`, macro "vetro"):
  i pezzi sotto 1 m x 1 m li butta il filtro **F2** (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:584-585`). Da 412,3 a 414,6 s la porta (9 -> 2 m) e' scartata da F2 in quasi ogni fotogramma.

**Cosa doveva fare (maestro).** Da 411,3 s (muro di fondo dentro lo spazio di frenata, 13 km/h, la via che gira all'ultimo): frenare dolce subito
(circa 1 m/s² da 411,3 s bastava per arrivare a passo d'uomo prima della curva, contando 0,5 s di risposta del freno) e non correggere a destra. La tua seconda idea (sterzare a sinistra per
seguire la fine della curva) e' giusta solo se la via a sinistra e' vista libera: a 415 s lo era (poi l'hai fatta tu). Prima viene il freno.

**Fotogramma per fotogramma**

| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) | sterzo chiesto | VESC | manubrio | giroscopio | Daniele |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 410.9 | 17:33:14.6 | 12.8 | - | muri 8.19 F10; porta 12.05 F2; muri 12.2 F10 | k_manubrio +0.096 (R 10 m dx); k_vera +0.047 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -129 erpm | +6.0° | +9.6°/s | - |
| 411.3 | 17:33:14.9 | 12.9 | muri 7.1 [-1.95,-0.81]; muri 8.05 [-1.23,-1.08]; muri 8.59 [-0.95,-0.93]; porta 9.36 [-0.61,+0.50] | - | k_manubrio +0.096 (R 10 m dx); k_vera +0.059 | rallenta B3 | porta 9.4 m davanti in curva: rallenta dolce e sterza piano dx (passaggio) / sterzo dx tolto: sx 0.7 s fa (isteresi) | frenata v_ob 7.8 km/h a 0.5 | 14° (precarica, frenata) | niente (B3) | +0.0 A, -12 erpm | +6.0° | +12.2°/s | - |
| 411.6 | 17:33:15.3 | 13.3 | muri 5.76 [-1.96,-0.80]; muri 7.8 [-0.60,-0.03]; muri 9.63 [+0.70,+0.93] | buca 3.1 F1; buca 3.37 F1; muri 4.66 F10 | k_manubrio +0.111 (R 9 m dx); k_vera +0.013 | rallenta B3 | muri 7.8 m davanti in curva: rallenta dolce e sterza piano dx (passaggio) / sterzo dx tolto: sx 1.0 s fa (isteresi) | (stessa del fotogramma prima) | 26° (asmile, frenata) | niente (-) | +0.0 A, -159 erpm | +7.0° | +2.7°/s | - |
| 411.9 | 17:33:15.5 | 13.5 | muri 4.88 [-2.37,-0.82]; muri 7.56 [-0.61,-0.33] | buca 2.98 F1; buca 3.27 F1; muri 4.73 F10 | k_manubrio +0.080 (R 12 m dx); k_vera +0.034 | sterzo_correzione S8 | margine previsto sx -0.22 m < 0.41 a 7.6 m (D058 prima): 2.4 gradi | - | 28° (precarica, -) | dx 2.4° S8 | +0.0 A, +12 erpm | +5.1° | +7.3°/s | - |
| 412.3 | 17:33:15.9 | 13.8 | muri 4.97 [-2.53,-2.53] | muri 4.05 F10; edifici 8.51 F10; porta 9.05 F2 | k_manubrio +0.095 (R 11 m dx); k_vera +0.007 | sterzo_correzione S8 | correzione dx in corso (0.4 s, muso 2 gradi, 0.00/0.50 m) (D074): 2.4 gradi | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 2.4° S8 in atto | -1.0 A, +2 erpm | +6.0° | +1.6°/s | - |
| 412.7 | 17:33:16.4 | 13.6 | - | muri 3.07 F4; porta 5.27 F2 | k_manubrio +0.125 (R 8 m dx); k_vera +0.028 | sterzo_correzione S8 | correzione dx in corso (0.9 s, muso 4 gradi, 0.06/0.50 m) (D074): 2.4 gradi | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 2.4° S8 in atto | -0.1 A, -35 erpm | +7.8° | +6.1°/s | - |
| 413.0 | 17:33:16.7 | 13.4 | - | muri 2.62 F4; muri 4.14 F10; porta 4.16 F2 | k_manubrio +0.134 (R 7 m dx); k_vera +0.080 | sterzo_correzione S8 | correzione dx in corso (1.1 s, muso 5 gradi, 0.12/0.50 m) (D074): 2.4 gradi | - | 13° (nessuno, -) | dx 2.4° S8; corsa dx 2.4° S8 in atto | -0.0 A, -7 erpm | +8.4° | +17.1°/s | - |
| 413.3 | 17:33:17.0 | 13.3 | muri 2.71 [-1.44,-0.69] | porta 2.6 F2; porta 3.01 F2; muri 4.28 F10 | k_manubrio +0.148 (R 7 m dx); k_vera +0.080 | allerta S8 | margine sx 0.14 m < 0.41 / sterzo tolto: rifatta da v1.2.12 (D058/D060): correzione dx finita: muso girato 6 gradi (D074) | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (S8); corsa dx 2.4° S8 in atto | -1.0 A, -10 erpm | +9.3° | +17.0°/s | - |
| 413.7 | 17:33:17.3 | 13.2 | edifici 3.36 [-1.48,-0.68]; muri 4.86 [-0.64,-0.64] | porta 1.96 F2; porta 2.01 F2; muri 4.31 F10 | k_manubrio +0.124 (R 8 m dx); k_vera +0.059 | allerta B1 | muri 4.9 m sul bordo sx: sterzo 0.11 m / sterzo tolto: rifatta da v1.2.12 (D058/D060) | - | 0° (nessuno, -) | niente (B1); corsa dx 2.4° S8 in atto | -0.2 A, +8 erpm | +7.8° | +12.5°/s | - |
| 414.0 | 17:33:17.7 | 13.1 | muri 2.46 [-0.56,-0.52]; muri 3.06 [-0.64,-0.61] | muri 3.0 F10; edifici 3.9 F1; muri 5.71 F1 | k_manubrio +0.064 (R 16 m dx); k_vera +0.019 | sterzo_correzione S8 | margine sx -0.03 m < 0.41: 9.0 gradi | - | 15° (precarica, -) | dx 9.0° S8 | +0.0 A, +148 erpm | +4.0° | +4.1°/s | - |
| 414.3 | 17:33:17.9 | 13.3 | - | porta 6.18 F2; muri 6.2 F10; porta 7.8 F1 | k_manubrio +0.077 (R 13 m dx); k_vera +0.022 | sterzo_correzione S8 | correzione dx in corso (0.3 s, muso 4 gradi, 0.00/0.49 m) (D074): 9.0 gradi | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 9.0° S8 in atto | +3.6 A, +11 erpm | +4.8° | +4.6°/s | - |
| 414.6 | 17:33:18.3 | 12.5 | muri 3.95 [-2.58,-1.79]; muri 5.15 [+1.43,+1.63] | porta 4.88 F2; porta 7.98 F2; muri 11.58 F10 | k_manubrio +0.092 (R 11 m dx); k_vera +0.050 | niente - | libero | - | 20° (precarica, -) | niente (-); corsa dx 9.0° S8 in atto | +17.9 A, -56 erpm | +5.8° | +10.0°/s | tiene il manubrio contro (+18 A, -2°/s) |
| 414.9 | 17:33:18.6 | 13.0 | muri 3.91 [+0.74,+1.46]; muri 7.18 [-0.57,+0.46] | muri 7.35 F10; muri 8.75 F1 | k_manubrio +0.128 (R 8 m dx); k_vera +0.078 | rallenta B3 | muri 7.2 m 7.2 m davanti in curva, niente passaggio: rallenta (frena se resta nel corridoio curvo e si avvicina, D020) / sterzo tolto: muro dx a 0.19  | frenata v_ob 8.1 km/h a 0.5 | 25° (precarica, frenata) | niente (B3); corsa dx 9.0° S8 in atto | +17.8 A, -93 erpm | +8.0° | +16.2°/s | tiene il manubrio contro (+18 A, +0°/s) |
| 415.3 | 17:33:18.9 | 13.0 | muri 5.97 [+0.85,+1.56] | muri 3.23 F10; muri 3.89 F10; muri 7.85 F10 | k_manubrio +0.097 (R 10 m dx); k_vera +0.037 | niente - | libero | - | 25° (precarica, -) | niente (-) | +21.7 A, -22 erpm | +6.1° | +7.6°/s | - |
| 415.6 | 17:33:19.3 | 11.5 | - | muri 3.05 F1; muri 3.14 F10; muri 3.36 F4 | k_manubrio -0.056 (R 18 m sx); k_vera -0.060 | niente - | libero | (stessa del fotogramma prima) | 0° (precarica, -) | niente (-) | +0.0 A, +222 erpm | -3.5° | -11.0°/s | frena 1.91 m/s² |
| 415.9 | 17:33:19.6 | 7.9 | muri 2.48 [+0.50,+0.55] | muri 2.53 F10; muri 2.85 F10; muri 3.14 F1 | k_manubrio -0.073 (R 14 m sx); k_vera -0.239 | sterzo_correzione S8 | centro fra i muri (sx 1.24 dx -0.05): sposta 0.48 m (D060, max meta' del libero a sx): 17.2 gradi | - | 0° (nessuno, -) | sx 17.2° S8 | +0.0 A, +34 erpm | -4.6° | -30.1°/s | frena 3.46 m/s² |
| 416.3 | 17:33:20.0 | 5.1 | muri 6.51 [-1.82,-0.67] | persona 2.6 F10; persona 3.04 F8; persona 3.94 F8 | k_manubrio -0.077 (R 13 m sx); k_vera -0.200 | sterzo_correzione S8 | correzione sx in corso (0.4 s, muso 5 gradi, 0.00/0.48 m) (D074): 17.2 gradi | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-); corsa sx 17.2° S8 in atto | +6.4 A, +151 erpm | -4.9° | -16.3°/s | frena 1.11 m/s² |
| 416.7 | 17:33:20.3 | 4.0 | persona 2.49 [+0.73,+1.55] | persona 9.55 F10 | k_manubrio -0.111 (R 9 m sx); k_vera -0.033 | allerta S8 | margine dx 0.18 m < 0.34 / sterzo tolto: rifatta da v1.2.12 (D058/D060): via stretta (sx 0.12 dx -0.05): centro, niente sterzo (D060) | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (S8); corsa sx 17.2° S8 in atto | +14.9 A, +159 erpm | -6.9° | -2.1°/s | frena 2.46 m/s² |
| 416.9 | 17:33:20.6 | 1.2 | persona 6.33 [+1.51,+1.89] | persona 3.72 F8; persona 3.93 F8; persona 4.51 F8 | k_manubrio -0.119 (R 8 m sx) | allerta A2 | persona 6.3 m a lato | - | 0° (nessuno, -) | niente (A2) | +2.5 A, +31 erpm | -7.4° | -0.4°/s | frena 2.66 m/s² |
| 417.1 | 17:33:20.8 | 0.0 | persona 7.21 [+1.58,+1.79] | persona 3.46 F8; persona 5.15 F10; muri 5.46 F10 | k_manubrio -0.103 (R 10 m sx) | allerta A2 | persona 7.2 m a lato | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -47 erpm | -6.4° | +0.4°/s | - |


## Dubbio 3 — Curva a SINISTRA corretta a DESTRA verso il portone (523-529,5 s, 17:35:06-13) — episodio 10002

**Daniele:** «me lo dici in chat: regola e decisioni. se ha seguito una regola rivediamola.»

**Cosa e' successo, in ordine**
1. 522,5-523,3 s: usciti da una curva a DESTRA (manubrio +11/+15°), S8 «centro fra i muri (sx 0,10 dx 1,23)» porta a destra 17,9°.
2. 524-526,5 s, ~10 km/h: «libero». La bici entra nella curva a SINISTRA (manubrio da +2 a -7°, giroscopio -10/-14°/s). Davanti c'e' il portone:
   Asmile lo vede come **porta a 8,7 -> 5,9 m, sempre scartata da F2**. Tiene solo muri a sinistra fuori dal corridoio ([-1,9, -0,7]).
3. **526,7 s, 9,3 km/h: S8 «centro fra i muri (sx 0,03 dx 1,38): sposta 0,40 m (D060, max meta' del libero a dx): 13,6 gradi»** -> DESTRA 12,9°.
   Il «muro di sinistra a 0,03 m» e' lo spigolo INTERNO della curva; il «libero a destra 1,38 m» e' misurato di lato, senza guardare che a destra,
   davanti, c'e' il portone.
4. 527,3 s: **B4** «muri 4,5 m al centro, passaggio a dx: sposta 0,84 m» (ridotto a 0,69 m dalla D060) -> ancora DESTRA. A 8,5 km/h B4 non rallenta
   nemmeno (rallenta solo sopra 10,6 km/h, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1300-1304`).
5. 527,5-528,2 s «libero» / allerta S8: manubrio a +3/+4°, la curva e' chiusa, il portone e' davanti a 2,4-3,6 m (sempre F2). Freno: precarica 20°.
6. 528,7 s O2 «passaggio stretto: rallenta», 529,0 s S8 39°, 529,5 s frenata SG quando sei gia' a passo d'uomo. Ti fermi tu (1,2-1,9 m/s²).

**La regola: S8 «centro fra i muri»** — `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1500-1527` (la decisione) e `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/guida_v1212.py:438-451` (quanto sposta, D060).
- Scatta quando ci sono muri da tutti e due i lati, il lato piu' vicino e' sotto il margine di intervento **0,30 + 0,03 x v** (0,38 m a 9 km/h,
  `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:375-380`, D052) e il centro e' a piu' di 10 cm (CENTRO_BANDA).
- Sposta verso il centro di min(meta' differenza, obiettivo - margine, 0,50 m, meta' del libero) = qui 0,40 m = 13,6°.
- E' spenta solo con **curvatura > 0,15 1/m** (S8_K_MAX, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:65` e `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1506`), e lo sterzo in curva lo toglie la D025 solo con **curvatura >= 0,12**
  (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1774-1779`). In questa curva la curvatura era ~0,06-0,13 (R 7-17 m): S8 lavorava come in rettilineo.
- Non guarda MAI cosa c'e' davanti dal lato verso cui sposta.

**Cosa propone il maestro (solo proposta, niente DECISION_LOG prima della chat):**
1. S8 e B4 non spostano verso un lato che ha un ostacolo davanti entro lo spazio di frenata nel corridoio spostato (si prova il corridoio spostato prima di chiederlo).
2. In curva (|k| >= 0,05, non solo >= 0,12) il margine si misura sul corridoio CURVO; lo spigolo interno che si avvicina non spinge verso l'esterno: si segue la curva e,
   se manca posto, si frena dolce.
3. «porta» non e' un vetro: macro "struttura" (come muro), cosi' F2 non butta il portone (F2 resta per vetri e riflessi a terra).

**Fotogramma per fotogramma**

| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) | sterzo chiesto | VESC | manubrio | giroscopio | Daniele |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 523.1 | 17:35:06.7 | 8.9 | muri 2.91 [-1.59,-0.90]; muri 6.52 [-1.42,-0.66] | muri 5.11 F10; muri 5.58 F10; muri 8.78 F10 | k_manubrio +0.183 (R 5 m dx); k_vera +0.115 | allerta S8 | margine sx 0.35 m < 0.37 / sterzo tolto: rifatta da v1.2.12 (D058/D060) | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 17.9° S8 in atto | +12.8 A, -163 erpm | +11.4° | +16.3°/s | - |
| 523.3 | 17:35:06.9 | 8.7 | - | - | k_manubrio +0.247 (R 4 m dx); k_vera +0.146 | sterzo_correzione S8 | tenuta breve dx (S8, 0.5 s): margine sx non misurato < 0.42 / prima: libero | - | 20° (precarica, -) | dx 6.0° S8; corsa dx 17.9° S8 in atto | +14.0 A, -212 erpm | +15.2° | +20.2°/s | - |
| 523.5 | 17:35:07.2 | 8.8 | muri 4.83 [-2.01,-1.67]; muri 5.4 [-1.97,-1.65] | muri 8.2 F1 | k_manubrio +0.214 (R 5 m dx); k_vera +0.142 | niente - | libero | - | 20° (nessuno, -) | niente (-) | +0.0 A, +121 erpm | +13.3° | +19.9°/s | - |
| 523.8 | 17:35:07.5 | 9.1 | muri 3.93 [-3.29,-2.42]; muri 4.88 [-2.35,-2.25] | muri 7.6 F1 | k_manubrio +0.195 (R 5 m dx); k_vera +0.159; k nel motivo +0.14 | allerta AC | muri 3.9 m accanto alla curva (k +0.14): il corridoio passa | - | 9° (nessuno, -) | niente (AC) | +0.0 A, +117 erpm | +12.1° | +22.9°/s | - |
| 524.0 | 17:35:07.7 | 9.5 | muri 3.85 [-1.87,-1.70] | muri 3.11 F1; muri 3.49 F1; muri 5.28 F10 | k_manubrio +0.042 (R 24 m dx); k_vera +0.009 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +313 erpm | +2.7° | +1.4°/s | - |
| 524.4 | 17:35:08.1 | 9.9 | muri 4.15 [-2.48,-1.99] | muri 4.35 F10; muri 6.37 F1; muri 7.15 F10 | k_manubrio +0.085 (R 12 m dx); k_vera +0.042 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -39 erpm | +5.3° | +6.6°/s | - |
| 524.7 | 17:35:08.3 | 10.0 | - | buca 3.7 F1; muri 4.76 F10; muri 4.81 F10 | k_manubrio +0.027 (R 37 m dx); k_vera +0.022 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +145 erpm | +1.7° | +3.5°/s | - |
| 524.9 | 17:35:08.6 | 9.9 | - | muri 3.9 F1; muri 4.67 F1; muri 5.38 F1 | k_manubrio -0.016 (R 64 m sx); k_vera +0.003 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +78 erpm | -1.0° | +0.5°/s | - |
| 525.3 | 17:35:08.9 | 9.8 | muri 4.64 [-1.95,-1.32]; muri 9.08 [-1.93,-0.97] | muri 3.34 F1; edifici 4.58 F10; strada 5.41 F1 | k_manubrio +0.020 (R 49 m dx); k_vera +0.006 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -125 erpm | +1.3° | +1.0°/s | - |
| 525.6 | 17:35:09.3 | 9.9 | muri 8.41 [-1.97,-1.56]; porta 8.74 [+0.85,+1.80]; muri 8.78 [-1.53,-1.26] | buca 3.27 F1; strada 4.53 F1; porta 13.44 F2 | k_manubrio -0.026 (R 38 m sx); k_vera -0.029 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +149 erpm | -1.6° | -4.6°/s | - |
| 525.9 | 17:35:09.5 | 10.0 | muri 7.7 [-1.96,-0.84] | buca 5.5 F1; porta 8.22 F2; porta 8.22 F2 | k_manubrio -0.086 (R 12 m sx); k_vera -0.065 | niente - | libero | (stessa del fotogramma prima) | 3° (nessuno, -) | niente (-) | +0.0 A, +96 erpm | -5.4° | -10.3°/s | - |
| 526.2 | 17:35:09.9 | 10.2 | muri 6.78 [-1.93,-0.73]; muri 7.34 [+1.93,+1.99]; porta 12.55 [-0.34,+0.57] | buca 3.1 F1; porta 7.03 F2 | k_manubrio -0.111 (R 9 m sx); k_vera -0.056; k nel motivo -0.05 | allerta B3 | porta 12.6 m davanti ma si sta curvando (k -0.05) | - | 14° (precarica, -) | niente (B3) | +0.0 A, +99 erpm | -7.0° | -9.2°/s | - |
| 526.5 | 17:35:10.1 | 9.6 | muri 6.4 [-1.90,-0.73] | porta 6.4 F2; porta 6.69 F2 | k_manubrio -0.116 (R 9 m sx); k_vera -0.091 | niente - | libero | - | 20° (precarica, -) | niente (-) | +0.0 A, +28 erpm | -7.3° | -14.0°/s | - |
| 526.7 | 17:35:10.4 | 9.3 | muri 5.9 [-0.58,-0.58] | porta 5.86 F2; porta 5.88 F2; muri 5.95 F10 | k_manubrio -0.135 (R 7 m sx); k_vera -0.082 | sterzo_correzione S8 | centro fra i muri (sx 0.03 dx 1.38): sposta 0.40 m (D060, max meta' del libero a dx): 13.6 gradi | - | 20° (precarica, -) | dx 13.6° S8 | +0.0 A, +29 erpm | -8.4° | -12.2°/s | - |
| 526.9 | 17:35:10.6 | 8.6 | muri 5.3 [-0.58,+0.02]; muri 5.55 [-0.58,-0.50] | porta 5.04 F2; porta 5.41 F2; muri 5.54 F1 | k_manubrio -0.118 (R 8 m sx); k_vera -0.114 | sterzo_correzione S8 | correzione dx in corso (0.2 s, muso 3 gradi, 0.00/0.40 m) (D074): 13.6 gradi | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 12.92° S8 in atto | +11.1 A, -16 erpm | -7.4° | -15.5°/s | - |
| 527.3 | 17:35:10.9 | 8.5 | muri 4.51 [-0.59,+0.19]; muri 5.13 [-1.86,-0.69] | porta 4.14 F2; porta 4.24 F2; porta 5.11 F2 | k_manubrio -0.050 (R 20 m sx); k_vera -0.057 | sterzo_correzione B4 | muri 4.5 m al centro, passaggio a dx: sposta 0.84 m / sterzo ridotto a 0.69 m: meta' del libero a dx (D060) | - | 20° (precarica, -) | dx 12.92° B4; corsa dx 12.92° S8 in atto | +13.8 A, -215 erpm | -3.1° | -7.8°/s | - |
| 527.5 | 17:35:11.2 | 7.4 | muri 4.39 [-1.93,-0.70]; muri 4.78 [-2.55,-2.41]; muri 4.97 [-2.52,-2.50] | porta 3.58 F2; porta 3.85 F2; porta 4.38 F2 | k_manubrio +0.054 (R 18 m dx); k_vera +0.005 | niente - | libero | - | 20° (precarica, -) | niente (-); corsa dx 12.92° S8 in atto | +4.6 A, -119 erpm | +3.4° | +0.6°/s | frena 1.18 m/s² |
| 527.9 | 17:35:11.6 | 6.6 | muri 3.59 [-1.69,-0.69]; muri 4.23 [-2.01,-1.50]; muri 4.57 [-2.42,-2.19] | porta 2.68 F2; porta 2.9 F2; porta 2.93 F2 | k_manubrio +0.068 (R 15 m dx); k_vera -0.007 | niente - | libero | (stessa del fotogramma prima) | 20° (precarica, -) | niente (-); corsa dx 12.92° S8 in atto | +4.6 A, -44 erpm | +4.3° | -0.7°/s | - |
| 528.2 | 17:35:11.9 | 6.0 | muri 3.1 [-1.71,-0.69] | porta 2.39 F2; porta 2.39 F2; porta 2.41 F2 | k_manubrio +0.018 (R 54 m dx); k_vera +0.057 | allerta S8 | margine sx 0.14 m < 0.35 / sterzo tolto: rifatta da v1.2.12 (D058/D060) | - | 17° (nessuno, -) | niente (S8) | +0.0 A, +94 erpm | +1.2° | +5.4°/s | - |
| 528.5 | 17:35:12.1 | 5.5 | - | porta 1.8 F2; porta 1.8 F2; porta 1.96 F2 | k_manubrio ~0 (dritto); k_vera -0.046 | allerta S8 | tenuta breve dx (S8, 0.3 s): margine sx 0.11 m < 0.40 / prima: libero / sterzo tolto: rifatta da v1.2.12 (D058/D060) | (stessa del fotogramma prima) | 3° (nessuno, -) | niente (-) | +0.0 A, +71 erpm | -0.5° | -4.0°/s | - |
| 528.7 | 17:35:12.4 | 4.9 | muri 1.99 [-0.62,-0.34]; muri 2.27 [-1.14,-0.67] | porta 1.71 F2; muri 4.33 F10 | k_manubrio ~0 (dritto); k_vera -0.062 | rallenta O2 | passaggio stretto / muro sul bordo: tiene il centro col sterzo (D058/D060): rallenta (D065) / prima: muri 2.0 m dentro la sagoma sul bordo sx: lo ster | frenata v_ob 2.9 km/h a 0.5 | 14° (precarica, frenata) | dx 45.0° O2 | +0.0 A, -2 erpm | +0.2° | -4.8°/s | - |
| 529.0 | 17:35:12.7 | 3.9 | muri 1.76 [-0.74,-0.66]; animale 1.78 [-0.65,-0.55]; animale 1.83 [-0.76,-0.68]; muri 1.96 [-0.90,-0.86] | muri 1.78 F10; porta 1.9 F2; muri 1.92 F10 | k_manubrio +0.045 (R 22 m dx); k_vera -0.015 | sterzo_correzione S8 | margine sx 0.00 m < 0.33: 39.1 gradi | - | 20° (precarica, -) | dx 39.1° S8; corsa dx 39.1° O2 in atto | +3.7 A, -106 erpm | +2.8° | -0.9°/s | frena 1.21 m/s² |
| 529.3 | 17:35:12.9 | 2.6 | muri 1.61 [-1.37,-0.66]; muri 1.66 [-0.85,-0.68]; muri 1.68 [-2.18,-0.66] | persona 0.82 F5; animale 0.92 F5; porta 1.78 F2 | k_manubrio +0.075 (R 13 m dx); k_vera +0.039 | niente - | libero | - | 17° (nessuno, -) | niente (-); corsa dx 39.1° O2 in atto | +12.3 A, -141 erpm | +4.7° | +1.6°/s | frena 1.85 m/s² |


## Dubbio 4 — Muro davanti in curva a sinistra: sterzo debole e frenata d'emergenza mancata (556-562 s, 17:35:39-46) — episodio 10003

**Daniele:** «erano 35A che poteva spingere asmile da vesc. qui sembra che abbia sterzato poco o con poca decisione e poi ha mancato la frenata
di emergenza al muro - perche'? perche' stava sterzando? controlliamo»

**Cosa e' successo, in ordine**
1. 555,9-558,5 s, 10-11 km/h: «libero» / allerta; i muri vicini sono scartati da F10 (misure che saltano, di notte).
2. **558,9 s, 11,3 km/h**: muro davanti a 7,5 m al centro del corridoio [-0,57,+0,58], la bici gira a sinistra (manubrio -7°, giroscopio -17°/s).
   B3: «niente passaggio: **rallenta** (frena se resta nel corridoio curvo e si avvicina, D020)» -> limiter «frenata, 0,5 m/s²», servo 16°.
   Spazio di frenata a 11,3 km/h: 9,3 m. Il muro e' dentro.
3. 559,2-559,8 s: muro a 6,6 -> 5,2 m sempre al centro. B3 cambia frase: «rallenta dolce e **sterza piano sx (passaggio)**», ma lo sterzo e'
   «ridotto a 0,15 m: meta' del libero a sx (D060)» e poi «tolto: lato sx libero solo 0,13 m». La corsa parte: SINISTRA 5,5°. Il servo sale da solo
   a 25-36° (il limiter dosa la decel), ma la richiesta resta «rallenta».
4. **560,1 s**: il muro a 4,2 m diventa «animale» (un muro letto male) e **SG** chiede frena_dolce 1,6 m/s² (= il massimo della frenata dolce).
   Servo 42-48° (morde). 560,8 s allerta, 561,1-561,4 s V1 «varco 0,88 m» frena_dolce 1,6. Freni anche tu (1,8 m/s² a 561,6 s). Fermi a ~562 s.

**C'e' un blocco del freno mentre lo sterzo comanda? NO.** Freno e sterzo partono dalla stessa decisione e vanno per strade diverse: durante la
corsa di sterzo il servo e' andato da 16 a 48° (il limiter ha eseguito ogni richiesta, vince=asmile). Il freno era DEBOLE perche' la regola chiedeva
solo «rallenta» (0,5) per 1,2 s (558,9 -> 560,1 s).

**Quale regola sceglie fra sterzare e frenare.** In B3 (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:737-797`): se trova un passaggio di lato, o il muro e' oltre 3,2 m, propone
**rallenta + sterza piano** e la frenata la lascia alla D020 «se resta e si avvicina»; frena fino a fermi solo se non c'e' passaggio ED e' entro 3,2 m
(`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:783-791`). Qui il «passaggio a sinistra» c'era per la regola del freno ma lo sterzo poteva spostare solo 13-15 cm (D060): **il freno ha creduto
a un passaggio che lo sterzo non poteva usare.** La D020 non e' scattata per la stessa ragione del dubbio 2 (curvatura ~0,09-0,11, sotto 0,12).
Quando due regole propongono, vince la piu' grave (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:403`, GRAVITA: rallenta 3 < frena_dolce 4 < emergenza 6), e sterzo e freno possono stare
nella stessa decisione.

**Perche' niente emergenza.** B3 e' scritta «muro davanti mentre si sta curvando = la curva, **mai emergenza**» (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:739`, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1175`). L'emergenza E3
arriva solo da una frenata B3 gia' TENUTA che non basta; qui la frenata vera e' partita a 4,2 m (SG, 1,6 m/s²: da 11,3 km/h servono ~3,1 m piu' la latenza).

**Perche' 25 A e non 35.** I 35 A non sono la forza che Asmile chiede: sono il **tetto** a cui il servizio dello sterzo MOLLA (TETTO_35A).
Lo sterzo lavora in velocita': il Pi chiede al VESC di girare il manubrio a **20°/s al massimo** (vmax_gradi_s 20, amax 60°/s², kp_corsa 2, kp_fine 4,
ki_fine 3, tetto 35 A: valori scritti dal Pi a ogni corsa), e il VESC mette la corrente che serve per quella velocita' col suo PID (s_pid_kp 0,02,
ki 0,06, `config/epoche_sterzo_001.json`). Qui Asmile chiedeva **solo 5,5°** (ridotti dalla D060 al «meta' del libero» = 0,15 m) e il manubrio
non si muoveva (0,3° fatti in 1,77 s): il PID ha alzato la corrente fino a 25 A in quel tempo, poi la corsa e' finita per tempo scaduto.
**Poca decisione = obiettivo piccolo (5,5°) + 20°/s di velocita' massima**, non il VESC limitato.

**Cosa propone il maestro:** (1) B3: se lo sterzo che la D060 concede e' sotto ~0,30 m non e' un passaggio: si frena (dolce dentro lo spazio di
frenata, emergenza se non basta), anche in curva; (2) D020 con la curvatura da 0,05 (come B3), non da 0,12; (3) B3_SUBITO_D legata alla velocita'
(lo spazio di frenata, non 3,2 m fissi); (4) per uno sterzo piu' deciso quando serve: vmax 20 -> 30-40°/s e obiettivo non ridotto quando il muro e' davanti
— **solo con te alla bici** (regola del motore), e insieme alla regola «mano contro = molla» del dubbio 4, che resta.

**Fotogramma per fotogramma**

| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) | sterzo chiesto | VESC | manubrio | giroscopio | Daniele |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 555.9 | 17:35:39.5 | 9.9 | - | muri 3.86 F10; muri 3.92 F10 | k_manubrio ~0 (dritto); k_vera -0.035 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +196 erpm | -0.2° | -5.5°/s | - |
| 556.1 | 17:35:39.8 | 10.2 | - | muri 3.74 F10; muri 3.82 F10 | k_manubrio ~0 (dritto); k_vera -0.018 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +34 erpm | -0.6° | -3.0°/s | - |
| 556.4 | 17:35:40.1 | 10.2 | - | muri 3.7 F1; muri 3.74 F10; muri 3.77 F10 | k_manubrio -0.025 (R 40 m sx); k_vera -0.041 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +111 erpm | -1.6° | -6.7°/s | - |
| 556.6 | 17:35:40.3 | 10.5 | - | muri 3.78 F1; muri 3.82 F10; muri 3.84 F10 | k_manubrio -0.047 (R 21 m sx); k_vera -0.053 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +64 erpm | -2.9° | -8.8°/s | - |
| 556.9 | 17:35:40.6 | 10.6 | muri 4.67 [+2.20,+2.33] | muri 3.33 F10; muri 3.62 F10; muri 4.99 F1 | k_manubrio -0.060 (R 17 m sx); k_vera -0.062 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +28 erpm | -3.8° | -10.6°/s | - |
| 557.2 | 17:35:40.9 | 10.9 | - | muri 2.75 F10 | k_manubrio -0.021 (R 49 m sx); k_vera -0.031 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -91 erpm | -1.3° | -5.3°/s | - |
| 557.5 | 17:35:41.1 | 10.9 | muri 2.43 [-1.74,-0.85] | - | k_manubrio +0.017 (R 57 m dx); k_vera -0.002 | allerta S8 | margine sx 0.30 m < 0.39 / sterzo tolto: rifatta da v1.2.12 (D058/D060): fra i muri (sx 0.30 dx 1.65) senza avvicinarsi: il corridoio passa, niente st | - | 0° (nessuno, -) | niente (S8) | +0.0 A, -78 erpm | +1.1° | -0.4°/s | - |
| 557.7 | 17:35:41.4 | 10.9 | - | muri 2.22 F10; muri 2.49 F10; muri 11.8 F10 | k_manubrio ~0 (dritto); k_vera -0.014 | allerta S8 | tenuta breve dx (S8, 0.3 s): margine sx non misurato < 0.44 / prima: libero / sterzo tolto: rifatta da v1.2.12 (D058/D060): fra i muri (sx 0.30 dx 1.6 | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +0 erpm | -0.0° | -2.5°/s | - |
| 557.9 | 17:35:41.6 | 11.0 | - | muri 4.5 F1; muri 11.34 F10 | k_manubrio ~0 (dritto); k_vera -0.023 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +1 erpm | -0.3° | -4.1°/s | - |
| 558.2 | 17:35:41.9 | 11.2 | muri 9.42 [-1.90,-1.24] | animale 9.8 F7; muri 12.26 F10 | k_manubrio +0.027 (R 37 m dx); k_vera +0.020 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -36 erpm | +1.7° | +3.5°/s | - |
| 558.5 | 17:35:42.2 | 11.3 | muri 8.64 [-1.94,-0.73]; muri 11.67 [+0.25,+0.64] | muri 10.8 F10; muri 11.4 F10 | k_manubrio +0.062 (R 16 m dx); k_vera +0.014 | allerta B1 | muri 11.7 m sul bordo dx: sterzo 0.50 m / sterzo sx tolto: dx 0.8 s fa (isteresi) | - | 0° (nessuno, -) | niente (B1) | +0.0 A, -161 erpm | +3.9° | +2.5°/s | - |
| 558.9 | 17:35:42.6 | 11.3 | muri 7.55 [-0.57,+0.58]; muri 9.67 [+0.68,+1.03] | animale 7.42 F7; muri 7.79 F10; muri 8.36 F10 | k_manubrio -0.113 (R 9 m sx); k_vera -0.094 | rallenta B3 | muri 7.5 m 7.5 m davanti in curva, niente passaggio: rallenta (frena se resta nel corridoio curvo e si avvicina, D020) / sterzo sx tolto: dx 1.2 s fa  | frenata v_ob 6.0 km/h a 0.5 | 16° (precarica, frenata) | niente (B3) | +0.0 A, +397 erpm | -7.1° | -16.8°/s | - |
| 559.2 | 17:35:42.9 | 11.5 | muri 6.56 [-0.63,+0.53]; muri 8.29 [+0.71,+1.90] | griglia 5.87 F10; muri 6.76 F10; muri 9.84 F10 | k_manubrio -0.111 (R 9 m sx); k_vera -0.093 | rallenta B3 | muri 6.6 m davanti in curva: rallenta dolce e sterza piano sx (passaggio) / sterzo sx tolto: dx 1.5 s fa (isteresi) | (stessa del fotogramma prima) | 25° (precarica, frenata) | niente (-) | +0.0 A, +70 erpm | -7.0° | -17.1°/s | - |
| 559.5 | 17:35:43.1 | 11.5 | muri 5.84 [-0.60,+0.49]; muri 7.91 [+1.48,+1.91] | animale 5.7 F7; muri 6.13 F1; muri 6.31 F10 | k_manubrio -0.110 (R 9 m sx); k_vera -0.088 | rallenta B3 | muri 5.8 m davanti in curva: rallenta dolce e sterza piano sx (passaggio) / sterzo ridotto a 0.15 m: meta' del libero a sx (D060) | (stessa del fotogramma prima) | 31° (asmile, frenata) | sx 1.58° B3 | +0.0 A, +4 erpm | -6.9° | -16.0°/s | - |
| 559.8 | 17:35:43.5 | 11.4 | muri 5.17 [-0.61,-0.02]; muri 5.18 [+0.66,+1.36]; muri 5.29 [-0.09,-0.01]; muri 5.33 [-1.90,-0.68] | - | k_manubrio -0.079 (R 13 m sx); k_vera -0.070 | rallenta B3 | muri 5.2 m davanti in curva: rallenta dolce e sterza piano sx (passaggio) / sterzo tolto: lato sx libero solo 0.13 m (D060) | (stessa del fotogramma prima) | 36° (asmile, frenata) | niente (B3); corsa sx 5.51° B3 in atto | +5.6 A, +14 erpm | -5.0° | -12.8°/s | - |
| 560.1 | 17:35:43.8 | 11.3 | muri 3.87 [+0.50,+0.54]; muri 4.07 [-0.57,+0.60]; animale 4.18 [+0.07,+0.25] | muri 3.75 F4; buca 3.77 F1; muri 4.94 F10 | k_manubrio -0.073 (R 14 m sx); k_vera -0.047 | frena_dolce SG | animale 4.2 m davanti a 4.2 m, chiudo a 3.1 m/s: tengo 5.6 m (decel 1.60) + sterzo sx 0.49 m (S8) | frenata v_ob 0.0 km/h a 1.6 | 42° (asmile, frenata) | sx 5.51° SG; corsa sx 5.51° B3 in atto | +9.3 A, +1 erpm | -4.6° | -8.5°/s | - |
| 560.5 | 17:35:44.1 | 10.8 | muri 2.65 [+1.00,+1.58]; buca 2.75 [+0.68,+1.26]; animale 2.81 [+0.61,+0.63] | strada 2.57 F10; muri 2.67 F1; animale 2.84 F7 | k_manubrio -0.084 (R 12 m sx); k_vera -0.046 | frena_dolce SG | animale 2.8 m davanti a 2.8 m, chiudo a 3.1 m/s: tengo 5.6 m (decel 1.60) | (stessa del fotogramma prima) | 47° (asmile, frenata) | niente (SG); corsa sx 5.51° B3 in atto | +18.2 A, +66 erpm | -5.3° | -8.0°/s | tiene il manubrio contro (+18 A, +3°/s) |
| 560.8 | 17:35:44.5 | 9.3 | animale 1.84 [+0.78,+0.90]; muri 1.91 [+0.67,+0.97] | muri 3.44 F4; muri 4.18 F10 | k_manubrio -0.109 (R 9 m sx); k_vera -0.069 | allerta S8 | margine dx 0.12 m < 0.38 / sterzo tolto: rifatta da v1.2.12 (D058/D060): via stretta (sx -0.10 dx -0.22): centro, niente sterzo (D060) | - | 48° (precarica, -) | niente (S8); corsa sx 5.51° B3 in atto | +17.7 A, +51 erpm | -6.8° | -10.2°/s | tiene il manubrio contro (+18 A, +2°/s) |
| 561.1 | 17:35:44.8 | 8.1 | muri 1.29 [+0.65,+0.72]; muri 2.27 [-0.30,-0.23]; muri 2.28 [-0.31,-0.27]; muri 2.76 [-1.58,-0.68] | edifici 2.72 F10; muri 2.73 F10; porta 2.88 F2 | k_manubrio -0.108 (R 9 m sx); k_vera -0.032 | frena_dolce V1 | varco 0.88 m < 1,10 a 1.3 m | frenata v_ob 0.0 km/h a 1.6 | 45° (asmile, frenata) | niente (V1); corsa sx 5.51° B3 in atto | +22.4 A, +14 erpm | -6.8° | -4.1°/s | tiene il manubrio contro (+22 A, +1°/s) |
| 561.4 | 17:35:45.1 | 6.1 | - | muri 1.43 F10; muri 1.52 F10; muri 2.36 F4 | k_manubrio -0.106 (R 9 m sx); k_vera -0.036 | frena_dolce V1 | varco 0.88 m < 1,10 a 1.3 m (tenuta 0.3 s, causa sparita) / prima: libero | (stessa del fotogramma prima) | 41° (asmile, frenata) | niente (-) | +20.0 A, +3 erpm | -6.7° | -3.5°/s | - |
| 561.6 | 17:35:45.3 | 4.4 | muri 1.73 [-0.63,-0.34]; muri 2.06 [-1.29,-0.66] | muri 1.72 F10 | k_manubrio -0.031 (R 33 m sx); k_vera -0.032 | allerta B1 | muri 1.7 m sul bordo sx: sterzo 0.41 m / sterzo dx tolto: sx 0.8 s fa (isteresi) | - | 29° (precarica, -) | niente (B1) | +0.0 A, -332 erpm | -1.9° | -2.2°/s | frena 1.84 m/s² |
| 561.8 | 17:35:45.5 | 2.6 | muri 1.71 [-0.64,-0.50]; muri 1.78 [+0.75,+0.86]; muri 1.9 [-1.36,-0.67] | muri 2.08 F10 | k_manubrio ~0 (dritto); k_vera -0.005 | allerta A1 | muri 1.7 m sul bordo, niente spazio dall'altro lato | - | 16° (nessuno, -) | niente (A1) | +0.0 A, -58 erpm | +0.3° | -0.2°/s | frena 0.97 m/s² |
| 562.1 | 17:35:45.8 | 1.9 | muri 1.55 [-1.08,-0.66]; muri 1.68 [-1.19,-0.65] | porta 1.6 F2; edifici 1.64 F10; muri 1.68 F10 | k_manubrio ~0 (dritto); k_vera +0.009 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -4 erpm | +0.3° | +0.3°/s | - |


## Dubbio 1 — Auto parcheggiata al buio: Asmile ti sposta a destra (477-483,5 s, 17:34:20-27) — episodio 10000

**Daniele:** «effettivamente cosi' e' buio, se le cam vedono cosi' la strada a dx non l'hai vista. c'era un marciapiede a dx. dovevo fermarmi per
forza! frenare per evitare la macchina. dritto. a destra si passa in altre occasioni. forse quella regola e' meglio guardarla / toglierla»

**Cosa e' successo.** 480,4-480,7 s l'auto c'e' ma e' scartata da F10 (misure che saltano). 480,9 s veicolo a 8,6 m «sul bordo sx» (B1, sterzo tolto).
**481,2 s B4 «veicolo 8,2 m al centro, passaggio a dx: sposta 0,80 m»** -> DESTRA 10,6° (corsa 12,35°, 3,0 s). Freno: niente fino a 482,9 s.
Poi **O1** «veicolo 3,6 m fermo al centro: decel 1,60» e O2 (servo 28-38°). Ti fermi tu.

**La regola che l'ha spinto a destra: B4** (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:1284-1304`): ostacolo fermo al centro + passaggio libero di lato trovato da `scanso()` (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:662-735`)
-> passa di lato con lo sterzo. Rallenta solo se piu' veloce di 10,6 km/h (V_VARCO a 1,30 m + 0,1): eri a 10,2 km/h, quindi **solo sterzo, niente freno**.
Lo «spazio libero» a destra e' l'assenza di ostacoli visti: al buio il marciapiede non compare nel registro, e anche se visto un bordo sotto 0,30 m e' scartato da F1 (non conta come ostacolo).
**Quando passa a destra in altre occasioni:** B4 nasce dalle correzioni del 05-06/12 (#15, #17: «si passa l'auto ferma», varco 1,10-1,30 m piano)
e in questo giro ha lavorato 11 volte, quasi sempre su «muri al centro» lontani = la via che gira (366, 377, 379, 400, 407, 515, 520, 610, 621, 628 s);
sull'auto solo qui.

**Proposta:** con un VEICOLO fermo al centro, di default **fermarsi a 3 m (O1, D_MOBILI)**; B4 passa di lato solo se la strada di quel lato e'
VISTA (segmentazione «strada» fino oltre l'auto) e senza marciapiede/cordolo; di notte o con la strada non vista: dritto e frena. Toglierla del
tutto per i veicoli e' l'alternativa piu' semplice.

**Fotogramma per fotogramma**

| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) | sterzo chiesto | VESC | manubrio | giroscopio | Daniele |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 477.2 | 17:34:20.9 | 8.7 | muri 4.37 [+2.04,+4.36] | veicolo 5.38 F10 | k_manubrio -0.552 (R 2 m sx); k_vera -0.270 | rallenta C1 | curva raggio 3.7 m: max 8 km/h | (stessa del fotogramma prima) | 36° (asmile, frenata) | niente (-) | +0.0 A, +28 erpm | -31.3° | -37.2°/s | - |
| 477.5 | 17:34:21.1 | 8.4 | muri 4.35 [+3.61,+4.41]; muri 4.84 [+2.77,+2.97] | - | k_manubrio -0.417 (R 2 m sx); k_vera -0.225; k nel motivo -0.23 | allerta AC | muri 4.3 m accanto alla curva (k -0.23): il corridoio passa | - | 36° (precarica, -) | niente (AC) | +0.0 A, -273 erpm | -24.6° | -30.2°/s | - |
| 477.7 | 17:34:21.4 | 8.2 | muri 4.79 [+3.35,+3.53] | muri 4.99 F10; persona 8.5 F10 | k_manubrio -0.379 (R 3 m sx); k_vera -0.228; k nel motivo -0.20 | allerta AC | muri 4.8 m accanto alla curva (k -0.20): il corridoio passa | (stessa del fotogramma prima) | 33° (precarica, -) | niente (-) | +0.0 A, -140 erpm | -22.6° | -29.9°/s | - |
| 477.9 | 17:34:21.6 | 8.5 | - | - | k_manubrio -0.344 (R 3 m sx); k_vera -0.170 | niente - | libero | - | 29° (nessuno, -) | niente (-) | +0.0 A, -68 erpm | -20.7° | -23.0°/s | - |
| 478.2 | 17:34:21.9 | 8.4 | persona 8.25 [+1.93,+1.99] | - | k_manubrio -0.258 (R 4 m sx); k_vera -0.101; k nel motivo -0.17 | allerta AC | persona 8.2 m accanto alla curva (k -0.17): il corridoio passa | - | 21° (nessuno, -) | niente (AC) | +0.0 A, -278 erpm | -15.8° | -13.5°/s | frena 0.99 m/s² |
| 478.5 | 17:34:22.2 | 7.6 | - | - | k_manubrio -0.209 (R 5 m sx); k_vera -0.140 | niente - | libero | - | 11° (nessuno, -) | niente (-) | +0.0 A, -175 erpm | -12.9° | -17.0°/s | frena 0.97 m/s² |
| 478.7 | 17:34:22.4 | 7.1 | - | - | k_manubrio -0.230 (R 4 m sx); k_vera -0.147 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +62 erpm | -14.2° | -16.7°/s | - |
| 478.9 | 17:34:22.6 | 7.7 | - | persona 13.07 F10 | k_manubrio -0.281 (R 4 m sx); k_vera -0.175 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +188 erpm | -17.2° | -21.5°/s | - |
| 479.3 | 17:34:22.9 | 8.7 | - | - | k_manubrio -0.174 (R 6 m sx); k_vera -0.123 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -319 erpm | -10.9° | -17.0°/s | - |
| 479.5 | 17:34:23.2 | 8.8 | - | - | k_manubrio -0.035 (R 29 m sx); k_vera -0.037 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -442 erpm | -2.2° | -5.2°/s | - |
| 479.7 | 17:34:23.4 | 8.8 | - | - | k_manubrio ~0 (dritto); k_vera +0.007 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -201 erpm | +0.1° | +1.0°/s | - |
| 479.9 | 17:34:23.6 | 9.0 | - | - | k_manubrio -0.025 (R 40 m sx); k_vera -0.028 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -6 erpm | -1.6° | -4.1°/s | - |
| 480.1 | 17:34:23.8 | 9.6 | - | - | k_manubrio ~0 (dritto); k_vera -0.045 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -49 erpm | -0.3° | -7.0°/s | - |
| 480.4 | 17:34:24.1 | 9.8 | - | veicolo 8.59 F10 | k_manubrio +0.048 (R 21 m dx); k_vera +0.019 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -152 erpm | +3.0° | +3.0°/s | - |
| 480.7 | 17:34:24.3 | 10.0 | - | veicolo 9.27 F10 | k_manubrio +0.023 (R 43 m dx); k_vera +0.012 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +33 erpm | +1.5° | +1.9°/s | - |
| 480.9 | 17:34:24.6 | 10.1 | veicolo 8.57 [-1.54,-0.54] | alberi 7.61 F10; muri 9.1 F10 | k_manubrio +0.014 (R 70 m dx); k_vera -0.014 | allerta B1 | veicolo 8.6 m sul bordo sx: sterzo 0.21 m / sterzo tolto: rifatta da v1.2.12 (D058/D060) | - | 0° (nessuno, -) | niente (B1) | +0.0 A, +8 erpm | +0.9° | -2.2°/s | - |
| 481.2 | 17:34:24.9 | 10.2 | veicolo 8.24 [-1.61,+0.15] | alberi 6.28 F10 | k_manubrio -0.012 (R 87 m sx); k_vera -0.019 | sterzo_correzione B4 | veicolo 8.2 m al centro, passaggio a dx: sposta 0.80 m | - | 0° (nessuno, -) | dx 10.62° B4 | +0.0 A, +94 erpm | -0.7° | -3.1°/s | - |
| 481.5 | 17:34:25.1 | 9.9 | muri 7.28 [-1.78,-1.76]; veicolo 7.3 [-1.82,-0.52] | muri 9.69 F10; edifici 13.16 F10 | k_manubrio +0.010 (R 99 m dx); k_vera -0.008 | allerta B1 | veicolo 7.3 m sul bordo sx: sterzo 0.23 m / sterzo tolto: rifatta da v1.2.12 (D058/D060) | - | 0° (nessuno, -) | niente (B1); corsa dx 12.35° B4 in atto | +3.1 A, -84 erpm | +0.6° | -1.2°/s | - |
| 481.7 | 17:34:25.4 | 9.6 | muri 6.43 [-1.85,-1.19]; veicolo 6.66 [-1.43,+0.09] | edifici 13.13 F10 | k_manubrio +0.016 (R 62 m dx); k_vera +0.021 | sterzo_correzione B4 | veicolo 6.7 m al centro, passaggio a dx: sposta 0.74 m | - | 2° (nessuno, -) | dx 10.58° B4; corsa dx 12.35° B4 in atto | +14.2 A, -120 erpm | +1.0° | +3.2°/s | - |
| 481.9 | 17:34:25.6 | 9.6 | muri 6.08 [-1.99,-1.28]; veicolo 6.18 [-1.55,-0.20]; muri 12.23 [-0.23,+0.61] | - | k_manubrio +0.060 (R 17 m dx); k_vera +0.023 | sterzo_correzione B4 | veicolo 6.2 m al centro, passaggio a dx: sposta 0.45 m | (stessa del fotogramma prima) | 14° (precarica, -) | dx 6.7° B4; corsa dx 12.35° B4 in atto | +17.5 A, -185 erpm | +3.8° | +3.5°/s | - |
| 482.2 | 17:34:25.9 | 9.2 | veicolo 5.46 [-1.51,-0.18]; muri 5.48 [-1.70,-1.27] | - | k_manubrio +0.052 (R 19 m dx); k_vera +0.007 | sterzo_correzione B4 | veicolo 5.5 m al centro, passaggio a dx: sposta 0.47 m | (stessa del fotogramma prima) | 20° (precarica, -) | dx 7.8° B4; corsa dx 12.35° B4 in atto | +0.7 A, +7 erpm | +3.3° | +1.0°/s | - |
| 482.5 | 17:34:26.1 | 8.5 | veicolo 4.75 [-1.54,-0.22]; alberi 5.24 [-1.61,-1.34]; muri 11.28 [+0.43,+0.56] | veicolo 7.74 F10; muri 8.45 F10; veicolo 11.47 F10 | k_manubrio +0.029 (R 34 m dx); k_vera +0.001 | allerta B1 | veicolo 4.8 m sul bordo sx: sterzo 0.50 m / sterzo tolto: rifatta da v1.2.12 (D058/D060) | - | 20° (precarica, -) | niente (B1); corsa dx 12.35° B4 in atto | +10.2 A, -3 erpm | +1.8° | +0.1°/s | - |
| 482.9 | 17:34:26.5 | 8.4 | alberi 3.63 [-1.41,-1.04]; veicolo 3.64 [-1.72,-0.13]; muri 7.82 [+1.57,+1.92]; veicolo 9.09 [+0.37,+0.85] | - | k_manubrio +0.039 (R 26 m dx); k_vera -0.000 | frena_dolce O1 | veicolo 3.6 m fermo al centro: decel 1.60 + sterzo dx 0.50 m (S8) | frenata v_ob 0.0 km/h a 1.6 | 28° (asmile, frenata) | dx 9.63° O1; corsa dx 12.35° B4 in atto | +18.6 A, -8 erpm | +2.4° | -0.0°/s | - |
| 483.2 | 17:34:26.9 | 7.6 | veicolo 2.85 [-0.57,-0.20]; muri 6.08 [+1.23,+1.86]; veicolo 8.66 [-0.23,+0.62] | muri 2.63 F10; veicolo 2.69 F4; veicolo 3.87 F10 | k_manubrio +0.082 (R 12 m dx); k_vera +0.026 | frena_dolce O1 | veicolo 3.6 m fermo al centro: decel 1.60 + sterzo dx 0.50 m (S8) (tenuta 0.3 s) / prima: veicolo 2.9 m davanti in curva: sterza piano dx (passaggio) | (stessa del fotogramma prima) | 34° (asmile, frenata) | dx 12.35° O1; corsa dx 12.35° B4 in atto | +17.0 A, -86 erpm | +5.1° | +3.1°/s | - |
| 483.5 | 17:34:27.2 | 7.3 | veicolo 2.04 [-1.64,-0.24]; veicolo 4.64 [-1.29,-0.78]; veicolo 7.86 [-0.55,+0.42] | palo 3.15 F10; veicolo 6.9 F10; veicolo 7.95 F10 | k_manubrio +0.110 (R 9 m dx); k_vera +0.056 | frena_dolce O2 | veicolo 2.0 m dentro la sagoma sul bordo sx: lo sterzo non basta, frena | frenata v_ob 0.0 km/h a 1.6 | 38° (asmile, frenata) | dx 12.45° O2; corsa dx 12.35° B4 in atto | +20.1 A, -100 erpm | +6.9° | +6.5°/s | - |


## Dubbio 5 — Bordo della strada / cordolo al buio (458-464,6 s, 17:34:02-08) — episodio 10004

**Daniele:** «ostacolo: Asmile doveva frenare»

**Perche' ha detto «libero».** Il cordolo e' visto ma buttato dai filtri: da lontano (458-461 s, 9-10 m) e' «muri» **F1 = alto meno di 0,30 m dalla
strada** (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:408`, `pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/regole_asmile.py:582-583`: un oggetto basso «non e' ostacolo» se la classe non e' grande); quello che resta (il muro dietro a 10-11 m) va a
B3 «davanti ma si sta curvando (k +0,07)» = allerta (oltre lo spazio di frenata). Da vicino (463,5-464,3 s, 2-4 m) i pezzi sono **F10** (meno di 2 misure
coerenti in 0,3 s, di notte) = al massimo allerta. Nessuna frenata; freni tu due volte (2,0 e 1,6 m/s²).

**Proposta:** un bordo basso che attraversa tutto il corridoio (cordolo trasversale) dentro lo spazio di frenata e' un ostacolo (frena fino a 1 m),
anche sotto 0,30 m; F1 resta per le cose basse di lato o piccole. Da vicino, di notte, un pezzo F10 che c'era gia' nei fotogrammi prima conta.

**Fotogramma per fotogramma**

| t video | ora | v km/h | oggetti tenuti (d m [xr]) | scartati | corridoio | Asmile: regola | motivo | al limiter (livello, v_ob, a) | servo eseguito (vince) | sterzo chiesto | VESC | manubrio | giroscopio | Daniele |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 458.5 | 17:34:02.1 | 6.9 | muri 12.5 [+0.41,+0.57] | muri 9.07 F1; muri 9.41 F10 | k_manubrio +0.110 (R 9 m dx); k_vera +0.038 | allerta B1 | muri 12.5 m sul bordo dx, lontano (12.5 m > 1,5 x 5.2): niente sterzo | - | 0° (nessuno, -) | niente (B1) | +0.0 A, -6 erpm | +6.9° | +4.2°/s | frena 1.43 m/s² |
| 458.7 | 17:34:02.4 | 5.6 | muri 10.82 [-0.49,+0.56] | muri 9.17 F10 | k_manubrio +0.111 (R 9 m dx); k_vera +0.042; k nel motivo +0.07 | allerta B3 | muri 10.8 m davanti ma si sta curvando (k +0.07) | - | 0° (nessuno, -) | niente (B3) | +0.0 A, +0 erpm | +7.0° | +3.7°/s | frena 1.77 m/s² |
| 458.9 | 17:34:02.6 | 3.9 | muri 10.47 [-0.19,+0.60] | muri 8.65 F1; muri 8.96 F1; muri 9.27 F10 | k_manubrio +0.111 (R 9 m dx); k_vera +0.014; k nel motivo +0.07 | allerta B3 | muri 10.5 m davanti ma si sta curvando (k +0.07) | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -1 erpm | +7.0° | +0.9°/s | frena 2.03 m/s² |
| 459.2 | 17:34:02.9 | 1.5 | muri 9.52 [-0.46,+0.58] | muri 9.18 F10; prato 9.85 F1 | k_manubrio +0.117 (R 9 m dx); k nel motivo +0.07 | allerta B3 | muri 9.5 m davanti ma si sta curvando (k +0.07) | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -4 erpm | +7.3° | +0.6°/s | frena 1.75 m/s² |
| 459.5 | 17:34:03.2 | 0.3 | muri 10.33 [-0.51,+0.60] | muri 8.62 F1; prato 8.62 F1 | k_manubrio +0.111 (R 9 m dx); k nel motivo +0.08 | allerta B3 | muri 10.3 m davanti ma si sta curvando (k +0.08) | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +6 erpm | +7.0° | -0.7°/s | frena 0.91 m/s² |
| 459.7 | 17:34:03.4 | -0.0 | - | muri 9.99 F1 | k_manubrio +0.112 (R 9 m dx) | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +0 erpm | +7.0° | -0.2°/s | - |
| 459.9 | 17:34:03.6 | -0.0 | muri 9.69 [+0.41,+0.63] | muri 9.33 F1 | k_manubrio +0.112 (R 9 m dx) | allerta B1 | muri 9.7 m sul bordo dx, lontano (9.7 m > 1,5 x 1.0): niente sterzo | - | 0° (nessuno, -) | niente (B1) | +0.0 A, +0 erpm | +7.1° | +0.5°/s | - |
| 460.2 | 17:34:03.9 | 0.1 | muri 9.34 [+0.04,+0.58] | muri 9.29 F1 | k_manubrio +0.110 (R 9 m dx); k nel motivo +0.08 | allerta B3 | muri 9.3 m davanti ma si sta curvando (k +0.08) | - | 0° (nessuno, -) | niente (B3) | +0.0 A, +4 erpm | +6.9° | +1.5°/s | - |
| 460.4 | 17:34:04.1 | 0.5 | - | muri 10.11 F1; muri 13.66 F10 | k_manubrio +0.074 (R 13 m dx) | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +137 erpm | +4.7° | +0.7°/s | - |
| 460.7 | 17:34:04.3 | 1.5 | - | muri 13.57 F1 | k_manubrio +0.042 (R 24 m dx) | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +130 erpm | +2.6° | +0.1°/s | - |
| 460.9 | 17:34:04.5 | 3.3 | - | muri 9.36 F1 | k_manubrio +0.109 (R 9 m dx); k_vera +0.079 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -124 erpm | +6.9° | +4.2°/s | - |
| 461.1 | 17:34:04.8 | 4.7 | - | - | k_manubrio +0.120 (R 8 m dx); k_vera +0.086 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -43 erpm | +7.5° | +6.4°/s | - |
| 461.4 | 17:34:05.1 | 5.3 | muri 11.22 [-0.56,-0.16] | - | k_manubrio +0.096 (R 10 m dx); k_vera +0.094; k nel motivo +0.07 | allerta B3 | muri 11.2 m davanti ma si sta curvando (k +0.07) | - | 0° (nessuno, -) | niente (B3) | +0.0 A, +33 erpm | +6.0° | +7.9°/s | - |
| 461.7 | 17:34:05.3 | 5.4 | - | - | k_manubrio +0.072 (R 14 m dx); k_vera +0.021 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +97 erpm | +4.5° | +1.8°/s | - |
| 461.9 | 17:34:05.6 | 6.4 | - | muri 13.19 F1 | k_manubrio -0.031 (R 32 m sx); k_vera -0.033 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +200 erpm | -2.0° | -3.4°/s | - |
| 462.3 | 17:34:05.9 | 6.8 | - | - | k_manubrio +0.021 (R 47 m dx); k_vera -0.014 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -62 erpm | +1.3° | -1.5°/s | - |
| 462.5 | 17:34:06.1 | 6.8 | muri 13.21 [+0.08,+0.41] | - | k_manubrio +0.021 (R 48 m dx); k_vera +0.001 | allerta A1 | muri 13.2 m lontano | - | 0° (nessuno, -) | niente (A1) | +0.0 A, -20 erpm | +1.3° | +0.1°/s | - |
| 462.8 | 17:34:06.5 | 7.8 | - | - | k_manubrio +0.015 (R 68 m dx); k_vera -0.004 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, +0 erpm | +0.9° | -0.5°/s | - |
| 463.1 | 17:34:06.7 | 7.8 | - | - | k_manubrio ~0 (dritto); k_vera -0.005 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +27 erpm | +0.4° | -0.6°/s | - |
| 463.3 | 17:34:06.9 | 7.6 | - | - | k_manubrio ~0 (dritto); k_vera -0.021 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, +2 erpm | +0.6° | -2.5°/s | - |
| 463.5 | 17:34:07.1 | 7.4 | - | muri 4.09 F10; muri 12.08 F10 | k_manubrio ~0 (dritto); k_vera -0.015 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -3 erpm | +0.6° | -1.7°/s | - |
| 463.7 | 17:34:07.4 | 7.4 | - | muri 3.96 F10; ringhiera 4.1 F10; muri 5.08 F10 | k_manubrio +0.013 (R 80 m dx); k_vera -0.018 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -15 erpm | +0.8° | -2.1°/s | - |
| 464.0 | 17:34:07.7 | 7.3 | muri 3.44 [-2.01,-1.30] | muri 2.53 F10; muri 2.85 F10; muri 2.88 F10 | k_manubrio +0.014 (R 70 m dx); k_vera -0.009 | niente - | libero | - | 0° (nessuno, -) | niente (-) | +0.0 A, -9 erpm | +0.9° | -1.1°/s | - |
| 464.3 | 17:34:07.9 | 6.7 | muri 5.18 [+0.80,+0.82]; muri 8.84 [-1.37,-1.29] | muri 2.0 F10; muri 2.12 F10; muri 2.47 F10 | k_manubrio +0.029 (R 34 m dx); k_vera -0.001 | niente - | libero | (stessa del fotogramma prima) | 0° (nessuno, -) | niente (-) | +0.0 A, -38 erpm | +1.8° | -0.1°/s | frena 1.03 m/s² |
| 464.6 | 17:34:08.3 | 5.1 | muri 1.86 [-2.11,-0.71]; muri 2.0 [+0.69,+1.74]; muri 3.52 [+0.66,+1.78]; muri 4.25 [+1.15,+1.75] | edifici 5.26 F10; muri 6.49 F10 | k_manubrio +0.042 (R 24 m dx); k_vera +0.010; k nel motivo +0.03 | allerta B3 | muri 8.1 m davanti ma si sta curvando (k +0.03) | - | 0° (nessuno, -) | niente (B3) | +0.0 A, -15 erpm | +2.7° | +0.8°/s | frena 1.61 m/s² |


## Trovato in piu' (da verificare col capo prima di cambiare)
**La curvatura per Asmile e' «non valida» per tutto il giro.** Nel registro c'e' una sola riga `asmile_v1_curvatura` (813,1 s: «valida: false,
ferma da -0,38 s»), e la regola scrive una riga a ogni cambio: quindi non e' mai tornata valida. Causa nel codice
(`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/asmile_v1_ombra.py:212`): `ok = 0.0 <= t - t_k_ok <= 0.5`, con t = ora del FOTOGRAMMA e t_k_ok =
ultima riga del hub. Il fotogramma arriva alla decisione 0,17-0,60 s dopo (mediana 0,31 s), quindi t - t_k_ok e' quasi sempre NEGATIVO e la
curvatura risulta «ferma» anche quando e' fresca. Effetto: le regole che guardano `k_manca` (D077.5) prendono la strada «curvatura mancante»
(7 decisioni col testo D077.5 in questo giro: V1, B3V, O1, B3 -> frena dolce) e `giusta()` dosa la frenata senza k (`pi/autonomous/proposte/asmile_v1_2_16/training/virtuale/guida_v1212.py:1499`). Sui 3 dubbi
non e' la causa delle frenate mancate (porterebbe a frenare di piu'), ma va corretto (confronto con |t - t_k_ok|) con un test che fallisce senza.
Successo anche nei giri delle 16:26 (3 righe, valida una volta sola) e delle 17:08 (1 riga).
