#!/usr/bin/env python3
"""frenate_giro_2112.py — giro 21/12 10:03 (session_20261221_100308, v1.2.11): ogni frenata VERA del servo (brake_out_deg) con
perche' di Asmile (regola+motivo dal registro di bordo), oggetto e distanza, velocita' prima/dopo, se la bici si e' fermata,
stop di OpenStreetMap vicino. Daniele 21/12: «perche' ha frenato dove non doveva, perche' troppo presto agli stop».
Uso: python3 training/virtuale/frenate_giro_2112.py  -> stampa + asmile-loggers/asmile-001/_maestro_2112/frenate.json"""
import csv, json, math, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from velocita_ruota import velocita_ruota  # noqa: E402
ASM = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
B = os.path.join(ASM, "asmile-loggers", "asmile-001")
# giro 21/12 10:03 di default; un altro giro: frenate_giro_2112.py <asmile_*.jsonl> <sensors_*.csv> <cartella uscita>
SESS, T0 = "session_20261221_100308", 3877666
SENS = os.path.join(B, "_sensors", "sensors", "sensors_20261221_095842.csv")
BORDO = os.path.join(B, "_asmile_bordo", "asmile_20261221_100308.jsonl")
OUT = os.path.join(B, "_maestro_2112")
T1 = 5234626
if len(sys.argv) > 3:
    BORDO, SENS, OUT = sys.argv[1:4]
    _r = [json.loads(l) for l in open(BORDO)]
    T0 = next(d["t_ms"] for d in _r if d.get("cosa") == "sessione" or "t_ms" in d) if not any(d.get("cosa") == "sessione" for d in _r) \
        else next(d["t_ms_reg"] for d in _r if d.get("cosa") == "sessione")
    T1 = max(d.get("t_ms", 0) for d in _r)
OSM = os.path.join(ASM, "training", "perception_pipeline", "stop", "osm_stop_tirano.json")

def f(x):
    try: return float(x)
    except (TypeError, ValueError): return None

righe = []
for x in csv.DictReader(open(SENS, errors="replace")):
    t = f(x["t_ms"])
    if t is None or not (T0 - 2000 <= t <= T1): continue
    righe.append(dict(t=int(t), w=x["wall"][11:19], deg=f(x["brake_out_deg"]), cum=f(x["enc_wheel_cum"]),
                      lat=f(x["gps_lat"]), lon=f(x["gps_lon"])))
# velocita' SOLO dall'encoder ruota (velocita_ruota.py, Daniele 21/12)
for r, v in zip(righe, velocita_ruota([r["t"] for r in righe], [r["cum"] for r in righe])):
    r["v"] = v
cmd, ev = [], []
for l in open(BORDO):
    d = json.loads(l)
    if d["cosa"] == "asmile_comando_freno" and d.get("regola") not in ("-", None): cmd.append(d)
    elif d["cosa"] in ("frenata", "emergenza", "stretto"): ev.append(d)
stop_osm = []
if os.path.exists(OSM):
    j = json.load(open(OSM)); stop_osm = [(p["lat"], p["lon"]) for p in (j.get("stop") or j.get("punti") or j if isinstance(j, list) else [])
                                         if isinstance(p, dict) and "lat" in p]

def dist_m(a, b, c, d):
    return math.hypot((a - c) * 111320, (b - d) * 111320 * math.cos(math.radians(a)))

# episodi: servo oltre 8 gradi, uniti se a meno di 1,5 s
ep, cur = [], None
for r in righe:
    if (r["deg"] or 0) > 8:
        if cur and r["t"] - cur["t1"] < 1500: cur["t1"] = r["t"]; cur["max"] = max(cur["max"], r["deg"])
        else:
            cur = dict(t0=r["t"], t1=r["t"], max=r["deg"], w=r["w"]); ep.append(cur)
out = []
for e in ep:
    pre = [r for r in righe if e["t0"] - 1500 <= r["t"] <= e["t0"]]
    dur = [r for r in righe if e["t0"] <= r["t"] <= e["t1"] + 3000]
    v0 = max([r["v"] for r in pre if r["v"] is not None] or [0]) * 3.6
    vmin = min([r["v"] for r in dur if r["v"] is not None] or [0]) * 3.6
    regole = collections.Counter((c["regola"], c["motivo"][:110]) for c in cmd if e["t0"] - 1200 <= c["t_ms"] <= e["t0"] + 300)
    evv = [x for x in ev if e["t0"] - 1200 <= x["t_ms"] <= e["t0"] + 300]
    ogg = None
    if evv:
        x = evv[-1]; ogg = f"{x['cosa']}: {x['motivo'][:90]} (d {x.get('d')} m)"
    lat = next((r["lat"] for r in pre if r["lat"]), None); lon = next((r["lon"] for r in pre if r["lon"]), None)
    dstop = min((dist_m(lat, lon, a, b) for a, b in stop_osm), default=None) if lat else None
    out.append(dict(ora=e["w"], t_video_s=round((e["t0"] - T0) / 1000, 1), durata_s=round((e["t1"] - e["t0"]) / 1000, 1),
                    freno_max=e["max"], v_prima=round(v0, 1), v_min=round(vmin, 1), fermata=vmin < 1.0,
                    regole=[f"{k[0]}: {k[1]}" for k, _ in regole.most_common(2)], evento=ogg,
                    stop_osm_m=round(dstop) if dstop is not None else None))
os.makedirs(OUT, exist_ok=True)
json.dump(out, open(os.path.join(OUT, "frenate.json"), "w"), ensure_ascii=False, indent=1)
print(f"{len(out)} frenate vere (servo > 8 gradi); stop OSM caricati: {len(stop_osm)}")
for o in out:
    print(f"{o['ora']} t={o['t_video_s']:6.1f}s {o['durata_s']:4.1f}s freno {o['freno_max']:4.1f}° {o['v_prima']:4.1f}->{o['v_min']:4.1f} km/h"
          f"{' FERMA' if o['fermata'] else ''}{'' if o['stop_osm_m'] is None else ' stopOSM %d m' % o['stop_osm_m']}")
    for g in o["regole"]: print(f"      {g}")
    if o["evento"]: print(f"      {o['evento']}")
