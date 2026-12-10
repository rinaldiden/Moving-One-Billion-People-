#!/bin/zsh
# s4n.sh — asmile-bordo-snello 10/12: correzione di s4m_s0 (TIENI IL BUONO: parte da s4m_s0, che vede meglio gli stop) con la KD di M3
# solo dove M3 e SAM 3 concordano sui fotogrammi SAM 3 (--kd-accordo): deve riportare strisce e marciapiede a c1 senza perdere stop
# e persone. UN seme (Daniele: niente secondo seme, lo sostituisce la guida vera). Poi export int8 + nhwc_rs + rigioco + test.
QUI=$(cd "$(dirname "$0")" && pwd); MP=$QUI/../../../training/segmentation/modello_pi; PY=~/.asmile_depth_venv/bin/python
M=~/.asmile_seg_models/pi/bordo_snello/maestro; R=~/.asmile_seg_models/pi/bordi/runs; TS=s4n_s0; mkdir -p $R/$TS; O=$M/s4n.txt
cd $MP; export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
echo "$(date '+%F %T') allenamento $TS" >> $O
nice -n 10 $PY -u $QUI/studente_morbido.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr 0.003 --passi 6000 --kd 0 --loss-hr 1 \
   --extra $M/extra_s4m.jsonl --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop 60 --kd-accordo --seme 0 \
   --da $R/s4m_s0/migliore.pt 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
nice -n 10 $PY -u bordi_misura.py $R/$TS/migliore.pt --varianti bordo --out $R/$TS/bordi.json 2>&1 | grep -v "^[0-9]*/" | grep -v Warn > $R/$TS/bordi.txt
nice -n 10 $PY -u confronta.py $R/c1_rif $R/$TS 2>&1 | grep -v Warn > $R/$TS/cancello.txt
grep VERDETTO $R/$TS/cancello.txt >> $O
$QUI/verifica_studente.sh $TS sns4n0 2>&1 | grep -v "accordo pixel" >> $O
cd $QUI; C=~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl
nice -n 10 $PY valuta_vero.py $R/s4m_s0,$R/$TS --onnx ${C}_c1_guaina_int8_nhwc_rs.onnx,${C}_${TS}_int8_nhwc_rs.onnx --out $M/valuta_vero_s4n.json > /dev/null 2>&1
$PY test_casi_daniele.py snIUr sns4m0 sns4n0 >> $O 2>&1; $PY stop_eventi.py snIUr sns4m0 sns4n0 | tail -1 >> $O 2>&1
$PY confronta_grafo.py ${C}_c1_guaina_int8_nhwc_rs.onnx ${C}_${TS}_int8_nhwc_rs.onnx >> $O 2>&1
echo "S4N FINITO $(date '+%F %T')" >> $O
