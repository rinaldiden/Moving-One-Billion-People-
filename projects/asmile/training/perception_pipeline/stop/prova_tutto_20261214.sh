#!/bin/bash
# 14/12: prova del modulo stop su tutti i video che ci sono gia' (giri #001 11/12 e 14/12, logger02 13-14/12). Pochi thread: gira il rigioco v1.2.5.
cd "$(dirname "$0")"
export STOP_THREADS=2
PY=~/.asmile_depth_venv/bin/python
for s in "asmile-001 session_20261214_142603" "asmile-001 session_20261211_143045" \
         "logger02 clip_20261214_104559" "logger02 clip_20261214_111723" "logger02 clip_20261213_141945" \
         "logger02 clip_20261213_184259" "logger02 clip_20261213_195039"; do
  echo "=== $s $(date +%H:%M:%S)"
  nice -n 10 $PY stop_maestro.py sessione $s 2>&1 | grep -v "Broken\|mux\|repeated\|Task fin\|Terminat\|trailer\|closing\|onnxruntime"
done
echo FINE $(date +%H:%M:%S)
