#!/bin/zsh
# studente_da_maestro.sh — asmile-bordo-snello 10/12: la STESSA rete di Asmile (c1, ddrnet23slim r4 512x288) rifinita con piu'
# fotogrammi, etichettati dal maestro grande dove SAM 3 non c'e' (strada 3). Uno dopo l'altro, mai insieme ad altri lavori pesanti:
#   1) etichetta_maestro.py: il maestro <tag> etichetta i fotogrammi del dataset senza SAM 3 (niente prova/val/test vero/giri del
#      rigioco: niente fuga di dati);
#   2) extra unico per bordi_train: correzioni di Daniele dell'08/12 (x6, il loro peso di sempre) + fotogrammi del maestro (x1);
#   3) bordi_train.py da c1 con la ricetta f1 (perdita a 1152 sulle SAM 3 piene, kd da c1 lontano dai bordi, classi rare pesate
#      come c1), 10 000 passi; 4) bordi (bordi_misura) e cancello (confronta.py contro c1_rif) come bordi_prova.sh.
# Copia in ~/.asmile_seg_models/pi/bordi/runs/<tag_studente>/: Asmile in uso mai toccata. Uso: studente_da_maestro.sh M3 s3_c1_da_M3
QUI=$(cd "$(dirname "$0")" && pwd); MP=$QUI/../../../training/segmentation/modello_pi
TM=${1:-M3}; TS=${2:-s3_c1_da_$TM}; PASSI=${3:-10000}; SEME=${4:-0}
# CON_DANIELE=0 (10/12, PASSA parziale di asmile-bordo-misura): extra0812 ha fotogrammi di 165941/171444, giri del RIGIOCO -> fuga di
# dati. Con 0 si usano solo i fotogrammi del maestro (che escludono gia' tutti i giri del rigioco).
CON_DANIELE=${CON_DANIELE:-1}
PY=~/.asmile_depth_venv/bin/python; M=~/.asmile_seg_models/pi/bordo_snello/maestro; R=~/.asmile_seg_models/pi/bordi/runs
mkdir -p $R/$TS; LOG=$R/$TS/catena.txt
occupato() { pgrep -f "[b]ordi_train.py|[e]tichetta_sam3|[b]ordi_etichetta_hr|[s]eg_teacher|[m]aestro_auto|[a]llena_snella.py|[m]aestro_grande.py|[f]usa_A.py" >/dev/null; }
while occupato; do sleep 60; done
echo "$(date '+%F %T') 1) etichette del maestro $TM" >> $LOG
[[ -s $M/pseudo_$TM/extra.jsonl && $(wc -l < $M/pseudo_$TM/extra.jsonl) -ge 3600 ]] || \
PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4 nice -n 10 $PY -u $QUI/etichetta_maestro.py --testa $M/$TM --tag $TM 2>&1 | grep -v "Warn\|Loading\|NOTE" >> $LOG
X=$M/pseudo_$TM/extra.jsonl; [[ -s $X ]] || { echo "nessuna etichetta del maestro: stop" >> $LOG; exit 1; }
if [[ $CON_DANIELE == 1 ]]; then
  C=$M/pseudo_$TM/extra_con_daniele.jsonl
  { for i in 1 2 3 4 5 6; do cat ~/.asmile_seg_models/pi/bordi/extra0812/extra.jsonl; done; cat $X; } > $C
else
  C=$X
fi
echo "$(date '+%F %T') 2) extra: $(wc -l < $C) righe ($(wc -l < $X) del maestro)" >> $LOG
while occupato; do sleep 60; done
cd $MP
export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
echo "$(date '+%F %T') 3) allenamento $TS da c1, $PASSI passi" >> $LOG
nice -n 10 $PY -u bordi_train.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr 0.005 --passi $PASSI --kd 1 --loss-hr 1 \
   --extra $C --peso-extra 1 --seme $SEME 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
echo "$(date '+%F %T') 4) bordi e cancello" >> $LOG
nice -n 10 $PY -u bordi_misura.py $R/$TS/migliore.pt --varianti bordo --out $R/$TS/bordi.json 2>&1 | grep -v "^[0-9]*/" | grep -v Warn > $R/$TS/bordi.txt
nice -n 10 $PY -u confronta.py $R/c1_rif $R/$TS 2>&1 | grep -v Warn > $R/$TS/cancello.txt
echo "$(date '+%F %T') FINITO" >> $LOG
