#!/bin/zsh
# banco_pi.sh — asmile-bordo-snello 09/12 (v2 dopo il PASSA parziale di asmile-bordo-misura): ms delle varianti SUL Pi 5 di #001,
# SOLA LETTURA. Copia i modelli di prova in /tmp/bordo_snello del Pi (mai /data/seg, mai il modello in uso), usa il venv gia'
# presente /data/seg/venv senza installare niente, gira con nice 19 sui core 2,3. Niente servizi, niente config, niente riavvii.
# Si RIFIUTA se: #001 registra (processo [d]ual_cam_recorder o unita' di registrazione attive), servizi di visione attivi
# (ombra_giro, avoid_collision, asmile/seg_ombra in esecuzione: usano i core 2-3), carico alto, temperatura > 70 C, throttled != 0x0.
# banco_pi.py ricontrolla A OGNI BLOCCO (registra? > 75 C? throttled?) e si ferma salvando quel che ha.
# Uso: banco_pi.sh [secondi_per_blocco=20]   (H=asmile-001 per Tailscale, default asmile in casa)
set -e
H=${H:-asmile}; SEC=${1:-20}
QUI=$(cd "$(dirname "$0")" && pwd); V=~/.asmile_seg_models/pi/bordo_snello
L=$V/banco_pi; mkdir -p $L
S="ssh -o BatchMode=yes -o ConnectTimeout=8 $H"
$=S true 2>/dev/null || { echo "Pi $H NON raggiungibile (BatchMode): NON VERIFICATO"; exit 2; }
scp -o BatchMode=yes -q $QUI/controllo_pi.sh $H:/tmp/bordo_snello_controllo.sh
$=S "bash /tmp/bordo_snello_controllo.sh" || { echo "Il Pi non e' libero: non lancio niente."; exit 3; }
/Users/danielerinaldi/.asmile_depth_venv/bin/python - <<PY
import numpy as np, onnxruntime as ort; X=np.load("$HOME/.asmile_seg_models/pi/prova_pi/fotogrammi_200.npy"); np.save("$L/fotogrammi_32.npy", X[::6][:32]); np.save("$L/fotogrammi_conf.npy", X)
s=ort.InferenceSession("$HOME/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx", providers=["CPUExecutionProvider"])
np.save("$L/mac_in_uso.npy", np.stack([s.run(None, {"gray": x[None, None].astype(np.float32)})[0][0] for x in X]))   # uscite del Mac (ORT 1.31.1)
PY
rm -f $L/*.onnx
IU=~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8.onnx        # in uso v1.1 (crea_sorgente_v1_1.py)
C=$V/chirurgia/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_int8
cp $IU $L/00_IN_USO_c1_int8.onnx
for v in nhwc_rs q2px q2 q4; do cp ${C}_$v.onnx $L/10_c1_int8_$v.onnx; done
cp ~/.asmile_seg_models/pi/runs/round4/int8_asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_esclusi_int8.onnx $L/40_c1_esclusi_int8.onnx
cp ~/.asmile_seg_models/pi/asmile_seg_ddrnet23slim_r4_512x288_61cl_c1_guaina_fp32.onnx $L/41_c1_fp32.onnx
for c in fpn_mobilenetv4_conv_small ddrnet23slim_r4_p24 fpn_efficientvit_b0 fpn_mobileone_s0; do cp $V/ms_candidati/${c}_int8.onnx $L/20_${c}_int8.onnx; cp $V/ms_candidati/${c}_fp32.onnx $L/21_${c}_fp32.onnx; done
cp ~/.asmile_seg_models/pi/asmile_piccolino_stereo_fine4_v3d.onnx $L/st_fine4_v3d.onnx                    # stereo in uso (config/asmile_001.json)
$=S "mkdir -p /tmp/bordo_snello && test -x /data/seg/venv/bin/python"
cp $QUI/../../../pi/autonomous/requisiti_venv_seg.txt $L/
scp -o BatchMode=yes -q $L/*.onnx $L/fotogrammi_32.npy $L/fotogrammi_conf.npy $L/mac_in_uso.npy $L/requisiti_venv_seg.txt $QUI/banco_pi.py $H:/tmp/bordo_snello/
D=$(date +%Y%m%d_%H%M)
$=S "cd /tmp/bordo_snello && nice -n 19 taskset -c 2,3 /data/seg/venv/bin/python banco_pi.py /tmp/bordo_snello $SEC 2>&1 | grep -v Warning" | tee $L/banco_pi_$D.txt || true
scp -o BatchMode=yes -q $H:/tmp/bordo_snello/risultati_banco_pi.json $QUI/risultati_banco_pi_$D.json && echo "risultati: $QUI/risultati_banco_pi_$D.json"
echo "Fatto. Sul Pi resta solo /tmp/bordo_snello (si cancella da solo al riavvio)."
