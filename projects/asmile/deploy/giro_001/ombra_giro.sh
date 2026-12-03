#!/bin/bash
# ombra_giro.sh — supervisore del giro su asmile #001 (01/12 notte). Gira come root (ombra_giro.service).
# Quando il registratore scrive una sessione (video_right.h264 che cresce), lancia SU QUELLA SESSIONE, in OMBRA:
#   - avoid_collision (core 3, nice 5)     -> /data/logging/avoid_collision/   (comanda=false: MAI --comanda qui)
#   - seg_ombra, modello piccolino (core 2-3, nice 5, 2 Hz) -> /data/logging/seg_ombra/
# e li chiude quando la registrazione si ferma (interruttore su 0). Sessione passata con --sessione: l'orologio del Pi
# riparte dal 30/10 senza rete, quindi "la piu' recente per data" puo' essere quella sbagliata; vale chi CRESCE adesso.
# Non tocca GPIO, freno, limiter, master. Venv: /data/seg/venv (onnxruntime, opencv-headless, numpy).
# Dentro avoid gira anche la POLICY in ombra (policy/ombra.py): una riga 'policy' per ogni decisione, mai comanda.
R=${R:-/home/asmile/wip/Moving-One-Billion-People-/projects/asmile}
PY=${PY:-/data/seg/venv/bin/python}
DL=${DL:-/data/logging}                      # (variabili solo per la prova sul Mac: sul Pi valgono i default)
SESS=${SESS:-/home/asmile/training_sessions}
LOG=$DL/ombra_giro.log
mkdir -p $DL/avoid_collision $DL/seg_ombra; mkdir -p /run/asmile 2>/dev/null
chown asmile:asmile $DL/avoid_collision $DL/seg_ombra /run/asmile 2>/dev/null
log() { echo "$(date '+%F %T') $*" >> $LOG; }
corrente=""; pid_av=""; pid_seg=""
A0=${ATTESA0:-5}; AMAX=${ATTESA_MAX:-120}
riavvii=0; attesa=$A0; ultima_sessione=""                          # rollback-guardian 02/12: attesa crescente e tetto ai riavvii per sessione
FERMA_DOPO_S=15                              # registrazione considerata ferma dopo 15 s senza crescere (era 5: rilanci inutili)
ferma() {
  for p in $pid_av $pid_seg; do kill -- -$p 2>/dev/null; done
  sleep 1; for p in $pid_av $pid_seg; do kill -9 -- -$p 2>/dev/null; done
  # 03/12: i lettori dei video (bash + tail -f + ffmpeg) di avoid/seg_ombra restavano vivi dopo la chiusura (tail -f non
  # finisce mai da solo) e mangiavano CPU ad Asmile: si chiudono per nome, solo quelli sulle sessioni del registratore
  pkill -f "tail -c [+0-9]* -f.*$SESS/session_" 2>/dev/null || true
  pid_av=""; pid_seg=""
}
trap 'ferma; exit 0' TERM INT
log "avvio supervisore"
# REGOLA Daniele 02/12 (decisioni e azioni sempre registrate e ispezionabili): il registro dell'interruttore del master sta in
# /tmp (si perde al riavvio con l'overlay). Senza toccare il master, lo si copia in /data ogni 30 s, un file per avvio.
mkdir -p $DL/switch; BOOT=$(cut -c1-8 /proc/sys/kernel/random/boot_id 2>/dev/null || echo boot); giri=0
if [ -e /data/camere_dirette ]; then log "ATTENZIONE: /data/camere_dirette presente (camere dirette): avoid in modo h264 non legge niente"; fi
while true; do
  ora=$(date +%s)
  s=""
  # tutte le sessioni, non "le piu' recenti per data": con l'orologio finto (30/10) le vecchie hanno date nel futuro
  for v in $SESS/session_*/video_right.h264; do
    [ -f "$v" ] || continue
    eta=$((ora - $(stat -c %Y "$v" 2>/dev/null || echo 0)))
    sz=$(stat -c %s "$v" 2>/dev/null || echo 0)
    [ $eta -ge 0 ] && [ $eta -le $FERMA_DOPO_S ] && [ "$sz" -gt 200000 ] && { s=$(dirname "$v"); break; }
  done
  if [ "$s" != "$corrente" ]; then
    ferma
    # azzera solo per una sessione NUOVA (rollback-guardian 02/12: dopo un crash corrente="" e il tetto non scattava mai)
    [ -n "$s" ] && [ "$s" != "$ultima_sessione" ] && { riavvii=0; attesa=$A0; ultima_sessione="$s"; }
    corrente="$s"
    if [ -n "$s" ] && [ $riavvii -ge 10 ]; then
      [ -z "$avvisato" ] && log "STOP: 10 riavvii su $(basename $s), non rilancio piu' su questa sessione"; avvisato=1
    elif [ -n "$s" ] && [ -e /data/asmile_bordo ]; then
      # 03/12 (Daniele): con /data/asmile_bordo la sessione la registra e la guarda ASMILE stesso (pi/autonomous/asmile, camere
      # dirette, depth stereo + segmentazione + guida in un processo): avoid e seg_ombra a parte NON partono (doppio carico)
      log "sessione $(basename $s): la guarda Asmile (/data/asmile_bordo), niente avoid/seg_ombra"
    elif [ -n "$s" ]; then
      avvisato=""
      log "sessione $(basename $s): parto avoid + seg_ombra (ombra)"
      cd $R/pi/autonomous
      setsid runuser -u asmile -- taskset -c 3 nice -n 5 $PY -u -m avoid_collision.servizio --sessione "$s" --da-fine \
          --registro $DL/avoid_collision >> $DL/avoid_collision/servizio.log 2>&1 &
      pid_av=$!
      setsid runuser -u asmile -- taskset -c 2,3 nice -n 5 $PY -u -m seg_ombra.servizio --sessione "$s" --hz 2 \
          --registro $DL/seg_ombra >> $DL/seg_ombra/servizio.log 2>&1 &
      pid_seg=$!
    else
      log "registrazione ferma: chiusi avoid e seg_ombra"
    fi
  elif [ -n "$corrente" ]; then
    # morto mentre la sessione cresce: riparte (max uno ogni 5 s)
    if [ -n "$pid_av" ] && ! kill -0 $pid_av 2>/dev/null; then log "avoid morto, riparto"; pid_av=""; corrente=""; fi
    if [ -n "$pid_seg" ] && ! kill -0 $pid_seg 2>/dev/null; then log "seg_ombra morto, riparto"; pid_seg=""; corrente=""; fi
    if [ -z "$corrente" ]; then
      ferma; riavvii=$((riavvii + 1)); log "riavvio $riavvii, attendo ${attesa} s"; sleep $attesa
      attesa=$((attesa * 2)); [ $attesa -gt $AMAX ] && attesa=$AMAX
    fi
  fi
  giri=$((giri + 1))
  if [ $((giri % 15)) -eq 0 ] && [ -f /tmp/asmile_switch.csv ]; then
    cp /tmp/asmile_switch.csv $DL/switch/asmile_switch_${BOOT}.csv 2>/dev/null
  fi
  sleep 2
done
