#!/bin/zsh
# dopo_notte.sh — STOP (D062) in coda alla rete intera, mai insieme (un lavoro pesante alla volta sul Mac).
# 1) aspetta che notte.sh della rete intera scriva FINITO (controllo ogni 10 min) e che il maestro non lavori;
# 2) riallena la testa stop (riallena_testa.py --forza: Asmile in uso congelato, set del maestro con le etichette del 21/12 ripulite
#    dalle strisce pedonali) col suo cancello scritto prima (piu' stop presi fuori allenamento, falsi davanti non di piu');
# 3) misura il banco stop (giro 11/12 + fisso) delle reti uscite dalla notte, se non c'e' gia' (stop_ms.py lo fa dentro notte.sh).
# Niente Pi. Uso: nohup zsh dopo_notte.sh > ~/.asmile_seg_models/pi/bordo_snello/set_stop/dopo_notte.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; PY=~/.asmile_depth_venv/bin/python
NL=~/.asmile_seg_models/pi/bordo_snello/rete_intera/notte.log
echo "inizio $(date '+%F %T')"
while true; do
  # 21/12: notte.sh rilanciato riscrive notte.log; il FINITO di un giro vecchio non basta -> anche nessun notte.sh vivo
  if grep -q "^FINITO" $NL 2>/dev/null && ! pgrep -f "notte.sh|seg_teacher_student.py|studente_morbido.py" >/dev/null; then break; fi
  echo "$(date '+%T') la rete intera o il maestro lavorano: aspetto 10 min"; sleep 600
done
echo "Mac libero $(date '+%T')"
cd $ASM/training/perception_pipeline/stop
nice -n 10 $PY riallena_testa.py --forza 2>&1 | grep -v "WARN\|Removing\|W:onnx"
echo "FINITO $(date '+%F %T')"
