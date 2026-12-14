#!/bin/zsh
# catena 14/12 secondo giro: quota dei fotogrammi del giro 0,05 (sm1 a 0,15 dipingeva stop su cordoli/tombini del banco fisso)
QUI=$(cd "$(dirname "$0")" && pwd); S=~/.asmile_seg_models/pi/bordo_snello/stop1112
for x in tutti p1 p2; do QUOTA=${QUOTA:-0.05} $QUI/stop_mirato.sh ${TAG:-sm2}_$x $S/giro_$x.jsonl ${PASSI:-2000} --no-test; done
echo "CATENA2 FINITA $(date '+%T')" >> $S/allena.log
