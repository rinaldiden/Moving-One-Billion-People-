"""episodi_giro_1412.py — Daniele 14/12: «elabora il video con la nuova versione e fallo vedere al maestro cosi' miglioriamo».
Pagina episodi del giro di oggi (Asmile v1.2.3 su #001, session_20261214_142603), copia di episodi_giro_1112.py: per ogni episodio il
VIDEO col corridoio GIALLO di Asmile e il VERDE vero, e QUATTRO colonne: Asmile v1.2.3 (cosa ha deciso e fatto), MAESTRO (SAM 3 a 1 Hz +
stereo), TU (dai sensori), V1.2.4 FAREBBE (rigioco delle regole corrette, B3 senza frena-in-curva, negli stessi istanti:
training/virtuale/rigioca_giro_1412.py). Risposte salvate da sole (pagina_risposte.py, numeri >= 9000).
Episodi: tutte le frenate di Asmile in movimento, i tuoi interventi sul freno, le sterzate che Asmile avrebbe fatto (sterzo in ombra
per il difetto "master OFF"), il crash del master delle 14:35:32.
Legge analisi.json/maestro_*.jsonl (confronto_giro_1412.py) e rigioco_asmile-v1.2.{3,4}.json. Uso:
~/.asmile_depth_venv/bin/python training/virtuale/episodi_giro_1412.py
"""
import datetime
import html
import json
import os
import re
import subprocess

import cv2

ASM = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
B = os.path.join(ASM, "asmile-loggers", "_maestro_giro_1412")
P = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261214_142603")
IMG = P
HW = 0.65


def ora(ts):
    return datetime.datetime.fromtimestamp(1797252596.396 + ts).strftime("%H:%M:%S")


A = json.load(open(os.path.join(B, "analisi.json")))
CGL = tuple(A.get("limiter_morto_s") or (2735.68, 2800.0))     # dopo il crash del master il freno non esegue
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
    sterzo dell'epoca 14/12 14:10, centro 7451, come l'ha visto Asmile) + percorso VERO (ruota + giroscopio nei secondi dopo)
    + proiezione sull'immagine di sinistra del video (rettificata, ritaglio d'ingresso di bordo)."""
    if _COR:
        return _COR
    import math
    import sys
    import numpy as np
    sys.path[:0] = [os.path.join(ASM, "pi", "autonomous"), os.path.join(ASM, "pi", "steering"), os.path.join(ASM, "logger", "depth"),
                    os.path.join(ASM, "training", "virtuale")]
    import confronto_giro_1412 as CG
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
    cor = Corridoio("asmile-001", calib=SC.calib("2026-12-14T14:26:00"))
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
FRENI = ("rallenta", "frena_dolce", "stop_linea", "emergenza")      # come il "livello" di bordo: anche rallenta e' una richiesta al freno
OPZ = {"frenata": ["frenata giusta", "frenata inutile (niente davanti)", "in curva: bastava sterzare / rallentare (giusta la v1.2.4)",
                   "giusta ma troppo forte", "giusta ma troppo debole / tardi", "doveva sterzare, non frenare"],
       "freno_daniele": ["ho frenato io: Asmile doveva frenare (persona/veicolo/ostacolo/muro)", "ho frenato io: stop / incrocio",
                         "Asmile frenava ma troppo poco o tardi", "rallentavo io (curva, arrivo): Asmile non c'entra", "non ho frenato (lettura sbagliata)"],
       "sterzo": ["sterzata giusta: lato e quantita'", "lato giusto ma troppa / troppo presto", "lato sbagliato", "non serviva sterzare",
                  "serviva di piu'"],
       "crash": ["visto: il crash del master va sistemato", "nota (scrivi sotto)"]}
OPZ_M = ["il maestro ha visto giusto", "il maestro ha visto male (spiega nella nota)"]
EPISODI = []


def _rig(nome):
    f = os.path.join(B, f"rigioco_{nome}.json")
    return json.load(open(f))["serie"] if os.path.exists(f) else []


RIG4, RIG3 = _rig("asmile-v1.2.4"), _rig("asmile-v1.2.3")


def finestra_rig(S, t0, prima=4.0, dopo=1.0):
    return [x for x in S if t0 - prima <= x["t"] <= t0 + dopo]


def linea_rig(S, t0, prima=4.0, dopo=1.0):
    out, ult = [], None
    for x in finestra_rig(S, t0, prima, dopo):
        k = (x["az"], x["reg"])
        if k != ult:
            mot = x["mot"] + (f" | sterzo {x['sl']} {x['sm']:.2f} m" if x.get("sl") else "")
            out.append((x["t"], x["az"], x["reg"], mot)); ult = k
    return out


def v124_sintesi(t0, t1=None):
    """cosa cambia con la v1.2.4 nella finestra della frenata [t0-0,5, t1+0,5] (stesse decisioni, regole corrette)"""
    t1 = t0 if t1 is None else t1
    w4 = [x for x in RIG4 if t0 - 0.5 <= x["t"] <= t1 + 0.5]
    w3 = [x for x in RIG3 if t0 - 0.5 <= x["t"] <= t1 + 0.5]
    if not w4:
        return "nessuna decisione rigiocata qui", None
    f4 = [x for x in w4 if x["az"] in FRENI]; f3 = [x for x in w3 if x["az"] in FRENI]
    az4 = sorted({x["az"] for x in w4}, key=lambda a: list(AZ).index(a) if a in AZ else 9)
    peggiore = az4[-1] if az4 else "niente"
    regs = sorted({x["reg"] for x in w4 if x["az"] != "niente"})
    if f3 and not f4:
        return f"<b>NON FRENA</b>: {AZ.get(peggiore, peggiore)} [{', '.join(regs) or '-'}]", "non_frena"
    if f4 and f3:
        return f"frena anche lei ({AZ.get(peggiore, peggiore)} [{', '.join(sorted({x['reg'] for x in f4}))}])", "frena"
    if f4 and not f3:
        return f"<b>FRENA</b> (in piu'): {AZ.get(peggiore, peggiore)} [{', '.join(regs)}]", "frena_in_piu"
    return f"{AZ.get(peggiore, peggiore)} [{', '.join(regs) or '-'}]", "niente"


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


def scheda(titolo, t0, giudizio, tipo, t_fine=None, extra_tu=None):
    n = 9000 + len(EPISODI)
    ts = [t0 - 2.0, t0 - 1.0, t0, t0 + 0.7]
    fs = fotogrammi(f"e{int(t0 * 10)}", ts)
    v = clip(t0)
    la = linea_tempo(t0, "az", "mot", "reg")
    angs = []
    for k in range(int((t0 - 4) * 15), int((t0 + 1.5) * 15)):
        a = asmile_a(k / 15.0)
        if a:
            angs.append(a["ang"])
    amax = max(angs) if angs else 0
    fatto = [f"freno: massimo {amax:.0f}°" + (" (la pinza morde da 35°: <b>non ha frenato davvero</b>)" if 0 < amax < 35 else
                                            " (<b>nessuna frenata</b>)" if amax <= 0 else " (ha frenato)")]
    if CGL[0] <= t0 <= CGL[1]:
        fatto.append("<b>dopo il crash del master: limiter fermo, il freno di Asmile non eseguiva</b>")
    so = [e for e in A.get("sterzo_ombra", []) if t0 - 4 <= e["t0"] <= t0 + 1]
    for e in so[:3]:
        fatto.append(f"sterzo {ora(e['t0'])}: <b>in ombra</b> (master OFF), avrebbe girato {e['lato']} fino a {e['gradi_max']:.0f}° [{e['regola']}]")
    if not so:
        fatto.append("sterzo: nessuna sterzata chiesta (era comunque in ombra)")
    lm = linea_tempo(t0, "m_az", "m_perche")
    mm = maestro_vicino(t0, 1.0)
    vis = "; ".join(f"{w['n']} a {w['d']} m {w['lato']}" for w in muri(mm)) if mm else ""
    mob = "; ".join(f"{o['n']} a {o['d']} m {'al centro' if o.get('centro') else ('nel corridoio' if o.get('dentro') else 'fuori')}"
                    for o in (mm or {}).get("oggetti", []) if o.get("c") in ("persona", "bici", "veicolo", "animale", "ostacolo") and o.get("d") and o["d"] <= 10)
    fr = [e for e in A["interventi_freno_daniele"] if t0 - 4 <= e["t0"] <= t0 + 1.5]
    tu = [f"{ora(e['t0'])} hai frenato: {e['v0']} -> {e['v1']} km/h (decel {e['dec_picco']} m/s²)" for e in fr] or ["non hai frenato (oltre il freno di Asmile)"]
    a0 = asmile_a(t0) or {}
    tu.append(f"velocita' {a0.get('v', 0):.1f} km/h, manubrio {a0.get('deg', 0):+.1f}°")
    tu += extra_tu or []
    l4 = linea_rig(RIG4, t0)
    s4, _ = v124_sintesi(t0, t_fine)
    EPISODI.append(dict(n=n, tipo=tipo, t=t0, ora=ora(t0), titolo=re.sub("<.*?>", "", titolo), giudizio_auto=re.sub("<.*?>", "", giudizio),
                        asmile=[f"{ora(x[0])} {x[1]} {x[2]} {x[3]}" for x in la], asmile_freno_max=amax,
                        maestro=[f"{ora(x[0])} {x[1]} {x[3]}" for x in lm], daniele=tu, v124=re.sub("<.*?>", "", s4),
                        v124_linea=[f"{ora(x[0])} {x[1]} {x[2]} {x[3]}" for x in l4], v_kmh=a0.get("v")))
    celle = [f"<figure>{f'<img src={f} loading=lazy>' if f else ''}<figcaption>{ora(t)} ({t - t0:+.1f} s)</figcaption></figure>" for t, f in zip(ts, fs)]
    opz = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in OPZ[tipo])
    opm = "".join(f"<label><input type=radio name=m{n} value='{html.escape(o)}'> {html.escape(o)}</label>" for o in OPZ_M)
    return (f"<section id=e{n}><h3>{html.escape(titolo)}</h3>"
            + (f"<p class=k><span style='color:#ffdc00'>GIALLO</span> = il corridoio di Asmile (dove pensava di andare, dal manubrio letto e dal giroscopio); <span style='color:#3f3'>VERDE</span> = dove sei andato davvero.</p><video src={v} poster={fs[2]} controls preload=none playsinline></video>" if v else "")
            + f"<p class=k>video da {ora(t0 - 4)} a {ora(t0 + 2.5)}: il momento è a 4 s. Sinistra = camera di Asmile con gli oggetti che ha tenuto, destra = velocita', freno, decisione v1.2.3 e v1.2.4, sterzo in ombra.</p>"
            f"<div class=tre><div class=col><h4>ASMILE v1.2.3 ha deciso</h4>{blocco_tempo(la, t0)}<h4>ASMILE ha fatto</h4><ul>{''.join(f'<li>{x}</li>' for x in fatto)}</ul></div>"
            f"<div class=col><h4>TU hai fatto</h4><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in tu)}</ul>"
            f"<h4>prima idea mia</h4><p class=g>{giudizio}</p></div>"
            f"<div class='col v4'><h4>v1.2.4 FAREBBE</h4><p>{s4}</p>{blocco_tempo(l4, t0)}</div></div>"
            f"<div class=voto><b>La tua:</b> {opz}<br>"
            f"<textarea id=n{n} placeholder='cosa doveva fare Asmile qui (se vuoi)'></textarea>"
            f"<span id=s{n} class=k></span></div>"
            f"<details><summary>fotogrammi</summary><div class=row>{''.join(celle)}</div></details></section>")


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

# ---------------------------------------------------------------- sezioni (14/12)
CRASH = A.get("crash") or {}
# 1. frenate di Asmile in movimento
sez1, cambia = [], {"non_frena": 0, "frena": 0, "frena_in_piu": 0, "niente": 0, None: 0}
for f in A["frenate_asmile"]:
    s4, k4 = v124_sintesi(f["t0"], f["t1"])
    cambia[k4] += 1
    regs = ", ".join(f"{r} x{n}" for r, n in sorted(f["regole"].items(), key=lambda x: -x[1]))
    giud = (f"Regola {f['regola']} ({regs}): {html.escape(f['motivo'])}. Freno fino a {f['angolo_max']:.0f}° "
            + ("(ha frenato davvero)" if f["eseguita"] else "(sotto i 35°: la pinza non morde, <b>non ha frenato davvero</b>)") + ". "
            + ("<b>B3 = muro davanti mentre curvi</b>: e' il caso del «non e' che in curva devi frenare a vacca»." if f["regola"] == "B3" else ""))
    sez1.append(scheda(f"{ora(f['t0'])} — Asmile frena [{f['regola']}] a {f['v_asmile']} km/h per {f['durata']} s"
                       + (" (ha frenato)" if f["eseguita"] else " (richiesta, sotto 35°)"), f["t0"], giud, "frenata", t_fine=f["t1"]))
# 2. interventi di Daniele sul freno
sez2 = []
for e in A["interventi_freno_daniele"]:
    giud = (f"Decelerazione {e['dec_picco']} m/s² che l'angolo del freno di Asmile ({e['angolo_asmile']:.0f}°) non spiega. "
            f"Asmile in quel momento: {e['asmile']['azione']} [{e['asmile']['regola']}] {html.escape(e['asmile']['motivo'][:90])}")
    sez2.append(scheda(f"{ora(e['t0'])} — hai frenato tu: {e['v0']} -> {e['v1']} km/h", e["t0"], giud, "freno_daniele", t_fine=e["t1"]))
# 3. sterzate che Asmile avrebbe fatto (in ombra: master OFF)
sez3 = []
SO = A.get("sterzo_ombra", [])
for e in SO:
    giud = (f"Asmile voleva girare <b>{e['lato']}</b> fino a {e['gradi_max']:.0f}° [{e['regola']}]: {html.escape(e['motivo'])}. "
            f"Tu nei 1,5 s dopo: <b>{e['daniele']}</b> ({e['daniele_deg_1s5']:+.1f}° di manubrio). Lo sterzo NON si e' mosso (ombra per il difetto 'master OFF').")
    sez3.append(scheda(f"{ora(e['t0'])} — sterzo in ombra: {e['lato']} {e['gradi_max']:.0f}° [{e['regola']}] a {e['v']} km/h", e["t0"], giud, "sterzo",
                       t_fine=e["t1"], extra_tu=[f"manubrio nei 1,5 s dopo: {e['daniele']} ({e['daniele_deg_1s5']:+.1f}°)"]))
# 4. crash del master
sez4 = []
c1, c2 = CRASH.get("crash_master_143532", {}), CRASH.get("stazionamento_50_143540", {})
if c1:
    giud = (f"14:35:32 il master va in crash e ferma il limiter; il freno di stazionamento va a 50° alle {c2.get('ora', '14:35:40')}. "
            f"Velocita' della bici: <b>ruota {c1['v_ruota_kmh']} km/h</b> al crash (massimo nei 3 s prima {c1['v_ruota_max_3s_prima_kmh']} km/h), "
            f"{c2.get('v_ruota_kmh')} km/h quando il freno va a 50°; GPS {c1['v_gps_kmh']} / {c2.get('v_gps_kmh')} km/h (rumore del GPS da fermi). "
            f"Asmile in quel momento vedeva una persona a 0,6 m e chiedeva frenata dolce [P3] a 0,03 m/s: <b>bici ferma</b>.")
    sez4.append(scheda("14:35:32 — crash del master, poi freno di stazionamento a 50°", 2735.6, giud, "crash"))

nf = len(A["frenate_asmile"]); nes = sum(f["eseguita"] for f in A["frenate_asmile"])
rr = {}
for f in A["frenate_asmile"]:
    rr[f["regola"]] = rr.get(f["regola"], 0) + 1
b3 = [f for f in A["frenate_asmile"] if f["regola"] == "B3"]
b3_tolte = sum(1 for f in b3 if v124_sintesi(f["t0"], f["t1"])[1] == "non_frena")
out = [f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Episodi giro 14/12</title><style>{CSS}"
       ".v4{background:#1b2230;border:1px solid #3a5a8a}</style>",
       "<h1>Giro 14/12 con Asmile v1.2.3 — dì la tua</h1>",
       "<p>Per ogni episodio: il <b>video</b> (giallo = corridoio di Asmile, verde = dove sei andato), poi le colonne: <b>cosa ha deciso e fatto Asmile v1.2.3</b>, "
       "<b>cosa hai fatto tu</b> (dai sensori) e <b>cosa farebbe la v1.2.4</b> (le stesse decisioni rigiocate con le regole corrette: B3 senza il frena-in-curva). "
       "La tua risposta si <b>salva da sola</b> appena tocchi una scelta o scrivi.</p>"
       "<p class=k>Segmentazione del maestro saltata su questo video (Daniele 14/12): niente SAM 3, solo registri di bordo, sensori e la visione di bordo per il rigioco.</p>",
       f"<p>Il giro: in moto dalle {ora(A['tratti_moto'][0][0])} alle {ora(A['tratti_moto'][-1][1])} ({sum(b - a for a, b, _ in A['tratti_moto']) / 60:.1f} min; prima 6 min fermi). "
       f"Frenate di Asmile in movimento: <b>{nf}</b> ({', '.join(f'{k} {v}' for k, v in sorted(rr.items(), key=lambda x: -x[1]))}), davvero frenate (>= 35°) {nes}. "
       f"Con la v1.2.4: <b>{cambia['non_frena']} non frenano piu'</b> (di cui B3 {b3_tolte} su {len(b3)}), {cambia['frena']} restano. "
       f"Tuoi interventi sul freno: {len(A['interventi_freno_daniele'])}. Sterzate in ombra: {len(SO)} (tu nello stesso verso {sum(e['daniele'] == 'stesso verso' for e in SO)}, "
       f"al contrario {sum(e['daniele'] == 'al contrario' for e in SO)}).</p><p><b id=cont></b></p>",
       f"<h2>1. Frenate di Asmile in movimento ({nf}): con la v1.2.4 {cambia['non_frena']} spariscono</h2>"] + sez1
out += [f"<h2>2. Dove hai frenato tu ({len(sez2)})</h2>"] + sez2
out += [f"<h2>3. Dove Asmile avrebbe sterzato (sterzo in ombra, {len(sez3)})</h2>"] + sez3
out += ["<h2>4. Crash del master</h2>"] + sez4
open(os.path.join(P, "episodi.html"), "w").write("\n".join(out) + JS)
json.dump(EPISODI, open(os.path.join(P, "episodi.json"), "w"), ensure_ascii=False, indent=0)
print("frenate", nf, "cambia v1.2.4", cambia, "| Daniele freno", len(sez2), "| sterzo ombra", len(sez3))
