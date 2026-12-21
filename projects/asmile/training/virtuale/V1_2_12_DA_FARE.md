# Asmile v1.2.12 — da fare (aperto il 21/12/2026)

| # | cosa | decisione | stato |
|---|---|---|---|
| 1 | Sterzo fino a 45 gradi e 60 gradi/s sotto 8 km/h (ruota); sopra 20/20 | D055 | DA FARE (banco a 45 gradi prima) |
| 2 | Zero dello sterzo controllato nei primi rettilinei: fuori di 5 gradi = sterzo non comanda + buzzer | D057 | DA FARE |
| 3 | Testa cordoli/marciapiedi/bordi come ostacoli alle regole di margine | D056 | IN PROVA (21/12): set 5 843 fotogrammi #001, 3 086 con cordolo confermato dalla stereo; testa con contesto p>0,6 al posto della classe 46: pezzi visti fuori 0,31->0,37, parchetto 0,49->0,50, cordoli inventati 31->26 e 34->29, +0,9 ms Mac (Pi NON VERIFICATO). Manca: 2o seme, soglia su validazione, rigioco (lista alle regole), ms sul Pi. `training/segmentation/testa_cordoli/RAPPORTO.md` |
| 4 | Orologio vero all'avvio (niente sessioni 20261030_1800xx) | già promesso | DA FARE |
| 6 | Lontano dai muri con più decisione: correzione proporzionale al margine mancante, prima e tenuta | D058 | DA FARE |
| 5 | Registro dello sterzo di bordo (sterzo_*.jsonl) scaricato sul Mac con il resto | 21/12 | DA FARE |

## Dopo (Daniele 21/12): rivedere i comparti
Finita la segmentazione dei video passati e pronte le teste (stop, cordoli/marciapiedi e gli altri segmenti visti nei video),
si valuta con Daniele se rivedere il comparto 1 (segmentazione) e quelli collegati (2 distanza, 3 oggetti, 6 corridoio, 7 regole: COMPARTI.md).
Da portare: per ogni segmento cosa vede la rete di bordo, cosa la testa, dove sbagliano, ms sul Pi; quali classi unire o separare.
