#!/bin/bash
# 21/12 notte: maestro dei logger fermo per lasciare il Mac al riallenamento della rete intera; riparte da solo alle 06:30 e si toglie.
U=$(id -u); LA=~/Library/LaunchAgents
launchctl bootstrap gui/$U $LA/org.movingonebillionpeople.maestro-logger.plist 2>/dev/null; launchctl kickstart gui/$U/org.movingonebillionpeople.maestro-logger 2>/dev/null
echo "[$(date '+%F %T')] maestro dei logger ripartito" >> /tmp/asmile-maestro-auto.log
rm -f $LA/com.asmile.maestro-logger-riparti.plist; launchctl bootout gui/$U/com.asmile.maestro-logger-riparti 2>/dev/null
