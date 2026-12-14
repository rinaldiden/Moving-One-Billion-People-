"""episodi_giro_1112.py — Daniele 14/12: «fammi vedere» i muri (dove ho frenato io e Asmile no), le macchine (bisognava frenare?),
i muri visti e mancati. Legge i dati gia' fatti da confronto_giro_comandato.py (analisi.json, maestro_*.jsonl a 1 Hz, dati_*.json e
video_*.mp4 della pagina) e scrive episodi.html + fotogrammi nella cartella della pagina (http://localhost:8765/casi/session_20261211_143045/episodi.html).

Muro, regola di Daniele 14/12: muro che resta DI LATO (vado parallelo, via dritta, argine) = non e' pericolo, al massimo sterzo;
muro che ENTRA nel corridoio davanti (prima non c'era, poi si') = frenare. Qui: muro del maestro "davanti" se si sovrappone al
corridoio vero (+-0,65 m attorno al percorso che Daniele ha fatto davvero) per almeno 0,30 m entro 6 m; "di lato" se resta fuori
dal corridoio entro 1,2 m dal bordo. Uso: ~/.asmile_depth_venv/bin/python training/virtuale/episodi_giro_1112.py
"""
import datetime
import html
import json
import os
import re
import subprocess

import cv2

ASM = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = os.path.join(ASM, "asmile-loggers", "_maestro_giro_1112")
P = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261211_143045")
IMG = P
HW = 0.65


def ora(ts):
    return datetime.datetime.fromtimestamp(1796995849.3 - 1072.9306 + ts).strftime("%H:%M:%S")


A = json.load(open(os.path.join(B, "analisi.json")))
PEZZI = json.load(open(os.path.join(P, "pezzi.json")))
DATI = {p["nome"]: json.load(open(os.path.join(P, f"dati_{p['nome']}.json"))) for p in PEZZI}
MAE = []
for p in PEZZI:
    f = os.path.join(B, f"maestro_{p['nome']}.jsonl")
    if os.path.exists(f):
        MAE += [dict(json.loads(l), pezzo=p["nome"]) for l in open(f)]
MAE.sort(key=lambda m: m["t_ms"])


def pezzo_di(t):
    for p in PEZZI:
        if p["t0"] - 0.2 <= t <= p["t1"] + 0.2:
            return p
    return None


def asmile_a(t):
    p = pezzo_di(t)
    if not p:
        return None
    D = DATI[p["nome"]]; S = D["stringhe"]
    i = min(range(len(D["t"])), key=lambda k: abs(D["t"][k] / 1000.0 - t))
    return dict(i=i, pezzo=p["nome"], v=D["v"][i], az=S[D["az"][i]], reg=S[D["reg"][i]], mot=S[D["mot"][i]], ang=D["ang"][i], deg=D["deg"][i])


def muri(m):
    out = []
    for o in m.get("oggetti", []):
        if o.get("c") != "muro" or o.get("d") is None or o["d"] > 8:
            continue
        sovr = min(o["xr1"], HW) - max(o["xr0"], -HW)
        lato = "davanti" if sovr >= 0.30 and o["d"] <= 6 else ("di lato" if (o["xr0"] >= HW and o["xr0"] < HW + 1.2) or (o["xr1"] <= -HW and o["xr1"] > -HW - 1.2) else ("tocca" if sovr > 0 else None))
        if lato:
            out.append(dict(n=o["n"], d=o["d"], xr0=o["xr0"], xr1=o["xr1"], lato=lato, sovr=round(max(sovr, 0), 2)))
    return out


def maestro_vicino(t, dt=0.6):
    c = [m for m in MAE if abs(m["t_ms"] / 1000.0 - t) <= dt]
    return min(c, key=lambda m: abs(m["t_ms"] / 1000.0 - t)) if c else None


def fotogrammi(nome, t_list):
    os.makedirs(IMG, exist_ok=True)
    out = []
    for t in t_list:
        a = asmile_a(t)
        if not a:
            out.append(None); continue
        fn = f"ep_{nome}_{int(t * 10)}.jpg"
        if not os.path.exists(os.path.join(IMG, fn)):
            cap = cv2.VideoCapture(os.path.join(P, f"video_{a['pezzo']}.mp4"))
            cap.set(cv2.CAP_PROP_POS_FRAMES, a["i"]); ok, fr = cap.read(); cap.release()
            if not ok:
                out.append(None); continue
            cv2.imwrite(os.path.join(IMG, fn), fr, [cv2.IMWRITE_JPEG_QUALITY, 80])
        out.append(fn)
    return out


# ---------------------------------------------------------------- corridoi nel video (Daniele 14/12: «manca il corridoio che segnava Asmile»)
_COR = {}


def _geo():
    """corridoio di BORDO rigiocato coi sensori del giro (stesso modulo pi/autonomous/corridoio.py, stessi encoder/giroscopio, zero
    sterzo dell'epoca 10/12: quindi COI SALTI dello zero, come l'ha visto Asmile) + percorso VERO (ruota + giroscopio nei secondi dopo)
    + proiezione sull'immagine di sinistra del video (rettificata, ritaglio d'ingresso di bordo)."""
    if _COR:
        return _COR
    import math
    import sys
    import numpy as np
    sys.path[:0] = [os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "pi", "steering"), os.path.join(ASM, "logger", "depth"),
                    os.path.join(ASM, "training", "virtuale")]
    import confronto_giro_comandato as CG
    import sterzo_calib as SC
    from corridoio import Corridoio
    from stereo_common import Calib
    from asmile.ingresso import CROP
    D = CG.sensori()
    raw = []
    import csv as _csv
    for r in _csv.DictReader(open(CG.SENS, errors="ignore")):
        try:
            raw.append((float(r["t_ms"]) / 1000.0, float(r["enc_steer_raw"])))
        except (ValueError, KeyError, TypeError):
            pass
    raw = np.array(raw); raw = raw[raw[:, 0] > 1000]
    cor = Corridoio("asmile-001", calib=SC.calib("2026-12-11T14:30:00"))
    st = np.interp(D["t"], raw[:, 0], raw[:, 1])
    K_, O_ = [], []
    for t, sr, v, gz in zip(D["t"], st, D["v"], D["gz"]):
        cor.update(t, int(sr), v, gz); K_.append(cor.k); O_.append(cor.orizzonte)
    cal = Calib.load(os.path.join(ASM, "logger", "depth", "calib_asmile-001.json")); RR = cal.rectify()
    K = RR["P1"][:3, :3].astype(float)
    mont = json.load(open(os.path.join(ASM, "config", "montaggio_camera_001.json")))
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; PW, PH = 640, 400; sc = PW / cw; oy = (PH - int(ch * sc)) // 2
    HC, PI_ = mont["altezza_m"], math.radians(mont["pitch_deg"])

    def proj(X, Z):
        zc = Z * math.cos(PI_) + HC * math.sin(PI_); yc = HC * math.cos(PI_) - Z * math.sin(PI_)
        if zc < 0.3:
            return None
        return int((K[0, 0] * X / zc + K[0, 2] - x0) * sc), int((K[1, 1] * yc / zc + K[1, 2] - y0) * sc + oy)
    _COR.update(D=D, t=D["t"], k=np.array(K_), oriz=np.array(O_), proj=proj, CG=CG, np=np, par=cor.par, hw=cor.hw, muso=cor.muso)
    return _COR


def _poli(z, x, hw, smin, smax):
    """sagoma larga 2*hw lungo il percorso (z, x) in ORDINE di strada (anche nei tornanti, niente ordinamento per z), da smin a smax metri"""
    G = _geo(); np = G["np"]
    z = np.asarray(z, float); x = np.asarray(x, float)
    if len(z) < 3:
        return None
    s_ = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(z), np.diff(x)))])
    if s_[-1] < smin + 0.5:
        return None
    ss = np.linspace(smin, min(smax, s_[-1]), 40)
    zs, xs = np.interp(ss, s_, z), np.interp(ss, s_, x)
    dz, dx = np.gradient(zs), np.gradient(xs); nn = np.hypot(dz, dx) + 1e-9
    nz, nx = -dx / nn, dz / nn                      # normale verso destra nel piano (x, z)
    sx = [G["proj"](a - hw * nx_, b - hw * nz_) for a, b, nx_, nz_ in zip(xs, zs, nx, nz)]
    dxs = [G["proj"](a + hw * nx_, b + hw * nz_) for a, b, nx_, nz_ in zip(xs, zs, nx, nz)]
    pts = [q for q in sx if q] + [q for q in dxs[::-1] if q]
    return np.array(pts, np.int32) if len(pts) >= 4 else None


def _vero(t, smax=16.0):
    """percorso VERO in ordine di strada: ruota + giroscopio dopo t (come confronto_giro_comandato.percorso_vero, senza ordinare per z)"""
    G = _geo(); np = G["np"]; D = G["D"]
    i0 = int(np.searchsorted(D["t"], t)); i0 = min(i0, len(D["t"]) - 2)
    j = min(int(np.searchsorted(D["s"], D["s"][i0] + smax + 1)), int(np.searchsorted(D["t"], t + 12.0)), len(D["t"]) - 1)
    if j <= i0 + 2:
        return np.array([0.0, smax]), np.array([0.0, 0.0])
    tt = D["t"][i0:j]; ds = np.diff(D["s"][i0:j], prepend=D["s"][i0])
    yaw = np.cumsum(np.radians(-(D["gz"][i0:j] - 0.2)) * np.diff(tt, prepend=tt[0]))
    return np.concatenate([[0.0], np.cumsum(ds * np.cos(yaw))]), np.concatenate([[0.0], np.cumsum(ds * np.sin(yaw))])


def disegna_corridoi(img, t):
    """GIALLO = corridoio di Asmile (dove pensava di andare, 1,30 m, fino al suo orizzonte); VERDE = dove sei andato davvero."""
    G = _geo(); np = G["np"]
    i = int(np.searchsorted(G["t"], t)); i = min(max(i, 0), len(G["t"]) - 1)
    k, oriz = float(G["k"][i]), float(G["oriz"][i]); ds = G["par"]["ds_m"]; L = G["par"]["L_decadimento_m"]
    n = int(16 / ds) + 2; ss = (np.arange(n) + 0.5) * ds
    psi = np.cumsum(k * np.exp(-ss / L)) * ds
    za = np.concatenate([[0.0], np.cumsum(np.cos(psi)) * ds]); xa = np.concatenate([[0.0], np.cumsum(np.sin(psi)) * ds])
    zv, xv = _vero(t)
    zmax = max(oriz, 8.0)
    pv = _poli(zv, xv, G["hw"], G["muso"] + 0.5, zmax)
    pa = _poli(za, xa, G["hw"], G["muso"] + 0.5, zmax)
    if pa is not None:
        over = img.copy(); cv2.fillPoly(over[:, :640], [pa], (0, 220, 255)); cv2.addWeighted(over, 0.25, img, 0.75, 0, dst=img)
        cv2.polylines(img[:, :640], [pa], True, (0, 220, 255), 2, cv2.LINE_AA)
    if pv is not None:
        cv2.polylines(img[:, :640], [pv], True, (60, 255, 60), 2, cv2.LINE_AA)
    a = asmile_a(t) or {}
    for y, s_, c in ((PH_TXT, f"GIALLO Asmile: curva {k:+.3f} 1/m, manubrio letto {a.get('deg', 0):+.1f} gradi", (0, 220, 255)),
                     (PH_TXT + 18, "VERDE: dove sei andato davvero", (60, 255, 60))):
        cv2.putText(img, s_, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(img, s_, (8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)


PH_TXT = 46


def clip(t0, prima=4.0, dopo=2.5):
    """video dell'episodio (Daniele 14/12: «voglio vedere i video»), da t0-4 s a t0+2,5 s, coi due corridoi disegnati"""
    a = asmile_a(t0)
    if not a:
        return None
    fn = f"ep_c_{int(t0 * 10)}.mp4"
    if not os.path.exists(os.path.join(IMG, fn)):
        D = DATI[a["pezzo"]]
        i0 = max(0, a["i"] - int(prima * D["fps"])); i1 = min(len(D["t"]) - 1, a["i"] + int(dopo * D["fps"]))
        cap = cv2.VideoCapture(os.path.join(P, f"video_{a['pezzo']}.mp4")); cap.set(cv2.CAP_PROP_POS_FRAMES, i0)
        w = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "1280x400", "-r", "15", "-i", "-",
                              "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                              os.path.join(IMG, fn)], stdin=subprocess.PIPE)
        for i in range(i0, i1 + 1):
            ok, fr = cap.read()
            if not ok:
                break
            disegna_corridoi(fr, D["t"][i] / 1000.0)
            w.stdin.write(fr.tobytes())
        cap.release(); w.stdin.close(); w.wait()
    return fn


AZ = {"niente": "niente", "allerta": "solo attenzione (nessuna azione)", "sterzo_correzione": "correzione di sterzo",
      "rallenta": "rallentare", "frena_dolce": "frenata dolce", "stop_linea": "fermarsi allo stop", "emergenza": "FRENATA D'EMERGENZA"}
OPZ = {"muro": ["Asmile doveva frenare (muro che entra davanti)", "muro di lato: bastava lo sterzo / niente", "ho frenato per altro (curva, incrocio, persona...)",
                "Asmile ha fatto giusto"],
       "auto": ["bisognava frenare", "bastava rallentare", "bastava sterzare / spostarsi", "niente da fare (macchina di lato o ferma lontano)"]}
OPZ_M = ["il maestro ha visto giusto", "il maestro ha visto male (spiega nella nota)"]
EPISODI = []


def linea_tempo(t0, campo_az, campo_mot, campo_reg=None, prima=4.0, dopo=1.0):
    """le decisioni che cambiano nella finestra, con l'ora: [(ora, azione, regola, motivo)]"""
    out, ult = [], None
    for k in range(int((t0 - prima) * 15), int((t0 + dopo) * 15)):
        p = pezzo_di(k / 15.0)
        if not p:
            continue
        D = DATI[p["nome"]]; S = D["stringhe"]
        i = int(round((k / 15.0 - D["t"][0] / 1000.0) * D["fps"]))
        if not 0 <= i < len(D["t"]):
            continue
        az = S[D[campo_az][i]]; mot = S[D[campo_mot][i]]; rg = S[D[campo_reg][i]] if campo_reg else ""
        if (az, rg) != ult:
            out.append((D["t"][i] / 1000.0, az, rg, mot)); ult = (az, rg)
    return out


def blocco_tempo(lt, t0, n=7):
    if len(lt) > n:
        lt = lt[:2] + [None] + lt[-(n - 3):]
    r = []
    for x in lt:
        if x is None:
            r.append("<li>...</li>"); continue
        t, az, rg, mot = x
        r.append(f"<li><span class=t>{ora(t)} ({t - t0:+.1f} s)</span> <b>{html.escape(AZ.get(az, az))}</b>"
                 f"{' [' + html.escape(rg) + ']' if rg and rg != '-' else ''} {html.escape(mot or '')}</li>")
    return "<ul>" + "".join(r) + "</ul>"


def scheda(titolo, t0, giudizio, tipo="muro"):
    n = 9000 + len(EPISODI)
    ts = [t0 - 2.0, t0 - 1.0, t0, t0 + 0.7]
    fs = fotogrammi(f"e{int(t0)}", ts)
    v = clip(t0)
    # ASMILE: cosa ha deciso (regole) e cosa ha fatto davvero (freno, sterzo)
    la = linea_tempo(t0, "az", "mot", "reg")
    angs = []
    for k in range(int((t0 - 4) * 15), int((t0 + 1) * 15)):
        a = asmile_a(k / 15.0)
        if a:
            angs.append(a["ang"])
    amax = max(angs) if angs else 0
    corse = [c for c in A["corse_sterzo"] if t0 - 4 <= c["t0"] <= t0 + 1]
    fatto = [f"freno: massimo {amax:.0f}°" + (" (la pinza morde da 35°: <b>non ha frenato davvero</b>)" if 0 < amax < 35 else
                                            " (<b>nessuna frenata</b>)" if amax == 0 else " (ha frenato)")]
    if 1985.0 <= t0 <= 2316.0:
        fatto.append("<b>limiter muto: il freno non eseguiva niente</b>")
    for c in corse:
        fatto.append(f"sterzo {ora(c['t0'])}: verso {c['lato']} [{c['regola']}], chiesti {c['gradi_chiesti']:.0f}°, fatti {c['gradi_fatti']:+.1f}° ({c['esito'].lower()})")
    if not corse:
        fatto.append("sterzo: nessuna corsa")
    # MAESTRO: cosa avrebbe fatto e perche'
    lm = linea_tempo(t0, "m_az", "m_perche")
    mm = maestro_vicino(t0, 1.0)
    vis = "; ".join(f"{w['n']} a {w['d']} m {w['lato']}" for w in muri(mm)) if mm else ""
    mob = "; ".join(f"{o['n']} a {o['d']} m {'al centro' if o.get('centro') else ('nel corridoio' if o.get('dentro') else 'fuori')}"
                    for o in (mm or {}).get("oggetti", []) if o.get("c") in ("persona", "bici", "veicolo", "animale") and o.get("d") and o["d"] <= 10)
    # TU
    fr = [e for e in A["interventi_freno_daniele"] if t0 - 4 <= e["t0"] <= t0 + 1]
    st = [e for e in A["interventi_sterzo_daniele"] if t0 - 4 <= e["t0"] <= t0 + 1 and e.get("daniele")]
    tu = [f"{ora(e['t0'])} hai frenato: {e['v0']} -> {e['v1']} km/h (decel {e['dec_picco']} m/s²)" for e in fr] or ["non hai frenato"]
    tu += [f"{ora(e['t0'])} sterzo: {e['daniele']}" for e in st[:3]]
    a0 = asmile_a(t0) or {}
    EPISODI.append(dict(n=n, tipo=tipo, t=t0, ora=ora(t0), titolo=re.sub("<.*?>", "", titolo), giudizio_auto=re.sub("<.*?>", "", giudizio),
                        asmile=[f"{ora(x[0])} {x[1]} {x[2]} {x[3]}" for x in la], asmile_freno_max=amax,
                        maestro=[f"{ora(x[0])} {x[1]} {x[3]}" for x in lm], daniele=tu, v_ms=a0.get("v")))
    celle = []
    for t, f in zip(ts, fs):
        celle.append(f"<figure>{f'<img src={f} loading=lazy>' if f else ''}<figcaption>{ora(t)} ({t - t0:+.1f} s)</figcaption></figure>")
    opz = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in OPZ[tipo])
    opm = "".join(f"<label><input type=radio name=m{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in OPZ_M)
    return (f"<section id=e{n}><h3>{html.escape(titolo)}</h3>"
            + (f"<p class=k><span style='color:#ffdc00'>GIALLO</span> = il corridoio di Asmile (dove pensava di andare, dal manubrio letto e dal giroscopio); <span style='color:#3f3'>VERDE</span> = dove sei andato davvero.</p><video src={v} poster={fs[2]} controls preload=none playsinline></video>" if v else "")
            + f"<p class=k>video da {ora(t0 - 4)} a {ora(t0 + 2.5)}: il momento è a 4 s. Sinistra = cosa vede Asmile, destra = cosa vede il maestro.</p>"
            f"<div class=tre><div class=col><h4>ASMILE ha deciso</h4>{blocco_tempo(la, t0)}<h4>ASMILE ha fatto</h4><ul>{''.join(f'<li>{x}</li>' for x in fatto)}</ul></div>"
            f"<div class=col><h4>MAESTRO avrebbe fatto</h4>{blocco_tempo(lm, t0)}<p class=k>vede: {html.escape(vis or 'nessun muro vicino')}"
            f"{('<br>' + html.escape(mob)) if mob else ''}</p></div>"
            f"<div class=col><h4>TU hai fatto</h4><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in tu)}</ul>"
            f"<h4>prima idea mia</h4><p class=g>{giudizio}</p></div></div>"
            f"<div class=voto><b>La tua:</b> {opz}<br><b>Maestro:</b> {opm}<br>"
            f"<textarea id=n{n} placeholder='cosa doveva fare Asmile qui (se vuoi)'></textarea>"
            f"<span id=s{n} class=k></span></div>"
            f"<details><summary>fotogrammi</summary><div class=row>{''.join(celle)}</div></details></section>")


# ---------------------------------------------------------------- 1. muri dove Daniele ha frenato e Asmile no
sez_muri, conta = [], {"davanti": 0, "di lato": 0, "niente": 0}
for e in A["interventi_freno_daniele"]:
    if e["asmile_frenava"] and e["angolo_asmile"] >= 35:
        continue
    t0 = e["t0"]
    ms = [m for m in MAE if t0 - 3.0 <= m["t_ms"] / 1000.0 <= t0 + 0.5]
    ws = [w for m in ms for w in muri(m)]
    dav = [w for w in ws if w["lato"] == "davanti"]
    prima = [w for m in MAE if t0 - 5.0 <= m["t_ms"] / 1000.0 < t0 - 2.5 for w in muri(m) if w["lato"] == "davanti"]
    if dav:
        g = "davanti"; giud = (f"<b>MURO CHE ENTRA DAVANTI</b>: {dav[0]['n']} a {min(w['d'] for w in dav):.1f} m nel corridoio "
                               f"({'non c era 3-5 s prima' if not prima else 'gia davanti anche 3-5 s prima'}): <b>qui Asmile doveva frenare</b>.")
    elif any(w["lato"] == "di lato" for w in ws):
        g = "di lato"; giud = "Muri solo DI LATO (parallelo): per la tua regola non e' una frenata. Hai frenato per altro (curva, incrocio, persona?)."
    else:
        g = "niente"; giud = "Il maestro non vede muri vicini qui: la frenata e' per altro (guarda i fotogrammi)."
    conta[g] += 1
    sez_muri.append((g, scheda(f"{ora(t0)} — hai frenato tu: {e['v0']} -> {e['v1']} km/h (decel {e['dec_picco']} m/s²)"
                               + (" — LIMITER MUTO" if 1985.0 <= t0 <= 2316.0 else ""), t0, giud, "muro")))
sez_muri.sort(key=lambda x: ["davanti", "di lato", "niente"].index(x[0]))

# ---------------------------------------------------------------- 2. macchine viste dal maestro (vicine, nel percorso vero)
sez_auto, visti = [], []
ep = []
for x in A["maestro_vs_asmile"]:
    o = x.get("oggetto") or {}
    if o.get("c") == "veicolo" and o.get("d") is not None and o["d"] <= 6 and o.get("dentro"):
        if ep and x["t"] - ep[-1][-1]["t"] <= 2.5:
            ep[-1].append(x)
        else:
            ep.append([x])
for grp in ep:
    x = min(grp, key=lambda y: y["oggetto"]["d"]); o = x["oggetto"]
    m = maestro_vicino(x["t"]); v = (m or {}).get("v", 0) or 0
    lato = "al CENTRO del tuo percorso" if o["centro"] else ("nel corridoio, sul lato " + ("sinistro" if (o["xr0"] + o["xr1"]) < 0 else "destro"))
    asm = sorted(set(a for y in grp for a in y["asmile"]))
    dfr = [e for e in A["interventi_freno_daniele"] if abs(e["t0"] - x["t"]) <= 3]
    giud = (f"{o['n']} a {o['d']:.1f} m, {lato} (da {o['xr0']:+.2f} a {o['xr1']:+.2f} m dal centro del percorso vero, corridoio +-0,65), "
            f"bici a {v * 3.6:.0f} km/h. Asmile: {', '.join(asm)}. Tu: {'hai frenato' if dfr else 'non hai frenato'}. ")
    giud += ("<b>Da frenare</b>: al centro e vicina." if o["centro"] and o["d"] <= 4.5 else
             "Probabilmente <b>basta lo sterzo/rallentare</b> (di lato o lontana)." if not o["centro"] else "Al centro ma oltre 4,5 m: rallentare.")
    sez_auto.append(scheda(f"{ora(x['t'])} — macchina", x["t"], giud, "auto"))

# ---------------------------------------------------------------- 3. muri visti e mancati (tutto il giro, maestro a 1 Hz)
ep, cur = [], None
for m in MAE:
    if (m.get("v") or 0) < 1.0:
        continue
    dav = [w for w in muri(m) if w["lato"] == "davanti" and w["d"] <= 4.0]
    t = m["t_ms"] / 1000.0
    if dav:
        if cur and t - cur["t1"] <= 1.5:
            cur["t1"] = t; cur["w"] += dav
        else:
            cur = dict(t0=t, t1=t, w=dav); ep.append(cur)
righe3 = []
for c in ep:
    azs = set()
    for k in range(int((c["t0"] - 1.0) * 15), int((c["t1"] + 0.5) * 15)):
        a = asmile_a(k / 15.0)
        if a:
            azs.add(a["az"])
    w = min(c["w"], key=lambda w: w["d"])
    vista = bool(azs & {"frena_dolce", "emergenza", "stop_linea", "rallenta"})
    dfr = any(c["t0"] - 2 <= e["t0"] <= c["t1"] + 1 for e in A["interventi_freno_daniele"])
    righe3.append((vista, c, w, azs, dfr))
sez3 = [scheda(f"{ora(c['t0'])} — muro davanti a {w['d']:.1f} m ({w['n']}): Asmile {'LO VEDE (frena/rallenta)' if vista else 'NON frena'}"
               + (", tu hai frenato" if dfr else ", tu non hai frenato"), c["t0"],
               f"Azioni di Asmile nel tratto: {', '.join(sorted(azs))}. Muro {w['xr0']:+.2f}..{w['xr1']:+.2f} m, sovrapposto al corridoio per {w['sovr']} m.", "muro")
        for vista, c, w, azs, dfr in sorted(righe3, key=lambda r: (r[0], r[1]["t0"]))]
n_vis = sum(r[0] for r in righe3)

CSS = """body{font:15px system-ui;margin:16px;background:#111;color:#eee}h2{margin-top:36px;color:#9cf}section{border-top:2px solid #444;padding:10px 0 18px}
video{width:100%;max-width:1280px;display:block;margin:6px 0}.row{display:flex;gap:6px;overflow-x:auto}figure{margin:0;flex:0 0 auto;width:640px}
img{width:640px;display:block}figcaption,.k{font-size:12px;color:#aaa}.g{color:#ffd27a}.t{color:#888;font-size:12px}
.tre{display:flex;gap:10px;flex-wrap:wrap}.col{flex:1 1 360px;background:#1b1b1b;border-radius:6px;padding:6px 10px}
.col h4{margin:6px 0 2px;color:#7fd}ul{margin:2px 0;padding-left:18px}li{margin:2px 0}
.voto{background:#202a20;border-radius:6px;padding:8px 10px;margin-top:8px}.voto label{display:inline-block;margin:3px 12px 3px 0}
textarea{width:100%;max-width:900px;height:44px;margin-top:6px;background:#111;color:#eee;border:1px solid #555}
button{margin-top:6px;padding:6px 16px;font-size:15px}.fatto{outline:2px solid #3a3}"""
JS = """<script>
const BASE = location.pathname.replace(/[^/]*$/, '');
function val(nome){ const x = document.querySelector('input[name='+nome+']:checked'); return x ? x.value : null; }
async function salva(n){
  const motivo = val('r'+n), m = val('m'+n), nota = document.getElementById('n'+n).value;
  if(!motivo && !m && !nota) return;
  const body = {frenata: n, motivo: motivo, nota: JSON.stringify({maestro: m, nota: nota, pagina: 'episodi'})};
  const r = await fetch(BASE + 'risposta', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  document.getElementById('s'+n).textContent = r.ok ? 'salvato ✓' : 'NON salvato';
  if(r.ok) document.getElementById('e'+n).classList.add('fatto'); conta();
}
// Daniele 14/12: «la mia risposta la deve segnare senza che io prema salva»: salva da sola a ogni scelta e mentre scrivi
const _tm = {};
document.addEventListener('change', ev => { const m = /^[rm](\\d+)$/.exec(ev.target.name || ''); if (m) salva(+m[1]); });
document.addEventListener('input', ev => { const m = /^n(\\d+)$/.exec(ev.target.id || ''); if (!m) return;
  clearTimeout(_tm[m[1]]); document.getElementById('s'+m[1]).textContent = '...'; _tm[m[1]] = setTimeout(() => salva(+m[1]), 1200); });
function conta(){ document.getElementById('cont').textContent = document.querySelectorAll('section.fatto').length + ' risposte su ' + document.querySelectorAll('section').length; }
(async () => {
  try {
    const R = await (await fetch(BASE + 'risposte')).json();
    for (const [k0, x] of Object.entries(R)) { x.frenata = +k0; if (x.frenata < 9000) continue; const sec = document.getElementById('e'+x.frenata); if(!sec) continue;
      sec.classList.add('fatto'); document.getElementById('s'+x.frenata).textContent = 'già salvato ✓ (' + (x.motivo||'') + ')';
      for (const i of sec.querySelectorAll('input[name=r'+x.frenata+']')) if (i.value === x.motivo) i.checked = true;
      try { const k = JSON.parse(x.nota||'{}'); if(k.nota) document.getElementById('n'+x.frenata).value = k.nota;
        for (const i of sec.querySelectorAll('input[name=m'+x.frenata+']')) if (i.value === k.maestro) i.checked = true; } catch(e){}
    }
  } catch(e) {}
  conta();
})();
</script>"""
out = [f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Episodi giro 11/12</title><style>{CSS}</style>",
       "<h1>Giro comandato 11/12 — dì la tua</h1>",
       "<p>Per ogni episodio: il <b>video</b>, poi tre colonne: <b>cosa ha deciso e fatto Asmile</b> (le sue regole, il freno, lo sterzo), "
       "<b>cosa avrebbe fatto il maestro</b> e <b>cosa hai fatto tu</b>. Sotto scegli la tua risposta: si <b>salva da sola</b> appena tocchi una scelta o scrivi. Le risposte vanno "
       "nel registro delle tue decisioni, il maestro impara da lì e da lì miglioriamo Asmile.</p>"
       "<p class=k>Regola tua 14/12: muro di lato (vado parallelo) = niente frenata, al massimo sterzo; muro che entra davanti = frenare.</p>"
       "<p><b id=cont></b></p>",
       f"<h2>1. Dove hai frenato tu e Asmile no ({sum(conta.values())}): muro davanti {conta['davanti']}, solo di lato {conta['di lato']}, niente muri {conta['niente']}</h2>"]
out += [s for _, s in sez_muri]
out += [f"<h2>2. Macchine vicine nel tuo percorso ({len(sez_auto)} episodi)</h2>"] + sez_auto
out += [f"<h2>3. Muri davanti entro 4 m mentre andavi (tutto il giro): {len(righe3)} episodi, Asmile frena/rallenta in {n_vis}, non frena in {len(righe3) - n_vis}</h2>"] + sez3
open(os.path.join(P, "episodi.html"), "w").write("\n".join(out) + JS)
json.dump(EPISODI, open(os.path.join(P, "episodi.json"), "w"), ensure_ascii=False, indent=0)
print("muri:", conta, "| auto:", len(sez_auto), "| muri davanti:", len(righe3), "visti", n_vis)
