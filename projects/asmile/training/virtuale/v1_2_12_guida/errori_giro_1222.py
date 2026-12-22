#!/usr/bin/env python3
"""errori_giro_1222.py — gli ERRORI della guida v1.2.12 nel primo giro in strada (#001, 22/12/2026 16:00, session_20261222_160043),
da rivedere INSIEME a Daniele nel solito formato: clip della camera di Asmile con la striscia dei dati (secondo, velocita' dalla RUOTA,
manubrio dall'AMT22, freno, cosa chiedeva Asmile), cosa ha fatto Asmile, cosa doveva fare, causa nel codice, risposte pronte + nota
che si salvano da sole (pagina_risposte.py: POST /casi/session_20261222_160043/risposta, id 3100001-3100008).

Daniele 22/12: «guarda bene tutto il video e trova gli errori di questa v12. ha mancato ancora la linea di stop. riguardiamolo insieme».
Analisi completa: training/virtuale/v1_2_12_guida/ERRORI_GIRO_1222.md. Solo Mac, niente SAM 3, video fuori da git.

Uso:  /opt/homebrew/bin/python3.14 training/virtuale/v1_2_12_guida/errori_giro_1222.py     (cv2 per la striscia dei dati;
      senza cv2 le clip escono senza striscia)  ->  http://localhost:8765/casi/session_20261222_160043/
"""
import bisect, csv, html, json, os, subprocess, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "perception_pipeline"))
sys.path.insert(0, os.path.join(ASM, "training", "virtuale"))
import tempi_video  # noqa: E402
from velocita_ruota import velocita_ruota  # noqa: E402  (velocita' SOLO dall'encoder ruota)

SESS = "session_20261222_160043"
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
OUT = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", SESS)
REG = os.path.join(LOGS, "_asmile_bordo", "asmile_20261222_160044.jsonl")
SENS = os.path.join(LOGS, "_sensors", "sensors", "sensors_20261222_155837.csv")
W, H = 1280, 800

M = [
    dict(id=3100001, da=29, a=50, cat="sterzo: ping-pong nello stretto", titolo="Primo vicolo: destra-sinistra di continuo",
         asmile="8 correzioni in 18 s, lato cambiato 6 volte: 31,7 s dx 18,6°; 34,6 sx; 36,2 sx; 38,0 dx 17,6°; 40,3 sx 21° (B4); "
                "41,8 sx (motore a 35 A: molla); 44,5 s dx con 45° chiesti «centro fra i muri»; 46,4 s sx 29,5°. Regola S8 «centro fra i muri (D060)».",
         doveva="Vicolo stretto e tu dritto: manubrio dritto; al massimo una correzione piccola se un muro si avvicina davvero (D074).",
         causa="guida_v1212._margine, ramo «muri da entrambi i lati»: centra appena il lato più stretto è sotto 0,36 m e la bici è fuori centro "
               "di 0,10 m; «via stretta = niente sterzo» scatta solo sotto 0,52 m liberi in tutto (2 x margine duro). Qui i liberi erano 0,7-1,1 m: "
               "centra sempre, e con la stereo dei muri che salta di 0,3-0,8 m e il lato ricordato per 2 s (MEM_S) il centro cambia lato ogni 1-2 s.",
         domanda="Qui cosa volevi?", opzioni=["manubrio dritto, nessuna correzione", "una sola correzione piccola verso il centro",
                                               "correggere solo quando un muro si avvicina davvero", "non so"]),
    dict(id=3100002, da=80, a=112, cat="sterzo: troppe nello stretto mentre vai dritto", titolo="Secondo vicolo: 13 correzioni mentre andavi dritto",
         asmile="13 correzioni in 28 s, 9 cambi di lato entro 3 s: 81,6 sx; 83,3 dx; 85,2 sx; 87,2 dx 19°; 89,7 sx (B1); 91,6 sx tenuta 2,7 s; "
                "95,9 dx 22,6° (35 A: lo tenevi tu); 98,1 sx 19,5°; 100,0 dx; 102,2 dx 19°; 105,1 dx; 107,8 sx; 109,2 dx.",
         doveva="Tenere dritto (D074): se vai dritto non interviene; se ti avvicini a un muro, poco.",
         causa="Stessa causa del primo vicolo, più la soglia: Asmile interviene sotto 0,35-0,39 m dal muro, ma dopo 188 s (sterzo spento) tu "
               "passi a 0,10-0,25 m dal muro a 10 km/h senza problemi: la soglia è più larga di come guidi tu.",
         domanda="Le correzioni in questo vicolo:", opzioni=["tutte inutili: andavo dritto", "qualcuna serviva (scrivi il secondo)",
                                                             "servivano ma più piccole", "non so"]),
    dict(id=3100003, da=166, a=178, cat="sterzo: correzioni troppo lunghe", titolo="Strada col muro a destra: correzioni tenute 3 volte il necessario",
         asmile="168,4 s S8 sx 7° tenuti 2,6 s; 172,5 s sx 7,6° tenuti 3,2 s, a 9 km/h, per spostarti di 0,14 e 0,28 m. Il margine scritto resta "
                "identico (0,24 poi 0,18 m) per 2 s: è la misura RICORDATA, non una nuova. La bici gira ~16° verso sinistra ogni volta.",
         doveva="Con 7° a 9 km/h la bici si sposta di 0,14-0,28 m in ~1 s: poi raddrizzare (D074.1, la durata). Tenuti 2,8-2,9 volte di più.",
         causa="_aggiorna_lati tiene il lato per MEM_S = 2 s e la tenuta D058 (mem['ten']) continua finché quel margine ricordato non torna "
               "sopra l'obiettivo (tetto TENUTA_MAX_S 4 s): nessun conto di quanto la bici si è già spostata. Lo sterzo molla 0,3 s dopo che "
               "Asmile smette di chiedere, quindi la durata è tutta della guida.",
         domanda="Qui serviva correggere?", opzioni=["no, ero a posto", "sì, ma breve (meno di 1 s)", "sì, così andava bene", "non so"]),
    dict(id=3100004, da=146, a=157, cat="STOP mancato", titolo="LINEA DI STOP mancata all'uscita del parcheggio",
         asmile="Niente: nessuna regola STOP (L1) fra 148 e 157 s, freno a zero mentre passavi la linea a 11 km/h (152-153,5 s). Ti sei fermato "
                "tu a 154,6 s, appena oltre la linea.",
         doveva="Fermarsi appena prima della linea (D072), dolce.",
         causa="La rete di bordo legge la linea come «segnaletica orizzontale» (vernice qualsiasi), mai «linea di stop a terra»: la strada della "
               "linea di stop non parte. La «riga trasversale» vale solo con incrocio o cartello e 3 viste ferme su 5-8 fotogrammi: uscivi in "
               "curva (raggio 5-6 m) e la linea è passata in ~1,5 s (4-5 analisi della rete a 3 Hz). Il tondo sul palo (sembra lo specchio "
               "stradale) era letto «cartello stop» già da 151 s, ma da solo non basta. Il punto di fermata D072 parte solo da una L1: mai partito. "
               "Semaforo: non c'era.",
         domanda="Questa linea è uno STOP da rispettare?", opzioni=["sì, stop: dovevi fermarti", "è una precedenza: rallentare e guardare", "non so"]),
    dict(id=3100005, da=156, a=167, cat="freno: STOP falso + sterzo 45°", titolo="Falso STOP in mezzo alla strada, poi 45° a sinistra",
         asmile="157,1 s «STOP a 7,3 m (punto di fermata, D072)»: frena e ti ferma a 161,9 s in strada, lungo il muro, dove non c'è nessuna linea. "
                "Poi 163,9 s S8 chiede 45° a sinistra a 4 km/h (margine dx -0,17 m): il motore arriva a 35 A e molla.",
         doveva="Nessuna frenata (lo stop vero era già passato); nessuna correzione da 45° in partenza.",
         causa="7,3 m è la distanza del «cartello» (il tondo sul palo, a 7,7 m) accettato perché nei 3 s prima c'era una «riga»: la linea bianca di "
               "bordo strada alla base del muro, vista di traverso mentre giravi a destra. Poi _punto_fermata fissa il punto, lo porta avanti con "
               "l'encoder ruota e frena fino a fermi anche se una linea davanti non si vede mai. I 45°: gradi_cinematica con muro vicino e bici lenta "
               "arriva al tetto 45 (D055).",
         domanda="Questa fermata:", opzioni=["sbagliata: qui non c'è stop", "giusta", "non so"]),
    dict(id=3100006, da=181, a=191, cat="sterzo verso il muro + freno mancato", titolo="Il muretto: sterzo tenuto a sinistra, niente ritorno, niente freno",
         asmile="184,3 s S8 sx 12° poi 185,3-187,2 s sx 5,5° a 11-12 km/h con «margine dx 0,21» uguale per 2 s (ricordato). In 4 s la bici gira "
                "~55-60° a sinistra e punta il muretto con l'auto. 187,7 s vede il muro di sinistra a 0,12 m ma scrive «via stretta (sx 0,12 dx 0,13): "
                "centro, niente sterzo (D060)»; 188,0-188,2 s «muri 2,3 m davanti in curva» = solo allerta, nessuna frenata. Freni tu a 188 s: la bici "
                "gira di colpo (fino a 100 gradi/s) e si ferma davanti al paracarro.",
         doveva="Correggere 0,2-0,3 m in meno di 1 s e raddrizzare; col muretto di sinistra che arriva, togliere la correzione e tornare; col muro a "
                "2,3 m a 11 km/h frenare.",
         causa="(1) lato ricordato 2 s + tenuta D058; (2) in _margine il muro di ogni lato è il più stretto visto nell'ultimo 1,5 s fino a 8 m avanti "
               "(MURO_S, D_MURO): la strada larga diventa «via stretta» e la regola D060/D074 toglie lo sterzo di ritorno (e «lato appena protetto», "
               "OPPOSTO_S 3 s, blocca il lato opposto); (3) B3 crede che il muro esca dal corridoio perché la bici sta curvando, ma curva per lo sterzo "
               "di Asmile.",
         domanda="Qui:", opzioni=["mi ha portato Asmile contro il muretto", "ci stavo andando io", "dovevi anche frenare prima", "non so"]),
    dict(id=3100007, da=186, a=206, cat="sterzo spento fino alla fine", titolo="Dopo il muretto lo sterzo non è più andato",
         asmile="188,5 s il controllo manubrio-giroscopio scrive «l'encoder non segue»: nella sbandata la bici girava a sinistra fino a 100 gradi/s "
                "mentre il manubrio andava a destra; il giroscopio misurava la sbandata, non lo sterzo. Da lì lo sterzo di Asmile resta in ombra fino al "
                "riavvio. A 203,5 s lo stesso controllo vede di nuovo manubrio e giroscopio d'accordo, ma non riattiva. Dopo: 2 episodi con 0 corse "
                "(216,8 e 261,4 s) e ~90 richieste «sterzo non disponibile». Lo zero sui dritti è uguale prima e dopo (-2,0 e -2,5°): l'encoder era a posto.",
         doveva="Non scambiare una frenata forte/sbandata per un encoder saltato; e se succede, riattivarsi da solo quando tornano d'accordo e lo zero "
                "è giusto (D057).",
         causa="pi/autonomous/controllo_sterzo.py: «non segue» su 4 s senza filtro per sbandata, frenata forte o imbardata che lo sterzo non può dare; "
               "config/controllo_sterzo_001.json «chiusura: latch, resta SALTATO fino al riavvio».",
         domanda="Va bene che lo sterzo si riattivi da solo quando manubrio e giroscopio tornano d'accordo e lo zero è giusto?",
         opzioni=["sì, da solo con un bip", "no, solo dopo il riavvio", "non so"]),
    dict(id=3100008, da=139, a=147, cat="freno: frenata inutile?", titolo="Frenata per le auto parcheggiate",
         asmile="142,1-144,1 s O1 «veicolo 10,5-12,7 m fermo al centro: decel 0,76» a 11 km/h: freno fino a 42°, da 11,3 a 8,3 km/h.",
         doveva="Auto parcheggiate e tu che giri: niente frenata (D064.2: frenare solo se il corridoio non passa). Da confermare.",
         causa="O1 di regole_asmile (veicolo fermo al centro entro lo spazio di frenata) non guarda la traiettoria che gira; guida_v1212 non tocca "
               "mai le frenate per i veicoli (MOBILI), neanche parcheggiati a 10 m.",
         domanda="Questa frenata:", opzioni=["inutile", "giusta", "bastava rallentare", "non so"]),
]


def dati():
    """sensori (ruota, manubrio, freno) e decisioni di Asmile, sull'orologio dei fotogrammi."""
    ep = json.load(open(os.path.join(ASM, "config", "epoche_sterzo_001.json")))["epoche"][-1]
    cen, su = ep["centro"], (1 if ep["sale_verso"] == "SX" else -1)
    T, C, S, F = [], [], [], []
    for r in csv.DictReader(open(SENS, errors="ignore")):
        try:
            T.append(int(r["t_ms"])); C.append(float(r["enc_wheel_cum"]) if r["enc_wheel_cum"] else None)
            S.append(su * (float(r["enc_steer_raw"]) - cen) * 360.0 / 16384 if r["enc_steer_raw"] else None)
            F.append(float(r["brake_out_deg"]) if r["brake_out_deg"] else None)
        except ValueError:
            continue
    V = velocita_ruota(T, C)
    D = []
    for l in open(REG):
        try:
            d = json.loads(l)
        except ValueError:
            continue
        if d.get("cosa") == "asmile_v1":
            D.append(d)
    return T, V, S, F, D


def striscia(img, t, s, T, V, S, F, D, Dt, cv2, np):
    i = min(bisect.bisect_left(T, t), len(T) - 1)
    v = V[i] or 0.0; st = S[i]; fr = F[i]
    j = bisect.bisect_right(Dt, t) - 1
    d = D[j] if j >= 0 else {}
    a = d.get("azione") or "-"
    txt = f"{d.get('regola') or '-'} {a}"
    if d.get("sterzo_lato"):
        txt += f" sterzo {d['sterzo_lato']} {d.get('sterzo_gradi') or 0:.0f} gradi"
    mot = (d.get("motivo") or "")[:95]
    out = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    cv2.rectangle(out, (0, H - 120), (W, H), (0, 0, 0), -1)
    man = "-" if st is None else f"{abs(st):.0f} {'SX' if st > 0 else 'DX'}"
    cv2.putText(out, f"{s:6.1f} s   {v * 3.6:4.1f} km/h   manubrio {man}   freno {0 if fr is None else fr:.0f} gradi",
                (16, H - 82), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)
    col = (80, 80, 255) if a in ("frena_dolce", "stop_linea", "emergenza", "rallenta") else ((80, 255, 80) if d.get("sterzo_lato") else (220, 220, 220))
    cv2.putText(out, "Asmile: " + txt, (16, H - 46), cv2.FONT_HERSHEY_SIMPLEX, 0.9, col, 2)
    cv2.putText(out, mot, (16, H - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (230, 230, 230), 1)
    if st is not None:                                   # manubrio: barra in alto (centro = dritto)
        x = int(W / 2 - st / 45.0 * (W / 2 - 40))
        cv2.line(out, (W // 2, 10), (W // 2, 40), (255, 255, 255), 2)
        cv2.rectangle(out, (min(x, W // 2), 16), (max(x, W // 2), 34), (0, 200, 255), -1)
    return out


def clip(m, nome, ctx):
    out = os.path.join(OUT, nome)
    if os.path.exists(out):
        return nome
    tv = tempi_video.tempi(os.path.join(LOGS, SESS, "frames_right.csv"))
    k0 = next(i for i, x in enumerate(tv) if (x - tv[0]) / 1000.0 >= m["da"])
    k1 = next((i for i, x in enumerate(tv) if (x - tv[0]) / 1000.0 > m["a"]), len(tv) - 1)
    src = os.path.join(LOGS, f"{SESS}_right.h264")
    if ctx is None:                                      # senza cv2: clip pulita, come dubbi_v1212.py
        vf = f"select='between(n\\,{k0}\\,{k1})',setpts=N/15/TB,scale=960:-2"
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-r", "15", "-i", src, "-vf", vf, "-an", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", out], check=True)
        return nome
    cv2, np, T, V, S, F, D, Dt = ctx
    dec = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-f", "h264", "-r", "15", "-i", src, "-vf",
                            f"select='between(n\\,{k0}\\,{k1})'", "-fps_mode", "passthrough", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "960x600", "-r", "15", "-i", "-",
                            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-y", out], stdin=subprocess.PIPE)
    k = k0
    while k <= k1:
        b = dec.stdout.read(W * H)
        if len(b) < W * H:
            break
        img = np.frombuffer(b, np.uint8).reshape(H, W)
        o = striscia(img, tv[k], (tv[k] - tv[0]) / 1000.0, T, V, S, F, D, Dt, cv2, np)
        enc.stdin.write(cv2.resize(o, (960, 600)).tobytes())
        k += 1
    dec.stdout.close(); dec.wait(); enc.stdin.close(); enc.wait()
    return nome


def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        import cv2, numpy as np
        T, V, S, F, D = dati()
        ctx = (cv2, np, T, V, S, F, D, [d["t_ms"] for d in D])
    except ImportError:
        ctx = None
    sez = []
    for m in M:
        v = clip(m, f"errore_{m['id']}.mp4", ctx)
        opz = "".join(f'<label><input type="radio" name="r{m["id"]}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in m["opzioni"])
        sez.append(f'<section data-id="{m["id"]}"><h2>{html.escape(m["titolo"])}</h2><p class="c">{html.escape(m["cat"])} · video da {m["da"]} a '
                   f'{m["a"]} s</p><video src="{v}" controls playsinline preload="metadata"></video>'
                   f'<p><b>Asmile ha fatto:</b> {html.escape(m["asmile"])}</p><p><b>Doveva fare:</b> {html.escape(m["doveva"])}</p>'
                   f'<p class="a"><b>Perché (codice):</b> {html.escape(m["causa"])}</p><p class="q">{html.escape(m["domanda"])}</p>'
                   f'<div class="o">{opz}</div><textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    pagina = f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Errori guida v1.2.12</title><style>
body{{font:16px system-ui;margin:16px;background:#111;color:#eee}}h1{{color:#9cf}}h2{{color:#fc6;margin:0}}
section{{border-top:2px solid #444;padding:14px 0 22px}}video{{width:100%;max-width:960px;display:block;margin:6px 0;background:#000}}
.a{{color:#bbb}}.c{{color:#8a8;margin:2px 0}}.q{{font-weight:600}}label{{display:block;padding:6px 0}}
textarea{{width:100%;max-width:960px;height:60px;background:#222;color:#eee;border:1px solid #555}}.s{{color:#7d7;margin-left:8px}}</style></head>
<body><h1>Errori della guida v1.2.12 — giro #001 del 22/12 ore 16:00</h1>
<p>Gli 8 momenti più importanti, da rivedere insieme. Nel video: secondo, velocità dalla ruota, manubrio (barra in alto: a sinistra = SX),
freno, e cosa chiedeva Asmile (verde = sterzo, rosso = freno). Ogni risposta e ogni nota si salvano da sole.
L'elenco completo è in training/virtuale/v1_2_12_guida/ERRORI_GIRO_1222.md.</p>{''.join(sez)}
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
    json.dump([dict(id=m["id"], da=m["da"], a=m["a"], titolo=m["titolo"], cat=m["cat"]) for m in M],
              open(os.path.join(OUT, "casi.json"), "w"), ensure_ascii=False, indent=1)
    print("pagina:", os.path.join(OUT, "index.html"), "| clip:", len(M), "| striscia dati:", ctx is not None)


if __name__ == "__main__":
    main()
