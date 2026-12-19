#!/usr/bin/env python3
"""frenate_giri_1612c.py — (16/12 sera, solo Mac) ogni frenata/rallentamento di Asmile nei giri v1.2.8b 16:37 e 16:42, per regola e causa.

Daniele: «meglio con lo sterzo ma quasi eccessivo col freno in curva e in altre occasioni». Per ogni episodio (decisioni di bordo
rallenta/frena_dolce/stop_linea/emergenza consecutive, buco <= 0,4 s) in moto: regola/motivo iniziale, quante decisioni erano 'tenuta',
curvatura k e gz, durata della richiesta, servo del limiter (max, secondi sopra 30 gradi), velocita' prima/1 s/2 s dopo, decel misurata,
se Daniele frenava (interventi_freno_daniele di analisi.json) e la sua decel. Scrive _maestro_giro_1612c_<giro>/frenate.json + stampa.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/frenate_giri_1612c.py 1637|1642
"""
import csv, datetime, json, os, sys
import numpy as np

ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
G = sys.argv[1]
REG = {"1637": "163757", "1642": "164246"}[G]
LIM = {"1637": "163752", "1642": "164245"}[G]
RG = os.path.join(ASM, "asmile-loggers", "asmile-001", f"giro_20261216_{G}_registri")
B = os.path.join(ASM, "asmile-loggers", f"_maestro_giro_1612c_{G}")
OFF = 1797434015.863
FRENI = ("rallenta", "frena_dolce", "stop_linea", "emergenza")


def ora(t):
    d = datetime.datetime.fromtimestamp(OFF + t)
    return d.strftime("%H:%M:%S.") + str(int(d.microsecond / 1e5))


def main():
    A = json.load(open(os.path.join(B, "analisi.json")))
    S = np.load(os.path.join(B, "sensori.npz"))
    t, v = S["t"], S["v"]
    gz = S["gz"] if "gz" in S.files else None
    dec = []
    for l in open(os.path.join(RG, f"asmile_20261216_{REG}.jsonl")):
        d = json.loads(l)
        if d.get("cosa") == "asmile_v1":
            dec.append(d)
    lim = []
    for r in csv.DictReader(open(os.path.join(RG, f"attivo_20261216_{LIM}.csv"))):
        try:
            lim.append((int(r["t_ms_reg"]) / 1000.0, float(r["angolo"] or 0), r["vince"]))
        except (ValueError, KeyError):
            pass
    lim = np.array([(a, b) for a, b, _ in lim])
    dan = A.get("interventi_freno_daniele", [])
    eps = []; cur = None
    for d in dec:
        tt = d["t_ms"] / 1000.0
        if d["azione"] in FRENI and (d.get("v") or 0) >= 0.5:
            if cur and tt - cur["t1"] <= 0.4:
                cur["t1"] = tt; cur["n"] += 1; cur["tenute"] += "tenuta" in (d.get("motivo") or "")
                cur["azioni"].add(d["azione"]); cur["regole"][d["regola"]] = cur["regole"].get(d["regola"], 0) + 1
                cur["dmax"] = max(cur["dmax"], d.get("decel") or 0)
                cur["motivi"].append(d["motivo"][:160])
            else:
                cur = dict(t0=tt, t1=tt, n=1, tenute=int("tenuta" in (d.get("motivo") or "")), azioni={d["azione"]}, regole={d["regola"]: 1},
                           motivo=d["motivo"][:220], dmax=d.get("decel") or 0, v=d.get("v"), seq=d["seq"], motivi=[d["motivo"][:160]])
                eps.append(cur)
    out = []
    for e in eps:
        a, b = e["t0"], e["t1"] + 0.15
        w = (lim[:, 0] >= a) & (lim[:, 0] <= b + 1.0)
        ang = lim[w, 1] if w.any() else np.array([0.0])
        dtl = np.median(np.diff(lim[w, 0])) if w.sum() > 2 else 0.02
        v0 = float(np.interp(a, t, v)); v1 = float(np.interp(a + 1, t, v)); v2 = float(np.interp(a + 2, t, v))
        wv = (t >= a) & (t <= b + 1.0)
        vmin = float(v[wv].min()) if wv.any() else v0
        gzm = float(np.median(gz[(t >= a - 0.5) & (t <= b)])) if gz is not None else None
        dd = [x for x in dan if a - 1.0 <= x.get("t0", x.get("t", 0)) <= b + 1.0]
        out.append(dict(ora=ora(a), t0=round(a, 2), dur=round(b - a, 2), n=e["n"], tenute=e["tenute"], azioni=sorted(e["azioni"]), regole=e["regole"],
                        motivo=e["motivo"], decel_chiesta=e["dmax"], v0_kmh=round(v0 * 3.6, 1), v1_kmh=round(v1 * 3.6, 1), v2_kmh=round(v2 * 3.6, 1),
                        vmin_kmh=round(vmin * 3.6, 1), ang_max=round(float(ang.max()), 1), s_sopra30=round(float((ang >= 30).sum() * dtl), 2),
                        gz=None if gzm is None else round(gzm - 1.9, 1), daniele=bool(dd), seq=e["seq"], motivi=e["motivi"][:6]))
    json.dump(out, open(os.path.join(B, "frenate.json"), "w"), indent=1, ensure_ascii=False)
    for o in out:
        print(f"{o['ora']} {o['dur']:4.1f}s n{o['n']:2d} ten{o['tenute']:2d} {','.join(o['azioni'])[:22]:22s} {str(o['regole'])[:30]:30s} "
              f"v {o['v0_kmh']:4.1f}->{o['v1_kmh']:4.1f}->{o['v2_kmh']:4.1f} min {o['vmin_kmh']:4.1f} ang {o['ang_max']:4.1f} >30 {o['s_sopra30']:4.2f}s "
              f"gz {o['gz']} D {'SI' if o['daniele'] else '-'} | {o['motivo'][:110]}")


if __name__ == "__main__":
    main()
