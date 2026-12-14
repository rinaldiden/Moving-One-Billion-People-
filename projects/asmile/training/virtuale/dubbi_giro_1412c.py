#!/usr/bin/env python3
"""dubbi_giro_1412c.py — pagina dei DUBBI VERI (max 5, maestro §6) del giro delle 18:13 del 14/12 (Asmile v1.2.6, session_20261214_181315).
Tutto il resto il maestro l'ha deciso da solo (rapporto confronto_giro_1412c.md). Ogni dubbio: video coi corridoi (giallo Asmile, verde vero),
domanda a scelta, nota libera; risposte che si salvano da sole (POST /casi/<sessione>/risposta, numeri 9900+).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/dubbi_giro_1412c.py
"""
import html, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import episodi_giro_1412c as EP          # noqa: E402

DUBBI = [
    (9900, 15888.0, "18:14:44 — a 1 km/h davanti al muro il manubrio è girato a DESTRA di ~25 gradi per 1,5 s e poi è tornato a +5. "
     "Lo dicono l'encoder, il contagiri del motore dello sterzo (stesso movimento, 78 passi per giro motore come in tutto il giro) e il giroscopio; "
     "anche la camera gira a destra. Tu ricordi il manubrio dritto: lo stavi girando tu?",
     ["sì, lo giravo io (manovra / bici spinta)", "no, era dritto: si muove qualcosa (cinghia, supporto, colonna)", "non ricordo"]),
    (9901, 16102.0, "18:18:17 — una persona cammina al CENTRO della via a 8-12 m, tu vai a 11 km/h e la superi a sinistra. "
     "Asmile non l'ha vista (nessun oggetto persona). Se l'avesse vista, cosa doveva fare?",
     ["rallentare e passarle piano a lato (come ho fatto io)", "frenare fino a restarle dietro", "niente: c'era posto"]),
    (9902, 16254.5, "18:20:50 — gruppo fermo davanti: Asmile chiede la frenata ma il freno MORDE 0,5-1 s dopo, perché sopra 25 gradi il servo "
     "sale piano (16,7 gradi/s, la regola della rampa): in questo giro il morso arriva in mediana 0,54 s dopo il comando, fino a 1,2 s. "
     "Posso cambiare la rampa del freno?",
     ["sì: precarica a ~28 gradi quando c'è un ostacolo vicino nel corridoio", "sì: salire veloce fino al morso (~35 gradi), piano solo oltre",
      "tutte e due", "no, lascia la rampa com'è"]),
    (9903, 16061.5, "18:17:37 — Asmile chiede 6 gradi a destra, tu tieni il manubrio: il motore spinge 2 s a 22 A senza arrivare. "
     "Corse lunghe così: 26 (17 con te che tieni), 50 s di motore sui 64 di tutto il giro. Quando tu tieni il manubrio e lui non ci arriva, dopo quanto deve mollare?",
     ["dopo 0,3 s", "dopo 0,6 s", "dopo 1 s", "mai spingere contro di me: se sento resistenza molla subito"]),
]


def main():
    P = EP.P
    sec = []
    for n, t0, dom, opz in DUBBI:
        clip = EP.clip(t0)
        r = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o, quote=True)}'> {html.escape(o)}</label>" for o in opz)
        sec.append(f"<section id=e{n}><h3><b class=n>{html.escape(dom)}</b></h3><video src={clip} controls preload=metadata playsinline></video>"
                   f"<div class=voto>{r}<textarea id=n{n} placeholder='se vuoi, scrivi'></textarea><span id=s{n} class=k></span></div></section>")
    h = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Dubbi giro 18:13</title><style>"
         "body{font:16px system-ui;margin:16px;background:#111;color:#eee;max-width:1300px}section{background:#1b1b1b;border-radius:8px;padding:10px 14px;margin:14px 0}"
         "section.fatto{outline:2px solid #3a3}video{width:100%;max-width:1280px}label{display:block;margin:4px 0}textarea{width:100%;height:45px;background:#111;color:#eee;"
         "border:1px solid #555}.k{color:#aaa;font-size:13px}b.n{color:#ffd27a}a{color:#ffb000}</style>"
         f"<h1>Giro 18:13 — solo i {len(DUBBI)} dubbi</h1><p class=k>Il resto il maestro l'ha deciso da solo (rapporto). Giallo = Asmile, verde = dove sei andato. "
         "Si salva da solo. <a href='rivedi.html'>video completo del giro</a> · <a href='episodi.html'>archivio</a></p><p><b id=cont></b></p>"
         + "".join(sec) + JS)
    open(os.path.join(P, "dubbi.html"), "w").write(h)
    print("dubbi:", len(DUBBI), "->", os.path.join(P, "dubbi.html"))


JS = """<script>
const BASE = location.pathname.replace(/[^/]*$/, '');
const val = n => { const x = document.querySelector('input[name=r'+n+']:checked'); return x ? x.value : null; };
async function salva(n){
  const motivo = val(n), nota = document.getElementById('n'+n).value;
  if(!motivo && !nota) return;
  const body = {frenata: n, motivo: motivo, nota: JSON.stringify({nota: nota, pagina: 'dubbi_1813', domanda: document.querySelector('#e'+n+' b.n').textContent})};
  try { const r = await fetch(BASE + 'risposta', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
    document.getElementById('s'+n).textContent = r.ok ? 'salvato ✓' : 'NON salvato';
    if(r.ok) document.getElementById('e'+n).classList.add('fatto'); } catch(e) { document.getElementById('s'+n).textContent = 'NON salvato (server spento?)'; }
  conta();
}
const tm = {};
document.addEventListener('change', ev => { const m = /^r(\\d+)$/.exec(ev.target.name || ''); if (m) salva(+m[1]); });
document.addEventListener('input', ev => { const m = /^n(\\d+)$/.exec(ev.target.id || ''); if (!m) return;
  clearTimeout(tm[m[1]]); document.getElementById('s'+m[1]).textContent = '...'; tm[m[1]] = setTimeout(() => salva(+m[1]), 1200); });
function conta(){ document.getElementById('cont').textContent = document.querySelectorAll('section.fatto').length + ' risposte su ' + document.querySelectorAll('section').length; }
(async () => { try { const R = await (await fetch(BASE + 'risposte')).json();
  for (const [k, x] of Object.entries(R)) { const n = +k; if (n < 9900 || n > 9999) continue; const sec = document.getElementById('e'+n); if (!sec) continue;
    sec.classList.add('fatto'); document.getElementById('s'+n).textContent = 'già salvato ✓';
    for (const i of sec.querySelectorAll('input[name=r'+n+']')) if (i.value === x.motivo) i.checked = true;
    try { const j = JSON.parse(x.nota || '{}'); if (j.nota) document.getElementById('n'+n).value = j.nota; } catch(e){} } } catch(e){} conta(); })();
</script>"""

if __name__ == "__main__":
    main()
