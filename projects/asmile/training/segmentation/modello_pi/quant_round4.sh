#!/bin/zsh
# quant_round4.sh <nome_modello> — int8 con la variante 'esclusi' di quantizza.py (strati sensibili in fp32: con c1 accordo
# 0,959 contro 0,946 dell'int8 normale), solo CPU, tetto 3 GB, aspetta disco >= 10 GB; poi misura sulla prova pulita.
# (era uno script di scratchpad del ciclo 1, perso col riavvio del 03/12 18:40: ora sta qui)
M=${0:A:h}
PI=/Users/danielerinaldi/.asmile_seg_models/pi
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
N=$1
export ASMILE_SEG_DATI=$PI/dati_round4 ASMILE_SEG_SPLIT=$M/split_round3.json
OUT=$PI/runs/round4/int8_$N
mkdir -p $OUT
for V in ${VARIANTI:-esclusi}; do
  until [ "$(df -g /System/Volumes/Data | awk 'NR==2 {print $4}')" -ge 10 ]; do sleep 300; done
  echo "$(date +%H:%M) quantizzo $V"; $P -u $M/quantizza.py $PI/${N}_fp32.onnx $OUT $V --n 100 --max-gb 3 2>&1 | grep -v -i warn | tail -2
done
echo "$(date +%H:%M) misuro"
zsh $M/misura_round4.sh $OUT/misura.json $PI/${N}_fp32.onnx $OUT/*_int8.onnx
echo "$(date +%H:%M) FATTO int8"
