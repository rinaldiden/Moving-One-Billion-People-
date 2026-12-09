#!/bin/zsh
# prova_pi.sh — prova un modello del Pi SU #001 (01/12): copia ONNX + 200 fotogrammi di prova + uscite del Mac in /data/seg,
# lo fa girare su 2 core (gli altri 2 restano a camere/sensori) per N secondi e riporta ms, fotogrammi/s, temperatura,
# throttling e accordo col Mac. Non tocca freno, sterzo, servizi (venv a parte in /data/seg/venv).
# Uso: training/segmentation/modello_pi/prova_pi.sh <modello_int8.onnx> [secondi=180]
set -e
MOD=$1; SEC=${2:-180}; H=${H:-asmile}                                  # alias ssh del Mac: nessun indirizzo nel repo (Daniele 03/12)
P=/Users/danielerinaldi/.asmile_depth_venv/bin/python
D=~/.asmile_seg_models/pi/prova_pi; Q=$(basename $MOD .onnx)
cd "$(dirname "$0")"
$P - "$MOD" "$D" <<'PY'
import sys, numpy as np, onnxruntime as ort, os
mod, d = sys.argv[1], sys.argv[2]; X = np.load(f"{d}/fotogrammi_200.npy")
s = ort.InferenceSession(mod, providers=["CPUExecutionProvider"]); nm = s.get_inputs()[0].name
np.save(f"{d}/mac_{os.path.basename(mod)[:-5]}.npy", np.stack([s.run(None, {nm: x[None, None].astype(np.float32)})[0][0] for x in X]).astype(np.uint8))
PY
# onnxruntime a versione FISSA (pi/autonomous/requisiti_venv_seg.txt, 09/12): le uscite int8 dipendono dalla versione.
ORT=$(grep -E '^onnxruntime==' ../../../pi/autonomous/requisiti_venv_seg.txt)
ssh $H "test -x /data/seg/venv/bin/python" || ssh $H "cd /data/seg && python3 -m venv venv && ./venv/bin/pip install -q '$ORT' numpy"
ssh $H "/data/seg/venv/bin/python -c 'import onnxruntime as o; print(\"onnxruntime sul Pi:\", o.__version__)'"; echo "richiesto: $ORT"
scp -q $MOD $D/fotogrammi_200.npy $D/mac_$Q.npy prova_pi.py $H:/data/seg/
ssh $H "cd /data/seg; vcgencmd measure_temp; taskset -c 2,3 ./venv/bin/python prova_pi.py /data/seg/$Q.onnx 2 $SEC 2>&1 | grep -v Warning" | tee $D/${Q}_$(date +%Y%m%d_%H%M).txt
