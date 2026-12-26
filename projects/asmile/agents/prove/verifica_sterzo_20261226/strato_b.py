#!/usr/bin/env python3
"""STRATO B verifica sterzo (solo Mac, proposta): voto per correzione dai log di un giro. Uso: strato_b.py [--json]
Verita' = margini dei muri di Asmile stesso (asmile_v1) + Daniele che passa senza correzione (soglie da percentili, non fisse)."""
import json, glob, csv, bisect, math, sys, os, statistics as S
import numpy as np
A = "/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/"
sys.path.insert(0, A + "training/virtuale")
from velocita_ruota import velocita_ruota
L = A + "asmile-loggers.noindex/asmile-001/"
GIRI = {
 "1222": (L+"_asmile_bordo/asmile_20261222_160044.jsonl", L+"_asmile_bordo/sterzo_20261222_160045.jsonl", L+"_sensors/sensors/sensors_20261222_155837.csv"),
 "1224": (L+"_asmile_bordo/asmile_20261224_172623.jsonl", L+"_asmile_bordo/sterzo_20261224_172623.jsonl", None),
 "1226": (L+"_log_20261226_154249/asmile_20261226_154251.jsonl", L+"_log_20261226_154249/sterzo_20261226_154251.jsonl", L+"_log_20261226_154249/sensors_20261226_150337.csv"),
}
HB, PASSO, RAPP, TICK_DEG = 0.55, 1.15, 0.55, 36864/360
def jl(f):
    for l in open(f):
        try: yield json.loads(l)
        except Exception: pass
def sens_per(t_ms):
    for f in sorted(glob.glob(L+"_sensors/sensors/sensors_20261224_*.csv")):
        r = list(csv.DictReader(open(f, errors="replace")))
        try:
            a, b = int(r[0]["t_ms"]), int(r[-1]["t_ms"])
        except Exception: continue
        if a <= t_ms <= b: return f
def carica(k):
    fa, fs, fc = GIRI[k]
    st = list(jl(fs)); cal = next(d for d in st if d.get("cosa") == "sterzo_calib")
    att = [d for d in st if d.get("cosa") == "sterzo_attuazione"]
    sc = {d["t_ms"]: d for d in st if d.get("cosa") == "sterzo_scelta" and d.get("esito") == "VAI"}
    v1 = sorted((d for d in jl(fa) if d.get("cosa") == "asmile_v1"), key=lambda d: d["t_ms"])
    if fc is None:                       # 24/12 17:26: il sensor_hub non ha scritto (buco 17:12-18:13): solo v dalle righe asmile_v1
        ts = [f["t_ms"] for f in v1]; v = [f.get("v", 0.0) for f in v1]; dist = sum(v[i]*(ts[i]-ts[i-1])/1000 for i in range(1, len(ts)))
        return dict(att=att, sc=sc, v1=v1, ts=ts, v=v, gr=None, psi=None, dist=dist, cal=cal, centro=None)
    rows = []
    for x in csv.DictReader(open(fc, errors="replace")):
        try: rows.append((int(float(x["t_ms"])), float(x["enc_wheel_cum"]), float(x["enc_steer_raw"])))
        except Exception: pass
    rows.sort(); ts = [r[0] for r in rows]
    v = [abs(x) if x is not None else 0.0 for x in velocita_ruota(ts, [r[1] for r in rows])]
    sg = 1 if cal["sale_verso"] == "DX" else -1          # + = verso destra
    # centro = dove sta il manubrio quando Daniele va dritto a >2 m/s (il 26/12 la calib dice 8192, la ruota dritta sta a ~10500)
    dritto = [r[2] for r, vi in zip(rows, v) if vi > 2.0]
    centro = S.median(dritto) if len(dritto) > 200 else cal["centro"]
    gr = [sg*(r[2]-centro)/TICK_DEG for r in rows]
    psi = [0.0]
    for i in range(1, len(ts)):
        psi.append(psi[-1] + v[i]*math.tan(math.radians(gr[i]*RAPP))/PASSO*(ts[i]-ts[i-1])/1000)
    return dict(att=att, sc=sc, v1=v1, ts=ts, v=v, gr=gr, psi=[math.degrees(p) for p in psi],
                dist=sum(v[i]*(ts[i]-ts[i-1])/1000 for i in range(1, len(ts))), cal=cal, centro=centro)

def margini(f):
    """(sx, dx, frontale_cx) dai muri a 1-4 m: margine dal bordo bici; None se non visto. + = destra."""
    sx = dx = fr = None
    for o in f.get("oggetti") or []:
        if o.get("classe") != "muri" or not (1.0 <= o["d"] <= 4.0): continue
        a, b = o["xr0"], o["xr1"]
        if a > 0:   dx = a-HB if dx is None else min(dx, a-HB)
        elif b < 0: sx = -b-HB if sx is None else min(sx, -b-HB)
        elif o["d"] <= 3.0: fr = (a+b)/2
    return sx, dx, fr
def med(lst):
    lst = [x for x in lst if x is not None]
    return S.median(lst) if lst else None
def finestra(G, a, b):
    t = [f["t_ms"] for f in G["v1"]]; i, j = bisect.bisect_left(t, a), bisect.bisect_right(t, b)
    m = [margini(f) for f in G["v1"][i:j]]
    return med([x[0] for x in m]), med([x[1] for x in m]), med([x[2] for x in m])
def vmedia(G, a, b):
    if G["psi"] is None and not G["ts"]: return 0.0
    i, j = bisect.bisect_left(G["ts"], a), bisect.bisect_right(G["ts"], b)
    return med(G["v"][i:j]) or 0.0
def riferimento_daniele(G):
    """margini del lato piu' stretto nei frame in moto lontani >3 s da ogni correzione = come passa Daniele senza correzione."""
    iv = [(a["t_ms"]-3000, a["t_ms_fine"]+3000) for a in G["att"]]
    out = []
    for f in G["v1"]:
        if f.get("v", 0) < 1.0 or any(a <= f["t_ms"] <= b for a, b in iv): continue
        sx, dx, fr = margini(f)
        m = [x for x in (sx, dx) if x is not None]
        if m and fr is None: out.append(min(m))
    return out
def vota(G, rif):
    p10, p50 = np.percentile(rif, [10, 50]) if len(rif) > 20 else (0.2, 0.6)
    att = G["att"]; out = []
    for i, a in enumerate(att):
        t0, t1 = a["t_ms"], a["t_ms_fine"]; s = 1 if a["lato"] == "dx" else -1
        psx, pdx, pfr = finestra(G, t0-600, t0)
        qsx, qdx, _ = finestra(G, t1+400, t1+2000)
        mw_pre, mo_pre = (psx, pdx) if s > 0 else (pdx, psx)      # muro da cui ci si allontana / lato verso cui si va
        mw_post, mo_post = (qsx, qdx) if s > 0 else (qdx, qsx)
        if G["psi"] is None: muso = 0.0
        else:
            i0, i1 = bisect.bisect_left(G["ts"], t0), bisect.bisect_left(G["ts"], t1+1500)
            muso = (G["psi"][min(i1, len(G["psi"])-1)] - G["psi"][i0]) if i0 < len(G["psi"]) else 0.0
        mani = a.get("i_mot_max", 0) >= 18 or str(a.get("esito", "")).startswith(("TETTO", "STOP_MANI"))   # come il maestro (giudica.py): Daniele tiene il manubrio contro
        e = dict(t=t0, mani=bool(mani), imax=a.get("i_mot_max"), esito=a.get("esito"), regola=a["regola"], lato=a["lato"], metri=a["metri"], gradi=a["gradi"], fatti=a.get("gradi_fatti"), v=vmedia(G, t0, t1),
                 mw_pre=mw_pre, mo_pre=mo_pre, mw_post=mw_post, mo_post=mo_post, muso=muso*s, frontale=pfr is not None)
        # VERSO: dal lato del muro piu' vicino (o dall'ostacolo frontale)
        if pfr is not None: verso_ok = (pfr < 0) == (s > 0)
        elif mw_pre is not None and mo_pre is not None: verso_ok = mw_pre <= mo_pre
        elif mw_pre is not None: verso_ok = True
        elif mo_pre is not None: verso_ok = False
        else: verso_ok = None
        serviva = pfr is not None or (mw_pre is not None and mw_pre < p50)       # sotto la mediana di come passa Daniele
        d = None if (mw_pre is None or mw_post is None) else mw_post - mw_pre
        bisogno = max(0.0, p50 - mw_pre) if mw_pre is not None else None
        e.update(verso_ok=verso_ok, serviva=serviva, delta=d, bisogno=bisogno, muso_segno_ok=(muso*s > -0.5))
        # vicine opposte entro 3 s
        e["contraddice"] = any(j != i and att[j]["lato"] != a["lato"] and abs(att[j]["t_ms"]-t0) <= 3000 for j in (i-1, i+1) if 0 <= j < len(att))
        if verso_ok is False: v = "VERSO SBAGLIATO"
        elif e["contraddice"]: v = "CONTRADDICE LA VICINA"
        elif not serviva and mw_pre is not None and mw_pre >= p50 and pfr is None: v = "NON SERVIVA"
        elif mo_post is not None and mo_post < p10 and (mo_pre is None or mo_pre >= p10): v = "TROPPA"
        elif d is not None and bisogno is not None and d > 1.5*max(bisogno, 0.1)+0.15: v = "TROPPA"
        elif mw_post is not None and mw_post < p10 and (d is None or d < 0.5*max(bisogno or 0.1, 0.1)): v = "POCA"
        elif verso_ok is None: v = "NON VALUTABILE"
        else: v = "GIUSTA"
        e["voto"] = v; out.append(e)
    return out, (float(p10), float(p50), len(rif))
def imu_coperta(fc):
    """quota di righe col giroscopio (imu_gz_dps) pieno: None se non ci sono sensori."""
    if not fc: return None
    n = p = 0
    for x in csv.DictReader(open(fc, errors="replace")):
        n += 1; p += bool((x.get("imu_gz_dps") or "").strip())
    return p/max(n, 1)
def dubbi(voti, sessione, n=5, sep_ms=10000):
    """i casi peggiori -> max 5 dubbi veri per Daniele (uno ogni 10 s): punteggio = gravita' del voto."""
    peso = {"VERSO SBAGLIATO": 5, "TROPPA": 3, "CONTRADDICE LA VICINA": 2, "POCA": 2, "NON SERVIVA": 1}
    def pt(e):
        return peso.get(e["voto"], 0) + (2 if e["mani"] else 0) + (1 if e["frontale"] and e["voto"] != "GIUSTA" else 0) + min(1.0, abs(e["delta"] or 0))
    sc = sorted((e for e in voti if e["voto"] in peso), key=pt, reverse=True); out = []
    for e in sc:
        if all(abs(e["t"]-o["t"]) > sep_ms for o in out): out.append(e)
        if len(out) == n: break
    return [dict(sessione=sessione, t_ms=e["t"], voto=e["voto"], regola=e["regola"], lato=e["lato"], v_ms=round(e["v"], 2), mani=e["mani"],
                 domanda=f"{e['regola']} {e['lato']} {e['gradi']:.0f} gradi a {e['v']*3.6:.0f} km/h: {e['voto']} - era giusto?") for e in out]
def catene(att, gap=3000, n=3):
    """serie >= n correzioni a lato alternato entro 3 s (ping-pong, come giro_chiuso_sterzo)."""
    c = 0; run = 1
    for i in range(1, len(att)):
        if att[i]["lato"] != att[i-1]["lato"] and att[i]["t_ms"]-att[i-1]["t_ms_fine"] <= gap: run += 1
        else:
            c += run >= n; run = 1
    return c + (run >= n)
def muso_max(G, win_s=6):
    if G["psi"] is None: return None
    ts, p = G["ts"], G["psi"]; m = 0.0; j = 0
    for i in range(len(ts)):
        while ts[i]-ts[j] > win_s*1000: j += 1
        m = max(m, abs(p[i]-p[j]))
    return m
def scheda(k):
    G = carica(k); rif = riferimento_daniele(G); voti, ref = vota(G, rif)
    import collections
    c = collections.Counter(e["voto"] for e in voti)
    km = G["dist"]/1000
    imu = imu_coperta(GIRI[k][2])
    return dict(giro=k, n=len(voti), mani=sum(e["mani"] for e in voti), imu_coperta=imu, dubbi=dubbi(voti, k), voti=dict(c), per_km=len(voti)/max(km, 1e-3), km=km, pingpong=catene(G["att"]), muso_max_6s=muso_max(G),
                rif=dict(p10=ref[0], p50=ref[1], n=ref[2]), dettaglio=voti)
if __name__ == "__main__":
    for k in ([a for a in sys.argv[1:] if not a.startswith('--')] or GIRI):
        s = scheda(k); d = s.pop("dettaglio"); dub = s.pop("dubbi")
        print(json.dumps(s, ensure_ascii=False, default=float))
        if "--dubbi" in sys.argv:
            for x in dub: print("  ", x)

def esito_giro(s):
    """cancelli del giro (soglie tarate sul 24/12 17:26 = migliore misurato, un solo giro buono: da riconfermare con altri). -> (ok, [motivi])"""
    mot = []; v = s["voti"]; val = s["n"] - v.get("NON VALUTABILE", 0)
    if s["pingpong"] >= 3: mot.append(f"ping-pong: {s['pingpong']} serie di >=3 lati alterni entro 3 s")
    if s["imu_coperta"] is not None and s["imu_coperta"] < 0.5 and s["n"] > 0:
        mot.append(f"giroscopio muto ({s['imu_coperta']:.0%} righe) e {s['n']} sterzate: corridoio dritto (D091)")
    vs = sum(1 for e in s["dettaglio"] if e["voto"] == "VERSO SBAGLIATO" and not e["mani"])
    if vs > 0: mot.append(f"{vs} correzioni col verso sbagliato senza che Daniele le tenesse contro")
    if val and v.get("GIUSTA", 0)/val < 0.25: mot.append(f"solo {v.get('GIUSTA',0)}/{val} giuste ({v.get('GIUSTA',0)/val:.0%} < 25%)")
    return (not mot), mot
