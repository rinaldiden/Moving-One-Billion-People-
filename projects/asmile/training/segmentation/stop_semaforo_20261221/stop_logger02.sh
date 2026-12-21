#!/bin/zsh
# stop_logger02.sh — STOP dalle clip del logger02 (Daniele 21/12 ~22:15: «altri stop o cordoli - abbiamo allenato queste?»).
# Per la VISTA (cos'e' uno stop) le immagini del logger vanno bene; D042 vieta solo la GUIDA dai logger.
# 1) aspetta che la rete intera abbia finito (notte.sh non vivo, FINITO nel log) e che i riscarichi da TeraBox siano finiti
#    (nessuna scadenza: un lavoro pesante alla volta);
# 2) stop_maestro su OGNI giro del logger02 con le clip A sul Mac (calib del logger02 per sessione dal registro, mai #001; IMU per
#    "si ferma"; strisce del maestro; regole D064/D067; verifiche_a_occhio.json), senza dubbi in coda (max 5 scelti a mano);
# 3) riallena la testa stop UNA volta (riallena_testa.py --forza, banco e cancello di sempre).
# Niente Pi. Uso: nohup zsh stop_logger02.sh > ~/.asmile_seg_models/pi/bordo_snello/set_stop/logger02.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; PY=~/.asmile_depth_venv/bin/python
NL=~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log
echo "inizio $(date '+%F %T')"
while true; do
  # 21/12 ~23:15 (Daniele): la notte riparte dopo i video del logger02 (catena_notte.sh -> notte.sh -> coda_p2.sh), senza scadenza:
  # la testa stop parte SOLO quando nessuna catena/rete e' viva
  if ! pgrep -f "notte.sh|coda_p2.sh|seg_teacher_student.py|studente_morbido.py|riscarica.py" >/dev/null; then break; fi
  echo "$(date '+%T') la rete intera lavora: aspetto 10 min"; sleep 600
done
echo "via $(date '+%T')"
cd $ASM/training/perception_pipeline/stop
for s in $(ls $ASM/asmile-loggers/logger02/ | grep -E "^clip_[0-9]{8}_[0-9]{6}_A_.*\.h264$" | grep -oE "^clip_[0-9]{8}_[0-9]{6}" | sort -u); do
  echo "== $s $(date '+%T')"
  STOP_DUBBI=0 STOP_THREADS=3 nice -n 10 $PY stop_maestro.py sessione logger02 $s 2>&1 | grep -E "^negativi|saltata|Traceback|Error:" | grep -v rawvideo
done
nice -n 10 $PY riallena_testa.py --forza 2>&1 | grep -v "WARN\|Removing\|W:onnx"
echo "FINITO $(date '+%F %T')"
