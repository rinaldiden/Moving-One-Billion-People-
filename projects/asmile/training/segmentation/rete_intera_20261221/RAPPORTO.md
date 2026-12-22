# Rete intera di Asmile riallenata con le etichette nuove — 21/12/2026

Daniele 21/12 ~18:10: «fai partire il maestro con le nuove correzioni a segmentare tutto così stanotte hai spazio per rivedere
la rete di Asmile completa con le nuove etichette. e DEVE uscire NETTAMENTE MIGLIORE di quella che ci gira ora.»
Comparto 1 (segmentazione). Solo Mac: niente Pi, niente deploy.

**ESITO (21/12 22:03): NON candidata, nessuno dei due semi. Asmile in uso resta. Il cordolo nel parchetto sale appena (somiglianza al maestro 0,54 → 0,56, serviva 0,75) e gli ostacoli inventati davanti aumentano.**

## Perché la rete intera e non una testa
Il secondo giro della testa cordoli (`../testa_cordoli/RAPPORTO.md`) ha misurato il TETTO di una testa sopra Asmile congelato:
somiglianza al maestro 0,60 nel parchetto, contro 0,89 del maestro. Per vedere la fascia del cordolo come il maestro bisogna
riallenare la rete.

## Criterio "nettamente migliore" (scritto PRIMA degli esami, in `giudica.py`; se non passa NON è candidata)
- **C1 cordolo nel parchetto**: somiglianza al maestro >= 0,75 (in uso 0,54); pezzi visti >= 0,60 (in uso 0,50); cordoli
  inventati davanti <= in uso (15).
- **C2 tutte le classi**: mIoU contro il maestro per macro-classe più alta su ogni esame (parchetto, 16/12 17:00, 19/12 notte).
  L'intervallo al 95% della differenza deve stare tutto sopra zero, e la media deve salire di almeno +0,03.
  Si conta per macro-classe perché il maestro chiama "veicolo" quello che la rete chiama "auto": una convenzione di nome non deve
  contare come vista migliore. La mIoU per classe esatta si riporta ma non decide.
- **C3 classi di sicurezza**: nessuna peggiore oltre il rumore su nessun esame. "Peggiore" vuol dire intervallo al 95% della
  differenza tutto sotto zero E calo > 0,02. Classi: persona, veicolo, bici, palo, albero, muri, cordolo, marciapiede, strisce,
  linea di stop, semaforo. Il rumore si stima ricampionando 300 volte a blocchi di 60 s.
- **C4** ostacoli inventati nel corridoio davanti: non più di in uso su ogni esame.
- **C5 banco stop (alzato il 21/12 ~19:10, D062, prima di ogni esame)**: sul giro 11/12 presi >= in uso + 3 (in uso 2: almeno
  5 su 10), zebratura 14:44:58 non presa; stop falsi davanti sul banco fisso (658 fotogrammi) <= in uso (3). Obiettivo D062
  riportato a parte (>= 7 su 10). `valuta_banco.py` e `valuta_stop_1112.py` misurano le etichette del maestro dello stop, non
  una rete: per la rete si usano le stesse due prove con `testa_stop_valuta.giro/fisso`, come `riallena_testa.py`.
  Lo stop nell'etichetta del set viene SOLO dagli eventi confermati dal maestro dello stop (`prepara_set.stop_confermati`):
  10:03 da 71 a 7 fotogrammi con "linea di stop" (SAM 3 prendeva le strisce pedonali per stop). Vedi
  `../stop_semaforo_20261221/RAPPORTO.md`.
- **C6 ms**: sul Mac, 1 thread, p50 e p99 entro ±5% di in uso. Poi misura sul Pi prima della firma.

## Il set (`prepara_set.py`, locale in `~/.asmile_seg_models/pi/bordo_snello/rete_intera/`)
- Fotogrammi di #001 nell'ingresso vero di bordo (rif 288x512), con le due camere abbinate coi tempi veri
  (`training/perception_pipeline/tempi_video.py`).
- **Etichetta a 61 classi dal maestro**: sfondo Mask2Former + cose SAM 3 della camera *left*, portati alla rif con la rettifica e
  la disparità della stereo di bordo.
  - Dove la disparità salta (bordi di occlusione): ignora.
  - **Cose del maestro senza classe** (prima del 19/12 il maestro salvava solo la maschera): ignora. Senza questo, persone e auto
    diventavano "strada".
  - **Cordolo**: la fascia confermata dalla stereo diventa "cordolo". Dove il maestro dice cordolo ma la stereo misura piatto:
    ignora.
- Ora (prima delle tre sessioni nuove): allenamento 4 002 fotogrammi, controllo 1 049, esame 838 (16/12 17:00 + 19/12 notte),
  esame parchetto 230. Le 11:34, 16:55 e 17:01 si aggiungono da sole dopo il maestro.
- Divisione per sessione o tratto. Il parchetto 21/12 430-660 s, con 20 s di stacco per lato, non entra mai nell'allenamento.

## Ricetta (`notte.sh`)
- Stessa rete e stessi ms: DDRNet23-slim r4 512x288, poi int8 + nhwc_rs come la rete in uso.
- **Partenza dai pesi in uso** (s4m_s0). Ricetta s4m: distillazione morbida dal maestro M3, SAM 3 del dataset, stop x60, bordi.
  In più il set nuovo a quota fissa 0,35. 8 000 passi, lr 0,001.
- Due semi. MPS col lucchetto del maestro (mai insieme a SAM 3).
- Poi: export, `valuta_rete.py` (esame), `stop_ms.py` (banco stop e ms), `giudica.py` (verdetto).

## PRIMA (Asmile in uso, s4m_s0 int8 nhwc_rs, contro il maestro)

| esame | fotogrammi | mIoU macro | mIoU classi | ostacoli inventati | cordolo: IoU maestro / pezzi / inventati |
|---|---|---|---|---|---|
| parchetto 21/12 | 230 | 0,314 | 0,141 | 35 | 0,54 / 0,50 / 15 |
| 16/12 17:00 | 427 | 0,206 | 0,114 | 67 | 0,15 / 0,28 / 15 |
| 19/12 notte | 411 | 0,307 | 0,167 | 82 | 0,13 / 0,33 / 14 |

Classi di sicurezza in uso, nel parchetto: persona 0,66, veicolo 0,84, palo 0,21, albero 0,75, muri 0,19, cordolo 0,51,
marciapiede 0,11.
Banco stop in uso: giro 11/12 2 stop presi su 10, zebratura no; banco fisso 3 fotogrammi con stop falso davanti.
ms Mac 1 thread: p50 23,1, p99 25,1.
(Prova a vuoto della catena: in uso contro sé stesso → "NON candidata: C1, C2", come deve.)

## DOPO (21/12 sera, due semi, stessa ricetta)
Prima notte (20:49): studente_morbido.py si è rifiutato, giustamente, per FUGA DI DATI. Nel set c'erano 4 giri del rigioco
(03/12 17:13, 17:34; 07/12 16:59, 17:14). La catena ha scritto FINITO lo stesso. Corretto così:
- tolte le sessioni vietate da `fuga.vietata` (877 fotogrammi), allenamento con 4 204 fotogrammi nuovi;
- `prepara_set.py --controlla` blocca prima di allenare se c'è una fuga;
- `notte.sh` esce con ERRORE (mai FINITO) se manca il modello o l'export, e aspetta anche gli altri allenamenti.

| | parchetto | 16/12 17:00 | 19/12 notte |
|---|---|---|---|
| mIoU macro: in uso / seme 0 / seme 1 | 0,332 / 0,342 / 0,346 | 0,206 / 0,208 / 0,205 | 0,307 / 0,307 / 0,309 |
| differenza (IC 95%) seme 0 | +0,002…+0,024 | −0,002…+0,008 | −0,005…+0,008 |
| ostacoli inventati: in uso / s0 / s1 | 35 / 57 / 52 | 67 / 80 / 76 | 82 / 88 / 87 |
| cordolo IoU maestro: in uso / s0 / s1 | 0,54 / 0,56 / 0,56 | 0,15 / 0,14 / 0,14 | 0,13 / 0,14 / 0,14 |
| cordolo pezzi: in uso / s0 / s1 | 0,50 / 0,49 / 0,50 | 0,28 / 0,26 / 0,27 | 0,33 / 0,32 / 0,34 |
| cordoli inventati: in uso / s0 / s1 | 15 / 20 / 19 | 15 / 18 / 20 | 14 / 17 / 19 |

Classi di sicurezza peggiori oltre il rumore:
- seme 0: persona nel parchetto 0,66 → 0,60; cordolo il 16/12 0,30 → 0,27;
- seme 1: le stesse, più persona di notte 0,53 → 0,49 e veicolo di notte 0,81 → 0,79.

Banco stop: giro 11/12 in uso 2 presi, seme 0 1, seme 1 3. Banco fisso: stop falsi davanti 3 / 2 / 3, ma l'IoU della linea scende
(0,35 → 0,28 col seme 1). Il criterio C5 alzato dall'agente della vista non è passato.
ms Mac uguali (22,2 contro 22,2): il grafo è lo stesso.

| criterio | seme 0 | seme 1 |
|---|---|---|
| C1 cordolo | NO | NO |
| C2 tutte le classi | NO | NO |
| C3 sicurezza | NO | NO |
| C4 ostacoli inventati | NO | NO |
| C5 stop | NO | NO |
| C6 ms | sì | sì |

**Perché non è servito** (la mia lettura, da provare):
- I fotogrammi nuovi sono solo il 35% dei campioni. Il resto (dataset SAM 3 e distillazione M3 su 24 000 fotogrammi) porta la vecchia
  idea di "cordolo" (una striscia bassa) e tira indietro.
- In 8 000 passi a lr 0,001 la rete si è mossa poco sul cordolo, e intanto ha perso qualcosa su persone e ostacoli. Le etichette
  del maestro portate dall'altra camera sono più rumorose sugli oggetti: occlusioni, cose senza classe prima del 19/12.

**Prossimo passo proposto** (non fatto: serve il via, ~1 h di Mac a prova):
1. Quota del set nuovo 0,6-0,7.
2. Distillazione M3 tolta sui pixel cordolo/marciapiede del dataset.
3. Peso della classe cordolo più alto.
4. Persone e veicoli protetti con la distillazione dalla rete in uso (`--kd`) fuori dalla fascia del cordolo.
Stesso criterio, stessi esami.

Immagini: non le ho fatte, perché nessun seme è candidato. Si fanno con `../testa_cordoli/cordoli_immagini.py` sull'ONNX del seme,
che è in `~/.asmile_seg_models/pi/bordo_snello/rete_intera/ri21_s*/`.

## Da sapere (comparti 6-7, solo informativo)
Il maestro chiama "marciapiede" i viali del parco e "veicolo" le auto. Se la rete nuova lo copia, il fondo strada/marciapiede
cambia per le regole (sorpasso persone, P1). Se la rete passa, la lista dei cambi va all'agente delle regole: non è un no alla
visione.

## Comandi
```
cd training/segmentation/rete_intera_20261221
nohup zsh notte.sh > ~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log 2>&1 &    # aspetta il maestro, poi fa tutto
~/.asmile_depth_venv/bin/python valuta_rete.py <onnx> --out x.json                       # esame contro in uso
~/.asmile_depth_venv/bin/python stop_ms.py <onnx> <dir> && ~/.asmile_depth_venv/bin/python giudica.py <dir>
```

## P0 — cordolo come regola geometrica sulla stereo di bordo, senza allenare (21/12 notte, `p0_geometria.py`)
Proposta dallo scettico (`agents/ricerche/segmenti_nuovi_senza_rifare/RAPPORTO.md`).
- Disparità rifatta con la rete stereo che gira su #001 (`fine4_v3d_veloce`): uguale alla cache entro 0,0001 px.
- Regola di `cordoli_geo`: gradino 6-40 cm sopra il piano della bici, lungo almeno 1 m.
- **Metro = SOLO il maestro** (sfondo "cordolo"), sui 230 fotogrammi del parchetto. Lo dichiaro: le etichette dell'esame della rete
  erano maestro E stereo, e usarle qui sarebbe un giro circolare. Qui la stereo è la prova e il maestro il metro.
- Criterio dichiarato: somiglianza al maestro almeno 0,75.

| | somiglianza al maestro | precisione | recall | pezzi visti | cordoli inventati |
|---|---|---|---|---|---|
| GEO (solo stereo) | **0,005** | 0,06 | 0,005 | 0,02 | 33 |
| FUSA (la rete in uso dice dove, la stereo conferma) | **0,185** | 0,45 | 0,24 | 0,25 | 42 |
| Asmile in uso (classe cordolo) | 0,478 | 0,79 | 0,55 | 0,63 | 15 |
| rete intera ri21_s1 (1° tentativo) | 0,493 | 0,76 | 0,59 | 0,64 | 18 |

**Esito: P0 NON passa** (0,005 e 0,185 contro 0,75). La stereo di bordo a 72x128 è troppo liscia per TROVARE il cordolo: il piede
del rialzo esce a pezzi più corti di 1 m (per esempio, a t 500 s due pezzi da 0,4-0,55 m). Va bene per CONFERMARE un gradino, non
per disegnarlo. Nella fusione, la conferma toglie i cordoli lontani (oltre 8 m) e la fascia geometrica è diversa da quella del
maestro: recall e precisione scendono rispetto alla rete da sola.
Tempo della parte geometrica sul Mac (Python, non ottimizzato): p50 24 ms, p99 38 ms a fotogramma. Sul Pi sarebbe da portare
in codice veloce: NON VERIFICATO.
Con il metro del solo maestro, Asmile in uso vale 0,48 (era 0,54 col metro maestro E stereo).

## 2° tentativo ri21b (22/12 01:32-02:57; quota nuova 0,65, distillazione dalla rete in uso fuori dal cordolo, vecchio maestro spento su cordolo/marciapiede; due semi): NON candidata
(La catena delle 23:15 avrebbe rilanciato `notte.sh` senza variabili, cioè di nuovo il 1° tentativo sovrascrivendone i risultati:
corretta in `catena_notte.sh`, 1cb8e85f.)

| | parchetto | 16/12 17:00 | 19/12 notte |
|---|---|---|---|
| mIoU macro: in uso / s0 / s1 | 0,332 / 0,353 / 0,347 | 0,206 / 0,210 / 0,210 | 0,307 / 0,309 / 0,313 |
| differenza (IC 95%) s0 | +0,014…+0,027 | +0,002…+0,007 | −0,006…+0,007 |
| ostacoli inventati: in uso / s0 / s1 | 35 / 39 / 44 | 67 / 80 / 66 | 82 / 99 / 95 |
| cordolo IoU maestro: in uso / s0 / s1 | 0,54 / 0,54 / 0,47 | 0,15 / 0,15 / 0,16 | 0,13 / 0,13 / 0,14 |
| cordolo pezzi / inventati (parchetto) s0, s1 | 0,49 / 15; 0,45 / 9 | | |

- La protezione dalla rete in uso funziona: persone e veicoli non peggiorano più.
- Ma il cordolo resta fermo (seme 0) o scende (seme 1). Peggiore oltre il rumore: cordolo il 16/12 e di notte (s0 e s1), più il
  parchetto con s1. Stop: giro 11/12 preso 1 su 10 contro 2.
- Lettura: copiare la rete in uso dappertutto fuori dalla fascia tiene ferma anche la fascia, e la quota 0,65 non basta a spostarla.

## P1 e P2 (22/12 02:57-03:39, un seme ciascuna, stesso criterio e stessi esami): NON candidate
- **P1** (`studente_ri.py`): si allenano solo ultimo stadio, ramo alto e teste (layer5, layer5_, spp, final_layer, rif_*,
  seghead_extra; 2,19 milioni di parametri), lr 1e-4, 4 000 passi. In più: distillazione delle FEATURE dalla rete in uso (POD stile
  PLOP), testa di dettaglio STDC solo in allenamento, distillazione dei logit dalla rete in uso fuori dalla fascia, vecchio maestro
  spento su cordolo/marciapiede, quota 0,65.
- **P2**: come P1, più conv gemelle RCIL nei Bottleneck di layer5 e layer5_ (6 conv; ramo nuovo con gamma 0 all'inizio, ri-fuso a
  fine corsa).
  - Uscite prima/dopo la fusione: differenza 4,8e-6.
  - Export e chirurgia nhwc_rs rifatti; accordo int8/fp32 0,969.
  - ms Mac misurati dopo la fusione: p50 22,24 contro 22,23, p99 23,49 contro 23,12. Stesso grafo.

| | P1 | P2 | in uso |
|---|---|---|---|
| parchetto: mIoU macro (IC differenza) | 0,344 (+0,009…+0,015) | 0,343 (+0,006…+0,016) | 0,332 |
| parchetto: cordolo IoU maestro / pezzi / inventati | 0,52 / 0,49 / 11 | 0,51 / 0,49 / 11 | 0,54 / 0,50 / 15 |
| parchetto: ostacoli inventati | 36 | 34 | 35 |
| 16/12: mIoU macro / ostacoli inventati | 0,208 / 74 | 0,208 / 73 | 0,206 / 67 |
| 19/12 notte: mIoU macro / ostacoli inventati | 0,304 / 90 | 0,302 / 84 | 0,307 / 82 |
| peggiori oltre il rumore | persona notte 0,53 → 0,50 | persona notte 0,53 → 0,50; cordolo parchetto 0,51 → 0,49 | |
| stop giro 11/12 / falsi fisso | 3 / 3 | 3 / 2 | 2 / 3 |
| ms Mac p50 | 22,15 | 22,24 | 22,13-22,23 |

## Riassunto della notte (5 allenamenti, criterio scritto prima, mai una scelta guardando gli esami)
| prova | cordolo parchetto (serve ≥ 0,75) | verdetto |
|---|---|---|
| ri21 (1° tentativo, quota 0,35), 2 semi | 0,56 / 0,56 | NON candidata |
| ri21b (quota 0,65 + protezione dalla rete in uso), 2 semi | 0,54 / 0,47 | NON candidata |
| P0 regola geometrica, solo stereo / fusa (metro: solo maestro) | 0,005 / 0,185 | NON passa |
| P1 sblocco ultimo stadio + POD + dettaglio | 0,52 | NON candidata |
| P2 gemelle RCIL ri-fuse | 0,51 | NON candidata |

**Cosa dice la notte**:
- Con i dati e le etichette di oggi nessuna strada a ms invariati porta il cordolo da 0,54 a 0,75.
- Il cordolo non sale in nessuna prova (0,47-0,56). Proteggere le classi vecchie funziona (persone e veicoli quasi fermi, ostacoli
  inventati vicini a in uso con P2), ma la fascia non si sposta.
- Il limite sembra la capacità della rete a 512x288 su una fascia sottile e lontana, coerente col tetto 0,60 della testa congelata.
  Restano due strade:
  - **P3**: più calcolo (testa r2 a 1/2, +16% ms), decide Daniele;
  - **etichette migliori sul cordolo lontano**: oggi oltre 8 m la stereo non conferma e il pixel è "ignora".
- Asmile in uso resta. Il Mac è libero dalle 03:39 (prima delle 05:00).
