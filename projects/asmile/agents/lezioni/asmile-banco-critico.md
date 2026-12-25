# Lezioni di asmile-banco-critico

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-11-24 GIUSTO (`agents/protocolli/freno_contatto_001_20261124.md`): Ho cercato nei log reali del 24/11 il comportamento della corrente a pin libero: ha smentito il criterio.
- 2026-11-24 SBAGLIATO (`agents/protocolli/freno_contatto_001_20261124.md`): Non ho potuto misurare sul Pi: gli altri punti (bias dec con v) sono ragionamento, non misura.
- 2026-11-24 GIUSTO (`agents/protocolli/freno_contatto_001_20261124.md`): letto il codice invece del doc: handler SIGTERM, cgroup, chiudi_servo
- 2026-11-24 SBAGLIATO (`agents/protocolli/freno_contatto_001_20261124.md`): avrei dovuto notare subito 0,6 s nel doc vs 1,5 s in config
- 2026-12-23 GIUSTO (`projects/asmile/fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): rifatti conti di arresto e geometria S2 con tempi: trovata impossibilita' a 6 km/h e cordino nel percorso
- 2026-12-23 SBAGLIATO (`projects/asmile/fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): 0,63 m/s2 mediana non ritrovato nel rapporto: cercarlo nei dati grezzi
- 2026-12-23 GIUSTO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): rifatti i conti con script, trovato che il cono sulla richiesta lascia scoperto il morso mancato
- 2026-12-23 SBAGLIATO (`fonderia/messa_a_terra_20261223/entita_reale/DEMO_PROTOCOLLO.md`): al primo giro non avevo chiesto un tempo/linea per il morso mancato, solo il cono
- 2026-12-24 GIUSTO (`projects/asmile/fonderia/messa_a_terra_20261223/prime_10/01_SICUREZZA_E_PROVE.md`): ricalcolati costi, regola del tre, arresto a 15 km/h; trovato il conflitto portata/arresto nel safety case
- 2026-12-24 SBAGLIATO (`projects/asmile/fonderia/messa_a_terra_20261223/prime_10/01_SICUREZZA_E_PROVE.md`): non ho verificato i numeri di 15_piano_validazione e gli 8 scenari della demo
- 2026-12-24 GIUSTO (`fonderia/messa_a_terra_20261223/prime_10/11_PROVE_E_COSTRUZIONE_IN_6_MESI.md`): rifatti ore stampa, giorni condizionamento, km e costi: quadrano; trovato il buco in sella-solo-se e le contraddizioni recinto/NFR-3
- 2026-12-24 SBAGLIATO (`fonderia/messa_a_terra_20261223/prime_10/11_PROVE_E_COSTRUZIONE_IN_6_MESI.md`): non ho potuto leggere i listini di laboratorio: NV
