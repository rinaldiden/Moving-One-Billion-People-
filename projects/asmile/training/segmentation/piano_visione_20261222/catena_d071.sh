#!/bin/zsh
# catena_d071.sh — D071 Fase 2.1 (fronte cordolo): UN allenamento della rete intera, stesso grafo 512x288, con le etichette nuove del
# cordolo (stereo fine, etichetta_d071.py). Ricetta della scaletta: quota set nuovo 0,70, peso cordolo alto (--peso-cordolo 5: la classe 46 parte da 0,38 per frequenza -> ~1,9,
# fotogrammi con etichetta fine x4), KD dalla rete in uso fuori fascia (--kd-uso 1), vecchio maestro M3 spento su cordolo/marciapiede.
# Partenza dai pesi in uso (s4m_s0). Poi export int8 nhwc_rs, valuta_rete (classi protette), metro_d071 (cordolo + ms), giudica_cordolo.
# Aspetta: etichette d'esame finite (FINITO esame nel log) e il lucchetto del maestro (lo prende studente_d071 per tutto l'allenamento).
# Esce con ERRORE (mai FINITO) se manca qualcosa. Uso: SEMI="0 1" nohup zsh catena_d071.sh > ~/.asmile_seg_models/pi/bordo_snello/d071/catena.log 2>&1 &
QUI=$(cd "$(dirname "$0")" && pwd); ASM=$QUI/../../..; PY=~/.asmile_depth_venv/bin/python
BS=$ASM/agents/ricerche/bordo_snello; MP=$ASM/training/segmentation/modello_pi; RI=$ASM/training/segmentation/rete_intera_20261221
D=~/.asmile_seg_models/pi/bordo_snello/d071; M=~/.asmile_seg_models/pi/bordo_snello/maestro
R=~/.asmile_seg_models/pi/bordi/runs; O=~/.asmile_seg_models/pi/bordi/onnx; TAG=${TAG:-d71}
echo "inizio $(date '+%F %T')"
until grep -q "FINITO allena" $D/allena.log 2>/dev/null; do sleep 120; done
echo "etichette allena finite $(date '+%T')"
grep -q "FINITO esame" $D/esame.log 2>/dev/null || $PY -u $QUI/etichetta_d071.py --quali esame > $D/esame.log 2>&1
grep -q "FINITO esame" $D/esame.log || { echo "ERRORE $(date '+%T'): etichette d'esame non finite"; exit 1; }
echo "etichette esame finite $(date '+%T'); aspetto il controllo a occhio ($D/occhio_ok.json)"
until [ -s $D/occhio_ok.json ]; do sleep 60; done
nice -n 10 $PY $QUI/prepara_d071.py 2>&1 | grep -E "^set|fuga|FUGA|Error|Trace|PULITO"
$PY $QUI/prepara_d071.py --controlla || { echo "ERRORE $(date '+%T'): fuga di dati nel set d071: niente allenamento"; exit 1; }
cd $MP; export ASMILE_SEG_DATI=~/.asmile_seg_models/pi/dati_round4 ASMILE_SEG_SPLIT=$MP/split_round3.json
export PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3
for seme in ${=SEMI:-0 1}; do
  TS=${TAG}_s$seme; mkdir -p $R/$TS $D/$TS; rm -f $R/$TS/migliore.pt
  echo "allena $TS $(date '+%T')"
  nice -n 10 $PY -u $QUI/studente_d071.py --tag $TS --riempi 3 --peso-bordi 6 --banda-bordi 2 --lr ${LR:-0.001} --passi ${PASSI:-8000} \
     --kd 0 --loss-hr 1 --extra $M/extra_s4m.jsonl --peso-extra 1 --morbide $M/morbide_M3 --kd-maestro 1 --kd-T 2 --peso-stop 60 \
     --seme $seme --giro $D/set/allena.jsonl --quota-giro 0.70 --da $R/s4m_s0/migliore.pt \
     --kd-uso 1 --kd-maestro-via 45,46 --peso-cordolo ${PESO_CORDOLO:-5} 2>&1 | grep --line-buffered -v Warning > $R/$TS/log.txt
  if [ ! -s $R/$TS/migliore.pt ] || grep -q "FUGA DI DATI\|Traceback" $R/$TS/log.txt; then
    echo "ERRORE $(date '+%T'): allenamento $TS fallito. Ultime righe:"; tail -5 $R/$TS/log.txt; exit 1
  fi
  ASMILE_ESPORTA_DIR=$O nice -n 10 $PY esporta.py $R/$TS/migliore.pt 2>&1 | grep -E "accordo_int8|miou_prova" > $D/$TS/esporta.txt
  nice -n 10 $PY $BS/chirurgia_uscita.py $O/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8.onnx nhwc_rs 2>&1 | grep -v "W:onnx\|Warn" >> $D/$TS/esporta.txt
  ON=~/.asmile_seg_models/pi/bordo_snello/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_${TS}_int8_nhwc_rs.onnx
  [ -s $ON ] || { echo "ERRORE $(date '+%T'): export di $TS mancante ($ON)"; exit 1; }
  cp $ON $D/$TS/
  nice -n 10 $PY $RI/valuta_rete.py $ON --out $D/$TS/valuta_rete.json 2>&1 | grep -v "WARN\|Removing" > $D/$TS/valuta.log
  S2=""; [ $seme != 0 ] && [ -s $D/${TAG}_s0/misure.json ] && S2="--seme2 $D/${TAG}_s0/misure.json"
  nice -n 10 $PY $QUI/metro_d071.py --cand $ON --nome $TS --valuta $D/$TS/valuta_rete.json --ms ${=S2} --out $D/$TS/misure.json --giudica 2>&1 \
     | grep -v "WARN\|Removing\|^[0-9]* /" | tee $D/$TS/verdetto.txt
  echo "fatto $TS $(date '+%T')"
done
if [ -s $D/${TAG}_s0/misure.json ] && [ -s $D/${TAG}_s1/misure.json ]; then   # s0 rigiudicato col rumore dei due semi
  $PY -c "
import json,sys; sys.path.insert(0,'$QUI'); import giudica_d071 as J
a=json.load(open('$D/${TAG}_s0/misure.json')); b=json.load(open('$D/${TAG}_s1/misure.json'))
a['diff_recall_seme2']=b['diff_recall']; a['protette_seme2']=b.get('protette'); v=J.giudica_cordolo(a)
json.dump(v,open('$D/${TAG}_s0/misure_verdetto_2semi.json','w'),indent=1,ensure_ascii=False,default=str); print('s0 con s1:',v['verdetto'])" | tee -a $D/${TAG}_s0/verdetto.txt
fi
echo "FINITO $(date '+%F %T')"
