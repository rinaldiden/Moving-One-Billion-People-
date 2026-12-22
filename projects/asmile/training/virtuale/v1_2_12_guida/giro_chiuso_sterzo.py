#!/usr/bin/env python3
"""giro_chiuso_sterzo.py — PROVA A GIRO CHIUSO dello sterzo dai muri (promessa a Daniele 22/12, memoria feedback_sterzo_giro_chiuso).

A giro aperto (rigioca_guida_v1212.py, confronto_v11_v12_1222.py) le correzioni non spostano la bici: non si vede l'effetto cumulativo
(22/12 16:00: correzioni tenute che girano il muso di 55-60 gradi e portano contro il muretto). Qui ogni correzione chiesta dalla guida
SPOSTA la bici rispetto alla strada registrata, e i muri si vedono spostati di conseguenza al fotogramma dopo:
  - manubrio verso il target a 20 gradi/s (D055.1) dopo 0,25 s di tempo morto, rilascio a 20 gradi/s;
  - cinematica della bici: psi' = v tan(g x 0,55) / 1,15, y' = v sin(psi) (passo 1,15 m, rapporto ruota/colonna 0,55, asmile/sterzo.py);
  - Daniele tiene la sua linea: quando Asmile non corregge raddrizza il muso (tau 0,6 s) e torna sulla sua traiettoria (tau 3 s);
  - un oggetto a distanza d e lato x si vede a x - y - d sin(psi) (stessa geometria del corridoio).
Ingressi: per il giro con la v1.2.11 a bordo (21/12 16:55) le decisioni VERE della v1.2.11 (tutte le regole); per il 22/12 (v1.2.12 a
bordo) lo sterzo dai muri della v1.2.11 rifatto dagli oggetti (confronto_v11_v12_1222.s8_v11) con la sua tenuta breve.
Misure per tratto: margine minimo dal bordo bici dei muri a 1,5-4 m (spostati) contro quello vero di Daniele, fotogrammi con un muro
oltre il bordo bici (< 0 = urto), muso massimo girato, correzioni che spostano piu' di 1,5 volte quanto chiesto, ping-pong (serie >= 3
a lato alternato entro 3 s).
Uso: python3 training/virtuale/v1_2_12_guida/giro_chiuso_sterzo.py [--modi v12,v12c]
"""
import argparse, bisect, csv, json, math, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TV = os.path.abspath(os.path.join(QUI, ".."))
sys.path[:0] = [QUI, TV]
import regole_asmile as RA  # noqa: E402
import guida_v1212 as G  # noqa: E402
import rigioca_guida_v1212 as R  # noqa: E402
import confronto_v11_v12_1222 as C  # noqa: E402
from velocita_ruota import velocita_ruota  # noqa: E402

PASSO, RAPP = 1.15, 0.55
VEL_G, MORTO_S = 20.0, 0.25
TAU_PSI, TAU_Y = 0.6, 3.0
HB = RA.P["MEZZO_BICI"]
TRATTI = {"1222": [(29, 50), (80, 112), (166, 178), (181, 190)], "1655": [(37, 49)]}


def modo(m):
    G.G["D074"] = m in ("v12b", "v12c")
    G.G["D075"] = G.G["D075_FRENA_B3"] = G.G["D075_VEICOLO_LONTANO"] = m == "v12c"


def fotogrammi_1222():
    """(t, tv, v, k, oggetti, dec v1.2.11 dai muri o None se va rifatta) per il 22/12."""
    v1 = sorted((d for d in C.jl(C.BORDO) if d.get("cosa") == "asmile_v1"), key=lambda d: d["t_ms"])
    sens = []
    for x in csv.DictReader(open(C.SENS, errors="replace")):
        try:
            sens.append((int(float(x["t_ms"])), float(x["enc_wheel_cum"]), float(x["imu_gz_dps"])))
        except (TypeError, ValueError, KeyError):
            pass
    sens.sort()
    ts = [s[0] for s in sens]
    vv = velocita_ruota(ts, [s[1] for s in sens])
    out = []
    for d in v1:
        i = min(max(bisect.bisect_left(ts, d["t_ms"]), 0), len(ts) - 1)
        v = next((abs(vv[j]) for j in (i, i - 1, i + 1) if 0 <= j < len(vv) and vv[j] is not None), 0.0)
        k = -math.radians(sens[i][2]) / v if v > 1.0 else 0.0
        out.append(dict(t=d["t_ms"] / 1000.0, tv=(d["t_ms"] - C.TV0) / 1000.0, v=v, k=k, ogg=d.get("oggetti") or [], dec=None,
                        ferma=bool(d.get("ferma"))))
    return out


def fotogrammi_1655():
    G_ = R.carica("1655")
    out = []
    for d in G_["v1"]:
        r = R.riga_sens(G_, d["t_ms"])
        v = abs(r["v"] or 0.0)
        k = -math.radians(r["gz"]) / v if (r["gz"] is not None and v > 1.0) else 0.0
        dec, raw = R.dec_da_riga(d)
        out.append(dict(t=d["t_ms"] / 1000.0, tv=(d["t_ms"] - G_["TV0"]) / 1000.0, v=v, k=k, ogg=d.get("oggetti") or [], dec=(dec, raw),
                        ferma=d["regola"] == "Z0" or bool(d.get("ferma"))))
    return out


def margini(ogg):
    msx = mdx = None
    for o in ogg:
        if not o.get("tenuto") or not (1.5 <= o["d"] <= 4.0) or (o["xr0"] < -0.3 and o["xr1"] > 0.3):
            continue
        if 0.5 * (o["xr0"] + o["xr1"]) < 0:
            msx = min(msx, -0.55 - o["xr1"]) if msx is not None else -0.55 - o["xr1"]
        else:
            mdx = min(mdx, o["xr0"] - 0.55) if mdx is not None else o["xr0"] - 0.55
    return msx, mdx


def gira(fot, m):
    """-> lista per fotogramma: tv, y, psi (gradi), manubrio (gradi), lato, margini dal bordo bici veri e spostati."""
    modo(m)
    mem, memG = RA.memoria_nuova(), G.memoria_nuova()
    y = psi = g = 0.0
    target, t_cmd, tp = 0.0, None, None
    kst, out = [], []
    for f in fot:
        t, v = f["t"], f["v"]
        dt = 0.0 if tp is None else max(0.0, min(t - tp, 0.5))
        tp = t
        # bici: manubrio verso il target (tempo morto, 20 gradi/s), poi cinematica; Daniele raddrizza e torna sulla sua linea
        if t_cmd is not None and t - t_cmd >= MORTO_S or target == 0.0:
            g += max(-VEL_G * dt, min(VEL_G * dt, target - g))
        psi += math.degrees(v * math.tan(math.radians(g * RAPP)) / PASSO * dt)
        if abs(g) < 0.5:
            psi -= psi * min(1.0, dt / TAU_PSI)
            y -= y * min(1.0, dt / TAU_Y)
        y += v * math.sin(math.radians(psi)) * dt
        sp = [dict(o, xr0=o["xr0"] - y - o["d"] * math.sin(math.radians(psi)), xr1=o["xr1"] - y - o["d"] * math.sin(math.radians(psi)))
              for o in f["ogg"]]
        kst = [(tt, kk) for tt, kk in kst if t - tt <= 1.0] + [(t, f["k"])]
        st = dict(t=t, v=v, k=f["k"], k_max_1s=max(abs(kk) for _, kk in kst), ferma=f["ferma"], sterzo_ok=True,
                  oggetti=sp, tenuti=[o for o in sp if o.get("tenuto")],
                  f10=[o for o in sp if not o.get("tenuto") and o.get("perche") == "F10"],
                  f5=[o for o in sp if not o.get("tenuto") and o.get("perche") == "F5"], oggetti_tutti=sp, margini=margini(sp))
        if f["dec"] is None:
            raw = C.s8_v11(st, v, RA)
            dec = RA._tenuta_laterale(dict(raw), st, mem, t, v)
        else:
            dec, raw = (dict(x) for x in f["dec"])
        d = dec if m == "v11" else G.correggi(dict(dec), st, memG, dict(raw))   # v11 = solo le regole della v1.2.11
        lato = d.get("sterzo_lato") if (d.get("sterzo_m") or 0) > 0 and d.get("azione") != "emergenza" else None
        nuovo = (1.0 if lato == "dx" else -1.0) * float(d.get("sterzo_gradi") or 8.0) if lato else 0.0
        if nuovo != target:
            target, t_cmd = nuovo, t
        mv, ms = margini(f["ogg"]), margini(sp)
        out.append(dict(tv=f["tv"], v=v, y=y, psi=psi, g=g, lato=lato, metri=d.get("sterzo_m") if lato else None,
                        vero=mv, sim=ms, motivo=(d.get("motivo") or "")[:100]))
    return out


def corse(rr):
    ep, cur = [], None
    for r in rr:
        if r["lato"] and cur and cur["lato"] == r["lato"] and r["tv"] - cur["b"] <= 0.45:
            cur["b"] = r["tv"]; cur["n"] += 1
        elif r["lato"]:
            cur = dict(lato=r["lato"], a=r["tv"], b=r["tv"], n=1, y0=r["y"], metri=r["metri"] or 0.0); ep.append(cur)
    return ep


def misura(rr, a, b):
    sub = [r for r in rr if a <= r["tv"] < b]
    mins = lambda key: min((x for r in sub for x in (r[key] or ()) if x is not None), default=None)
    urti_sim = sum(1 for r in sub if any(x is not None and x < 0 for x in r["sim"]))
    urti_vero = sum(1 for r in sub if any(x is not None and x < 0 for x in r["vero"]))
    ep = corse(sub)
    # spostamento fatto da ogni correzione: y dopo 1 s dalla fine (la bici gira ancora un po') contro quanto chiesto
    oltre = 0
    for e in ep:
        y1 = next((r["y"] for r in sub if r["tv"] >= e["b"] + 1.0), sub[-1]["y"])
        fatto = abs(y1 - e["y0"])
        if e["metri"] > 0 and fatto > 1.5 * e["metri"] + 0.05:
            oltre += 1
    pp = sum(1 for x, y_, z in zip(ep, ep[1:], ep[2:]) if x["lato"] != y_["lato"] != z["lato"] and z["a"] - x["a"] <= 6.0)
    return dict(min_vero=mins("vero"), min_sim=mins("sim"), urti_vero=urti_vero, urti_sim=urti_sim,
                psi_max=round(max((abs(r["psi"]) for r in sub), default=0.0), 1), y_max=round(max((abs(r["y"]) for r in sub), default=0.0), 2),
                correzioni=len(ep), oltre_chiesto=oltre, ping_pong=pp)


def tutto(modi=("v12", "v12c")):
    fonti = {"1222": fotogrammi_1222(), "1655": fotogrammi_1655()}
    res = {}
    for m in modi:
        for g_, fot in fonti.items():
            rr = gira(fot, m)
            for a, b in TRATTI[g_]:
                res[(m, g_, a, b)] = misura(rr, a, b)
    modo("v12c")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modi", default="v12,v12c")
    a = ap.parse_args()
    res = tutto(a.modi.split(","))
    print("modo  giro  tratto     margine min vero/sim  urti vero/sim  muso max  y max  correzioni  oltre il chiesto  ping-pong")
    for (m, g_, a_, b), x in sorted(res.items()):
        f = lambda z: "  -  " if z is None else f"{z:+.2f}"
        print(f"{m:5} {g_:5} {a_:3}-{b:<4}   {f(x['min_vero'])} / {f(x['min_sim'])}       {x['urti_vero']:3} / {x['urti_sim']:3}"
              f"     {x['psi_max']:5.1f}   {x['y_max']:4.2f}   {x['correzioni']:5}        {x['oltre_chiesto']:3}            {x['ping_pong']:3}")
    out = os.path.join(C.LOG, "_maestro_v1_2_12", "giro_chiuso_sterzo.json")
    json.dump({"|".join(map(str, k)): v for k, v in res.items()}, open(out, "w"), indent=1)
    print("->", out)


if __name__ == "__main__":
    main()
