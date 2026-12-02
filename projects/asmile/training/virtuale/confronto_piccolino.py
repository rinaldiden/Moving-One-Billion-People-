#!/usr/bin/env python3
"""confronto_piccolino.py — la decisione calcolata SOLO dal piccolino con la sua depth (video_piccolino.py) contro le frenate
vere di Daniele (manovre_001.csv), con le stesse regole di confronto_con_daniele.py (anticipo 2 s, tolleranza 2 s, episodi
in moto sopra 5 km/h). Accanto, se c'e', il confronto della stereo di avoid sullo stesso tratto (registro del Pi).
Uso: python3 confronto_piccolino.py <video_piccolino.jsonl> [avoid_collision_..._confronto_daniele.json]
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from confronto_con_daniele import episodi, MANOVRE, ANTICIPO_S, TOLL_S   # noqa: E402


def main():
    r = [json.loads(l) for l in open(sys.argv[1])]
    r = [x for x in r if x.get("sensori")]
    if not r:
        print("nessun campione coi sensori"); return
    serie = [(x["t_ms"] / 1000.0, x["livello"] in ("frenata", "emergenza")) for x in r]
    serie_p = [(x["t_ms"] / 1000.0, x.get("policy") in ("STOP", "EMERGENZA") or (x.get("policy_a") or 0) > 0.05) for x in r]
    vel = [(x["t_ms"] / 1000.0, x["v"]) for x in r]
    t0, t1 = serie[0][0], serie[-1][0]
    fren = []
    for m in csv.DictReader(open(MANOVRE)):
        try:
            t = int(float(m["t_ms"])) / 1000.0
        except ValueError:
            continue
        if m["tipo"] == "frenata" and m["classe"] in ("umano", "stop_umano") and t0 <= t <= t1 and m.get("ora", "")[:10] == "2026-12-02":
            fren.append(t)
    in_moto = lambda a, b: max((v for t, v in vel if a <= t <= b), default=0) >= 5 / 3.6
    def conta(sr):
        pr = [t for t in fren if any(on for tt, on in sr if t - ANTICIPO_S <= tt <= t + 0.3)]
        e = [x for x in episodi(sr) if in_moto(*x)]
        return pr, e, [x for x in e if not any(x[0] - TOLL_S <= t <= x[1] + TOLL_S for t in fren)]
    presi, ep, piu = conta(serie)
    presi_p, ep_p, piu_p = conta(serie_p)
    liv = {}
    for x in r:
        liv[x["livello"]] = liv.get(x["livello"], 0) + 1
    out = dict(registro=os.path.basename(sys.argv[1]), frenate_daniele=len(fren), piccolino_le_anticipa=len(presi),
               episodi_in_moto=len(ep), in_piu=len(piu), in_piu_t=[round(a, 1) for a, b in piu],
               mancate_t=[round(t, 1) for t in fren if t not in presi], livelli=liv,
               policy_le_anticipa=len(presi_p), policy_episodi_in_moto=len(ep_p), policy_in_piu=len(piu_p),
               policy_in_piu_t=[round(a, 1) for a, b in piu_p], policy_mancate_t=[round(t, 1) for t in fren if t not in presi_p])
    json.dump(out, open(sys.argv[1][:-6] + "_confronto.json", "w"), indent=1)
    print(f"## Piccolino con la sua depth contro Daniele — {out['registro']}\n")
    print(f"Frenate di Daniele: **{len(fren)}**, il piccolino le anticipa: **{len(presi)}**. Episodi di frenata in moto: {len(ep)}, "
          f"di cui **{len(piu)} senza una frenata di Daniele** (decisione di avoid sugli oggetti del piccolino).")
    print(f"Policy delle regole sugli oggetti del piccolino: le anticipa **{len(presi_p)}**, episodi in moto {len(ep_p)}, "
          f"di cui **{len(piu_p)} in piu'**.")
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        a = json.load(open(sys.argv[2]))
        print(f"Stereo di avoid sullo stesso tratto (registro del Pi): le anticipa {a['avoid_le_anticipa']}/{a['frenate_daniele']}, "
              f"episodi in moto {a['episodi_avoid_in_moto']} di cui {a['avoid_in_piu']} in piu'; policy {a['policy_le_anticipa']} e {a['policy_in_piu']} in piu'.")
    print(f"Livelli: {liv}")


if __name__ == "__main__":
    main()
