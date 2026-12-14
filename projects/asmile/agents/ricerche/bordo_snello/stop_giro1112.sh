#!/bin/zsh
# stop_giro1112.sh — attende il Mac libero (nessun rigioco/allenamento/SAM 3 di altri, 2 controlli di fila a 60 s) e lancia un passo.
# SAM 3 del maestro_logger: non blocca qui, ci pensa il lucchetto comune (coda_maestro/.lock) preso da studente_morbido e etichetta.
# Uso: stop_giro1112.sh etichetta|allena <args>   (log in ~/.asmile_seg_models/pi/bordo_snello/stop1112/<passo>.log)
QUI=$(cd "$(dirname "$0")" && pwd); PY=~/.asmile_depth_venv/bin/python; O=~/.asmile_seg_models/pi/bordo_snello/stop1112
mkdir -p $O; P=$1; shift
libero=0
while [ $libero -lt ${CONTROLLI:-2} ]; do
  if ps -axo command | grep -E "^[^ ]*[Pp]ython[^ ]* .*(rigioca|prova_giro|studente_morbido|bordi_train|etichetta_sam3|maestro_grande|morbide_maestro|train_stereo|stop_giro1112.py)" | grep -v grep | grep -q .; then libero=0; else libero=$((libero+1)); fi
  sleep ${PAUSA:-60}
done
echo "$(date '+%F %T') parte $P" >> $O/$P.log
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4
if [ $P = etichetta ]; then
  cd $QUI && nice -n 10 $PY -u stop_giro1112.py etichetta >> $O/$P.log 2>&1
else
  nice -n 10 "$@" >> $O/$P.log 2>&1
fi
echo "$(date '+%F %T') FINE $P" >> $O/$P.log
