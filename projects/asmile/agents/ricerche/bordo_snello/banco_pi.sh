#!/bin/zsh
# banco_pi.sh — asmile-bordo-snello 09/12: ms delle varianti SUL Pi 5 di #001, SOLA LETTURA.
# Copia i modelli di prova in /tmp/bordo_snello del Pi (mai /data/seg, mai il modello in uso), usa il venv gia' presente
# /data/seg/venv senza installare niente, gira con nice 19 sui core 2,3. Niente servizi, niente config, niente riavvii.
# Si RIFIUTA se #001 sta registrando (dual_cam_recorder attivo = probabile giro) o se il carico e' alto.
# Uso: banco_pi.sh [secondi_per_blocco=20]   (H=asmile-001 per Tailscale, default asmile in casa)
set -e
H=${H:-asmile}; SEC=${1:-20}
QUI=$(cd "$(dirname "$0")" && pwd); V=~/.asmile_seg_models/pi/bordo_snello
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
L=$V/banco_pi; mkdir -p $L
ssh -o ConnectTimeout=8 $H true || { echo "Pi $H NON raggiungibile: NON VERIFICATO"; exit 2; }
if ssh $H "pgrep -f dual_cam_recorder >/dev/null"; then echo "#001 sta registrando (giro?): non lancio niente"; exit 3; fi
LOAD=$(ssh $H "cut -d' ' -f1 /proc/loadavg"); echo "load $LOAD"
if awk -v l="$LOAD" 'BEGIN{exit !(l > 2.5)}'; then echo "Pi carico ($LOAD): rimando"; exit 4; fi
/Users/danielerinaldi/.asmile_depth_venv/bin/python - <<PY
import numpy as np; X=np.load("$HOME/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy"); np.save("$L/fotogrammi_32.npy", X[::6][:32])
PY
rm -f $L/*.onnx
IU=~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx        # in uso v1.1 (crea_sorgente_v1_1.py)
C=$V/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8
cp $IU $L/00_IN_USO_c1_int8.onnx
cp ${C}_q2.onnx $L/10_c1_int8_q2.onnx; cp ${C}_q4.onnx $L/10_c1_int8_q4.onnx
cp ~/.asmile_seg_models/pi/runs/round4/int8_asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_esclusi_int8.onnx $L/40_c1_esclusi_int8.onnx
cp ~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_fp32.onnx $L/41_c1_fp32.onnx
for c in fpn_mobilenetv4_conv_small ddrnet23slim_r4_p24 fpn_efficientvit_b0 fpn_mobileone_s0; do cp $V/ms_candidati/${c}_int8.onnx $L/20_${c}_int8.onnx; cp $V/ms_candidati/${c}_fp32.onnx $L/21_${c}_fp32.onnx; done
cp ~/.asmile_seg_models/pi/asmile_piccolino_stereo_fine4_v3d.onnx $L/st_fine4_v3d.onnx                    # stereo in uso (config/asmile_001.json)
ssh $H "mkdir -p /tmp/bordo_snello && test -x /data/seg/venv/bin/python"
scp -q $L/*.onnx $L/fotogrammi_32.npy $QUI/banco_pi.py $H:/tmp/bordo_snello/
ssh $H "cd /tmp/bordo_snello && nice -n 19 taskset -c 2,3 /data/seg/venv/bin/python banco_pi.py /tmp/bordo_snello $SEC 2>&1 | grep -v Warning" | tee $L/banco_pi_$(date +%Y%m%d_%H%M).txt
scp -q $H:/tmp/bordo_snello/risultati_banco_pi.json $QUI/risultati_banco_pi_$(date +%Y%m%d_%H%M).json
echo "Fatto. Sul Pi resta solo /tmp/bordo_snello (si cancella da solo al riavvio)."
