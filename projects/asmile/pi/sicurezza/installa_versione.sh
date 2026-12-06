#!/bin/bash
# installa_versione.sh — A/B su un solo Pi. Wrapper di ab.py (stessi comandi):
#   installa_versione.sh installa <cartella_pacchetto>   (da FERMO; scrive solo in una cartella nuova; non riavvia niente)
#   installa_versione.sh ripristina | avvio | sorveglia [--loop] | stato
# Va lanciato da root sul Pi, dalla copia in /usr/local/lib/asmile-sicurezza (NON dalla versione che sta verificando).
exec python3 "$(dirname "$(readlink -f "$0")")/ab.py" "$@"
