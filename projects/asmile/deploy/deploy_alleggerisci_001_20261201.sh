#!/bin/bash
# 01/12 Daniele: "togli dal Pi le cose pesanti". #001 senza desktop grafico (lightdm/labwc/pcmanfm/pannello) e senza servizi
# inutili in bici (packagekit, rpcbind, nfs-blkmap, cups). Fermati ora (root viva) e spenti al riavvio (/media/root-ro, overlay).
# NON tocca: master_switch (sempre enabled), sensor_hub, usb_encoder_bridge, safe_shutdown, health, camera_sync_lo, tailscale, ssh.
# Niente reboot. Rollback: stesso script con ROLLBACK=1.
H=asmile@${HOST:-asmile-001}   # alias ssh del Mac (~/.ssh/config): #001 via Tailscale
PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi del Mac"; exit 1; }   # password sudo dei Pi: solo nel Portachiavi, passata via stdin
cat > /tmp/allegg.sh <<CMD
set -e
SV="lightdm packagekit rpcbind rpcbind.socket nfs-blkmap cups cups.socket cups.path cups-browsed"
if [ "${ROLLBACK:-0}" = 1 ]; then
  mount -o remount,rw /media/root-ro
  systemctl --root=/media/root-ro unmask packagekit || true
  systemctl --root=/media/root-ro enable lightdm rpcbind nfs-blkmap cups 2>/dev/null || true
  systemctl --root=/media/root-ro set-default graphical.target
  sync; mount -o remount,ro /media/root-ro; echo ROLLBACK fatto: attivo al prossimo avvio; exit 0
fi
systemctl stop \$SV 2>/dev/null || true
mount -o remount,rw /media/root-ro
for s in \$SV; do systemctl --root=/media/root-ro disable \$s 2>/dev/null || true; done
systemctl --root=/media/root-ro mask packagekit
systemctl --root=/media/root-ro set-default multi-user.target
sync; mount -o remount,ro /media/root-ro
echo "default al riavvio: \$(readlink /media/root-ro/etc/systemd/system/default.target)"
for s in lightdm packagekit rpcbind nfs-blkmap cups; do echo "\$s: ora \$(systemctl is-active \$s) / al riavvio \$(systemctl --root=/media/root-ro is-enabled \$s 2>&1)"; done
systemctl is-enabled master_switch; systemctl --root=/media/root-ro is-enabled master_switch
CMD
scp -q /tmp/allegg.sh $H:/tmp/allegg.sh && printf '%s\n' "$PWS" | ssh $H "sudo -S -p '' bash /tmp/allegg.sh; rm -f /tmp/allegg.sh"
