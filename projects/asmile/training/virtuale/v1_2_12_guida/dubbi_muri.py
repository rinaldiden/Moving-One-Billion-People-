#!/usr/bin/env python3
"""dubbi_muri.py — i momenti più vicini ai muri dei 4 giri del 21/12 (margine dal registro di bordo sotto 5 cm, bici in moto),
Daniele 21/12 sera: «hai altri muri? altri video da farmi vedere?». Stesso formato delle altre pagine (id 3000031+).
Pagina: http://localhost:8765/casi/session_20261221_100308/muri.html
"""
import html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dubbi_v1212 import OUT, clip  # noqa: E402

MURI = json.load(open(sys.argv[1]))   # elenco: sess, s, lato, margine, kmh, mot (dal registro di bordo)
GIRO = {"session_20261221_100308": "10:03", "session_20261221_113424": "11:34", "session_20261221_165542": "16:55", "session_20261221_170120": "17:01"}
OPZ = ["troppo vicino: Asmile doveva correggere prima o di più", "andava frenato", "distanza giusta: Asmile ha letto male il muro", "non so"]


def main():
    sez = []
    scelti = [m for m in sorted(MURI, key=lambda m: m["margine"]) if not (m["sess"].endswith("165542") and abs(m["s"] - 86.7) < 2)][:12]
    for n, m in enumerate(sorted(scelti, key=lambda m: (m["sess"], m["s"]))):
        i = 3000031 + n
        da, a = max(0, int(m["s"]) - 7), int(m["s"]) + 4
        v = clip(m["sess"], da, a, f"dubbio_{i}.mp4")
        lato = "sinistra" if m["lato"] == "sx" else "destra"
        testo = (f"Muro a {lato}: secondo Asmile il margine è sceso a {m['margine']:+.2f} m (sotto zero = dentro la sagoma della bici) "
                 f"a {m['kmh']} km/h. Asmile in quel momento: «{m['mot']}».")
        opz = "".join(f'<label><input type="radio" name="r{i}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in OPZ)
        sez.append(f'<section data-id="{i}"><h2>Giro {GIRO[m["sess"]]}, {m["s"]:.0f} s — muro a {lato}</h2><p class="a">{html.escape(testo)}</p>'
                   f'<video src="{v}" controls playsinline preload="metadata"></video><p class="a">video da {da} a {a} s</p>'
                   f'<p class="q">Com\'era davvero?</p><div class="o">{opz}</div><textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    base = open(os.path.join(OUT, "index.html")).read()
    pagina = (base.split("<h1>")[0].replace("<title>Dubbi guida v1.2.12</title>", "<title>Muri 21/12</title>")
              + "<h1>I momenti più vicini ai muri — giri del 21/12</h1><p>12 momenti con il margine dal muro sotto 5 cm, bici in moto. "
                "Ogni risposta e ogni nota si salvano da sole.</p>" + "".join(sez) + base[base.index("<script>"):])
    open(os.path.join(OUT, "muri.html"), "w").write(pagina)
    print("pagina:", os.path.join(OUT, "muri.html"), len(sez), "momenti")


if __name__ == "__main__":
    main()
