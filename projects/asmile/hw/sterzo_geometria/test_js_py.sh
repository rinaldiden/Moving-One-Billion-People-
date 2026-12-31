#!/bin/sh
# JS e PY devono dare gli stessi numeri sugli stessi casi (come ../sterzo/avantreno_sim/test_js_py.sh)
cd "$(dirname "$0")"
TMP=$(mktemp -d)
PY=${PY:-$HOME/.asmile_depth_venv/bin/python}
node -e '
const C=require("./cinematica.js");
const casi=[{}, {tau:6.5,e:60},{tau:18,e:45,sigma:0},{tau:16,sigma:15,e:50,s:60},{tau:-6.5,e:45,toe0:1.5,ack:0.5}];
for (const c of casi){ const p=Object.assign({},C.OGGI,c); const s=C.sintesi(p,25);
 console.log([s.trail0,s.scrub0,s.px0,s.rollio_dentro,s.alzata,s.camber_int,s.camber_est,s.yaw_int,s.yaw_est,s.K_stat,s.K_din,s.K_tot,s.limite_frenata_g,s.ritorna?1:0].map(x=>Number(x).toFixed(4)).join(" "));}' > $TMP/js.txt
$PY -c '
from cinematica import *
casi=[{}, dict(tau=6.5,e=60),dict(tau=18,e=45,sigma=0),dict(tau=16,sigma=15,e=50,s=60),dict(tau=-6.5,e=45,toe0=1.5,ack=0.5)]
for c in casi:
  s=sintesi(replace(OGGI,**c),25)
  print(" ".join("%.4f"%float(x) for x in [s["trail0"],s["scrub0"],s["px0"],s["rollio_dentro"],s["alzata"],s["camber_int"],s["camber_est"],s["yaw_int"],s["yaw_est"],s["K_stat"],s["K_din"],s["K_tot"],s["limite_frenata_g"],1 if s["ritorna"] else 0]))
' > $TMP/py.txt
[ -s $TMP/js.txt ] || { echo "0 casi: FALLITO"; exit 1; }
diff $TMP/js.txt $TMP/py.txt && echo "JS = PY: OK ($(wc -l < $TMP/js.txt) casi)"
