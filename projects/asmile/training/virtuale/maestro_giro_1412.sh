#!/bin/bash
# maestro_giro_comandato.sh — il MAESTRO (SAM 3 + Mask2Former, seg_teacher_student.py) a 1 Hz sui tratti in moto del
# GIRO DEL 14/12 (Asmile v1.2.3 su #001), copia di maestro_giro_comandato.sh. Camera di Asmile = fisicamente la SINISTRA = file *_right.h264
# di #001: in asmile-loggers/_maestro_giro_1412/in/<pezzo>/<pezzo>_left.h264 c'e' un link a video_right.h264 (video intero)
# (e frames_left.csv -> frames_right.csv, stesso orologio dei registri).
# Un SAM 3 alla volta: aspetta il lock di coda_maestro/.lock (flock, come maestro_logger/maestro_auto), poi lavora.
# Uscite (locali, mai su git): asmile-loggers/_maestro_giro_1412/seg/<pezzo>/{objects,stuff,cancello}_left.csv, cn_left/*.npz
# Uso: nohup bash training/virtuale/maestro_giro_1412.sh > asmile-loggers/_maestro_giro_1412/maestro.log 2>&1 &
set -u
cd "$(dirname "$0")/../.."                                   # projects/asmile
B=asmile-loggers/_maestro_giro_1412
PY=$HOME/.asmile_depth_venv/bin/python
LOCK=training/perception_pipeline/coda_maestro/.lock
exec 9>"$LOCK"
echo "$(date +%T) aspetto il lock SAM 3 ($LOCK)"
# flock da shell (macOS non ha flock(1)): tengo il descrittore 9 e lo blocco con python che lo eredita
/usr/bin/python3 - <<'EOF'
import fcntl, os, time
fcntl.flock(9, fcntl.LOCK_EX)     # il lock resta al file aperto (fd 9 del processo padre): si libera quando lo shell finisce
EOF
echo "$(date +%T) lock preso"
for d in $(ls -d $B/in/g1412_* | sort); do
  n=$(basename $d)
  [ -f $B/seg/$n/summary_left.json ] && { echo "$n gia' fatto"; continue; }
  echo "$(date +%T) maestro su $n"
  caffeinate -is nice -n 10 $PY training/segmentation/seg_teacher_student.py $d --cam left --out $B/seg --hz 1 --senza-cancello --tratti $B/tratti_$n.json \
    || echo "$(date +%T) $n FALLITO"
done
echo "$(date +%T) FINE MAESTRO"
