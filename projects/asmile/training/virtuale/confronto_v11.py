#!/usr/bin/env python3
"""confronto_v11.py — Asmile v1.1 (training/virtuale/asmile_v1_1.json) rigiocata su un GIRO INTERO con la catena di bordo, contro
Daniele vero (sensori + perche' del maestro) e contro la policy VECCHIA come ha girato davvero a bordo in ombra (registro di bordo).
(Daniele: "prova sui video interi con la catena di bordo"; "allena una copia, non Asmile": qui solo rigioco sul Mac, niente Pi.)

Prima serve (lavoro pesante, uno alla volta, maestro fermo):
  - asmile-loggers/_maestro_video/<sess>.jsonl (maestro_auto: fotogrammi in moto 5 Hz, frenate e sterzate di Daniele col perche')
  - ~/.asmile_seg_models/pi/runs/tempo_v5/ricca_<sess>.npz (estrai_catena_ricca.py --sessioni <sess>)
Poi questo script (secondi): asmile_nuovo.gira() = catena v1.1 (corridoio NUOVO, bici ferma, niente lr: opzioni della v1.1),
misure come asmile_nuovo (presa = frena da 2 s prima a 0,5 s dopo l'inizio della frenata di Daniele; in piu' = episodio in moto
lontano da ogni frenata di Daniele), stesso metro per la VECCHIA (STOP/EMERGENZA con v > 1 m/s dal registro di bordo).
Uscite in asmile-loggers/_confronti_v11/: <sess>_v11.json (numeri), <sess>_prima_bordo.json (serie vecchia per il video),
<sess>_v11.md (riassunto minuto per minuto). Il video lo fa video_asmile_nuovo.py --out-dir ... --ris ... --prima-bordo ....
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/confronto_v11.py <sessione> [--senza-video] [--tag v11c --prima v11]
08/12 (correzioni di Daniele sui video v1.1, registro training/virtuale/registro_correzioni_video.md): --tag scrive <sess>_<tag>.*
(versione corretta) senza toccare i file v11; --prima <tag> mette nel .md i numeri della versione precedente accanto e, per ogni
correzione di Daniele del giro (decisioni_daniele.jsonl, stage confronto_v11_video), cosa faceva prima e cosa fa adesso in quel punto.
"""
import argparse, json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import asmile_nuovo as AN                  # noqa: E402
import rigioca_corridoio_v5 as V5          # noqa: E402
import rigioca_moto_relativo as RG         # noqa: E402

OUTD = os.path.join(V5.ASM, "asmile-loggers", "_confronti_v11")
BORDO = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", "_asmile_bordo")
GRAVE = {"NORMALE": 0, "CAUTO": 1, "STOP": 2, "EMERGENZA": 3}


def mmss(t):
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def registro_bordo(sess):
    for f in sorted(os.listdir(BORDO)):
        if f.endswith(".jsonl"):
            for k, l in enumerate(open(os.path.join(BORDO, f))):
                if k > 50:
                    break
                try:
                    r = json.loads(l)
                except ValueError:
                    continue
                if r.get("cosa") == "sessione" and r.get("sessione") == sess:
                    return os.path.join(BORDO, f)
    raise SystemExit(f"registro di bordo di {sess} non trovato")


def vecchia_dal_bordo(f):
    """righe 'policy' del registro di bordo -> (t, v, stato, allerta, motivo, cat) come vuole V5.misura. t = t_ms del Pi / 1000
    (stesso orologio dei fotogrammi); v = velocita' che la policy vedeva."""
    out = []
    for l in open(f):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") != "policy" or "t_ms" not in r:
            continue
        c = r.get("critico") or {}
        mot = r.get("motivo", "") + (f" | {c.get('classe')} {c.get('d')} m ({c.get('cat')})" if c.get("classe") else "")
        out.append((r["t_ms"] / 1000.0, float(r.get("v") or 0.0), r.get("stato", "NORMALE"), False, mot, c.get("cat") or ""))
    out.sort(key=lambda x: x[0])
    return out


def anticipo(serie, w, frena, tt, buco_s=0.5, max_s=10.0):
    """secondi fra l'inizio dell'episodio di frenata della policy che contiene la prima presa (w[0]) e l'inizio della frenata di
    Daniele (positivo = prima di Daniele). L'episodio va indietro finche' i campioni frenano senza buchi > buco_s, al massimo max_s."""
    if not w:
        return None
    ts = [s[0] for s in serie]; i = ts.index(w[0][0]); t_ini = w[0][0]
    while i > 0 and frena(serie[i - 1]) and serie[i][0] - serie[i - 1][0] <= buco_s and tt - serie[i - 1][0] <= max_s:
        i -= 1; t_ini = serie[i][0]
    return round(tt - t_ini, 2)


Z5, Z8, HWC = 5.0, 8.0, 0.65         # scarto del corridoio a 5 m (e max fino a 8 m); mezzo corridoio 1,30 m


def per_fotogramma(G):
    """fotogramma per fotogramma (5 Hz, in moto): Daniele (v, frena, sterzo encoder in gradi + = destra, percorso vero col senno di poi)
    contro v1.1 (azione, regola, correzione laterale proposta). Corridoio: scarto = percorso vero di Daniele - centro del corridoio
    di v1.1 (+ = Daniele piu' a destra); fuori = |scarto a 5 m| > 0,65 m (il centro della bici di Daniele esce dal corridoio).
    Sterzo: v1.1 propone 'sposta sx/dx di m metri' (non un angolo); 'stesso verso' = lo scarto vero a 5 m va dalla stessa parte."""
    ZG = np.array(AN.PC.ZG); i5, i8 = int(np.argmin(abs(ZG - Z5))), int(np.argmin(abs(ZG - Z8)))
    out = []
    for r, s, xc in zip(G["fot"], G["ser"], np.asarray(G["XC"])):
        xv = np.array([np.nan if q is None else q for q in r.get("x_vero") or [None] * len(ZG)], float)
        d = xv - xc; sc5 = d[i5]; mx8 = np.nanmax(abs(d[:i8 + 1])) if np.isfinite(d[:i8 + 1]).any() else np.nan
        fd = bool(r.get("in_frenata")) or (-r.get("acc", 0) > 0.8 and r["v"] > 1.0)
        fa = bool(s[2] in AN.FRENA); lato = s[6] if len(s) > 6 else None; m = float(s[7]) if lato else 0.0
        stv = None
        if lato and np.isfinite(sc5) and abs(sc5) >= 0.1:
            stv = bool((sc5 > 0) == (lato == "dx"))
        dis = []
        if r["v"] > RG.IN_MOTO:
            if fd and not fa: dis.append("Daniele frena, v1.1 no")
            if fa and not fd: dis.append("v1.1 frena, Daniele no")
            if np.isfinite(sc5) and abs(sc5) > HWC: dis.append(f"Daniele fuori dal corridoio ({sc5:+.2f} m a 5 m)")
            if stv is False: dis.append(f"v1.1 sterza {lato}, Daniele va dall'altra parte")
        out.append(dict(t=round(r["t_ms"] / 1000, 2), v=float(r["v"]), frena_d=bool(fd), sterzo_deg=r.get("sterzo_deg"), azione=s[2], regola=s[3],
                        motivo=s[4], lato=lato, m=round(m, 2), scarto5=None if not np.isfinite(sc5) else round(float(sc5), 2),
                        max8=None if not np.isfinite(mx8) else round(float(mx8), 2), stesso_verso=stv, disaccordo=dis))
    return out


def riassunto_pf(P):
    mo = [p for p in P if p["v"] > RG.IN_MOTO]; sc = [abs(p["scarto5"]) for p in mo if p["scarto5"] is not None]
    st = [p for p in mo if p["lato"]]; az = {}
    for p in mo:
        az[p["azione"]] = az.get(p["azione"], 0) + 1
    return dict(fotogrammi_in_moto=len(mo), corridoio_scarto5_mediana_m=round(float(np.median(sc)), 2) if sc else None,
                corridoio_scarto5_p90_m=round(float(np.percentile(sc, 90)), 2) if sc else None,
                corridoio_daniele_dentro_pct=round(100 * sum(x <= HWC for x in sc) / len(sc), 1) if sc else None,
                sterzo_v11_fotogrammi=len(st), sterzo_stesso_verso=sum(p["stesso_verso"] is True for p in st),
                sterzo_verso_opposto=sum(p["stesso_verso"] is False for p in st), sterzo_daniele_dritto=sum(p["stesso_verso"] is None for p in st),
                azioni_v11=az, frame_disaccordo=sum(bool(p["disaccordo"]) for p in mo))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--senza-video", action="store_true")
    ap.add_argument("--tag", default="v11"); ap.add_argument("--prima", default="")
    ap.add_argument("--da-video", default="", help="video v3 gia' fatto dello stesso giro come sfondo (i .h264 sono su TeraBox)"); a = ap.parse_args()
    sess = a.sessione; os.makedirs(OUTD, exist_ok=True); tg = a.tag
    G = AN.gira(sess, False, "NUOVO", ferma=True)
    t0v = G["testa"]["t0_ms"] / 1000.0; minuti = len(G["fot"]) * 0.2 / 60
    ev = G["ev"]
    m_new, pr_new, in_new = V5.misura(AN.a_stati(G["ser"]), ev, G["tf"], t0v, minuti)
    fb = registro_bordo(sess); old = vecchia_dal_bordo(fb)
    m_old, pr_old, in_old = V5.misura(old, ev, G["tf"], t0v, minuti)
    L = [json.loads(l) for l in open(os.path.join(V5.MV, f"{sess}.jsonl"))]
    stz = [x for x in L if x["tipo"] == "sterzata"]

    fren = []
    for x in ev:
        tt = x["t_ms"] / 1000
        w = [s for s in G["ser"] if tt - RG.ANTICIPO_S <= s[0] <= tt + RG.TOLL_S and s[2] in AN.FRENA]
        wo = [s for s in old if tt - RG.ANTICIPO_S <= s[0] <= tt + RG.TOLL_S and s[2] in ("STOP", "EMERGENZA") and s[1] > RG.IN_MOTO]
        fren.append(dict(video=mmss(x["t_video_s"]), t=round(tt, 2), v0_kmh=round(x["v0_kmh"], 1), causa=x["causa"], causa_da=x.get("causa_da"),
                         anticipo_v11_s=anticipo(G["ser"], w, lambda s: s[2] in AN.FRENA, tt),
                         anticipo_vecchia_s=anticipo(old, wo, lambda s: s[2] in ("STOP", "EMERGENZA"), tt),
                         v11="SI" if pr_new[x["t_ms"]] else "NO", vecchia="SI" if pr_old[x["t_ms"]] else "NO",
                         v11_regola=(f"{w[0][2]} [{w[0][3]}] {w[0][4][:70]}" if w else ""),
                         vecchia_motivo=(f"{wo[0][2]} {wo[0][4][:70]}" if wo else "")))
    ster = []
    for x in stz:
        tt = x["t_ms"] / 1000
        w = [s for s in G["ser"] if tt - RG.ANTICIPO_S <= s[0] <= tt + x.get("durata_s", 0) and len(s) > 6 and s[6]]
        ster.append(dict(video=mmss(x["t_video_s"]), t=round(tt, 2), v0_kmh=round(x["v0_kmh"], 1), causa=x["causa"], causa_da=x.get("causa_da"),
                         v11_sterza=(f"{w[0][6]} {w[0][7]:.2f} m [{w[0][3]}]" if w else "NO")))
    R = dict(sessione=sess, versione="asmile v1.1 (asmile_v1_1.json), rigioco sul Mac", registro_bordo=os.path.basename(fb),
             minuti_in_moto=round(minuti, 2), frenate_escluse_dal_registro=G["testa"].get("frenate_escluse", []),
             v11=m_new, vecchia_bordo=m_old, frenate_daniele=fren, sterzate_daniele=ster, in_piu_v11=in_new, in_piu_vecchia=in_old,
             conteggi=G["conta"])
    jo = os.path.join(OUTD, f"{sess}_{tg}.json"); json.dump(R, open(jo, "w"), indent=1, ensure_ascii=False)
    # per il video: serie del rigioco v1.1 (formato di asmile_nuovo) + risultati nel formato di risultati_asmile_nuovo + vecchia dal bordo
    json.dump(dict(sessione=sess, corridoio="NUOVO", serie=G["ser"], viste=G["viste"], XC=np.round(G["XC"], 3).tolist(),
                   t_ms=[r["t_ms"] for r in G["fot"]]), open(os.path.join(V5.RUN, f"nuovo_{sess}_{tg}.json"), "w"))
    us = np.array(G["us"]) if len(G["us"]) else np.zeros(1)
    ris = dict(sessioni={sess: dict(prima=m_old, dopo=m_new, correzioni=[], in_piu_dopo=in_new,
                                    regole_us=dict(mediana=round(float(np.median(us)), 1), p99=round(float(np.percentile(us, 99)), 1)),
                                    frenate_daniele=[dict(video=f["video"], v0_kmh=f["v0_kmh"], causa=f["causa"], prima=f["vecchia"], dopo=f["v11"],
                                                          dopo_regola=f["v11_regola"]) for f in fren])})
    rp = os.path.join(OUTD, f"{sess}_{tg}_ris_video.json" if tg != "v11" else f"{sess}_ris_video.json"); json.dump(ris, open(rp, "w"), ensure_ascii=False)
    P = per_fotogramma(G); R["per_fotogramma"] = riassunto_pf(P); json.dump(R, open(jo, "w"), indent=1, ensure_ascii=False)
    pf = os.path.join(OUTD, f"{sess}_{tg}_per_fotogramma.json" if tg != "v11" else f"{sess}_per_fotogramma.json"); json.dump(P, open(pf, "w"), ensure_ascii=False)
    pb = os.path.join(OUTD, f"{sess}_prima_bordo.json")
    json.dump([[x[0], x[2], x[1], x[4]] for x in old], open(pb, "w"), ensure_ascii=False)
    print(f"{sess}: minuti in moto {minuti:.1f} | frenate Daniele {len(ev)} | v1.1 prese {m_new['prese']} in piu' {m_new['in_piu']} emerg {m_new['emergenze']}"
          f" | VECCHIA prese {m_old['prese']} in piu' {m_old['in_piu']} emerg {m_old['emergenze']}", flush=True)
    if not a.senza_video and G["fot"]:
        subprocess.run(["nice", "-n", "10", sys.executable, os.path.join(HERE, "video_asmile_nuovo.py"), sess, "--tag", tg, "--nome", tg,
                        "--out-dir", OUTD, "--ris", rp, "--prima-bordo", pb, "--disaccordi", pf]
                       + (["--da-video", os.path.abspath(a.da_video)] if a.da_video else []), check=True)
    scrivi_md(R, t0v, P, tg, a.prima)


def correzioni_daniele(sess):
    """correzioni di Daniele sul video v1.1 di questo giro (decisioni_daniele.jsonl, stage confronto_v11_video)."""
    f = os.path.join(V5.ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_daniele.jsonl")
    out = []
    for l in open(f):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("stage") == "confronto_v11_video" and r.get("sessione") == sess:
            m, sec = r["frenata"].split(":"); out.append(dict(t_video=int(m) * 60 + float(sec), video=r["frenata"], caso=r["caso_id"], cosa=r["motivo"]))
    return out


def cosa_fa(serie, t0v, tv, prima_s=1.0, dopo_s=1.0):
    """azione piu' grave nella finestra [tv - prima_s, tv + dopo_s] del video + regola, motivo, sterzo."""
    G = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}
    w = [x for x in serie if tv - prima_s <= x[0] - t0v <= tv + dopo_s]
    if not w:
        return "-"
    f = lambda x: f"{x[2]} [{x[3]}] {x[4][:70]}" + (f" (sterzo {x[6]} {x[7]:.2f} m)" if x[6] and "sterzo" not in x[4] else "")
    q = min(w, key=lambda x: abs(x[0] - t0v - tv)); x = max(w, key=lambda x: (G.get(x[2], 0), -abs(x[0] - t0v - tv)))
    return f"nel punto: {f(q)}" + ("" if x is q else f"; piu' grave +-1 s: {f(x)}")


def episodi_disaccordo(P, min_s=0.4, buco_s=0.5):
    """fotogrammi consecutivi con lo stesso tipo di disaccordo -> episodi (t, durata, tipo, esempio)."""
    out, aperti = [], {}
    for p in P:
        tipi = {d.split(" (")[0]: d for d in p["disaccordo"]}
        for k in list(aperti):
            if k not in tipi and p["t"] - aperti[k]["fine"] > buco_s:
                e = aperti.pop(k)
                if e["fine"] - e["t"] + 0.2 >= min_s: out.append(e)
        for k, d in tipi.items():
            if k in aperti: aperti[k]["fine"] = p["t"]
            else: aperti[k] = dict(t=p["t"], fine=p["t"], tipo=k, esempio=d, v11=f"{p['azione']} [{p['regola']}] {p['motivo'][:60]}",
                                   sterzo_deg=p["sterzo_deg"], lato=p["lato"], m=p["m"])
    out += [e for e in aperti.values() if e["fine"] - e["t"] + 0.2 >= min_s]
    return sorted(out, key=lambda e: e["t"])


def scrivi_md(R, t0v, P=None, tg="v11", prima=""):
    sess = R["sessione"]; n, o = R["v11"], R["vecchia_bordo"]
    md = os.path.join(OUTD, f"{sess}_{tg}.md")
    T = lambda t: t - t0v
    righe = [f"# {sess} — Asmile {'v1.1' if tg == 'v11' else 'v1.1 CORRETTA (' + tg + ', 08/12)'} contro Daniele e contro la policy vecchia (rigioco sul Mac)", "",
             f"Video: `{sess}_{tg}.mp4` (stessa cartella; solo i tratti in moto, tempi = minuti:secondi del video intero). "
             "v1.1 = asmile_v1_1.json rigiocata con la catena di bordo (segmentazione round4 c1 INT8 + stereo due camere, 5 Hz, corridoio "
             "1,30 m) sopra il giro intero. VECCHIA = quello che la policy vecchia ha deciso DAVVERO a bordo in ombra (registro "
             f"`{R['registro_bordo']}`). Daniele = sensori (ruota/IMU), perche' dal maestro.", "",
             "Presa = la policy frena da 2 s prima a 0,5 s dopo l'inizio della frenata di Daniele. Falso allarme (in piu') = episodio di "
             "frenata in moto (> 1 m/s) lontano da ogni frenata di Daniele.", "",
             "| | frenate di Daniele | prese | perse | falsi allarmi | al minuto | emergenze |", "|---|---|---|---|---|---|---|"]
    PR = None
    if prima and os.path.exists(os.path.join(OUTD, f"{sess}_{prima}.json")):
        PR = json.load(open(os.path.join(OUTD, f"{sess}_{prima}.json")))
    tab = ([("Asmile v1.1 (prima, " + prima + ")", PR["v11"])] if PR else []) + [("Asmile v1.1" + (" CORRETTA (" + tg + ")" if tg != "v11" else ""), n), ("Policy vecchia (bordo)", o)]
    for k, m in tab:
        righe.append(f"| {k} | {m['frenate_daniele']} | {m['prese']} | {m['frenate_daniele'] - m['prese']} | {m['in_piu']} | {m['in_piu_al_minuto']} | {m['emergenze']} |")
    righe += ["", f"Minuti in moto: {R['minuti_in_moto']}. Frenate escluse dal registro di Daniele: {R['frenate_escluse_dal_registro'] or 'nessuna'}.", ""]
    if PR:
        from collections import Counter
        ca = Counter(e["motivo"].split(" ")[0] for e in PR["in_piu_v11"]); cb = Counter(e["motivo"].split(" ")[0] for e in R["in_piu_v11"])
        righe += ["Falsi allarmi per regola (prima -> adesso): " + ", ".join(f"{k} {ca.get(k, 0)} -> {cb.get(k, 0)}" for k in sorted(set(ca) | set(cb))), ""]
        fp = {f["video"]: f for f in PR["frenate_daniele"]}
        righe += ["| frenata di Daniele | perche' | prima | adesso | regola adesso |", "|---|---|---|---|---|"]
        for f in R["frenate_daniele"]:
            righe.append(f"| {f['video']} | {f['causa']} | {fp.get(f['video'], {}).get('v11', '?')} | {f['v11']} | {f['v11_regola'][:60]} |")
        righe.append("")
    C = correzioni_daniele(sess)
    if C:
        sp = None
        if PR:
            fs = os.path.join(V5.RUN, f"nuovo_{sess}_{prima}.json")
            sp = json.load(open(fs))["serie"] if os.path.exists(fs) else None
        sn = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_{tg}.json")))["serie"]
        righe += ["## Correzioni di Daniele su questo video: cosa fa Asmile nel fotogramma della correzione (e l'azione piu' grave da 1 s prima a 1 s dopo)", "",
                  "Registro completo con la regola/fix e lo stato: `training/virtuale/registro_correzioni_video.md`.", "",
                  "| video | caso | Daniele | prima (" + (prima or "-") + ") | adesso (" + tg + ") |", "|---|---|---|---|---|"]
        for c in C:
            righe.append(f"| {c['video']} | {c['caso']} | {c['cosa'][:110]} | {cosa_fa(sp, t0v, c['t_video']) if sp else '-'} | {cosa_fa(sn, t0v, c['t_video'])} |")
        righe.append("")
    righe += ["Anticipo = secondi fra l'inizio della frenata della policy (episodio che contiene la presa) e l'inizio della frenata di "
              "Daniele: positivo = prima di lui, negativo = dopo.", "", "| video | da km/h | perche' (maestro) | v1.1 | anticipo v1.1 | regola v1.1 | vecchia | anticipo vecchia |",
              "|---|---|---|---|---|---|---|---|"]
    A = lambda x: "" if x is None else f"{x:+.1f} s"
    for f in R["frenate_daniele"]:
        righe.append(f"| {f['video']} | {f['v0_kmh']} | {f['causa']} | {f['v11']} | {A(f.get('anticipo_v11_s'))} | {f['v11_regola'][:45]} | {f['vecchia']} | {A(f.get('anticipo_vecchia_s'))} |")
    S = R.get("per_fotogramma")
    if S:
        righe += ["", "## Corridoio e sterzo (fotogramma per fotogramma, 5 Hz, in moto)", "",
                  "Corridoio: v1.1 prevede dove va la bici (corridoio 1,30 m da sterzo + imbardata). Scarto = percorso VERO di Daniele (col "
                  "senno di poi) meno il centro del corridoio di v1.1, a 5 m davanti. Fuori = scarto > 0,65 m (il centro della bici esce).", "",
                  "Sterzo: **v1.1 non produce un angolo di sterzo**: produce una CORREZIONE LATERALE del corridoio ('sposta sx/dx di x m', "
                  "regole B1/B4/S8/C1/P1...), in ombra. Qui la confronto con lo scarto vero di Daniele a 5 m (stesso verso = Daniele e' "
                  "andato da quella parte) e nel video accanto all'angolo vero dell'encoder sterzo di Daniele (gradi di colonna, + = destra).", "",
                  f"- fotogrammi in moto: {S['fotogrammi_in_moto']}; scarto corridoio a 5 m: mediana {S['corridoio_scarto5_mediana_m']} m, "
                  f"p90 {S['corridoio_scarto5_p90_m']} m; Daniele dentro il corridoio di v1.1 nel {S['corridoio_daniele_dentro_pct']}% dei fotogrammi",
                  f"- v1.1 propone una correzione di sterzo in {S['sterzo_v11_fotogrammi']} fotogrammi: stesso verso di Daniele {S['sterzo_stesso_verso']}, "
                  f"verso opposto {S['sterzo_verso_opposto']}, Daniele dritto (scarto < 0,1 m) {S['sterzo_daniele_dritto']}",
                  f"- azioni di v1.1 nei fotogrammi in moto: {', '.join(f'{k} {v}' for k, v in sorted(S['azioni_v11'].items(), key=lambda kv: -kv[1]))}",
                  f"- fotogrammi con almeno un disaccordo: {S['frame_disaccordo']}"]
    if P:
        righe += ["", "### Minuto per minuto: tabella", "", "| minuto | Daniele frena (fot.) | v1.1 frena/rallenta (fot.) | v1.1 sterza (fot.) | stesso verso / opposto | scarto 5 m mediano | fuori corridoio (fot.) | azioni v1.1 |",
                  "|---|---|---|---|---|---|---|---|"]
        byk = {}
        for p in P:
            if p["v"] > RG.IN_MOTO: byk.setdefault(int(T(p["t"]) // 60), []).append(p)
        for mi in sorted(byk):
            q = byk[mi]; sc = [abs(p["scarto5"]) for p in q if p["scarto5"] is not None]; az = {}
            for p in q: az[p["azione"]] = az.get(p["azione"], 0) + 1
            righe.append(f"| {mi} | {sum(p['frena_d'] for p in q)} | {sum(p['azione'] in AN.FRENA for p in q)} | {sum(bool(p['lato']) for p in q)} | "
                         f"{sum(p['stesso_verso'] is True for p in q)} / {sum(p['stesso_verso'] is False for p in q)} | "
                         f"{(round(float(np.median(sc)), 2) if sc else '')} | {sum(x > HWC for x in sc)} | {', '.join(f'{k} {v}' for k, v in sorted(az.items(), key=lambda kv: -kv[1]))} |")
    ev = []
    for e in (episodi_disaccordo(P) if P else []):
        ev.append((e["t"], f"DISACCORDO ({e['fine'] - e['t'] + 0.2:.1f} s): {e['esempio']} — v1.1: {e['v11']}"
                   + (f"; sterzo vero Daniele {e['sterzo_deg']:+.1f} gradi" if e.get("sterzo_deg") is not None else "")))
    for f in R["frenate_daniele"]:
        ev.append((f["t"], f"FRENATA di Daniele da {f['v0_kmh']} km/h, perche' **{f['causa']}** — v1.1: **{f['v11']}**"
                   + (f" ({f['v11_regola']})" if f["v11_regola"] else "") + (f" anticipo {f['anticipo_v11_s']:+.1f} s" if f.get("anticipo_v11_s") is not None else "") + f"; vecchia: **{f['vecchia']}**"
                   + (f" anticipo {f['anticipo_vecchia_s']:+.1f} s" if f.get("anticipo_vecchia_s") is not None else "") + (f" ({f['vecchia_motivo']})" if f["vecchia_motivo"] else "")))
    for s in R["sterzate_daniele"]:
        ev.append((s["t"], f"sterzata di Daniele da {s['v0_kmh']} km/h, perche' {s['causa']} — v1.1 sterza: {s['v11_sterza']}"))
    for e in R["in_piu_v11"]:
        ev.append((e["t"], f"falso allarme **v1.1** ({e['durata_s']} s): {e['motivo']}"))
    for e in R["in_piu_vecchia"]:
        ev.append((e["t"], f"falso allarme **vecchia** ({e['durata_s']} s): {e['motivo']}"))
    ev.sort()
    righe += ["", "## Minuto per minuto: frenate, sterzate, falsi allarmi e disaccordi (episodi >= 0,4 s)", ""]
    cur = None
    for t, txt in ev:
        mi = int(T(t) // 60)
        if mi != cur:
            righe += ["", f"### minuto {mi}", ""]; cur = mi
        righe.append(f"- {mmss(T(t))} {txt}")
    if not ev:
        righe.append("Niente: nessuna frenata o sterzata di Daniele e nessun falso allarme.")
    open(md, "w").write("\n".join(righe) + "\n")
    print("->", md)


if __name__ == "__main__":
    main()
