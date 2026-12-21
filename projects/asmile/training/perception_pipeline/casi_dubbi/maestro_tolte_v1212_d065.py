#!/usr/bin/env python3
"""maestro_tolte_v1212_d065.py — D065 sulle frenate che la guida v1.2.12 TOGLIE per "cause fisse" (manovra sotto 5 km/h, attesa di
conferma, muri/paletti lontani, passaggio stretto) in un giro dove il maestro non aveva ancora deciso nulla (10:03 del 21/12).
Per ogni episodio tolto (asmile-loggers/asmile-001/_maestro_v1_2_12/rigioco_guida.json, 'resta' = False) misura:
  - Daniele frena? decelerazione della ruota > 0,8 m/s2 con il servo di Asmile <= 21 gradi (19,5-20 = sola precarica), nei 3 s dopo;
  - quanto rallenta (velocita' SOLO dall'encoder ruota, velocita_ruota.py), si ferma?, quanto gira (giroscopio);
  - l'oggetto della regola (riga asmile_v1 del registro di bordo della sessione, stessa regola): il percorso vero (ruota+giroscopio)
    ci arriva? a che distanza laterale ci passa? la distanza cala e l'oggetto resta nel corridoio vero?
  - segmentazione del maestro al fotogramma piu' vicino (_seg_auto/<sessione>), e il fotogramma (cn_left/*.jpg) da guardare.
Scrive le misure in JSON (fuori da git se serve); la decisione la prende il maestro guardando le misure e i fotogrammi.
Uso: python3 maestro_tolte_v1212_d065.py --sessione session_20261221_100308 --giro 1003 --out misure_tolte.json
     python3 maestro_tolte_v1212_d065.py --sessione session_20261221_100308 --giro 1003 --registra d065_tolte_v1212_1003.json
       (decisioni del maestro -> decisioni_maestro.jsonl, si aggiunge soltanto; i dubbi -> un caso 'open' in coda per la pagina 8766)
"""
import argparse, json, math, os, re, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import maestro_ombra_d065 as M      # noqa: E402  (sensori, percorso vero, registro, segmentazione)

RIG = os.path.join(M.ASM, "asmile-loggers", "asmile-001", "_maestro_v1_2_12", "rigioco_guida.json")


def leggi_v1(f):
    out = []
    for l in open(f, errors="ignore"):
        if '"asmile_v1"' not in l:
            continue
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") == "asmile_v1" and r.get("t_ms") is not None:
            out.append(r)
    out.sort(key=lambda r: r["t_ms"])
    return out


def oggetto_regola(V1, t0, t1, regola, motivo=""):
    """oggetto per cui la regola ha frenato: riga asmile_v1 con quella regola; se il motivo dice "<classe> <d> m" si prende
    l'oggetto di quella classe con la distanza piu' vicina, se no l'oggetto tenuto piu' vicino."""
    mm = re.match(r"\s*([^\d(]+?)\s*(?:\([^)]*\))?\s*(\d+\.\d+) m", motivo or "")
    cl, dm = (mm.group(1).strip(), float(mm.group(2))) if mm else (None, None)
    rr = [r for r in V1 if t0 - 0.3 <= r["t_ms"] / 1000 <= t1 + 0.3 and str(r.get("regola", "")).startswith(regola)]
    for r in rr:
        og = [o for o in (r.get("oggetti") or []) if o.get("d") is not None and o.get("xr0") is not None]
        if cl:
            c = [o for o in og if str(o.get("classe", "")).startswith(cl.split()[0])]
            if c:
                return r, min(c, key=lambda o: abs(o["d"] - dm))
        og = [o for o in og if o.get("tenuto", True)]
        if og:
            return r, min(og, key=lambda o: o["d"])
    return (rr[0], None) if rr else (None, None)


USO = {"togliere_giusto": "maestro_perche+freno_negativo", "frenata_giusta_persa": "maestro_perche+freno_come"}


def registra(a):
    """decisioni (d065_tolte_v1212_<giro>.json): {"episodi": {tv: {decisione, motivo, prove, fiducia}}, "dubbi": [{...}]}."""
    D = json.load(open(a.registra)); quando = time.strftime("%Y-%m-%dT%H:%M:%S")
    gia = set()
    if os.path.exists(M.REG_MAESTRO):
        gia = {json.loads(l).get("caso_id") for l in open(M.REG_MAESTRO)}
    n = 0
    with open(M.REG_MAESTRO, "a") as fo:
        for tv, d in sorted(D["episodi"].items(), key=lambda x: float(x[0])):
            cid = f"v1212_{a.giro}_{float(tv):.1f}"
            if cid in gia:
                continue
            fo.write(json.dumps(dict(quando=quando, chi="maestro (D065)", unita="asmile-001", sessione=a.sessione, caso_id=cid,
                                     t_video_s=[float(tv), float(tv) + d.get("durata", 0)], tipo="v1212_frenata_tolta",
                                     regola_tolta=d.get("regola"), motivo_regola=d.get("motivo_regola"), decisione=d["decisione"],
                                     motivo=d["motivo"], prove=d["prove"], fiducia=d["fiducia"], uso=USO.get(d["decisione"], "maestro_perche"),
                                     regola="D065", fonte="rigioco_guida.json (v1.2.12) + maestro_tolte_v1212_d065.py"),
                                ensure_ascii=False) + "\n"); n += 1
    sys.path.insert(0, os.path.join(M.ASM, "training", "set_manovre"))
    from casi import scrivi
    for x in D.get("dubbi", []):
        cid, st = scrivi(a.sessione, (f"{x['da']}s", f"{x['a']}s"), "ombra_freno", x["domanda"], x["opzioni"], {},
                         [dict(reading="MAESTRO (D065, DUBBIO VERO): " + x["perche"], confidence=0.2, proposta=None, azione=None)],
                         created=time.strftime("%Y-%m-%d"), tag="v1212_tolte",
                         extra=dict(unita="asmile-001", tipo="v1212_frenata_tolta", t_video_s=[x["da"], x["a"]], clip=x["clip"],
                                    uso="maestro_perche+freno_come"))
        q = os.path.join(M.QDIR, cid + ".json"); c = json.load(open(q))
        if x.get("img"):
            c["frame_ref"] = x["img"]; json.dump(c, open(q, "w"), indent=1, ensure_ascii=False)
        print("dubbio", cid, st)
    print("registrate", n)


def main():
    p = argparse.ArgumentParser(); p.add_argument("--sessione", required=True); p.add_argument("--giro", required=True)
    p.add_argument("--out"); p.add_argument("--registra"); a = p.parse_args()
    if a.registra:
        return registra(a)
    sess = a.sessione
    eps = [e for e in json.load(open(RIG))[a.giro]["frenate"]["episodi"] if not e.get("resta")]
    meta = json.loads(open(os.path.join(M.LOGS, "_ombra_freno", sess + ".jsonl")).readline())
    with open(os.path.join(M.LOGS, sess, "frames_left.csv")) as fh:
        next(fh); t_first = int(fh.readline().split(",")[1])
    tmin = min(e["tv"] for e in eps) * 1000 + t_first - 20000; tmax = max(e["tv"] for e in eps) * 1000 + t_first + 25000
    cal = M.SC.calib(quando=time.strftime("%Y-%m-%dT%H:%M:%S", time.strptime(sess[8:23], "%Y%m%d_%H%M%S")))
    S = M.prepara_sensori(M.leggi_sensori(meta["file_sensori"], tmin, tmax), cal)
    rf = M.registro_sessione(sess); V1 = leggi_v1(rf); OM = M.leggi_ombra(sess); SG = M.leggi_seg(sess)
    print(sess, len(eps), "episodi tolti; registro", os.path.basename(rf), len(V1), "righe asmile_v1; centro sterzo",
          cal.get("encoder_center_raw"), file=sys.stderr)
    out = []
    for i, e in enumerate(eps):
        t0 = e["tv"] + t_first / 1000; t1 = t0 + max(e["durata"], 0.2)
        m = dict(n=i, ora=e["ora"], tv=e["tv"], durata=e["durata"], regola=e["regola"], motivo=e["motivo"], tolta_perche=e["dopo"],
                 v_kmh_rigioco=e["v_kmh"])
        w = M.finestra(S, t0 - 1.0, t1 + 3.0); w0 = M.finestra(S, t0, t1)
        vs, acc = S["vs"], S["acc"]
        m["v0_kmh"] = round(float(vs[w0][0]) * 3.6, 1); m["vmin_kmh"] = round(float(np.nanmin(vs[w])) * 3.6, 1)
        m["dv_kmh"] = round((float(vs[M.finestra(S, t1 + 2.5, t1 + 3.0)][0]) - float(vs[w0][0])) * 3.6, 1)
        br = [b if b is not None else 0.0 for b in S["br"][w]]
        m["servo_max_deg"] = max(br) if br else None
        tt = S["t"][w]
        dd = [round(float(tt[k] - t0), 1) for k in range(len(br)) if acc[w][k] < -0.8 and br[k] <= 21.0 and vs[w][k] > 0.5 and tt[k] >= t0 - 0.5]
        m["daniele_frena_s"] = dd[0] if dd else None             # secondi dall'inizio dell'episodio (prima frenata di Daniele)
        m["daniele_dec_max"] = round(float(max([-acc[w][k] for k in range(len(br)) if br[k] <= 21.0 and tt[k] >= t0 - 0.5] or [0])), 2)
        wy = M.finestra(S, t0, t1 + 3.0)
        m["giro_3s_deg"] = round(float(np.sum(S["yaw"][wy][:-1] * np.diff(S["t"][wy]))), 1)
        r0, o0 = oggetto_regola(V1, t0, t1, e["regola"], e["motivo"])
        if o0:
            ts = r0["t_ms"] / 1000
            m["oggetto"] = {k: o0.get(k) for k in ("classe", "d", "xr0", "xr1", "perche", "tenuto")}
            z, x, tz = M.percorso_vero(S, ts)
            near = [r for r in OM if abs(r["ts"] - ts) <= 0.4]
            k = min(near, key=lambda r: abs(r["ts"] - ts)).get("k") if near else 0.0
            Z = o0["d"] + M.MUSO; L = 2.5
            xp = (k or 0.0) * L * (Z - L * (1 - math.exp(-Z / L)))          # percorso previsto (curvatura che decade, come corridoio.py)
            X0, X1 = o0["xr0"] + xp, o0["xr1"] + xp
            m["X_obj"] = [round(X0, 2), round(X1, 2)]
            if z[-1] >= Z - 0.2:
                j = int(np.argmin(np.abs(z - Z))); xt = float(x[j])
                g = 0.0 if X0 <= xt <= X1 else min(abs(X0 - xt), abs(X1 - xt))
                m["raggiunto"] = True; m["x_vero"] = round(xt, 2); m["gap_centro_m"] = round(g, 2)
            else:
                m["raggiunto"] = False; m["percorso_m"] = round(float(z[-1]), 2)
            # la distanza cala? (stesso oggetto nelle righe dopo, entro 1,5 s)
            seq = []
            for r in V1:
                if ts <= r["t_ms"] / 1000 <= ts + 1.5:
                    c = [o for o in (r.get("oggetti") or []) if o.get("classe") == o0.get("classe") and o.get("d") is not None
                         and o.get("xr0") is not None and abs(0.5 * (o["xr0"] + o["xr1"]) - 0.5 * (o0["xr0"] + o0["xr1"])) < 0.5]
                    if c:
                        seq.append((r["t_ms"] / 1000 - ts, min(c, key=lambda o: abs(o["d"] - o0["d"]))["d"]))
            if len(seq) >= 3:
                m["d_pendenza_ms"] = round(float(np.polyfit([s[0] for s in seq], [s[1] for s in seq], 1)[0]), 2)
        m["seg"] = M.seg_vicino(SG, int(t0 * 1000))
        fr = None
        if SG and SG["ts"]:
            tb = min(SG["ts"], key=lambda t: abs(t - (t0 * 1000)))
            fr = next((int(o["frame"]) for o in SG["ob"].get(tb, [])), None)
        m["fotogramma_seg"] = fr
        out.append(m)
    json.dump(out, open(a.out, "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
