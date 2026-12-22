#!/bin/zsh
# passi 1-2 Fonderia 22/12 in fila (un lavoro pesante alla volta): aspetta passo1_etichetta, poi metro, poi SAM 3.
L=~/.asmile_seg_models/pi/bordo_snello/visione_passi12
PY=~/.asmile_depth_venv/bin/python
cd "$(dirname $0)"
while pgrep -f passo1_etichetta.py >/dev/null; do sleep 20; done
$PY passo1_metro.py > $L/passo1_metro.log 2>&1 || echo "ERRORE metro" >> $L/catena.log
$PY passo2_sam3.py > $L/passo2_sam3.log 2>&1 || echo "ERRORE sam3" >> $L/catena.log
echo FINE $(date) >> $L/catena.log
