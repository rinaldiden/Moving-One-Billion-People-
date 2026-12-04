#!/bin/zsh
# misura_round4.sh <out.json> <onnx...> — valuta_onnx.py con conteggi per immagine (per confronta_round4.py), solo CPU.
# Default: prova #001 di round2/round3 (dati_round3 + split_round3). Per un'altra prova: ASMILE_SEG_DATI / ASMILE_SEG_SPLIT.
cd "$(dirname "$0")/../../.."                       # projects/asmile
export ASMILE_SEG_DATI=${ASMILE_SEG_DATI:-$HOME/.asmile_seg_models/pi/dati_round3}
export ASMILE_SEG_SPLIT=${ASMILE_SEG_SPLIT:-$PWD/training/segmentation/modello_pi/split_round3.json}
OUT=$1; shift
$HOME/.asmile_depth_venv/bin/python -u training/segmentation/modello_pi/valuta_onnx.py --ms --per-immagine --out $OUT "$@" 2>&1 | grep -v -i warn
