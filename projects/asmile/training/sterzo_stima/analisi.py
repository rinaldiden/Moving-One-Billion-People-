#!/usr/bin/env python3
"""analisi.py - misura quanto vale un angolo di sterzo stimato SENZA AMT22 (giroscopio IMU + encoder ruota) sui giri veri di #001.

Uso (Mac, /usr/bin/python3, solo lettura dei CSV):   nice /usr/bin/python3 analisi.py
Scrive:  risultati.json (qui accanto) e i grafici png in projects/asmile/agents/rapporti/stima_angolo_sterzo_senza_encoder_20261224_*.png

Insiemi di giri (zeri dell'AMT22 per epoca, config/epoche_sterzo_001.json):
  PURO  zero misurato/confermato a mano (epoche 14/12 pomeriggio, 18/12, 21/12 fissato)
  CIRC  zero ricavato dal giroscopio (14/12 sera, 21/12 mattino): l'errore di OFFSET e' ottimistico, il resto vale
  ANOM  23/12 11:24 (AMT22 incoerente per ~30 s): NON entra nelle statistiche d'errore, e' un caso a parte per il rilevatore
Errori sempre leave-one-file-out: la mappa curvatura->gradi di ogni file e' fittata SENZA quel file.
"""
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import carica as C   # noqa: E402
import stima as S    # noqa: E402

RAPP = os.path.abspath(os.path.join(QUI, "..", "..", "agents", "rapporti"))
PFX = os.path.join(RAPP, "stima_angolo_sterzo_senza_encoder_20261224_")
DT = 0.02
TAU = 0.25
VMIN_OSS = 0.3          # sotto questa velocita' RMS (m/s) la stima non esiste
FINECORSA_DEG = 50.7    # |dx_max|,|sx_max| epoca 18-23/12 (9223 -> 6917/11534 passi x 0,02197)
BIN_V = [(0.3, 0.5), (0.5, 1), (1, 2), (2, 4), (4, 9)]
BIN_A = [(0, 10), (10, 20), (20, 30), (30, 40), (40, 60)]


def pct(x, p):
    return float(np.percentile(x, p)) if len(x) else None


def stat(e):
    e = np.asarray(e)
    e = e[np.isfinite(e)]
    if not len(e):
        return {"n": 0, "s": 0.0}
    a = np.abs(e)
    return {"n": int(len(e)), "s": round(len(e) * DT, 1), "med": round(float(np.median(a)), 2), "p95": round(pct(a, 95), 2),
            "p99": round(pct(a, 99), 2), "bias": round(float(np.median(e)), 2)}


def classe(b):
    if b["file"].endswith("38989c8c.csv"):
        return "ANOM"
    if b["epoca"].startswith("14/12 sera") or b["epoca"].startswith("21/12 giro del mattino"):
        return "CIRC"
    return "PURO"


def blocchi_giro():
    out = []
    for b in C.carica(verbose=False):
        v = C.velocita(b["t_ms"], b["enc_wheel_cum"])
        vp = S.velocita_pulita(v)
        if (np.nan_to_num(vp) > 1).sum() < 300 or np.nanmax(b["amt_deg"]) - np.nanmin(b["amt_deg"]) < 10:
            continue
        om, vv = S.preparazione(b, v)
        k, oss, vr = S.kappa(om, vv, tau=TAU, vmin=VMIN_OSS)
        out.append(dict(file=b["file"], epoca=b["epoca"], wall0=b["wall"][0][:19], t_s=b["t_s"], amt=b["amt_deg"], v=vv, k=k, oss=oss,
                        vr=vr, classe=classe(b), cal=b["cal"]))
    return out


# ---------------------------------------------------------------- mappa curvatura -> gradi di colonna (leave-one-file-out)
def pesi_angolo(a):
    ed = [0, 5, 10, 20, 30, 40, 70]
    w = np.ones(len(a))
    for lo, hi in zip(ed[:-1], ed[1:]):
        m = (np.abs(a) >= lo) & (np.abs(a) < hi)
        if m.sum():
            w[m] = 1.0 / m.sum()
    return w / w.mean()


def fit_mappa(X, Y, tipo):
    if tipo == "lin":
        return np.array([(X * Y).sum() / (X * X).sum(), 0.0])
    A = np.c_[X, X ** 3]
    w = np.ones(len(X)) if tipo == "cub" else pesi_angolo(Y)
    sw = np.sqrt(w)
    return np.linalg.lstsq(A * sw[:, None], Y * sw, rcond=None)[0]


def applica(c, k):
    return c[0] * k + c[1] * k ** 3


def campioni_fit(b):
    m = b["oss"] & (b["vr"] >= 1.0) & np.isfinite(b["amt"]) & np.isfinite(b["k"])
    return b["k"][m], b["amt"][m]


def lofo(bl, tipo):
    files = sorted({b["file"] for b in bl if b["classe"] != "ANOM"})
    res = {}
    for f in files:
        X = np.concatenate([campioni_fit(b)[0] for b in bl if b["file"] != f and b["classe"] != "ANOM"])
        Y = np.concatenate([campioni_fit(b)[1] for b in bl if b["file"] != f and b["classe"] != "ANOM"])
        res[f] = fit_mappa(X, Y, tipo)
    X = np.concatenate([campioni_fit(b)[0] for b in bl if b["classe"] != "ANOM"])
    Y = np.concatenate([campioni_fit(b)[1] for b in bl if b["classe"] != "ANOM"])
    res["_tutti"] = fit_mappa(X, Y, tipo)
    return res


def scegli_mappa(bl):
    conf = {}
    for tipo in ("lin", "cub", "cubw"):
        c = lofo(bl, tipo)
        sf = []   # shortfall a |amt|>=30
        err = []
        for b in bl:
            if b["classe"] == "ANOM":
                continue
            est = applica(c[b["file"]], b["k"])
            m = b["oss"] & (b["vr"] >= 1.0) & np.isfinite(b["amt"])
            err.append(est[m] - b["amt"][m])
            g = m & (np.abs(b["amt"]) >= 30)
            sf.append(np.abs(b["amt"][g]) - np.sign(b["amt"][g]) * est[g])
        err = np.concatenate(err)
        sf = np.concatenate(sf)
        conf[tipo] = {"coef_tutti": [round(float(x), 2) for x in c["_tutti"]], "med": round(float(np.median(np.abs(err))), 2),
                      "p95": round(pct(np.abs(err), 95), 2), "shortfall_ge30_med": round(float(np.median(sf)), 2),
                      "shortfall_ge30_p95": round(pct(sf, 95), 2), "shortfall_ge30_n": int(len(sf)), "_c": c}
    # scelta: minore shortfall p95 a grande angolo (e' il lato pericoloso); a parita' (<0,5 gradi) il piu' semplice
    ordine = sorted(conf, key=lambda t: conf[t]["shortfall_ge30_p95"])
    best = ordine[0]
    if conf["lin"]["shortfall_ge30_p95"] - conf[best]["shortfall_ge30_p95"] < 0.5:
        best = "lin"
    return best, conf


def stima_lofo(b, c):
    return applica(c[b["file"]] if b["file"] in c else c["_tutti"], b["k"])


def ritardato(x, n):
    """x ritardato di n campioni (valore di n campioni fa)."""
    if n <= 0:
        return x
    y = np.empty_like(x)
    y[:n] = x[0]
    y[n:] = x[:-n]
    return y


# ---------------------------------------------------------------- rilevatore di AMT22 incoerente
def alarm_stream(d, w, T, X, dmin=0.5):
    num, den = S.ewma(d, w, T)
    with np.errstate(invalid="ignore", divide="ignore"):
        ed = num / den
    return (den > dmin) & (np.abs(ed) > X), ed


def episodi(al, gap_s=10.0):
    idx = np.where(al)[0]
    if not len(idx):
        return 0
    return int(1 + (np.diff(idx) > gap_s / DT).sum())


def main():
    os.makedirs(RAPP, exist_ok=True)
    R = {}
    bl = blocchi_giro()
    R["blocchi"] = [{"file": b["file"][-30:], "epoca": b["epoca"][:40], "wall0": b["wall0"], "classe": b["classe"],
                     "s": round(len(b["t_s"]) * DT, 0)} for b in bl]
    best, conf = scegli_mappa(bl)
    c = conf[best]["_c"]
    R["mappa"] = {"scelta": best, **{t: {k: v for k, v in conf[t].items() if k != "_c"} for t in conf}}
    print("mappa scelta:", best, R["mappa"])
    for b in bl:
        b["est"] = stima_lofo(b, c)

    # lag migliore sul PURO
    lagbest = None
    for n in range(0, 26):
        e = []
        for b in bl:
            if b["classe"] != "PURO":
                continue
            m = b["oss"] & (b["vr"] >= 1.0) & np.isfinite(b["amt"])
            e.append(np.abs(b["est"] - ritardato(b["amt"], n))[m])
        s = float(np.median(np.concatenate(e)))
        if lagbest is None or s < lagbest[0]:
            lagbest = (s, n)
    R["lag_ms"] = lagbest[1] * 20
    n_lag = lagbest[1]
    print("lag ms", R["lag_ms"])

    # ------------------------------------------------ errori per fascia di velocita' e angolo
    ins = {"PURO": [b for b in bl if b["classe"] == "PURO"], "CIRC": [b for b in bl if b["classe"] == "CIRC"]}
    ins["TUTTI"] = ins["PURO"] + ins["CIRC"]
    R["errori"] = {}
    for nome, lst in ins.items():
        r = {"per_v": {}, "per_angolo": {}, "per_v_allineato": {}}
        for lo, hi in BIN_V + [(0.3, 1)]:
            e, ea = [], []
            for b in lst:
                m = b["oss"] & (b["v"] >= lo) & (b["v"] < hi) & np.isfinite(b["amt"])
                e.append((b["est"] - b["amt"])[m])
                ea.append((b["est"] - ritardato(b["amt"], n_lag))[m])
            r["per_v"][f"{lo}-{hi}"] = stat(np.concatenate(e))
            r["per_v_allineato"][f"{lo}-{hi}"] = stat(np.concatenate(ea))
        for lo, hi in BIN_A:
            e = []
            for b in lst:
                m = b["oss"] & (b["vr"] >= 1.0) & (np.abs(b["amt"]) >= lo) & (np.abs(b["amt"]) < hi)
                e.append((b["est"] - b["amt"])[m])
            r["per_angolo"][f"{lo}-{hi}"] = stat(np.concatenate(e))
        e_all = np.concatenate([(b["est"] - b["amt"])[b["oss"] & (b["vr"] >= 1.0) & np.isfinite(b["amt"])] for b in lst])
        r["tutto_v_ge1"] = stat(e_all)
        R["errori"][nome] = r

    # ------------------------------------------------ non osservabile: quanto tempo, dove (angoli grandi)
    obs = {}
    for lo, hi in BIN_A:
        tot = noo = 0
        for b in ins["TUTTI"]:
            m = np.isfinite(b["amt"]) & (np.abs(b["amt"]) >= lo) & (np.abs(b["amt"]) < hi)
            tot += int(m.sum())
            noo += int((m & ~(b["oss"] & (b["vr"] >= 1.0))).sum())
        obs[f"{lo}-{hi}"] = {"s": round(tot * DT, 0), "quota_non_osservabile_v<1": round(noo / max(tot, 1), 3)}
    R["non_osservabile"] = obs

    # ------------------------------------------------ margine ai finecorsa (shortfall = |vero| - stima nella direzione vera)
    mg = {}
    for nome_ins in ("TUTTI", "PURO"):
        for soglia in (30, 40):
            for lo, hi in [(0.3, 1), (1, 2), (2, 9), (1, 9), (0.3, 9)]:
                s = []
                for b in ins[nome_ins]:
                    m = b["oss"] & (b["v"] >= lo) & (b["v"] < hi) & (np.abs(b["amt"]) >= soglia)
                    s.append((np.abs(b["amt"]) - np.sign(b["amt"]) * b["est"])[m])
                s = np.concatenate(s)
                mg[f"{nome_ins}_v{lo}-{hi}_ang>={soglia}"] = {"n": int(len(s)), "s": round(len(s) * DT, 1),
                    "p50": None if not len(s) else round(float(np.median(s)), 2), "p95": None if not len(s) else round(pct(s, 95), 2),
                    "p99": None if not len(s) else round(pct(s, 99), 2), "max": None if not len(s) else round(float(s.max()), 2)}
    R["margine_finecorsa"] = mg
    # tutto-angolo ma allineato nel tempo (stima confrontata con l'angolo di 200 ms prima: errore "statico")
    # hold dell'ultima stima valida
    age_edges = [(0, 1), (1, 3), (3, 10), (10, 30), (30, 1e9)]
    hold = {f"{a}-{b_}": [] for a, b_ in age_edges}
    hold_ge30 = {f"{a}-{b_}": [] for a, b_ in age_edges}
    for b in ins["TUTTI"]:
        ok = b["oss"] & (b["vr"] >= 1.0)
        idx = np.where(ok, np.arange(len(ok)), -1)
        np.maximum.accumulate(idx, out=idx)
        has = idx >= 0
        age = np.where(has, (np.arange(len(ok)) - idx) * DT, np.inf)
        eh = np.where(has, b["est"][np.maximum(idx, 0)], np.nan)
        s = np.abs(b["amt"]) - np.sign(b["amt"]) * eh
        for a, b_ in age_edges:
            m = has & (age >= a) & (age < b_) & np.isfinite(s) & ~ok
            hold[f"{a}-{b_}"].append(s[m])
            hold_ge30[f"{a}-{b_}"].append(s[m & (np.abs(b["amt"]) >= 30)])
    R["hold_ultima_stima"] = {k: {"tutti": {"n": int(sum(len(x) for x in v)), "p50": None, "p95": None, "p99": None, "max": None},
                                  "ang>=30": None} for k, v in hold.items()}
    for k in hold:
        for key, src in (("tutti", hold), ("ang>=30", hold_ge30)):
            x = np.concatenate(src[k]) if len(src[k]) else np.array([])
            x = x[np.isfinite(x)]
            R["hold_ultima_stima"][k][key] = {"n": int(len(x)), "p50": None if not len(x) else round(float(np.median(x)), 1),
                                               "p95": None if not len(x) else round(pct(x, 95), 1),
                                               "p99": None if not len(x) else round(pct(x, 99), 1),
                                               "max": None if not len(x) else round(float(x.max()), 1)}
    # velocita' di sterzata (AMT22) per sapere quanto puo' cambiare l'angolo mentre la stima e' cieca
    rate = []
    for b in ins["TUTTI"]:
        a = b["amt"]
        d = np.abs(a[10:] - a[:-10]) / (10 * DT)
        rate.append(d[np.isfinite(d)])
    rate = np.concatenate(rate)
    R["velocita_sterzata_deg_s"] = {"p50": round(float(np.median(rate)), 1), "p95": round(pct(rate, 95), 1), "p99": round(pct(rate, 99), 1),
                                     "max": round(float(rate.max()), 1)}

    # ------------------------------------------------ rilevatore di incoerenza
    VDET = 1.0
    griglia = {}
    for T in (1.0, 2.0, 4.0):
        for X in (8, 10, 15, 20, 30):
            r = {}
            for nome in ("PURO", "CIRC"):
                nal = 0
                ore = 0.0
                for b in ins[nome]:
                    w = (b["oss"] & (b["vr"] >= VDET) & np.isfinite(b["amt"])).astype(float)
                    d = np.where(w > 0, b["amt"] - b["est"], 0.0)
                    al, _ = alarm_stream(d, w, T, X)
                    nal += episodi(al & (w > 0) | al)
                    ore += w.sum() * DT / 3600
                r[nome] = {"allarmi": nal, "ore_osservabili": round(ore, 3), "per_ora": None if ore == 0 else round(nal / ore, 1)}
            griglia[f"T{T}_X{X}"] = r
    R["falsi_allarmi"] = griglia
    # iniezione di slittamenti sintetici (gradini di offset sull'AMT22)
    rng = np.random.default_rng(1)
    S_LIST = [5, 10, 15, 20, 30, 45, 60, 90]
    inj = {}
    for T in (1.0, 2.0, 4.0):
        for X in (10, 15, 20):
            res = {s: {"n": 0, "det5": 0, "det10": 0, "det20": 0, "ritardi": []} for s in S_LIST}
            for b in ins["TUTTI"]:
                w = (b["oss"] & (b["vr"] >= VDET) & np.isfinite(b["amt"])).astype(float)
                d0 = np.where(w > 0, b["amt"] - b["est"], 0.0)
                nb = len(w)
                for i0 in range(int(30 / DT), nb - int(40 / DT), int(45 / DT)):
                    win = slice(i0, i0 + int(40 / DT))
                    ww = w[win]
                    if ww.sum() * DT < 20:        # almeno 20 s osservabili dopo lo slittamento, se no non c'e' modo di vederlo
                        continue
                    for s in S_LIST:
                        d = d0[win] + s * (ww > 0)
                        al, _ = alarm_stream(d, ww, T, X)
                        base, _ = alarm_stream(d0[win], ww, T, X)
                        if base[:5].any():
                            continue
                        r = res[s]
                        r["n"] += 1
                        if al.any():
                            j = int(np.argmax(al))
                            to = ww[:j + 1].sum() * DT
                            r["ritardi"].append(to)
                            r["det5"] += to <= 5
                            r["det10"] += to <= 10
                            r["det20"] += to <= 20
            inj[f"T{T}_X{X}"] = {str(s): {"n": r["n"], "det_5s": round(r["det5"] / max(r["n"], 1), 3),
                                          "det_10s": round(r["det10"] / max(r["n"], 1), 3), "det_20s": round(r["det20"] / max(r["n"], 1), 3),
                                          "ritardo_med_s": None if not r["ritardi"] else round(float(np.median(r["ritardi"])), 2),
                                          "ritardo_p95_s": None if not r["ritardi"] else round(pct(r["ritardi"], 95), 2)} for s, r in res.items()}
    R["iniezione"] = inj

    # ------------------------------------------------ casi veri di AMT22 incoerente (23/12)
    caso = casi_2312(bl, c)
    R["casi_2312"] = caso["R"]

    json.dump(R, open(os.path.join(QUI, "risultati.json"), "w"), indent=1, default=float)
    grafici(bl, ins, R, c, best, caso)
    print("fatto")


def casi_2312(bl, c):
    """(1) 23/12 11:24 (ANOM) e (2) pomeriggio dopo lo slittamento, con lo zero dell'epoca 21/12 (l'epoca vera non esiste)."""
    import glob
    import sterzo_calib as SC
    out = {"R": {}, "serie": {}}
    ep = [e for e in SC.epoche()["epoche"] if e["nome"].startswith("21/12 encoder sterzo e motore fissati")][0]
    cal = SC.calib_da_epoca(SC._completa(SC.epoche(), ep, "asmile-001"))
    VDET = 1.0
    T, X = 2.0, 15

    def corri(nome, amt, k, vr, v, oss, t):
        est = applica(c["_tutti"], k)
        w = (oss & (vr >= VDET) & np.isfinite(amt)).astype(float)
        d = np.where(w > 0, amt - est, 0.0)
        al, ed = alarm_stream(d, w, T, X)
        mov = np.where(w > 0)[0]
        r = {"s_osservabili": round(float(w.sum() * DT), 1)}
        if len(mov):
            r["primo_moto_s"] = round(float(t[mov[0]]), 1)
            if al.any():
                j = int(np.argmax(al))
                r["primo_allarme_s"] = round(float(t[j]), 1)
                r["ritardo_dal_moto_s"] = round(float(t[j] - t[mov[0]]), 1)
                r["ritardo_osservabile_s"] = round(float(w[:j + 1].sum() * DT), 1)
            r["differenza_mediana_gradi"] = round(float(np.median(d[w > 0])), 1)
        out["R"][nome] = r
        out["serie"][nome] = dict(t=t, amt=amt, est=est, w=w, ed=ed)

    for b in bl:
        if b["classe"] == "ANOM":
            corri("23/12 11:24 giro", b["amt"], b["k"], b["vr"], b["v"], b["oss"], b["t_s"])
    for n in ("161238", "163339"):
        f = glob.glob(C.RADICE + f"/_sensors/sensors/sensors_20261223_{n}.csv")[0]
        d = C.leggi(f)
        v = C.velocita(d["t_ms"], d["enc_wheel_cum"])
        om, vv = S.preparazione(d, v)
        k, oss, vr = S.kappa(om, vv, tau=TAU, vmin=VMIN_OSS)
        raw = d["enc_steer_raw"]
        amt = np.full(len(raw), np.nan)
        ok = np.isfinite(raw)
        amt[ok] = SC.gradi(raw[ok].astype(np.int64), cal)
        corri(f"23/12 file {n} (zero 21/12)", amt, k, vr, vv, oss, (d["t_ms"] - d["t_ms"][0]) / 1000.0)
    return out


def grafici(bl, ins, R, c, best, caso):
    # 1. errore per fascia di velocita' e angolo
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for a, chiave, tit in ((ax[0], "per_v", "fascia di velocita' (m/s)"), (ax[1], "per_angolo", "fascia |angolo AMT22| (gradi), v>=1")):
        d = R["errori"]["TUTTI"][chiave]
        ks = [k for k in d if d[k]["n"]]
        x = np.arange(len(ks))
        for off, key, col in ((-0.27, "med", "tab:green"), (0, "p95", "tab:orange"), (0.27, "p99", "tab:red")):
            a.bar(x + off, [d[k][key] for k in ks], 0.27, label=key, color=col)
        a.set_xticks(x)
        a.set_xticklabels([f"{k}\nn={d[k]['n']}" for k in ks], fontsize=8)
        a.set_ylabel("|stima - AMT22| (gradi)")
        a.set_title(tit)
        a.legend()
    fig.suptitle("Errore della stima IMU+ruota (leave-one-file-out), PURO+CIRC")
    fig.tight_layout()
    fig.savefig(PFX + "errore_fasce.png", dpi=110)
    plt.close(fig)
    # 2. stima vs AMT22 (scatter) + serie
    fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
    X = np.concatenate([b["amt"][b["oss"] & (b["vr"] >= 1.0)][::10] for b in ins["TUTTI"]])
    Y = np.concatenate([b["est"][b["oss"] & (b["vr"] >= 1.0)][::10] for b in ins["TUTTI"]])
    ax[0].scatter(X, Y, s=2, alpha=0.2)
    ax[0].plot([-55, 55], [-55, 55], "k--", lw=1)
    for sgn in (-1, 1):
        ax[0].axvline(sgn * FINECORSA_DEG, color="r", lw=0.8)
    ax[0].set_xlabel("AMT22 (gradi manubrio, + destra)")
    ax[0].set_ylabel("stima IMU+ruota (gradi)")
    ax[0].set_title("v>=1 m/s, rosso = finecorsa +-50,7")
    b = [x for x in ins["PURO"] if x["file"].endswith("6824f070.csv")][0]
    i0 = int(np.argmax(np.convolve((b["vr"] > 1.5).astype(float), np.ones(500), "same") > 400))
    sl = slice(max(i0 - 500, 0), i0 + 2000)
    ax[1].plot(b["t_s"][sl], b["amt"][sl], label="AMT22")
    ax[1].plot(b["t_s"][sl], np.where(b["oss"][sl], b["est"][sl], np.nan), label="stima (causale)")
    ax[1].set_xlabel("t (s)")
    ax[1].set_ylabel("gradi")
    ax[1].legend()
    ax[1].set_title("tratto del giro 21/12 (zero fissato)")
    fig.tight_layout()
    fig.savefig(PFX + "stima_vs_amt.png", dpi=110)
    plt.close(fig)
    # 3. shortfall ai finecorsa e hold
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    mg = R["margine_finecorsa"]
    ks = [k for k in mg if mg[k]["n"] and k.startswith("TUTTI") and k.endswith(">=30")]
    x = np.arange(len(ks))
    for off, key, col in ((-0.27, "p50", "tab:green"), (0, "p95", "tab:orange"), (0.27, "p99", "tab:red")):
        ax[0].bar(x + off, [mg[k][key] for k in ks], 0.27, label=key, color=col)
    ax[0].set_xticks(x)
    ax[0].set_xticklabels([f"{k}\nn={mg[k]['n']}" for k in ks], fontsize=7)
    ax[0].set_title("quanto il vero supera la stima, |angolo|>=30 (gradi)")
    ax[0].legend()
    h = R["hold_ultima_stima"]
    ks = [k for k in h if h[k]["tutti"]["n"]]
    x = np.arange(len(ks))
    for off, key, col in ((-0.27, "p50", "tab:green"), (0, "p95", "tab:orange"), (0.27, "p99", "tab:red")):
        ax[1].bar(x + off, [h[k]["tutti"][key] for k in ks], 0.27, label=key, color=col)
    ax[1].set_xticks(x)
    ax[1].set_xticklabels([f"{k} s\nn={h[k]['tutti']['n']}" for k in ks], fontsize=8)
    ax[1].set_title("a stima cieca: |vero| - ultima stima, per eta' (gradi)")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(PFX + "margine_finecorsa.png", dpi=110)
    plt.close(fig)
    # 4. rilevatore
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for key, col in (("T2.0_X10", "tab:blue"), ("T2.0_X15", "tab:orange"), ("T2.0_X20", "tab:green"), ("T4.0_X15", "tab:red")):
        d = R["iniezione"][key]
        ax[0].plot([int(s) for s in d], [d[s]["det_10s"] for s in d], "o-", label=key, color=col)
    ax[0].set_xlabel("slittamento iniettato (gradi)")
    ax[0].set_ylabel("rilevato entro 10 s di moto")
    ax[0].legend()
    ax[0].set_title("rilevamento di un offset improvviso")
    for nome, s in caso["serie"].items():
        m = s["w"] > 0
        ax[1].plot(s["t"][m], s["amt"][m] - s["est"][m], ".", ms=1, label=nome)
    ax[1].axhline(15, color="r", lw=0.8)
    ax[1].axhline(-15, color="r", lw=0.8)
    ax[1].set_xlabel("t nel file (s)")
    ax[1].set_ylabel("AMT22 - stima (gradi)")
    ax[1].legend(fontsize=7)
    ax[1].set_title("23/12: casi veri (rosso = soglia 15)")
    fig.tight_layout()
    fig.savefig(PFX + "rilevatore.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
