#!/bin/zsh
# studente_morbido.sh — asmile-bordo-snello 10/12 (P21): catena del trasferimento VERO da M3, un lavoro pesante alla volta:
#   1) morbide_maestro.py: etichette morbide di M3 su train + extra M3 + fotogrammi nuovi (estrai_fotogrammi.py, gia' fatto);
#   2) fuga.py sul totale (bloccante); 3) per ogni seme: studente_morbido.py da c1 (stessa rete), bordi + cancello contro c1.
# TIENI IL BUONO (Daniele 10/12): DA_BASE=s3b -> il seme S parte da bordi/runs/s3b_sS (il migliore misurato), non da c1.
# Uso: [DA_BASE=s3b] studente_morbido.sh <tag_base> <passi> <semi...>     es. DA_BASE=s3b studente_morbido.sh s4m 16000 0 1
QUI=$(cd "$(dirname "$0")" && pwd); MP=$QUI/../../../training/segmentation/modello_pi
TB=${1:-s4m}; PASSI=${2:-16000}; shift 2; SEMI=(${@:-0 1})
PY=~/.asmile_depth_venv/bin/python; M=~/.asmile_seg_models/pi/bordo_snello/maestro; R=~/.asmile_seg_models/pi/bordi/runs
LOG=$M/catena_$TB.txt
occupato() { pgrep -f "[b]ordi_train.py|[s]tudente_morbido.py|[e]tichetta_sam3|[b]ordi_etichetta_hr|[s]eg_teacher|[m]aestro_auto|[a]llena_snella.py|[m]aestro_grande.py|[f]usa_A" >/dev/null; }
while occupato; do sleep 60; done
echo "$(date '+%F %T') 1) etichette morbide M3" >> $LOG
PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4 nice -n 10 $PY -u $QUI/morbide_maestro.py --testa $M/M3 --tag M3 2>&1 | grep -v "Warn\|Loading\|NOTE" >> $LOG
X=$M/extra_$TB.jsonl; cat $M/pseudo_M3/extra.jsonl $M/nuovi/extra.jsonl > $X
echo "$(date '+%F %T') 2) extra: $(wc -l < $X) righe" >> $LOG
cd $QUI && $PY fuga.py $X 2>&1 | grep -v Warn >> $LOG || { echo "FUGA: stop" >> $LOG; exit 1; }
cd $MP
export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
for S in $SEMI; do
  TS=${TB}_s$S; mkdir -p $R/$TS
  DA=(); [[ -n $DA_BASE ]] && DA=(--da $R/${DA_BASE}_s$S/migliore.pt)
  while occupato; do sleep 60; done
  echo "$(date '+%F %T') 3) $TS da ${DA_BASE:-c1}, $PASSI passi, seme $S" >> $LOG
  nice -n 10 $PY -u $QUI/studente_morbido.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr 0.005 --passi $PASSI --kd 0 --loss-hr 1 \
     --extra $X --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop ${PESO_STOP:-20} --seme $S $DA 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
  nice -n 10 $PY -u bordi_misura.py $R/$TS/migliore.pt --varianti bordo --out $R/$TS/bordi.json 2>&1 | grep -v "^[0-9]*/" | grep -v Warn > $R/$TS/bordi.txt
  nice -n 10 $PY -u confronta.py $R/c1_rif $R/$TS 2>&1 | grep -v Warn > $R/$TS/cancello.txt
  echo "$(date '+%F %T') $TS FINITO: $(grep VERDETTO $R/$TS/cancello.txt)" >> $LOG
done
echo "$(date '+%F %T') CATENA FINITA" >> $LOG
