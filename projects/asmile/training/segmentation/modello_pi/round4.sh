#!/bin/zsh
# round4.sh <tag> <dati> [argomenti in piu' per train.py...] — UN ciclo del round4 (03/12): allena -> esporta fp32+int8 ->
# misura sulla prova #001 (stessa di round2/round3) con conteggi per immagine. Da lanciare con nohup (i job in background
# degli agenti muoiono a fine turno).
# Regole del Mac (kernel panic 03/12): aspetta che non giri nessun altro allenamento MPS, memoria libera > 25%, disco >= 10 GB
# (controllo ogni 5 minuti, prima di OGNI passo); watermark MPS bassi; checkpoint solo migliore.pt e ultimo.pt.
# Esempio: nohup zsh round4.sh c1_guaina dati_round4 --da <r3>/migliore.pt --epoche 30 --lr 0.003 > log 2>&1 &
cd "$(dirname "$0")/../../.."                       # projects/asmile
TAG=$1; DATI=$2; shift 2
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
M=training/segmentation/modello_pi
PI=/Users/danielerinaldi/.asmile_seg_models/pi
RUNS=$PI/runs
export ASMILE_SEG_DATI=$PI/$DATI
export ASMILE_SEG_SPLIT=$PWD/$M/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4
export ASMILE_NO_HAILO=1
MAN=/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/training/segmentation/dataset_corridoio/manifest.csv
SOVRA="cose:person=3;cose:child=3;cose:stroller=2;cose:stop line=6;sfondo:strisce=3;sfondo:tombino=1.5;cose:pothole=2;cose:bicycle=2;cose:motorcycle=1;cose:dog=2;cose:cat=2;cose:bird=2;cose:animal=2"
libero() {
  pgrep -f "train_stereo.py|train_seg|train_distanza|modello_pi/train.py|prova_giro.py etichetta" > /dev/null && return 1
  local f=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
  [ "${f:-0}" -gt 25 ] || return 1
  local g=$(df -g /System/Volumes/Data | awk 'NR==2 {print $4}')
  [ "${g:-0}" -ge 10 ] || return 1
  return 0
}
aspetta() { until libero; do echo "$(date +%H:%M) aspetto: MPS occupato, memoria <25% o disco <10 GB ($(df -g /System/Volumes/Data | awk 'NR==2 {print $4}') GB)"; sleep 300; done; }
RETE=${RETE:-ddrnet23slim_r4}
OD=$RUNS/${RETE}_512x288_$TAG
mkdir -p $OD
aspetta
echo "$(date +%H:%M) parte allenamento $TAG"
$P -u $M/train.py --rete $RETE --tag $TAG --deboli $RUNS/ddrnet23slim_r4_512x288_round3/risultati.json \
  --manifest $MAN --escludi session_20261203_114254 --sovra-classi "$SOVRA" --peso-bordi 2 --banda-bordi 3 --workers 4 "$@" \
  > $OD/train.log 2>&1 || { echo "allenamento fallito"; exit 1; }
tail -3 $OD/train.log
aspetta
echo "$(date +%H:%M) esporto"
$P -u $M/esporta.py $OD/migliore.pt > $OD/esporta.log 2>&1 || { echo "export fallito"; tail $OD/esporta.log; exit 1; }
N=asmile_seg_${RETE}_512x288_61cl_$TAG
aspetta
echo "$(date +%H:%M) misuro"
ASMILE_SEG_DATI=$PI/dati_round3 zsh $M/misura_round4.sh $RUNS/round4/$TAG.json $PI/${N}_fp32.onnx $PI/${N}_int8.onnx      # prova originale
ASMILE_SEG_DATI=$PI/dati_round4 zsh $M/misura_round4.sh $RUNS/round4/${TAG}_pulita.json $PI/${N}_fp32.onnx $PI/${N}_int8.onnx  # prova pulita (guaina)
echo "$(date +%H:%M) FATTO $TAG"
