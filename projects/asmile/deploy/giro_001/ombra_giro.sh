#!/bin/bash
# ombra_giro.sh — supervisore del giro su asmile #001 (01/12 notte). Gira come root (ombra_giro.service).
# Quando il registratore scrive una sessione (video_right.h264 che cresce), lancia SU QUELLA SESSIONE, in OMBRA:
#   - avoid_collision (core 3, nice 5)     -> /data/logging/avoid_collision/   (comanda=false: MAI --comanda qui)
#   - seg_ombra, modello piccolino (core 2-3, nice 5, 2 Hz) -> /data/logging/seg_ombra/
# e li chiude quando la registrazione si ferma (interruttore su 0). Sessione passata con --sessione: l'orologio del Pi
# riparte dal 30/10 senza rete, quindi "la piu' recente per data" puo' essere quella sbagliata; vale chi CRESCE adesso.
# Non tocca GPIO, freno, limiter, master. Venv: /data/seg/venv (onnxruntime, opencv-headless, numpy).
R=/home/asmile/wip/Moving-One-Billion-People-/projects/asmile
PY=/data/seg/venv/bin/python
LOG=/data/logging/ombra_giro.log
mkdir -p /data/logging/avoid_collision /data/logging/seg_ombra /run/asmile
chown asmile:asmile /data/logging/avoid_collision /data/logging/seg_ombra /run/asmile
log() { echo "$(date '+%F %T') $*" >> $LOG; }
corrente=""; pid_av=""; pid_seg=""
riavvii=0; attesa=5                          # rollback-guardian 02/12: attesa crescente e tetto ai riavvii per sessione
FERMA_DOPO_S=15                              # registrazione considerata ferma dopo 15 s senza crescere (era 5: rilanci inutili)
ferma() {
  for p in $pid_av $pid_seg; do kill -- -$p 2>/dev/null; done
  sleep 1; for p in $pid_av $pid_seg; do kill -9 -- -$p 2>/dev/null; done
  pid_av=""; pid_seg=""
}
trap 'ferma; exit 0' TERM INT
log "avvio supervisore"
if [ -e /data/camere_dirette ]; then log "ATTENZIONE: /data/camere_dirette presente (camere dirette): avoid in modo h264 non legge niente"; fi
while true; do
  ora=$(date +%s)
  s=""
  # tutte le sessioni, non "le piu' recenti per data": con l'orologio finto (30/10) le vecchie hanno date nel futuro
  for v in /home/asmile/training_sessions/session_*/video_right.h264; do
    [ -f "$v" ] || continue
    eta=$((ora - $(stat -c %Y "$v" 2>/dev/null || echo 0)))
    sz=$(stat -c %s "$v" 2>/dev/null || echo 0)
    [ $eta -ge 0 ] && [ $eta -le $FERMA_DOPO_S ] && [ "$sz" -gt 200000 ] && { s=$(dirname "$v"); break; }
  done
  if [ "$s" != "$corrente" ]; then
    ferma
    [ "$s" != "$corrente" ] && [ -n "$s" ] && { riavvii=0; attesa=5; }
    corrente="$s"
    if [ -n "$s" ] && [ $riavvii -ge 10 ]; then
      [ -z "$avvisato" ] && log "STOP: 10 riavvii su $(basename $s), non rilancio piu' su questa sessione"; avvisato=1
    elif [ -n "$s" ]; then
      avvisato=""
      log "sessione $(basename $s): parto avoid + seg_ombra (ombra)"
      cd $R/pi/autonomous
      setsid runuser -u asmile -- taskset -c 3 nice -n 5 $PY -u -m avoid_collision.servizio --sessione "$s" --da-fine \
          --registro /data/logging/avoid_collision >> /data/logging/avoid_collision/servizio.log 2>&1 &
      pid_av=$!
      setsid runuser -u asmile -- taskset -c 2,3 nice -n 5 $PY -u -m seg_ombra.servizio --sessione "$s" --hz 2 \
          --registro /data/logging/seg_ombra >> /data/logging/seg_ombra/servizio.log 2>&1 &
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
      attesa=$((attesa * 2)); [ $attesa -gt 120 ] && attesa=120
    fi
  fi
  sleep 2
done
