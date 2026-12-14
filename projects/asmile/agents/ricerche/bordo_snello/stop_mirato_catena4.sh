#!/bin/zsh
# catena 14/12 quarto giro: sm4 = etichette SENZA le linee consumate rimesse (giro_tutti_nc), quota 0,05, peso-stop 0
QUI=$(cd "$(dirname "$0")" && pwd); S=~/.asmile_seg_models/pi/bordo_snello/stop1112
PESO_STOP=0 QUOTA=0.05 $QUI/stop_mirato.sh sm4_tutti $S/giro_tutti_nc.jsonl 2000 --no-test
echo "CATENA4 FINITA $(date '+%T')" >> $S/allena.log
