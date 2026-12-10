#!/bin/bash
# deploy_freno_asmile_001_20261210.sh — FRENO DI ASMILE su #001 (Daniele 10/12 sera).
#
# FATTO GRAVE del 10/12: Asmile v1.2.1 scriveva le richieste di frenata in /run/asmile/avoid_collision.json, ma il
# speed_limiter_v3 che il master lancia (cwd wip/pi/autonomous) era la versione del 25/11 SENZA aggancio avoid (controllo.py senza
# _avoid, soglie senza sezione avoid_collision, avoid_collision/attuazione.py assente in wip): il freno non e' mai partito.
# Il pacchetto firmato v1.2.1 aveva i file giusti, ma in /data/asmile/attiva/files: il master NON li usa.
#
# Questo script porta nel percorso che il master lancia DAVVERO (live + /media/root-ro):
#   speed_limiter_v3/{controllo,hw,fonti,validazione,servizio}.py  = repo (= v1.2.1) + freno di Asmile 10/12
#   avoid_collision/{attuazione,riserva}.py                       = NUOVI in wip (FrenoDecel: come frenare sulle richieste)
#   config/soglie_speed_limiter_v3.json                           = sezione avoid_collision + limite di velocita' a 20 km/h
#   prova di prima accensione in /data/prove_freno/ (persistente, fuori dall'overlay)
#   MASTER=1: anche pi/power/master_switch.py (riserva livello 3 + registro persistente); entra SOLO al riavvio del servizio
# NON tocca: freno.py (VALIDA 25/11), lock_gpio12.py, Asmile (asmile/*, avoid_collision/servizio.py), unit systemd, flag in /data.
# NESSUN RIAVVIO. Il codice nuovo entra al prossimo ciclo dell'interruttore OFF->ON (il master lancia un limiter nuovo) [Daniele].
#
# Uso:  DRY=1 HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh      (solo controlli in sola lettura)
#       HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh            (installa; MASTER=1 anche master_switch)
#       ROLLBACK=1 HOST=asmile-001 bash deploy/deploy_freno_asmile_001_20261210.sh (rimette i .bak, toglie i file nuovi)
set -euo pipefail
cd "$(dirname "$0")/.."                                      # projects/asmile
H=${HOST:-asmile-001}                                        # alias ssh (~/.ssh/config): nessun indirizzo nel repo
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
ROLL=${ROLLBACK:-0}; DRY=${DRY:-0}; MASTER=${MASTER:-0}
BAK=bak_freno_asmile_20261210
# "percorso|md5 del file VIVO sul Pi il 10/12 sera (NUOVO = non c'e')"
SPEC="pi/autonomous/speed_limiter_v3/controllo.py|613629fde3cc652115a5f3210cb09cfc
pi/autonomous/speed_limiter_v3/hw.py|8520fe1633ba6f5bbfbdd392d5d6e75e
pi/autonomous/speed_limiter_v3/fonti.py|e9d731a651138ec9e94a327e2a9547e9
pi/autonomous/speed_limiter_v3/validazione.py|ac8b3c54bfec85ea02dcc9dfb9bf9185
pi/autonomous/speed_limiter_v3/servizio.py|1841584e2d0cd916cf58a6901032254e
pi/autonomous/avoid_collision/attuazione.py|NUOVO
pi/autonomous/avoid_collision/riserva.py|NUOVO
config/soglie_speed_limiter_v3.json|6574552163e1cc365299933344f3157a"
[ "$MASTER" = 1 ] && SPEC="$SPEC
pi/power/master_switch.py|97219241371b09b30cbbc39682ab463a"
PROVA=agents/prove/freno_asmile_20261210/prova_prima_accensione.py

if [ "$ROLL" != 1 ]; then
  echo "== controlli sul Mac"
  while IFS='|' read -r dst base; do [ -f "$dst" ] || { echo "manca $dst"; exit 1; }; done <<< "$SPEC"
  python3 -m py_compile $(echo "$SPEC" | cut -d'|' -f1 | grep '\.py$') $PROVA
  python3 -c "import json; json.load(open('config/soglie_speed_limiter_v3.json'))"
  ( cd pi/autonomous && python3 -B -c "
import sys; sys.path.insert(0, '.')
from speed_limiter_v3.controllo import carica_soglie
c = carica_soglie(); v = c['velocita']; r = c['regolatore']
assert v['v_max_kmh'] == 20.0 and c['avoid_collision']['attiva'] and c['freno']['tetto_deg'] <= 50.0
print('soglie valide: v_max', v['v_max_kmh'], 'zona', v['zona_inizio_kmh'], 'obiettivo', r['v_obiettivo_kmh'], 'tetto', c['freno']['tetto_deg'])" )
  find pi/autonomous -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
  if grep -nE '([0-9]{1,3}\.){3}[0-9]{1,3}|sudo -S|password|passwd' $(echo "$SPEC" | cut -d'|' -f1) $PROVA | grep -v 'inet\|127\.0\.0'; then
    echo "STOP: indirizzo o password in un file"; exit 1; fi
  echo "== controlli sul Pi (sola lettura)"
  while IFS='|' read -r dst base; do
    new=$(md5 -q "$dst" 2>/dev/null || md5sum "$dst" | cut -c1-32)
    ssh -n $H "f=$R/$dst
      if [ $base = NUOVO ]; then
        [ ! -e \$f ] || [ \"\$(md5sum \$f | cut -c1-32)\" = $new ] || { echo \"STOP: $dst c'e' gia' sul Pi e non e' quello nuovo\"; exit 1; }
        echo ok-nuovo $dst; exit 0
      fi
      a=\$(md5sum \$f | cut -c1-32); b=\$(md5sum /media/root-ro\$f | cut -c1-32)
      [ \"\$a\" = \"\$b\" ] || { echo \"STOP: $dst diverso fra vivo e root-ro\"; exit 1; }
      [ \"\$a\" = $base ] || [ \"\$a\" = $new ] || { echo \"STOP: $dst sul Pi (\$a) non e' la base attesa ($base): qualcuno l'ha cambiato\"; exit 1; }
      echo ok $dst"
  done <<< "$SPEC"
  ssh -n $H "
    set -e
    [ -f $R/pi/autonomous/avoid_collision/registro.py ] || { echo 'STOP: manca avoid_collision/registro.py in wip'; exit 1; }
    [ -f $R/pi/sensors/actuator_log.py ] || { echo 'STOP: manca pi/sensors/actuator_log.py'; exit 1; }
    findmnt -no OPTIONS /media/root-ro | grep -q '^ro' || { echo 'STOP: /media/root-ro non e in sola lettura (stato inatteso)'; exit 1; }
    lib=\$(df -Pm /data | awk 'NR==2{print \$4}'); [ \"\$lib\" -ge 2048 ] || { echo 'STOP: /data con meno di 2 GB liberi'; exit 1; }
    echo \"interruttori: asmile_comanda_ok=\$([ -e /data/asmile_comanda_ok ] && echo SI || echo no)  limiter_ombra=\$([ -e /data/limiter_ombra ] && echo SI || echo no)  limite_velocita_ombra=\$([ -e /data/limite_velocita_ombra ] && echo SI || echo no)\"
    echo \"limiter vivo: \$(pgrep -af 'speed_limiter_v3[.]hw' || echo nessuno)\"
    echo controlli-pi-ok"
  [ "$DRY" = 1 ] && { echo "DRY=1: finito qui, niente scritto sul Pi"; exit 0; }
fi

PWS=$(security find-generic-password -s asmile-pi-sudo -w) || { echo "STOP: manca la voce asmile-pi-sudo nel Portachiavi"; exit 1; }
TMP=/tmp/freno_asmile_001_$$
ssh -n $H "rm -rf $TMP; mkdir -p $TMP"
if [ "$ROLL" != 1 ]; then
  while IFS='|' read -r dst base; do ssh -n $H "mkdir -p $TMP/$(dirname $dst)"; scp -q "$dst" "$H:$TMP/$dst"; done <<< "$SPEC"
fi
LISTA=$(echo "$SPEC" | tr '|\n' ': ')                       # percorso:md5 (niente | dentro bash -c remoto)
printf "%s\n" "$PWS" | ssh $H "sudo -S -p '' bash -c '
set -e
ROLL=$ROLL
mount -o remount,rw /media/root-ro
trap \"sync; mount -o remount,ro /media/root-ro\" EXIT
for riga in $LISTA; do
  dst=\${riga%%:*}; base=\${riga##*:}
  for pre in \"\" /media/root-ro; do
    d=\$pre$R/\$dst
    if [ \$ROLL = 1 ]; then
      if [ \$base = NUOVO ]; then rm -f \$d; else [ -f \$d.$BAK ] && cp -p \$d.$BAK \$d; fi
    else
      [ \$base != NUOVO ] && [ ! -f \$d.$BAK ] && cp -p \$d \$d.$BAK
      cp $TMP/\$dst \$d; chown asmile:asmile \$d; chmod 644 \$d
    fi
  done
  if [ \$ROLL != 1 ]; then
    a=\$(md5sum $TMP/\$dst | cut -c1-32); b=\$(md5sum $R/\$dst | cut -c1-32); c=\$(md5sum /media/root-ro$R/\$dst | cut -c1-32)
    [ \$a = \$b ] && [ \$a = \$c ] || { echo \"md5 diversi su \$dst\"; exit 1; }
    echo \"ok \$dst \$a\"
  else
    echo \"rollback \$dst\"
  fi
done
'
rm -rf $TMP"

if [ "$ROLL" = 1 ]; then echo "rollback fatto (nessun servizio toccato): al prossimo OFF->ON riparte il limiter del 25/11 (SENZA freno di Asmile)"; exit 0; fi
ssh -n $H "mkdir -p /data/prove_freno"; scp -q $PROVA "$H:/data/prove_freno/prova_prima_accensione.py"
echo "== import sul Pi (senza scrivere pyc, senza toccare il servo)"
ssh -n $H "cd $R/pi/autonomous && python3 -B -c '
import sys; sys.path.insert(0, \".\")
from speed_limiter_v3.controllo import carica_soglie, Controllo, FrenoDecel, FILE_COMANDA_OK
import speed_limiter_v3.hw, avoid_collision.riserva
assert FrenoDecel is not None, \"avoid_collision.attuazione non importato: il freno di Asmile resterebbe spento\"
c = carica_soglie(); print(\"import-ok  v_max\", c[\"velocita\"][\"v_max_kmh\"], \"avoid\", c[\"avoid_collision\"][\"attiva\"], \"interruttore\", FILE_COMANDA_OK)'"
cat <<EOF
== installato. Per Daniele (niente e' ripartito da solo):
   1) interruttore OFF -> ON: il master lancia il limiter nuovo. Controllo: ssh $H 'head -3 /tmp/speed_limiter_v3.log'
      deve dire "[LIMITER] freno di Asmile ATTIVO, limite di velocita' 20.0 km/h ATTIVO".
   2) TEST DI PRIMA ACCENSIONE a ruota sollevata: agents/prove/freno_asmile_20261210/LEGGIMI.md
   3) MASTER=1 (se installato): 'sudo systemctl restart master_switch' SOLO con interruttore OFF e bici ferma (lo fai tu).
   4) poi: bash deploy/registra_deploy.sh 001 "freno di Asmile 10/12: richieste di Asmile prioritarie + limite 20 km/h"
EOF
