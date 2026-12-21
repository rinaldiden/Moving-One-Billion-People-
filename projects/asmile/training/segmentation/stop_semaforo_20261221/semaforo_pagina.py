#!/usr/bin/env python3
"""semaforo_pagina.py — pagina dei momenti col SEMAFORO del giro 21/12 10:03 (D069, Daniele 21/12 ~22:40: «appena dopo lo stop e dopo
che il semaforo era verde Asmile ha frenato dopo pochi secondi e per poco un signore non mi tampona»). Primo caso = quella frenata.
Video della camera di Asmile da dubbi_v1212.clip(); risposte e note si salvano da sole (pagina_risposte.py, POST .../risposta).
Uso: python3 training/segmentation/stop_semaforo_20261221/semaforo_pagina.py -> http://localhost:8765/casi/session_20261221_100308/semaforo.html
"""
import html, os, sys
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path.insert(0, os.path.join(ASM, "training", "virtuale", "v1_2_12_guida"))
import dubbi_v1212 as D  # noqa: E402

S1 = D.S1
CASI = [
    dict(id=3000021, da=820, a=842, titolo="Frenata DOPO IL VERDE (10:16:59, 830 s): il caso del quasi tamponamento",
         asmile="Fermi alla linea col rosso da 756 s a 829 s. A 829 s la bici riparte (verde). A 829,7 s Asmile (v1.2.11, regola L1) vede "
                "uno 'STOP a 3,8 m' che è la STRISCIA PEDONALE subito dopo la linea, e frena: freno a 34° a 831 s e 49° a 832 s, "
                "da 7,3 a 1,5 km/h in mezzo alle strisce; davanti nessun ostacolo e nessuna Persona sulle strisce. Motivo SBAGLIATO: "
                "strisce prese per linea di stop (lo stesso errore di D061). Stato della lampada: da fermi alla linea il semaforo vicino è "
                "fuori dall'inquadratura; quelli lontani (a destra) sono troppo piccoli per leggere la lampada (vedi rapporto).",
         domanda="È questa la frenata del quasi tamponamento?",
         opzioni=["sì, è questa", "no, era un'altra (scrivi l'ora)", "non so"]),
    dict(id=3000022, da=735, a=760, titolo="Arrivo al semaforo ROSSO (10:15:24-10:15:46, 738-752 s)",
         asmile="Il maestro vede il pallino in ALTO acceso (rosso) in 14 fotogrammi, 738-750 s, su tre semafori dello stesso incrocio "
                "(Mazzini/Pedrotti/Viale Italia), confermato dalle due camere (altezza 1,9-2,6 m) e nel tempo. Asmile (v1.2.11) frena "
                "per la FRECCIA a 743 s (errore, D064) e poi per la linea vera a 752 s; nessuna regola usa ancora la lampada.",
         domanda="Il rosso visto dal maestro è giusto?",
         opzioni=["sì, era rosso", "no", "non so"]),
    dict(id=3000023, da=822, a=834, titolo="Semafori lontani mentre si aspetta (824-832 s)",
         asmile="Il maestro trova due semafori lontani a destra (a ~30 m), ma il corpo è alto ~50 pixel e la lampada non si legge in "
                "mono: stato 'non leggibile' (né rosso né verde). Per il passaggio rosso -> verde da fermi alla linea serve un altro modo "
                "(semaforo vicino fuori campo).",
         domanda="Da qui si dovrebbe capire che è verde?",
         opzioni=["sì, si vede", "no, troppo lontano", "non so"]),
]


def main():
    os.makedirs(D.OUT, exist_ok=True)
    sez = []
    for c in CASI:
        v = D.clip(S1, c["da"], c["a"], f"semaforo_{c['id']}.mp4")
        opz = "".join(f'<label><input type="radio" name="r{c["id"]}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in c["opzioni"])
        sez.append(f'<section data-id="{c["id"]}"><h2>{html.escape(c["titolo"])}</h2><p class="a">{html.escape(c["asmile"])}</p>'
                   f'<video src="{v}" controls playsinline preload="metadata"></video><p class="a">video da {c["da"]} a {c["a"]} s del giro 10:03</p>'
                   f'<p class="q">{html.escape(c["domanda"])}</p><div class="o">{opz}</div>'
                   f'<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    pagina = f"""<!doctype html><html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Semaforo 21/12</title><style>
body{{font:16px system-ui;margin:16px;background:#111;color:#eee}}h1{{color:#9cf}}h2{{color:#fc6;margin-top:0}}
section{{border-top:2px solid #444;padding:14px 0 22px}}video{{width:100%;max-width:960px;display:block;margin:6px 0;background:#000}}
.a{{color:#ccc}}.q{{font-weight:600}}label{{display:block;padding:6px 0}}textarea{{width:100%;max-width:960px;height:60px;background:#222;color:#eee;border:1px solid #555}}
.s{{color:#7d7;margin-left:8px}}</style></head><body><h1>Semaforo — giro 21/12 10:03 (D069)</h1>
<p>Primo caso: la frenata dopo il verde. Ogni risposta e ogni nota si salvano da sole.</p>{''.join(sez)}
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
    open(os.path.join(D.OUT, "semaforo.html"), "w").write(pagina)
    print("pagina:", os.path.join(D.OUT, "semaforo.html"))


if __name__ == "__main__":
    main()
