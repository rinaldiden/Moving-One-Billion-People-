#!/bin/zsh
# catena_notte.sh — 21/12 ~23:15, Daniele: «riprende quando i video con gli stop del logger02 sono finiti».
# 1) aspetta che il riscarico del logger02 da TeraBox (riscarica.py) sia finito e che il maestro dei logger abbia segmentato
#    tutti i video del logger02 (video_da_fare vuoto) e che nessun SAM 3 giri; 2) notte.sh (rete intera ri21b, poi P0);
#    3) coda_p2.sh (P1, P2) senza scadenza. Il nome contiene "notte.sh": stop_logger02.sh aspetta finché la catena è viva.
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..
echo "catena: inizio $(date '+%F %T')"
while true; do
  occ=""
  pgrep -f "riscarica.py" >/dev/null && occ="$occ riscarico"
  pgrep -f "seg_teacher_student.py" >/dev/null && occ="$occ SAM3"
  n=$(cd $ASM && python3 -c "import sys;sys.path.insert(0,'training/perception_pipeline');import maestro_logger as M;print(sum(1 for _ in M.video_da_fare('logger02')))" 2>/dev/null || echo 1)
  [ "$n" != "0" ] && occ="$occ video_logger02=$n"
  [ -z "$occ" ] && break
  echo "$(date '+%T') catena aspetta:$occ"; sleep 600
done
echo "catena: video stop del logger02 finiti $(date '+%T'): parte la rete"
# 21/12 23:20 (asmile-bordo-snello): notte.sh SENZA variabili rifaceva il 1o tentativo (ri21, quota 0,35, studente_morbido) e ne
# sovrascriveva i risultati; il 2o tentativo deciso e' ri21b: studente_ri.py, quota 0,65, KD dalla rete in uso, M3 spento su 45,46.
TAG=ri21b STUDENTE=$QUI/studente_ri.py QUOTA=0.65 EXTRA_ARGS="--kd-uso 1 --kd-maestro-via 45,46" SALTA_SET=1 zsh $QUI/notte.sh
echo "catena: notte.sh uscita $? $(date '+%T')"
zsh $QUI/coda_p2.sh notte.sh 0
echo "catena: FINITA $(date '+%F %T')"
