#!/usr/bin/env python3
"""video_confronto_v5_regole.py — COSA VEDE ASMILE, COME SARA' A BORDO (Daniele 04/12: "ma la segmentazione c'e' in asmile di quel
video? deve vedere stop, ostacoli sul corridoio o altro. come sara' nella realta'").
Stile STANDARD di video_confronto.py su una sessione di PROVA, con la CATENA DI BORDO di rigioca_corridoio_v5.py:
  - sopra: fotogramma rettificato con la SEGMENTAZIONE DI ASMILE (round4 c1 INT8, l'export per il Pi) sovrapposta a colori per
    classe (legenda), corridoio ARANCIONE predetto da Asmile v5 (+-0,65 m), percorso vero di Daniele AZZURRO, oggetti di Asmile
    con la distanza STEREO (rosso = dentro il corridoio arancione), linea/cartello di stop visti;
  - sotto: DANIELE (velocita', frena) / ASMILE (stato delle regole sulla catena di bordo + "frena perche' <classe> a X m nel
    corridoio") / REGOLE col corridoio di bordo di oggi (confronto) e la striscia degli ultimi 20 s.
Solo i tratti in moto; tempi = minuti:secondi del video intero. Scrive <uscita>.md coi disaccordi e la diagnosi di ogni frenata.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/video_confronto_v5_regole.py <sessione> [--tag r5 --nome "round5 r5c1"]
     --tag: legge le uscite di rigioca_corridoio_v5.py --tag <tag> e scrive <sessione>_<tag>_regole.mp4 (round5, 04/12)
     (prima: tempo_v5.py prova e rigioca_corridoio_v5.py)
     --arancione: corridoio ARANCIONE = linea Tesla T4 (rigioca_corridoio_v5.py --arancione --sessioni ...), anche su sessioni
       senza tempo_v5 (es. 114254); uscita asmile-loggers/_confronti_arancione/<sessione>.mp4 + .md con le frenate in piu'
       spiegate (classe, distanza, dentro/fuori dal percorso vero, vicino < 1,5 m, maestro SAM 3). (05/12)
"""
import argparse, csv, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (os.path.join(ROOT, "pi", "autonomous"), os.path.join(ROOT, "logger", "depth"), os.path.join(ROOT, "training", "segmentation", "modello_pi"),
          os.path.join(ROOT, "training", "traiettoria")):
    sys.path.insert(0, p)
from stereo_common import Calib                     # noqa: E402
from piccolino.oggetti import CROP, W_IN            # noqa: E402
from tempo_v5 import RUN                            # noqa: E402
import prove_corridoio as PC                        # noqa: E402

LOGS = os.path.join(ROOT, "asmile-loggers")
RIS = os.path.join(HERE, "risultati_corridoio_v5_regole.json")
HW = PC.HW
ARANCIO, AZZURRO = (0, 140, 255), (255, 200, 0)
COL_STATO = {"NORMALE": (0, 160, 0), "CAUTO": (0, 200, 200), "CAUTIOUS": (0, 200, 200), "STOP": (0, 140, 255), "EMERGENZA": (0, 0, 255), "BLOCKED": (180, 0, 180)}
# colori per gruppo di classi (BGR) + legenda
GRUPPI = [("stop", (0, 0, 255), ["linea di stop a terra", "cartello stop"]),
          ("persona", (255, 0, 255), ["persona", "bambino", "passeggino", "carrozzina"]),
          ("veicolo", (255, 80, 0), ["auto", "furgone", "camion", "autobus", "trattore", "veicolo"]),
          ("bici/moto", (255, 255, 0), ["bici", "moto"]),
          ("ostacolo", (0, 165, 255), ["cono", "paletto", "palo", "barriera", "bidone", "panchina", "cancello", "recinzione", "ringhiera", "catena",
                                       "sbarra", "griglia", "buca", "gradino", "lampione", "fioriera", "palo_cartello", "cartello stradale", "semaforo"]),
          ("vetro/porta", (255, 200, 150), ["porta a vetri", "vetrina", "porta", "facciata a vetri"]),
          ("muro/edificio", (90, 90, 160), ["muri", "edifici", "arco", "alberi"]),
          ("strada", (60, 120, 60), ["strada", "tombino"]),
          ("marciapiede", (0, 220, 220), ["marciapiede", "cordolo"]),
          ("linee/strisce", (255, 255, 255), ["segnaletica orizzontale", "freccia a terra", "linee_stradali", "strisce"])]
STRISCIA_S = 20.0
TAG_GIRO = {"session_20261203_114254": "giro campione di giorno (sensori usati per tarare la tabella sterzo)",
            "session_20261203_171330": "PROVA (tenuta da parte)", "session_20261203_173452": "PROVA (tenuta da parte)"}


def scrivi_md_arancione(out, sess, ris, fr, n):
    F = ris["fonti"]["bordo_asmile"]; m = {k: F[k][sess] for k in F if sess in F[k]}
    in_piu = m["arancione"]["frenate_in_piu"]
    with open(os.path.splitext(out)[0] + ".md", "w") as fo:
        fo.write(f"# Asmile contro Daniele col corridoio ARANCIONE (linea Tesla T4) — {sess}\n\nCatena come a bordo, tutta Asmile: segmentazione "
                 "round4 c1 INT8 -> stereo due camere (calib #001 dell'epoca) -> oggetti.py + linea/cartello stop dalle maschere -> dentro/fuori "
                 "corridoio +-0,65 m -> regole della policy di oggi (nessun parametro toccato). Video: "
                 f"`{os.path.relpath(out, ROOT)}` (solo i tratti in moto, tempi = minuti:secondi del video intero). {TAG_GIRO.get(sess, '')}.\n\n")
        fo.write("| corridoio | frenate Daniele | prese (entro 2 s prima) | frenate Asmile in moto | emergenze | in piu' | in piu'/min |\n|---|---|---|---|---|---|---|\n")
        for k in ("bordo", "v5", "arancione", "vero"):
            if k in m:
                x = m[k]; nome = {"bordo": "bordo di oggi", "v5": "v5 (video)", "arancione": "ARANCIONE", "vero": "percorso vero (oracolo)"}[k]
                fo.write(f"| {nome} | {x['frenate_daniele']} | {x['prese']} | {x['episodi_in_moto']} | {x['emergenze']} | {x['in_piu']} | {x['in_piu_al_minuto']} |\n")
        fo.write("\n## Le frenate di Daniele\n\n| video | da km/h | perche' (maestro) | ARANCIONE | bordo | vero | diagnosi (arancione) | cosa vedeva Asmile nei 2 s prima |\n|---|---|---|---|---|---|---|---|\n")
        for x in fr:
            sn = lambda b: "SI" if b else "NO"
            fo.write(f"| {x['video']} | {x['v0_kmh']:.0f} | {x['causa_maestro']} | {sn(x['presa_arancione'])} | {sn(x['presa_corridoio_bordo'])} | "
                     f"{sn(x['presa_vero'])} | {x['diagnosi_arancione']} | {x['asmile_vedeva_arancione']} |\n")
        fo.write("\n## Frenate IN PIU' di Asmile (Daniele non frena) col corridoio arancione\n\n| video | s | regola | Asmile vedeva | fonte | rispetto al percorso VERO | < 1,5 m | maestro SAM 3 li' |\n|---|---|---|---|---|---|---|---|\n")
        for e in in_piu:
            vz = e.get("zona_percorso_vero"); sc = e.get("scarto_dal_vero_m")
            vtx = "-" if vz is None else (f"{vz} ({sc:+.2f} m dal bordo)" if sc is not None else vz)
            fo.write(f"| {e['video']} | {e['durata_s']} | {e['motivo'][:70]} | {e.get('classe') or '-'} a {e.get('d') if e.get('d') is not None else '-'} m, x {e.get('x')} | "
                     f"{e.get('fonte') or '-'} | {vtx} | {'SI' if e.get('vicino_sotto_1_5m') else ''} | {e.get('maestro_conferma') or '-'} |\n")
        fo.write("\n'scarto dal bordo' = distanza fra il lato dell'oggetto e la fascia 1,30 m attorno al percorso vero (negativo = dentro la fascia). "
                 "Il maestro (SAM 3 + stereo) guarda solo alcuni fotogrammi e non segna muri/edifici: 'nessun oggetto del maestro li'' non prova da solo un falso.\n")
    print(f"FATTO {n} fotogrammi -> {out}")


def hh(s):
    return f"{int(s // 60):02d}:{s % 60:04.1f}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--uscita"); ap.add_argument("--tag", default="")
    ap.add_argument("--nome", default="round4 c1"); ap.add_argument("--arancione", action="store_true"); a = ap.parse_args()
    if a.arancione and not a.tag:
        a.tag = "arancione"
    sess = a.sessione; suf = f"_{a.tag}" if a.tag else ""; CN = "arancione" if a.arancione else "v5"
    out = a.uscita or (os.path.join(LOGS, "_confronti_arancione", f"{sess}.mp4") if a.arancione else
                       os.path.join(LOGS, "_confronti_v5", f"{sess}_{a.tag or 'v5'}_regole.mp4")); os.makedirs(os.path.dirname(out), exist_ok=True)
    L = [json.loads(l) for l in open(os.path.join(LOGS, "_maestro_video", f"{sess}.jsonl"))]
    testa = L[0]; fot = [x for x in L if x["tipo"] == "fotogramma"]; ev = [x for x in L if x["tipo"] == "frenata" and not x.get("prova")]
    rg = np.load(os.path.join(RUN, f"arancione_{sess}.npz") if a.arancione else os.path.join(RUN, f"rigioco_{sess}.npz")); cls = np.load(os.path.join(RUN, f"catena_{sess}{suf}.npz"))["classi"]
    reg = json.load(open(os.path.join(RUN, f"regole_{sess}{suf}.json")))
    ser_a = reg["serie"][f"bordo_asmile_{CN}"]; ser_b = reg["serie"]["bordo_asmile_bordo"]; viste = reg["serie"][f"viste_{CN}"]
    ta_ = np.array([x[0] for x in ser_a]); tb_ = np.array([x[0] for x in ser_b])
    tf = rg["t_ms"] / 1000.0; t0v = testa["t0_ms"] / 1000.0
    lut = np.zeros((256, 3), np.uint8); has = np.zeros(256, bool)
    # 08/12: in classi_pi.json alcuni nomi "it" sono doppi (persona 0/58, ringhiera 24/55, buca 30/53, bidone 18/60): un dizionario nome->id
    # teneva solo l'ULTIMO id (persona -> 58, alias che il modello non usa: la persona vera id 0 restava senza colore). Tutti gli id.
    cl = {}
    for c in json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]:
        cl.setdefault(c["it"], []).append(c["id"])
    for _, col, nomi in GRUPPI:
        for n in nomi:
            if n in cl:
                lut[cl[n]] = col; has[cl[n]] = True   # cl[n] = lista di id
    cal = Calib.load(os.path.join(ROOT, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    from montaggio import montaggio
    h_cam, pitch, _ = montaggio("asmile-001", os.path.join(ROOT, testa["montaggio"]))
    cw, ch, y0 = CROP; x0 = (1280 - cw) // 2; sc = W_IN / cw
    OW, OH, BH = 1024, 576, 200; k2 = OW / W_IN

    def proj(X, Z):
        ang = math.atan2(h_cam, Z) - math.radians(pitch)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    sd = os.path.join(LOGS, "asmile-001", sess)
    tms = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))) if (r.get("t_ms") or "").strip().isdigit()]
    p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", sd + "_right.h264", "-fps_mode", "passthrough",
                          "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    vw = cv2.VideoWriter(out, cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (OW, OH + BH))
    zz = np.array(PC.ZG)
    in_fr = np.array([r["in_frenata"] for r in fot]); vv = np.array([r["v"] for r in fot]); acc = np.array([r["acc"] for r in fot])
    i = -1; n = 0; t_start = time.time()
    while True:
        b = p.stdout.read(1024000)
        if len(b) < 1024000:
            break
        i += 1
        if i >= len(tms):
            break
        ti = tms[i] / 1000.0
        j = int(np.searchsorted(tf, ti + 1e-3)) - 1
        if j < 0 or ti - tf[j] > 0.25:
            continue
        r = fot[j]
        g = np.frombuffer(b, np.uint8).reshape(800, 1280)
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        c_ = cv2.resize(cls[j], (OW, OH), interpolation=cv2.INTER_NEAREST); m_ = has[c_]
        base[m_] = (0.55 * base[m_] + 0.45 * lut[c_][m_]).astype(np.uint8)
        for xs, col, sp in ((np.array([np.nan if q is None else q for q in r["x_vero"]]), AZZURRO, 2), (rg["x"][j], ARANCIO, 3)):
            ok = np.isfinite(xs) & (zz >= 1.0)
            if ok.sum() < 3:
                continue
            sx = [proj(x - HW, z) for x, z in zip(xs[ok], zz[ok])]; dx = [proj(x + HW, z) for x, z in zip(xs[ok], zz[ok])]
            cv2.polylines(base, [np.array(sx, np.int32)], False, col, sp, cv2.LINE_AA); cv2.polylines(base, [np.array(dx, np.int32)], False, col, sp, cv2.LINE_AA)
        for zr in (5, 10, 15):
            iz = int(np.argmin(abs(zz - zr))); xa = rg["x"][j][iz]; p1, p2 = proj(xa - HW, zr), proj(xa + HW, zr)
            cv2.line(base, p1, p2, ARANCIO, 1); cv2.putText(base, f"{zr} m", (p2[0] + 4, p2[1] + 4), 0, 0.4, (255, 255, 255), 1)
        for o in sorted(viste[j] or [], key=lambda o: o["d"])[:8]:
            if o.get("fonte") == "sfondo" and o.get("zona") != "dentro":
                continue
            dentro = o.get("zona") == "dentro" or (o["fonte"] == "stop")
            u_, v_ = proj(o.get("x", 0.0), max(o["d"] + 0.30, 1.0))
            col = (0, 0, 255) if dentro else (210, 210, 210)
            nome = "STOP " + o.get("da", "") if o["fonte"] == "stop" else o["classe"]
            cv2.circle(base, (u_, min(v_, OH - 4)), 6 if dentro else 4, col, -1)
            cv2.putText(base, f"{nome} {o['d']:.1f} m", (u_ - 40, max(14, min(v_, OH - 4) - 10)), 0, 0.5 if dentro else 0.42, col, 2 if dentro else 1, cv2.LINE_AA)
        # legenda
        cv2.rectangle(base, (6, 6), (150, 8 + 17 * (len(GRUPPI) + 2)), (0, 0, 0), -1)
        cv2.putText(base, f"segmentazione Asmile ({a.nome})", (10, 20), 0, 0.4, (255, 255, 255), 1)
        for k, (nm, col, _) in enumerate(GRUPPI):
            cv2.rectangle(base, (10, 27 + 17 * k), (22, 37 + 17 * k), col, -1); cv2.putText(base, nm, (28, 37 + 17 * k), 0, 0.4, (230, 230, 230), 1)
        cv2.putText(base, "arancione=linea Tesla T4" if a.arancione else "arancione=corridoio v5", (10, 37 + 17 * len(GRUPPI)), 0, 0.4, ARANCIO, 1)
        cv2.putText(base, "azzurro=percorso vero", (10, 54 + 17 * len(GRUPPI)), 0, 0.4, AZZURRO, 1)
        # barra
        bar = np.zeros((BH, OW, 3), np.uint8)
        fr_d = bool(in_fr[j]) or (-acc[j] > 0.8 and vv[j] > 1.0)
        cv2.putText(bar, f"DANIELE  {vv[j] * 3.6:4.1f} km/h  decel {max(-acc[j], 0):.1f} m/s2  " + ("FRENA" if fr_d else ("fermo" if vv[j] < 1.0 else "guida")),
                    (8, 22), 0, 0.6, (60, 60, 255) if fr_d else (230, 230, 230), 2 if fr_d else 1, cv2.LINE_AA)
        ka = int(np.searchsorted(ta_, ti + 1e-3)) - 1; xa = ser_a[ka] if ka >= 0 else None
        if xa:
            st, motivo, cat, classe, dd = xa[1], xa[3], xa[4], xa[5], xa[6]
            frena = st in ("STOP", "EMERGENZA") and xa[2] > 1.0
            txt = f"ASMILE   {st}" + (f"  frena perche' {classe or cat} a {dd:.1f} m nel corridoio" if frena and dd is not None else
                                       (f"  frena: {motivo}" if frena else ""))
            cv2.putText(bar, txt[:100], (8, 48), 0, 0.6, COL_STATO.get(st, (200, 200, 200)), 2 if frena else 1, cv2.LINE_AA)
            cv2.putText(bar, f"         {motivo}"[:120], (8, 68), 0, 0.42, (190, 190, 190), 1, cv2.LINE_AA)
        kb = int(np.searchsorted(tb_, ti + 1e-3)) - 1
        if kb >= 0:
            cv2.putText(bar, f"(regole col corridoio di bordo di oggi: {ser_b[kb][1]})", (8, 90), 0, 0.45, COL_STATO.get(ser_b[kb][1], (200, 200, 200)), 1, cv2.LINE_AA)
        prox = [e for e in ev if 0 <= e["t_ms"] / 1000 - ti <= 3.0 or e["t_ms"] / 1000 <= ti <= e["t_ms"] / 1000 + e["durata_s"]]
        cv2.putText(bar, f"{sess}  video {hh(ti - t0v)}  f{i}   " + (TAG_GIRO.get(sess, "") if a.arancione else "PROVA (mai vista in allenamento)") + (f"   perche' di Daniele (maestro): {prox[0]['causa']}" if prox else ""),
                    (8, 112), 0, 0.42, (170, 170, 170), 1, cv2.LINE_AA)
        X0, X1 = 90, OW - 10; W_ = X1 - X0; t_a = ti - STRISCIA_S
        cv2.putText(bar, "Daniele", (8, 146), 0, 0.42, (220, 220, 220), 1); cv2.putText(bar, "Asmile", (8, 178), 0, 0.42, (220, 220, 220), 1)
        for k in range(int(np.searchsorted(tf, t_a)), j + 1):
            x = X0 + int((tf[k] - t_a) / STRISCIA_S * W_)
            fd = in_fr[k] or (-acc[k] > 0.8 and vv[k] > 1.0)
            cv2.line(bar, (x, 134), (x, 150), (40, 40, 230) if fd else ((80, 80, 80) if vv[k] < 1.0 else (0, 110, 0)), 3)
        for k in range(int(np.searchsorted(ta_, t_a)), ka + 1):
            x = X0 + int((ta_[k] - t_a) / STRISCIA_S * W_); cv2.line(bar, (x, 166), (x, 182), COL_STATO.get(ser_a[k][1], (128, 128, 128)), 3)
        cv2.line(bar, (X1, 130), (X1, 186), (255, 255, 255), 1); cv2.putText(bar, "-20 s", (X0, 130), 0, 0.35, (160, 160, 160), 1)
        vw.write(np.vstack([base, bar])); n += 1
        if n % 900 == 0:
            print(f"{n} fotogrammi, {(time.time() - t_start) / n * 1000:.0f} ms/fot", flush=True)
    p.kill(); vw.release()
    ris = json.load(open(RIS[:-5] + suf + ".json"))
    fr = [x for x in ris["frenate_catena_di_bordo"] if x["sessione"] == sess]
    if a.arancione:
        return scrivi_md_arancione(out, sess, ris, fr, n)
    in_piu = ris["fonti"]["bordo_asmile"]["v5"][sess]["frenate_in_piu"]
    with open(os.path.splitext(out)[0] + ".md", "w") as fo:
        fo.write(f"# Asmile come sara' a bordo: segmentazione + stereo + corridoio v5 + regole — {sess}\n\nSegmentazione di Asmile: **{a.nome}**. Video: `{os.path.relpath(out, ROOT)}` "
                 f"(minuti:secondi del video intero; nel mp4 solo i tratti in moto). Sessione di PROVA, mai vista in allenamento; nessuna soglia toccata.\n\n")
        fo.write(f"Frenate di Daniele: **{len(fr)}**, prese da Asmile (catena di bordo, corridoio v5): **{sum(x['presa_v5'] for x in fr)}**; "
                 f"col corridoio di bordo di oggi: {sum(x['presa_corridoio_bordo'] for x in fr)}. Frenate in piu' di Asmile: **{len(in_piu)}**.\n\n")
        fo.write("## Le frenate di Daniele, una per una\n\n| video | da km/h | perche' (maestro) | presa (v5) | presa (bordo) | diagnosi | cosa vedeva Asmile nei 2 s prima |\n|---|---|---|---|---|---|---|\n")
        for x in fr:
            fo.write(f"| {x['video']} | {x['v0_kmh']:.0f} | {x['causa_maestro']} ({x['causa_da']}) | {'SI' if x['presa_v5'] else 'NO'} | "
                     f"{'SI' if x['presa_corridoio_bordo'] else 'NO'} | {x['diagnosi']} | {x['asmile_vedeva']} |\n")
        fo.write("\n## Asmile frena e Daniele NO\n\n" + "".join(f"- {e['video']} per {e['durata_s']} s: {e['motivo']}\n" for e in in_piu) + "\n")
    print(f"FATTO {n} fotogrammi -> {out}")


if __name__ == "__main__":
    main()
