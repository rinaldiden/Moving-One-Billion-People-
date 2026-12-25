#!/bin/bash
# maestro_in_terminale.sh — Daniele 24/12: «quando ha finito si apre un terminale e ci parliamo li».
# Aspetta che il maestro abbia scritto il rapporto fotogramma per fotogramma del giro, poi apre il Terminale con una sessione
# claude che fa da MAESTRO su quel giro (skill maestro), pronta a discutere regole e risposte con Daniele.
# Uso: bash agents/maestro_in_terminale.sh <rapporto.md> [minuti_max]
R="$1"; MAX="${2:-90}"
A="$HOME/progetti/Moving-One-Billion-People-/projects/asmile"
for i in $(seq 1 $((MAX * 6))); do [ -s "$R" ] && break; sleep 10; done
[ -s "$R" ] || { osascript -e 'display notification "il maestro non ha ancora finito il rapporto" with title "Asmile"'; exit 1; }
sleep 20      # il maestro finisce di scrivere
P="Sei il MAESTRO di Asmile (skill /maestro). Daniele vuole parlare con te qui delle sue risposte e domande sul giro di #001 del 24/12 17:26 (session_20261224_172619). Leggi PRIMA: $R, agents/rapporti/maestro_giro_20261224_1726.md, training/set_manovre/risposte_daniele_session_20261224_172619.jsonl (ultima riga per episodio vince; 10000-10004 = dubbi 1-5), D076-D081 in fondo a .collegio/DECISION_LOG.md. Poi presentati in 3 righe e porta a Daniele, uno alla volta, gli episodi con la regola coinvolta (file:riga, soglie), cosa ha deciso Asmile fotogramma per fotogramma e la tua proposta di correzione. Ogni regola che Daniele decide va scritta con data nel DECISION_LOG e in agents/lezioni/daniele.md, le sue parole in agents/richieste.py. Niente sul Pi, niente deploy: le correzioni le prepara il capo. Parla semplice, in italiano."
printf '%s\n' "$P" > /tmp/asmile_maestro_prompt.txt
printf '#!/bin/bash\ncd "%s" && claude "$(cat /tmp/asmile_maestro_prompt.txt)"\n' "$A" > /tmp/asmile_maestro_avvio.sh
osascript -e "tell application \"Terminal\" to activate" -e "tell application \"Terminal\" to do script \"bash /tmp/asmile_maestro_avvio.sh\""
