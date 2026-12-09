#!/bin/zsh
# rigioco_code.sh — asmile-bordo-snello 09/12: rigioco con le regole COSI' COME SONO (non le tocco) per le varianti di coda.
# Le classi delle copie (ricca_<sess>_<tag>.npz) le fa prima rigioca_copia_seg.py. Qui: asmile_nuovo.py sui 4 giri del banco
# (quelli su cui sono tarate le regole) e confronto_v11.py sui giri 07/12 165941 e 171444 (+ asmile_nuovo su 155957 del 30/11).
# ATTENZIONE: training/virtuale/asmile_nuovo.py e regole_asmile.py hanno modifiche NON committate di un altro agente (linea di
# stop): non le tocco; registro l'md5 prima e dopo e se cambia a meta' il giro si butta e si rifa'.
# Uso: rigioco_code.sh snIU snq2p ...   -> ~/.asmile_seg_models/pi/bordo_snello/rigioco/<tag>_*.txt
cd "$(dirname "$0")/../../.."          # projects/asmile
P=~/.asmile_depth_venv/bin/python; O=~/.asmile_seg_models/pi/bordo_snello/rigioco; mkdir -p $O
B4=session_20261203_114254,session_20261203_171330,session_20261203_173452,session_20261201_151327
firma() { md5 -q training/virtuale/asmile_nuovo.py training/virtuale/regole_asmile.py training/virtuale/rigioca_corridoio_v5.py | tr '\n' ' '; }
for t in "$@"; do
  while true; do
    f0=$(firma)
    { echo "md5 $f0"
      ASMILE_RICCA=$t nice -n 10 $P training/virtuale/asmile_nuovo.py --sessioni $B4,session_20261130_155957_39cced83 --tag bsn_$t 2>&1 | grep -E "PRIMA|^->|Error"
      for s in session_20261207_165941 session_20261207_171444; do
        ASMILE_RICCA=$t nice -n 10 $P training/virtuale/confronto_v11.py $s --senza-video --tag bsn_$t 2>&1 | grep -E "frenate Daniele|Error"
      done; } > $O/${t}.txt 2>&1
    f1=$(firma); echo "md5 fine $f1" >> $O/${t}.txt
    [[ "$f0" == "$f1" ]] && break
    echo "regole cambiate durante il rigioco di $t: rifaccio" >&2
  done
done
