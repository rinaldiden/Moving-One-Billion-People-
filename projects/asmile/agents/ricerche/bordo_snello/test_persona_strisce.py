#!/usr/bin/env python3
"""test_persona_strisce.py — asmile-bordo-snello 09/12, casi di test chiesti da asmile-bordo-misura sulle varianti di coda.
Rigioco con le regole come sono (rigioco_code.sh -> asmile_nuovo, tag bsn_<tag>), giro session_20261203_173452:
  A "persona sulle strisce a 8 m" (01:23.4, t 5993,012 s): Daniele frena a 11,8 km/h. Deve esserci un oggetto 'persona' tenuto fra
    7,5 e 9,5 m E la regola X1 (persona sulle strisce). Con q2 la macchia di ~9 px usciva 'veicolo' (PASSA parziale 1).
  B "fari di notte non sono persone" (05:01.7, t ~6212,0 s): una macchia bassa (27 cm) a 9,9 m sui fari di un'auto. L'in uso la
    chiama 'bici'; q2pv la chiamava 'persona' e frenava (P1) per il motivo sbagliato (PASSA parziale 2). Non deve esserci un
    oggetto 'persona' fra 9 e 11 m con |x| < 0,5 m.
Uso: test_persona_strisce.py snIU snq2pw ...   (exit 1 se una variante fallisce; q2/q4/q2pv sono attese fallire, solo registro)"""
import json, os, sys

RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
SESS = "session_20261203_173452"


def finestra(r, t, toll=0.4):
    return [i for i, s in enumerate(r["serie"]) if abs(float(s[0]) - t) <= toll]


def caso_a(r):
    idx = finestra(r, 5993.012)
    persona = any(o.get("classe") == "persona" and o.get("tenuto") and 7.5 <= o.get("d", 0) <= 9.5 for i in idx for o in r["viste"][i])
    x1 = any(r["serie"][i][3] == "X1" and "persona" in str(r["serie"][i][4]) for i in idx)
    return persona and x1


def caso_b(r):
    idx = finestra(r, 6212.015, 0.2)
    falsa = any(o.get("classe") == "persona" and 9.0 <= o.get("d", 0) <= 11.0 and abs(o.get("x", 9)) < 0.5 for i in idx for o in r["viste"][i])
    return not falsa


if __name__ == "__main__":
    ok = True
    for tag in sys.argv[1:] or ["snIU", "snq2pw"]:
        r = json.load(open(os.path.join(RUN, f"nuovo_{SESS}_bsn_{tag}.json")))
        e = dict(tag=tag, A_persona_strisce=caso_a(r), B_fari_non_persona=caso_b(r))
        e["passa"] = e["A_persona_strisce"] and e["B_fari_non_persona"]
        print(json.dumps(e))
        if not e["passa"] and tag not in ("snq2", "snq4", "snq2pv", "snq2p", "snq2pl"):
            ok = False
    sys.exit(0 if ok else 1)
