# Lezioni di asmile-ingest-critico

Scritte da palla.py (VETO dei critici + bilanci giusto/sbagliato). Leggile prima di ogni lavoro.

- 2026-12-04 GIUSTO (`projects/asmile/loggers/pull_from_loggers.py`): rsync provato in locale con 4 casi (nuovo, sostituito, idempotente, cresciuto); ho verificato che il writer del registro flush-a ogni riga
- 2026-12-04 SBAGLIATO (`projects/asmile/loggers/pull_from_loggers.py`): avrei dovuto provare anche il percorso d'errore (eccezione in sync_sensors dopo rm -rf sul Pi) e la rsync openrsync del Mac; nessun test dal vivo
