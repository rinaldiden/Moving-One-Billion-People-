#!/bin/zsh
# aggiorna_modello.sh — AGGIORNA il modello Pi coi giri nuovi e le regole nuove (Daniele 01/12: "pronti ad aggiornare il modello
# con nuovi dati e regole che arriveranno dalle guide"). Un comando, in fila, un solo SAM 3 alla volta (lucchetto coda_maestro):
#   1. costruisci.py --solo-nuove   fotogrammi delle sessioni nuove sul Mac, in coda al manifest (le vecchie restano)
#   2. aggiungi_stop.py             fotogrammi in piu' attorno alle linee di stop (salta quelli che ci sono gia')
#   2b. aggiungi_difficili.py       ESEMPI DIFFICILI: 5 s attorno a scatti di avoid e stop/frenate/sterzate di Daniele (peso x3)
#   3. etichetta_sam3.py            etichette SAM 3 solo dei fotogrammi nuovi (riprende dall'indice), poi --solo-extra
#   4. correggi_daniele.py          le risposte di Daniele ai casi dubbi / regole nuove su TUTTE le etichette
#   5. train.py --da <in uso>       riparte dai pesi del modello in uso, piu' peso alle classi che vede meno
#   6. confronta.py                 stesso test fisso: MEGLIO/UGUALE/PEGGIO; se PEGGIO si ferma qui, il modello in uso resta
#   7. esporta.py                   ONNX fp32 + INT8 (nome col giro) per la prova sul Pi
# NON manda niente sul Pi e NON cambia il modello in uso da solo: stampa il verdetto, la prova sul Pi la si lancia a parte
# (prova_pi.sh) e la strada la decide Daniele. Regole nuove dai casi dubbi: vanno scritte in correggi_daniele.py (generali)
# o etichetta_sam3.py (pittura), poi si rilancia questo script.
# Uso: training/segmentation/modello_pi/aggiorna_modello.sh [--epoche N]     (in uso = ~/.asmile_seg_models/pi/IN_USO)
set -e
cd "$(dirname "$0")/../../.."                       # projects/asmile
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
M=training/segmentation/modello_pi
RUNS=~/.asmile_seg_models/pi/runs
EPOCHE=20; [ "$1" = "--epoche" ] && EPOCHE=$2
IN_USO=$(cat ~/.asmile_seg_models/pi/IN_USO)       # cartella del run in uso (es. .../ddrnet23slim_512x288_round2)
TAG=agg_$(date +%Y%m%d_%H%M)
NUOVO=$RUNS/ddrnet23slim_512x288_$TAG
LOG=$RUNS/$TAG.log
echo "== aggiorno da $IN_USO -> $NUOVO (log $LOG)"
{
  $P -u training/segmentation/dataset_corridoio/costruisci.py --solo-nuove
  $P -u training/segmentation/dataset_corridoio/aggiungi_stop.py
  $P -u training/segmentation/dataset_corridoio/aggiungi_difficili.py --max-fotogrammi 1500
  $P -u $M/etichetta_sam3.py
  $P -u $M/etichetta_sam3.py --solo-extra
  $P -u $M/correggi_daniele.py
  $P -u $M/train.py --rete ddrnet23slim --epoche $EPOCHE --lr 0.003 --tag $TAG --da $IN_USO/migliore.pt --deboli $IN_USO/risultati.json
} >> $LOG 2>&1
if $P $M/confronta.py $IN_USO $NUOVO | tee -a $LOG; then
  $P -u $M/esporta.py $NUOVO/migliore.pt >> $LOG 2>&1
  echo "== esportato: ~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_${TAG}_int8.onnx"
  echo "== per metterlo in uso dopo la prova sul Pi:  echo $NUOVO > ~/.asmile_seg_models/pi/IN_USO"
  echo "== poi ritara il cancello SAM 3 del maestro col modello nuovo (si accende da solo se salta senza perdere pericoli):"
  echo "   $P $M/cancello_sam3.py --tara"
else
  echo "== PEGGIO del modello in uso: resta $IN_USO (dettagli in $NUOVO/confronto.json)"
  exit 1
fi
