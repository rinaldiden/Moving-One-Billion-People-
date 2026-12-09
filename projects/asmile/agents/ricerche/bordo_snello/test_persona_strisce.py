#!/usr/bin/env python3
"""test_persona_strisce.py — asmile-bordo-snello 09/12, caso di test chiesto da asmile-bordo-misura (PASSA parziale su q2).
Giro session_20261203_173452, 01:23.4 (t = 5993,012 s): Daniele frena a 11,8 km/h per una PERSONA a 8,4 m sulle strisce.
Con la segmentazione in uso la regola X1 ("persona sulle strisce: precedenza") scatta; con q2 la stessa macchia (larga 0,23 m,
~9 px a 512) usciva come 'veicolo' e X1 no. Il test passa se, nel rigioco con le regole come sono (rigioco_code.sh -> asmile_nuovo
tag bsn_<tag>), nel fotogramma della frenata (+-0,4 s):
  (1) c'e' un oggetto 'persona' tenuto fra 7,5 e 9,5 m;
  (2) l'azione e' X1 frena_dolce per una persona sulle strisce.
Uso: test_persona_strisce.py snIU snq2 snq2p snq2pl   (exit 1 se una variante diversa da q2/q4 fallisce)"""
import json, os, sys

RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
SESS, T, TOLL = "session_20261203_173452", 5993.012, 0.4


def prova(tag):
    r = json.load(open(os.path.join(RUN, f"nuovo_{SESS}_bsn_{tag}.json")))
    idx = [i for i, s in enumerate(r["serie"]) if abs(float(s[0]) - T) <= TOLL]
    persona = any(o.get("classe") == "persona" and o.get("tenuto") and 7.5 <= o.get("d", 0) <= 9.5 for i in idx for o in r["viste"][i])
    x1 = [r["serie"][i] for i in idx if r["serie"][i][3] == "X1" and "persona" in str(r["serie"][i][4])]
    return dict(tag=tag, persona_vista=persona, x1=bool(x1), azione=(str(x1[0][4])[:80] if x1 else ""), passa=persona and bool(x1))


if __name__ == "__main__":
    ok = True
    for t in sys.argv[1:] or ["snIU", "snq2p"]:
        e = prova(t); print(json.dumps(e, ensure_ascii=False))
        if not e["passa"] and t not in ("snq2", "snq4"):
            ok = False
    sys.exit(0 if ok else 1)
