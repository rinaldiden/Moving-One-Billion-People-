#!/bin/zsh
# catena 14/12 terzo giro: controllo SENZA fotogrammi del giro (stessa rifinitura) e sm3 = quota 0,05 con peso-stop 0 nella rifinitura
QUI=$(cd "$(dirname "$0")" && pwd); S=~/.asmile_seg_models/pi/bordo_snello/stop1112
GIRO_ARG="--quota-giro 0" $QUI/stop_mirato.sh sm0_controllo $S/giro_tutti.jsonl 2000 --no-test
PESO_STOP=0 QUOTA=0.05 $QUI/stop_mirato.sh sm3_tutti $S/giro_tutti.jsonl 2000 --no-test
echo "CATENA3 FINITA $(date '+%T')" >> $S/allena.log
