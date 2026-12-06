#!/usr/bin/env python3
"""ricalib_tutte_pose.py — ricalibrazione logger02 da TUTTE le pose + divergenza delle camere (Daniele 06/12 sera).

Daniele: "Ricalcola da tutte le pose, senza tralasciare nessuna posizione e inclinazione. Rifai un giro di calib e
vediamo se miglioriamo. Considera angolo di divergenza o inclinazione diversa delle cam per il montaggio."

Cosa cambia rispetto a calib_charuco_dual.py (giro delle 18:31, calib_logger02.20261206.json):
  1. TUTTE le pose ferme del tabellone entrano nel fit finale (prima: 89 di 141 nel fit, 43 tenute fuori per il gate,
     9 di guardia). Le pose si separano già a 4 px di spostamento (prima 12), così ogni inclinazione conta.
  2. La verifica NON butta viste: validazione incrociata a 5 blocchi di tempo — ogni posa è giudicata UNA volta da una
     calibrazione che non l'ha vista. Il dy per zona e la riproiezione escono così su tutte le 9 zone.
  3. DIVERGENZA / INCLINAZIONE fra le camere: dopo il fit sul tabellone si stima una piccola rotazione relativa
     (yaw = divergenza orizzontale, cambia la distanza; pitch = inclinazione, cambia il dy) dal marker A4 messo ogni
     2,17 m fino a 21,7 m (passi confermati da Daniele). Metà posizioni (alternate) per la stima, l'altra metà per la
     verifica, come da protocollo calib_logger02_20261205.md. Il tabellone da vicino non vede bene la divergenza:
     0,1 gradi sono ~2 px di disparità, 1% a 1 m ma 10% a 13 m.
  4. Prova indipendente dalla stereo: Z_lato = f * 0,180 m / lato del marker in px (non usa baseline né rotazioni).

|T| non viene MAI riscalato (D012). Uscita solo CANDIDATO: la sostituzione la decidono asmile-calib-critico e Daniele.

Uso: ricalib_tutte_pose.py --views-pkl agents/prove/calib_logger02_20261206/viste.pkl \
        --marker agents/prove/calib_logger02_20261206/marker_lontani_tutti.json \
        --vicini agents/prove/calib_logger02_20261206/controlli_lontani.json \
        --out logger/depth/calib_logger02.CANDIDATO_20261206_tuttepose.json
"""
import argparse, datetime, json, os, pickle, sys, time
import cv2
import numpy as np
from scipy.optimize import least_squares, minimize_scalar

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(QUI, "..", "logger", "depth"))
import calib_charuco_dual as ccd  # noqa: E402

W, H = 1280, 800
PASSO_M = 2.170
LATO_M = 0.180
VICINI_M = (1.0, 1.5, 2.0, 2.5, 3.0, 4.0)       # pose del tabellone dichiarate da Daniele


def log(*a):
    print(*a, flush=True)


# ------------------------------------------------------------------------------------------------ geometria
def rot(yaw_deg=0.0, pitch_deg=0.0):
    y, p = np.radians(yaw_deg), np.radians(pitch_deg)
    Ry = np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
    return Ry @ Rx


def rettifica(c, yaw=0.0, pitch=0.0):
    R = rot(yaw, pitch) @ c["R"]
    R1, R2, P1, P2, Q, _, _ = cv2.stereoRectify(c["K1"], c["D1"], c["K2"], c["D2"], (W, H), R, c["T"],
                                                flags=cv2.CALIB_ZERO_DISPARITY, alpha=0)
    return dict(R=R, R1=R1, R2=R2, P1=P1, P2=P2, f=float(P1[0, 0]), B=float(np.linalg.norm(c["T"])))


def misura_marker(c, S, mA, mB):
    rA = ccd.rect_points(c["K1"], c["D1"], S["R1"], S["P1"], np.asarray(mA, float))
    rB = ccd.rect_points(c["K2"], c["D2"], S["R2"], S["P2"], np.asarray(mB, float))
    d = float(np.mean(rA[:, 0] - rB[:, 0]))
    Z = S["f"] * S["B"] / d if d > 0 else float("nan")
    X = (rA[:, 0].mean() - S["P1"][0, 2]) * Z / S["f"]
    lato = float(np.mean([np.linalg.norm(rA[k] - rA[(k + 1) % 4]) for k in range(4)]))
    return dict(disp=d, dy=float(np.mean(rA[:, 1] - rB[:, 1])), Z=Z, dist=float(np.hypot(Z, X)), X=float(X),
                Z_lato=S["f"] * LATO_M / lato, lato=lato)


# ------------------------------------------------------------------------------------------------ pose tabellone
def tutte_le_pose(pkl, board, still_px, move_px):
    views, info = ccd.views_from_pkl(pkl, board, min_move_px=move_px, still_px=still_px)
    views, nd = ccd.drop_degenerate(views)
    views = [v for v in views if v["L"] is not None or v["R"] is not None]
    info["lati_meno_di_12_corner"] = nd
    return views, info


def fit_mono(views, key, flags):
    vs = [v for v in views if v[key] is not None]
    rms, K, D = ccd.calib_mono(vs, key, flags)
    return rms, K, D


def fit_calib(views, flags):
    rL, K1, D1 = fit_mono(views, "L", flags)
    rR, K2, D2 = fit_mono(views, "R", flags)
    rs, K1, D1, K2, D2, R, T, ns = ccd.stereo_fit(views, K1, D1, K2, D2, flags, joint=True)
    return dict(K1=K1, D1=D1, K2=K2, D2=D2, R=R, T=T.reshape(3, 1), rms_L=rL, rms_R=rR, rms_stereo=rs, n_stereo=ns)


def blocchi(n, k):
    """k blocchi di tempo contigui (le pose vicine nel tempo si somigliano: niente mescolamento)."""
    return [list(range(i * n // k, (i + 1) * n // k)) for i in range(k)]


def cv_valuta(views, flags, k, sq):
    """Validazione incrociata: ogni posa giudicata da una calibrazione che non l'ha vista. Ritorna riproiezione
    mono per camera e dy/scala per zona aggregati su tutti i blocchi."""
    eL, eR, dyz, scz, rs = [], [], [dict() for _ in range(9)], [[] for _ in range(9)], []
    for bi, idx in enumerate(blocchi(len(views), k)):
        fuori = [views[i] for i in idx]
        dentro = [views[i] for i in range(len(views)) if i not in set(idx)]
        c = fit_calib(dentro, flags)
        hL, _ = ccd.holdout_reproj([v for v in fuori if v["L"] is not None], "L", c["K1"], c["D1"])
        hR, _ = ccd.holdout_reproj([v for v in fuori if v["R"] is not None], "R", c["K2"], c["D2"])
        eL.append(hL["rms"]); eR.append(hR["rms"])
        st = ccd.stereo_pose_rms(fuori, c["K1"], c["D1"], c["K2"], c["D2"], c["R"], c["T"])
        rs.append(st["rms"])
        # dy per zona sulle pose tenute fuori
        S = rettifica(c)
        for v in fuori:
            cp = ccd.common_pts(v)
            if cp is None:
                continue
            obj, a, b = cp
            ra = ccd.rect_points(c["K1"], c["D1"], S["R1"], S["P1"], a)
            rb = ccd.rect_points(c["K2"], c["D2"], S["R2"], S["P2"], b)
            for z, dy in zip(ccd.zone_of(a), ra[:, 1] - rb[:, 1]):
                dyz[z].setdefault((bi, v["frame"]), []).append(float(dy))
        hs = ccd.holdout_stereo(fuori, c["K1"], c["D1"], c["K2"], c["D2"], c["R"], c["T"], sq)
        for z in range(9):
            if hs["scale_err_pct_median"][z] is not None:
                scz[z].append((hs["scale_err_pct_median"][z], hs["scale_n"][z]))
        log(f"      blocco {bi + 1}/{k}: fuori {len(fuori)} pose  riproiezione L {hL['rms']:.3f} R {hR['rms']:.3f}  "
            f"stereo {st['rms'] if st['rms'] is None else round(st['rms'], 3)} px")
    dz = ccd.dy_zone_stats(dyz)
    scala = [None if not s else float(np.average([x for x, _ in s], weights=[n for _, n in s])) for s in scz]
    f = lambda a: float(np.sqrt(np.nanmean(np.square([x for x in a if x is not None]))))
    return dict(rms_L=f(eL), rms_R=f(eR), rms_stereo=f(rs), dy=dz, scala_pct=scala)


# ------------------------------------------------------------------------------------------------ marker
def passo_da_lato(Z_lato, ordine):
    k = max(1, int(round(Z_lato / PASSO_M)))
    return k


def pose_lontane(js):
    out = []
    for p in json.load(open(js))["pose"]:
        k = int(round(p["Z_lato_grezzo_m"] / PASSO_M))
        if k < 2:
            continue
        out.append(dict(p, k=k, vero=k * PASSO_M))
    return out


def pose_vicine(js_controlli, cache_pkl):
    """Pose del marker attaccato al tabellone (parte 1 del protocollo): angoli grezzi mediani dalle rilevazioni."""
    if not (js_controlli and os.path.exists(js_controlli) and os.path.exists(cache_pkl)):
        return []
    det = pickle.load(open(cache_pkl, "rb"))
    out = []
    for p in json.load(open(js_controlli))["pose"]:
        if p["Z_stereo_m"] > 4.6:
            continue
        fr = [n for n in range(p["frame_da"], p["frame_a"] + 1) if n in det["A"] and n in det["B"]]
        if len(fr) < 3:
            continue
        out.append(dict(frame=[p["frame_da"], p["frame_a"]],
                        angoli_A=np.median([det["A"][n][1] for n in fr], 0).tolist(),
                        angoli_B=np.median([det["B"][n][1] for n in fr], 0).tolist()))
    return out


def stima_divergenza(c, lont, quali, con_pitch=True):
    """yaw (divergenza) dalle distanze, pitch (inclinazione) dal dy, sulle pose lontane `quali`."""
    def res(x):
        S = rettifica(c, x[0], x[1] if con_pitch else 0.0)
        r = []
        for i in quali:
            m = misura_marker(c, S, lont[i]["angoli_A"], lont[i]["angoli_B"])
            r.append(np.log(m["dist"] / lont[i]["vero"]) if np.isfinite(m["dist"]) else 1.0)
            if con_pitch:
                r.append(m["dy"] / 50.0)            # 0,5 px di dy pesano come 1% di distanza
        return np.array(r)
    s = least_squares(res, [0.0, 0.0], bounds=([-0.6, -0.6], [0.6, 0.6]))
    return float(s.x[0]), float(s.x[1] if con_pitch else 0.0)


def tabella_lontane(c, lont, yaw, pitch, quali_fit):
    S = rettifica(c, yaw, pitch)
    righe = []
    for i, p in enumerate(lont):
        m = misura_marker(c, S, p["angoli_A"], p["angoli_B"])
        righe.append(dict(k=p["k"], vero_m=round(p["vero"], 2), stereo_m=round(m["dist"], 3),
                          errore_pct=round(100 * (m["dist"] / p["vero"] - 1), 2), Z_lato_m=round(m["Z_lato"], 2),
                          dy_px=round(m["dy"], 3), disp_px=round(m["disp"], 2), n_A=p["n_A"], n_B=p["n_B"],
                          frame_A=p["frame_A"], uso="stima" if i in quali_fit else "VERIFICA"))
    return righe


def tabella_vicine(c, vic, yaw, pitch):
    S = rettifica(c, yaw, pitch)
    out = []
    for p in vic:
        m = misura_marker(c, S, p["angoli_A"], p["angoli_B"])
        nom = min(VICINI_M, key=lambda v: abs(v - m["Z_lato"]))
        out.append(dict(stereo_m=round(m["dist"], 3), Z_lato_m=round(m["Z_lato"], 3), posa_dichiarata_m=nom,
                        stereo_vs_lato_pct=round(100 * (m["dist"] / m["Z_lato"] - 1), 2), dy_px=round(m["dy"], 3)))
    return out


def riassunto_err(righe, uso=None):
    e = np.array([r["errore_pct"] for r in righe if uso is None or r["uso"] == uso])
    if not len(e):
        return None
    return dict(n=int(len(e)), media=round(float(e.mean()), 2), rms=round(float(np.sqrt((e ** 2).mean())), 2),
                max_abs=round(float(np.abs(e).max()), 2))


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--views-pkl", required=True); ap.add_argument("--marker", required=True)
    ap.add_argument("--vicini", default=None, help="controlli_lontani.json (pose del marker sul tabellone, 1-4 m)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--square-len", type=float, default=0.050); ap.add_argument("--marker-len", type=float, default=0.037)
    ap.add_argument("--still-px", type=float, default=3.0); ap.add_argument("--move-px", type=float, default=4.0)
    ap.add_argument("--modelli", default="std5,rational"); ap.add_argument("--blocchi", type=int, default=5)
    ap.add_argument("--altezza", type=float, default=0.712)
    ap.add_argument("--sessione", default="A 20261206_154405 / B 20261206_154653 (asmile-loggers/_calib/logger02_20261206)")
    a = ap.parse_args()
    assert "CANDIDATO" in os.path.basename(a.out), "solo CANDIDATO: la sostituzione la decide il critico"
    t0 = time.time()
    ccd.F0["v"] = ccd.UNITS["logger02"]["f0"]
    board = ccd.make_board(ccd.DEF_DICT, ccd.DEF_SX, ccd.DEF_SY, a.square_len, a.marker_len)

    log("[1] TUTTE le pose del tabellone (ferme, separate a %.0f px)..." % a.move_px)
    views, info = tutte_le_pose(a.views_pkl, board, a.still_px, a.move_px)
    nL = sum(v["L"] is not None for v in views); nR = sum(v["R"] is not None for v in views)
    nS = sum(ccd.common_pts(v) is not None for v in views)
    covL, vL = ccd.coverage(views, "L"); covR, vR = ccd.coverage(views, "R")
    log(f"    pose {len(views)} (sinistra {nL}, destra {nR}, stereo {nS}); prima: 141 pose, 89 nel fit")
    log("    corner per zona  L " + " ".join(f"{ccd.ZNAME[z]}:{covL[z]}" for z in range(9)))
    log("    corner per zona  R " + " ".join(f"{ccd.ZNAME[z]}:{covR[z]}" for z in range(9)))

    log(f"[2] modello lente scelto in validazione incrociata ({a.blocchi} blocchi di tempo, ogni posa giudicata una volta fuori dal fit)...")
    cvs = {}
    for m in a.modelli.split(","):
        log(f"    {m}:")
        cvs[m] = cv_valuta(views, ccd.MODELS[m], a.blocchi, a.square_len)
        log(f"    {m}: fuori-fit riproiezione L {cvs[m]['rms_L']:.3f} R {cvs[m]['rms_R']:.3f}  stereo {cvs[m]['rms_stereo']:.3f} px")
    scelto = min(cvs, key=lambda m: cvs[m]["rms_L"] + cvs[m]["rms_R"] + cvs[m]["rms_stereo"])
    log(f"    scelto: {scelto}")

    log("[3] fit finale su TUTTE le pose...")
    c = fit_calib(views, ccd.MODELS[scelto])
    log(f"    rms fit L {c['rms_L']:.3f} R {c['rms_R']:.3f} stereo {c['rms_stereo']:.3f} px, viste stereo {c['n_stereo']}, "
        f"|T| {1000 * np.linalg.norm(c['T']):.1f} mm")

    log("[4] divergenza (yaw) e inclinazione (pitch) fra le camere dal marker ogni 2,17 m...")
    lont = pose_lontane(a.marker)
    vic = pose_vicine(a.vicini, (a.vicini or "") + ".rilevazioni.pkl")
    ks = sorted(set(p["k"] for p in lont))
    log(f"    pose lontane {len(lont)} su passi {ks} ({[round(k * PASSO_M, 2) for k in ks]} m); pose vicine (marker sul tabellone) {len(vic)}")
    # metà per la stima, metà per la verifica: alternate DENTRO ogni passo, così ogni distanza c'è in entrambe
    fit_idx, per_k = [], {}
    for i, p in enumerate(lont):
        per_k.setdefault(p["k"], []).append(i)
    for k, ii in per_k.items():
        fit_idx += ii[0::2]
    ver_idx = [i for i in range(len(lont)) if i not in set(fit_idx)]
    varianti = {"solo tabellone (yaw 0, pitch 0)": (0.0, 0.0)}
    if len(fit_idx) >= 2:
        y1, _ = stima_divergenza(c, lont, fit_idx, con_pitch=False)
        varianti["divergenza (solo yaw)"] = (y1, 0.0)
        y2, p2 = stima_divergenza(c, lont, fit_idx, con_pitch=True)
        varianti["divergenza + inclinazione (yaw + pitch)"] = (y2, p2)
    ris = {}
    for nome, (yw, pt) in varianti.items():
        righe = tabella_lontane(c, lont, yw, pt, set(fit_idx))
        ris[nome] = dict(yaw_deg=round(yw, 4), pitch_deg=round(pt, 4), righe=righe,
                         verifica=riassunto_err(righe, "VERIFICA"), stima=riassunto_err(righe, "stima"),
                         tutte=riassunto_err(righe), vicine=tabella_vicine(c, vic, yw, pt),
                         board_stereo_rms=ccd.stereo_pose_rms(views, c["K1"], c["D1"], c["K2"], c["D2"],
                                                              rot(yw, pt) @ c["R"], c["T"])["rms"])
        v = ris[nome]["verifica"]
        log(f"    {nome:42s} yaw {yw:+.3f}°  pitch {pt:+.3f}°  VERIFICA {v}  tabellone rms {ris[nome]['board_stereo_rms']:.3f} px")
    # vince l'errore sulle pose di VERIFICA (mai usate nella stima); a parità (entro 0,3 punti) la più semplice
    ordine = list(varianti)
    def punteggio(n):
        v = ris[n]["verifica"]
        return 1e9 if v is None else v["rms"]
    best = ordine[0]
    for n in ordine[1:]:
        if punteggio(n) < punteggio(best) - 0.3:
            best = n
    yw, pt = varianti[best]
    log(f"    scelta: {best}")
    log("    tabella (scelta):")
    for r in ris[best]["righe"]:
        log(f"      passo x{r['k']:2d} = {r['vero_m']:5.2f} m   stereo {r['stereo_m']:6.2f}   errore {r['errore_pct']:+6.2f}%   "
            f"Z_lato {r['Z_lato_m']:6.2f}   dy {r['dy_px']:+.2f}   [{r['uso']}]")
    if ris[best]["vicine"]:
        e = np.array([r["stereo_vs_lato_pct"] for r in ris[best]["vicine"]])
        log(f"    vicine 1-4 m (stereo vs grandezza del marker): mediana {np.median(e):+.2f}%  n {len(e)}")

    log("[5] scarto verticale e scala per zona, fuori-fit (validazione incrociata, modello scelto):")
    dz, sc = cvs[scelto]["dy"], cvs[scelto]["scala_pct"]
    for z in range(9):
        log(f"    {ccd.ZNAME[z]:12s} dy p50 {dz['dy_abs_p50'][z] if dz['dy_abs_p50'][z] is None else round(dz['dy_abs_p50'][z], 2)}  "
            f"p95 per vista {dz['dy_patch_abs_p95'][z] if dz['dy_patch_abs_p95'][z] is None else round(dz['dy_patch_abs_p95'][z], 2)}  "
            f"(punti {dz['dy_n'][z]}, viste {dz['dy_patch_n'][z]})  scala {sc[z] if sc[z] is None else round(sc[z], 2)}%")

    # ------------------------------------------------------------------ verdetto (gate del protocollo 05/12)
    S = rettifica(c, yw, pt)
    v = ris[best]["verifica"]
    sotto10 = [r for r in ris[best]["righe"] if r["uso"] == "VERIFICA" and r["vero_m"] < 10]
    rossi = []
    if not sotto10 or max(abs(r["errore_pct"]) for r in sotto10) > 2.0:
        rossi.append("errore > 2% sotto i 10 m sulle pose di VERIFICA")
    p95z = [x for x in dz["dy_patch_abs_p95"] if x is not None]
    p50z = [x for x in dz["dy_abs_p50"] if x is not None]
    if not p95z or max(p95z) >= 1.0 or max(p50z) >= 0.5:
        rossi.append("dy fuori-fit: p50 >= 0,5 o p95 >= 1 px in qualche zona")
    zone_vuote = [ccd.ZNAME[z] for z in range(9) if dz["dy_patch_n"][z] < 3]
    if zone_vuote:
        rossi.append("zone con meno di 3 viste fuori-fit: " + ", ".join(zone_vuote))
    Tm = float(np.linalg.norm(c["T"]))
    oltre10 = [r for r in ris[best]["righe"] if r["uso"] == "VERIFICA" and r["vero_m"] >= 10]
    avvisi = ["dy su sessione diversa (un giro dopo la calibrazione) ancora da misurare: monitor_calib.py al prossimo giro",
              "lato quadretto 50 mm da rimisurare col calibro (critico 06/12: 50,72 mm = scala +1,4%)"]
    if oltre10:
        avvisi.append("oltre 10 m (solo informativo): errore max %.1f%% su %d pose" % (max(abs(r["errore_pct"]) for r in oltre10), len(oltre10)))
    verde = not rossi
    log("[6] " + ("GATE VERDE" if verde else "GATE ROSSO"))
    for r in rossi:
        log("    - " + r)
    for r in avvisi:
        log("    ~ " + r)

    cal = dict(K_left=c["K1"].tolist(), dist_left=np.asarray(c["D1"]).ravel().tolist(),
               K_right=c["K2"].tolist(), dist_right=np.asarray(c["D2"]).ravel().tolist(),
               R=S["R"].tolist(), T=c["T"].ravel().tolist(), size=[W, H], baseline_mm=1000 * Tm, order="LR",
               flip180=False, d0_px=0.0, focal_rect_px=S["f"],
               method=(f"ricalib_tutte_pose.py: ChArUco 11x8 lato {a.square_len * 1000:.1f} mm, TUTTE le {len(views)} pose ferme nel fit, "
                       f"modello {scelto} scelto in validazione incrociata a {a.blocchi} blocchi; poi {best}: "
                       f"yaw {yw:+.4f} gradi, pitch {pt:+.4f} gradi applicati a R, stimati su metà delle pose del marker "
                       f"ogni 2,17 m (verificati sull'altra metà). T NON riscalata."),
               valid_for="SOLO logger02 con QUESTO set di camere come montate al momento della sessione. Mai fallback su altre unità.",
               camera_hw=ccd.UNITS["logger02"]["hw"],
               stato=f"CANDIDATO in attesa di asmile-calib-critico e della firma di Daniele. Gate script: {'VERDE' if verde else 'ROSSO'}.",
               gate_script="VERDE" if verde else "ROSSO", timestamp=datetime.datetime.now().isoformat(timespec="seconds"),
               version="20261206_tuttepose", cam_height_m=a.altezza, sessione=a.sessione,
               divergenza=dict(yaw_deg=yw, pitch_deg=pt, variante=best),
               verifiche=dict(pose_tabellone=len(views), fuori_fit_rms_px=dict(L=round(cvs[scelto]["rms_L"], 3),
                              R=round(cvs[scelto]["rms_R"], 3), stereo=round(cvs[scelto]["rms_stereo"], 3)),
                              marker_verifica=v, T_mm=round(1000 * Tm, 1)))
    json.dump(cal, open(a.out, "w"), indent=2, ensure_ascii=False)
    rep = dict(unit="logger02", info=info, n_pose=len(views), n_L=nL, n_R=nR, n_stereo=nS,
               copertura=dict(L=covL.tolist(), R=covR.tolist()), cv=cvs, scelto=scelto,
               fit_finale=dict(rms_L=c["rms_L"], rms_R=c["rms_R"], rms_stereo=c["rms_stereo"], T_mm=1000 * Tm),
               divergenza=ris, scelta_divergenza=best, gate=dict(verde=verde, rossi=rossi, avvisi=avvisi),
               secondi=round(time.time() - t0))
    json.dump(rep, open(a.out + ".report.json", "w"), indent=1, default=float, ensure_ascii=False)
    log(f"    -> {a.out} (+ .report.json)  [{rep['secondi']} s]")


if __name__ == "__main__":
    main()
