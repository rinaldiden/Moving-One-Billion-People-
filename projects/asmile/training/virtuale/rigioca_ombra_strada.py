#!/usr/bin/env python3
"""rigioca_ombra_strada.py — v1.2.11 (D053): rigioca l'ombra dello sterzo dalla STRADA VISTA (pi/autonomous/asmile/ombra_strada.py
del lavoro OMBRA_STRADA) sulle classi di bordo di un giro (cache di ombra_strada_cache.py) e la misura contro il manubrio di Daniele
(AMT22 del sensors_*.csv, epoca da config/epoche_sterzo_001.json, + = DESTRA). Accanto, la stessa misura per l'ombra larga della
versione che girava (righe sterzo_ombra_larga del sterzo_*.jsonl), sugli stessi istanti di marcia.

Misure (marcia = ruota >= 1,5 m/s): coperture; curve oltre 8 gradi (manubrio di Daniele): stesso verso %, scarto mediano e p90;
ANTICIPO: scarto mediano confrontando l'ombra all'istante t col manubrio a t + s, s da -1,5 a +1 s: lo s migliore > 0 = l'ombra
dice prima quello che Daniele fara' dopo (anticipa), < 0 = insegue.
Istante dell'ombra = fotogramma + latenza della segmentazione di bordo (mediana di ms.seg nel registro asmile del giro, ~0,23 s):
quello in cui a bordo l'angolo esisterebbe davvero.

Uso: python rigioca_ombra_strada.py --albero <base> --modulo <cartella con asmile/ombra_strada.py> --cache X.npz --sensori S.csv
       --data 2026-12-19T18:05 --sterzo sterzo_*.jsonl --asmile asmile_*.jsonl --json out.json [--param k=v ...]
"""
import argparse
import csv
import json
import os
import sys
from datetime import datetime

import numpy as np

M_PER_COUNT = 0.3374 / 16384.0
SHIFT = [round(-1.5 + 0.25 * i, 2) for i in range(11)]
V_MARCIA = 1.5
CURVA = 8.0


def epoca(data, cfg):
    d = datetime.fromisoformat(data)
    for e in json.load(open(cfg))["epoche"]:
        dal = datetime.fromisoformat(e["dal"]) if e.get("dal") else datetime.min
        al = datetime.fromisoformat(e["al"]) if e.get("al") else datetime.max
        if dal <= d < al:
            return e
    raise SystemExit("nessuna epoca per " + data)


def sensori(path, ep):
    T, R, C = [], [], []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                T.append(int(r["t_ms"])); R.append(int(float(r["enc_steer_raw"]))); C.append(float(r["enc_wheel_cum"]))
            except (ValueError, TypeError, KeyError):
                continue
    T = np.array(T, float) / 1000.0; R = np.array(R, float); C = np.array(C, float)
    o = np.argsort(T, kind="stable"); T, R, C = T[o], R[o], C[o]
    sgn = 1.0 if str(ep["sale_verso"]).upper().startswith("DX") else -1.0
    man = sgn * (R - ep["centro"]) * (360.0 / 16384.0) / float(ep.get("rapporto_encoder_manubrio") or 1.0)
    # velocita' su 0,2 s
    j = np.searchsorted(T, T - 0.2)
    dtt = np.maximum(T - T[j], 1e-3)
    v = np.where(T - T[j] > 0.05, np.abs(C - C[j]) * M_PER_COUNT / dtt, 0.0)
    return T, man, v


def misura(t, g, T, man, V):
    """t, g: istanti e gradi dell'ombra (+ dx). -> dict per spostamento."""
    t = np.asarray(t, float); g = np.asarray(g, float)
    vt = np.interp(t, T, V)
    mar = vt >= V_MARCIA
    t, g = t[mar], g[mar]
    out = dict(righe_marcia=int(mar.sum()))
    per = {}
    for s in SHIFT:
        m = np.interp(t + s, T, man)
        ok = (t + s >= T[0]) & (t + s <= T[-1])
        e = np.abs(g - m)[ok]
        cv = (np.abs(m) > CURVA) & ok
        stesso = np.sign(g[cv]) == np.sign(m[cv])
        per[str(s)] = dict(scarto_mediano=round(float(np.median(e)), 2) if e.size else None,
                           scarto_p90=round(float(np.percentile(e, 90)), 2) if e.size else None,
                           curve_n=int(cv.sum()), curve_stesso_verso_pct=round(100.0 * float(stesso.mean()), 1) if cv.any() else None,
                           curve_scarto_mediano=round(float(np.median(np.abs(g - m)[cv])), 2) if cv.any() else None,
                           curve_scarto_p90=round(float(np.percentile(np.abs(g - m)[cv], 90)), 2) if cv.any() else None,
                           corr=round(float(np.corrcoef(g[ok], m[ok])[0, 1]), 3) if ok.sum() > 5 and np.std(g[ok]) > 0 else None)
    out["per_spostamento"] = per
    best = min((s for s in per if per[s]["scarto_mediano"] is not None), key=lambda s: per[s]["scarto_mediano"], default=None)
    bestc = min((s for s in per if per[s]["curve_scarto_mediano"] is not None), key=lambda s: per[s]["curve_scarto_mediano"], default=None)
    bestr = max((s for s in per if per[s]["corr"] is not None), key=lambda s: per[s]["corr"], default=None)
    out["anticipo_s_scarto_tutto"] = None if best is None else float(best)
    out["anticipo_s_scarto_curve"] = None if bestc is None else float(bestc)
    out["anticipo_s_correlazione"] = None if bestr is None else float(bestr)
    out["a_0"] = per["0.0"]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--albero", required=True); ap.add_argument("--modulo", required=True); ap.add_argument("--cache", required=True)
    ap.add_argument("--sensori", required=True); ap.add_argument("--data", required=True); ap.add_argument("--sterzo")
    ap.add_argument("--asmile"); ap.add_argument("--json"); ap.add_argument("--param", action="append", default=[])
    ap.add_argument("--lat", type=float, default=None, help="latenza seg (s), default dal registro")
    ap.add_argument("--serie", default=None, help="salva t,gradi,manubrio in un npz (per il grafico)")
    a = ap.parse_args()
    sys.path[:0] = [a.modulo, os.path.join(a.albero, "pi", "autonomous"), os.path.join(a.albero, "logger", "depth")]
    import importlib.util
    _sp = importlib.util.spec_from_file_location("ombra_strada", os.path.join(a.modulo, "asmile", "ombra_strada.py"))
    OS = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(OS)
    for kv in a.param:
        k, v = kv.split("="); setattr(OS, k, float(v))
    from stereo_common import Calib
    M = json.load(open(os.path.join(a.albero, "config", "asmile_001.json")))
    R = Calib.load(os.path.join(a.albero, M["calib"])).rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    from montaggio import montaggio
    h, pitch, _ = montaggio("asmile-001", os.path.join(a.albero, M["montaggio"]))
    ep = epoca(a.data, os.path.join(a.albero, "config", "epoche_sterzo_001.json"))
    T, man, V = sensori(a.sensori, ep)
    lat = a.lat
    if lat is None:
        ms = []
        if a.asmile:
            for l in open(a.asmile):
                if '"ms":{' in l and '"seg":' in l:
                    try:
                        s = json.loads(l)["ms"].get("seg")
                        if s:
                            ms.append(s)
                    except Exception:
                        pass
        lat = (float(np.median(ms)) / 1000.0 if ms else 0.25) + 0.01
    C = np.load(a.cache)
    om = OS.OmbraStrada(f, cx, cy, h, pitch)
    tt, gg, cc, das, mss, dd = [], [], [], [], [], []
    for i in range(len(C["t_ms"])):
        t = C["t_ms"][i] / 1000.0
        v = float(np.interp(t, T, V))
        o = OS.passo_sicuro(om, C["classi"][i], t, v)
        if o is None:
            continue
        mss.append(o["ms"])
        das.append(o.get("da"))
        if o.get("gradi") is not None:
            tt.append(t + lat); gg.append(o["gradi"]); cc.append(o["confidenza"]); dd.append(o.get("da") or "")
    res = dict(cache=os.path.basename(a.cache), data=a.data, epoca=ep["nome"], latenza_seg_s=round(lat, 3),
               fotogrammi=int(len(C["t_ms"])), con_angolo=len(gg), ms_mediana_mac=round(float(np.median(mss)), 3),
               ms_p99_mac=round(float(np.percentile(mss, 99)), 3), errori=om.errori,
               da={k: das.count(k) for k in set(das)}, dritto_finale_gradi=round(float(np.degrees(om.dritto)), 2),
               param={kv.split("=")[0]: float(kv.split("=")[1]) for kv in a.param})
    tm = np.array([t for t in C["t_ms"] / 1000.0]); vm = np.interp(tm, T, V)
    res["copertura_marcia_pct"] = round(100.0 * sum(1 for t in tt if np.interp(t, T, V) >= V_MARCIA) / max(1, int((vm >= V_MARCIA).sum())), 1)
    res["ombra_strada"] = misura(tt, gg, T, man, V)
    cc = np.array(cc); tt_a = np.array(tt); gg_a = np.array(gg)
    if (cc >= 0.5).sum() > 20:
        res["ombra_strada_conf_0_5"] = misura(tt_a[cc >= 0.5], gg_a[cc >= 0.5], T, man, V)
    larga_t = larga_g = np.zeros(0)
    if a.sterzo:
        tl, gl = [], []
        for l in open(a.sterzo):
            if "sterzo_ombra_larga" in l:
                d = json.loads(l)
                if d.get("gradi") is not None:
                    tl.append(d["t_ms"] / 1000.0); gl.append(d["gradi"])
        if tl:
            res["ombra_larga"] = misura(tl, gl, T, man, V)
            res["ombra_larga"]["righe"] = len(tl)
            # stessi istanti: ombra larga presa all'istante piu' vicino a ogni riga dell'ombra strada
            tl = np.array(tl); gl = np.array(gl); o = np.argsort(tl); tl, gl = tl[o], gl[o]
            k = np.clip(np.searchsorted(tl, tt_a), 1, len(tl) - 1)
            k = np.where(np.abs(tl[k - 1] - tt_a) < np.abs(tl[k] - tt_a), k - 1, k)
            vic = np.abs(tl[k] - tt_a) <= 0.3
            res["ombra_larga_stessi_istanti"] = misura(tt_a[vic], gl[k][vic], T, man, V)
            larga_t, larga_g = tl, gl
    if a.serie:
        np.savez_compressed(a.serie, t=tt_a, g=gg_a, conf=cc, da=np.array(dd), T=T, man=man, V=V, larga_t=larga_t, larga_g=larga_g)
    s = json.dumps(res, ensure_ascii=False, indent=1)
    if a.json:
        open(a.json, "w").write(s)
    o, l0 = res["ombra_strada"], res.get("ombra_larga")
    riass = lambda x: (x["a_0"]["curve_stesso_verso_pct"], x["a_0"]["curve_scarto_mediano"], x["a_0"]["curve_scarto_p90"],
                       x["a_0"]["scarto_mediano"], x["a_0"]["scarto_p90"], x["anticipo_s_scarto_tutto"], x["anticipo_s_scarto_curve"],
                       x["anticipo_s_correlazione"], x["a_0"]["curve_n"])
    print(res["cache"], "strada", riass(o), "larga", riass(l0) if l0 else None, "cop", res["copertura_marcia_pct"], "ms", res["ms_mediana_mac"])


if __name__ == "__main__":
    main()
