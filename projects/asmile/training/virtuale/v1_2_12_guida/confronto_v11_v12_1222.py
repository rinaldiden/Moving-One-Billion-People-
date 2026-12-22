#!/usr/bin/env python3
"""confronto_v11_v12_1222.py — (22/12 sera, Daniele: «confronta con le diff della v11 sulle regole per capire perche' la v12 ha agito cosi'»)

Rigioca le regole di Asmile sul giro #001 del 22/12 16:00 (session_20261222_160043, v1.2.12 a bordo) partendo dagli OGGETTI registrati a
bordo (asmile_v1: classe, d, xr0, xr1, tenuto/perche), con la velocita' SOLO dall'encoder ruota e la curvatura dal giroscopio:
  - v11  = ASMILE_REGOLE=v1211 (la v1.2.11 come era installata fino al 22/12);
  - v12  = la v1.2.12 come a bordo (guida_v1212 con D074 spento);
  - v12b = la v1.2.12 con D074.1 (durata + solo se il lato si avvicina, 22/12 sera);
  - v12c = D075 (niente centro, solo lati misurati adesso, molla a 0,3 s; B3 senza sterzo frena; veicolo fermo lontano rallenta).
Ogni modo gira in un processo suo (ASMILE_REGOLE si legge all'import). Mancano gli ingressi che non sono nel registro (linea di stop, strada,
strisce, zona cieca): le regole di STOP/strisce qui non valgono; sterzo dai muri e freno per gli oggetti si'. La fedelta' si misura
confrontando v12 col registro di bordo (stesso lato chiesto nello stesso fotogramma).

Uso: python3 training/virtuale/v1_2_12_guida/confronto_v11_v12_1222.py   -> tabella + _maestro_v1_2_12/confronto_v11_v12_1222.json (fuori da git)
"""
import bisect, collections, csv, json, math, os, subprocess, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TV = os.path.abspath(os.path.join(QUI, ".."))
ASM = os.path.abspath(os.path.join(TV, "..", ".."))
LOG = os.path.join(ASM, "asmile-loggers", "asmile-001")
BORDO = os.path.join(LOG, "_asmile_bordo", "asmile_20261222_160044.jsonl")
SENS = os.path.join(LOG, "_sensors", "sensors", "sensors_20261222_155837.csv")
TV0 = 305029                     # t_ms del primo fotogramma (frames_left.csv): secondi del video
OUT = os.path.join(LOG, "_maestro_v1_2_12", "confronto_v11_v12_1222.json")
FRENI = ("frena_dolce", "stop_linea", "emergenza", "rallenta")


def jl(p):
    for l in open(p):
        try:
            yield json.loads(l)
        except ValueError:
            pass


def gira(modo):
    """un modo, in questo processo: -> lista di decisioni per fotogramma."""
    sys.path.insert(0, TV)
    import regole_asmile as RA
    import guida_v1212 as G
    from velocita_ruota import velocita_ruota, metri_ruota
    G.G["D074"] = modo in ("v12b", "v12c")
    G.G["D075"] = modo == "v12c"
    for kx in ("_X_VIA", "_X_ALTRA", "_X_TORNA"):
        if kx in os.environ: G.G[kx] = os.environ[kx] == "1"
    G.G["D075_FRENA_B3"] = G.G["D075_VEICOLO_LONTANO"] = modo == "v12c"
    v1 = sorted((d for d in jl(BORDO) if d.get("cosa") == "asmile_v1"), key=lambda d: d["t_ms"])
    sens = []
    for x in csv.DictReader(open(SENS, errors="replace")):
        try:
            sens.append((int(float(x["t_ms"])), float(x["enc_wheel_cum"]), float(x["imu_gz_dps"])))
        except (TypeError, ValueError, KeyError):
            pass
    sens.sort()
    ts = [s[0] for s in sens]
    vv = velocita_ruota(ts, [s[1] for s in sens])
    mem = RA.memoria_nuova()
    memG = G.memoria_nuova()
    out, kst = [], []
    for d in v1:
        i = min(max(bisect.bisect_left(ts, d["t_ms"]), 0), len(ts) - 1)
        v = next((abs(vv[j]) for j in (i, i - 1, i + 1, i - 2, i + 2) if 0 <= j < len(vv) and vv[j] is not None), 0.0)
        gz = sens[i][2]
        t = d["t_ms"] / 1000.0
        k = -math.radians(gz) / v if v > 1.0 else 0.0
        kst = [(tt, kk) for tt, kk in kst if t - tt <= 1.0] + [(t, k)]
        ogg = [dict(o, id=j, cat=o.get("classe")) for j, o in enumerate(d.get("oggetti") or [])]
        st = dict(v=v, k=k, dk=0.0, dsterzo_dps=0.0, oggetti=ogg, linea_stop=None, varco=None, margini=(None, None), fondo=None,
                  c6_n={}, k_recente=max(abs(kk) for _, kk in kst), a_mis=0.0, frena_per=set(), frenando=bool(out and out[-1]["azione"] in FRENI),
                  ferma=bool(d.get("ferma")), strada=None, lontani=[], v3_prima=set(), strisce=None, cieca=None, tenuti_prima=set(), t=t,
                  k_max_1s=max(abs(kk) for _, kk in kst), k_stabile=None, a_freno_proprio=None, sterzo_ok=True, s_ruota=metri_ruota(sens[i][1]))
        # margini dagli oggetti tenuti (come asmile_nuovo): 1,5-4 m, non al centro
        msx = mdx = None
        for o in ogg:
            if not o.get("tenuto") or not (1.5 <= o["d"] <= 4.0) or (o["xr0"] < -0.3 and o["xr1"] > 0.3):
                continue
            if 0.5 * (o["xr0"] + o["xr1"]) < 0:
                msx = min(msx, -0.55 - o["xr1"]) if msx is not None else -0.55 - o["xr1"]
            else:
                mdx = min(mdx, o["xr0"] - 0.55) if mdx is not None else o["xr0"] - 0.55
        st["margini"] = (msx, mdx)
        st["tenuti"] = [o for o in ogg if o.get("tenuto")]
        st["f10"] = [o for o in ogg if not o.get("tenuto") and o.get("perche") == "F10"]
        st["f5"] = [o for o in ogg if not o.get("tenuto") and o.get("perche") == "F5"]
        st["oggetti_tutti"] = ogg
        raw = s8_v11(st, v, RA)
        dec11 = RA._tenuta_laterale(dict(raw), st, mem, t, v)       # v1.2.11: tenuta breve (V128B), molla se il muro non si vede 0,3 s
        if modo == "v11":
            dec, err = dec11, None
        else:
            dec, err = G.correggi(dict(dec11), st, memG, dict(raw)), None
        out.append(dict(tv=round((d["t_ms"] - TV0) / 1000.0, 2), v=round(v, 2), azione=dec.get("azione"), regola=dec.get("regola"),
                        lato=dec.get("sterzo_lato") if (dec.get("sterzo_m") or 0) > 0 else None, m=dec.get("sterzo_m"),
                        gradi=dec.get("sterzo_gradi"), motivo=(dec.get("motivo") or "")[:220], err=err,
                        bordo=dict(azione=d["azione"], regola=d["regola"], lato=d.get("sterzo_lato") if (d.get("sterzo_m") or 0) > 0 else None,
                                   m=d.get("sterzo_m"), motivo=(d.get("motivo") or "")[:220])))
    return out


def s8_v11(st, v, RA):
    """SOLO lo sterzo dai muri della v1.2.11 (blocco S8 di regole_asmile.decidi, copiato senza cambiare i numeri; sposta_ok = vero: la
    strada vista non e' nel registro). Le altre regole (B1/B3/B4/CC, freni) non si rifanno qui: servirebbero le tracce complete."""
    P = RA.P
    dec = dict(azione="niente", regola="-", motivo="libero", decel=0.0, sterzo_lato=None, sterzo_m=0.0, sterzo_gradi=None)
    m = st.get("margini") or (None, None)
    mmin = RA.margine_min(v); mduro = RA.margine_duro(v)
    mbs = [None if mm is None else mm + P["HW"] - P["MEZZO_BICI"] for mm in m]
    if abs(st.get("k", 0.0)) > P["S8_K_MAX"] or v < P["V_STERZO_MIN"]:
        return dec
    if mbs[0] is not None and mbs[1] is not None:
        if mbs[0] + mbs[1] < 2 * mduro:
            return dict(dec, azione="allerta", regola="S8", motivo=f"via stretta (sx {mbs[0]:.2f} dx {mbs[1]:.2f}): niente sterzo")
        sp = 0.5 * (mbs[1] - mbs[0])
        if min(mbs) < mmin and abs(sp) > 0.05:
            return dict(dec, azione="sterzo_correzione", regola="S8", motivo=f"centro fra i muri (sx {mbs[0]:.2f} dx {mbs[1]:.2f})",
                        sterzo_lato="dx" if sp > 0 else "sx", sterzo_m=min(abs(sp), P["STERZO_MAX"]),
                        sterzo_gradi=RA.gradi_margine(RA.obiettivo_margine(mmin) - min(mbs)), s8_lato="sx" if mbs[0] < mbs[1] else "dx")
        return dec
    for lato, mb in (("sx", mbs[0]), ("dx", mbs[1])):
        if mb is not None and mb < mmin:
            return dict(dec, azione="sterzo_correzione", regola="S8", motivo=f"margine {lato} {mb:.2f} m < {mmin:.2f}",
                        sterzo_lato="dx" if lato == "sx" else "sx", sterzo_m=min(RA.obiettivo_margine(mmin) - mb, P["STERZO_MAX"]),
                        sterzo_gradi=RA.gradi_margine(RA.obiettivo_margine(mmin) - mb), s8_lato=lato)
    return dec


def corse(fr, chiave):
    """episodi di sterzo: lato costante, buchi <= 0,45 s."""
    ep, cur = [], None
    for f in fr:
        l = chiave(f)
        if l and cur and cur["lato"] == l and f["tv"] - cur["b"] <= 0.45:
            cur["b"] = f["tv"]; cur["n"] += 1
        elif l:
            cur = dict(lato=l, a=f["tv"], b=f["tv"], n=1); ep.append(cur)
    return ep


def pingpong(ep):
    return sum(1 for a, b in zip(ep, ep[1:]) if a["lato"] != b["lato"] and b["a"] - a["b"] <= 3.0)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--modo":
        json.dump(gira(sys.argv[2]), sys.stdout)
        return
    R = {}
    for modo in ("v11", "v12", "v12b", "v12c"):
        env = dict(os.environ, ASMILE_REGOLE="v123")
        p = subprocess.run([sys.executable, __file__, "--modo", modo], env=env, capture_output=True, text=True)
        if p.returncode:
            print(p.stderr[-2000:]); sys.exit(1)
        R[modo] = json.loads(p.stdout)
    n = len(R["v12"])
    fed = sum(1 for f in R["v12"] if f["lato"] == f["bordo"]["lato"]) / n
    print(f"fotogrammi {n}; fedelta' v12 rigiocata vs bordo (stesso lato di sterzo): {fed:.0%}; errori v11/v12: "
          f"{sum(1 for f in R['v11'] if f['err'])}/{sum(1 for f in R['v12'] if f['err'])}")
    tab = {}
    for nome, fr, ch in (("bordo", R["v12"], lambda f: f["bordo"]["lato"]), ("v11", R["v11"], lambda f: f["lato"]),
                         ("v12", R["v12"], lambda f: f["lato"]), ("v12b", R["v12b"], lambda f: f["lato"]), ("v12c", R["v12c"], lambda f: f["lato"])):
        ep = corse(fr, ch)
        fot = sum(1 for f in fr if ch(f))
        tab[nome] = dict(episodi=len(ep), fotogrammi_sterzo=fot, pingpong=pingpong(ep), lunghe_15s=sum(1 for e in ep if e["b"] - e["a"] >= 1.5))
        print(f"{nome:6} correzioni {len(ep):3}  fotogrammi con sterzo {fot:4}  cambi di lato entro 3 s {tab[nome]['pingpong']:3}  "
              f"tenute >= 1,5 s {tab[nome]['lunghe_15s']:3}")
    # per finestra: chi chiede cosa
    fin = dict(vicolo1=(29, 50), vicolo2=(80, 112), muro_dx=(156, 182), muretto=(182, 190), auto_parcheggiate=(139, 147), resto=(190, 280))
    perf = {}
    for k, (a, b) in fin.items():
        perf[k] = {m: sum(1 for f in R[m] if a <= f["tv"] < b and f["lato"]) for m in R}
        perf[k]["bordo"] = sum(1 for f in R["v12"] if a <= f["tv"] < b and f["bordo"]["lato"])
        perf[k]["freno_v11"] = sum(1 for f in R["v11"] if a <= f["tv"] < b and f["azione"] in FRENI)
        perf[k]["freno_v12"] = sum(1 for f in R["v12"] if a <= f["tv"] < b and f["azione"] in FRENI)
        print(f"  {k:18} sterzo bordo/v11/v12/v12b/v12c = {perf[k]['bordo']}/{perf[k]['v11']}/{perf[k]['v12']}/{perf[k]['v12b']}/{perf[k]['v12c']}   "
              f"freno v11/v12 = {perf[k]['freno_v11']}/{perf[k]['freno_v12']}")
    # perche': nei fotogrammi dove v12 sterza e v11 no (o al contrario), quale regola
    perche = collections.Counter()
    for f11, f12 in zip(R["v11"], R["v12"]):
        if f11["lato"] != f12["lato"]:
            m = f12["motivo"]
            tag = ("D060 centro" if "centro fra i muri" in m else "D060 via stretta" if "via stretta" in m else "D058 tenuta" if "tenuta" in m
                   else "D058 prima" if "D058 prima" in m else "D073 avvicina" if "D073" in m else "D060 opposto" if "D060" in m
                   else f"S8 v12 ({f12['regola']})" if f12["regola"] == "S8" else f"{f12['regola']}")
            perche[(f"v11 {f11['lato'] or '-'} {f11['regola']}", f"v12 {f12['lato'] or '-'}", tag)] += 1
    print("fotogrammi in cui v11 e v12 sterzano diverso (v11, v12, perche'):")
    for k, c in perche.most_common(25):
        print(f"  {c:4}  {k}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(dict(tab=tab, finestre=perf, fedelta=fed, fotogrammi=R), open(OUT, "w"))
    print("->", OUT)


if __name__ == "__main__":
    main()
