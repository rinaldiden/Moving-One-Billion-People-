#!/bin/zsh
# notte.sh — RETE INTERA di Asmile (21/12 sera, Daniele: «DEVE uscire NETTAMENTE MIGLIORE di quella che ci gira ora»).
# 1) aspetta che il maestro abbia finito 113424, 165542, 170120 e che nessun seg_teacher_student.py giri (controllo ogni 10 min);
# 2) cache stereo + etichette cordolo + set a 61 classi; 3) due semi da s4m_s0 (ricetta s4m + set nuovo a quota fissa), MPS col
# lucchetto del maestro; 4) export int8 nhwc_rs come la rete in uso; 5) esame, banco stop, ms, verdetto col criterio scritto prima.
# Niente Pi. Uso: nohup zsh notte.sh > ~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; PY=~/.asmile_depth_venv/bin/python
TC=$ASM/training/segmentation/testa_cordoli; BS=$ASM/agents/ricerche/bordo_snello; MP=$ASM/training/segmentation/modello_pi
OUT=~/.asmile_seg_models/pi/bordo_snello/rete_intera; M=~/.asmile_seg_models/pi/bordo_snello/maestro
R=~/.asmile_seg_models/pi/bordi/runs; O=~/.asmile_seg_models/pi/bordi/onnx
SESS=(session_20261221_113424 session_20261221_165542 session_20261221_170120)
echo "inizio $(date '+%F %T')"
while true; do
  occupato=0
  pgrep -f seg_teacher_student.py >/dev/null && occupato=1
  for s in $SESS; do ls $ASM/training/perception_pipeline/coda_maestro/ 2>/dev/null | grep -q "$s" && occupato=1; done
  [ $occupato = 0 ] && break
  echo "$(date '+%T') il maestro lavora ancora: aspetto 10 min"; sleep 600
done
echo "maestro libero $(date '+%T')"
for s in $SESS; do nice -n 10 $PY $TC/cordoli_estrai.py $s --hz 2 --rifai 2>&1 | grep -E "fatti|niente|Error|Trace"; done
nice -n 10 $PY $TC/cordoli_testa.py set 2>&1 | grep -E "^set|Error|Trace"
nice -n 10 $PY $QUI/prepara_set.py 2>&1 | grep -E "^set|Error|Trace"
cd $MP; export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
for seme in 0 1; do
  TS=ri21_s$seme; mkdir -p $R/$TS $OUT/$TS
  echo "allena $TS $(date '+%T')"
  nice -n 10 $PY -u $BS/studente_morbido.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr ${LR:-0.001} --passi ${PASSI:-8000} \
     --kd 0 --loss-hr 1 --extra $M/extra_s4m.jsonl --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop 60 \
     --seme $seme --giro $OUT/allena.jsonl --quota-giro ${QUOTA:-0.35} --da $R/s4m_s0/migliore.pt 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
  ASMILE_ESPORTA_DIR=$O nice -n 10 $PY esporta.py $R/$TS/migliore.pt 2>&1 | grep -E "accordo_int8|miou_prova" > $R/$TS/esporta.txt
  nice -n 10 $PY $BS/chirurgia_uscita.py $O/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8.onnx nhwc_rs 2>&1 | grep -v "W:onnx\|Warn" >> $R/$TS/esporta.txt
  ON=~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8_nhwc_rs.onnx
  cp $ON ~/.asmile_seg_models/pi/bordo_snello/rete_intera/$TS/ 2>/dev/null
  nice -n 10 $PY $QUI/valuta_rete.py $ON --out $OUT/$TS/valuta_rete.json 2>&1 | grep -v "WARN\|Removing" > $OUT/$TS/valuta.log
  nice -n 10 $PY $QUI/stop_ms.py $ON $OUT/$TS 2>&1 | grep -v "WARN\|Removing" > $OUT/$TS/stop_ms.log
  $PY $QUI/giudica.py $OUT/$TS 2>&1 | tee $OUT/$TS/verdetto.txt
  echo "fatto $TS $(date '+%T')"
done
echo "FINITO $(date '+%F %T')"
