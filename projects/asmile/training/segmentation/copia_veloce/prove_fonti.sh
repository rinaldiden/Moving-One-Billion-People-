#!/bin/zsh
# prove_fonti.sh — prova le FONTI una alla volta sulla copia veloce (stessa copia di partenza = round4 c1, stesso test vero).
# Un lavoro MPS alla volta: aspetta che non giri SAM 3 / altri allenamenti e che ci sia memoria (regole del Mac, panic 03/12).
# Uso: nohup caffeinate -is zsh training/segmentation/copia_veloce/prove_fonti.sh [tag:fonti ...] > log 2>&1 &
cd "$(dirname "$0")/../../.."                       # projects/asmile
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
C=training/segmentation/copia_veloce
OUT=/Users/danielerinaldi/.asmile_seg_models/pi/copia_veloce
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4
libero() {
  pgrep -f "etichetta_sam3|etichetta_test.py|etichetta_round5|seg_teacher|maestro_auto|modello_pi/train.py|train_stereo|train_distanza|copia_veloce.py" > /dev/null && return 1
  local f=$(memory_pressure | awk -F': ' '/free percentage/ {gsub("%","",$2); print $2}')
  [ "${f:-0}" -gt 25 ] || return 1
  return 0
}
aspetta() { until libero; do echo "$(date +%H:%M) aspetto (MPS occupato o memoria < 25%)"; sleep 60; done; }
LISTA=("$@")
[ ${#LISTA} -eq 0 ] && LISTA=("a_nostri:" "a_nostri_s1:" "b_inet:inet_terra,inet_stop" "c_incolla:incolla" "c_incolla_coco:incolla,ritagli_coco" "e_tutto:inet_terra,inet_stop,incolla,ritagli_coco")
if [ ! -f $OUT/runs/c1_in_uso/test_vero.json ]; then
  aspetta; mkdir -p $OUT/runs/c1_in_uso
  nice -n 10 $P $C/test_vero.py /Users/danielerinaldi/.asmile_seg_models/pi/runs/ddrnet23slim_r4_512x288_c1_guaina/migliore.pt --out $OUT/runs/c1_in_uso/test_vero.json
fi
for x in $LISTA; do
  TAG=${x%%:*}; F=${x#*:}; SEME=0; [[ $TAG == *_s1 ]] && SEME=1
  aspetta
  echo "$(date +%H:%M) parte $TAG (fonti: ${F:-solo nostri})"
  nice -n 10 $P -u $C/copia_veloce.py --tag $TAG --fonti "$F" --seme $SEME 2>&1 | grep -v -i warning
done
echo "$(date +%H:%M) FATTO"
