#!/usr/bin/env python3
"""test_persona_strisce.py — asmile-bordo-snello 09/12, casi di test chiesti da asmile-bordo-misura sulle varianti di coda.
Rigioco con le regole come sono (rigioco_code.sh -> asmile_nuovo, tag bsn_<tag>), giro session_20261203_173452:
  A "persone vere davanti" (01:23.4, t 5993,012 s): Daniele frena a 11,8 km/h per un adulto e un bambino che camminano in mezzo
    alla strada a 13-15 m, OLTRE le strisce. 10/12 riscritto (VETO di asmile-regressione): deve esserci un oggetto persona/bici a
    12-16 m NEL corridoio con >= 2 misure fra 01:22.4 e 01:23.9. Il test di prima (persona a 7,5-9,5 m + X1) guardava un pezzo
    dell'auto parcheggiata a sinistra: resta come caso_a_vecchio, solo nel registro.
  B "fari di notte non sono persone" (05:01.7, t ~6212,0 s): una macchia bassa (27 cm) a 9,9 m sui fari di un'auto. L'in uso la
    chiama 'bici'; q2pv la chiamava 'persona' e frenava (P1) per il motivo sbagliato (PASSA parziale 2). Non deve esserci un
    oggetto 'persona' fra 9 e 11 m con |x| < 0,5 m.
Uso: test_persona_strisce.py snIU snq2pw ...   (exit 1 se una variante fallisce; q2/q4/q2pv sono attese fallire, solo registro)"""
import json, os, sys

RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
SESS = "session_20261203_173452"


def finestra(r, t, toll=0.4):
    return [i for i, s in enumerate(r["serie"]) if abs(float(s[0]) - t) <= toll]


def caso_a_vecchio(r):
    """FINO AL 10/12 (solo registro): 'persona tenuta a 7,5-9,5 m + X1'. SBAGLIATO: con c1 quella 'persona 8,4 m' e' un pezzo dell'auto
    parcheggiata a SINISTRA (classe fine 'auto', classe tenuta dalla traccia), non le persone che attraversano (fotogramma guardato
    10/12, asmile-regressione + v1.2 corretta)."""
    idx = finestra(r, 5993.012)
    persona = any(o.get("classe") == "persona" and o.get("tenuto") and 7.5 <= o.get("d", 0) <= 9.5 for i in idx for o in r["viste"][i])
    x1 = any(r["serie"][i][3] == "X1" and "persona" in str(r["serie"][i][4]) for i in idx)
    return persona and x1


def caso_a(r):
    """10/12: le persone VERE (adulto + bambino) che camminano in mezzo alla strada OLTRE le strisce, a 13-15 m davanti, a destra del
    centro. Fra 01:22.4 e 01:23.9 (fino a 0,5 s dopo l'inizio della frenata di Daniele, t 5993,6) la catena deve avere un oggetto
    persona/bici a 12-16 m NEL corridoio (zona 'dentro') seguito da almeno 2 misure (stessa traccia). E' un test della VISTA, non
    della regola: a 13 m e 12 km/h le regole di Daniele (P1) la tengono d'occhio, non frenano."""
    t0 = 5993.012
    idx = [i for i, s in enumerate(r["serie"]) if t0 - 0.6 <= float(s[0]) <= t0 + 0.9]
    return any(o.get("classe") in ("persona", "bici") and 12.0 <= o.get("d", 0) <= 16.0 and o.get("zona") == "dentro"
               and o.get("n", 0) >= 2 for i in idx for o in r["viste"][i])


def caso_b(r):
    idx = finestra(r, 6212.015, 0.2)
    falsa = any(o.get("classe") == "persona" and 9.0 <= o.get("d", 0) <= 11.0 and abs(o.get("x", 9)) < 0.5 for i in idx for o in r["viste"][i])
    return not falsa


if __name__ == "__main__":
    ok = True
    for tag in sys.argv[1:] or ["snIU", "snq2pw"]:
        r = json.load(open(os.path.join(RUN, f"nuovo_{SESS}_bsn_{tag}.json")))
        e = dict(tag=tag, A_persone_vere=caso_a(r), B_fari_non_persona=caso_b(r), A_vecchio_registro=caso_a_vecchio(r))
        e["passa"] = e["A_persone_vere"] and e["B_fari_non_persona"]
        print(json.dumps(e))
        if not e["passa"] and tag not in ("snq2", "snq4", "snq2pv", "snq2p", "snq2pl"):
            ok = False
    sys.exit(0 if ok else 1)
