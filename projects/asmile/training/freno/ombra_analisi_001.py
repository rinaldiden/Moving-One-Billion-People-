#!/usr/bin/env python3
"""ombra_analisi_001.py — maestro (30/11), stadio B del set in OMBRA del freno contro ostacoli, asmile #001.
Legge gli estratti dello stadio A (asmile-loggers/asmile-001/_ombra_freno/*.jsonl) e decide, campione per campione, cosa
avrebbe fatto il freno con le SOGLIE NUOVE (config/soglie_attuazione_001.json, profili_frenata: FRENATA dolce ed
EMERGENZA), per QUALSIASI ostacolo nel corridoio curvo (sagoma 1.10 m). Poi confronta con quello che ha fatto Daniele
(training/set_manovre/manovre_001.csv: frenate e sterzate) e scrive:
  agents/prove/freno_ostacoli_20261130/ombra_<data>.json   numeri: frenate in ombra per km, frenate di Daniele prese/mancate e anticipo, cieco
  training/freno/conflitti_001.csv        candidati CONFLITTO VERO (punto 1): da far giudicare a Daniele (casi dubbi)
  training/freno/sterzate_evitamento_001.csv  sterzate di Daniele attorno a un ostacolo che era sul dritto (punto 7, set sterzo)
Regole = pi/autonomous/avoid_collision/decisione.py (la STESSA decisione di bordo, fissata PRIMA di guardare i numeri):
  - ostacolo nel corridoio = blob che si sovrappone alla sagoma, confermato in 3 dei 4 campioni con d coerente;
  - EMERGENZA se d < spazio_emergenza(v); FRENATA se d < spazio_frenata(v); v >= 0.5 m/s; stretto -> passo d'uomo;
  - episodio = campioni con decisione consecutivi (buchi <= 0.6 s); preso = Daniele inizia a frenare fra -3 s e +2 s.
Uso: ombra_analisi_001.py [jsonl ...]   (default: tutti)
"""
import sys, os, json, csv, glob, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from avoid_collision.decisione import Decisore, profili as profili_pi, spazio as spazio_pi   # noqa: E402  (STESSA decisione del Pi)
from avoid_collision.percezione import carica_config   # noqa: E402
OMBRA = os.path.join(ASM, "asmile-loggers", "asmile-001", "_ombra_freno")
PROVE = os.path.join(ASM, "agents", "prove", "freno_ostacoli_20261130")
HW = 0.65    # 04/12: mezzo corridoio 1,30 m (REGOLA Daniele; la bici e' 1,10)


def profili():
    return profili_pi()


def spazio(v, p):
    return spazio_pi(v, p)


def manovre():
    R = list(csv.DictReader(open(os.path.join(ASM, "training", "set_manovre", "manovre_001.csv"))))
    out = {}
    for r in R:
        out.setdefault(os.path.basename(r["file_sensori"]), []).append(r)
    return out


def analizza(path, P, MAN, avvicinamento=None):
    L = [json.loads(l) for l in open(path)]
    meta, rows = L[0], L[1:]
    ev = MAN.get(meta.get("file_sensori") or "", [])
    fren = sorted(float(r["t_ms"]) / 1000 for r in ev if r["tipo"] == "frenata")
    ster = [r for r in ev if r["tipo"] == "sterzata"]
    t0s, t1s = (rows[0]["ts"], rows[-1]["ts"]) if rows else (0, 0)
    fren = [t for t in fren if t0s <= t <= t1s]
    ster = [r for r in ster if t0s <= float(r["t_ms"]) / 1000 <= t1s]
    dec, km, prev_t = [], 0.0, None
    moto = [r for r in rows if r["v"] >= 0.5]                    # cieco contato solo con la bici in moto
    n_cieco = sum(1 for r in moto if r["cieco"] or r["stale"])
    DEC = Decisore(carica_config("asmile-001"), profili_pi(), HW, avvicinamento=avvicinamento)
    for r in rows:
        dt = 0.2 if prev_t is None else min(r["ts"] - prev_t, 1.0)
        prev_t = r["ts"]; v = r["v"]; km += v * dt / 1000
        x = DEC.passo(r["ts"], v, r["blob"], r["cieco"] or r["stale"])
        dec.append(dict(ts=r["ts"], f=r["f"], v=v, d=x["d"], livello=x["livello"], k=r["k"],
                        dritto=min((b["d"] for b in r["blob"] if b["d"] > 0 and b["xs0"] <= HW and b["xs1"] >= -HW), default=None)))
    # episodi
    eps, cur = [], None
    for x in dec:
        if x["livello"]:
            if cur and x["ts"] - cur["t1"] <= 0.6:
                cur["t1"] = x["ts"]; cur["liv"].add(x["livello"]); cur["dmin"] = min(cur["dmin"], x["d"] if x["d"] is not None else 99)
            else:
                if cur: eps.append(cur)
                cur = dict(t0=x["ts"], t1=x["ts"], f0=x["f"], v0=x["v"], liv={x["livello"]}, dmin=x["d"] if x["d"] is not None else 99)
    if cur: eps.append(cur)
    for e in eps:
        dd = [t - e["t0"] for t in fren if -3.0 <= t - e["t0"] <= 2.0]
        e["daniele"] = round(min(dd, key=abs), 2) if dd else None
    prese = []
    for t in fren:
        m = [e for e in eps if -2.0 <= t - e["t0"] <= 3.0]
        prese.append(round(t - m[0]["t0"], 2) if m else None)
    # sterzate di evitamento: durante la sterzata c'era un ostacolo sul DRITTO entro lo spazio di frenata, ma non sul curvo
    evit = []
    for s in ster:
        ts = float(s["t_ms"]) / 1000
        w = [x for x in dec if ts - 1.5 <= x["ts"] <= ts + float(s.get("durata_s") or 1.0)]
        sul_dritto = [x for x in w if x["dritto"] is not None and x["dritto"] < spazio(max(x["v"], 0.5), P["frenata"])]
        if sul_dritto:
            fz = [float(r["dec_picco"]) for r in ev if r["tipo"] == "frenata" and r["dec_picco"] and abs(float(r["t_ms"]) / 1000 - ts) < 3]
            evit.append(dict(sessione=meta["sessione"], t_ms=s["t_ms"], ora=s["ora"], frame=sul_dritto[0]["f"],
                             v_kmh=round(sul_dritto[0]["v"] * 3.6, 1), d_dritto_m=round(min(x["dritto"] for x in sul_dritto), 2),
                             curvo_libero=all(x["d"] is None for x in w), sterzo_ampiezza_deg=s.get("sterzo_ampiezza_deg"),
                             frenata_insieme=("forte" if fz and max(fz) >= 1.0 else "piccola" if fz else "nessuna"),
                             dec_picco=max(fz) if fz else None))
    return dict(sessione=meta["sessione"], file_sensori=meta.get("file_sensori"), campioni=len(rows),
                cieco_frac=round(n_cieco / max(len(moto), 1), 3), campioni_moto=len(moto), km=round(km, 3),
                episodi=[dict(t0=round(e["t0"], 2), dur=round(e["t1"] - e["t0"], 2), f0=e["f0"], v0_kmh=round(e["v0"] * 3.6, 1),
                              livelli=sorted(e["liv"]), dmin=round(e["dmin"], 2), daniele_dt=e["daniele"]) for e in eps],
                frenate_daniele=len(fren), prese=prese, evitamenti=evit)


def riassunto(tutti, P):
    km = sum(s["km"] for s in tutti)
    eps = [e for s in tutti for e in s["episodi"]]
    senza = [e for e in eps if e["daniele_dt"] is None]
    prese = [p for s in tutti for p in s["prese"]]
    pp = [p for p in prese if p is not None]
    return dict(sessioni=len(tutti), km=round(km, 2), episodi_ombra=len(eps),
                emergenza=sum(1 for e in eps if "emergenza" in e["livelli"]), frenata=sum(1 for e in eps if "frenata" in e["livelli"]),
                stretto=sum(1 for e in eps if e["livelli"] == ["stretto"]), secondi_in_frenata=round(sum(e["dur"] for e in eps), 1),
                ombra_senza_frenata_daniele=len(senza), per_km_senza_daniele=round(len(senza) / km, 2) if km else None,
                frenate_daniele=len(prese), prese=len(pp), anticipo_mediano_s=float(np.median(pp)) if pp else None,
                cieco_frac_medio=round(float(np.mean([s["cieco_frac"] for s in tutti])), 3) if tutti else None,
                evitamenti=sum(len(s["evitamenti"]) for s in tutti))


def main():
    P = profili(); MAN = manovre()
    files = sys.argv[1:] or sorted(glob.glob(os.path.join(OMBRA, "*.jsonl")))
    tutti = [analizza(f, P, MAN, avvicinamento=False) for f in files]
    var = [analizza(f, P, MAN, avvicinamento=True) for f in files]
    km = sum(s["km"] for s in tutti)
    eps = [e for s in tutti for e in s["episodi"]]
    n_em = sum(1 for e in eps if "emergenza" in e["livelli"]); n_fr = sum(1 for e in eps if "frenata" in e["livelli"])
    senza = [e for e in eps if e["daniele_dt"] is None]
    prese = [p for s in tutti for p in s["prese"]]
    riass = dict(sessioni=len(tutti), km=round(km, 2), episodi_ombra=len(eps), emergenza=n_em, frenata=n_fr,
                 stretto=sum(1 for e in eps if e["livelli"] == ["stretto"]),
                 ombra_senza_frenata_daniele=len(senza), per_km_senza_daniele=round(len(senza) / km, 2) if km else None,
                 frenate_daniele=len(prese), prese=sum(p is not None for p in prese),
                 anticipo_mediano_s=float(np.median([p for p in prese if p is not None])) if any(p is not None for p in prese) else None,
                 cieco_frac_medio=round(float(np.mean([s["cieco_frac"] for s in tutti])), 3) if tutti else None,
                 evitamenti=sum(len(s["evitamenti"]) for s in tutti), profili=P)
    os.makedirs(PROVE, exist_ok=True)
    riass["variante_avvicinamento"] = riassunto(var, P)
    riass["base"] = riassunto(tutti, P)
    json.dump(dict(riassunto=riass, sessioni=tutti, sessioni_avvicinamento=var), open(os.path.join(PROVE, "ombra_analisi.json"), "w"), indent=1)
    with open(os.path.join(HERE, "conflitti_001.csv"), "w", newline="") as fo:
        w = csv.writer(fo); w.writerow(["sessione", "t0", "frame", "v0_kmh", "livelli", "dmin_m", "daniele_dt_s", "origine", "verdetto_daniele"])
        for s in tutti:
            for e in s["episodi"]:
                w.writerow([s["sessione"], e["t0"], e["f0"], e["v0_kmh"], "+".join(e["livelli"]), e["dmin"], e["daniele_dt"], "ombra", ""])
    with open(os.path.join(HERE, "sterzate_evitamento_001.csv"), "w", newline="") as fo:
        cols = ["sessione", "t_ms", "ora", "frame", "v_kmh", "d_dritto_m", "curvo_libero", "sterzo_ampiezza_deg", "frenata_insieme", "dec_picco"]
        w = csv.DictWriter(fo, cols); w.writeheader()
        for s in tutti:
            for x in s["evitamenti"]:
                w.writerow(x)
    print(json.dumps(riass, indent=1))


if __name__ == "__main__":
    main()
