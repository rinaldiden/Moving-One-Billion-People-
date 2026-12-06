#!/bin/bash
# bordi_prova.sh <tag> [argomenti di bordi_train.py] — una prova dei BORDI sulla COPIA (BORDI_REGISTRO.md):
# allena da c1 (MPS, tetto memoria), misura test fisso + test vero + linea a occhio, bordi (bordi_misura.py, CPU),
# cancello confronta.py contro c1 rifatta nello stesso ambiente (bordi/runs/c1_rif). Niente export, niente Pi.
set -u
cd "$(dirname "$0")"
TAG=$1; shift
PY=~/.asmile_depth_venv/bin/python
R=~/.asmile_seg_models/pi/bordi/runs
export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$PWD/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
mkdir -p $R/$TAG
if pgrep -f "[Pp]ython.*(bordi_etichetta_hr|bordi_visivo.py --etichetta|etichetta_sam3|seg_teacher|maestro_auto)" >/dev/null; then echo "SAM 3 in corso: non alleno su MPS"; exit 2; fi
nice -n 10 $PY -u bordi_train.py --tag $TAG "$@" 2>&1 | grep -v Warning | tee $R/$TAG/log.txt
nice -n 10 $PY -u bordi_misura.py $R/$TAG/migliore.pt --varianti bordo --out $R/$TAG/bordi.json 2>&1 | grep -v "^[0-9]*/" | grep -v Warn > $R/$TAG/bordi.txt
nice -n 10 $PY -u confronta.py $R/c1_rif $R/$TAG 2>&1 | grep -v Warn | tee $R/$TAG/cancello.txt
