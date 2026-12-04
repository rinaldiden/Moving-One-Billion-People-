#!/bin/zsh
# round5.sh <tag> [argomenti in piu' per train.py...] — UN ciclo del round5 (04/12): da round4 c1, dati_round5 (round4 + giri
# 02/12 pomeriggio etichettati con SAM 3, prima gli stop), sovracampionamento anche del CARTELLO STOP -> esporta fp32+int8
# (come c1, stesso formato per il Pi) -> confronta.py contro c1 sul test fisso -> misure con intervalli (prova pulita) e
# seconda prova (giro 03/12 11:42). Le sessioni del rigioco (03/12 17:13, 17:34) non sono nei dati e sono escluse comunque.
# Regole del Mac: aspetta che non giri nessun altro allenamento MPS, memoria libera > 25%, disco >= 10 GB; watermark MPS bassi.
# Esempio: nohup zsh round5.sh r5c1 --epoche 20 --lr 0.003 > log 2>&1 &
cd "$(dirname "$0")/../../.."                       # projects/asmile
TAG=$1; shift
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
M=training/segmentation/modello_pi
PI=/Users/danielerinaldi/.asmile_seg_models/pi
RUNS=$PI/runs
C1=$RUNS/ddrnet23slim_r4_512x288_c1_guaina
export ASMILE_SEG_DATI=$PI/${DATI:-dati_round5}
export ASMILE_SEG_SPLIT=$PWD/$M/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4
export ASMILE_NO_HAILO=1
MAN=$PWD/training/segmentation/dataset_corridoio/manifest.csv
SOVRA=${SOVRA:-"cose:person=3;cose:child=3;cose:stroller=2;cose:stop line=6;cose:stop sign=6;sfondo:strisce=3;sfondo:tombino=1.5;cose:pothole=2;cose:bicycle=2;cose:motorcycle=1;cose:dog=2;cose:cat=2;cose:bird=2;cose:animal=2"}
libero() {
  pgrep -f "[Pp]ython.*(train_stereo.py|train_seg|train_distanza|modello_pi/train.py|etichetta_sam3|etichetta_round5|seg_teacher)" > /dev/null && return 1
  local f=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
  [ "${f:-0}" -gt 25 ] || return 1
  local g=$(df -g /System/Volumes/Data | awk 'NR==2 {print $4}')
  [ "${g:-0}" -ge 10 ] || return 1
  return 0
}
aspetta() { until libero; do echo "$(date +%H:%M) aspetto: MPS/SAM 3 occupato, memoria <25% o disco <10 GB"; sleep 120; done; }
RETE=ddrnet23slim_r4
OD=$RUNS/${RETE}_512x288_$TAG
mkdir -p $OD $RUNS/round5
aspetta
echo "$(date +%H:%M) parte allenamento $TAG"
nice -n 10 $P -u $M/train.py --rete $RETE --tag $TAG --da $C1/migliore.pt --deboli $C1/risultati.json \
  --manifest $MAN --escludi session_20261203_114254,session_20261203_171330,session_20261203_173452 --sovra-classi "$SOVRA" \
  --peso-bordi 2 --banda-bordi 3 --workers 4 "$@" > $OD/train.log 2>&1 || { echo "allenamento fallito"; tail $OD/train.log; exit 1; }
tail -3 $OD/train.log
echo "$(date +%H:%M) confronta.py contro c1 (test fisso)"
nice -n 10 $P $M/confronta.py $C1 $OD | tee $OD/confronta.txt
aspetta
echo "$(date +%H:%M) esporto"
nice -n 10 $P -u $M/esporta.py $OD/migliore.pt > $OD/esporta.log 2>&1 || { echo "export fallito"; tail $OD/esporta.log; exit 1; }
N=asmile_seg_${RETE}_512x288_61cl_$TAG
echo "$(date +%H:%M) misuro"
ASMILE_SEG_DATI=$PI/dati_round4 nice -n 10 zsh $M/misura_round4.sh $RUNS/round5/${TAG}_pulita.json $PI/${N}_fp32.onnx $PI/${N}_int8.onnx
ASMILE_SEG_DATI=$PI/prova_giro0312 ASMILE_SEG_SPLIT=$PWD/$M/split_giro0312.json nice -n 10 zsh $M/misura_round4.sh $RUNS/round5/${TAG}_giro.json $PI/${N}_fp32.onnx $PI/${N}_int8.onnx
echo "$(date +%H:%M) FATTO $TAG"
