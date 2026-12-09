#!/usr/bin/env python3
"""sterzo_curvatura_001.py — Daniele 05/12: "facciamo uguale alla Tesla: in tempo reale con l'encoder sterzo dove curviamo, mettere
in relazione encoder con angolo di sterzata, di conseguenza larghezza del corridoio e conduzione della curva. Dimmi se lo prendi
dai video di #001 o servono test ad hoc per fissare rapporti e coefficienti."

Dai dati GIA' registrati di #001, UNA EPOCA dell'encoder alla volta (config/epoche_sterzo_001.json, pi/steering/sterzo_calib.py;
la misura in archivio e' dell'epoca 13/11-04/12: centro 4112, encoder che sale verso DX. 07/12: l'epoca nuova ha il verso
INVERTITO: rifare con --epoca "dal 07/12 ..." sui primi giri nuovi, poi scrivere il dritto vero nell'epoca):
  curvatura VERA di adesso  k = imbardata / v  (giroscopio con bias da fermo del file, ruota), tratti in moto v >= 1 m/s,
  media su 0,2 s; ritardo sterzo -> imbardata stimato e compensato.
  relazione encoder -> curvatura:   k = tan(r * (passi - centro) * 0,02197 gradi) / passo(1,15 m)    [Ackermann, #001 triciclo]
     r = rapporto ruota/colonna (uno per lato dx/sx), piu' lo scostamento del centro per file/giorno.
  per fascia di velocita': k_vera / k_sterzo  (sottosterzo/slittamento o inclinazione: il lean conterebbe come 1/cos(lean)).
  stabilita' fra giorni/file: r e centro rifittati file per file.
  inclinazione: l'accelerometro laterale contro v*imbardata (se la bici si inclinasse in curva, l'accelerazione laterale letta
  sarebbe ~0; se non si inclina, e' tutta la centripeta).
Uscita: training/traiettoria/sterzo_curvatura_001.json (coefficienti) + stampa leggibile.
Tabella in GRADI di colonna dal dritto vero (+ destra), cosi' vale per tutte le epoche; passi = storico dell'epoca misurata.
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/traiettoria/sterzo_curvatura_001.py [--epoca "13/11-04/12"]
"""
import json, math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ASM, "pi", "steering"))
import prove_corridoio as PC                      # noqa: E402
from misura_due_letture import file_giri, PROVA_FILE   # noqa: E402
import sterzo_calib as SC                         # noqa: E402

EPOCA = "13/11-04/12"                             # epoca dell'encoder misurata (--epoca per un'altra)
PASSO = 1.15; DEG_STEP = SC.epoca_nome(EPOCA)["deg_per_step"]   # 09/12: "passi" qui = passi EQUIVALENTI di piantone (vedi carica)
V_MIN = 1.0
FASCE_V = [(1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (4.0, 6.0), (6.0, 9.0)]


def media(t, x, w):
    c = np.concatenate([[0], np.cumsum(x)]); j0 = np.searchsorted(t, t - w / 2); j1 = np.searchsorted(t, t + w / 2)
    return (c[j1] - c[j0]) / np.maximum(j1 - j0, 1)


def ax_lat(f, n):
    h = open(f).readline().strip().split(","); ia = h.index("imu_ax_g"); req = [h.index(k) for k in ("t_ms", "enc_wheel_cum", "imu_gz_dps", "enc_steer_raw")]
    t, a = [], []
    for l in open(f).readlines()[1:]:
        r = l.split(",")
        try:
            q = float(r[req[0]]) / 1000; float(r[req[1]]); float(r[req[2]]); int(float(r[req[3]])); aa = float(r[ia])
        except (ValueError, IndexError):
            continue
        t.append(q); a.append(aa)
    o = np.argsort(np.array(t), kind="stable"); a = np.array(a)[o]
    return a if len(a) == n else None


def prepara(f):
    D = PC.prepara(PC.carica(f)); t = D["t"]
    v = PC.vel(t, D["s"], 0.2)
    cal = SC.calib_file(f)                                         # epoca del file (data vera): centro e VERSO giusti
    # passi dal centro della sua epoca, + = destra. 09/12: divisi per rapporto_encoder_manubrio (2,25 con l'encoder sulla 1:5,
    # 1.0 prima: identico) = passi EQUIVALENTI di piantone, cosi' soglie (1500), fasce (+-2100) e DEG_STEP restano lo stesso angolo
    D["passi"] = SC.passi(D["st"], cal).astype(float) / SC.rapporto_encoder(cal)
    D["epoca"] = cal["epoca"]
    D["k_vera"] = np.radians(media(t, D["yaw"], 0.2)) / np.maximum(media(t, v, 0.2), 0.1)
    D["v2"] = media(t, v, 0.2)
    D["a_lat"] = ax_lat(f, len(t))
    return D


def ritardo(D, m):
    """ritardo (s) che massimizza la correlazione fra passi(t - r) e k_vera(t), r in 0..0,6 s."""
    t = D["t"]; best = (0, -2)
    for r in np.arange(0, 0.62, 0.02):
        p = np.interp(t - r, t, D["passi"])
        c = np.corrcoef(p[m], D["k_vera"][m])[0, 1]
        if c > best[1]:
            best = (round(float(r), 2), float(c))
    return best


def fit(p, k, n_max=40000):
    """fit robusto (mediana degli errori assoluti) di k = tan(r_lato * (p - c) * DEG_STEP)/PASSO: centro c, r_dx, r_sx."""
    if len(p) > n_max:
        sel = np.random.default_rng(0).choice(len(p), n_max, replace=False); p, k = p[sel], k[sel]
    rs = np.arange(0.40, 0.90, 0.005); best = None
    for c in np.arange(-150, 151, 5):
        q = p - c; res = []
        for sel in (q > 0, q < 0):
            e = [np.median(np.abs(np.tan(np.radians(r * q[sel] * DEG_STEP)) / PASSO - k[sel])) for r in rs]
            res.append((float(rs[int(np.argmin(e))]), float(min(e)), int(sel.sum())))
        tot = (res[0][1] * res[0][2] + res[1][1] * res[1][2]) / max(res[0][2] + res[1][2], 1)
        if best is None or tot < best[0]:
            best = (tot, float(c), res)
    return dict(centro_scostamento_passi=best[1], r_dx=best[2][0][0], r_sx=best[2][1][0], err_mediano=round(best[0], 4),
                n_dx=best[2][0][2], n_sx=best[2][1][2])


def k_da(p, c, rd, rs):
    q = p - c; r = np.where(q >= 0, rd, rs)
    return np.tan(np.radians(r * q * DEG_STEP)) / PASSO


def giri_epoca():
    return [f for f in file_giri() if SC.calib_file(f)["epoca"] == EPOCA]


def main():
    files = giri_epoca(); DD = []
    for f in files:
        D = prepara(f); DD.append(D)
    out = dict(_nota=f"k_vera = imbardata/v (0,2 s), v >= 1 m/s. EPOCA {EPOCA} (config/epoche_sterzo_001.json). Tabella in GRADI di "
                     "colonna dal dritto vero (+ destra), vale per ogni epoca; passi = dal centro di questa epoca. r = rapporto ruota/colonna effettivo.",
               epoca=EPOCA, deg_per_step=DEG_STEP, gradi_estremi=round(2100 * DEG_STEP, 5), per_file={}, fasce_velocita={}, inclinazione={})
    # ritardo globale (train)
    rit = []
    for D in DD:
        m = (D["v2"] >= V_MIN) & (np.abs(D["passi"]) < 1500)
        if m.sum() > 2000:
            rit.append(ritardo(D, m)[0])
    R = float(np.median(rit)); out["ritardo_sterzo_imbardata_s"] = dict(mediana=R, per_file=rit)
    print(f"ritardo sterzo -> curvatura misurata: {R:.2f} s (per file {rit})")
    # fit globale su train, con ritardo compensato
    P, K, V, F = [], [], [], []
    for D in DD:
        m = (D["v2"] >= V_MIN) & (np.abs(D["passi"]) < 1500) & (np.abs(D["k_vera"]) < 0.6)
        p = np.interp(D["t"] - R, D["t"], D["passi"])
        P.append(p[m]); K.append(D["k_vera"][m]); V.append(D["v2"][m]); F.append(np.full(m.sum(), D["f"]))
    P, K, V, F = map(np.concatenate, (P, K, V, F))
    tr = F != PROVA_FILE
    g = fit(P[tr], K[tr]); g["centro_scostamento_gradi"] = g["centro_scostamento_passi"] * DEG_STEP; out["globale_train"] = g
    print(f"dritto vero = {g['centro_scostamento_gradi']:+.3f} gradi dal centro dell'epoca {EPOCA}: scriverlo in config/epoche_sterzo_001.json "
          "(dritto_vero_deg) se l'epoca e' nuova")
    print("GLOBALE (train):", g)
    # per file: centro e rapporti
    for f in np.unique(F):
        s = F == f
        if s.sum() < 3000:
            continue
        gf = fit(P[s], K[s]); out["per_file"][f] = dict(gf, n=int(s.sum()))
        print(f"  {f}: centro {gf['centro_scostamento_passi']:+.0f} passi, r_dx {gf['r_dx']:.3f}, r_sx {gf['r_sx']:.3f}, err {gf['err_mediano']:.4f}")
    # per fascia di velocita': rapporto k_vera/k_sterzo in curva (|k_sterzo| > 0,05)
    ks = k_da(P, g["centro_scostamento_passi"], g["r_dx"], g["r_sx"])
    for a, b in FASCE_V:
        s = (V >= a) & (V < b) & (np.abs(ks) > 0.05)
        if s.sum() < 200:
            continue
        rat = K[s] / ks[s]
        A = np.stack([ks[s]], 1); gain = float(np.linalg.lstsq(A, K[s], rcond=None)[0][0])
        e = np.abs(K[s] - ks[s])
        out["fasce_velocita"][f"{a:g}-{b:g} m/s"] = dict(n=int(s.sum()), guadagno_k_vera_su_k_sterzo=round(gain, 3),
                                                          rapporto_mediano=round(float(np.median(rat)), 3),
                                                          errore_mediano_1_m=round(float(np.median(e)), 4), errore_p90=round(float(np.percentile(e, 90)), 4))
        print(f"  v {a:g}-{b:g} m/s: k_vera = {gain:.3f} x k_sterzo (n {s.sum()}), errore mediano {np.median(e):.4f} 1/m")
    # inclinazione: accelerometro laterale contro v*imbardata/g
    for D in DD:
        if D["a_lat"] is None:
            continue
        m = D["v2"] >= 1.5
        al = D["v2"] * np.radians(media(D["t"], D["yaw"], 0.2)) / 9.81
        am = media(D["t"], D["a_lat"], 0.2)
        if m.sum() < 2000:
            continue
        A = np.stack([al[m], np.ones(m.sum())], 1); c = np.linalg.lstsq(A, am[m], rcond=None)[0]
        out["inclinazione"][D["f"]] = dict(guadagno_ax_su_centripeta=round(float(c[0]), 3), corr=round(float(np.corrcoef(al[m], am[m])[0, 1]), 3),
                                          centripeta_p95_g=round(float(np.percentile(np.abs(al[m]), 95)), 3))
    gl = [v["guadagno_ax_su_centripeta"] for v in out["inclinazione"].values()]
    print(f"inclinazione: accelerometro laterale = {np.median(gl):.2f} x centripeta (|1| = NON si inclina, 0 = si inclina come una bici)")
    json.dump(out, open(os.path.join(HERE, "sterzo_curvatura_001.json"), "w"), indent=1)



def per_angolo():
    """k_vera contro passi per fasce di angolo colonna: la forma vera della relazione (tabella), per lato."""
    g = json.load(open(os.path.join(HERE, "sterzo_curvatura_001.json")))["globale_train"]
    c = g["centro_scostamento_passi"]; R = 0.02
    P, K = [], []
    for f in giri_epoca():
        if os.path.basename(f) == PROVA_FILE:
            continue
        D = prepara(f); m = (D["v2"] >= V_MIN) & (np.abs(D["k_vera"]) < 0.6)
        P.append(np.interp(D["t"] - R, D["t"], D["passi"])[m] - c); K.append(D["k_vera"][m])
    P, K = np.concatenate(P), np.concatenate(K)
    tab = []
    for a, b in [(-2100, -1200), (-1200, -800), (-800, -500), (-500, -300), (-300, -150), (-150, -50), (-50, 50), (50, 150), (150, 300), (300, 500), (500, 800), (800, 1200), (1200, 2100)]:
        s = (P >= a) & (P < b)
        if s.sum() < 50:
            continue
        q = float(np.median(P[s])); kv = float(np.median(K[s]))
        kd = math.tan(math.radians((g["r_dx"] if q > 0 else g["r_sx"]) * q * DEG_STEP)) / PASSO
        tab.append(dict(passi=[a, b], passi_mediani=round(q), gradi_mediani=round(q) * DEG_STEP, gradi_colonna=round(q * DEG_STEP, 2), n=int(s.sum()), k_vera_mediana=round(kv, 4),
                        k_modello=round(kd, 4), raggio_vero_m=round(1 / kv, 1) if abs(kv) > 1e-3 else None,
                        angolo_ruota_eff_gradi=round(math.degrees(math.atan(kv * PASSO)), 2)))
        print(tab[-1])
    d = json.load(open(os.path.join(HERE, "sterzo_curvatura_001.json"))); d["tabella_per_angolo"] = tab
    json.dump(d, open(os.path.join(HERE, "sterzo_curvatura_001.json"), "w"), indent=1)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument("--epoca", default=EPOCA); EPOCA = ap.parse_args().epoca
    DEG_STEP = SC.epoca_nome(EPOCA)["deg_per_step"]
    main()
    per_angolo()
