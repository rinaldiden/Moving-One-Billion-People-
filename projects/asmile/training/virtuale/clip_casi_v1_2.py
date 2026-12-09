#!/usr/bin/env python3
"""clip_casi_v1_2.py — i casi della v1.2 corretta da far decidere a Daniele (10/12, coordinatore dopo il VETO di asmile-regressione):
per ogni caso una clip di 6 s prima e 6 s dopo (regola di Daniele 27/11) con la CATENA DI BORDO disegnata (segmentazione c1 del rigioco,
corridoio arancione +-0,65 m, oggetti tenuti rossi/bianchi con distanza, in alto cosa fa Asmile v1.2 e cosa faceva la v1.1, riquadro
rosso quando frena Daniele), risposte pronte da toccare + nota.

Pagina: la stessa di sempre (training/set_manovre/pagina_risposte.py, http://localhost:8765): la clip e la pagina vanno in
asmile-loggers/_clip_casi_001/<sessione>/ (v12_casi.html; index.html solo se la cartella e' nuova), le risposte in
training/set_manovre/risposte_daniele_<sessione>.jsonl/.csv (casi numerati da 101 per non toccare quelli vecchi). Ogni caso va anche
nella coda casi_dubbi/queue (casi.scrivi, contesto.frenata = n) cosi' registra_decisioni.py chiude il caso e scrive domanda e id.
Dopo le risposte:  python3 training/perception_pipeline/casi_dubbi/registra_decisioni.py \
                     training/set_manovre/risposte_daniele_<sessione>.csv asmile-001 <sessione> v1_2_decisione

Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/clip_casi_v1_2.py [--tag v1_2] [--solo 101,102]
"""
import argparse, html, json, math, os, subprocess, sys
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rigioca_corridoio_v5 as V5          # noqa: E402
import video_confronto_v5_regole as VC     # noqa: E402
import maestro_video as M                  # noqa: E402
from montaggio import montaggio            # noqa: E402
sys.path.insert(0, os.path.join(V5.ASM, "training", "set_manovre"))
from casi import scrivi                    # noqa: E402

PRIMA, DOPO, FPS = 6.0, 6.0, 15
OUTD = os.path.join(V5.ASM, "asmile-loggers", "_clip_casi_001")
CASI = [
    dict(n=101, sess="session_20261203_171330", mm="07:57.9",
         q="Freni per lo STOP (linea a terra). La v1.1 frenava qui ma per una persona a 13,4 m FUORI dal corridoio (per la tua regola "
           "oltre 10 m conta solo il corridoio); la v1.2 non frena perche' la visione di oggi (c1) la linea non la vede. Tenerla come "
           "frenata che Asmile deve fare?",
         r=["si': e' uno stop, Asmile deve fermarsi (va insegnata la linea alla visione)", "si', ma va bene cosi' finche' la visione non "
            "vede la linea", "no: non serviva frenare", "non so"]),
    dict(n=102, sess="session_20261203_171330", mm="09:20.6",
         q="Freni per il pedone che viene contro sul marciapiede a 0,3-0,5 m dal corridoio. La v1.1 rallentava (ma stimava il pedone a "
           "4 m/s, troppo); la v1.2 rallenta una volta 2,02 s prima (18 ms fuori dalla finestra) e poi lo tiene d'occhio: con la tua "
           "soglia di 0,30 m dal corridoio e' fuori. Cosa deve fare Asmile?",
         r=["rallentare finche' passa: a meno di 0,5 m dal corridoio si rallenta (alzare la soglia 0,30)",
            "va bene la v1.2: rallenta una volta e poi lo tiene d'occhio", "niente: era fuori dal corridoio", "non so"]),
    dict(n=103, sess="session_20261201_151327", mm="08:42.1",
         q="Freni per un veicolo. La v1.1 frenava qui per uno STOP FALSO (un cartello letto come STOP); la v1.2 non frena. Asmile doveva "
           "frenare per il veicolo?",
         r=["si': il veicolo chiedeva di frenare, Asmile deve vederlo", "no: giusto non frenare (cartello falso, il veicolo non chiedeva "
            "freno)", "non so"]),
    dict(n=104, sess="session_20261203_173452", mm="01:23.4",
         q="Freni per un adulto e un bambino in mezzo alla strada a 13-15 m, OLTRE le strisce. Asmile v1.2 frena, ma per il motivo "
           "sbagliato: un pezzo dell'auto parcheggiata a sinistra letto come 'persona 8,4 m'. Le persone vere le tiene d'occhio e a 13 m "
           "non frena (la tua regola: si frena quando servirebbe 1,6 m/s2, cioe' piu' vicino). Come deve fare?",
         r=["frenare gia' a 13 m per persone in mezzo alla strada, come ho fatto io", "va bene tenerle d'occhio e frenare piu' vicino",
            "non so"]),
    dict(n=105, sess="session_20261203_171330", mm="07:21.4",
         q="Qui la v1.1 sterzava un poco (margine dal muro); la v1.2 frena (regola X1 'persone sulle strisce') perche' di notte prende i "
           "riflessi a terra per strisce, con persone che camminano. Tu non freni. C'e' una linea di STOP o delle strisce? Asmile doveva "
           "frenare?",
         r=["c'e' una linea di STOP: doveva fermarsi", "strisce vere con persone che attraversano: doveva frenare",
            "niente stop ne' strisce: giusto non frenare", "non so"]),
    dict(n=106, sess="session_20261203_171330", mm="09:00.4",
         q="La v1.2 frena (X1) per una persona nel corridoio a 12 m che sta andando verso sinistra; le 'strisce' viste sono deboli. Tu non "
           "freni (11 km/h). Doveva frenare?",
         r=["si': persona nel corridoio, doveva frenare", "bastava rallentare un po'", "no: stava uscendo, giusto non frenare", "non so"]),
]


def mmss(s):
    m, x = s.split(":"); return int(m) * 60 + float(x)


def lut_classi():
    lut = np.zeros((256, 3), np.uint8); has = np.zeros(256, bool); cl = {}
    for c in json.load(open(os.path.join(V5.ASM, "training", "segmentation", "modello_pi", "classi_pi.json")))["classi"]:
        cl.setdefault(c["it"], []).append(c["id"])
    for _, col, nomi in VC.GRUPPI:
        for nm in nomi:
            if nm in cl:
                lut[cl[nm]] = col; has[cl[nm]] = True
    return lut, has


def clip_sessione(sess, casi, tag, out):
    testa, fot, ev, *_ = V5.leggi(sess)
    t0v = testa["t0_ms"] / 1000.0
    nv = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_{tag}.json")))
    n11 = json.load(open(os.path.join(V5.RUN, f"nuovo_{sess}_v1_1.json")))
    ser, viste, XC = nv["serie"], nv["viste"], np.array(nv["XC"]); ts = np.array([x[0] for x in ser])
    s11 = n11["serie"]; ts11 = np.array([x[0] for x in s11])
    rc = np.load(os.path.join(V5.RUN, f"ricca_{sess}.npz")); cls = rc["classi"]; tr = rc["t_ms"] / 1000.0
    cal = VC.Calib.load(os.path.join(V5.ASM, testa["calib"])); R = cal.rectify()
    f, cx, cy = R["focal_px"], R["P1"][0, 2], R["P1"][1, 2]
    h_cam, pitch, _ = montaggio("asmile-001", os.path.join(V5.ASM, testa["montaggio"]))
    cw, ch, y0 = VC.CROP; x0 = (1280 - cw) // 2; sc = 512 / cw
    OW, OH = 960, 540; k2 = OW / 512; ZG = np.array(VC.PC.ZG); MUSO = VC.PC.MUSO
    lut, has = lut_classi()

    def proj(X, Z):
        ang = math.atan2(h_cam, Z) - math.radians(pitch)
        return int((cx + f * X / Z - x0) * sc * k2), int((cy + f * math.tan(ang) - y0) * sc * k2)

    sd = os.path.join(V5.ASM, "asmile-loggers", "asmile-001", sess)
    tR = np.array(M.leggi_tms(os.path.join(sd, "frames_right.csv"))) / 1000.0
    fin = {c["n"]: (t0v + mmss(c["mm"]) - PRIMA, t0v + mmss(c["mm"]) + DOPO) for c in casi}
    scrittori = {}
    for i, g in enumerate(M.gray_frames(sd + "_right.h264")):
        if i >= len(tR):
            break
        ti = tR[i]
        if ti > max(b for _, b in fin.values()):
            break
        attivi = [n for n, (a, b) in fin.items() if a <= ti <= b]
        if not attivi:
            continue
        rect = cv2.remap(g, R["m1x"], R["m1y"], cv2.INTER_LINEAR)
        base = cv2.cvtColor(cv2.resize(rect[y0:y0 + ch, x0:x0 + cw], (OW, OH), interpolation=cv2.INTER_AREA), cv2.COLOR_GRAY2BGR)
        j = int(np.argmin(np.abs(tr - ti)))
        c_ = cv2.resize(cls[j], (OW, OH), interpolation=cv2.INTER_NEAREST); m_ = has[c_]
        base[m_] = (0.6 * base[m_] + 0.4 * lut[c_][m_]).astype(np.uint8)
        k = int(np.searchsorted(ts, ti + 1e-3)) - 1; k = max(k, 0)
        x = XC[k]
        for sg in (-0.65, 0.65):
            pts = [proj(float(np.interp(z, ZG, x)) + sg, z) for z in np.arange(1.5, 15, 0.5)]
            cv2.polylines(base, [np.array(pts, np.int32)], False, (0, 140, 255), 2)
        for o in viste[k]:
            if o.get("varco") or o.get("stop") or "fondo" in o or o.get("lontano") or not o.get("tenuto"):
                continue
            col = (0, 0, 255) if o["zona"] == "dentro" else (255, 255, 255)
            p = proj(o["x"], max(o["d"] + MUSO, 1.0))
            cv2.circle(base, p, 4, col, -1)
            cv2.putText(base, f"{o['classe'][:12]} {o['d']:.1f} m", (p[0] + 5, p[1] - 4), 0, 0.45, col, 1, cv2.LINE_AA)
        k1 = max(int(np.searchsorted(ts11, ti + 1e-3)) - 1, 0)
        for n in attivi:
            img = base.copy(); c = next(q for q in casi if q["n"] == n)
            rel = ti - (t0v + mmss(c["mm"]))
            fr = any(e["t_ms"] / 1000 <= ti <= e["t_ms"] / 1000 + e["durata_s"] for e in ev)
            cv2.rectangle(img, (0, 0), (OW, 50), (0, 0, 0), -1)
            cv2.putText(img, f"caso {n}  {c['mm']} {rel:+.1f} s  {ser[k][1] * 3.6:4.1f} km/h  v1.2: {ser[k][2]} [{ser[k][3]}] {ser[k][4][:58]}",
                        (6, 19), 0, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(img, f"v1.1: {s11[k1][2]} [{s11[k1][3]}] {s11[k1][4][:80]}", (6, 41), 0, 0.5, (180, 180, 180), 1, cv2.LINE_AA)
            if fr:
                cv2.rectangle(img, (2, 2), (OW - 3, OH - 3), (0, 0, 255), 4)
                cv2.putText(img, "DANIELE FRENA", (OW - 175, OH - 14), 0, 0.65, (0, 0, 255), 2, cv2.LINE_AA)
            if n not in scrittori:
                scrittori[n] = subprocess.Popen(["nice", "-n", "10", "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                                                 "-s", f"{OW}x{OH}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "24", "-preset",
                                                 "medium", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                                                 os.path.join(out, f"caso_{n}.mp4")], stdin=subprocess.PIPE)
            scrittori[n].stdin.write(img.tobytes())
            if n not in [q.get("_img_n") for q in casi] and abs(rel) < 0.04:
                c["_img"] = img.copy(); c["_img_n"] = n
    for p in scrittori.values():
        p.stdin.close(); p.wait()


def pagina(sess, casi):
    blocchi = []
    for c in casi:
        bott = "".join(f'<button data-m="{html.escape(r)}">{html.escape(r)}</button>' for r in c["r"])
        blocchi.append(f'''<section id="c{c["n"]}"><h2>Caso {c["n"]} &middot; minuto {c["mm"]}</h2>
<video src="caso_{c["n"]}.mp4" controls preload="metadata" playsinline></video>
<p>{html.escape(c["q"])}</p>
<div class="b" data-n="{c["n"]}">{bott}</div><textarea data-n="{c["n"]}" placeholder="nota (facoltativa)"></textarea>
<p class="ok" id="ok{c["n"]}"></p></section>''')
    giorno = f"{sess[14:16]}/{sess[12:14]} {sess[17:19]}:{sess[19:21]}"
    return f'''<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Asmile v1.2 da decidere</title><style>
:root{{--bg:#fafaf7;--fg:#1d1d1b;--mut:#6b6b66;--acc:#2f6fdb;--card:#fff;--bd:#e3e3dd}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151514;--fg:#ecece8;--mut:#9a9a94;--acc:#7aa7ff;--card:#1f1f1d;--bd:#33332f}}}}
body{{background:var(--bg);color:var(--fg);font:16px/1.45 system-ui,sans-serif;margin:0 auto;max-width:760px;padding:16px}}
section{{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:14px;margin:14px 0}}
video{{width:100%;border-radius:6px;background:#000}} .info{{color:var(--mut);font-size:14px}}
button{{margin:3px;padding:7px 10px;border:1px solid var(--bd);border-radius:16px;background:transparent;color:var(--fg);cursor:pointer;text-align:left}}
button.sel{{background:var(--acc);color:#fff;border-color:var(--acc)}} textarea{{width:100%;box-sizing:border-box;margin-top:6px;min-height:46px;
background:transparent;color:var(--fg);border:1px solid var(--bd);border-radius:6px;padding:6px}} .ok{{color:var(--acc);font-size:14px}}
</style></head><body><h1>Asmile v1.2 &middot; da decidere &middot; giro del {giorno}</h1>
<p class="info">Video da 6 s prima a 6 s dopo. In alto: cosa fa Asmile v1.2 (bianco) e cosa faceva la v1.1 (grigio). Arancione = corridoio,
rosso = oggetto tenuto nel corridoio, bianco = a lato, riquadro rosso = tu freni. Tocca la risposta, aggiungi una nota se serve.</p>
<p class="ok" id="conta">risposte salvate: ...</p>
{"".join(blocchi)}
<script>
const base=location.pathname.replace(/[^/]*$/,""); const miei={json.dumps([c["n"] for c in casi])};
async function manda(n,m){{const t=document.querySelector('textarea[data-n="'+n+'"]').value;
 const r=await fetch(base+"risposta",{{method:"POST",headers:{{"Content-Type":"application/json"}},body:JSON.stringify({{frenata:n,motivo:m,nota:t}})}});
 document.getElementById("ok"+n).textContent=r.ok?("salvato"+(m?": "+m:" (nota)")):"errore nel salvataggio";conta();}}
document.querySelectorAll(".b").forEach(d=>d.addEventListener("click",e=>{{const b=e.target.closest("button");if(!b)return;
 d.querySelectorAll("button").forEach(x=>x.classList.remove("sel"));b.classList.add("sel");manda(+d.dataset.n,b.dataset.m);}}));
const notaT={{}};
function mandaNota(t){{const s=document.querySelector('.b[data-n="'+t.dataset.n+'"] .sel');manda(+t.dataset.n,s?s.dataset.m:null);}}
document.querySelectorAll("textarea").forEach(t=>{{t.addEventListener("input",()=>{{clearTimeout(notaT[t.dataset.n]);notaT[t.dataset.n]=setTimeout(()=>mandaNota(t),1000);}});
 t.addEventListener("change",()=>{{clearTimeout(notaT[t.dataset.n]);mandaNota(t);}});}});
function conta(){{fetch(base+"risposte").then(r=>r.json()).then(R=>{{document.getElementById("conta").textContent=
 "risposte salvate: "+miei.filter(n=>R[n]).length+" su "+miei.length;}}).catch(()=>{{document.getElementById("conta").textContent="il Mac non risponde: le risposte NON si salvano";}});}}
conta();
fetch(base+"risposte").then(r=>r.json()).then(R=>{{for(const n in R){{const d=document.querySelector('.b[data-n="'+n+'"]');if(!d)continue;
 const b=[...d.querySelectorAll('button')].find(x=>x.dataset.m===R[n].motivo);if(b)b.classList.add("sel");
 const t=document.querySelector('textarea[data-n="'+n+'"]');if(t&&R[n].nota)t.value=R[n].nota;}}}}).catch(()=>{{}});
</script></body></html>'''


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="v1_2"); ap.add_argument("--solo", default=""); a = ap.parse_args()
    casi = [c for c in CASI if not a.solo or str(c["n"]) in a.solo.split(",")]
    for sess in sorted({c["sess"] for c in casi}):
        cs = [c for c in casi if c["sess"] == sess]
        out = os.path.join(OUTD, sess); nuova = not os.path.isdir(out); os.makedirs(out, exist_ok=True)
        clip_sessione(sess, cs, a.tag, out)
        open(os.path.join(out, "v12_casi.html"), "w").write(pagina(sess, cs))
        if nuova or not os.path.exists(os.path.join(out, "index.html")):
            open(os.path.join(out, "index.html"), "w").write(pagina(sess, cs))
            json.dump([dict(n=c["n"], video=f"caso_{c['n']}.mp4", mm=c["mm"]) for c in cs], open(os.path.join(out, "casi.json"), "w"), indent=1)
        for c in cs:
            cid, st = scrivi(sess, (c["mm"], c["mm"]), "v1_2_decisione", c["q"], c["r"], dict(v1_2=a.tag), [], img=c.get("_img"),
                             tag=str(c["n"]), created="2026-12-10",
                             extra=dict(unita="asmile-001", frenata=c["n"], minuto=c["mm"], clip=os.path.relpath(os.path.join(out, f"caso_{c['n']}.mp4"), V5.ASM)))
            print(sess, c["n"], c["mm"], cid, st, os.path.join(out, f"caso_{c['n']}.mp4"))
        print(f"  pagina: http://localhost:8765/casi/{sess}/v12_casi.html")


if __name__ == "__main__":
    main()
