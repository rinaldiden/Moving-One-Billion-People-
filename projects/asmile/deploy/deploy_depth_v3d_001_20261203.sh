#!/bin/bash
# deploy_depth_v3d_001_20261203.sh — cambia SOLO il modello della depth di Asmile su #001: fine4 -> fine4_v3d (03/12, impara anche
# il lontano: in fondo alle vie non vede piu' muri/persone a 1-2 m; esame del metro 1,7%; PASSA parziale di asmile-occhio = OMBRA).
# Copia il modello in /data/asmile/modelli (il vecchio resta) e il manifesto config/asmile_001.json (vista viva + /media/root-ro,
# .bak_v3d, md5 confrontati). Poi PROVA della catena sul Pi senza camere. Nessun riavvio: Asmile legge il manifesto al prossimo
# ciclo dell'interruttore (Daniele). NON tocca: freno, sterzo, limiter, master_switch, soglie, comanda (resta false).
# Rollback: ROLLBACK=1 bash deploy/deploy_depth_v3d_001_20261203.sh  (rimette il manifesto di prima = fine4)
# Uso: HOST=asmile bash deploy/deploy_depth_v3d_001_20261203.sh
set -euo pipefail
PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi"; exit 1; }
cd "$(dirname "$0")/.."                                      # projects/asmile
H=${HOST:-asmile}; R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile; MD=$HOME/.asmile_seg_models/pi
F=config/asmile_001.json; M=asmile_piccolino_stereo_fine4_v3d.onnx; ROLL=${ROLLBACK:-0}
if [ $ROLL != 1 ]; then
  [ -f $MD/$M ] || { echo "manca $M"; exit 1; }
  grep -q '"comanda": true' $F && { echo "STOP: comanda true nel manifesto"; exit 1; }
  grep -q "\"$M\"" $F || { echo "STOP: il manifesto non punta a $M"; exit 1; }
  ssh $H "t=\$(vcgencmd measure_temp | tr -dc 0-9.); awk -v t=\$t 'BEGIN{exit !(t < 78)}' || { echo STOP: Pi a \$t gradi; exit 1; }; lib=\$(df -Pm /data | awk 'NR==2{print \$4}'); [ \$lib -ge 1024 ] || { echo STOP: /data pieno; exit 1; }"
  scp -q $MD/$M $H:/data/asmile/modelli/
  a=$(md5 -q $MD/$M); b=$(ssh $H "md5sum /data/asmile/modelli/$M | cut -c1-32"); [ "$a" = "$b" ] || { echo "STOP: md5 del modello diverso"; exit 1; }
  scp -q $F $H:/tmp/asmile_001.json.nuovo
fi
printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c '
set -e
mount -o remount,rw /media/root-ro; trap \"sync; mount -o remount,ro /media/root-ro\" EXIT
for base in \"\" /media/root-ro; do
  d=\$base$R/$F
  if [ $ROLL = 1 ]; then cp -p \$d.bak_v3d \$d
  else [ -f \$d.bak_v3d ] || cp -p \$d \$d.bak_v3d; cp /tmp/asmile_001.json.nuovo \$d; chown asmile:asmile \$d; fi
done
a=\$(md5sum $R/$F | cut -c1-32); b=\$(md5sum /media/root-ro$R/$F | cut -c1-32); [ \$a = \$b ] || { echo md5 diversi; exit 1; }
'"
# condizione 2 di asmile-sicurezza: il manifesto sul Pi deve essere identico alla sorgente del Mac
if [ $ROLL != 1 ]; then s=$(md5 -q $F); p=$(ssh $H "md5sum $R/$F | cut -c1-32"); [ "$s" = "$p" ] || { echo "STOP: manifesto sul Pi diverso dalla sorgente -> ROLLBACK=1"; exit 1; }; fi
[ $ROLL = 1 ] && { echo "rollback fatto: al prossimo ciclo dell'interruttore torna fine4"; exit 0; }
echo "== prova della catena sul Pi (senza camere) col manifesto nuovo"
ssh $H "cd $R/pi/autonomous && nice -n 19 taskset -c 3 /data/seg/venv/bin/python -m asmile --prova 30 --registro /tmp/asmile_prova 2>&1 | grep -v -i warn | tail -3" | tee /tmp/asmile_prova_v3d.txt
grep -q '"errori": 0' /tmp/asmile_prova_v3d.txt || { echo "STOP: la prova non passa -> ROLLBACK=1"; exit 1; }
echo "installato e provato: Asmile usa la v3d al prossimo ciclo dell'interruttore"
