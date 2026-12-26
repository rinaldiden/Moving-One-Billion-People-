# Verifica delle correzioni di sterzo — proposta del capo (26/12/2026, richiesta R081)

Richiesta di Daniele (testuale): «per le correzioni di sterzo dobbiamo creare un sistema di verifica che controlli se le correzioni
scelte ed effettuate sono corrette, e se il comando è stato dato correttamente, per allontanarsi o in linea con le altre correzioni
scelte. Passa agli agenti di /asmile-capo e vediamo cosa propongono.»

SOLO PROPOSTA: niente Pi, niente deploy, niente sorgente_v131, niente motore. Entra nella **v1.3.2** (la 1.3.1 è chiusa).
Agenti: asmile-monitor (strato A), asmile-actuator-modeler (domanda 2), asmile-vtest-scorer (strato B); contro-agente asmile-capo-critico.
Prove e script (solo log, sola lettura): `agents/prove/verifica_sterzo_20261226/` (`vota.py` domanda 2, `strato_b.py` + `test_verifica_sterzo.py`
domande 1 e 3, `an1-6.py` strato A). Giri usati: 22/12 16:00 (v1.2.12, muretto), 24/12 17:26 (giro buono), 26/12 15:42 (v1.3.0, IMU muta).

## Piano del giro (capo)
1. Riuso: righe `sterzo_scelta` / `sterzo_attuazione` già nel log, riga st R079 della 1.3.1, controllo D059 «verso sbagliato» già a bordo, giro_chiuso_sterzo.py.
2. Tre domande per ogni correzione, tre agenti in parallelo (indipendenti), poi contro-agente.
3. Niente soglie inventate: ogni soglia è un percentile di un giro dichiarato; dove i dati non separano il giro cattivo dal buono si REGISTRA e basta.

## Scoperta che vale per tutti: due scale dell'encoder sterzo (non è un errore di calib)
- CSV hub `enc_steer_raw` = AMT22 grezzo, 45,5 passi/grado, centro **10475** (zeri 24/12 13:15).
- Log sterzo `pos/target` = scala interna dello sterzo, 102,4 passi/grado, centro nominale **8192**.
- Legame misurato: `pos = 8192 + 2,24 × (raw − 10475)` (r = 0,9998 su 67 attuazioni, monitor e modeler indipendenti).
- `gradi_fatti` ha segno dell'encoder (+ = DX), non del lato: per questo fatti/chiesti mediano −0,17; nel verso del lato è +0,66.
- Il 22/12 il centro era 9223 e l'encoder saliva verso **SX**: un numero fisso (10475) dà verdetti sbagliati sui giri prima del 24/12.
- Lo strato B nella prima stesura confrontava `raw` con 8192 e ha creduto la calib sbagliata: corretto qui. **Regola: la verifica legge la calib
  dal log del giro (riga `sterzo_calib`), con `raw_centro`, `cont_per_grado` e `sale_verso` scritti lì (campi nuovi, v1.3.2).** Test: verificatore
  con 10475 fisso sul 22/12 deve dare verso sbagliato in massa (rosso), con la calib del log no.

## Strato A — a bordo, in ombra (registra; suona solo dove i dati separano), v1.3.2
Tutto a fine attuazione (~1 ogni 15 s), niente nel ciclo a 400 Hz: < 0,1 ms; scrittura solo come campi in più nelle righe già scritte dallo
scrittore ad anello della riga st (D030, ~+100 byte per attuazione su 65-70 MB/ora).

| domanda | cosa misura (campo nuovo) | criterio dai dati | suona? |
|---|---|---|---|
| 1 SCELTA | `marg_sx`, `marg_dx` numerici in `sterzo_scelta` (oggi solo nel testo del motivo); verso = lato col margine maggiore | l'oggetto più vicino NON separa (contrari 1/48 il 26/12, 4/45 il 24/12 buono, 2/27 il 22/12): soglia dopo il primo giro coi margini numerici | no (solo riga) |
| 2 ESEGUITA | `gradi_verso` (+ se il manubrio è andato dal lato chiesto), `t_primo_mov_ms` (primo 0,5° nel verso giusto, encoder a 400 Hz), `v_pre` (manubrio già in moto prima del comando) | primo movimento p50 152 ms, p95 443 ms (26/12): solo registrato. TETTO_35A due volte entro 60 s: 3 (22/12), 0 (24/12), 2 (26/12) | sì: 2° TETTO_35A in 60 s, suono nuovo distinto dai bip (D081); 26/12 = +2 suoni |
| 3 COERENZA | `pingpong_n` in `sterzo_scelta`: serie A-B-A con inversioni entro 3 s | 8 (22/12), 0 (24/12), 0 (26/12) | sì: al 3° comando della serie (registrato, il decisore NON viene toccato in ombra) |
| 3 COERENZA | `muso_10s` da encoder sterzo + ruota (psi' = v·tan(0,55·g)/1,15, D091) | NON separa: max 46° / 76° (buono) / 46°; il «55-60°» del 22/12 non si riproduce dai dati sul Mac | no (solo riga) |
| D076 | `k_ok` / curvatura valida in `sterzo_scelta` (se IMU muta: segnala una volta per episodio, non molla) | 26/12: scatta alla prima sterzata | già coperto da C2/C3 1.3.1; qui solo il campo |

Il monitor proponeva anche «il decisore non ripete quel lato per 3 s» dopo un ping-pong: **tolto dal capo** (è un azionamento, non ombra; se serve
torna come proposta al comparto 7 regole con test suo).

Test strato A (sul rigioco dei log, mock prima della firma): 22/12 → ping-pong ≥ 1 e TETTO doppio ≥ 1 (rosso); 26/12 → `k_ok` falso alla prima
sterzata e TETTO doppio 2 (rosso); 24/12 → 0 e 0 (verde). Costo ~5 ore di Mac (campi 2 h, rigioco 3 giri 2 h, resto 1 h).

## Domanda 2 in dettaglio — «il comando è stato dato ed eseguito giusto» (asmile-actuator-modeler)
Modello atteso: tempo morto 40 ms (p95 ritardo comando→VESC 39 ms), 20°/s, 60°/s², gioco 4°: 10° entro 0,87 s, 20° entro 1,37 s (ottimista:
fatto/atteso mediano 0,63-0,74, perciò le soglie vengono dai dati).

| voto | criterio | soglia (24/12 + 26/12) |
|---|---|---|
| CORTO | fatto/atteso | < 0,29 (p5 di 94 azioni normali) |
| LENTO | durata / tempo atteso | > 2,8 (p95 di 39 arrivate) |
| CONTRO DANIELE | corrente alta e manubrio fermo, o TETTO_35A | > 31 A (p90 col manubrio in moto) con < 1,5° fatti |
| VERSO SBAGLIATO | singola: > 4° dalla parte opposta; giro: > 25% delle azioni pulite contrarie | gioco 4° (D059) |

Voti: 22/12 OK 30 / CONTRO 5 / LENTO 4 / CORTO 2 (su 41); 24/12 OK 45 / CORTO 8 / CONTRO 1 / LENTO 1 (55); 26/12 OK 56 / CORTO 5 / CONTRO 5 /
VERSO 1 (67). Segno sano: correlazione encoder↔giri motore −0,975 su 66 attuazioni.
I 5 «contrari» del 26/12 spiegati uno per uno: nessun segno invertito; 4 su 5 col manubrio già in moto contrario prima del comando (mano di
Daniele o ritorno al centro), 1 Daniele che tiene (17 A, manubrio fermo 0,7 s). Proposta (al comparto esecutori, con ok di Daniele): il D059
tenga conto di `v_pre` per non fermare in 34 ms una correzione buona (#33).
Test (`vota.py`): 26/12 vero = OK (2% contrarie); 26/12 coi segni invertiti apposta = VERSO SBAGLIATO 98% (rosso); 23/12 sera AMT22 invertito
vero = rosso (solo 3 azioni: prova debole, dichiarata). Il caso del 19/12 non è stato trovato nei log sul Mac. Costo 1,5 h + 1 h con l'hub.

## Strato B — sul Mac dopo ogni giro (asmile-vtest-scorer), skill asmile-capo §6 dopo lo scarico, prima dei dubbi del maestro
Per ogni sterzata: muri visti da Asmile (asmile_v1, 1-4 m) prima e 0,4-2 s dopo. Riferimento = margine con cui Daniele passa senza correzione
(frame in moto a > 3 s da ogni correzione: p10/p50 22/12 −0,05/0,17; 24/12 0,03/0,39; 26/12 0,09/0,26 m). Niente gradi fissi (D091): il
bisogno = p50 − margine di partenza.

| voto | criterio |
|---|---|
| VERSO SBAGLIATO | lato verso il muro più vicino (ostacolo davanti: conta il suo centro), senza mani contro |
| NON SERVIVA | margine prima già sopra il p50 di Daniele e niente davanti |
| TROPPA | lato opposto sotto il p10, o spostamento > 1,5 × bisogno + 0,15 m (D082.4) |
| POCA | margine dopo sotto il p10 e cresciuto meno di metà del bisogno |
| CONTRADDICE LA VICINA | correzione vicina a lato opposto entro 3 s (da sola NON separa: 21/16/19) |
| GIUSTA / NON VALUTABILE | il resto / muri non visti |
| (voto 2) | colonna dal modeler: OK / CORTO / LENTO / CONTRO DANIELE / VERSO |

Conteggi: 22/12 GIUSTA 4, TROPPA 2, NON SERVIVA 8, VERSO 3, serie ping-pong 7; 24/12 GIUSTA 15, TROPPA 6, VERSO 1, ping-pong 1;
26/12 GIUSTA 12, TROPPA 8, NON SERVIVA 10, VERSO 6, ping-pong 1.
Cancello del giro (`test_verifica_sterzo.py`, 12 s, VERDE oggi): rosso se ≥ 3 serie di ping-pong, o curvatura non valida con sterzate in
corso, o ≥ 1 verso sbagliato senza mani contro, o < 25% giuste fra le valutabili. 22/12 FALLISCE (7 ping-pong, 2 versi, 4/39); 24/12 PASSA;
26/12 FALLISCE (giroscopio 0% con 67 sterzate, 3 versi, 12/55).
Correzione del capo (D091): il cancello deve guardare la **curvatura valida (`k_ok`)**, non il giroscopio; dalla 1.3.1 la curva viene da
encoder sterzo + ruota e un giro a IMU muta con k valida non deve fallire per questo. Sui giri vecchi (senza `k_ok`) resta il giroscopio.
Dubbi a Daniele (max 5, uno ogni 10 s, peso verso 5, troppa 3, contraddice/poca 2, non serviva 1, +2 mani contro, +1 ostacolo davanti):
`strato_b.py --dubbi`; la clip di 10 s la fa il maestro. 26/12, il peggiore: V1 dx 12° a 4 km/h (verso sbagliato).
Costo: ~1 minuto di Mac per giro; ~3 h per portarlo da prova a strumento del dopo-giro (calib dal log, `k_ok`, colonna voto 2).

## Limiti dichiarati (NON VERIFICATO)
- Le soglie dello strato B sono tarate sul solo giro buono 24/12 17:26, che è anche quello che deve passare: rischio di soglie fatte su
  misura. Vanno ritarate al prossimo giro buono (TIENI IL BUONO: si tiene il voto, si ritocca solo la soglia).
- 24/12 17:26: hub con un buco 17:12-18:13 (niente muso né giroscopio); 22/12: niente CSV hub sul Mac (solo campi del log).
- Il muso 55-60° del 22/12 non si riproduce (giro_chiuso_sterzo.py oggi dà 26,5° max): sul muso non c'è soglia.
- D043 «perché X / perché non Y»: oggi solo schema + campo `perche_no`; il voto lo userà quando il decisore v2 scriverà le ragioni.

## Domande per Daniele (max 3)
1. Strato A: va bene che suoni SOLO in due casi (2° «manubrio contro» in 60 s e ping-pong al 3° comando), con un suono nuovo diverso dai bip
   dello sterzo? Sul 26/12 sarebbero 2 suoni in più (26/12) e circa 8-11 sul 22/12.
2. Le «mani contro» (corrente ≥ 18 A) sono il 45-50% delle sterzate su tutti i giri: quando contrasti il manubrio vuol dire sempre «non
   volevo questa correzione»? Se sì diventa un voto «sbagliata per Daniele» e vale più di tutti gli altri.
3. Il D059 ferma la correzione se il manubrio va dalla parte opposta oltre 4°: va bene che dalla 1.3.2 non conti il movimento che il
   manubrio aveva già prima del comando (#33 del 26/12 fermata in 34 ms)? Tocca l'esecutore dello sterzo: serve il tuo sì.

## Verdetto del contro-agente (asmile-capo-critico, 26/12): PASSA PARZIALE
Rifatti: `test_verifica_sterzo.py` (22/12 e 26/12 falliscono per i motivi dichiarati, 24/12 passa) e `vota.py` (26/12 vero OK 56/67; segni
invertiti apposta VERSO SBAGLIATO 98%). Il fit pos/raw non rifatto dal critico: rifatto dal capo sul CSV hub, 67 attuazioni, pendenza 2,244,
raw 10475 -> pos 8192, r = 0,9992 (confermato).
TIENI: calib letta dal log del giro, voti del modeler, cancello B su `k_ok`, strato A in ombra, max 5 dubbi, limiti dichiarati.
CORREGGI prima della 1.3.2:
1. Soglie circolari: `vota.py` taglia su 24/12 + 26/12 (il p5 «azioni normali» include il giro cattivo) e prova sugli stessi giri; lo strato B
   taglia sul 24/12 che deve passare. Si ritarano sul prossimo giro buono, il 22/12 resta fuori dalla taratura.
2. Il test sul 23/12 (AMT22 invertito, 3 azioni tutte CORTO) NON prova il rilevatore di verso: NON VERIFICATO finché non c'è un caso con >= 10 azioni.
3. I due suoni nuovi dello strato A: prova sul mock che non tocchino l'I2C (cicalino 19/12) né il ciclo a 400 Hz, e prova D030 con/senza carico < 1 ms.
4. D059 con `v_pre`: solo col sì di Daniele (domanda 3) e un test suo; non entra di default nella 1.3.2.
