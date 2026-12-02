#!/bin/bash
# rollback_giro_locale.sh — SUL PI, senza rete e senza Mac (rollback-guardian 02/12): toglie il deploy del giro 02/12.
# Ferma ombra_giro, rimette i file .bak_20261202 (o toglie quelli nuovi) in vista viva E in /media/root-ro, toglie l'unit.
# Freno/limiter/master non sono mai stati toccati dal deploy. Uso (sul Pi): sudo bash /home/asmile/rollback_giro.sh
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
FILES="@@FILES@@"
systemctl stop ombra_giro 2>/dev/null; systemctl disable ombra_giro 2>/dev/null
mount -o remount,rw /media/root-ro || exit 1
trap "sync; mount -o remount,ro /media/root-ro" EXIT
for f in $FILES; do
  for base in "" /media/root-ro; do
    d=$base$R/$f
    if [ -f $d.bak_20261202 ]; then cp -p $d.bak_20261202 $d; else rm -f $d; fi
  done
done
for base in "" /media/root-ro; do
  rm -f $base/etc/systemd/system/ombra_giro.service $base/etc/systemd/system/multi-user.target.wants/ombra_giro.service
done
systemctl daemon-reload
systemctl restart asmile_health 2>/dev/null   # health_logger di prima subito (rollback-guardian 02/12)
echo "rollback fatto: registratore e health_logger di prima (al prossimo ciclo dell'interruttore / riavvio del servizio), ombra_giro tolto"
