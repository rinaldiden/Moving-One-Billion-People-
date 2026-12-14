#!/bin/zsh
# catena 14/12: piega 1 (allena B,D,F), piega 2 (allena A,C,E,G), copia finale (tutti i tratti). Un lavoro alla volta.
QUI=$(cd "$(dirname "$0")" && pwd); S=~/.asmile_seg_models/pi/bordo_snello/stop1112
for x in p1 p2 tutti; do $QUI/stop_mirato.sh sm1_$x $S/giro_$x.jsonl ${PASSI:-2000} --no-test; done
echo "CATENA FINITA $(date '+%T')" >> $S/allena.log
