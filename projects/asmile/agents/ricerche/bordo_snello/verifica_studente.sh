#!/bin/zsh
# verifica_studente.sh — asmile-bordo-snello 10/12: dopo studente_da_maestro.sh, per uno studente <tag>: export int8 (esporta.py, copie
# di prova in bordi/onnx), coda nhwc_rs (chirurgia_uscita.py), classi sui 7 giri del rigioco (4 del banco + 165941/171444 dai grezzi +
# 155957 dalla colonna del v4), rigioco con le regole COSI' COME SONO (rigioco_code.sh, md5 controllato), conteggio contro l'in uso
# rifatto con le stesse regole (snIUr) e test A/B. Uso: verifica_studente.sh <tag_studente> <tag_rigioco>
set -e
TS=$1; TR=$2
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; MP=$ASM/training/segmentation/modello_pi
PY=~/.asmile_depth_venv/bin/python; O=~/.asmile_seg_models/pi/bordi/onnx
cd $MP
ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json ASMILE_ESPORTA_DIR=$O \
  nice -n 10 $PY esporta.py ~/.asmile_seg_models/pi/bordi/runs/$TS/migliore.pt 2>&1 | grep -E "accordo_int8|miou_prova" || true
I8=$O/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8.onnx
nice -n 10 $PY $QUI/chirurgia_uscita.py $I8 nhwc_rs 2>&1 | grep -v "W:onnx\|Warn"
C=~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8_nhwc_rs.onnx
cd $ASM
for s in session_20261203_114254 session_20261203_171330 session_20261203_173452 session_20261201_151327 session_20261207_165941 session_20261207_171444; do
  nice -n 10 $PY training/virtuale/rigioca_copia_seg.py $s --onnx $C --tag $TR 2>&1 | grep -o "accordo.*"
done
nice -n 10 $PY training/virtuale/rigioca_copia_seg.py session_20261130_155957_39cced83 --da-video --video asmile-loggers/_confronti_arancione/session_20261130_155957_39cced83_v4.mp4 --onnx $C --tag $TR 2>&1 | grep -o "accordo.*"
# base dell'in uso con le STESSE regole: se regole/asmile_nuovo sono cambiati da quando snIUr e' stato rigiocato, lo rifaccio
ORA=$(md5 -q training/virtuale/asmile_nuovo.py training/virtuale/regole_asmile.py training/virtuale/rigioca_corridoio_v5.py | tr '\n' ' ')
grep -q "md5 fine $ORA" ~/.asmile_seg_models/pi/bordo_snello/rigioco/snIUr.txt 2>/dev/null || nice -n 10 $QUI/rigioco_code.sh snIUr
nice -n 10 $QUI/rigioco_code.sh $TR
cd $QUI
python3 conta_rigioco.py --base=snIUr $TR
python3 test_persona_strisce.py snIUr $TR || true
