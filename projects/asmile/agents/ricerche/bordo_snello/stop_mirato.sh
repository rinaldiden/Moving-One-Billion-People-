#!/bin/zsh
# stop_mirato.sh — asmile-bordo-snello 14/12: COPIA di s4m_s0 (Asmile in uso) rifinita sugli stop persi del giro 11/12.
# Stessa ricetta di s4m (KD morbida M3 + SAM 3 + stop x60) + fotogrammi del giro (stop_giro1112.py) a quota fissa, da s4m_s0,
# lr bassa, pochi passi: stessa rete, stesso grafo int8 nhwc_rs (stessi ms). Uso: stop_mirato.sh <tag> <giro.jsonl> <passi> [--no-test]
TS=$1; G=$2; PASSI=$3; shift 3
QUI=$(cd "$(dirname "$0")" && pwd); MP=$QUI/../../../training/segmentation/modello_pi; PY=~/.asmile_depth_venv/bin/python
M=~/.asmile_seg_models/pi/bordo_snello/maestro; R=~/.asmile_seg_models/pi/bordi/runs; O=~/.asmile_seg_models/pi/bordi/onnx; mkdir -p $R/$TS
cd $MP; export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
nice -n 10 $PY -u $QUI/studente_morbido.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr ${LR:-0.001} --passi $PASSI --kd 0 --loss-hr 1 \
   --extra $M/extra_s4m.jsonl --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop ${PESO_STOP:-60} --seme 0 \
   ${=GIRO_ARG:---giro $G} --quota-giro ${QUOTA:-0.15} --da $R/s4m_s0/migliore.pt "$@" 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
ASMILE_ESPORTA_DIR=$O nice -n 10 $PY esporta.py $R/$TS/migliore.pt 2>&1 | grep -E "accordo_int8|miou_prova" > $R/$TS/esporta.txt
nice -n 10 $PY $QUI/chirurgia_uscita.py $O/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8.onnx nhwc_rs 2>&1 | grep -v "W:onnx\|Warn" >> $R/$TS/esporta.txt
echo "FATTO $TS $(date '+%T')" >> $R/$TS/esporta.txt
