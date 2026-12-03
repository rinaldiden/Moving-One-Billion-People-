#!/bin/bash
# deploy_registri_001_20261203.sh — TUTTI i processi di #001 allo stesso livello di registro (Daniele 03/12: "ogni processo deve avere
# registro di decisioni e output, tutto loggato, stesso timestamp sul Raspi"). Standard: ogni riga porta t_ms_reg = CLOCK_BOOTTIME ms
# (lo stesso orologio di t_ms del sensor_hub e dei frames_*.csv), registri persistenti in /data/logging/<processo>/, flush a riga.
#
# SOLO RIGHE DI REGISTRO, nessun cambio di logica. File (live + /media/root-ro, .bak_registri_20261203, md5 vivo = root-ro = sorgente):
#   FRENO (catena validata, tag freno-001-valida-20261125-1500): master_switch.py e speed_limiter_v3/hw.py.
#     ATTENZIONE: il repo (HEAD) ha in questi due file anche l'integrazione avoid_collision del 30/11, "NON deployata" e diversa da
#     quello che gira sul Pi. Qui si installano le versioni in deploy/pi_registri_20261203/ = il file VIVO del Pi + SOLO le righe di
#     registro (diff leggibile: diff <(ssh asmile cat ...) deploy/pi_registri_20261203/...). Le altre 4 sono identiche al repo.
#   health_logger.py (+ colonna t_ms_reg IN CODA: seg_ombra e asmile/ritmo leggono ext5v per posizione, colonna 10), safe_shutdown.py
#   (copia persistente con t_ms_reg + health in /data), usb_encoder_bridge.py (eventi), seg_ombra/servizio.py (t_ms_reg nel JSON).
# NON tocca: soglie, controllo.py, freno.py, servizio.py, unit systemd, ombra_giro, flag (/data/limiter_ombra resta com'e').
# NESSUN RIAVVIO DEL PI. Il codice nuovo entra:
#   - speed_limiter_v3.hw: al prossimo ciclo dell'interruttore (OFF->ON lancia un processo nuovo)         [lo fa Daniele]
#   - seg_ombra: alla prossima sessione (OFF->ON)                                                          [idem]
#   - master_switch.py, safe_shutdown.py: al prossimo riavvio del Pi o riavvio del servizio, MAI da questo script  [Daniele]
#   - health_logger, usb_encoder_bridge: RIAVVIA=1 li riavvia SOLO se interruttore OFF (nessun limiter ne' registratore vivi);
#     altrimenti li lascia e dice cosa fare. (usb_encoder_bridge: l'apertura della porta resetta l'Uno e riparte la ruota cumulata.)
# Rollback: ROLLBACK=1 bash deploy/deploy_registri_001_20261203.sh  (rimette i .bak in live e root-ro, non riavvia niente;
#   health: dopo il rollback il file col nuovo header riceve righe a 14 colonne, innocuo; le colonne extra dei CSV restano nei vecchi file)
# Uso: [DRY=1: solo controlli sul Pi in sola lettura] [RIAVVIA=1] HOST=asmile bash deploy/deploy_registri_001_20261203.sh
set -euo pipefail
cd "$(dirname "$0")/.."                                      # projects/asmile
H=${HOST:-asmile}                                            # alias ssh (~/.ssh/config): nessun indirizzo nel repo
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
ROLL=${ROLLBACK:-0}; DRY=${DRY:-0}; RIAVVIA=${RIAVVIA:-0}
D=deploy/pi_registri_20261203
# "percorso-sul-Pi|sorgente-locale|md5 del file VIVO di oggi (la base su cui e' costruita la patch)"
SPEC="pi/power/master_switch.py|$D/master_switch.py|97219241371b09b30cbbc39682ab463a
pi/autonomous/speed_limiter_v3/hw.py|$D/hw.py|8520fe1633ba6f5bbfbdd392d5d6e75e
pi/power/health_logger.py|pi/power/health_logger.py|7a16fe9682767bb94ba1858972df5ed1
pi/power/safe_shutdown.py|pi/power/safe_shutdown.py|73670073454425a6b30af3fd9a3ac3b9
pi/steering/usb_encoder_bridge.py|pi/steering/usb_encoder_bridge.py|adea8751e342fc091fc13045a9a31dc5
pi/autonomous/seg_ombra/servizio.py|pi/autonomous/seg_ombra/servizio.py|50cdb9ec16219790c1be7d804cae9380"
BAK=bak_registri_20261203

if [ $ROLL != 1 ]; then
  while IFS='|' read -r dst src base; do [ -f "$src" ] || { echo "manca $src"; exit 1; }; done <<< "$SPEC"
  python3 -m py_compile $(echo "$SPEC" | cut -d'|' -f2); find $D -name __pycache__ -prune -exec rm -rf {} +
  # niente indirizzi IP / password nei file che partono per il Pi (il repo e' pubblico)
  if grep -nE '([0-9]{1,3}\.){3}[0-9]{1,3}|sudo -S|password|passwd' $(echo "$SPEC" | cut -d'|' -f2) | grep -v 'inet\|127\.0\.0'; then echo "STOP: indirizzo o password in un file"; exit 1; fi
  # solo registro: nessun toccare a logica del freno (le uniche righe rimosse da hw.py/master sono quelle del vecchio registro)
  echo "== controlli sul Pi (sola lettura)"
  while IFS='|' read -r dst src base; do
    new=$(md5 -q "$src" 2>/dev/null || md5sum "$src" | cut -c1-32)
    ssh -n $H "a=\$(md5sum $R/$dst | cut -c1-32); b=\$(md5sum /media/root-ro$R/$dst | cut -c1-32)
      [ \"\$a\" = \"\$b\" ] || { echo \"STOP: $dst diverso fra vivo e root-ro\"; exit 1; }
      [ \"\$a\" = $base ] || [ \"\$a\" = $new ] || { echo \"STOP: $dst sul Pi (\$a) non e' la base attesa ($base): lo hanno cambiato, rifare la patch\"; exit 1; }
      echo ok $dst"
  done <<< "$SPEC"
  ssh -n $H "
    set -e
    mountpoint -q /data && touch /data/logging/.prova_registri && rm -f /data/logging/.prova_registri || { echo 'STOP: /data non scrivibile'; exit 1; }
    lib=\$(df -Pm /data | awk 'NR==2{print \$4}'); [ \"\$lib\" -ge 2048 ] || { echo 'STOP: /data con meno di 2 GB liberi'; exit 1; }
    findmnt -no OPTIONS /media/root-ro | grep -q '^ro' || { echo 'STOP: /media/root-ro non e in sola lettura (stato inatteso)'; exit 1; }
    echo controlli-pi-ok"
  [ $DRY = 1 ] && { echo "DRY=1: finito qui, niente scritto sul Pi"; exit 0; }
fi

PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi"; exit 1; }
TMP=/tmp/registri_001_$$
ssh -n $H "rm -rf $TMP; mkdir -p $TMP"
while IFS='|' read -r dst src base; do
  ssh -n $H "mkdir -p $TMP/$(dirname $dst)"; scp -q "$src" "$H:$TMP/$dst"
done <<< "$SPEC"
printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c '
set -e
ROLL=$ROLL
mount -o remount,rw /media/root-ro
trap \"sync; mount -o remount,ro /media/root-ro\" EXIT
for dst in $(echo "$SPEC" | cut -d'|' -f1 | tr '\n' ' '); do
  for base in \"\" /media/root-ro; do
    d=\$base$R/\$dst
    if [ \$ROLL = 1 ]; then
      [ -f \$d.$BAK ] && cp -p \$d.$BAK \$d
    else
      [ ! -f \$d.$BAK ] && cp -p \$d \$d.$BAK
      cp $TMP/\$dst \$d; chown asmile:asmile \$d
    fi
  done
  if [ \$ROLL = 1 ]; then
    a=\$(md5sum $R/\$dst | cut -c1-32); b=\$(md5sum /media/root-ro$R/\$dst | cut -c1-32)
  else
    a=\$(md5sum $TMP/\$dst | cut -c1-32); b=\$(md5sum $R/\$dst | cut -c1-32); c=\$(md5sum /media/root-ro$R/\$dst | cut -c1-32)
    [ \$a = \$c ] || { echo \"md5 root-ro diverso su \$dst\"; exit 1; }
  fi
  [ \$a = \$b ] || { echo \"md5 diversi su \$dst\"; exit 1; }
  echo \"ok \$dst \$a\"
done
mkdir -p /data/logging/safe_shutdown /data/logging/usb_encoder_bridge /data/logging/switch /data/logging/limiter_v3
'
rm -rf $TMP"

if [ $ROLL = 1 ]; then echo "rollback fatto (nessun servizio toccato): i processi vivi continuano col codice che hanno in memoria"; exit 0; fi
echo "== sintassi dei file nuovi sul Pi (senza scrivere pyc)"
ssh $H "cd $R/pi/autonomous && for f in ../power/master_switch.py ../power/health_logger.py ../power/safe_shutdown.py ../steering/usb_encoder_bridge.py speed_limiter_v3/hw.py seg_ombra/servizio.py; do python3 -B -c \"import ast,sys; ast.parse(open('\$f').read())\" && echo sintassi-ok \$f; done; python3 -B -c 'import speed_limiter_v3.hw' && echo import-hw-ok"

echo "== riavvii (solo se l'interruttore e' OFF)"
OFF=$(ssh $H "pgrep -f 'speed_limiter_v3.hw|dual_cam_recorder|asmile.__main__|python3 -m asmile' >/dev/null && echo ON || echo OFF")
if [ "$RIAVVIA" = 1 ] && [ "$OFF" = OFF ]; then
  printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c 'systemctl restart asmile_health usb_encoder_bridge; sleep 3; systemctl is-active asmile_health usb_encoder_bridge; tail -c 400 /data/asmile_health.csv'"
else
  echo "interruttore: $OFF, RIAVVIA=$RIAVVIA -> nessun servizio riavviato. Per health_logger/usb_encoder_bridge: RIAVVIA=1 con interruttore OFF."
fi
cat <<EOF
== fatto. Per Daniele:
   1) speed_limiter_v3 e seg_ombra: ciclo dell'interruttore OFF->ON (o dopo il tuo 'vai'): il processo nuovo scrive t_ms_reg + /data/logging/limiter_v3/speed_limiter_v3_*.jsonl.
   2) master_switch e safe_shutdown: prendono il codice nuovo al prossimo riavvio del Pi (o 'systemctl restart master_switch' con interruttore OFF: lo fai tu).
   3) verifica dopo il ciclo: ls /data/logging/limiter_v3 /data/logging/switch /data/logging/usb_encoder_bridge /data/logging/safe_shutdown; head -2 sul CSV nuovo (prima colonna t_ms_reg).
   4) poi: bash deploy/registra_deploy.sh 001 "registri allo stesso livello 03/12"
EOF
