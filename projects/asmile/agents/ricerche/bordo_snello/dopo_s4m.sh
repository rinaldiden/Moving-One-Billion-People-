#!/bin/zsh
# dopo_s4m.sh — asmile-bordo-snello 10/12 (P21): quando la catena s4m e' finita, per ogni seme: export int8 + nhwc_rs + rigioco 7 giri
# (verifica_studente.sh), poi test vero/fisso anche sull'int8 (valuta_vero.py), casi di Daniele 101/105, stop per evento, grafo.
QUI=$(cd "$(dirname "$0")" && pwd); PY=~/.asmile_depth_venv/bin/python; M=~/.asmile_seg_models/pi/bordo_snello/maestro
R=~/.asmile_seg_models/pi/bordi/runs; C=~/.asmile_seg_models/pi/bordo_snello/chirurgia; O=$M/dopo_s4m.txt
until grep -q "CATENA FINITA" $M/catena_s4m.txt; do sleep 60; done
for S in 0 1; do
  echo "=== s4m_s$S $(date '+%F %T')" >> $O
  $QUI/verifica_studente.sh s4m_s$S sns4m$S >> $O 2>&1
done
cd $QUI
I=$C/asmile_seg_ddrnet23slim_r4_512x288_61cl
nice -n 10 $PY valuta_vero.py $R/s3b_s0,$R/s3b_s1,$R/s4m_s0,$R/s4m_s1 --onnx ${I}_c1_guaina_int8_nhwc_rs.onnx,${I}_s4m_s0_int8_nhwc_rs.onnx,${I}_s4m_s1_int8_nhwc_rs.onnx --out $M/valuta_vero_s4m.json 2>&1 | grep -v Warn | tail -3 >> $O
$PY test_casi_daniele.py snIUr sns3b0 sns3b1 sns4m0 sns4m1 >> $O 2>&1
$PY stop_eventi.py snIUr sns3b0 sns3b1 sns4m0 sns4m1 >> $O 2>&1
for S in 0 1; do $PY confronta_grafo.py ${I}_c1_guaina_int8_nhwc_rs.onnx ${I}_s4m_s${S}_int8_nhwc_rs.onnx >> $O 2>&1; done
echo "DOPO FINITO $(date '+%F %T')" >> $O
