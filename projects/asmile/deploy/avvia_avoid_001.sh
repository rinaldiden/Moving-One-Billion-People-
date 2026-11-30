#!/bin/bash
# avvio PROVVISORIO di avoid_collision su #001 (30/11). Con --comanda il limiter esegue (se non e' in ombra).
# Camere dirette (registratore con /data/camere_dirette): --diretta su 2 core. Altrimenti il vecchio modo dagli h264.
# ROLLBACK camere: rm /data/camere_dirette, ciclo dell'interruttore, poi questo script lo rilancia senza --diretta.
pkill -f "python3 -u -m [a]void_collision.servizio" ; pkill -f "[t]ail -c" ; sleep 1
cd /home/asmile/wip/Moving-One-Billion-People-/projects/asmile/pi/autonomous
if [ -f /data/camere_dirette ]; then MODO="--diretta --thread 2"; CORE=2,3; else MODO="--da-fine"; CORE=3; fi
setsid nohup taskset -c $CORE nice -n 5 python3 -u -m avoid_collision.servizio --registro /data/logging/avoid_collision $MODO "$@" \
  > /data/logging/avoid_collision/servizio.log 2>&1 < /dev/null &
echo "avoid_collision avviato $MODO $*"
