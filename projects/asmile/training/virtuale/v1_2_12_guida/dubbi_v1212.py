#!/usr/bin/env python3
"""dubbi_v1212.py — i 6 dubbi della guida v1.2.12 (rigioco dei giri del 21/12) nel solito formato: video del momento (camera di
Asmile), risposte pronte + nota, salvate da sole (pagina_risposte.py: POST /casi/session_20261221_100308/risposta, id 3000001-3000006).
Daniele 21/12 sera: «aprimi i dubbi nel solito formato». Dubbi da training/virtuale/v1_2_12_guida/RAPPORTO.md.
Uso: python3 training/virtuale/v1_2_12_guida/dubbi_v1212.py  ->  http://localhost:8765/casi/session_20261221_100308/
"""
import csv, html, json, os, statistics, subprocess, sys
from datetime import datetime

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline"))
import tempi_video  # noqa: E402

LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261221_100308")
S1, S2 = "session_20261221_100308", "session_20261221_165542"
SENS2 = os.path.join(LOGS, "_sensors", "sensors", "sensors_20261030_180026_62c331eb.csv")


def t_da_ora(hms):
    """ora del giorno (16:57:27) -> secondi di video della sessione delle 16:55 (scarto wall - t_ms dalle righe sincronizzate)."""
    v = []
    for r in csv.DictReader(open(SENS2, errors="ignore")):
        try:
            w = datetime.fromisoformat(r["wall"]).timestamp(); t = int(float(r["t_ms"]))
        except (KeyError, ValueError, TypeError):
            continue
        if w > datetime(2026, 12, 1).timestamp():
            v.append(w - t / 1000.0)
            if len(v) > 300:
                break
    off = statistics.median(v)
    w = datetime.fromisoformat(f"2026-12-21T{hms}").timestamp()
    t0 = tempi_video.tempi(os.path.join(LOGS, S2, "frames_right.csv"))[0]
    return ((w - off) * 1000.0 - t0) / 1000.0


DUBBI = [
    dict(id=3000001, sess=S1, da=376, a=392, titolo="Albero dritto davanti (10:09:30)",
         asmile="Asmile v1.2.11 non ha frenato: palo e albero erano scartati dai filtri della percezione quando ti avvicinavi (384,6-385,6 s). "
                "La guida v1.2.12 frena a 388,4 s, quando la bici sta già andando indietro (386,5 s).",
         domanda="Volevi la frenata prima, verso 385 s (serve correggere i filtri della percezione), o va bene a 388 s?",
         opzioni=["prima, a ~385 s: correggere i filtri", "va bene a 388 s", "non serviva frenare", "non so"]),
    dict(id=3000002, sess=S1, da=952, a=964, titolo="Frenata nuova: veicolo a 1,8 m (10:19:05)",
         asmile="La guida v1.2.12 frena qui (veicolo a 1,8 m, bici a 2 km/h); la v1.2.11 no.",
         domanda="Questa frenata nuova è giusta?", opzioni=["giusta", "inutile", "andava solo rallentato", "non so"]),
    dict(id=3000003, sess=S1, da=1005, a=1017, titolo="Frenata nuova: ostacolo a 1,4 m (10:20:00)",
         asmile="La guida v1.2.12 frena qui (ostacolo a 1,4 m, bici a 3,6 km/h); la v1.2.11 no.",
         domanda="Questa frenata nuova è giusta?", opzioni=["giusta", "inutile", "andava solo rallentato", "non so"]),
    dict(id=3000004, sess=S1, da=160, a=192, titolo="Persona che cammina davanti (10:05:54)",
         asmile="v1.2.11: si ferma dietro la persona, freno a 48 gradi per 21 s. v1.2.12: la segue alla sua velocità meno 1 km/h. "
                "Stesso caso alle 16:57:27 (secondo video).",
         domanda="Seguire chi cammina davanti invece di fermarsi dietro: va bene?",
         opzioni=["sì, seguirla", "no, fermarsi dietro", "sì, ma più distante", "non so"], extra=(S2, "16:57:20", "16:57:40")),
    dict(id=3000005, sess=S1, da=735, a=760, titolo="Due linee di stop una dopo l'altra (10:15:32 → 10:15:40)",
         asmile="Dopo la prima linea ce n'è una seconda 11,5 m più avanti; la bici si ferma 5,4 m prima della seconda.",
         domanda="La seconda linea è un secondo stop vero?", opzioni=["sì, secondo stop", "no, è un'altra segnaletica", "una sola: la prima", "non so"]),
    dict(id=3000006, sess=S2, da=35, a=52, titolo="Correzioni dai muri sotto 8 km/h (discesa delle 16:55)",
         asmile="La guida v1.2.12 a bassa velocità corregge dai muri fino a 30 gradi (default del maestro); i 45 gradi restano per le curve strette. "
                "Qui la discesa del ping-pong, che con la v1.2.12 sparisce.",
         domanda="Per le correzioni dai muri sotto 8 km/h: 30 gradi bastano o vuoi 45 anche lì?",
         opzioni=["30 gradi vanno bene", "45 gradi anche dai muri", "di meno", "non so"]),
]


# 21/12 Daniele: «perché mi hai fatto rivedere video vecchi?» — le pagine di dubbi mostrano solo giri della versione in prova
# (da GIRI_DAL in poi); un giro più vecchio solo se chiesto apposta (vecchi=True). Il controllo sta qui perché tutte le pagine passano da clip().
GIRI_DAL = os.environ.get("ASMILE_DUBBI_GIRI_DAL", "20261221")


def clip(sess, da, a, nome, vecchi=False):
    """ritaglio [da, a] s (secondi dal primo fotogramma) dal video della camera di Asmile (right), tempi veri dei fotogrammi."""
    giorno = sess.split("_")[1] if sess.count("_") >= 2 else ""
    if not vecchi and giorno < GIRI_DAL:
        raise ValueError(f"{sess}: giro più vecchio di {GIRI_DAL} in una pagina di dubbi (Daniele 21/12: niente video vecchi se non chiesti)")
    t = tempi_video.tempi(os.path.join(LOGS, sess, "frames_right.csv"))
    k0 = next(i for i, x in enumerate(t) if (x - t[0]) / 1000.0 >= da)
    k1 = next((i for i, x in enumerate(t) if (x - t[0]) / 1000.0 > a), len(t) - 1)
    out = os.path.join(OUT, nome)
    if not os.path.exists(out):
        vf = (f"select='between(n\\,{k0}\\,{k1})',setpts=N/15/TB,scale=960:-2")
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-r", "15", "-i", os.path.join(LOGS, f"{sess}_right.h264"),
                        "-vf", vf, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", out], check=True)
    return nome


def main():
    os.makedirs(OUT, exist_ok=True)
    sez = []
    for d in DUBBI:
        v = [clip(d["sess"], d["da"], d["a"], f"dubbio_{d['id']}.mp4")]
        quando = f"video da {d['da']} a {d['a']} s del giro {'10:03' if d['sess'] == S1 else '16:55'}"
        if d.get("extra"):
            s, h0, h1 = d["extra"]
            v.append(clip(s, t_da_ora(h0), t_da_ora(h1), f"dubbio_{d['id']}_b.mp4"))
        vid = "".join(f'<video src="{x}" controls playsinline preload="metadata"></video>' for x in v)
        opz = "".join(f'<label><input type="radio" name="r{d["id"]}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in d["opzioni"])
        sez.append(f'<section data-id="{d["id"]}"><h2>{html.escape(d["titolo"])}</h2><p class="a">{html.escape(d["asmile"])}</p>{vid}'
                   f'<p class="a">{quando}{" (secondo video: stesso caso alle 16:57)" if len(v) > 1 else ""}</p><p class="q">{html.escape(d["domanda"])}</p><div class="o">{opz}</div>'
                   f'<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    pagina = f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Dubbi guida v1.2.12</title><style>
body{{font:16px system-ui;margin:16px;background:#111;color:#eee}}h1{{color:#9cf}}h2{{color:#fc6;margin-top:0}}
section{{border-top:2px solid #444;padding:14px 0 22px}}video{{width:100%;max-width:960px;display:block;margin:6px 0;background:#000}}
.a{{color:#ccc}}.q{{font-weight:600}}label{{display:block;padding:6px 0}}textarea{{width:100%;max-width:960px;height:60px;background:#222;color:#eee;border:1px solid #555}}
.s{{color:#7d7;margin-left:8px}}</style></head><body><h1>Dubbi della guida v1.2.12 — giri del 21/12</h1>
<p>Rigioco dei quattro giri di oggi. Ogni risposta e ogni nota si salvano da sole.</p>{''.join(sez)}
<script>
const BASE = location.pathname.replace(/[^/]*$/, "");
async function salva(sec) {{
  const r = sec.querySelector("input:checked"), n = sec.querySelector("textarea").value;
  const body = {{frenata: +sec.dataset.id, motivo: r ? r.value : null, nota: n}};
  const x = await fetch(BASE + "risposta", {{method: "POST", headers: {{"Content-Type": "application/json"}}, body: JSON.stringify(body)}});
  sec.querySelector(".s").textContent = x.ok ? "salvato" : "NON salvato";
}}
document.querySelectorAll("section").forEach(s => {{
  s.querySelectorAll("input").forEach(i => i.addEventListener("change", () => salva(s)));
  let t; s.querySelector("textarea").addEventListener("input", () => {{ clearTimeout(t); t = setTimeout(() => salva(s), 800); }});
}});
</script></body></html>"""
    open(os.path.join(OUT, "index.html"), "w").write(pagina)
    print("pagina:", os.path.join(OUT, "index.html"), "| video:", len(os.listdir(OUT)) - 1)


if __name__ == "__main__":
    main()
