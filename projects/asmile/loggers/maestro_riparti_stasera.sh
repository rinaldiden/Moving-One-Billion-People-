#!/bin/bash
# maestro_riparti_stasera.sh — Daniele 21/12: «ferma il maestro per la segmentazione e fallo partire stasera».
# Lanciato una volta da launchd (com.asmile.maestro-riparti-stasera) alle 21:00: rimette in servizio maestro-auto e maestro-logger,
# poi si toglie da solo.
U=$(id -u); LA=~/Library/LaunchAgents
for p in com.asmile.maestro-auto org.movingonebillionpeople.maestro-logger; do
  launchctl bootstrap gui/$U $LA/$p.plist 2>/dev/null; launchctl kickstart gui/$U/$p 2>/dev/null
done
echo "[$(date '+%F %T')] maestro ripartito (stasera)" >> /tmp/asmile-maestro-auto.log
rm -f $LA/com.asmile.maestro-riparti-stasera.plist
launchctl bootout gui/$U/com.asmile.maestro-riparti-stasera 2>/dev/null
