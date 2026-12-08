#!/usr/bin/env python3
"""video_asmile_nuovo.py — lo STESSO formato del video di confronto (video_confronto_v5_regole.py --arancione) col NUOVO ASMILE
(asmile_nuovo.py: oggetti ricchi + tracce + filtri + linea trasversale + corridoio nuovo + regole_asmile):
  sopra: fotogramma rettificato + segmentazione di Asmile (round4 c1 INT8), corridoio NUOVO arancione (+-0,65 m), percorso vero di
         Daniele azzurro, oggetti TENUTI (rosso = dentro il corridoio, bianco = a lato, con id traccia) e TOLTI dai filtri (grigio,
         con l'id del filtro: F1 a terra, F3 largo finto, F4 occlusione, ...), linea di STOP e varco;
  sotto: DANIELE (velocita', frena) / ASMILE: azione [REGOLA] motivo (+ sterzo) / PRIMA (policy di oggi, stesso istante) e la
         striscia degli ultimi 20 s (Daniele, Asmile nuovo, prima).
Uscita: asmile-loggers/_confronti_arancione/<sessione>_v2.mp4 + .md (tabella delle correzioni e numeri prima/dopo).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/video_asmile_nuovo.py <sessione> [--tag finale] [--resa v3|v2]
v3 (Daniele 06/12, "come segmenta e vede REALE Asmile in guida"): stessa mappa 512x288 di bordo ingrandita 2x NEAREST, solo
gli oggetti riempiti col colore della distanza e contorno sui pixel veri, etichette "classe distanza m", strada/muri non
dipinti, riquadro primo ostacolo nel corridoio + TTC, tacche 3/5/10/20 m (training/virtuale/resa_seg_v3.py). Cambia solo il
disegno: decisioni, regole e righe sotto identiche a v2. Uscita <sessione>_v3.mp4 + .md.
"""
import argparse, csv, json, math, os, subprocess, sys, time
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
import video_confronto_v5_regole as VC          # noqa: E402  (GRUPPI, colori, Calib, CROP, PC, RUN)
from montaggio import montaggio                  # noqa: E402
import resa_seg_v3 as RS                         # noqa: E402
import asmile_nuovo as AN                        # noqa: E402  (ricca_di: ASMILE_RICCA = classi di una copia, 08/12)

COL_AZ = {"niente": (0, 160, 0), "allerta": (0, 200, 200), "sterzo_correzione": (255, 200, 0), "rallenta": (0, 170, 255),
          "frena_dolce": (0, 110, 255), "stop_linea": (255, 0, 255), "emergenza": (0, 0, 255)}
FRENA = ("rallenta", "frena_dolce", "stop_linea", "emergenza")


def episodi_c6(ser, t0v):
    """episodi della regola C6 nella serie del rigioco (azione piu' grave dell'episodio; episodi separati da > 1 s)."""
    G = {"allerta": 1, "rallenta": 3, "frena_dolce": 4}; out = []; last = -9.0
    for x in ser:
        if x[3] != "C6":
            continue
        if x[0] - last > 1.0:
            tv = x[0] - t0v; out.append(dict(video=f"{int(tv // 60):02d}:{tv - 60 * int(tv // 60):04.1f}", azione=x[2], motivo=x[4][:110]))
        elif G.get(x[2], 0) > G.get(out[-1]["azione"], 0):
            out[-1].update(azione=x[2], motivo=x[4][:110])
        last = x[0]
    return out


def scrivi_md(out, sess, ris, n, c6=()):
    S = ris["sessioni"][sess]; p, d = S["prima"], S["dopo"]
    with open(os.path.splitext(out)[0] + ".md", "w") as fo:
        fo.write(f"# Asmile NUOVO contro Daniele — {sess} (05/12)\n\nVideo: `{os.path.relpath(out, ROOT)}` ({n} fotogrammi, solo i tratti in moto; "
                 "tempi = minuti:secondi del video intero). Catena come a bordo (segmentazione round4 c1 INT8 + stereo due camere) + oggetti ricchi "
                 "+ tracce (la distanza non salta) + filtri F* + linea trasversale + corridoio nuovo + LIVELLO REGOLE (training/virtuale/regole_asmile.py). "
                 "Nella riga ASMILE: azione [id della regola] motivo. PRIMA = policy di oggi col corridoio arancione (video del 05/12 mattina).\n\n")
        fo.write("| | frenate di Daniele | prese (da 2 s prima) | frenate di Asmile in moto | emergenze | in piu' | in piu'/min |\n|---|---|---|---|---|---|---|\n")
        for k, m in (("PRIMA (policy di oggi)", p), ("DOPO (Asmile nuovo)", d)):
            fo.write(f"| {k} | {m['frenate_daniele']} | {m['prese']} | {m['episodi_in_moto']} | {m['emergenze']} | {m['in_piu']} | {m['in_piu_al_minuto']} |\n")
        fo.write(f"\nTempo del livello regole per chiamata (Python sul Mac): mediana {S['regole_us']['mediana']} us, p99 {S['regole_us']['p99']} us.\n")
        if c6:
            fo.write("\n## C6 — a lato o che entrano, in movimento verso il corridoio (regola SUPER IMPORTANTE di Daniele)\n\n"
                     "Nel video: cerchio + freccia GIALLA = da tenere d'occhio (freccia = velocita' laterale propria, 1 s di moto); ARANCIO = entra "
                     "prima che passiamo (o e' gia' dentro): Asmile rallenta/frena con le regole di persona o veicolo.\n\n| video | azione | motivo |\n|---|---|---|\n")
            for e in c6:
                fo.write(f"| {e['video']} | {e['azione']} | {e['motivo']} |\n")
        if S["correzioni"]:
            fo.write("\n## Le 22 correzioni di Daniele: cosa fa Asmile adesso in quel momento\n\n| # | video | atteso (Daniele) | PRIMA | DOPO: azione [regola] motivo | esito |\n|---|---|---|---|---|---|\n")
            for c in S["correzioni"]:
                fo.write(f"| {c['n']} | {c['video']} | {', '.join(c['atteso'])} | {c['prima']} | {c['dopo']} | {c['esito']} |\n")
        fo.write("\n## Le frenate di Daniele\n\n| video | da km/h | perche' (maestro) | PRIMA | DOPO | regola che frena |\n|---|---|---|---|---|---|\n")
        for f in S["frenate_daniele"]:
            fo.write(f"| {f['video']} | {f['v0_kmh']} | {f['causa']} | {f['prima']} | {f['dopo']} | {f['dopo_regola']} |\n")
        fo.write("\n## Frenate IN PIU' di Asmile nuovo (Daniele non frena)\n\n| video | s | regola e motivo |\n|---|---|---|\n")
        for e in S["in_piu_dopo"]:
            fo.write(f"| {e['video']} | {e['durata_s']} | {e['motivo']} |\n")
    print(f"FATTO {n} fotogrammi -> {out}")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sessione"); ap.add_argument("--tag", default="finale")
    ap.add_argument("--resa", default="v3", choices=("v2", "v3")); ap.add_argument("--sfondo", default="bordo_strada", choices=("bordo_strada", "niente"))
    ap.add_argument("--max", type=int, default=0, help="solo i primi N fotogrammi (prova della resa)")
    ap.add_argument("--nome", default="", help="suffisso del file (default = resa; 06/12 sera: v4 = resa v3 + C6 visibile)")
    # 07/12 (confronto_v11.py): cartella di uscita, file risultati e policy VECCHIA letta dal registro di bordo invece del rigioco arancione
    ap.add_argument("--out-dir", default=""); ap.add_argument("--ris", default="")
    ap.add_argument("--disaccordi", default="", help="json per fotogramma di confronto_v11.py (sterzo vero, scarto corridoio, disaccordi)")
    ap.add_argument("--prima-bordo", default="", help="json [[t, stato, v, motivo], ...] della policy vecchia dal registro di bordo")
    # 08/12: i video grezzi .h264 dei giri sono su TeraBox (tolti dal Mac). --da-video rifa' il video da un video v3 gia' fatto dello
    # stesso giro (stessi fotogrammi in moto, nello stesso ordine): prende la colonna "cosa vede la rete" (512x288, l'ingresso VERO della
    # rete, compresso h264) e la usa come sfondo (ingrandita 2x) e come ingresso nel pannello. Decisioni e disegni = rigioco nuovo.
    ap.add_argument("--da-video", default="")
    a = ap.parse_args()
    sess = a.sessione
    out = os.path.join(a.out_dir or os.path.join(VC.LOGS, "_confronti_arancione"), f"{sess}_{a.nome or a.resa}.mp4"); os.makedirs(os.path.dirname(out), exist_ok=True)
    L = [json.loads(l) for l in open(os.path.join(VC.LOGS, "_maestro_video", f"{sess}.jsonl"))]
    testa = L[0]; fot = [x for x in L if x["tipo"] == "fotogramma"]; ev = [x for x in L if x["tipo"] == "frenata" and not x.get("prova")]
    stz = [x for x in L if x["tipo"] == "sterzata"]
    nv = json.load(open(os.path.join(VC.RUN, f"nuovo_{sess}_{a.tag}.json")))
    ris = json.load(open(a.ris or os.path.join(HERE, f"risultati_asmile_nuovo_{a.tag}.json")))
    _rc = np.load(AN.ricca_di(sess)); cls = _rc["classi"]; ZC = _rc["Z"]
    ser = nv["serie"]; viste = nv["viste"]; XC = np.array(nv["XC"]); ts_ = np.array([x[0] for x in ser])
    old = (json.load(open(a.prima_bordo)) if a.prima_bordo else
           json.load(open(os.path.join(VC.RUN, f"regole_{sess}_arancione.json")))["serie"]["bordo_asmile_arancione"]); to_ = np.array([x[0] for x in old])
    nome_prima = "VECCHIA (registro di bordo)" if a.prima_bordo else "PRIMA (policy di oggi)"
    tf = np.array(nv["t_ms"]) / 1000.0; t0v = testa["t0_ms"] / 1000.0
    lut = np.zeros((256, 3), np.uint8); has = np.zeros(256, bool)
    # 08/12: in classi_pi.json alcuni nomi "it" sono doppi (persona 0/58, ringhiera 24/55, buca 30/53, bidone 18/60): un dizionario nome->id
    # teneva solo l'ULTIMO id (persona -> 58, alias che il modello non usa: la persona vera id 0 restava senza colore). Tutti gli id.
    cl = {}
    for c in json.load(open(os.path.join(ROOT, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]:
        cl.setdefault(c["it"], []).append(c["id"])
    for _, col, nomi in VC.GRUPPI:
        for nm in nomi:
            if nm in cl:
                lut[cl[nm]] = col; has[cl[nm]] = True   # cl[nm] = lista di id
    cal = VC.Calib.load(os.path.join(ROOT, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    h_cam, pitch, _ = montaggio("asmile-001", os.path.join(ROOT, testa["montaggio"]))
    cw, ch, y0 = VC.CROP; x0 = (1280 - cw) // 2; sc = VC.W_IN / cw
    PF = {round(p["t"], 2): p for p in json.load(open(a.disaccordi))} if a.disaccordi else {}
    OW, OH, BH = 1024, 576, (250 if PF else 220); k2 = OW / VC.W_IN

    def proj(X, Z):
        ang = math.atan2(h_cam, Z) - math.radians(pitch)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    sd = os.path.join(VC.LOGS, "asmile-001", sess)
    tms = [int(r["t_ms"]) for r in csv.DictReader(open(os.path.join(sd, "frames_right.csv"))) if (r.get("t_ms") or "").strip().isdigit()]
    if a.da_video:
        p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-i", a.da_video, "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                             stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
        vw_old, vh_old = 1536, 576 + (250 if PF else 220)
        try:
            import json as _j
            info = _j.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "json", a.da_video],
                                           capture_output=True, text=True).stdout)["streams"][0]
            vw_old, vh_old = int(info["width"]), int(info["height"])
        except Exception:
            pass
    else:
        p = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", sd + "_right.h264", "-fps_mode", "passthrough",
                              "-pix_fmt", "gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    TW = OW + (512 if a.resa == "v3" else 0)          # v3: colonna a destra con l'ingresso vero della rete 512x288
    # h264 (libx264 crf 18), mai mp4v: i v2 in mpeg4 erano a blocchi di compressione (06/12)
    vw = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
                           "-s", f"{TW}x{OH + BH}", "-r", "15", "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "slow",
                           "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    zz = np.array(VC.PC.ZG)
    in_fr = np.array([r["in_frenata"] for r in fot]); vv = np.array([r["v"] for r in fot]); acc = np.array([r["acc"] for r in fot])
    i = -1; n = 0; t_start = time.time()
    while True:
        if not a.da_video:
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
        if a.da_video:
            b = p.stdout.read(vw_old * vh_old)
            if len(b) < vw_old * vh_old:
                break
            img512 = np.frombuffer(b, np.uint8).reshape(vh_old, vw_old)[20:308, 1024:1536].copy()
            base = cv2.cvtColor(cv2.resize(img512, (OW, OH), interpolation=cv2.INTER_LINEAR), cv2.COLOR_GRAY2BGR)
        else:
            g = np.frombuffer(b, np.uint8).reshape(800, 1280)
            rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
            base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
            img512 = cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (VC.W_IN, 288), interpolation=cv2.INTER_AREA)   # ingresso vero della rete
        k = int(np.searchsorted(ts_, ti + 1e-3)) - 1; x = ser[k] if k >= 0 else None
        if a.resa == "v2":
            c_ = cv2.resize(cls[j], (OW, OH), interpolation=cv2.INTER_NEAREST); m_ = has[c_]
            base[m_] = (0.6 * base[m_] + 0.4 * lut[c_][m_]).astype(np.uint8)
        else:
            mac = RS.macchie(cls[j], ZC[j]); vk = viste[k] if k >= 0 else []
            for o in vk:                                     # distanza della TRACCIA di Asmile sulla sua macchia (se c'e')
                if o.get("varco") or o.get("stop") or o.get("lontano") or "fondo" in o or not o.get("tenuto"):
                    continue
                u_, v_ = proj(o["x"], max(o["d"], 1.0)); u2, v2 = u_ / 2.0, min(v_ / 2.0, 287)
                best, bd = None, 9.0
                for mm in mac:
                    if RS.FAM_DI_NOME.get(o["classe"]) != mm["fam"]:
                        continue                             # solo la macchia della stessa famiglia (un 'muri' non ha macchia)
                    bx, by, bw, bh = mm["box"]
                    if u2 < bx - 8 or u2 > bx + bw + 8 or v2 < by - 8 or v2 > by + bh + 8:
                        continue
                    yy, xx = np.nonzero(mm["m"]); dd = float(np.min(np.hypot(xx - u2, yy - v2)))
                    if dd < bd:
                        best, bd = mm, dd
                if best is not None and (best.get("id") is None or o["zona"] == "dentro"):
                    best.update(d=o["d"], id=o["id"], zona=o["zona"], evidenzia=o["zona"] == "dentro")
            RS.disegna(base, cls[j], mac, sfondo=a.sfondo, alfa=0.35)
            # 08/12 (Daniele A, 171444 00:22.6: "auto 1,6 m / 3,1 m / 1,0 m" su tronchi e pali): etichetta solo le macchie che Asmile
            # tiene come oggetto (traccia tenuta sulla macchia) o grandi (>= 150 px a 512x288); i pezzetti della segmentazione restano
            # colorati ma senza nome/distanza
            lab = sorted([mm for mm in mac if mm["d"] is not None and (mm["d"] < 8.0 or mm.get("zona") == "dentro") and (mm.get("id") is not None or mm["area"] >= 150)],
                         key=lambda mm: mm["d"])[:8]
            for mm in lab:
                bx, by, bw, bh = mm["box"]; t_ = f"{mm['classe'][:12]} {mm['d']:.1f} m" + (f" #{mm['id']}" if mm.get("zona") == "dentro" else "")
                yy, xx = np.nonzero(mm["m"]); top = int(yy.min()); xt = int(np.median(xx[yy <= top + 2]))   # sopra il punto piu' alto
                (tw, th), _ = cv2.getTextSize(t_, 0, 0.45, 1); px, py = min(max(2, 2 * xt - tw // 2), OW - tw - 4), max(th + 4, 2 * top - 5)
                cv2.rectangle(base, (px - 2, py - th - 3), (px + tw + 2, py + 3), (0, 0, 0), -1)
                cv2.line(base, (px - 2, py + 3), (px + tw + 2, py + 3), RS.COL_FAM[mm["fam"]], 2)
                cv2.putText(base, t_, (px, py), 0, 0.45, (80, 80, 255) if mm.get("zona") == "dentro" else (255, 255, 255), 1, cv2.LINE_AA)
        for xs, col, spx in ((np.array([np.nan if q is None else q for q in r["x_vero"]]), VC.AZZURRO, 2), (XC[j], VC.ARANCIO, 3)):
            ok = np.isfinite(xs) & (zz >= 1.0)
            if ok.sum() < 3:
                continue
            for sg in (-VC.HW, VC.HW):
                cv2.polylines(base, [np.array([proj(x + sg, z) for x, z in zip(xs[ok], zz[ok])], np.int32)], False, col, spx, cv2.LINE_AA)
        for zr in ((5, 10) if a.resa == "v2" else (3, 5, 10, 20)):
            iz = int(np.argmin(abs(zz - zr))); xa = XC[j][iz]; p1, p2 = proj(xa - VC.HW, zr), proj(xa + VC.HW, zr)
            cv2.line(base, p1, p2, VC.ARANCIO, 1); cv2.putText(base, f"{zr} m", (p2[0] + 4, p2[1] + 4), 0, 0.4, (255, 255, 255), 1)
        for o in (viste[k] if k >= 0 else []):
            if "fondo" in o:
                cv2.putText(base, f"fondo: {o['fondo']}", (8, OH - 10), 0, 0.5, (255, 255, 255), 1, cv2.LINE_AA); continue
            if o.get("lontano"):                             # 08/12 (V3): veicolo oltre 15 m nel corridoio, tracciato
                u_, v_ = proj(o["x"], max(o["d"] + 0.30, 1.0))
                cv2.putText(base, f"veicolo {o['d']:.0f} m" + (f" {o['vp']:+.1f} m/s" if o.get("n", 0) >= 5 else ""), (max(4, u_ - 40), max(14, v_ - 8)), 0, 0.42, (255, 200, 120), 1, cv2.LINE_AA); continue
            if o.get("varco"):
                cv2.putText(base, f"varco {o['larghezza']:.2f} m a {o['d']:.1f} m", (OW - 230, OH - 30), 0, 0.5, (255, 255, 0), 1, cv2.LINE_AA); continue
            if o.get("stop"):
                u_, v_ = proj(0.0, max(o["d"] + 0.3, 1.0)); okl = o.get("viste", 0) >= 2
                cv2.putText(base, f"STOP ({o['da']}) {o['d']:.1f} m" if okl else f"riga non confermata {o['d']:.1f} m (non e' uno stop)",
                            (max(4, u_ - 90), min(v_, OH - 8)), 0, 0.55 if okl else 0.45, (255, 0, 255) if okl else (150, 150, 150), 2 if okl else 1, cv2.LINE_AA); continue
            if o["cat"] == "struttura" and o["zona"] != "dentro" and o["tenuto"]:
                continue
            u_, v_ = proj(o["x"], max(o["d"] + 0.30, 1.0)); v_ = min(v_, OH - 4)
            if a.resa == "v3" and o["tenuto"]:
                continue                                     # v3: gli oggetti tenuti sono le macchie etichettate sopra
            if o["tenuto"]:
                col = (0, 0, 255) if o["zona"] == "dentro" else (230, 230, 230)
                cv2.circle(base, (u_, v_), 6 if o["zona"] == "dentro" else 4, col, -1)
                cv2.putText(base, f"{o['classe'][:10]} {o['d']:.1f} m #{o['id']}", (u_ - 40, max(14, v_ - 10)), 0, 0.45, col, 1 + (o["zona"] == "dentro"), cv2.LINE_AA)
            elif o["zona"] == "dentro" and o["perche"] != "F10":
                cv2.circle(base, (u_, v_), 3, (120, 120, 120), -1)
                cv2.putText(base, f"{o['perche']} {o['classe'][:8]} {o['d']:.1f}", (u_ - 30, max(14, v_ - 6)), 0, 0.38, (150, 150, 150), 1, cv2.LINE_AA)
        # C6 (06/12 sera, Daniele SUPER IMPORTANTE): oggetti a lato / che entrano che si muovono DA SOLI verso il corridoio = "da tenere
        # d'occhio" (GIALLO) con la freccia della loro velocita' laterale propria (1 s di moto); ARANCIO/ROSSO = entra prima che passiamo
        for o in (viste[k] if k >= 0 else []):
            q = o.get("occhio") if isinstance(o, dict) else None
            if not q:
                continue
            dx = (-1.0 if (o["xr0"] + o["xr1"]) >= 0 else 1.0) * q["v_in"]
            d_ = max(o["d"] + 0.30, 1.0); p1 = proj(o["x"], d_); p2 = proj(o["x"] + dx, d_)
            p1 = (p1[0], min(p1[1], OH - 4)); p2 = (p2[0], min(p2[1], OH - 4))
            col = (0, 60, 255) if q["entra"] else (0, 230, 255)
            cv2.circle(base, p1, 7, col, 2)
            cv2.arrowedLine(base, p1, p2 if abs(p2[0] - p1[0]) >= 12 else (p1[0] + (12 if dx > 0 else -12), p1[1]), col, 3, cv2.LINE_AA, tipLength=0.35)
            t_ = (f"C6 {o['classe'][:8]} DENTRO {q['v_in']:.1f} m/s" if q["gap"] <= 0 else f"C6 {o['classe'][:8]} entra fra {q['t_in']:.1f} s") if q["entra"] \
                else f"C6 da tenere d'occhio {q['v_in']:.1f} m/s"
            (tw, th), _ = cv2.getTextSize(t_, 0, 0.5, 2); px = min(max(2, p1[0] - tw // 2), OW - tw - 4); py = min(max(th + 40, p1[1] + 26), OH - 26)
            cv2.rectangle(base, (px - 2, py - th - 3), (px + tw + 2, py + 4), (0, 0, 0), -1)
            cv2.putText(base, t_, (px, py), 0, 0.5, col, 2, cv2.LINE_AA)
        if a.resa == "v3":
            dentro = sorted([o for o in (viste[k] if k >= 0 else []) if not o.get("varco") and "fondo" not in o and ((o.get("stop") and o.get("viste", 0) >= 2) or (o.get("tenuto") and o.get("zona") == "dentro"))],
                            key=lambda o: o["d"])
            if dentro:
                o = dentro[0]; nm = f"STOP ({o.get('da', '')})" if o.get("stop") else o["classe"]; vms = vv[j]
                ttc = o["d"] / vms if vms > 0.3 else None
                t_ = f"primo ostacolo nel corridoio: {nm} {o['d']:.1f} m" + (f"   TTC {ttc:.1f} s" if ttc is not None else "   TTC -")
                colb = (60, 60, 255) if ttc is not None and ttc < 3.0 else (0, 220, 255)
            else:
                t_, colb = "corridoio: nessun ostacolo tenuto da Asmile", (80, 220, 80)
            (tw, th), _ = cv2.getTextSize(t_, 0, 0.6, 2); px = max(8, (OW - tw) // 2)
            cv2.rectangle(base, (px - 8, 6), (min(OW - 2, px + tw + 8), 36), (0, 0, 0), -1)
            cv2.putText(base, t_, (px, 28), 0, 0.6, colb, 2, cv2.LINE_AA)
        else:
            cv2.rectangle(base, (6, 6), (150, 8 + 17 * (len(VC.GRUPPI) + 3)), (0, 0, 0), -1)
            cv2.putText(base, "segmentazione Asmile", (10, 20), 0, 0.4, (255, 255, 255), 1)
            for kk, (nm, col, _) in enumerate(VC.GRUPPI):
                cv2.rectangle(base, (10, 27 + 17 * kk), (22, 37 + 17 * kk), col, -1); cv2.putText(base, nm, (28, 37 + 17 * kk), 0, 0.4, (230, 230, 230), 1)
            cv2.putText(base, "arancione=corridoio NUOVO", (10, 37 + 17 * len(VC.GRUPPI)), 0, 0.4, VC.ARANCIO, 1)
            cv2.putText(base, "azzurro=percorso vero", (10, 54 + 17 * len(VC.GRUPPI)), 0, 0.4, VC.AZZURRO, 1)
            cv2.putText(base, "grigio=tolto dai filtri F*", (10, 71 + 17 * len(VC.GRUPPI)), 0, 0.4, (160, 160, 160), 1)
        bar = np.zeros((BH, OW, 3), np.uint8)
        fr_d = bool(in_fr[j]) or (-acc[j] > 0.8 and vv[j] > 1.0)
        pfj = PF.get(round(fot[j]["t_ms"] / 1000, 2)) if PF else None
        sdg = fot[j].get("sterzo_deg")
        cv2.putText(bar, f"DANIELE  {vv[j] * 3.6:4.1f} km/h  decel {max(-acc[j], 0):.1f} m/s2  " + ("FRENA" if fr_d else ("fermo" if vv[j] < 1.0 else "guida"))
                    + (f"   sterzo vero {abs(sdg):.1f} gradi {'dx' if sdg > 0 else 'sx'}" if PF and sdg is not None else "")
                    + (f"   scarto dal corridoio v1.1 a 5 m {pfj['scarto5']:+.2f} m" if pfj and pfj.get("scarto5") is not None else ""),
                    (8, 22), 0, 0.6, (60, 60, 255) if fr_d else (230, 230, 230), 2 if fr_d else 1, cv2.LINE_AA)
        if x:
            az, reg, mot, dec, sl, sm = x[2], x[3], x[4], x[5], x[6], x[7]
            txt = f"ASMILE   {az.upper()} [{reg}]" + (f"  decel {dec:.2f}" if az in FRENA else "") + (f"  sterzo: sposta {sl} {sm:.2f} m (correzione laterale)" if sl else "  sterzo: nessuna correzione")
            cv2.putText(bar, txt[:90], (8, 50), 0, 0.62, COL_AZ.get(az, (200, 200, 200)), 2 if az in FRENA else 1, cv2.LINE_AA)
            cv2.putText(bar, f"         {mot}"[:125], (8, 72), 0, 0.45, (200, 200, 200), 1, cv2.LINE_AA)
        ko = int(np.searchsorted(to_, ti + 1e-3)) - 1
        if ko >= 0:
            cv2.putText(bar, f"{nome_prima}: {old[ko][1]}  {old[ko][3]}"[:120], (8, 96), 0, 0.45, VC.COL_STATO.get(old[ko][1], (200, 200, 200)), 1, cv2.LINE_AA)
        prox = [e for e in ev if 0 <= e["t_ms"] / 1000 - ti <= 3.0 or e["t_ms"] / 1000 <= ti <= e["t_ms"] / 1000 + e["durata_s"]]
        pst = [e for e in stz if 0 <= e["t_ms"] / 1000 - ti <= 3.0 or e["t_ms"] / 1000 <= ti <= e["t_ms"] / 1000 + e["durata_s"]]
        cv2.putText(bar, f"{sess}  video {VC.hh(ti - t0v)}  f{i}   Asmile {a.nome or 'NUOVO'} (regole_asmile)" + (f"   perche' di Daniele (maestro): {prox[0]['causa']}" if prox else "")
                    + (f"   sterza (maestro): {pst[0]['causa']}" if pst else ""),
                    (8, 118), 0, 0.42, (170, 170, 170), 1, cv2.LINE_AA)
        X0, X1 = 90, OW - 10; W_ = X1 - X0; t_a = ti - VC.STRISCIA_S
        for yy, nome in ((146, "Daniele"), (172, "Asmile"), (198, "prima")):
            cv2.putText(bar, nome, (8, yy + 4), 0, 0.42, (220, 220, 220), 1)
        for kk in range(int(np.searchsorted(tf, t_a)), j + 1):
            xx = X0 + int((tf[kk] - t_a) / VC.STRISCIA_S * W_)
            fd = in_fr[kk] or (-acc[kk] > 0.8 and vv[kk] > 1.0)
            cv2.line(bar, (xx, 138), (xx, 152), (40, 40, 230) if fd else ((80, 80, 80) if vv[kk] < 1.0 else (0, 110, 0)), 3)
        for kk in range(int(np.searchsorted(ts_, t_a)), k + 1):
            xx = X0 + int((ts_[kk] - t_a) / VC.STRISCIA_S * W_); cv2.line(bar, (xx, 164), (xx, 178), COL_AZ.get(ser[kk][2], (128, 128, 128)), 3)
        for kk in range(int(np.searchsorted(to_, t_a)), ko + 1):
            xx = X0 + int((to_[kk] - t_a) / VC.STRISCIA_S * W_); cv2.line(bar, (xx, 190), (xx, 204), VC.COL_STATO.get(old[kk][1], (128, 128, 128)), 3)
        if PF:
            cv2.putText(bar, "disacc.", (8, 228), 0, 0.42, (220, 220, 220), 1)
            for kk in range(int(np.searchsorted(tf, t_a)), j + 1):
                q = PF.get(round(tf[kk], 2)); xx = X0 + int((tf[kk] - t_a) / VC.STRISCIA_S * W_)
                cv2.line(bar, (xx, 216), (xx, 230), (0, 0, 255) if q and q["disaccordo"] else (60, 60, 60), 3)
            if pfj and pfj["disaccordo"]:
                cv2.rectangle(base, (OW - 470, OH - 26 - 22 * len(pfj["disaccordo"])), (OW - 4, OH - 4), (0, 0, 0), -1)
                for kd, dtxt in enumerate(pfj["disaccordo"]):
                    cv2.putText(base, ("DISACCORDO: " + dtxt)[:58], (OW - 464, OH - 12 - 22 * kd), 0, 0.52, (0, 0, 255), 2, cv2.LINE_AA)
        cv2.line(bar, (X1, 134), (X1, 208 + (30 if PF else 0)), (255, 255, 255), 1); cv2.putText(bar, "-20 s", (X0, 132), 0, 0.35, (160, 160, 160), 1)
        fr = np.vstack([base, bar])
        if a.resa == "v3":
            fr = np.hstack([fr, RS.pannello(img512, cls[j], OH + BH, (
                ("segmentazione Asmile round4 c1 int8, come a bordo", (255, 255, 255)),
                ("classi 512x288 ingrandite 2x; grigio = tolto da F*", (200, 200, 200)),
                ("arancione = corridoio NUOVO, azzurro = Daniele", VC.ARANCIO),
                ("C6 giallo + freccia = a lato, va verso di noi", (0, 230, 255)),
                ("C6 arancio = entra prima di noi: rallenta/frena", (0, 60, 255))))])
        vw.stdin.write(np.ascontiguousarray(fr).tobytes()); n += 1
        if a.max and n >= a.max:
            break
        if n % 900 == 0:
            print(f"{n} fotogrammi, {(time.time() - t_start) / n * 1000:.0f} ms/fot", flush=True)
    p.kill(); vw.stdin.close(); vw.wait()
    scrivi_md(out, sess, ris, n, episodi_c6(ser, t0v))
    if a.resa == "v3":
        md = os.path.splitext(out)[0] + ".md"; corpo = open(md).read()
        nota = ("> **Resa v3 (06/12, Daniele: \"come segmenta e vede REALE Asmile in guida\")** — cambia solo il DISEGNO: la mappa e' la "
                "stessa 512x288 del modello round4 c1 INT8 usata dalle decisioni (cache del rigioco, 5 Hz), ingrandita 2x senza "
                "interpolazione (a bordo non viene mai ingrandita); solo gli oggetti riempiti col colore della distanza (rosso vicino, "
                "blu lontano, 0-20 m) e contorno sui pixel veri della maschera; distanza = traccia di Asmile se cade sulla macchia, "
                "altrimenti stereo delle celle 8x8; strada solo a bordo sottile, muri non dipinti; riquadro primo ostacolo nel "
                "corridoio + TTC (= distanza / velocita' della ruota); colonna a destra = fotogramma che entra davvero nella rete (512x288, 1:1) e classi che escono (1:1); sfondo = ritaglio rettificato 1152x648 ridotto INTER_AREA; video h264 (libx264 crf 18), non piu' mp4v. Decisioni, regole e numeri qui sotto = rigioco gia' fatto, NON rifatto per il video "
                f"(tag {a.tag}). Script: training/virtuale/video_asmile_nuovo.py --resa v3 + resa_seg_v3.py.\n\n")
        open(md, "w").write(nota + corpo)


if __name__ == "__main__":
    main()
