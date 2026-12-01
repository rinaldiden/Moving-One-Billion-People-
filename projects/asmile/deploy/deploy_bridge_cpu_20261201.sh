#!/bin/bash
# 01/12 Daniele: ponte encoder con meno CPU "senza cambiare nulla". usb_encoder_bridge.py: lettura seriale a blocchi
# (prima una read() per byte) + sterzo/ruota/posizione riscritti solo se cambiano (o ogni 20 ms); wheel_cum a ogni riga.
# Prova A/B su pty sul Pi: 8800 righe identiche, istanti uguali (jitter 0,1/0,5 ms), CPU circa meta'.
# Live (overlay) + /media/root-ro, backup .bak_20261201 per il rollback. Riavvia SOLO usb_encoder_bridge, a interruttore OFF.
H=asmile@100.75.198.118
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile/pi/steering
F=usb_encoder_bridge.py
scp -q "$(dirname "$0")/../pi/steering/$F" $H:/tmp/$F.nuovo || exit 1
ssh $H "echo asmile | sudo -S -p '' bash -c '
set -e
if [ \"${ROLLBACK:-0}\" = 1 ]; then SRC=$R/$F.bak_20261201; else SRC=/tmp/$F.nuovo; fi
mount -o remount,rw /media/root-ro
for base in \"\" /media/root-ro; do
  [ \"${ROLLBACK:-0}\" = 1 ] || [ -f \$base$R/$F.bak_20261201 ] || cp -p \$base$R/$F \$base$R/$F.bak_20261201
  cp \$SRC \$base$R/$F; chown asmile:asmile \$base$R/$F
done
sync; mount -o remount,ro /media/root-ro 2>/dev/null || true
md5sum $R/$F /media/root-ro$R/$F
systemctl restart usb_encoder_bridge
'"
