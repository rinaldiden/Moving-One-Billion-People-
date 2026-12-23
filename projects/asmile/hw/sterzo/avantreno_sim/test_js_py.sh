#!/bin/sh
# confronta geom.js con geom.py sugli stessi casi: devono dare gli stessi numeri
cd "$(dirname "$0")"
node -e '
const G=require("./geom.js");
for (const c of [[-6.5,0,-60,63],[18,16,45,60],[15,8,30,40]]){
 const w=G.ruota({R:266,tau:c[0],sigma:c[1],e:c[2],s:c[3],T:926}); const s=w.stato(0), k=G.curva(w,30,1150);
 console.log([s.trail,s.scrub,s.px,k.leanIn,k.dhMean,k.inn.camber,k.out.camber,k.out.trail].map(x=>x.toFixed(3)).join(" "));
}' > /tmp/js.txt
/usr/bin/python3 -c '
from geom import *
for c in [(-6.5,0,-60,63),(18,16,45,60),(15,8,30,40)]:
  w=Ruota(R=266,tau=c[0],sigma=c[1],e=c[2],s=c[3],T=926); s=w.stato(0); k=Veicolo(w,1150).curva(30)
  print(" ".join("%.3f"%x for x in [s["trail"],s["scrub"],s["px"],k["lean_in"],k["dh_mean"],k["inn"]["camber"],k["out"]["camber"],k["out"]["trail"]]))
' > /tmp/py.txt
diff /tmp/js.txt /tmp/py.txt && echo "JS = PY: OK" && cat /tmp/js.txt
