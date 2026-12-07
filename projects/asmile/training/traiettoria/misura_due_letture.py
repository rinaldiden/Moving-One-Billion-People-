#!/usr/bin/env python3
"""misura_due_letture.py — misura del corridoio "due letture" (corridoio_due_letture.py) contro il corridoio di oggi
(pi/autonomous/corridoio.py) su TUTTI i giri #001 con sensori dell'epoca sterzo 13/11-04/12 (centro 4112), held-out per file.
07/12: ogni file usa la calib sterzo della SUA epoca (D["cal"] da prove_corridoio.carica, config/epoche_sterzo_001.json).

Verita' = percorso poi fatto (ruota + giroscopio, training/traiettoria/prove_corridoio.py vero()), come etichette_percorso.py
e maestro_video.py. Campioni ogni 0,2 s con ruota >= 0,8 m/s (come tempo_v5). Errore laterale a 5 e 10 m, posizione fra 1/2/3 s
(sul percorso previsto a velocita' costante, come il prior di tempo_v5), per situazione: dritto / curva / entrata / uscita.
Taratura (rapporto ruota/colonna, t_clotoide, L) SOLO sui file che non sono la prova (03/12 pomeriggio, sensors_20261203_165633).
La prova 171330+173452 si misura anche sugli STESSI fotogrammi di risultati_tempo_v5.json (attuale 42,1 cm / v5 32,1 cm a 10 m).
Visione (variante d): legge asmile-loggers/_corridoio_realtime/vo_<sessione>.csv scritto da vo_due_fotogrammi.py, se c'e'.

Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/misura_due_letture.py [--veloce] [--json out.json]
"""
import argparse, csv, json, math, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import prove_corridoio as PC                                # noqa: E402
from corridoio_due_letture import CorridoioDueLetture, PARAMETRI   # noqa: E402

MV = os.path.join(ASM, "asmile-loggers", "_maestro_video")
OUTD = os.path.join(ASM, "asmile-loggers", "_corridoio_realtime")
PROVA_FILE = "sensors_20261203_165633.csv"
PROVA_SESS = ["session_20261203_171330", "session_20261203_173452"]
IZ5, IZ10 = int(np.argmin(abs(PC.ZG - 5))), int(np.argmin(abs(PC.ZG - 10)))
HS = (1.0, 2.0, 3.0)
SIT = ("dritto", "curva", "entrata", "uscita", "misto")


def file_giri():
    vis, out = set(), []
    for r in csv.DictReader(open(os.path.join(ASM, "training", "set_manovre", "file_sensori_001.csv"))):
        if r["esito"] != "ok" or not r["centro"].startswith("4112") or float(r["metri_moto"] or 0) < 100 or r["inizio"] in vis:
            continue
        vis.add(r["inizio"]); out.append(os.path.join(ASM, r["file"]))
    return out


# ------------------------------------------------------------------------------------------------ verita' e situazioni
def campioni(D, passo=0.2, vmin=0.8, coda=6.0):
    t = D["t"]; out, last = [], -1e9
    for i in np.where((D["v"] >= vmin) & (t < t[-1] - coda) & (t > t[0] + 3))[0]:
        if t[i] - last >= passo - 1e-6:
            out.append(i); last = t[i]
    return np.array(out, int)


def verita(D, idx):
    X = np.array([PC.vero(D, i) for i in idx])
    P = np.full((len(idx), len(HS), 2), np.nan)
    for r, i in enumerate(idx):
        p0 = D["psi"][i]
        for q, h in enumerate(HS):
            j = int(np.searchsorted(D["t"], D["t"][i] + h))
            if j < len(D["t"]):
                dz, dx = D["pz"][j] - D["pz"][i], D["px"][j] - D["px"][i]
                P[r, q] = (-dz * np.sin(p0) + dx * np.cos(p0), dz * np.cos(p0) + dx * np.sin(p0))
    return X, P


def situazioni(D, idx, soglia=0.04):
    """dalla verita': k adesso = variazione di rotta su +-0,5 m, k avanti = rotta fra 2 e 10 m (1/m)."""
    s, psi = D["s"], D["psi"]
    def psi_s(q): return np.interp(q, s, psi)
    out = []
    for i in idx:
        s0 = s[i]
        kn = (psi_s(s0 + 0.5) - psi_s(s0 - 0.5)) / 1.0
        kf = (psi_s(s0 + 10) - psi_s(s0 + 2)) / 8.0
        a, b = abs(kn), abs(kf)
        if a < 0.03 and b < 0.03 and abs(psi_s(s0 + 15) - psi_s(s0)) < 0.25:
            out.append("dritto")
        elif b - a > soglia or (kn * kf < 0 and b > soglia):
            out.append("entrata")
        elif a - b > soglia:
            out.append("uscita")
        elif a >= soglia:
            out.append("curva")
        else:
            out.append("misto")
    return np.array(out)


# ------------------------------------------------------------------------------------------------ previsori
def percorsi_da_k(k0, dk, sc, L, kmax=0.45, smax=20.0, ds=0.1):
    """batch: k(s) = k0 + dk*min(s,sc), poi decadimento L. -> (z, x, s) [N, M]."""
    s = np.arange(int(smax / ds) + 2) * ds; sm = s[:-1] + ds / 2
    k = k0[:, None] + dk[:, None] * np.minimum(sm[None, :], sc[:, None])
    if np.isfinite(L):
        k = k * np.exp(-np.maximum(sm[None, :] - sc[:, None], 0) / L)
    k = np.clip(k, -kmax, kmax)
    psi = np.concatenate([np.zeros((len(k0), 1)), np.cumsum(k, 1) * ds], 1)
    pm = psi[:, :-1] + 0.5 * np.diff(psi, axis=1)
    z = np.concatenate([np.zeros((len(k0), 1)), np.cumsum(np.cos(pm), 1) * ds], 1)
    x = np.concatenate([np.zeros((len(k0), 1)), np.cumsum(np.sin(pm), 1) * ds], 1)
    return z, x, s


def previsione(k0, dk, v, sc, L):
    z, x, s = percorsi_da_k(k0, dk, sc, L)
    X = np.empty((len(k0), len(PC.ZG)))
    for r in range(len(k0)):                     # come vero(): z resa crescente; se il percorso si chiude prima, x dell'ultimo punto
        zm = np.maximum.accumulate(z[r]); keep = np.concatenate([[True], np.diff(zm) > 1e-6])
        X[r] = np.interp(PC.ZG, zm[keep], x[r][keep])
    P = np.zeros((len(k0), len(HS), 2))
    for q, h in enumerate(HS):
        sh = v * h
        P[:, q, 0] = [np.interp(sh[r], s, x[r]) for r in range(len(k0))]
        P[:, q, 1] = [np.interp(sh[r], s, z[r]) for r in range(len(k0))]
    return X, P


def corri(D, par, idx, vis=None):
    """fa girare CorridoioDueLetture su tutte le righe, salva lo stato ai campioni idx. vis = (t_s, yaw_dps, peso) ordinati."""
    c = CorridoioDueLetture(D["cal"], params=par); t, st, cum, gz = D["t"], D["st"], D["cum"], D["gz"]
    want = np.zeros(len(t), bool); want[idx] = True
    K0, DK, V, OFF = [], [], [], []; jv = 0; nv = 0 if vis is None else len(vis[0])
    for i in range(len(t)):
        while jv < nv and vis[0][jv] <= t[i]:
            c.visione(vis[0][jv], vis[1][jv], vis[2][jv]); jv += 1
        c.update(t[i], st[i], cum[i], gz[i])
        if want[i]:
            K0.append(c.k0); DK.append(c.dk); V.append(c.v); OFF.append(c.offset_deg)
    return np.array(K0), np.array(DK), np.array(V), np.array(OFF)


def vis_sessioni(D):
    """unisce i vo_<sessione>.csv che cadono nel tempo del file sensori: (t_s, yaw_dps, peso)."""
    import glob
    T, Y, W = [], [], []
    for f in sorted(glob.glob(os.path.join(OUTD, "vo_*.csv"))):
        for r in csv.DictReader(open(f)):
            ts = int(r["t_ms"]) / 1000
            if D["t"][0] <= ts <= D["t"][-1] and r["yaw_dps"] != "":
                T.append(ts); Y.append(float(r["yaw_dps"])); W.append(float(r["peso"]))
    if not T:
        return None
    o = np.argsort(T)
    return np.array(T)[o], np.array(Y)[o], np.array(W)[o]


# ------------------------------------------------------------------------------------------------ errori
def errori(X, P, Xv, Pv, m=None):
    m = np.ones(len(X), bool) if m is None else m
    out = {}
    for nome, iz in (("5m", IZ5), ("10m", IZ10)):
        ok = m & np.isfinite(Xv[:, iz]) & np.isfinite(X[:, iz]); e = np.abs(X[ok, iz] - Xv[ok, iz]) * 100
        out[f"lat_{nome}_cm"] = [round(float(np.median(e)), 1), round(float(np.percentile(e, 90)), 1), int(ok.sum())] if ok.sum() else None
    for q, h in enumerate(HS):
        ok = m & np.isfinite(Pv[:, q, 0]); e = np.hypot(*(P[ok, q] - Pv[ok, q]).T); el = np.abs(P[ok, q, 0] - Pv[ok, q, 0])
        out[f"pos_{h:g}s_m"] = [round(float(np.median(e)), 2), round(float(np.percentile(e, 90)), 2), round(float(np.median(el)), 2),
                                round(float(np.percentile(el, 90)), 2), int(ok.sum())] if ok.sum() else None
    return out


def varianti(rapporto, tcl, L, sig_st):
    base = dict(rapporto_ruota_colonna=rapporto, sigma_k_sterzo=sig_st, t_clotoide_s=tcl)
    inf = float("inf")
    return {
        "a_imu_2righe_20ms": dict(base, fonte="imu", clotoide=False, finestra_s=0.02, L_decadimento_m=inf),
        "a_imu_80ms": dict(base, fonte="imu", clotoide=False, finestra_s=0.08, L_decadimento_m=inf),
        "b_sterzo_80ms": dict(base, fonte="sterzo", clotoide=False, finestra_s=0.08, L_decadimento_m=inf),
        "b_sterzo_lean_80ms": dict(base, fonte="sterzo", clotoide=False, finestra_s=0.08, L_decadimento_m=inf, lean=True),
        "c_clotoide_sterzo_80ms": dict(base, fonte="sterzo", clotoide=True, finestra_s=0.08, L_decadimento_m=inf),
        "e_fusa_arco_80ms": dict(base, fonte="fusa", clotoide=False, finestra_s=0.08, L_decadimento_m=inf),
        "e_fusa_clotoide_80ms": dict(base, fonte="fusa", clotoide=True, finestra_s=0.08, L_decadimento_m=inf),
        "e_fusa_clotoide_20ms": dict(base, fonte="fusa", clotoide=True, finestra_s=0.02, L_decadimento_m=inf),
        "eL_fusa_clotoide_L_80ms": dict(base, fonte="fusa", clotoide=True, finestra_s=0.08, L_decadimento_m=L),
        "eL_fusa_arco_L_80ms": dict(base, fonte="fusa", clotoide=False, finestra_s=0.08, L_decadimento_m=L),
    }


def prepara_file(f):
    D = PC.prepara(PC.carica(f)); idx = campioni(D)
    Xv, Pv = verita(D, idx)
    return dict(D=D, idx=idx, Xv=Xv, Pv=Pv, sit=situazioni(D, idx), f=os.path.basename(f))


def valuta_file(F, par):
    D, idx = F["D"], F["idx"]
    k0, dk, v, off = corri(D, par, idx, F.get("vis") if par.get("_vis") else None)
    sc = np.maximum(v, 0.5) * par.get("t_clotoide_s", PARAMETRI["t_clotoide_s"])
    X, P = previsione(k0, dk, v, sc, par.get("L_decadimento_m", float("inf")))
    return X, P, off


def attuale_file(F):
    D, idx = F["D"], F["idx"]
    if "_K" not in D:
        D["_K"] = PC.k_attuale(D)
    k = D["_K"][idx]; v = D["v"][idx]
    X, P = previsione(k, np.zeros_like(k), v, np.zeros_like(k), 2.5)
    return X, P


def taratura(train):
    """rapporto ruota/colonna: k_imu ~ tan(r*deg)/passo in moto (v>1.5, |deg|<25); poi griglia t_clotoide x L x sigma_sterzo."""
    A, B = [], []
    for F in train:
        D = F["D"]; m = (D["v"] > 1.5) & (np.abs(D["deg"]) < 25)
        kim = np.radians(D["yaw"][m]) / D["v"][m]
        A.append(D["deg"][m]); B.append(kim)
    A, B = np.concatenate(A), np.concatenate(B)
    rs = np.arange(0.40, 0.80, 0.01)
    err = [np.median(np.abs(np.tan(np.radians(r * A)) / 1.15 - B)) for r in rs]
    r_best = float(rs[int(np.argmin(err))])
    return r_best, dict(zip([f"{r:.2f}" for r in rs], [round(float(e), 4) for e in err]))


def punteggio(res):
    return res["lat_5m_cm"][0] + res["lat_10m_cm"][0] * 0.5 + res["lat_10m_cm"][1] * 0.05


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--json", default=os.path.join(HERE, "risultati_due_letture.json"))
    ap.add_argument("--veloce", action="store_true", help="griglia ridotta"); a = ap.parse_args()
    t0 = time.time(); files = file_giri()
    print(f"{len(files)} file #001 con sensori (centro 4112, >=100 m in moto)", flush=True)
    FF = []
    for f in files:
        F = prepara_file(f); F["vis"] = vis_sessioni(F["D"]); FF.append(F)
        print(f"  {F['f']}: {len(F['idx'])} campioni, visione {0 if F['vis'] is None else len(F['vis'][0])} coppie", flush=True)
    train = [F for F in FF if F["f"] != PROVA_FILE]; prova = [F for F in FF if F["f"] == PROVA_FILE]
    r_best, curva_r = taratura(train)
    print(f"rapporto ruota/colonna dai dati (train): {r_best:.2f} (config 0.55)", flush=True)
    # griglia sui file di train (fusa + clotoide)
    grid = []
    tcls = (0.0, 0.3, 0.6) if a.veloce else (0.0, 0.15, 0.3, 0.6, 1.0)
    Ls = (float("inf"), 2.5, 4.0) if a.veloce else (float("inf"), 1.5, 2.0, 2.5, 3.0, 4.0, 6.0)
    sigs = (0.03,) if a.veloce else (0.015, 0.03, 0.06)
    cache_tr = [dict(Xv=F["Xv"], Pv=F["Pv"]) for F in train]
    for sg in sigs:
        par0 = dict(PARAMETRI, rapporto_ruota_colonna=r_best, sigma_k_sterzo=sg, fonte="fusa", clotoide=True, finestra_s=0.08)
        st = [corri(F["D"], par0, F["idx"]) for F in train]
        for tcl in tcls:
            for L in Ls:
                Xs, Ps = [], []
                for F, (k0, dk, v, _) in zip(train, st):
                    X, P = previsione(k0, dk * (tcl > 0), v, np.maximum(v, 0.5) * tcl, L); Xs.append(X); Ps.append(P)
                res = errori(np.concatenate(Xs), np.concatenate(Ps), np.concatenate([c["Xv"] for c in cache_tr]),
                             np.concatenate([c["Pv"] for c in cache_tr]))
                grid.append(dict(sigma_k_sterzo=sg, t_clotoide_s=tcl, L=L, punteggio=round(punteggio(res), 2), **res))
                print(f"  griglia sigma {sg} tcl {tcl} L {L}: 5m {res['lat_5m_cm']} 10m {res['lat_10m_cm']}", flush=True)
    best = min(grid, key=lambda g: g["punteggio"])
    tcl, L, sg = best["t_clotoide_s"], best["L"], best["sigma_k_sterzo"]
    print(f"scelta dalla taratura: sigma {sg}, t_clotoide {tcl}, L {L}", flush=True)
    V = varianti(r_best, max(tcl, 0.3), L if np.isfinite(L) else 2.5, sg)
    if tcl == 0:
        V["eL_fusa_clotoide_L_80ms"]["t_clotoide_s"] = 0.3      # la griglia preferisce l'arco: la clotoide resta come confronto
    V["e25_fusa_arco_L2.5_80ms (stesso prior di oggi)"] = dict(V["eL_fusa_arco_L_80ms"], L_decadimento_m=2.5)
    V["eL_fusa_clotoide_L_80ms_config055"] = dict(V["eL_fusa_clotoide_L_80ms"], rapporto_ruota_colonna=0.55)
    if any(F["vis"] is not None for F in FF):
        V["d_visione_fusa_clotoide_L_80ms"] = dict(V["eL_fusa_clotoide_L_80ms"], _vis=True)
        V["d_visione_imu_arco_80ms"] = dict(V["a_imu_80ms"], _vis=True, fonte="fusa", sigma_k_sterzo=10.0)
    # tutte le varianti su tutti i file
    R = {"attuale_corridoio_py": {}}; R.update({k: {} for k in V})
    raccolta = {k: dict(X=[], P=[], Xv=[], Pv=[], sit=[], prova=[], vis=[]) for k in R}
    for F in FF:
        out = {"attuale_corridoio_py": attuale_file(F)}
        for k, par in V.items():
            X, P, _ = valuta_file(F, par); out[k] = (X, P)
        hv = np.zeros(len(F["idx"]), bool)
        if F["vis"] is not None:
            tv = F["vis"][0]; ts = F["D"]["t"][F["idx"]]; j = np.searchsorted(tv, ts).clip(1, len(tv) - 1)
            hv = np.minimum(abs(tv[j] - ts), abs(tv[j - 1] - ts)) < 0.2
        for k, (X, P) in out.items():
            c = raccolta[k]; c["X"].append(X); c["P"].append(P); c["Xv"].append(F["Xv"]); c["Pv"].append(F["Pv"])
            c["sit"].append(F["sit"]); c["prova"].append(np.full(len(X), F["f"] == PROVA_FILE)); c["vis"].append(hv)
        print(f"  misurato {F['f']} ({time.time() - t0:.0f} s)", flush=True)
    tab = {}
    for k, c in raccolta.items():
        X, P, Xv, Pv = (np.concatenate(c[q]) for q in ("X", "P", "Xv", "Pv"))
        sit = np.concatenate(c["sit"]); pr = np.concatenate(c["prova"]); hv = np.concatenate(c["vis"])
        tab[k] = {"tutti": errori(X, P, Xv, Pv), "train_solo": errori(X, P, Xv, Pv, ~pr), "prova_165633": errori(X, P, Xv, Pv, pr),
                  "con_video": errori(X, P, Xv, Pv, hv) if hv.any() else None}
        for s_ in SIT:
            tab[k][s_] = errori(X, P, Xv, Pv, sit == s_)
    nsit = {s_: int((np.concatenate(raccolta["attuale_corridoio_py"]["sit"]) == s_).sum()) for s_ in SIT}
    # stessi fotogrammi di tempo_v5 (prova 171330 + 173452)
    stessi = stessi_fotogrammi_v5(prova[0] if prova else None, V)
    out = dict(_nota="misura_due_letture.py 05/12: errori laterali [mediana, p90, n] in cm; posizioni [mediana 2D, p90 2D, mediana laterale, p90 laterale, n] in m. "
                     "Campioni ogni 0,2 s con ruota >= 0,8 m/s. Taratura solo sui file di train; prova = sensors_20261203_165633.",
               file=[F["f"] for F in FF], n_campioni=int(sum(len(F["idx"]) for F in FF)), n_situazioni=nsit,
               rapporto_ruota_colonna_dati=r_best, curva_rapporto=curva_r, scelta=dict(sigma_k_sterzo=sg, t_clotoide_s=tcl, L=L if np.isfinite(L) else "inf"),
               griglia=[dict(g, L=g["L"] if np.isfinite(g["L"]) else "inf") for g in grid], varianti={k: {q: (w if not (isinstance(w, float) and not np.isfinite(w)) else "inf") for q, w in v.items()} for k, v in V.items()},
               risultati=tab, stessi_fotogrammi_tempo_v5=stessi, minuti=round((time.time() - t0) / 60, 1))
    json.dump(out, open(a.json, "w"), indent=1)
    print(f"FATTO in {(time.time() - t0) / 60:.1f} min -> {a.json}", flush=True)


def stessi_fotogrammi_v5(F, V):
    """sui fotogrammi del maestro (5 Hz, v >= 0,8) di 171330+173452, con la verita' scritta nel jsonl (x_vero, tempo)."""
    if F is None:
        return None
    D = F["D"]; rec = []
    for s in PROVA_SESS:
        p = os.path.join(MV, f"{s}.jsonl")
        if os.path.exists(p):
            rec += [r for r in map(json.loads, open(p)) if r.get("tipo") == "fotogramma" and r["v"] >= 0.8]
    if not rec:
        return None
    idx = np.array([min(max(int(np.searchsorted(D["t"], r["t_ms"] / 1000)), 1), len(D["t"]) - 1) for r in rec])
    Xv = np.array([[np.nan if q is None else q for q in r["x_vero"]] for r in rec])
    Pv = np.array([[[np.nan, np.nan] if r["tempo"].get(f"{h:g}s") is None else r["tempo"][f"{h:g}s"] for h in HS] for r in rec])
    G = dict(D=D, idx=idx, vis=F.get("vis"))
    out = {}
    k = np.array([r["k_bordo"] for r in rec]); v = np.array([r["v"] for r in rec])
    X, P = previsione(k, np.zeros_like(k), v, np.zeros_like(k), 2.5); out["attuale_di_bordo_L2_5 (k_bordo del jsonl)"] = errori(X, P, Xv, Pv)
    for name, par in V.items():
        if par.get("_vis") and G["vis"] is None:
            continue
        X, P, _ = valuta_file(G, par); out[name] = errori(X, P, Xv, Pv)
    out["_n"] = len(rec)
    return out


if __name__ == "__main__":
    main()
