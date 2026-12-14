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


def clip(t0, prima=4.0, dopo=2.5):
    """video dell'episodio (Daniele 14/12: «voglio vedere i video»): da t0-4 s a t0+2,5 s dal video della pagina"""
    a = asmile_a(t0)
    if not a:
        return None
    fn = f"ep_v_{int(t0 * 10)}.mp4"
    if not os.path.exists(os.path.join(IMG, fn)):
        D = DATI[a["pezzo"]]
        s = max(0.0, a["i"] / D["fps"] - prima)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s:.2f}", "-i", os.path.join(P, f"video_{a['pezzo']}.mp4"), "-t", f"{prima + dopo:.2f}",
                        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                        os.path.join(IMG, fn)], check=True)
    return fn


def scheda(titolo, t0, giudizio, righe_extra=""):
    ts = [t0 - 2.0, t0 - 1.0, t0, t0 + 0.7]
    fs = fotogrammi(f"e{int(t0)}", ts)
    v = clip(t0)
    righe_extra += (f"<video src={v} poster={fs[2]} controls preload=none playsinline width=1280></video>"
                    f"<p class=q>video da {ora(t0 - 4)} a {ora(t0 + 2.5)} (il momento e' a 4 s); sotto i fotogrammi con i dati</p>") if v else ""
    celle = []
    for t, f in zip(ts, fs):
        a = asmile_a(t) or {}
        m = maestro_vicino(t)
        mm = "; ".join(f"{w['n']} {w['d']} m {w['lato']} ({w['xr0']:+.2f}..{w['xr1']:+.2f})" for w in muri(m)) if m else "-"
        celle.append(f"<figure>{f'<img src={f} loading=lazy>' if f else ''}<figcaption><b>{ora(t)}</b> ({t - t0:+.1f} s) "
                     f"{a.get('v', 0):.1f} m/s<br>Asmile: <b>{html.escape(a.get('az', '?'))}</b> [{a.get('reg', '')}] {html.escape(a.get('mot', ''))}"
                     f"<br>freno {a.get('ang', 0):.0f}° · manubrio {a.get('deg', 0):+.1f}°<br><small>muri del maestro: {html.escape(mm)}</small></figcaption></figure>")
    return (f"<section><h3>{html.escape(titolo)}</h3><p class=g>{giudizio}</p>{righe_extra}<div class=row>{''.join(celle)}</div>"
            f"<p class=q>Tu: <label><input type=radio name=q{int(t0)}> giusto il giudizio</label> <label><input type=radio name=q{int(t0)}> sbagliato</label></p></section>")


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
                               + (" — LIMITER MUTO" if 1985.0 <= t0 <= 2316.0 else ""), t0, giud)))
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
    sez_auto.append(scheda(f"{ora(x['t'])} — macchina", x["t"], giud))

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
               f"Azioni di Asmile nel tratto: {', '.join(sorted(azs))}. Muro {w['xr0']:+.2f}..{w['xr1']:+.2f} m, sovrapposto al corridoio per {w['sovr']} m.")
        for vista, c, w, azs, dfr in sorted(righe3, key=lambda r: (r[0], r[1]["t0"]))]
n_vis = sum(r[0] for r in righe3)

CSS = """body{font:14px system-ui;margin:16px;background:#111;color:#eee}h2{margin-top:32px}section{border-top:1px solid #444;padding:8px 0}
.row{display:flex;gap:6px;overflow-x:auto}video{max-width:100%;display:block;margin:6px 0}figure{margin:0;flex:0 0 auto;width:640px}img{width:640px;display:block}
figcaption{font-size:12px;color:#ccc}.g{color:#ffd27a}.q{color:#aaa}small{color:#999}"""
out = [f"<!doctype html><meta charset=utf-8><title>Episodi giro 11/12</title><style>{CSS}</style>",
       "<h1>Giro comandato 11/12 — muri, macchine, muri mancati</h1>",
       "<p>Ogni fotogramma: a sinistra la segmentazione di Asmile (s4m), a destra il maestro. Sotto: cosa diceva Asmile, l'angolo del freno, "
       "il manubrio e i muri visti dal maestro (distanza, lato rispetto al percorso che hai fatto davvero; corridoio +-0,65 m). "
       "Regola tua 14/12: muro di lato = niente frenata; muro che entra davanti = frenare.</p>",
       f"<h2>1. Dove hai frenato tu e Asmile no ({sum(conta.values())}): muro davanti {conta['davanti']}, solo di lato {conta['di lato']}, niente muri {conta['niente']}</h2>"]
out += [s for _, s in sez_muri]
out += [f"<h2>2. Macchine vicine nel tuo percorso ({len(sez_auto)} episodi)</h2>"] + sez_auto
out += [f"<h2>3. Muri davanti entro 4 m mentre andavi (tutto il giro): {len(righe3)} episodi, Asmile frena/rallenta in {n_vis}, non frena in {len(righe3) - n_vis}</h2>"] + sez3
open(os.path.join(P, "episodi.html"), "w").write("\n".join(out))
print("muri:", conta, "| auto:", len(sez_auto), "| muri davanti:", len(righe3), "visti", n_vis)
