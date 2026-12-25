#!/usr/bin/env python3
"""pagina_frenate_v1221.py — (24/12 sera, solo Mac) le 10 frenate NUOVE della v1.2.21 dove Daniele PASSAVA (skill capo §7.3: una regola
che aggiunge frenate dove Daniele non frenava si mostra prima della firma). Elenco: agents/rapporti/regole_d082_v1221_20261224.md.
Per ogni frenata: video della camera di Asmile (destra) da -4 s a +2,5 s, rallentato 2 volte, con sopra la decisione della v1.2.20b e
della v1.2.21 a quel fotogramma e la velocita' della ruota; tre colonne (v1.2.20b faceva / v1.2.21 farebbe / Daniele ha fatto) e la
risposta di Daniele che si salva da sola (POST /casi/v1221_frenate/risposta -> training/set_manovre/risposte_daniele_v1221_frenate.jsonl).
Uscita locale (mai su git): asmile-loggers/_clip_casi_001/v1221_frenate/ (servita da pagina_risposte.py su :8765).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/v1_2_21_regole/pagina_frenate_v1221.py < /dev/null
"""
import html, json, os, shutil, subprocess, tempfile
import numpy as np
import cv2

LO = os.path.expanduser("~/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers/asmile-001/")
RIG = LO + "_maestro_v1_2_21/rigiochi_regole/"
OUT = os.path.expanduser("~/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers/_clip_casi_001/v1221_frenate/")
SES = dict(g1637="session_20261216_163753", g1134="session_20261221_113424", g1726="session_20261224_172619")
NOME = dict(g1637="16/12 16:37 (giorno)", g1134="21/12 11:34 (giorno)", g1726="24/12 17:26 (notte)")
# (giro, secondo come nell'elenco del rapporto, regola nuova, nota del capo)
EPISODI = [
    ("g1637", 137.9, "MR", "muro nel corridoio curvo: spazio di frenata (D082.1/.6)"),
    ("g1134", 33.3, "MR", "muro nel corridoio curvo: spazio di frenata (D082.1/.6)"),
    ("g1134", 310.3, "O1", "veicolo fermo al centro: prima passava di lato, ora frena dritto (D082.9)"),
    ("g1134", 425.5, "O1", "muro al centro: prima passava di lato, ora frena"),
    ("g1134", 542.3, "O1", "veicolo fermo al centro: prima passava di lato, ora frena dritto (D082.9)"),
    ("g1726", 347.2, "V1", "varco stretto (sotto 1,10 m): la v1.2.20b solo allerta, la v1.2.21 frena dolce"),
    ("g1726", 369.5, "MR", "muro nel corridoio curvo: spazio di frenata (D082.1/.6)"),
    ("g1726", 533.5, "V1", "varco stretto (sotto 1,10 m): la v1.2.20b solo allerta, la v1.2.21 frena dolce"),
    ("g1726", 566.9, "B3", "portone ora tenuto come muro (D082.2)"),
    ("g1726", 616.3, "MR", "muro nel corridoio curvo: spazio di frenata (D082.1/.6)"),
]
FR = ("frena_dolce", "stop_linea", "emergenza")
PRIMA, DOPO, LENTO = 4.0, 2.5, 2
W = 960


def serie(g, tag):
    return json.load(open(RIG + f"rigioco_{g}_{tag}.json"))["serie"]


def frames(g):
    rows = [l.split(",") for l in open(LO + SES[g] + "/frames_right.csv").read().split("\n")[1:] if l.strip()]
    return np.array([int(r[1]) for r in rows], np.int64)


def vicino(S, t):
    i = min(range(len(S)), key=lambda k: abs(S[k]["t"] - t))
    return S[i]


def testo(s):
    if s is None:
        return "–"
    az = s["az"].replace("_", " ")
    return f"{az} · {s['reg']}" + (f" · decel {s['dc']:.1f}" if s.get("dc") else "") + (f" · sterzo {s['sl']} {s.get('sg') or ''}°" if s.get("sl") else "")


def trova(g, tv, reg):
    A, B = serie(g, "base"), serie(g, "v1221")
    t0 = A[0]["t"] if g == "g1637" else frames(g)[0] / 1000.0
    cand = [(a, b) for a, b in zip(A, B) if abs(b["t"] - t0 - tv) < 0.08 and b["az"] in FR and a["az"] not in FR]
    if not cand:
        cand = sorted(((a, b) for a, b in zip(A, B) if b["az"] in FR and abs(b["t"] - t0 - tv) < 0.5), key=lambda x: abs(x[1]["t"] - t0 - tv))[:1]
    a, b = cand[0]
    return A, B, t0, a, b


def clip(g, t_ev, A, B, dest):
    ft = frames(g)
    n0 = int(np.searchsorted(ft, int((t_ev - PRIMA) * 1000))); n1 = int(np.searchsorted(ft, int((t_ev + DOPO) * 1000)))
    v = LO + SES[g] + "_right.h264"
    w, h = 1280, 800
    p = subprocess.Popen(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "h264", "-i", v, "-fps_mode", "passthrough", "-pix_fmt", "gray",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    tmp = tempfile.mkdtemp(prefix="v1221_"); k = 0; n = -1; anteprima = None
    while n < n1:
        buf = p.stdout.read(w * h)
        if len(buf) < w * h:
            break
        n += 1
        if n < n0:
            continue
        img = cv2.cvtColor(np.frombuffer(buf, np.uint8).reshape(h, w), cv2.COLOR_GRAY2BGR)
        img = cv2.resize(img, (W, int(h * W / w)))
        t = ft[n] / 1000.0; dt = t - t_ev
        a, b = vicino(A, t), vicino(B, t)
        pann = np.zeros((150, W, 3), np.uint8)
        evento = 0 <= dt <= 1.0
        if evento:
            cv2.rectangle(img, (0, 0), (W - 1, img.shape[0] - 1), (0, 0, 255), 8)
        cv2.putText(img, f"{dt:+.1f} s", (16, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 255) if evento else (255, 255, 255), 3)
        cv2.putText(img, f"ruota {a['v'] * 3.6:.1f} km/h", (W - 300, 44), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        cv2.putText(pann, "v1.2.20b: " + testo(a), (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (180, 180, 180), 2)
        cv2.putText(pann, "  " + a["mot"][:78], (12, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (150, 150, 150), 1)
        col = (0, 140, 255) if b["az"] in FR else (120, 220, 120)
        cv2.putText(pann, "v1.2.21:  " + testo(b), (12, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.75, col, 2)
        cv2.putText(pann, "  " + b["mot"][:78], (12, 128), cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 1)
        fr = np.vstack([img, pann])
        if evento and anteprima is None:
            anteprima = fr
        for _ in range(LENTO):
            cv2.imwrite(os.path.join(tmp, f"{k:05d}.jpg"), fr, [cv2.IMWRITE_JPEG_QUALITY, 85]); k += 1
    p.kill()
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-framerate", "15", "-i", os.path.join(tmp, "%05d.jpg"), "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-crf", "26", dest + ".mp4"], check=True)
    if anteprima is not None:
        cv2.imwrite(dest + ".jpg", anteprima)
    shutil.rmtree(tmp)
    return k, n0, n1


def daniele(A, t_ev):
    v0 = vicino(A, t_ev)["v"]
    dopo = [s["v"] for s in A if t_ev <= s["t"] <= t_ev + 3]
    v3 = vicino(A, t_ev + 3)["v"]
    return v0 * 3.6, min(dopo) * 3.6 if dopo else None, v3 * 3.6


def main():
    os.makedirs(OUT, exist_ok=True)
    casi = []
    for i, (g, tv, reg, nota) in enumerate(EPISODI, 1):
        A, B, t0, a, b = trova(g, tv, reg)
        t_ev = b["t"]
        nfr, n0, n1 = clip(g, t_ev, A, B, os.path.join(OUT, f"frenata_{i:02d}"))
        v0, vmin, v3 = daniele(A, t_ev)
        casi.append(dict(n=i, giro=g, quando=NOME[g], sessione=SES[g], t=round(t_ev - t0, 1), regola=b["reg"], nota=nota,
                         base=dict(az=a["az"], reg=a["reg"], mot=a["mot"], dc=a.get("dc"), sl=a.get("sl"), sg=a.get("sg")),
                         nuova=dict(az=b["az"], reg=b["reg"], mot=b["mot"], dc=b.get("dc"), sl=b.get("sl"), sg=b.get("sg")),
                         daniele=dict(v0=round(v0, 1), vmin3=round(vmin, 1) if vmin is not None else None, v3=round(v3, 1)),
                         fotogrammi=[n0, n1], scritti=nfr))
        print(f"{i:2d} {g} {tv:6.1f} -> trovato {t_ev - t0:6.1f} {b['reg']} fotogrammi {n0}-{n1} ({nfr} scritti)", flush=True)
    json.dump(casi, open(os.path.join(OUT, "casi.json"), "w"), indent=1, ensure_ascii=False)
    open(os.path.join(OUT, "index.html"), "w").write(pagina(casi))


def pagina(casi):
    def col(titolo, d, cl):
        dc = f"<br>decelerazione chiesta {d['dc']:.1f} m/s²" if d.get("dc") else ""
        st = f"<br>sterzo {d['sl']} {d.get('sg') or ''}°" if d.get("sl") else ""
        return (f"<div class='c {cl}'><h4>{titolo}</h4><b>{html.escape(d['az'].replace('_', ' '))}</b> · regola {html.escape(d['reg'])}"
                f"{dc}{st}<div class='m'>{html.escape(d['mot'])}</div></div>")
    righe = []
    for c in casi:
        dn = c["daniele"]
        righe.append(f"""
<section id="f{c['n']}"><h3>{c['n']}. {html.escape(c['quando'])} · {c['t']} s · nuova regola {html.escape(c['regola'])}</h3>
<p class="nota">{html.escape(c['nota'])}</p>
<video controls preload="metadata" playsinline poster="frenata_{c['n']:02d}.jpg" src="frenata_{c['n']:02d}.mp4"></video>
<div class="cols">{col('v1.2.20b faceva', c['base'], 'b')}{col('v1.2.21 farebbe', c['nuova'], 'n')}
<div class="c d"><h4>Daniele ha fatto</h4>ruota {dn['v0']} km/h<br>minimo nei 3 s dopo {dn['vmin3']} km/h<br>dopo 3 s {dn['v3']} km/h
<div class="m">passa: non hai rallentato</div></div></div>
<div class="r" data-n="{c['n']}">
<button data-m="giusto frenare">giusto frenare</button><button data-m="non frenare qui">non frenare qui</button>
<button data-m="frenare meno">frenare meno</button>
<input placeholder="nota (si salva da sola)"><span class="ok"></span></div></section>""")
    return f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>v1.2.21 frenate nuove</title><style>
body{{background:#111;color:#ddd;font:15px -apple-system,Helvetica,sans-serif;margin:0;padding:12px;max-width:1000px;margin:auto}}
h1{{font-size:20px}} h3{{margin:22px 0 4px}} .nota{{color:#aaa;margin:0 0 8px}} video{{width:100%;background:#000;border-radius:6px}}
.cols{{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0}} .c{{flex:1;min-width:220px;background:#1c1c1c;border-radius:6px;padding:8px}}
.c h4{{margin:0 0 6px;font-size:13px;color:#999}} .b{{border-left:4px solid #888}} .n{{border-left:4px solid #ff8c00}} .d{{border-left:4px solid #4caf50}}
.m{{color:#999;font-size:13px;margin-top:6px}} .r{{display:flex;gap:6px;flex-wrap:wrap;align-items:center}}
button{{background:#2a2a2a;color:#eee;border:1px solid #444;border-radius:6px;padding:8px 12px;font-size:15px}} button.s{{background:#ff8c00;color:#000}}
input{{flex:1;min-width:200px;background:#1c1c1c;color:#eee;border:1px solid #444;border-radius:6px;padding:8px}} .ok{{color:#4caf50;font-size:13px}}
</style></head><body>
<h1>v1.2.21: le 10 frenate nuove dove tu passavi</h1>
<p>Rigioco delle regole nuove (D082) sui giri 16/12, 21/12 e 24/12. In questi 10 punti la v1.2.21 frena e tu invece non hai rallentato.
Guarda il video (rallentato 2 volte, riquadro rosso = il momento della frenata nuova) e scegli. Le risposte si salvano da sole.</p>
{''.join(righe)}
<script>
async function salva(r, motivo) {{
  const nota = r.querySelector('input').value;
  const x = await fetch('risposta', {{method: 'POST', headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify({{frenata: +r.dataset.n, motivo: motivo, nota: nota}})}});
  r.querySelector('.ok').textContent = x.ok ? 'salvato' : 'NON salvato';
}}
document.querySelectorAll('.r').forEach(r => {{
  r.querySelectorAll('button').forEach(b => b.onclick = () => {{
    r.querySelectorAll('button').forEach(x => x.classList.remove('s')); b.classList.add('s'); r.dataset.m = b.dataset.m; salva(r, b.dataset.m);
  }});
  let tm; r.querySelector('input').oninput = () => {{ clearTimeout(tm); tm = setTimeout(() => salva(r, r.dataset.m || null), 800); }};
}});
fetch('risposte').then(x => x.ok ? x.json() : {{}}).then(d => {{
  for (const [n, v] of Object.entries(d || {{}})) {{
    const r = document.querySelector(`.r[data-n="${{n}}"]`); if (!r) continue;
    if (v.motivo) {{ r.dataset.m = v.motivo; r.querySelector(`button[data-m="${{v.motivo}}"]`)?.classList.add('s'); }}
    if (v.nota) r.querySelector('input').value = v.nota;
  }}
}});
</script></body></html>"""


if __name__ == "__main__":
    main()
