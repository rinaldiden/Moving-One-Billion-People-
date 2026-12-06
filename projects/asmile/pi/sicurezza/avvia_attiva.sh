#!/bin/bash
# avvia_attiva.sh <comando...> — lancia un comando di guida dalla versione ATTIVA, risolta UNA volta all'avvio
# (realpath): se poi l'A/B cambia il collegamento "attiva", il processo gia' vivo non mescola due versioni.
# Imposta R (radice: contiene pi/, config/, modelli/). Non verifica: la verifica sta nell'ExecStartPre.
BASE=${ASMILE_BASE:-/data/asmile}
RR=$(readlink -f "$BASE/attiva") || exit 1
[ -d "$RR/files" ] || { echo "versione attiva assente" >&2; exit 1; }
export R="$RR/files" ASMILE_ROOT="$RR/files" ASMILE_VERSIONE=$(basename "$RR")
cd "$R" || exit 1
exec "$@"
