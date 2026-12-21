#!/usr/bin/env python3
"""verifica_curve_d065.py — controlla le decisioni "curva_ostacolo_esce_dal_corridoio_vero" del maestro (Daniele 21/12 22:13, 11:34 a
596 s: «qui sembra che il muro ci sono andato dritto»).

Errore trovato: il "percorso vero" (video_confronto.py e la prima versione del maestro) integra ruota + giroscopio per DISTANZA
(fino a 15 m o 30 s): se la bici si FERMA davanti al muro e poi gira, il percorso disegnato "gira" lontano dal muro anche se la
bici ci e' andata dritta. Una curva regge solo se la bici arriva all'altezza dell'ostacolo SENZA fermarsi, in un tempo coerente
con la velocita', e non finisce a meno di 1 m da un oggetto dentro il corridoio.
Per ogni decisione (ultima riga per caso) misura:
  - s_stop: metri percorsi prima di scendere sotto 1 km/h (None = non si ferma nei 6 s); Z = distanza dell'oggetto + muso
  - t_Z: secondi per arrivare a Z; giro_fino_a_Z: gradi di imbardata fino a Z (la curva c'e' PRIMA dell'ostacolo?)
  - err5: scarto a 5 m fra percorso vero (limitato nel tempo, 6 s) e percorso previsto (curvatura dell'istante)
  - d_min_dopo: distanza minima nei 4 s dopo di un oggetto del registro di bordo al centro (|xr| < 0,55 m)
Esito: 'regge' / 'non_regge' (con il perche'). Uso: python3 verifica_curve_d065.py --out verifica_curve.json [--registra]
--registra aggiunge una riga (fiducia 0,6, stato probabile) per ogni curva che non regge; si aggiunge soltanto.
"""
import argparse, collections, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import maestro_ombra_d065 as M                    # noqa: E402
from maestro_tolte_v1212_d065 import leggi_v1     # noqa: E402

CURVA = "curva_ostacolo_esce_dal_corridoio_vero"


def casi(extra=()):
    last = {}
    for l in open(M.REG_MAESTRO):
        if l.strip():
            r = json.loads(l); last[r["caso_id"]] = r
    mis = {x["id"]: x for x in json.load(open(os.path.join(HERE, "d065_misure_20261221.json")))}
    tol = {f"v1212_1003_{float(x['tv']):.1f}": x for x in json.load(open(os.path.join(HERE, "d065_tolte_v1212_1003_misure.json")))}
    out = []
    for k, r in last.items():
        if r.get("motivo") != CURVA and k not in extra:
            continue
        x = mis.get(k) or tol.get(k)
        o = (x or {}).get("trigger") or (x or {}).get("oggetto") or {}
        out.append(dict(caso_id=k, sessione=r["sessione"], t=float(r["t_video_s"][0]), d=o.get("d"), riga=r))
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--registra", action="store_true")
    ap.add_argument("--anche", default="", help="caso_id da misurare comunque (taratura: 6f173facb603 = 596 s, Daniele «dritto al muro»)")
    a = ap.parse_args()
    per = collections.defaultdict(list)
    for c in casi(tuple(x for x in a.anche.split(",") if x)):
        per[c["sessione"]].append(c)
    res = []
    for sess, cs in per.items():
        meta = json.loads(open(os.path.join(M.LOGS, "_ombra_freno", sess + ".jsonl")).readline())
        with open(os.path.join(M.LOGS, sess, "frames_left.csv")) as fh:
            next(fh); t_first = int(fh.readline().split(",")[1])
        tmin = min(c["t"] for c in cs) * 1000 + t_first - 20000; tmax = max(c["t"] for c in cs) * 1000 + t_first + 25000
        cal = M.SC.calib(quando=time.strftime("%Y-%m-%dT%H:%M:%S", time.strptime(sess[8:23], "%Y%m%d_%H%M%S")))
        S = M.prepara_sensori(M.leggi_sensori(meta["file_sensori"], tmin, tmax), cal)
        V1 = leggi_v1(M.registro_sessione(sess)); OM = M.leggi_ombra(sess)
        for c in cs:
            t0 = c["t"] + t_first / 1000; d = c["d"] or 3.0; Z = d + M.MUSO
            i0 = int(np.searchsorted(S["t"], t0)); s = 0.0; psi = 0.0; t_Z = s_stop = giro_Z = None
            v0 = float(S["vs"][i0])
            for j in range(i0, len(S["t"]) - 1):
                dt = S["t"][j + 1] - S["t"][j]
                if dt <= 0 or dt > 0.5:
                    continue
                if S["t"][j] - t0 > 6:
                    break
                v = max(float(S["vs"][j]), 0.0)
                if v < 1.0 / 3.6 and s_stop is None and t_Z is None and S["t"][j] - t0 > 0.2:
                    s_stop = round(s, 2)
                s += v * dt; psi += S["yaw"][j] * dt
                if t_Z is None and s >= Z:
                    t_Z = round(float(S["t"][j] - t0), 2); giro_Z = round(psi, 1)
            # err5: percorso vero LIMITATO a 6 s contro previsto (curvatura dell'istante, decade come corridoio.py)
            z, x, _ = M.percorso_vero(S, t0, tmax=6.0)
            near = [q for q in OM if abs(q["ts"] - t0) <= 0.4]
            k = min(near, key=lambda q: abs(q["ts"] - t0)).get("k") if near else 0.0
            L = 2.5; xp5 = (k or 0.0) * L * (5 - L * (1 - math.exp(-5 / L)))
            err5 = round(float(x[int(np.argmin(np.abs(z - 5.0)))]) - xp5, 2) if z[-1] >= 5.0 else None
            dmin = None
            for r in V1:
                if t0 <= r["t_ms"] / 1000 <= t0 + 4.0:
                    for o in r.get("oggetti") or []:
                        if o.get("d") is not None and o.get("xr0") is not None and o["xr0"] < 0.55 and o["xr1"] > -0.55:
                            dmin = o["d"] if dmin is None else min(dmin, o["d"])
            perche = []
            if s_stop is not None:
                perche.append(f"la bici si ferma dopo {s_stop} m, prima dell'ostacolo a {Z:.1f} m: il 'percorso vero' che gira e' DOPO la fermata")
            if t_Z is None and s_stop is None:
                perche.append(f"in 6 s la bici non arriva all'ostacolo ({Z:.1f} m)")
            if t_Z is not None and v0 > 0.3 and t_Z > 2.0 * Z / v0 + 1.0:
                perche.append(f"arriva all'ostacolo in {t_Z} s, troppo lento per {v0 * 3.6:.1f} km/h: in mezzo c'e' una fermata o quasi")
            if dmin is not None and dmin < 0.8:
                perche.append(f"nei 4 s dopo un oggetto al centro arriva a {dmin:.2f} m: la bici va contro il muro")
            if giro_Z is not None and abs(giro_Z) < 10:
                perche.append(f"fino all'ostacolo la bici gira solo {giro_Z} gradi: non e' una curva prima dell'ostacolo"
                              + (f" (e il percorso dice scarto {err5} m a 5 m)" if abs(err5 or 0) > 1.0 else ""))
            res.append(dict(caso_id=c["caso_id"], sessione=sess, t=c["t"], d=c["d"], v0_kmh=round(v0 * 3.6, 1), s_stop=s_stop, t_Z=t_Z,
                            giro_fino_a_Z=giro_Z, err5=err5, d_min_dopo=dmin, esito="non_regge" if perche else "regge", perche=perche))
    res.sort(key=lambda r: (r["sessione"], r["t"]))
    json.dump(res, open(a.out, "w"), indent=1, ensure_ascii=False, default=float)
    print(collections.Counter(r["esito"] for r in res), len(res))
    for r in res:
        print(r["sessione"][-6:], r["t"], r["esito"], "v", r["v0_kmh"], "stop", r["s_stop"], "tZ", r["t_Z"], "giroZ", r["giro_fino_a_Z"],
              "err5", r["err5"], "dmin", r["d_min_dopo"], "|", "; ".join(r["perche"])[:120])
    if a.registra:
        last = {}
        for l in open(M.REG_MAESTRO):
            if l.strip():
                q = json.loads(l); last[q["caso_id"]] = q
        q = time.strftime("%Y-%m-%dT%H:%M:%S"); n = 0
        with open(M.REG_MAESTRO, "a") as fo:
            for r in res:
                if r["esito"] != "non_regge":
                    continue
                x = dict(last[r["caso_id"]]); x.pop("stato_prova", None); x.pop("stato_perche", None)
                x.update(quando=q, fiducia=0.6, da_rivedere="curva non provata (verifica_curve_d065.py, Daniele 22:13 su 596 s)",
                         prove=x["prove"] + ["verifica del percorso vero (D065, 22:13): " + "; ".join(r["perche"])])
                fo.write(json.dumps(x, ensure_ascii=False) + "\n"); n += 1
        print("righe aggiunte", n)


if __name__ == "__main__":
    main()
