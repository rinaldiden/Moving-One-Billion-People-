# Cercatore di cose nuove v1 — taratura sul giro 21/12 10:03

Costruito il 21/12/2026 dal progetto della Fonderia (`fonderia/cercatore_20261221/`: BRIEF, aiengineer, aiinformationarchitect).
Richiesta di Daniele: trovare tutti i segmenti nuovi, tralasciare quelli che Asmile riconosce già molto bene, segnare quelli
riconosciuti bene ma non benissimo.

## Come funziona (versione 1)
- `cercatore.py <sessione>`: legge le maschere del maestro (`_seg_auto/<sess>/cn_left`), Asmile in uso (rete di bordo s4m int8,
  dalla cache della testa cordoli; se manca la fa `cordoli_estrai.py`, lavoro leggero), il registro di bordo (`_asmile_bordo`,
  sessione trovata dal record `sessione`), la velocità SOLO dall'encoder ruota (`velocita_ruota.py`; il file sensori si aggancia
  per t_ms + colonna wall dell'ultima riga, come `maestro_auto.sensori_sessione`, MAI per nome/data: dopo un avvio l'orologio di
  #001 è finto e i file si chiamano `sensors_20261030_1800xx_*.csv`), i vocali se ci sono. Tempi dei fotogrammi da `tempi_video.py`.
- Rilevatori, in ordine:
  - **S** — oggetto DENTRO il corridoio a < 2,5 m ma decisione `libero` (costo zero, dal registro);
  - **S2** — Asmile frena su una cosa che per il maestro è PIATTA (strisce, segnaletica); su strada libera è una "frenata
    fantasma" (P3, non è un segmento nuovo);
  - **N-asmile / R** — accordo Asmile/maestro per CLASSE x ZONA (Z1 corridoio 0-6 m, Z2 corridoio 6-15 m, Z3 lati entro 3,65 m,
    Z4 resto) con classi equivalenti (edifici=muri=vetrine/porte; strada=strisce=linee=segnaletica=tombino; recinzione=ringhiera=
    cancello). Stato della cella con il limite basso di Wilson: `molto_bene` (si tralascia), `bene_non_benissimo` (si segna),
    `poco` (nuovo per Asmile), `pochi_dati`;
  - **NB** — blocco alto sopra il piano nel corridoio che nessuna classe del maestro copre (solo dove la camera del maestro vede);
  - **NS** — superficie piatta con aspetto diverso dal solito (v1 grezza: luminosità e trama; sulla strada è spenta).
- Uscite: `asmile-loggers/_cercatore/<sess>/` (elenco.jsonl, celle.json, immagini INTERE maestro|Asmile con la maschera, RAPPORTO
  con le immagini: mai su git); `catalogo_segmenti.jsonl` (una riga per segmento, stati, misure, prove = sessione+fotogramma+secondo,
  storia solo in aggiunta); `rapporti/RAPPORTO_<sess>.md`; `validate.py` controlla il catalogo; soglie SOLO in `soglie.json`.
- In `maestro_auto.py` il passo `cercatore` sostituisce `cose_nuove_1hz` (dopo la segmentazione; se fallisce non rende la
  sessione parziale). Con `--arretrati 3` (default) recupera anche le sessioni segmentate negli ultimi 3 giorni che non ha ancora
  visto (al massimo 2 per volta).
- Costo misurato: 33-38 s per il giro da 22 min (1151 fotogrammi del maestro, 56 280 segmenti), una sola CPU-ish, niente GPU.

## Gruppi e priorità (correzione 21/12 sera)
- Un rappresentante per gruppo: stesso ASPETTO (tipo, gruppo di classe, zona) e stesso LUOGO (entro 25 m di ruota, integrale della
  velocità dall'encoder; senza ruota 20 s). Gli altri passaggi restano nel rappresentante (`altri_t_s`, `gruppo_n`).
- In P1 resta solo il gruppo più grave di ogni aspetto, se dura >= 3 fotogrammi, e al massimo 5 aspetti di segmenti
  (persone, cordolo, gradino, paletto, barriera prima). S senza niente di alto per il maestro (che guardava) scende a P2;
  S2 su vernice che non è una zebra scende a P2. Zebra = >= 2 bande SAM 3 "road marking" larghe e basse (w >= 3 h).
- 10:03: 434 -> 343 righe, **P1 da 127 a 14** (S 5, S2 strisce 2, blocchi 2, segmenti 5). I 5 dubbi: albero 387 s, strisce 883 s,
  blocco senza classe 37 s, cordolo 618 s, auto chiamata "prato" 945 s.

## Banco: cosa trova sul 10:03 (session_20261221_100308)

| voce richiesta | trovata? | come | numeri |
|---|---|---|---|
| albero dritto davanti ~386 s | **SÌ**, dubbio n. 1 | S, P1 | 387,1 s: "ostacolo" dentro a 0,62 m, v 3,7 m/s nei 3 s prima, decisione `libero`; il maestro lì vede "alberi" |
| strisce dove Asmile si è fermata | **SÌ**, dubbio n. 2 | S2, P1 "STRISCE PEDONALI" | 882,9 s e 1046,9 s: Asmile frena (emergenza) a 2,5 e 3,5 m su strisce pedonali (bande SAM 3), piatte (0% alte). La canalina con griglia a 1284,5 s non è più presa per strisce (P2) |
| cordolini del parchetto 430-660 s | **SÌ** | N-asmile (cella cordolo `poco`) | 28 episodi nel tratto, 11 in P1 (Z1); es. 618 s bordo dell'aiuola: maestro "cordolo", Asmile "strada" (accordo 0%) |
| viale sterrato chiamato "marciapiede" | **SÌ** | N-asmile (cella marciapiede Z1 `poco`: n 620, ok 16) | 12 episodi Z1 nel parchetto; il più lungo a 597 s (33 fotogrammi): maestro "marciapiede", Asmile "strada" |
| semaforo | **SÌ** (debole) | N-asmile, P3 | 2 episodi (lontano, Z4): Asmile lo chiama palo/edifici/alberi; dopo il filtro dei frammenti piccoli (< 400 px) restano solo i più grandi |

## Banco: cosa NON ripropone

| classe | risultato |
|---|---|
| strada | cella Z1 **molto_bene** (n 1032, ok 980, Wilson 0,935), Z2 molto_bene (0,942): **0 segmenti nuovi**. 23 righe S2 in P3 sono frenate fantasma di Asmile su strada libera, marcate `segmento_nuovo: false` (problema di oggetti/regole, non di segmentazione) |
| cielo | 0 righe (cella Z4, P4) |
| edifici / muri | 0 righe come segmento; 3 righe S P1 (41, 108, 1344 s) dove Asmile aveva un muro DENTRO il corridoio a < 2 m e ha detto `libero` (sono contraddizioni di Asmile, non classi nuove) |
| auto parcheggiate | quelle riconosciute non tornano (accordo ≥ 0,7 tralasciato; fuori dal corridoio solo se Asmile sbaglia più del 70%). Restano 22 righe auto/veicolo dove Asmile sbaglia davvero (es. 945 s auto chiamata "prato") |

Il test `test_cercatore.py` fallisce se l'albero del 10:03 non viene trovato (provato: con la soglia S a 0,3 m fallisce) o se la
strada torna come segmento nuovo, o se cielo/edifici/muri tornano in P1/P2.

## Celle del 10:03 (numeri veri, Asmile s4m in uso sha 0d3954fcb59ece2d)
- **molto_bene** (4 celle): strada Z1, strada Z2, porta Z4, strisce Z3.
- **bene_non_benissimo** (45): edifici Z3/Z4 (Wilson 0,75), auto Z1-Z4 (0,75-0,82), cielo Z4 (0,69), segnaletica orizzontale (0,73-0,82),
  strisce Z1 (0,87), persona Z2/Z3 (0,55-0,59), ringhiera Z3 (0,73) ...
- **poco** (122): alberi (Z1: n 126, ok 14), marciapiede (tutte le zone, Z1 Wilson 0,016), cordolo (Z3 0,39, Z4 0,23), palo, recinzione,
  buca, lampione ...
Sono la fotografia vera: a livello di segmento quasi niente è "molto bene" (come già misurato dall'aiengineer per pixel).

## Altre sessioni (stasera)
- 19/12 18:04: 411 fotogrammi del maestro, 92 righe (P1 6), 11 s.
- 21/12 11:34, 16:55, 17:01: il maestro non le ha ancora segmentate (in corso). Velocità dall'encoder trovata (sensori a data finta
  agganciati per t_ms + wall: 34 851, 16 090, 20 556 righe). Per ora solo il registro di bordo: 7, 3, 2 righe. Si rifanno da sole:
  16:55 e 17:01 dentro `maestro_auto` (passo cercatore), 11:34 (iniziata col codice vecchio) come arretrato al passo della sessione dopo.

## Cosa manca (v2)
- Il luogo è solo "metri di ruota vicini nello stesso giro": manca il luogo fra giri diversi (GPS) e la storia delle celle su più giri.
- Stabilità nel tempo (`S` dell'aiengineer), conferma geometrica dei bordi (cordoli_geo) e N-superficie vera (tratti della rete) non ci sono.
- Le immagini sono nella camera di Asmile (grigio 512x288 ingrandito); i mini-video 3 s prima/dopo non ci sono ancora.
- Il catalogo non è ancora collegato a `classi_nuove.jsonl` (migrazione), alle decisioni di Daniele né al registro delle situazioni.
