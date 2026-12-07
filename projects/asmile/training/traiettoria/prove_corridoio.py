#!/usr/bin/env python3
"""prove_corridoio.py — Daniele 04/12: "dobbiamo stimare meglio il corridoio di guida di asmile (maestro -> piccolino); in
alternativa correggere con lo sterzo per non frenare in emergenza, ma vuol dire togliere liberta' all'autista. Facciamo prove."

Tre prove sul Mac, sui dati gia' registrati (#001, corridoio 1,30 m = regola):
 1. ORACOLO: la policy di adesso (HEAD) rigiocata sul registro di bordo dei giri del 03/12 sostituendo il corridoio previsto con il
    percorso VERO poi fatto da Daniele (ruota + imbardata). Gli oggetti del registro hanno xr = X - x_percorso_bordo(z): si
    riportano in X col corridoio di bordo ricostruito dai sensori (stesso codice corridoio.py, stessi parametri) e si rimettono
    rispetto al corridoio in prova. E' il guadagno MASSIMO di un corridoio previsto meglio.
 2. ERRORE DEL CORRIDOIO a 3/5/10 m e a 1/2/3/5 s per: attuale, curvatura costante, griglia tarata su altre sessioni, modello
    appreso (ridge su 2 s di sterzo/imbardata/velocita'), tutto misurato held-out per SESSIONE (file sensori del 03/12 pomeriggio).
    Per ognuno lo stesso rigioco della 1.
 3. STERZO LEGGERO: sulle emergenze che restano col miglior corridoio, quante si evitano spostando il corridoio di <= 20 / 30 cm
    (spazio dagli oggetti registrati, curvatura entro p95 0,26 1/m di Daniele) e quanto sterzo servirebbe.
Uso: python3 training/traiettoria/prove_corridoio.py [--json uscita.json]"""
import argparse, glob, json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous")); sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
from corridoio import Corridoio                                   # noqa: E402
import sterzo_calib as SC                                          # noqa: E402  (corridoio.py mette pi/steering nel path)
import rigioca_moto_relativo as RG                                 # noqa: E402

SENS = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors")
BORDO = os.path.join(ASM, "asmile-loggers", "asmile-001", "_asmile_bordo")
# 07/12: niente piu' CAL unica (il file fleet/ dice solo gli zeri di ADESSO, verso invertito rispetto ai giri vecchi): ogni file
# sensori porta la calib della SUA epoca, D["cal"] = sterzo_calib.calib_file(file) (data vera dalla colonna wall).
PAR = json.load(open(os.path.join(ASM, "config", "corridoio_001.json")))
MPC = PAR["parametri"]["m_per_count_ruota"]; PASSO = PAR["geometria"]["passo_mm"] / 1000.0
MUSO = PAR["geometria"]["sporgenza_muso_cm"] / 100.0
TEST = ["sensors_20261203_165633.csv", "sensors_20261203_175633.csv"]     # pomeriggio 03/12: giri 171330 e 173452 (held-out)
ZG = np.arange(0.5, 15.01, 0.5)                                   # profondita' (m) su cui si confrontano i percorsi
ZS, HS = (3.0, 5.0, 10.0), (1.0, 2.0, 3.0, 5.0)
K_P95 = 0.26                                                      # curvatura p95 di Daniele in moto (1/m)
HW = 0.65                                                         # mezzo corridoio 1,30 m (regola)


# ------------------------------------------------------------------------------------------------ dati sensori
def data_vera(f):
    return SC.data_vera_file(f)                             # inizio vero del file (serve anche a togliere le copie)


def carica(f):
    """f = un file sensori, oppure piu' file dello STESSO avvio uniti con '+' (06/12: giro 30/11 16:00 = sensors_..151937.csv+..161937.csv,
    stesso orologio monotono: si concatenano le righe e si ordinano per t_ms)."""
    t, cum, gz, st = [], [], [], []
    d0 = os.path.dirname(f)
    for ff in os.path.basename(f).split("+"):
        _carica_righe(os.path.join(d0, ff), t, cum, gz, st)
    D = _finisci(f, t, cum, gz, st)
    D["cal"] = SC.calib_file(os.path.join(d0, os.path.basename(f).split("+")[0]))   # epoca sterzo del giro (stesso avvio = stessa epoca)
    return D


def _carica_righe(f, t, cum, gz, st):
    with open(f) as fh:
        h = fh.readline().strip().split(","); i_t, i_c, i_g, i_s = (h.index(k) for k in ("t_ms", "enc_wheel_cum", "imu_gz_dps", "enc_steer_raw"))
        for l in fh:
            r = l.rstrip("\n").split(",")
            try:
                a, b, c, d = float(r[i_t]) / 1000, float(r[i_c]), float(r[i_g]), int(float(r[i_s]))
            except (ValueError, IndexError):
                continue
            t.append(a); cum.append(b); gz.append(c); st.append(d)


def _finisci(f, t, cum, gz, st):
    t, cum, gz, st = map(np.array, (t, cum, gz, st))
    o = np.argsort(t, kind="stable"); t, cum, gz, st = t[o], cum[o], gz[o], st[o]
    s = np.abs(np.concatenate([[0], np.cumsum(np.abs(np.diff(cum)))])) * MPC        # metri percorsi (la ruota non va indietro)
    return dict(f=os.path.basename(f), t=t, cum=cum, gz=gz, st=st, s=s)


def vel(t, s, w):
    j = np.searchsorted(t, t - w).clip(0, len(t) - 1)
    return np.where(t > t[j], (s - s[j]) / np.maximum(t - t[j], 1e-6), 0.0)


def prepara(D):
    t, s, gz = D["t"], D["s"], D["gz"]
    D["v"] = vel(t, s, 0.2); vf = vel(t, s, 1.0)
    D["bias"] = float(np.median(gz[vf < 0.02])) if (vf < 0.02).sum() > 100 else PAR["parametri"]["bias_gz_iniziale_dps"]
    yaw = -(gz - D["bias"])                                                    # dps, + destra (gz negativo = destra)
    D["yaw"] = yaw
    psi = np.concatenate([[0], np.cumsum(np.radians(yaw[1:]) * np.diff(t))])
    ds = np.diff(s, prepend=s[0]); D["psi"] = psi; D["px"] = np.cumsum(ds * np.sin(psi)); D["pz"] = np.cumsum(ds * np.cos(psi))
    D["deg"] = SC.gradi(D["st"], D["cal"])                                    # gradi di colonna, + destra, verso della sua epoca
    return D


def vero(D, i, zg=ZG):
    """x laterale (m, + destra) del percorso poi fatto, alle profondita' zg, nel riferimento del tempo i (nan oltre dove e' arrivato)."""
    p0 = D["psi"][i]; dz = D["pz"] - D["pz"][i]; dx = D["px"] - D["px"][i]
    j1 = min(len(D["s"]), int(np.searchsorted(D["s"], D["s"][i] + zg[-1] * 1.3)) + 1)
    zl = dz[i:j1] * np.cos(p0) + dx[i:j1] * np.sin(p0); xl = -dz[i:j1] * np.sin(p0) + dx[i:j1] * np.cos(p0)
    zm = np.maximum.accumulate(zl); keep = np.concatenate([[True], np.diff(zm) > 1e-4])
    zl, xl = zm[keep], xl[keep]
    out = np.interp(zg, zl, xl) if len(zl) > 1 else np.full(len(zg), np.nan)
    out[zg > (zl[-1] if len(zl) else 0)] = np.nan
    return out


def percorso_k(k, L, zg=ZG, ds=0.25):
    """x(zg) del corridoio con curvatura k0 exp(-s/L) (corridoio.py percorso(), senza visione)."""
    n = int(zg[-1] / ds * 1.2) + 3; ss = (np.arange(n) + 0.5) * ds
    dec = np.exp(-ss / L) if np.isfinite(L) else np.ones(n)
    psi = np.cumsum(k * dec) * ds; z = np.concatenate([[0], np.cumsum(np.cos(psi)) * ds]); x = np.concatenate([[0], np.cumsum(np.sin(psi)) * ds])
    return np.interp(zg, z, x)


# ------------------------------------------------------------------------------------------------ previsori
def k_attuale(D, par=None):
    """curvatura di corridoio.py (causale, bias in linea) a ogni riga: e' il corridoio che aveva Asmile a bordo."""
    base = json.loads(json.dumps(PAR))
    if par:
        base["parametri"].update(par)
    c = Corridoio("asmile-001", calib=D["cal"], params=base); K = np.empty(len(D["t"]))
    v = D["v"]
    for i in range(len(D["t"])):
        c.update(D["t"][i], D["st"][i], v[i], D["gz"][i]); K[i] = c.k
    return K


def _lp(D, nome, tau):
    """filtro del primo ordine di corridoio.py, con cache per (segnale, tau)."""
    ck = D.setdefault("_lp", {}); key = (nome, tau)
    if key not in ck:
        t, x = D["t"], D[nome]; dt = np.clip(np.diff(t, prepend=t[0]), 0, 0.5); a = 1 - np.exp(-dt / tau)
        y = np.empty_like(x, dtype=float); y[0] = x[0]; yy = float(x[0])
        for i in range(1, len(x)):
            yy += a[i] * (x[i] - yy); y[i] = yy
        ck[key] = y
    return ck[key]


def k_veloce(D, par):
    """stessa fusione di corridoio.py in numpy (bias fisso del file): per la griglia."""
    stf, vf, yf = _lp(D, "deg", par["tau_sterzo_s"]), _lp(D, "v", par["tau_v_s"]), _lp(D, "yaw", par["tau_yaw_s"])
    kst = np.tan(np.radians(par["rapporto_ruota_colonna"] * stf)) / PASSO
    kim = np.radians(yf) / np.maximum(vf, par["v_min_k_ms"])
    w = par["peso_imu_max"] * np.clip((vf - par["v_imu_lo_ms"]) / (par["v_imu_hi_ms"] - par["v_imu_lo_ms"]), 0, 1)
    return w * kim + (1 - w) * kst


def campioni_moto(D, passo_s=0.5, vmin=1.5, coda_s=12.0):
    t = D["t"]; out, last = [], -1e9
    for i in np.where((D["v"] > vmin) & (t < t[-1] - coda_s))[0]:
        if t[i] - last >= passo_s:
            out.append(i); last = t[i]
    return np.array(out, int)


def feature(D, idx, K):
    """storia di 2 s (ogni 0,25 s) di sterzo e imbardata, velocita', curvatura attuale -> per il modello appreso."""
    t = D["t"]; cols = []
    for lag in np.arange(0, 2.01, 0.25):
        j = np.searchsorted(t, t[idx] - lag).clip(0, len(t) - 1)
        cols += [D["deg"][j], D["yaw"][j]]
    v = D["v"][idx]
    cols += [v, K[idx], K[idx] * v, D["deg"][idx] * v, D["yaw"][idx] / np.maximum(v, 1.0), np.ones(len(idx))]
    return np.stack(cols, 1)


# ------------------------------------------------------------------------------------------------ errori
def errori(D, idx, X):
    """X[n, len(ZG)] previsto; -> {('z',3):[...], ('h',1):[...]} errori assoluti laterali (m)."""
    out = {("z", z): [] for z in ZS}; out.update({("h", h): [] for h in HS})
    for r, i in enumerate(idx):
        xv = vero(D, i)
        for z in ZS:
            k = int(np.argmin(abs(ZG - z)))
            if np.isfinite(xv[k]):
                out[("z", z)].append(abs(X[r, k] - xv[k]))
        for h in HS:
            j = int(np.searchsorted(D["t"], D["t"][i] + h))
            if j >= len(D["t"]):
                continue
            zh = D["s"][j] - D["s"][i]
            if ZG[0] <= zh <= ZG[-1]:
                e = np.interp(zh, ZG, X[r]) - np.interp(zh, ZG, np.nan_to_num(xv, nan=np.inf))
                if np.isfinite(e):
                    out[("h", h)].append(abs(e))
    return out


def stat(o):
    return {f"{a}{b:g}": (round(float(np.median(v)), 2), round(float(np.percentile(v, 90)), 2), len(v)) if v else None for (a, b), v in o.items()}


# ------------------------------------------------------------------------------------------------ rigioco dell'ombra
def rigioca(cs, Dtest, Kbordo, Lbordo, prev_x, trio):
    """cs = campioni del registro; prev_x(i) -> x(ZG) del corridoio in prova alla riga sensori i (None = quello di bordo)."""
    out = []
    for t, v, bl, cosa in cs:
        i = int(np.searchsorted(Dtest["t"], t)); i = min(max(i, 0), len(Dtest["t"]) - 1)
        if abs(Dtest["t"][i] - t) > 0.2:
            out.append((t, v, bl, cosa)); continue
        xb = percorso_k(Kbordo[i], Lbordo); xp = prev_x(i)
        if xp is None:
            out.append((t, v, bl, cosa)); continue
        nb = []
        for o in bl:
            z = o["d"] + MUSO
            dlt = np.interp(z, ZG, xb) - (np.interp(z, ZG, xp) if np.isfinite(np.interp(z, ZG, xp)) else np.interp(z, ZG, xb))
            nb.append(dict(o, xr0=o["xr0"] + dlt, xr1=o["xr1"] + dlt))
        out.append((t, v, nb, cosa))
    return out, RG.gira(out, trio)


def conta(serie, dan):
    ag = lambda x: x[2] in ("STOP", "EMERGENZA") and x[1] > RG.IN_MOTO
    ep = RG.episodi(serie, ag)
    em = [e for e in ep if any(x[2] == "EMERGENZA" for x in e[2])]
    sec = sum(b[0] - a[0] for a, b in zip(serie, serie[1:]) if ag(a))
    cop = sum(any(ag(x) for x in serie if td - RG.ANTICIPO_S <= x[0] <= td + RG.TOLL_S) for td, *_ in dan)
    import collections
    mot = collections.Counter()
    for e in em:
        x0 = next(x for x in e[2] if x[2] == "EMERGENZA")
        m_ = (x0[4] or "?")
        tipo = ("tengo" if m_.startswith("tengo") else "taglia" if "taglia" in m_ else "nel_corridoio" if "nel corridoio" in m_ else m_.split(" ")[0])
        mot[f"{tipo}:{x0[5] or '?'}"] += 1
    return dict(episodi=len(ep), emergenze=len(em), secondi=round(sec, 1), daniele_coperte=cop, daniele=len(dan),
                motivi_emergenza=dict(mot.most_common(6))), em


def sterzo_leggero(em, cs_mod, sp_max=15.0):
    """per ogni emergenza: spostamento laterale minimo del corridoio (m, + destra) che toglie dal corridoio gli oggetti dentro
    fino a sp_max m (15 = fine del registro) senza farne entrare altri; curvatura necessaria ~ 2*dy/d^2; -> lista di dict."""
    idx_t = {round(x[0], 4): x for x in cs_mod}
    res = []
    for e in em:
        x0 = next(x for x in e[2] if x[2] == "EMERGENZA")
        cam = idx_t.get(round(x0[0], 4))
        if not cam:
            continue
        ob = [o for o in cam[2] if 0 < o["d"] <= sp_max]
        den = [o for o in ob if o["xr0"] <= HW and o["xr1"] >= -HW]
        sag = [o for o in den if o["xr0"] <= 0.55 and o["xr1"] >= -0.55]
        if not den:
            res.append(dict(t=round(x0[0], 1), dy=None, motivo="nessun oggetto dentro entro 15 m (emergenza tenuta o da previsione di moto)")); continue
        best = None
        for dy in sorted(np.arange(-0.6, 0.601, 0.02), key=abs):
            if all(not (o["xr0"] - dy <= HW and o["xr1"] - dy >= -HW) for o in ob):
                best = float(dy); break
        dmin = min(o["d"] for o in den) + MUSO
        k = 2 * abs(best) / dmin ** 2 if best is not None else None
        res.append(dict(t=round(x0[0], 1), v_kmh=round(x0[1] * 3.6, 1), d_min=round(dmin - MUSO, 2), dy=None if best is None else round(best, 2),
                        k=None if k is None else round(k, 3), sterzo_colonna_deg=None if k is None else
                        round(math.degrees(math.atan(k * PASSO)) / PAR["parametri"]["rapporto_ruota_colonna"], 1),
                        classi=sorted({o.get("classe") or "?" for o in den}), dentro_sagoma_110=len(sag) > 0,
                        fonti=sorted({o.get("fonte") or "?" for o in den})))
    return res


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--json"); a = ap.parse_args()
    # dopo il rimontaggio sterzo (centro 4112). 04/12: data VERA dalla colonna wall, non dal nome: i file con l'orologio
    # finto (sensors_20261030_18002x) sono giri veri di fine novembre/dicembre e restavano fuori (Daniele: "tutte le sessioni
    # di 001 hanno tutti i sensori")
    files = sorted(f for f in glob.glob(os.path.join(SENS, "sensors_2026*.csv"))
                   if data_vera(f) >= "2026-11-23" and not f.endswith("_mattina.csv"))
    train, test, visti = [], [], set()
    for f in files:
        if data_vera(f) in visti:                           # copia dello stesso file (stesso inizio): una sola volta
            continue
        visti.add(data_vera(f))
        D = carica(f)
        if len(D["t"]) < 3000 or not (D["s"][-1] > 200):
            continue
        D = prepara(D)
        prova = D["f"] in TEST or "2026-12-03T15" <= data_vera(f) < "2026-12-03T19"   # anche le copie col nome finto
        (test if prova else train).append(D)
    print("sessioni sensori: allenamento", [D["f"] for D in train], "| prova", [D["f"] for D in test], flush=True)
    rapp = dict(allenamento=[D["f"] for D in train], prova=[D["f"] for D in test])
    p0 = dict(PAR["parametri"])

    # (c) griglia sui file di allenamento (numpy veloce), punteggio mediana + 0,5 p90 a 3/5/10 m
    for D in train:
        D["idx"] = campioni_moto(D, passo_s=1.0)[::2]
        D["xv"] = np.stack([vero(D, i) for i in D["idx"]]) if len(D["idx"]) else np.zeros((0, len(ZG)))
    grid = []
    for L in (2.5, 4.0, 6.0, 10.0, np.inf):
        for tau_y in (0.1, 0.3):
            for w in (0.5, 0.8, 1.0):
                for r in (0.47, 0.55, 0.646):
                    par = dict(p0, L_decadimento_m=L, tau_yaw_s=tau_y, peso_imu_max=w, rapporto_ruota_colonna=r)
                    errs = {z: [] for z in ZS}
                    for D in train:
                                K = k_veloce(D, par)
                                for r_, i in enumerate(D["idx"]):
                                    xv = D["xv"][r_]; xp = percorso_k(K[i], L)
                                    for z in ZS:
                                        k_ = int(np.argmin(abs(ZG - z)))
                                        if np.isfinite(xv[k_]):
                                            errs[z].append(abs(xp[k_] - xv[k_]))
                    sc = sum(np.median(errs[z]) + 0.5 * np.percentile(errs[z], 90) for z in ZS if errs[z])
                    grid.append((sc, dict(L_decadimento_m=L, tau_yaw_s=tau_y, peso_imu_max=w, rapporto_ruota_colonna=r)))
    grid.sort(key=lambda g: g[0]); migl = grid[0][1]
    print("griglia: migliore su allenamento", migl, "punteggio", round(grid[0][0], 3), "| attuale (L 2.5, tau 0.1, w 0.5, r 0.55)",
          round(next(g[0] for g in grid if g[1] == dict(L_decadimento_m=2.5, tau_yaw_s=0.1, peso_imu_max=0.5, rapporto_ruota_colonna=0.55)), 3), flush=True)
    rapp["griglia_migliore"] = {k: (None if not np.isfinite(v) else v) if isinstance(v, float) else v for k, v in migl.items()}

    # (d) modello appreso: ridge per ogni profondita' ZG, allenato sui file di allenamento
    Xs, Ys = [], []
    for D in train:
        K = k_veloce(D, p0); idx = campioni_moto(D, passo_s=0.25, vmin=1.0)
        F = feature(D, idx, K); Y = np.stack([vero(D, i) for i in idx])
        Xs.append(F); Ys.append(Y)
    F, Y = np.concatenate(Xs), np.concatenate(Ys)
    mu, sd = F[:, :-1].mean(0), F[:, :-1].std(0) + 1e-6
    Fn = np.concatenate([(F[:, :-1] - mu) / sd, F[:, -1:]], 1)
    W = np.zeros((Fn.shape[1], len(ZG)))
    for k_ in range(len(ZG)):
        ok = np.isfinite(Y[:, k_])
        A = Fn[ok]; W[:, k_] = np.linalg.solve(A.T @ A + 1.0 * np.eye(A.shape[1]), A.T @ Y[ok, k_])
    print(f"modello appreso: {len(F)} campioni di allenamento, {Fn.shape[1]} ingressi", flush=True)
    def appreso(D, idx, K):
        Fx = feature(D, idx, K); return np.concatenate([(Fx[:, :-1] - mu) / sd, Fx[:, -1:]], 1) @ W

    # ----- prova held-out: errore del corridoio
    tab = {}
    for D in test:
        D["Kb"] = k_attuale(D)                                   # corridoio di bordo (corridoio.py esatto)
        D["Kc"] = k_attuale(D, {k: v for k, v in migl.items()})
        D["idx"] = campioni_moto(D)
    prev = {
        "a_attuale": lambda D, idx: np.stack([percorso_k(D["Kb"][i], p0["L_decadimento_m"]) for i in idx]),
        "b_curvatura_costante": lambda D, idx: np.stack([percorso_k(D["Kb"][i], np.inf) for i in idx]),
        "c_griglia_tarata": lambda D, idx: np.stack([percorso_k(D["Kc"][i], migl["L_decadimento_m"]) for i in idx]),
        "d_appreso": lambda D, idx: appreso(D, idx, D["Kb"]),
        "rettilineo": lambda D, idx: np.zeros((len(idx), len(ZG))),
    }
    for nome, fn in prev.items():
        tot = {}
        for D in test:
            for k_, v in errori(D, D["idx"], fn(D, D["idx"])).items():
                tot.setdefault(k_, []).extend(v)
        tab[nome] = stat(tot)
        print(nome, tab[nome], flush=True)
    rapp["errore_corridoio_m_mediana_p90_n"] = tab

    # ----- 1 + 2 + 3: rigioco dell'ombra
    trio = RG.carica_policy(ASM)
    Dsess = {D["f"]: D for D in test}
    rig = {}; resto = {}
    for fb in sorted(glob.glob(os.path.join(BORDO, "asmile_20261203_1[7]*.jsonl"))):
        cs = RG.campioni(fb)
        D = next((D for D in test if D["t"][0] <= cs[0][0] and cs[-1][0] <= D["t"][-1]), None)
        if D is None:
            print("nessun file sensori per", os.path.basename(fb)); continue
        dan = RG.frenate_daniele(cs[0][0], cs[-1][0], os.path.basename(fb).split("_")[1])
        L0 = p0["L_decadimento_m"]
        prove = {
            "registro_cosi_com_e": lambda i: None,
            "a_attuale_ricostruito": lambda i: percorso_k(D["Kb"][i], L0),
            "b_curvatura_costante": lambda i: percorso_k(D["Kb"][i], np.inf),
            "c_griglia_tarata": lambda i: percorso_k(D["Kc"][i], migl["L_decadimento_m"]),
            "d_appreso": lambda i: appreso(D, np.array([i]), D["Kb"])[0],
            "ORACOLO_percorso_vero": lambda i: vero(D, i),
        }
        for nome, fx in prove.items():
            cs_mod, serie = rigioca(cs, D, D["Kb"], L0, fx, trio)
            c, em = conta(serie, dan)
            rig.setdefault(nome, {})[os.path.basename(fb)] = c
            if nome in ("ORACOLO_percorso_vero", "d_appreso", "c_griglia_tarata", "a_attuale_ricostruito"):
                resto.setdefault(nome, []).extend(sterzo_leggero(em, cs_mod))
            print(os.path.basename(fb), nome, c, flush=True)
    rapp["rigioco"] = rig
    rapp["sterzo_leggero"] = {}
    for nome, lst in resto.items():
        dy = [abs(x["dy"]) for x in lst if x.get("dy") is not None]
        kk = [x for x in lst if x.get("dy") is not None]
        rapp["sterzo_leggero"][nome] = dict(
            emergenze=len(lst), con_oggetto_dentro=len(kk),
            evitabili_20cm=sum(1 for x in kk if abs(x["dy"]) <= 0.20 and x["k"] <= K_P95),
            evitabili_30cm=sum(1 for x in kk if abs(x["dy"]) <= 0.30 and x["k"] <= K_P95),
            dy_mediana_m=round(float(np.median(dy)), 2) if dy else None,
            oggetto_nella_sagoma_110=sum(1 for x in kk if x.get("dentro_sagoma_110")), casi=lst)
        print("sterzo leggero", nome, {k: v for k, v in rapp["sterzo_leggero"][nome].items() if k != "casi"}, flush=True)
    if a.json:
        json.dump(rapp, open(a.json, "w"), ensure_ascii=False, indent=1, default=lambda o: None if isinstance(o, float) and not np.isfinite(o) else str(o))
    return rapp


if __name__ == "__main__":
    main()
