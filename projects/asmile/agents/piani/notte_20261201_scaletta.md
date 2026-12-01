# Notte 01→02/12 — scaletta unica (sessione moving-one-billion-people-1d)

Daniele 01/12 ~23:50: lavoro tutta notte in autonomia, i miei agenti ragionano e controllano, **push a ogni step**,
lista decisioni su Telegram alla partenza, correzioni via Doppio. **avoid_collision entra nel modello piccolino**
(e dopo ci entrerà altro). Domattina Daniele esce a provare il modello piccolino sul Pi.
Riprende e sostituisce `notte_20261201.md` (capo, fermato da Daniele dopo gli step 0-1, ripresi qui: 35ceca2d).

## Da dove parto (prova su #001 stasera, ventola montata)
- camere+modello+avoid 10 min: max 60,9 °C (ventola 4000 giri), 5V min 4,85 V, picco 8,6 W, nessun throttling
- modello piccolino: 90 ms da solo (11 fps) → 150 ms (6,7 fps) con avoid accanto: si rubano la CPU
- avoid: 3,4 decisioni/s, calcolo 0,11 s, **ritardo immagine 0,49 s** (rilegge gli h264; camere dirette: destra muta)
- freno: rotto dalla ventola (pwmchip0), corretto e persistente (cde8970b), provato dopo riavvio
- overlay root: al riavvio si sono persi avoid, OpenCV, registratore --inline, /run/asmile → oggi niente è installato per bene
- modello round2: persona 0,25, linea_stop 0,14, strisce 0,09, animale 0,04; ostacolo 0,91, veicolo 0,88

## Scaletta (in ordine; ogni step: prova di fine step → commit → push → riga nel registro decisioni)
| # | step | prova di fine step | rischio |
|---|---|---|---|
| A | **#001 pronto per il giro di domani, tutto in OMBRA**: servizio `seg_ombra` (modello piccolino sulle camere vere, 2-3 Hz, core 2-3, registra classi/ostacoli nel corridoio) + avoid in ombra installato per bene (codice in root-ro, venv /data, /run/asmile al boot) + registratore `--inline --flush` + fix health_logger. Freno/limiter: VALIDA 25/11 + fix PWM, **non toccati**. Prima: audit asmile-sicurezza. | dopo riavvio... NO riavvio: verifica file live = root-ro (md5), servizi partono con un ciclo dell'interruttore di Daniele al mattino; prova 5 min a banco stanotte se #001 resta acceso | CPU/5V: misurati stasera ok; se 5V < 4,8 V seg_ombra scende a 1 Hz |
| B | **Policy deterministica** (stati+regole, 18 test verdi) → **banco virtuale a ciclo chiuso** (scenari visti + inventati) → **rigioco sui registri veri** (30/11 + stasera) → **dopo_il_giro.sh** | rapporto: 0 urti nel banco, fermate e oscillazioni di stato contate; rigioco: dove avrebbe frenato rispetto ad avoid | solo Mac, niente Pi |
| C | **avoid dentro il modello piccolino**: testa DISTANZA su DDRNet-23-slim (stessa spina, +1 testa), etichette distanza dalla stereo SGBM di #001 sui frame del dataset corridoio (CPU, stesso ritaglio), perdita mascherata sui pixel validi; in più per la segmentazione OHEM + Dice sulle classi critiche (piano Daniele §1) | seg non peggiora (confronta.py, test fisso); errore distanza nel corridoio vs SGBM su frame mai visti; ONNX INT8; ms sul Pi (prova a parte in /data/seg) | MPS insieme al maestro SAM 3: batch piccolo, sorveglianza RAM; un SAM 3 alla volta resta |
| D | **Mock camere #001** (render stereo con la calib VALIDATA) + 200 frame sintetici | depth SGBM sul sintetico ≈ vera | basso; il mix nel training solo dopo che Daniele vede i frame |
| E | Rapporto del mattino (cosa è pronto per il giro, numeri, cosa firmare) + decisioni nel registro + Telegram | | |

## Revisione dopo i controlli (asmile-capo-critico VETO correggibile, asmile-ricercatore)
Ordine nuovo: **0** disco+git, round2 CONGELATO come modello del giro (fallback sicuro) → **A** come `avvia_giro.sh`
unico e idempotente in /data (venv, /run/asmile, seg_ombra, avoid in ombra) provato a banco 10 min con TUTTO acceso
(temp, 5V min, fps, ritardo avoid) + persistenza in root-ro dopo audit asmile-sicurezza → **C** con gate: (a) solo frame di
#001 per la distanza (calib per unità, logger mascherati), (b) errore anche sui punti col metro (agents/prove/foto_metro_*),
non solo vs SGBM, zone SGBM inaffidabili mascherate, (c) una variabile alla volta: prima testa distanza in stop-gradient
(seg identica), poi OHEM, poi Dice; confronta.py con ostacolo/veicolo/persona che non scendono, (d) ritardo camera→decisione
misurato, (e) tetto disco 3 GB → **B ridotto**: rigioco policy sui registri veri + dopo_il_giro.sh (il banco a 20 scenari
c'è già) → **D** mock camere (chiesto da Daniele, ultimo) → **E** rapporto con fallback dichiarato.
Testa distanza (ricercatore): SegHead(128,64,1) su x+x_ a 1/8, predice profondità inversa q=1/z, berHu su q mascherata
(SGBM valido L-R, 0,5-15 m, niente cielo/muri lisci), fase A stop-gradient, stima +3-6 ms sul Pi (da misurare).
Git: solo file per percorso, mai add -A (agents/prove ha foto/video non tracciati).

## Cosa NO stanotte
- nessun cambio a freno, limiter, master, soglie: niente comanda (tutto `comanda=false`), ombra ovunque
- nessun riavvio del Pi; servizi nuovi partono al prossimo ciclo dell'interruttore o li lancio a mano
- niente sterzo comandato; il sintetico NON entra nel training del modello in uso senza l'ok di Daniele
- niente secondo SAM 3 sul Mac (coda maestro + aggiorna_modello già in fila); disco Mac 8-9 GB: niente file grossi

## Controlli
- A passa da asmile-sicurezza (linee rosse) prima del deploy; B/C da asmile-capo-critico e asmile-regressione
- correzioni di Daniele dal Doppio → cambio la scaletta, lo scrivo qui e nel registro
