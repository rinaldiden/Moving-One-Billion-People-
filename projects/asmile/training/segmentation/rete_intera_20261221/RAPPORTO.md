# Rete intera di Asmile riallenata con le etichette nuove — 21/12/2026

Daniele 21/12 ~18:10: «fai partire il maestro con le nuove correzioni a segmentare tutto così stanotte hai spazio per rivedere
la rete di Asmile completa con le nuove etichette. e DEVE uscire NETTAMENTE MIGLIORE di quella che ci gira ora.»
Comparto 1 (segmentazione). Solo Mac: niente Pi, niente deploy.

**STATO (21/12 18:45): set e comandi pronti, criterio scritto. L'allenamento parte da solo (`notte.sh`, in attesa) quando il
maestro ha finito 113424, 165542 e 170120 e non gira nessun seg_teacher_student.py (controllo ogni 10 minuti). Risultati sotto
quando escono.**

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

## DOPO
(si riempie quando `notte.sh` ha finito: `~/.asmile_seg_models/pi/bordo_snello/rete_intera/ri21_s{0,1}/verdetto.json`)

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
