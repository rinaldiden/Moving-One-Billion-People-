# Asmile v1.2.12 — da fare (aperto il 21/12/2026)

| # | cosa | decisione | stato |
|---|---|---|---|
| 1 | Sterzo fino a 45 gradi e 60 gradi/s sotto 8 km/h (ruota); sopra 20/20 | D055 | DA FARE (banco a 45 gradi prima) |
| 2 | Zero dello sterzo controllato nei primi rettilinei: fuori di 5 gradi = sterzo non comanda + buzzer | D057 | DA FARE |
| 3 | Cordoli/marciapiedi/bordi come ostacoli (D056): testa NON basta (tetto 0,60); RETE INTERA di Asmile riallenata col maestro + fascia cordolo | D056, Daniele 21/12 18:10 | IN CORSO: set e criterio "nettamente migliore" pronti (giudica.py, scritto prima); allenamento notturno parte a maestro finito (notte.sh). `training/segmentation/rete_intera_20261221/RAPPORTO.md` |
| 4 | Orologio vero all'avvio (niente sessioni 20261030_1800xx) | già promesso | DA FARE |
| 6 | Lontano dai muri con più decisione: correzione proporzionale al margine mancante, prima e tenuta | D058 | DA FARE |
| 7 | Lo scarto motore/manubrio non ferma la corsa (porta al target) | D059 | DA FARE |
| 8 | Niente ping-pong fra due muri: centro del varco, limite dal margine opposto | D060 | DA FARE |
| 9 | Strisce: niente fermata se non c'è nessuno | D061 | DA FARE (guida) |
| 10 | Stop: vederli tutti (banco) e fermarsi alla linea | D062 | DA FARE (vista + guida) |
| 11 | Semaforo: quale lampada è accesa (camere mono) + regola | D063 | DA FARE (maestro, testa) |
| 12 | Le altre cose che nota il maestro (cercatore) | 21/12 | DA FARE |
| 5 | Registro dello sterzo di bordo (sterzo_*.jsonl) scaricato sul Mac con il resto | 21/12 | FATTO (pull_from_loggers) |

## Dopo (Daniele 21/12): rivedere i comparti
Finita la segmentazione dei video passati e pronte le teste (stop, cordoli/marciapiedi e gli altri segmenti visti nei video),
si valuta con Daniele se rivedere il comparto 1 (segmentazione) e quelli collegati (2 distanza, 3 oggetti, 6 corridoio, 7 regole: COMPARTI.md).
Da portare: per ogni segmento cosa vede la rete di bordo, cosa la testa, dove sbagliano, ms sul Pi; quali classi unire o separare.
