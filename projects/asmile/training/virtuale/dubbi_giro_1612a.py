#!/usr/bin/env python3
"""dubbi_giro_1612a.py — pagina dei DUBBI VERI (max 5, maestro §6) del giro delle 18:13 del 14/12 (Asmile v1.2.7, session_20261216_102929).
Tutto il resto il maestro l'ha deciso da solo (rapporto confronto_giro_1612a.md). Ogni dubbio: video coi corridoi (giallo Asmile, verde vero),
domanda a scelta, nota libera; risposte che si salvano da sole (POST /casi/<sessione>/risposta, numeri 9900+).
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/dubbi_giro_1612a.py
"""
import html, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import episodi_giro_1612a as EP          # noqa: E402

DUBBI = [
    (9960, 3286.5, "10:35:51 — STOP scritto a terra con la linea, nella tua corsia, e una signora che attraversa. Asmile ha solo rallentato "
     "(per la persona) e non ha mai riconosciuto lo STOP (nessuna L1). Tu ti sei fermato alla linea. Lo STOP qui valeva per te?",
     ["sì, era il mio STOP: doveva fermarsi alla linea", "mi sono fermato per la signora, lo STOP non era per me", "non ricordo"]),
    (9961, 3126.4, "10:33:12 — una signora entra da destra a circa 1 m e Asmile dice 'libero' (non l'ha vista: pezzi scartati come traccia "
     "troppo giovane). Quando una persona compare all'improvviso così vicina, cosa vuoi che faccia Asmile?",
     ["emergenza subito, anche se l'ha vista da un solo fotogramma", "frenata forte ma non emergenza", "come ho fatto io"]),
    (9962, 3176.5, "10:34:02 — dopo lo spigolo ti sei fermato e hai girato il manubrio da fermo; ripartendo Asmile ha deciso che l'encoder "
     "dello sterzo era 'saltato' e ha tenuto lo sterzo in OMBRA per tutto il resto del giro (5 minuti, 58% del tempo in moto). "
     "Lo zero misurato col giroscopio non è cambiato (1,5 gradi prima e dopo): per me era un falso allarme. Posso fare che dopo una fermata "
     "il controllo riparta da capo invece di bloccare lo sterzo fino a fine giro?",
     ["sì: dopo una fermata il controllo riparte, lo sterzo torna attivo se encoder e giroscopio vanno d'accordo", "no: se dubita resta in ombra finché non rifacciamo lo zero insieme"]),
    (9963, 3426.5, "10:38:12 — paletto al centro a 6 m, 8 km/h: Asmile ha scelto di passargli a lato sterzando (B4) invece di frenare, "
     "ma lo sterzo era in ombra e non è successo niente: hai frenato tu. Davanti a un paletto al centro cosa deve fare?",
     ["sterzare per passare a lato e frenare insieme se il paletto resta davanti", "frenare sempre", "sterzare soltanto, c'era posto"]),
]


def main():
    P = EP.P
    sec = []
    for n, t0, dom, opz in DUBBI:
        clip = EP.clip(t0)
        r = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o, quote=True)}'> {html.escape(o)}</label>" for o in opz)
        sec.append(f"<section id=e{n}><h3><b class=n>{html.escape(dom)}</b></h3><video src={clip} controls preload=metadata playsinline></video>"
                   f"<div class=voto>{r}<textarea id=n{n} placeholder='se vuoi, scrivi'></textarea><span id=s{n} class=k></span></div></section>")
    h = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Dubbi giro 16/12 10:29</title><style>"
         "body{font:16px system-ui;margin:16px;background:#111;color:#eee;max-width:1300px}section{background:#1b1b1b;border-radius:8px;padding:10px 14px;margin:14px 0}"
         "section.fatto{outline:2px solid #3a3}video{width:100%;max-width:1280px}label{display:block;margin:4px 0}textarea{width:100%;height:45px;background:#111;color:#eee;"
         "border:1px solid #555}.k{color:#aaa;font-size:13px}b.n{color:#ffd27a}a{color:#ffb000}</style>"
         f"<h1>Giro 16/12 10:29 — solo i {len(DUBBI)} dubbi</h1><p class=k>Il resto il maestro l'ha deciso da solo (rapporto). Giallo = Asmile, verde = dove sei andato. "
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
  const body = {frenata: n, motivo: motivo, nota: JSON.stringify({nota: nota, pagina: 'dubbi_1029', domanda: document.querySelector('#e'+n+' b.n').textContent})};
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
