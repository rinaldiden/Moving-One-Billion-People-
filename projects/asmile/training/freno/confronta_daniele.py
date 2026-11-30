#!/usr/bin/env python3
"""confronta_daniele.py — maestro (30/11): l'ombra di avoid_collision contro le frenate di Daniele su una sessione.
Rigioca la DECISIONE di bordo (avoid_collision/decisione.py) sugli estratti dello stadio A, trova le frenate del modello
(episodi frenata/emergenza) e le frenate di Daniele (dai sensori: decel > 0.3 m/s2 per >= 0.6 s), e dice per ognuna:
presa / mancata (con anticipo) e quali frenate del modello non hanno una frenata di Daniele vicina (candidate inutili).
Uso: confronta_daniele.py <sessione> <file_sensori.csv> [--salta 3,12] [--fotogrammi cartella]"""
import argparse, csv, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from avoid_collision.decisione import Decisore, profili   # noqa: E402
from avoid_collision.percezione import carica_config      # noqa: E402
K = 2.1219e-5


def frenate_daniele(f):
    T, C = [], []
    for r in csv.DictReader(open(f)):
        try:
            T.append(int(r["t_ms"]) / 1000); C.append(float(r["enc_wheel_cum"]))
        except (ValueError, TypeError):
            pass
    T, C = np.array(T), np.array(C); dt = np.median(np.diff(T)); n = max(1, int(0.15 / dt)); m = max(1, int(0.25 / dt))
    v = np.zeros_like(T); v[n:-n] = np.abs(C[2 * n:] - C[:-2 * n]) * K / (T[2 * n:] - T[:-2 * n])
    a = np.zeros_like(T); a[m:-m] = (v[2 * m:] - v[:-2 * m]) / (T[2 * m:] - T[:-2 * m]); dec = -a
    ev, i = [], 0
    while i < len(T):
        if dec[i] > 0.3 and v[i] > 1.0:
            j = i
            while j < len(T) and dec[j] > 0.15:
                j += 1
            if T[j - 1] - T[i] >= 0.6:
                ev.append(dict(n=len(ev) + 1, t0=float(T[i]), v0=round(float(v[i]) * 3.6, 1), v1=round(float(v[min(j, len(v) - 1)]) * 3.6, 1),
                               dec_picco=round(float(dec[i:j].max()), 2)))
            i = j + 1
        else:
            i += 1
    return ev


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("sensori"); ap.add_argument("--salta", default="")
    ap.add_argument("--senza-seg", action="store_true"); a = ap.parse_args()
    salta = {int(x) for x in a.salta.split(",") if x}
    R = [json.loads(l) for l in open(os.path.join(ASM, "asmile-loggers", "asmile-001", "_ombra_freno", a.sessione + ".jsonl"))][1:]
    D = Decisore(carica_config(), profili(), 0.55)
    dec = []
    for r in R:
        bl = [b for b in r["blob"] if not (a.senza_seg and b.get("fonte") not in (None, "stereo"))]
        dec.append((r["ts"], r["f"], r["v"], D.passo(r["ts"], r["v"], bl, r["cieco"] or r["stale"])))
    eps, cur = [], None
    for (t, f, v, x) in dec:
        if x["livello"] in ("frenata", "emergenza"):
            if cur and t - cur["t1"] <= 0.6:
                cur["t1"] = t; cur["liv"].add(x["livello"])
            else:
                if cur: eps.append(cur)
                cur = dict(t0=t, t1=t, f0=f, liv={x["livello"]}, v0=round(v * 3.6, 1), d=x["d"], classe=x.get("classe"), fonte=x.get("fonte"), v_rel=x.get("v_rel"))
    if cur: eps.append(cur)
    km = sum(dec[i][2] * (dec[i][0] - dec[i - 1][0]) for i in range(1, len(dec)) if dec[i][0] - dec[i - 1][0] < 1) / 1000
    ev = [e for e in frenate_daniele(a.sensori) if e["n"] not in salta and R[0]["ts"] <= e["t0"] <= R[-1]["ts"]]
    usati = set(); res = []
    for e in ev:
        m = [x for x in eps if -4.0 <= x["t0"] - e["t0"] <= 1.0]
        x = min(m, key=lambda x: abs(x["t0"] - e["t0"])) if m else None
        if x: usati.add(id(x))
        res.append(dict(n=e["n"], v0=e["v0"], stop=e["v1"] < 0.5, anticipo=round(e["t0"] - x["t0"], 2) if x else None,
                        livelli="+".join(sorted(x["liv"])) if x else None, classe=x["classe"] if x else None))
    inutili = [dict(t0=round(x["t0"], 2), f0=x["f0"], v0=x["v0"], d=x["d"], liv="+".join(sorted(x["liv"])), classe=x["classe"], fonte=x["fonte"])
               for x in eps if id(x) not in usati]
    stop = [r for r in res if r["stop"]]
    out = dict(sessione=a.sessione, km=round(km, 2), frenate_modello=len(eps), stop_daniele=len(stop),
               stop_presi=sum(1 for r in stop if r["anticipo"] is not None),
               anticipo_mediano=float(np.median([r["anticipo"] for r in stop if r["anticipo"] is not None])) if stop else None,
               inutili=len(inutili), inutili_per_km=round(len(inutili) / km, 1) if km else None, dettaglio=res, lista_inutili=inutili)
    print(json.dumps({k: v for k, v in out.items() if k not in ("dettaglio", "lista_inutili")}, indent=1))
    for r in res:
        print(" n%-2s %5s km/h %s anticipo %s %s %s" % (r["n"], r["v0"], "STOP" if r["stop"] else "rall", r["anticipo"], r["livelli"], r["classe"]))
    print("inutili:", inutili)
    od = os.path.join(ASM, "agents", "prove", "freno_ostacoli_20261130"); os.makedirs(od, exist_ok=True)
    json.dump(out, open(os.path.join(od, f"confronto_{a.sessione}{'_senza_seg' if a.senza_seg else ''}.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
