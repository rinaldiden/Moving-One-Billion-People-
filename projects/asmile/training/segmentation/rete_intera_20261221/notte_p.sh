#!/bin/zsh
# notte_p.sh — copia di notte.sh per P1/P2 (21/12 notte; notte.sh e' in corsa e non si tocca): SEMI, FINE_ENTRO e DURATA_MIN.
# notte.sh — RETE INTERA di Asmile (21/12 sera, Daniele: «DEVE uscire NETTAMENTE MIGLIORE di quella che ci gira ora»).
# 1) aspetta che il maestro abbia finito 113424, 165542, 170120 e che nessun seg_teacher_student.py giri (controllo ogni 10 min);
# 2) cache stereo + etichette cordolo + set a 61 classi; 3) due semi da s4m_s0 (ricetta s4m + set nuovo a quota fissa), MPS col
# lucchetto del maestro; 4) export int8 nhwc_rs come la rete in uso; 5) esame, banco stop, ms, verdetto col criterio scritto prima.
# 2o tentativo (21/12 notte): TAG=ri21b STUDENTE=$QUI/studente_ri.py QUOTA=0.65 EXTRA_ARGS="--kd-uso 1 --kd-maestro-via 45,46".
# Niente Pi. SALTA_SET=1 = set gia' pronto (salta cache/etichette, fa solo il controllo fuga). Esce con ERRORE (mai FINITO) se il
# set ha fughe o un allenamento/export manca. Aspetta anche la testa stop (dopo_notte.sh): un allenamento alla volta. Uso: nohup zsh notte.sh > ~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; PY=~/.asmile_depth_venv/bin/python
TC=$ASM/training/segmentation/testa_cordoli; BS=$ASM/agents/ricerche/bordo_snello; MP=$ASM/training/segmentation/modello_pi
OUT=~/.asmile_seg_models/pi/bordo_snello/rete_intera; M=~/.asmile_seg_models/pi/bordo_snello/maestro
R=~/.asmile_seg_models/pi/bordi/runs; O=~/.asmile_seg_models/pi/bordi/onnx
SESS=(session_20261221_113424 session_20261221_165542 session_20261221_170120)
echo "inizio $(date '+%F %T')"
while true; do
  occupato=0
  pgrep -f seg_teacher_student.py >/dev/null && occupato=1
  pgrep -f "dopo_notte.sh|studente_morbido.py|riallena_testa.py" >/dev/null && occupato=1
  for s in $SESS; do ls $ASM/training/perception_pipeline/coda_maestro/ 2>/dev/null | grep -q "$s" && occupato=1; done
  [ $occupato = 0 ] && break
  echo "$(date '+%T') il maestro lavora ancora: aspetto 10 min"; sleep 600
done
echo "maestro libero $(date '+%T')"
if [ -n "$FINE_ENTRO" ]; then                     # 21/12: il Mac va lasciato alla catena stop entro FINE_ENTRO (es. 05:00)
  ora=$(date +%s); fine=$(date -j -f "%Y-%m-%d %H:%M" "$(date -v+$( [ $(date +%H) -ge 12 ] && echo 1 || echo 0 )d +%F) $FINE_ENTRO" +%s)
  if [ $(( ora + ${DURATA_MIN:-60} * 60 )) -gt $fine ]; then echo "RIMANDATO $TAG $(date '+%T'): non finisce entro $FINE_ENTRO (servono ~${DURATA_MIN:-60} min)"; exit 3; fi
fi
if [ -z "$SALTA_SET" ]; then
for s in $SESS; do nice -n 10 $PY $TC/cordoli_estrai.py $s --hz 2 --rifai 2>&1 | grep -E "fatti|niente|Error|Trace"; done
nice -n 10 $PY $TC/cordoli_testa.py set 2>&1 | grep -E "^set|Error|Trace"
nice -n 10 $PY $QUI/prepara_set.py 2>&1 | grep -E "^set|fuga|FUGA|Error|Trace"
fi
# 21/12 notte: la prima notte studente_morbido.py si e' rifiutato (FUGA DI DATI: giri del rigioco nel set) e la catena ha scritto
# FINITO lo stesso. Ora: controllo della fuga PRIMA, e se l'allenamento non produce il modello ci si ferma con un ERRORE.
$PY $QUI/prepara_set.py --controlla || { echo "ERRORE $(date '+%T'): fuga di dati nel set (allena.jsonl): niente allenamento"; exit 1; }
cd $MP; export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
for seme in ${=SEMI:-0 1}; do
  TS=${TAG:-ri21}_s$seme; mkdir -p $R/$TS $OUT/$TS; rm -f $R/$TS/migliore.pt
  echo "allena $TS $(date '+%T')"
  nice -n 10 $PY -u ${STUDENTE:-$BS/studente_morbido.py} --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr ${LR:-0.001} --passi ${PASSI:-8000} \
     --kd 0 --loss-hr 1 --extra $M/extra_s4m.jsonl --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop 60 \
     --seme $seme --giro $OUT/allena.jsonl --quota-giro ${QUOTA:-0.35} --da $R/s4m_s0/migliore.pt ${=EXTRA_ARGS} 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
  if [ ! -s $R/$TS/migliore.pt ] || grep -q "FUGA DI DATI\|Traceback" $R/$TS/log.txt; then
    echo "ERRORE $(date '+%T'): allenamento $TS fallito, niente export ne' giudizio. Ultime righe del log:"; tail -5 $R/$TS/log.txt; exit 1
  fi
  ASMILE_ESPORTA_DIR=$O nice -n 10 $PY esporta.py $R/$TS/migliore.pt 2>&1 | grep -E "accordo_int8|miou_prova" > $R/$TS/esporta.txt
  nice -n 10 $PY $BS/chirurgia_uscita.py $O/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8.onnx nhwc_rs 2>&1 | grep -v "W:onnx\|Warn" >> $R/$TS/esporta.txt
  ON=~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8_nhwc_rs.onnx
  [ -s $ON ] || { echo "ERRORE $(date '+%T'): export di $TS mancante ($ON)"; exit 1; }
  cp $ON ~/.asmile_seg_models/pi/bordo_snello/rete_intera/$TS/ 2>/dev/null
  nice -n 10 $PY $QUI/valuta_rete.py $ON --out $OUT/$TS/valuta_rete.json 2>&1 | grep -v "WARN\|Removing" > $OUT/$TS/valuta.log
  nice -n 10 $PY $QUI/stop_ms.py $ON $OUT/$TS 2>&1 | grep -v "WARN\|Removing" > $OUT/$TS/stop_ms.log
  $PY $QUI/giudica.py $OUT/$TS 2>&1 | tee $OUT/$TS/verdetto.txt
  echo "fatto $TS $(date '+%T')"
done
echo "FINITO $(date '+%F %T')"
