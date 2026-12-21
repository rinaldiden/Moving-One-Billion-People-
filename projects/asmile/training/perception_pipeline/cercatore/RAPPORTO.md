# Cercatore di cose nuove v1 — taratura sul giro 21/12 10:03

Costruito il 21/12/2026 dal progetto della Fonderia (`fonderia/cercatore_20261221/`: BRIEF, aiengineer, aiinformationarchitect).
Richiesta di Daniele: trovare tutti i segmenti nuovi, tralasciare quelli che Asmile riconosce già molto bene, segnare quelli
riconosciuti bene ma non benissimo.

## Come funziona (versione 1)
- `cercatore.py <sessione>`: legge le maschere del maestro (`_seg_auto/<sess>/cn_left`), Asmile in uso (rete di bordo s4m int8,
  dalla cache della testa cordoli; se manca la fa `cordoli_estrai.py`, lavoro leggero), il registro di bordo (`_asmile_bordo`,
  sessione trovata dal record `sessione`), la velocità SOLO dall'encoder ruota (`velocita_ruota.py`, file sensori dello stesso
  giorno E della stessa accensione del Pi), i vocali se ci sono. Tempi dei fotogrammi da `tempi_video.py`.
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

## Banco: cosa trova sul 10:03 (session_20261221_100308)

| voce richiesta | trovata? | come | numeri |
|---|---|---|---|
| albero dritto davanti ~386 s | **SÌ**, dubbio n. 1 | S, P1 | 387,1 s: "ostacolo" dentro a 0,62 m, v 3,7 m/s nei 3 s prima, decisione `libero`; il maestro lì vede "alberi" |
| strisce dove Asmile si è fermata | **SÌ** | S2, P1 | 882,9 s e 1046,9 s: Asmile frena (emergenza) a 2,5 e 3,5 m su strisce pedonali che il maestro chiama "segnaletica orizzontale", piatte (0% alte). Terzo S2 P1 a 1284,5 s: canalina con griglia sul pavé (non strisce) |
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
- 19/12 18:04: 411 fotogrammi del maestro, 106 candidati (P1 24), 13 s.
- 21/12 11:34, 16:55, 17:01: il maestro non le ha ancora segmentate (in corso) e i sensori di quelle accensioni non sono sul Mac:
  per ora solo il registro di bordo (S/S2: 10, 3, 4 righe, tutte P1 per prudenza perché la velocità non si sa). Si rifanno da sole:
  16:55 e 17:01 dentro `maestro_auto` (passo cercatore), 11:34 (iniziata col codice vecchio) come arretrato al passo della sessione dopo.

## Cosa manca (v2)
- Troppi P1 (127 sul 10:03, la Fonderia chiedeva < 15): sono soprattutto N-asmile in Z1 (cordolo, buca di SAM 3, alberi, marciapiede).
  Serve raggrupparli per luogo/aspetto (una riga per "cosa", non per episodio) e la storia delle celle su più giri.
- Stabilità nel tempo (`S` dell'aiengineer), conferma geometrica dei bordi (cordoli_geo) e N-superficie vera (tratti della rete) non ci sono.
- Le strisce il maestro le chiama "segnaletica orizzontale" (SAM 3 road marking) più che "strisce" (Mask2Former): la domanda a Daniele
  lo dice; i dubbi scelgono una riga per tipo e per classe, quindi fra 882/1046/1284 va su la canalina a 1284 s (più vicina).
- Le immagini sono nella camera di Asmile (grigio 512x288 ingrandito); i mini-video 3 s prima/dopo non ci sono ancora.
- Il catalogo non è ancora collegato a `classi_nuove.jsonl` (migrazione), alle decisioni di Daniele né al registro delle situazioni.
