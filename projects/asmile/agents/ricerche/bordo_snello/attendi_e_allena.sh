#!/bin/zsh
# attendi_e_allena.sh — asmile-bordo-snello 09/12: la PROVA CORTA dello studente snello parte DA SOLA appena il Mac e' libero.
# Attende (in background, controllo ogni 60 s) che per 2 controlli di fila non ci siano altri lavori pesanti: bordi_train,
# etichettature SAM 3 (etichetta_*, bordi_etichetta_hr, seg_teacher, maestro_auto) e i miei rigiochi (rigioco_code.sh).
# Poi come bordi_prova.sh: allena (MPS, tetto memoria) -> misure in-process (test fisso, test vero, linea a occhio) -> bordi
# (bordi_misura.py) -> cancello (confronta.py contro c1_rif). Niente export in uso, niente Pi. Copie in bordi/runs/<tag>/.
# Uso: attendi_e_allena.sh [tag=s1_mnv4s_corta] [passi=3000] [rete=snella_mnv4s]
QUI=$(cd "$(dirname "$0")" && pwd); MP=$QUI/../../../training/segmentation/modello_pi
TAG=${1:-s1_mnv4s_corta}; PASSI=${2:-3000}; RETE=${3:-snella_mnv4s}
PY=~/.asmile_depth_venv/bin/python; R=~/.asmile_seg_models/pi/bordi/runs; mkdir -p $R/$TAG
LOG=$R/$TAG/attesa.txt
occupato() { pgrep -f "[b]ordi_train.py|[e]tichetta_|[b]ordi_etichetta_hr|[s]eg_teacher|[m]aestro_auto|[r]igioco_code.sh|[a]llena_snella.py" >/dev/null; }
liberi=0
while (( liberi < 2 )); do
  if occupato; then liberi=0; else liberi=$((liberi + 1)); fi
  (( liberi < 2 )) && sleep 60
done
echo "$(date '+%F %T') Mac libero: parto con $TAG ($RETE, $PASSI passi)" >> $LOG
cd $MP
export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
nice -n 10 $PY -u $QUI/allena_snella.py --tag $TAG --rete $RETE --passi $PASSI --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr 0.005 \
   --kd 1 --loss-hr 1 --extra ~/.asmile_seg_models/pi/bordi/extra0812/extra.jsonl --seme 0 2>&1 | grep -v Warning | tee $R/$TAG/log.txt
ASMILE_SNELLA_IMAGENET=0 nice -n 10 $PY -u -c "
import sys; sys.path.insert(0, '$QUI'); import allena_snella  # registra le reti snelle in reti.RETI
import bordi_misura; sys.argv = ['bordi_misura.py', '$R/$TAG/migliore.pt', '--varianti', 'bordo', '--out', '$R/$TAG/bordi.json']; bordi_misura.main()
" 2>&1 | grep -v "^[0-9]*/" | grep -v Warn > $R/$TAG/bordi.txt
nice -n 10 $PY -u confronta.py $R/c1_rif $R/$TAG 2>&1 | grep -v Warn | tee $R/$TAG/cancello.txt
echo "$(date '+%F %T') FINITO $TAG" >> $LOG
