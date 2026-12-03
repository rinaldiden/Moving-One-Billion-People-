#!/bin/bash
# deploy_asmile_001_20261203.sh — ASMILE a bordo di #001: un processo che apre le camere, registra i video del maestro, vede
# (depth stereo fine4 1,9% all'esame del metro + segmentazione) e decide IN OMBRA (Daniele 03/12: "e' cosi' che costruiamo il
# vero sw di Asmile").
# Installa in modo PERSISTENTE (vista viva + /media/root-ro, .bak_20261203, md5 confrontati): pi/autonomous/asmile/* (pacchetti),
# pi/autonomous/piccolino/oggetti.py, config/asmile_001.json (manifesto), classi_pi.json, dual_cam_recorder.py (flag
# /data/asmile_bordo -> exec di Asmile), ombra_giro.sh (con il flag non lancia avoid/seg_ombra a parte). Modelli in
# /data/asmile/modelli. Poi PROVA della catena sul Pi senza camere (python -m asmile --prova): se non passa, niente flag.
# Il flag /data/asmile_bordo lo crea solo con ATTIVA=1; Asmile entra al prossimo ciclo dell'interruttore (lo fa Daniele).
# NON tocca: speed_limiter_v3/*, master_switch.py, freno, sterzo, soglie. Comanda=false (limiter in ombra). Nessun riavvio.
# Rollback: ROLLBACK=1 bash deploy/deploy_asmile_001_20261203.sh  (toglie il flag + rimette i .bak; ciclo dell'interruttore)
# Uso: HOST=asmile [ATTIVA=1] bash deploy/deploy_asmile_001_20261203.sh
set -euo pipefail
# sicurezza (Daniele 03/12): nessun indirizzo e nessuna password nel repo. Host = alias ssh del Mac (~/.ssh/config), password sudo
# dal Portachiavi del Mac (security, servizio asmile-pi-sudo), passata via stdin, mai su riga di comando o nei file.
PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi"; exit 1; }
cd "$(dirname "$0")/.."                                      # projects/asmile
H=${HOST:-asmile}
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
MD=$HOME/.asmile_seg_models/pi
FILES="pi/autonomous/asmile/__init__.py pi/autonomous/asmile/__main__.py pi/autonomous/asmile/camere.py pi/autonomous/asmile/ingresso.py
pi/autonomous/asmile/depth.py pi/autonomous/asmile/segmentazione.py pi/autonomous/asmile/guida.py pi/autonomous/asmile/ritmo.py
pi/autonomous/piccolino/__init__.py pi/autonomous/piccolino/oggetti.py config/asmile_001.json
training/segmentation/modello_pi/classi_pi.json pi/camera/dual_cam_recorder.py deploy/giro_001/ombra_giro.sh pi/autonomous/avoid_collision/registro.py"
MODELLI="asmile_piccolino_stereo_fine4.onnx asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx"
ROLL=${ROLLBACK:-0}
if [ $ROLL != 1 ]; then
  for f in $FILES; do [ -f "$f" ] || { echo "manca $f"; exit 1; }; done
  for m in $MODELLI; do [ -f "$MD/$m" ] || { echo "manca il modello $m"; exit 1; }; done
  if grep -v '^\s*#' deploy/giro_001/ombra_giro.sh | grep -q -- '--comanda'; then echo "STOP: --comanda nel supervisore"; exit 1; fi
  if grep -q -- '"--comanda"\]' pi/camera/dual_cam_recorder.py || grep -q '"comanda": true' config/asmile_001.json; then echo "STOP: Asmile lanciato con comanda"; exit 1; fi
  python3 -m py_compile pi/autonomous/asmile/*.py pi/autonomous/piccolino/oggetti.py pi/camera/dual_cam_recorder.py; bash -n deploy/giro_001/ombra_giro.sh
  ssh $H "
    set -e
    /data/seg/venv/bin/python -c 'import onnxruntime, cv2, numpy' || { echo 'STOP: venv senza onnxruntime/cv2/numpy'; exit 1; }
    /data/seg/venv/bin/python -c 'import sys; sys.path.append(\"/usr/lib/python3/dist-packages\"); import picamera2, libcamera' || { echo 'STOP: picamera2 non importabile dal venv'; exit 1; }
    test -f /data/steering_limits_asmile-001.json || { echo 'STOP: manca /data/steering_limits_asmile-001.json'; exit 1; }
    lib=\$(df -Pm /data | awk 'NR==2{print \$4}'); [ \"\$lib\" -ge 2048 ] || { echo \"STOP: /data con meno di 2 GB liberi\"; exit 1; }
    t=\$(vcgencmd measure_temp | tr -dc 0-9.); awk -v t=\$t 'BEGIN{exit !(t < 78)}' || { echo \"STOP: Pi a \$t gradi (ventola?)\"; exit 1; }   # 78 = soglia del ritmo di Asmile, sotto gli 80 del throttling
    echo controlli-pi-ok
  "
fi
TMP=/tmp/asmile_001_$$
ssh $H "rm -rf $TMP; mkdir -p $TMP"
tar cf - $FILES | ssh $H "tar xf - -C $TMP"
if [ $ROLL != 1 ]; then
  printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c 'mkdir -p /data/asmile/modelli /data/logging/asmile; chown -R asmile:asmile /data/asmile /data/logging/asmile'"
  for m in $MODELLI; do scp -q "$MD/$m" $H:/data/asmile/modelli/; done
fi
printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c '
set -e
ROLL=$ROLL
mount -o remount,rw /media/root-ro
trap \"sync; mount -o remount,ro /media/root-ro\" EXIT
for f in $(echo $FILES); do
  for base in \"\" /media/root-ro; do
    d=\$base$R/\$f; mkdir -p \$(dirname \$d)
    if [ \$ROLL = 1 ]; then
      if [ -f \$d.bak_20261203 ]; then cp -p \$d.bak_20261203 \$d; else rm -f \$d; fi
    else
      [ -f \$d ] && [ ! -f \$d.bak_20261203 ] && cp -p \$d \$d.bak_20261203
      cp $TMP/\$f \$d; chown asmile:asmile \$d
    fi
  done
  [ \$ROLL = 1 ] || { a=\$(md5sum $TMP/\$f | cut -c1-32); b=\$(md5sum $R/\$f | cut -c1-32); c=\$(md5sum /media/root-ro$R/\$f | cut -c1-32);
                      [ \$a = \$b ] && [ \$a = \$c ] || { echo \"md5 diversi su \$f\"; exit 1; }; }
done
[ \$ROLL = 1 ] && rm -f /data/asmile_bordo
systemctl restart ombra_giro
'
rm -rf $TMP"
if [ $ROLL = 1 ]; then echo "rollback fatto: un ciclo dell'interruttore riporta il registratore vecchio"; exit 0; fi
echo "== prova della catena sul Pi (senza camere)"
ssh $H "cd $R/pi/autonomous && nice -n 19 taskset -c 3 /data/seg/venv/bin/python -m asmile --prova 30 --registro /tmp/asmile_prova 2>&1 | grep -v -i warn | tail -3" | tee /tmp/asmile_prova_pi.txt
grep -q '"errori": 0' /tmp/asmile_prova_pi.txt || { echo "STOP: la prova sul Pi non passa: niente flag"; exit 1; }
if [ "${ATTIVA:-0}" = 1 ]; then
  printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c 'echo \"03/12 Daniele: Asmile a bordo (ombra)\" > /data/asmile_bordo'"
  echo "flag /data/asmile_bordo creato: Asmile entra al prossimo ciclo dell'interruttore"
else
  echo "installato e provato; per attivarlo: ATTIVA=1 (o crea /data/asmile_bordo)"
fi
