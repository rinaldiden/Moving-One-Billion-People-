# Catena veloce 14/12 — perché le frenate arrivano tardi e cosa serve per stare sotto 0,2 s dal fotogramma

Daniele 14/12: «alleggeriamo la catena, ho avuto la percezione di frenate in ritardo» e «azionamento max 0,2 s dopo il fotogramma»
(un MASSIMO, non una media). Lavoro di asmile-bordo-snello, 40 minuti. **Nell'albero v1.2.5 non ho cambiato niente**: le vincite
vere toccano l'ordine dentro `guida.passo` e i thread, e in 40 minuti non posso provare che le decisioni restano le stesse.
**Verdetto: non entra nella v1.2.5.** Qui sotto le misure, dove va il tempo e il piano con i guadagni stimati.

## 1. Misure del giro di oggi (registro `giro_20261214_registri/asmile_20261214_142604.jsonl`, 2 297 decisioni)
| ms | p50 | p90 | p99 | p99,9 | max |
|---|---|---|---|---|---|
| fotogramma -> decisione v1.2 scritta (`t_mono - t_ms` di asmile_v1) | 267 | 325 | 359 | 411 | **423** |
| 'totale' = ingresso + controllo sterzo camera + depth | 109 | 124 | 150 | 177 | 193 |
| di cui depth (2 thread, core 2-3) | 106 | 121 | 147 | 179 | 189 |
| regole di Asmile v1.2 (`asmile_v1.ms`) | 64 | 76 | 97 | 116 | 122 |
| resto (camera -> Python, attesa del ciclo, avoid vecchio, registro) | 96 | 138 | 153 | 170 | 180 |
| età della segmentazione usata | 270 | 470 | 600 | 849 | **1 070** |
| segmentazione (1 thread, core 1 condiviso con le camere) | 170 | 203 | 246 | 261 | 275 |
| distanza fra decisioni (s) | 0,2 | 0,3 | 0,4 | 0,7 | 0,8 |
Il tempo dall'età del sensor_hub (`ritardo_s`, p50 140 ms dopo la depth) dice che il fotogramma arriva al ciclo ~30-40 ms dopo lo
scatto: il ritardo è quasi tutto CALCOLO in serie, non consegna della camera.

## 2. Pi 5 in sola lettura (oggi 15:50, master OFF, Asmile spento, 44-60 gradi, throttled 0x0; modelli letti da /data/asmile/modelli, script in /tmp)
| prova (150 inferenze) | p50 | p99 | p99,9 | max |
|---|---|---|---|---|
| depth 2 thread core 2-3, da sola | 69,3 | 73,8 | 75,3 | 75,5 |
| seg 1 thread core 1, da sola | 93,9 | 97,4 | 98,2 | 98,3 |
| depth 2t + seg 1t insieme (come a bordo, senza camere) | 88,2 / 111,0 | 99,6 / 121,3 | 109,1 / 122,3 | 110,5 / 122,3 |
| depth 3 thread core 1-3, da sola | 53,7 | 59,3 | 61,2 | 61,5 |
| seg 2 thread core 2-3, da sola | 61,4 | 66,2 | 67,0 | 67,2 |
| depth 2t + seg 1t su core 0 | 87,4 / 112,0 | 98,7 / 122,5 | 101,6 / 124,8 | 101,7 / 125,1 |
In strada la depth sale da 69 a 106 ms e la seg da 94 a 170: memoria condivisa (+27% già senza camere) + encoder video + Python.

Mac M4 Pro (1-4 thread): depth 13,0 / 8,5 / 7,0 / 6,6 ms; seg 23,3 / 12,9 / 10,0 / 8,1 ms.
Profilo del rigioco sul Mac (200 decisioni del giro di oggi, albero v1.2.3): `guida.passo` 24,7 ms a decisione, di cui il percorso
VECCHIO di avoid (oggetti.misura + moto + Decisore) ~14 ms che gira PRIMA delle regole v1.2 che comandano, regole v1.2 6,7 ms,
policy in ombra 3 ms (dopo la scrittura). Sul Pi (rapporto 9-10x per il Python) il vecchio percorso vale ~55-60 ms per decisione.

## 3. Dove va il tempo (p50, Pi in strada) e perché oggi non si sta sotto 0,2 s
camera -> ciclo ~35 | ingresso + controllo sterzo ~5 | **depth 106** | **avoid vecchio ~58 (non comanda)** | **regole v1.2 64** | scrittura al limiter
= ~267. Tutto IN SERIE su un solo filo; la decisione successiva parte solo dopo, quindi un fotogramma nuovo aspetta fino a un ciclo.

## 4. Piano (in ordine di sicurezza), guadagni stimati sul Pi — NON ancora fatti
| # | cambio | cosa cambia nelle decisioni | guadagno p50 / max stimato | rischio |
|---|---|---|---|---|
| A | in `guida.passo`, quando comanda: regole v1.2 -> richiesta al limiter e sterzo SUBITO; il percorso vecchio di avoid, la policy e il registro DOPO | nessuna se `per_limiter` usa solo livello/v_obiettivo/a_voluta/precarica (da verificare: oggi il messaggio contiene anche i campi del vecchio decisore) | -58 / -70 ms | basso, ma da provare sul rigioco messaggio per messaggio |
| B | pipeline a 2 stadi: la depth del fotogramma N+1 parte mentre le regole lavorano su N (thread suo su core 2-3, regole sul main) | nessuna sulle decisioni del singolo fotogramma; più decisioni al secondo (~8-9/s invece di 4) | -30 / -66 ms (niente attesa del ciclo) | medio: GIL e core, va misurato sul Pi carico |
| C | depth 3 thread (core 1-3) e seg spostata sul core 0 con le camere solo se le camere non perdono fotogrammi | nessuna | -15..-30 ms di depth | medio (camere: `salute` buchi_100ms) |
| D | regole v1.2 in numpy (profilo: asmile_nuovo.fotogramma/misura) | nessuna se vettorizzato uguale | -20..-30 ms | medio |
| E | stereo solo nella fascia del corridoio (ingresso 512x160 invece di 288) | distanza fuori fascia persa (rami/cartelli 0-2 m sopra il corridoio!) | -35..-45% di depth | ALTO: va contro la regola "da terra a 2 m è ostacolo", serve esame del metro |
Con A + B: ~35 + 106 + 64 ≈ 205 ms p50, max ~330 ms (depth max 189 + regole max 122 + 35): **ancora sopra 0,2 s nel caso peggiore**.
Per stare SEMPRE sotto 200 ms (decisione ≤ ~160 + consegna 20-40): depth max ≤ ~70 ms e regole max ≤ ~55 ms. Vuol dire C + D
e una depth più leggera (o la E con l'esame del metro e la fascia alta tenuta a bassa risoluzione). La segmentazione resta in
parallelo: l'età delle classi (p50 270, max 1 070 ms) si accorcia solo dandole più CPU (2 thread = 61 ms da sola).

## 5. Cosa ho NON fatto e perché
- Nessuna modifica all'albero v1.2.3/v1.2.5: ogni cambio deve dare le STESSE decisioni sul giro registrato e qui non l'ho dimostrato.
- Pi: solo misure di inferenza con file in /tmp (niente camere, niente servizi, niente installazioni, nice 19, interrotto se partiva Asmile).
- Misure della catena intera sul Pi con le camere: NON VERIFICATO.

File: script del banco sul Pi ``agents/ricerche/bordo_snello/banco_catena.py` (copiato sul Pi in /tmp/bordo_snello_banco_catena.py) (risultati `/tmp/bordo_snello_banco_catena.json` sul Pi).

## 14/12 16:10 — A e C provati, poi FERMATI da Daniele («chiudi così com'è e deploy»): niente nella v1.2.5, tutto per la v1.2.6
- **A (regole v1.2 e richiesta al limiter PRIMA del vecchio avoid)**: il limiter legge dal messaggio solo t_mono, comanda, livello,
  v_obiettivo, a_voluta, precarica (+ 'd' solo per il suo registro: con A sarebbe vuoto). Rigioco del giro di oggi in modo COMANDA
  (`prova_catena_A.py`, 8 484 decisioni): **richieste al limiter 8 400 = 8 400, 0 diverse; decisioni v1.2 (azione, regola, lato,
  metri) 0 diverse; asmile_comando_freno 447 cambi = 447, asmile_comando_sterzo 522 = 522 identici**. Mac, inizio guida.passo ->
  richiesta al limiter: p50 8,22 -> 0,01 ms, p99,9 28,9 -> 19,1, max 34,3 -> 24,0 (sul Pi ~ x7-9: circa -55..-75 ms).
  Test dell'albero: velocita 18 OK, controllo_sterzo 15 OK, avoid 21 OK, traiettoria 11 OK; falliscono test_corridoio (2) e
  test_sterzo (2) per i file di calibrazione sterzo cambiati oggi (steering_limits 14/12 15:37), non per guida.py.
- **Togliere il vecchio avoid (D024, decisione di Daniele)**: scritto e rigiocato (registro senza le righe stretto/emergenza/frenata/
  pronto/policy; restano asmile_v1, comandi freno/sterzo e 'campione' con ms, eta_classi_s, ritardo_s). Consumatori: rigioca_giro_1412
  e estrai_giro_bordo leggono eta_classi_s dalle righe 'campione' (tenuta); video_asmile_vede.py legge 'oggetti' con 'zona' dalle righe
  del vecchio avoid (perderebbe il riquadro). Confronto decisioni non finito: fermato prima.
- **C (depth a 3 thread)**, Pi in sola lettura con un carico 50/100 Hz sul core 0: oggi (depth 2t c2-3 + seg 1t c1) depth p50 85,6 /
  p99,9 110,0 / max 111,6, seg max 124,1; depth 3t c1-3 + seg c1 **peggio** (depth max 145,2, seg max 175,3); depth 3t + seg su core 0
  depth p50 75,5 / max 106,3 ma seg max 151,5 e il core 0 è quello delle camere. **C non passa.**
- Albero `pi/autonomous/proposte/asmile_v1_2_3/`: guida.py RIMESSO byte per byte com'era prima dei miei cambi (con precarica);
  __main__.py mai toccato (buzzer dell'altro agente intatto). Piano v1.2.6: togliere avoid (D024) con il confronto completo, poi B, D,
  una depth più leggera, E solo con l'esame del metro.
