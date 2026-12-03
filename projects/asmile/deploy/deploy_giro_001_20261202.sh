#!/bin/bash
# deploy_giro_001_20261202.sh — #001 pronto per il giro del 02/12 col modello piccolino, TUTTO IN OMBRA (notte 01/12).
# 02/12 mattina (REGOLA Daniele: decisioni sempre registrate): + policy deterministica in ombra dentro avoid (policy/ombra.py,
# non comanda, non puo' fermare avoid) + copia persistente del registro dell'interruttore in /data/logging/switch.
# Installa in modo PERSISTENTE (vista viva + /media/root-ro, .bak_20261202, md5 confrontati):
#   avoid_collision (senza muro_veloce), seg_ombra (modello piccolino), supervisore ombra_giro (+ unit), registratore
#   --inline --flush, health_logger col bus chiuso, config avoid, macro classi; modello del giro in /data/seg.
# NON tocca: speed_limiter_v3/*, master_switch.py, config/soglie_speed_limiter_v3.json (resta la VALIDA 25/11 + fix PWM).
# Condizioni di asmile-sicurezza (PASSA CON CONDIZIONI, 01/12 notte) controllate PRIMA di copiare: se una manca, si ferma.
# Nessun riavvio. Riavvia solo asmile_health e avvia ombra_giro. Il registratore nuovo entra al prossimo ciclo
# dell'interruttore (lo fa Daniele). Rollback: ROLLBACK=1 bash deploy/deploy_giro_001_20261202.sh
# Uso (dal Mac): HOST=asmile bash deploy/deploy_giro_001_20261202.sh
set -euo pipefail
cd "$(dirname "$0")/.."                                      # projects/asmile
H=asmile@${HOST:-asmile-001}   # alias ssh del Mac (~/.ssh/config): asmile-001 = Tailscale, asmile = casa
PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi del Mac"; exit 1; }   # password sudo dei Pi: solo nel Portachiavi, passata via stdin
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
MOD=$HOME/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx
# riserva.py e attuazione.py NO (rollback-guardian 02/12): li importano master e limiter, non avoid; senza, il master resta
# com'e' oggi (import fallito -> except -> rilascio normale)
FILES="pi/autonomous/avoid_collision/__init__.py pi/autonomous/avoid_collision/decisione.py pi/autonomous/avoid_collision/percezione.py
pi/autonomous/avoid_collision/registro.py pi/autonomous/avoid_collision/servizio.py pi/autonomous/seg_ombra/__init__.py pi/autonomous/seg_ombra/servizio.py
pi/autonomous/policy/__init__.py pi/autonomous/policy/parametri.py pi/autonomous/policy/regole.py pi/autonomous/policy/mondo.py
pi/autonomous/policy/stati.py pi/autonomous/policy/ombra.py config/policy_001.json config/soglie_attuazione_001.json
pi/autonomous/corridoio.py pi/autonomous/soglie.py config/corridoio_001.json
pi/camera/dual_cam_recorder.py pi/power/health_logger.py deploy/giro_001/ombra_giro.sh
config/avoid_collision_001.json training/segmentation/modello_pi/macro_avoid.json
logger/depth/stereo_common.py logger/depth/calib_asmile-001.json"

ROLL=${ROLLBACK:-0}
echo "== controlli prima del deploy (asmile-sicurezza)$([ $ROLL = 1 ] && echo ' — saltati: ROLLBACK')"
if [ $ROLL != 1 ]; then
for f in $FILES; do [ -f "$f" ] || { echo "manca $f"; exit 1; }; done
if grep -v '^\s*#' deploy/giro_001/ombra_giro.sh | grep -q -- '--comanda'; then echo "STOP: --comanda nel supervisore"; exit 1; fi
if echo "$FILES" | grep -qE 'speed_limiter_v3|master_switch|soglie_speed_limiter'; then echo "STOP: file del freno in lista"; exit 1; fi
# 02/12: soglie_attuazione_001.json mancava sul Pi (la notte avoid girava da /data/seg/av): ora va con il deploy; sul Pi la legge solo avoid/policy
python3 -c "import json; assert 'profili_frenata' in json.load(open('config/soglie_attuazione_001.json'))" || { echo 'STOP: config/soglie_attuazione_001.json senza profili_frenata (serve ad avoid)'; exit 1; }
ssh $H "
  set -e
  if systemctl is-enabled asmile-autoupdate 2>/dev/null | grep -q enabled; then echo 'STOP: asmile-autoupdate enabled (porterebbe limiter/master col git pull)'; exit 1; fi
  if [ -e /data/camere_dirette ]; then echo 'STOP: /data/camere_dirette presente'; exit 1; fi
  test -x /data/seg/venv/bin/python || { echo 'STOP: manca /data/seg/venv'; exit 1; }
  /data/seg/venv/bin/python -c 'import onnxruntime, cv2, numpy' || { echo 'STOP: venv senza onnxruntime/cv2/numpy'; exit 1; }
  test -f /data/steering_limits_asmile-001.json || { echo 'STOP: manca /data/steering_limits_asmile-001.json'; exit 1; }
  lib=\$(df -Pm /data | awk 'NR==2{print \$4}'); [ \"\$lib\" -ge 2048 ] || { echo \"STOP: /data con meno di 2 GB liberi (\$lib MB): i registri crescono ~5 MB/h\"; exit 1; }
  grep -q avoid $R/pi/power/master_switch.py && echo 'nota: master_switch sul Pi cita avoid (riserva): resta senza riserva.py, come oggi' || true
  echo controlli-pi-ok
"
fi

TMP=/tmp/giro_001_$$
ssh $H "rm -rf $TMP; mkdir -p $TMP"
tar cf - $FILES | ssh $H "tar xf - -C $TMP"
scp -q deploy/giro_001/ombra_giro.service $H:$TMP/
sed "s|@@FILES@@|$(echo $FILES)|" deploy/giro_001/rollback_giro_locale.sh | ssh $H "cat > $TMP/rollback_giro.sh"
[ "${ROLLBACK:-0}" = 1 ] || scp -q "$MOD" $H:/data/seg/
# candidato "avoid dentro il piccolino" (notte 01/12, fase B4: seg uguale al round2 sul test fisso anche in INT8, distanza err. rel. mediano
# 16%): copiato ma NON in uso. Per provarlo in ombra: echo /data/seg/asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx > /data/seg/MODELLO_GIRO (dopo prova_pi.sh)
CAND=$HOME/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_512x288_61cl_distanza_B4_int8.onnx
[ "${ROLLBACK:-0}" = 1 ] || [ ! -f "$CAND" ] || scp -q "$CAND" $H:/data/seg/
printf '%s\n' "$PWS" | ssh $H "sudo -S -p '' bash -c '
set -e
ROLL=${ROLLBACK:-0}
mount -o remount,rw /media/root-ro
trap \"sync; mount -o remount,ro /media/root-ro\" EXIT      # rollback-guardian: root-ro mai lasciata in scrittura
for f in $(echo $FILES); do
  for base in \"\" /media/root-ro; do
    d=\$base$R/\$f; mkdir -p \$(dirname \$d)
    if [ \$ROLL = 1 ]; then
      if [ -f \$d.bak_20261202 ]; then cp -p \$d.bak_20261202 \$d; else rm -f \$d; fi
    else
      [ -f \$d ] && [ ! -f \$d.bak_20261202 ] && cp -p \$d \$d.bak_20261202
      cp $TMP/\$f \$d; chown asmile:asmile \$d
    fi
  done
done
for base in \"\" /media/root-ro; do
  [ \$ROLL = 1 ] || { cp $TMP/rollback_giro.sh \$base/home/asmile/rollback_giro.sh; chmod +x \$base/home/asmile/rollback_giro.sh; }
  if [ \$ROLL = 1 ]; then rm -f \$base/etc/systemd/system/ombra_giro.service \$base/etc/systemd/system/multi-user.target.wants/ombra_giro.service
  else cp $TMP/ombra_giro.service \$base/etc/systemd/system/; mkdir -p \$base/etc/systemd/system/multi-user.target.wants
       ln -sf /etc/systemd/system/ombra_giro.service \$base/etc/systemd/system/multi-user.target.wants/ombra_giro.service; fi
done
sync
ko=0; for f in $(echo $FILES); do a=\$(md5sum < $R/\$f 2>/dev/null); b=\$(md5sum < /media/root-ro$R/\$f 2>/dev/null); [ \"\$a\" = \"\$b\" ] || { echo DIVERSO \$f; ko=1; }; done
mount -o remount,ro /media/root-ro 2>/dev/null || true
[ \$ko = 0 ] && echo md5-vivo-uguale-root-ro
[ \$ROLL = 1 ] || echo /data/seg/asmile_seg_ddrnet23slim_512x288_61cl_round2_int8.onnx > /data/seg/MODELLO_GIRO
findmnt -no OPTIONS /media/root-ro | grep -q \"^ro\" && echo root-ro-in-sola-lettura || echo ATTENZIONE-root-ro-ancora-rw
systemctl daemon-reload
systemctl restart asmile_health
if [ \$ROLL = 1 ]; then systemctl stop ombra_giro 2>/dev/null || true; else systemctl restart ombra_giro; fi
sleep 3; systemctl is-active ombra_giro asmile_health master_switch || true
'; rm -rf $TMP; tail -3 /data/logging/ombra_giro.log 2>/dev/null"
echo "== fatto. Il registratore nuovo entra al prossimo ciclo dell'interruttore. Poi: bash deploy/registra_deploy.sh 001 \"giro 02/12 in ombra\""
