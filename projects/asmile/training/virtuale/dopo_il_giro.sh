#!/bin/bash
# dopo_il_giro.sh — dopo ogni giro di #001 (notte 01/12, mandato Daniele: "automatizzare ancora meglio i giri"):
#  1. scarica dal Pi (sola lettura, rsync) i registri nuovi di avoid_collision, seg_ombra, ombra_giro e limiter
#  2. rigioca la policy deterministica su ogni registro avoid nuovo (training/virtuale/rigioca_policy.py)
#  2b. CONFRONTO CON DANIELE (confronto_con_daniele.py): le sue frenate vere (sensori -> estrai_manovre_001.py) contro
#      policy e avoid in ombra; i disaccordi diventano esempi difficili (aggiungi_difficili.py, priorita' massima)
#  3. riassume ogni registro seg_ombra (riassunto_seg_ombra.py)
#  4. scrive agents/rapporti/dopo_il_giro_<data>.md
# Non tocca il Pi (solo lettura). Uso: HOST=asmile bash training/virtuale/dopo_il_giro.sh
set -u
cd "$(dirname "$0")/../.."                                   # projects/asmile
H=asmile@${HOST:-asmile-001}   # alias ssh del Mac (~/.ssh/config)
PY=$HOME/.asmile_depth_venv/bin/python
DST=asmile-loggers/asmile-001/registri_ombra
mkdir -p $DST/avoid_collision $DST/seg_ombra $DST/limiter_v3
rsync -a --ignore-existing -e "ssh -o ConnectTimeout=8" "$H:/data/logging/avoid_collision/*.jsonl" $DST/avoid_collision/ 2>/dev/null
rsync -a --ignore-existing -e "ssh -o ConnectTimeout=8" "$H:/data/logging/seg_ombra/*.jsonl" $DST/seg_ombra/ 2>/dev/null
rsync -a --ignore-existing -e "ssh -o ConnectTimeout=8" "$H:/data/logging/limiter_v3/*.jsonl" $DST/limiter_v3/ 2>/dev/null
rsync -a -e "ssh -o ConnectTimeout=8" "$H:/data/logging/ombra_giro.log" $DST/ 2>/dev/null
mkdir -p $DST/switch
rsync -a -e "ssh -o ConnectTimeout=8" "$H:/data/logging/switch/" $DST/switch/ 2>/dev/null     # interruttore (REGOLA 02/12)
# 02/12: anche i sensori del giro, per estrarre le frenate VERE di Daniele e confrontarle con l'ombra
mkdir -p asmile-loggers/asmile-001/_sensors/sensors
rsync -a --ignore-existing -e "ssh -o ConnectTimeout=8" "$H:/data/logging/sensors/" asmile-loggers/asmile-001/_sensors/sensors/ 2>/dev/null
PYPD=$(for c in /opt/homebrew/bin/python3.14 /opt/homebrew/bin/python3 /opt/homebrew/bin/python3.13 $PY; do [ -x $c ] && $c -c "import numpy, pandas, scipy" 2>/dev/null && echo $c && break; done)
nice -n 10 $PYPD training/set_manovre/estrai_manovre_001.py >/dev/null 2>&1 || echo "estrai_manovre fallito (frenate di Daniele non aggiornate)"
R=agents/rapporti/dopo_il_giro_$(date +%Y%m%d_%H%M).md
FATTI=$DST/.rigiocati
touch $FATTI
{
  echo "# Dopo il giro $(date '+%d/%m %H:%M') — #001"
  echo
  for f in $(ls -t $DST/avoid_collision/*.jsonl 2>/dev/null); do
    grep -qx "$(basename $f)" $FATTI && continue
    [ $(grep -c '"campione"' $f) -lt 50 ] && continue
    $PY training/virtuale/rigioca_policy.py "$f" | sed -n 1,20p; echo
    ${PYPD:-$PY} training/virtuale/confronto_con_daniele.py "$f"; echo
    basename $f >> $FATTI
  done
  for f in $(ls -t $DST/seg_ombra/*.jsonl 2>/dev/null); do
    grep -qx "$(basename $f)" $FATTI && continue
    $PY training/virtuale/riassunto_seg_ombra.py "$f"; echo
    basename $f >> $FATTI
  done
  echo "## ombra_giro (ultime righe)"; tail -15 $DST/ombra_giro.log 2>/dev/null | sed 's/^/    /'
} > $R
echo "rapporto: $R"
