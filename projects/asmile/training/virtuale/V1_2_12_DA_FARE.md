# Asmile v1.2.12 — da fare (aperto il 21/12/2026)

| # | cosa | decisione | stato |
|---|---|---|---|
| 1 | Sterzo fino a 45 gradi e 60 gradi/s sotto 8 km/h (ruota); sopra 20/20 | D055 | DA FARE (banco a 45 gradi prima) |
| 2 | Zero dello sterzo controllato nei primi rettilinei: fuori di 5 gradi = sterzo non comanda + buzzer | D057 | DA FARE |
| 3 | Testa cordoli/marciapiedi/bordi come ostacoli alle regole di margine | D056 | NON PRONTA (21/12 sera, 2o giro): una testa su Asmile congelato non arriva al maestro (tetto IoU 0,60 contro 0,89; a pari cordoli inventati vede gli stessi pezzi). Teste v2/v3 col controllo separato: piu' pezzi (parchetto 0,50->0,53-0,55) ma piu' cordoli inventati (15->16-19). Serve riallenare lo studente intero sulla fascia (set pronto, 9 740 fotogrammi), poi cancello completo. `training/segmentation/testa_cordoli/RAPPORTO.md` |
| 4 | Orologio vero all'avvio (niente sessioni 20261030_1800xx) | già promesso | DA FARE |
| 6 | Lontano dai muri con più decisione: correzione proporzionale al margine mancante, prima e tenuta | D058 | DA FARE |
| 7 | Lo scarto motore/manubrio non ferma la corsa (porta al target) | D059 | DA FARE |
| 8 | Niente ping-pong fra due muri: centro del varco, limite dal margine opposto | D060 | DA FARE |
| 5 | Registro dello sterzo di bordo (sterzo_*.jsonl) scaricato sul Mac con il resto | 21/12 | FATTO (pull_from_loggers) |

## Dopo (Daniele 21/12): rivedere i comparti
Finita la segmentazione dei video passati e pronte le teste (stop, cordoli/marciapiedi e gli altri segmenti visti nei video),
si valuta con Daniele se rivedere il comparto 1 (segmentazione) e quelli collegati (2 distanza, 3 oggetti, 6 corridoio, 7 regole: COMPARTI.md).
Da portare: per ogni segmento cosa vede la rete di bordo, cosa la testa, dove sbagliano, ms sul Pi; quali classi unire o separare.
