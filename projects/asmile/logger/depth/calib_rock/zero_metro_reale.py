#!/usr/bin/env python3
"""
zero_metro_reale.py - PROVA DECISIVA sul giro VERO di logger02 (07/12, 15:23) SENZA metro/calibro/marker posati dalla persona:
  partenza = lente TIPICA del modello + R = I + baseline DA PROGETTO del case (200,00 mm); fonti ammesse:
    (1) dy epipolare sui punti naturali del giro (pitch, roll, ty, tz, centro ottico verticale, rapporto focale, k1/k2 relativi);
    (2) oggetti di misura standard: il marker A4 (180 mm) fa da PROXY di una targa 520x110: d = (B/W) w + d0 (la pendenza da' la baseline
        senza la focale, l'intercetta il d0/yaw). Le distanze del metro NON entrano mai (solo la TAGLIA dell'oggetto, nota per legge/progetto).
  Confronto con la calib verde (calib_logger02.20261206.json, SOLA LETTURA) = verita': per ZONA sulle feature naturali di fotogrammi MAI usati
  nella stima, e sui marker. Controllo indipendente: i multipli di 2,17 m (6,51 / 13,02 m) con lo zero griglia -0,28 m.
Uso: zero_metro_reale.py --dati giro1523.pkl --out esito.json
"""
import argparse
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from stereo_common import Calib  # noqa: E402
import nuovo_online as NO  # noqa: E402
import nuovo_acquisisci as NA  # noqa: E402

VERDE = os.path.join(os.path.dirname(HERE), "calib_logger02.20261206.json")   # SOLA LETTURA
TIPICO = os.path.join(HERE, "calib_TIPICO_OV9281_NESSUNA_UNITA.json")
W_MARKER = 0.180
ZERO_GRIGLIA = 0.28          # m (07/12: scarto costante dei multipli di 2,17 m: zero della griglia dietro le lenti)


def segmenti(nat):
    """Segmento = due coppie A/B (t0, t1) per lo stimatore epipolare (nessun moto: ds = 0)."""
    segs = []
    for i in range(0, len(nat) - 1, 2):
        a, b = nat[i], nat[i + 1]
        segs.append(dict(ds=0.0, ds_true=0.0, kp=[a["kA"], a["kB"], b["kA"], b["kB"]], de=[a["dA"], a["dB"], b["dA"], b["dB"]], frame=(a["frame"], b["frame"])))
    return segs


def misura_marker(rt, pose):
    """Per ogni posa: larghezza w (media dei 4 lati, sinistra rettificata), disparita' d (media dei 4 angoli), dy medio."""
    out = []
    for p in pose:
        L = rt.pts(p["angoli_A"], 1)
        R = rt.pts(p["angoli_B"], 2)
        lati = [np.linalg.norm(L[k] - L[(k + 1) % 4]) for k in range(4)]
        out.append(dict(multiplo=p["multiplo"], vero=p["vero_m"], w=float(np.mean(lati)), d=float(np.mean(L[:, 0] - R[:, 0])), dy=float(np.mean(L[:, 1] - R[:, 1])),
                        n=min(p["n_A"], p["n_B"]), cx=float(L[:, 0].mean())))
    return out


def fit_taglia(M, B_nom, W=W_MARKER, pesi_per_gruppo=True):
    """d = s w + c per gruppi di distanza (peso uguale per distanza): kappa = s W / B_nom, a = -c."""
    g = sorted({m["multiplo"] for m in M})
    w = np.array([np.median([m["w"] for m in M if m["multiplo"] == k]) for k in g])
    d = np.array([np.median([m["d"] for m in M if m["multiplo"] == k]) for k in g])
    if len(g) < 2:
        return None
    A = np.c_[w, np.ones(len(w))]
    s, c = np.linalg.lstsq(A, d, rcond=None)[0]
    return dict(B_mm=float(s * W * 1000), kappa=float(s * W / B_nom), a_px=float(-c), gruppi=[int(x) for x in g], w=w.tolist(), d=d.tolist())


def rapporto_zone(cal_a, cal_b, segs):
    """Su feature naturali (coppie L-R dei segmenti dati): Z_a / Z_b per zona e fascia di Z_b (cal_b = riferimento)."""
    ra, rb = NO.Rett(cal_a), NO.Rett(cal_b)
    res = {}
    for s in segs:
        (a0, b0), (a1, b1) = NO._match_cache(s)
        for (ka, kb) in ((s["kp"][0][a0], s["kp"][1][b0]), (s["kp"][2][a1], s["kp"][3][b1])):
            if len(ka) == 0:
                continue
            zn = NO.zona_di(ka)
            La, Ra_ = ra.pts(ka, 1), ra.pts(kb, 2)
            Lb, Rb_ = rb.pts(ka, 1), rb.pts(kb, 2)
            da, db = La[:, 0] - Ra_[:, 0], Lb[:, 0] - Rb_[:, 0]
            ok = (db > 2.0) & (da > 0.5) & (np.abs(Lb[:, 1] - Rb_[:, 1]) < 3.0)
            Zb = rb.f * rb.B / np.where(ok, db, np.nan)
            Za = ra.f * ra.B / np.where(ok, da, np.nan)
            for z, zz, za in zip(zn[ok], Zb[ok], Za[ok]):
                for lo, hi in ((2, 4), (4, 8), (8, 15), (15, 30)):
                    if lo <= zz < hi:
                        res.setdefault((int(z), (lo, hi)), []).append(za / zz - 1)
    return res


def riassumi_rapporti(res):
    out = {}
    for (z, f), v in res.items():
        v = np.array(v)
        if len(v) >= 30:
            out.setdefault(f"{f[0]}-{f[1]} m", {})[NO.ZNAME[z]] = dict(n=int(len(v)), mediana_pct=round(100 * float(np.median(v)), 2), p90abs_pct=round(100 * float(np.percentile(np.abs(v), 90)), 2))
    return out


def main():
    import pickle
    ap = argparse.ArgumentParser()
    ap.add_argument("--dati", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B-design", type=float, default=200.0, help="baseline da progetto del case v6 (mm)")
    a = ap.parse_args()
    D = pickle.load(open(a.dati, "rb"))
    segs = segmenti(D["naturali"])
    train, test = segs[0::2], segs[1::2]
    verde = Calib.load(VERDE)
    nom = NA.nominale_da(TIPICO, a.B_design)
    out = dict(B_design_mm=a.B_design, segmenti_addestramento=len(train), segmenti_tenuti_fuori=len(test), B_verde_mm=float(np.linalg.norm(verde.T)) * 1000)
    # (1) dy stage
    rt0 = NO.Rett(nom)
    rs0 = [NO.rett_seg(rt0, s, catene=False) for s in train]
    th, n = NO.stima_epipolare(nom, rt0, rs0, train, NO.LIBERI)
    out["theta"] = {k: float(v) for k, v in th.items() if v}
    cand0 = NO.cand_da_theta(nom, th)
    # dy per zona sui fotogrammi TENUTI FUORI
    def dyz(cal):
        v = NO.verifica_zone(cal, test, 0.712)
        return [None if len(x) < 40 else round(NO.robusto_dy(x), 2) for x in v["dy"]], [None if len(x) < 40 else round(float(np.percentile(np.abs(x), 95)), 2) for x in v["dy"]]
    out["dy_tenuti_fuori"] = dict(nominale=dyz(nom), dopo_dy=dyz(cand0), verde=dyz(verde))
    # (2) marker come targhe
    rt1 = NO.Rett(cand0)
    M = misura_marker(rt1, D["pose_marker"])
    out["marker"] = dict(n_pose=len(M), per_gruppo={int(k): dict(n=sum(1 for m in M if m["multiplo"] == k), w_med=float(np.median([m["w"] for m in M if m["multiplo"] == k])),
                                                                 d_med=float(np.median([m["d"] for m in M if m["multiplo"] == k])), dy_med=float(np.median([m["dy"] for m in M if m["multiplo"] == k])))
                                                  for k in sorted({m["multiplo"] for m in M})})
    Bn = a.B_design / 1000.0
    fit = fit_taglia(M, Bn * rt1.B / Bn if False else rt1.B)
    out["fit_taglia"] = fit
    # varianti di candidata
    cand = {}
    cand["C0 nominale tipico (nessuna stima)"] = nom
    cand["C1 dy sul giro + baseline da progetto (kappa=1, a=0)"] = cand0
    # C2: baseline da progetto, d0 dalla taglia di tutti i marker (a = media(d_att - d_oss))
    d_att = np.array([rt1.B / W_MARKER * m["w"] for m in M]); d_oss = np.array([m["d"] for m in M])
    a2 = float(np.median(d_att - d_oss))
    cand["C2 dy + baseline da progetto + d0 dalla taglia"] = NO.candidato(cand0, np.zeros(5), 1.0, a2, f_rect=rt1.f)
    if fit:
        cand["C3 dy + baseline E d0 dalla taglia (3 distanze)"] = NO.candidato(cand0, np.zeros(5), fit["kappa"], fit["a_px"], f_rect=rt1.f)
    # C4: solo i marker lontani (>= 13 m) per la taglia (piu' sensibile al d0), baseline da progetto
    far = [m for m in M if m["multiplo"] >= 6]
    if far:
        a4 = float(np.median([rt1.B / W_MARKER * m["w"] - m["d"] for m in far]))
        cand["C4 dy + baseline da progetto + d0 dalla taglia del marker piu' lontano"] = NO.candidato(cand0, np.zeros(5), 1.0, a4, f_rect=rt1.f)
    out["a_px"] = dict(C2=a2)
    # confronto con la verde
    rep = {}
    for nome, c in cand.items():
        r = riassumi_rapporti(rapporto_zone(c, verde, test))
        # marker: Z della candidata contro la verde e contro i multipli (zero griglia -0,28 m)
        rc, rv = NO.Rett(c), NO.Rett(verde)
        zz = {}
        for p in D["pose_marker"]:
            Lc, Rc = rc.pts(p["angoli_A"], 1), rc.pts(p["angoli_B"], 2)
            Lv, Rv = rv.pts(p["angoli_A"], 1), rv.pts(p["angoli_B"], 2)
            Zc = rc.f * rc.B / np.mean(Lc[:, 0] - Rc[:, 0]) if np.mean(Lc[:, 0] - Rc[:, 0]) > 0.5 else np.nan
            Zv = rv.f * rv.B / np.mean(Lv[:, 0] - Rv[:, 0])
            zz.setdefault(p["multiplo"], []).append((Zc, Zv, p["vero_m"] - ZERO_GRIGLIA))
        rep[nome] = dict(rapporti_zona=r, marker={int(k): dict(Z_cand_m=round(float(np.nanmedian([x[0] for x in v])), 3), Z_verde_m=round(float(np.median([x[1] for x in v])), 3), Z_multiplo_meno_zero_m=round(v[0][2], 3),
                                                                 err_vs_verde_pct=round(100 * float(np.nanmedian([x[0] / x[1] - 1 for x in v])), 2), err_vs_multiplo_pct=round(100 * float(np.nanmedian([x[0] / x[2] - 1 for x in v])), 2))
                                                  for k, v in zz.items()})
        print("==", nome)
        for k, v in rep[nome]["marker"].items():
            print("   marker", k, v)
        for fascia, zs in r.items():
            print("   ", fascia, {z: (d["mediana_pct"], d["p90abs_pct"]) for z, d in zs.items() if z in ("alto-centro", "centro", "basso-centro", "basso-sx", "basso-dx")})
    out["confronto_con_verde"] = rep
    json.dump(out, open(a.out, "w"), indent=1, default=float)
    print("fit_taglia", fit)
    print("theta", out["theta"])
    print("dy tenuti fuori (robusto, p95 semplice): nominale", out["dy_tenuti_fuori"]["nominale"], "\n dopo dy", out["dy_tenuti_fuori"]["dopo_dy"], "\n verde", out["dy_tenuti_fuori"]["verde"])


if __name__ == "__main__":
    main()
