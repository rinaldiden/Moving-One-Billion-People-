#!/bin/bash
# Deploy fix encoder #001 (commit 87be0cac): limite salto scalato col dt (prima sopra 29 km/h freno rilasciato).
# Live (overlay) + /media/root-ro, con backup .bak_20261124b per il rollback. Riavvia SOLO master_switch (non il Pi).
# Uso: bash deploy/deploy_encoder_fix_20261124.sh [rollback]
set -euo pipefail
H=asmile@${HOST:-asmile-001}   # alias ssh del Mac (~/.ssh/config): #001 via Tailscale
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
F="pi/autonomous/speed_limiter_v3/fonti.py pi/autonomous/speed_limiter_v3/validazione.py
pi/autonomous/speed_limiter_v3/test_rilascio_v3.py config/soglie_speed_limiter_v3.json"
cd "$(dirname "$0")/.."
PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi del Mac"; exit 1; }   # password sudo dei Pi: solo nel Portachiavi, passata via stdin
if [ "${1:-}" != rollback ]; then
  ssh $H "rm -rf /tmp/deploy_freno && mkdir -p /tmp/deploy_freno"
  for f in $F; do ssh $H "mkdir -p /tmp/deploy_freno/$(dirname $f)"; scp -q "$f" "$H:/tmp/deploy_freno/$f"; done
fi
F=$(echo $F)
TMP=$(mktemp)
cat > "$TMP" <<EOF
set -e
mount -o remount,rw /media/root-ro
for base in $R /media/root-ro$R; do
  for f in $F; do
    if [ "${1:-}" = rollback ]; then
      if [ -f \$base/\$f.bak_20261124b ]; then cp -p \$base/\$f.bak_20261124b \$base/\$f; else [ \$f = pi/autonomous/speed_limiter_v3/test_rilascio_v3.py.NONE ] && rm -f \$base/\$f; fi
    else
      [ -f \$base/\$f ] && [ ! -f \$base/\$f.bak_20261124b ] && cp -p \$base/\$f \$base/\$f.bak_20261124b
      cp /tmp/deploy_freno/\$f \$base/\$f
    fi
  done
done
sync; mount -o remount,ro /media/root-ro
cd $R && for f in $F; do md5sum \$f /media/root-ro$R/\$f; done
systemctl restart master_switch
sleep 4; systemctl is-active master_switch; pinctrl get 12
EOF
scp -q "$TMP" $H:/tmp/deploy_freno_run.sh; rm -f "$TMP"
printf '%s\n' "$PWS" | ssh $H "sudo -S -p '' bash /tmp/deploy_freno_run.sh"
