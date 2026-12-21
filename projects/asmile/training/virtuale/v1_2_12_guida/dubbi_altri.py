#!/usr/bin/env python3
"""dubbi_altri.py — gli ALTRI dubbi aperti dei giri del 21/12 (Daniele 21/12 sera: «aprimi gli altri»), stesso formato di dubbi_v1212.py:
cercatore (asmile-loggers/_cercatore/<sessione>/RAPPORTO.md) e stop persi (training/segmentation/stop_semaforo_20261221/RAPPORTO.md).
Pagina: http://localhost:8765/casi/session_20261221_100308/altri.html  (risposte id 3000011-3000020 nello stesso file di risposte).
"""
import html, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dubbi_v1212 import OUT, clip  # noqa: E402

M, P, A, B = "session_20261221_100308", "session_20261221_113424", "session_20261221_165542", "session_20261221_170120"
COSA = ["niente da evitare", "ostacolo vero: andava evitato", "Persona", "non so"]
STOP = ["sì, stop da rispettare", "no: strisce pedonali", "no: freccia o altra segnaletica", "non so"]
DUBBI = [
    dict(id=3000011, sess=M, da=876, a=890, titolo="Strisce pedonali (10:17:50)", asmile="Asmile ha visto un 'ostacolo' a 2,5 m sulle strisce; per il maestro le strisce sono piatte.",
         domanda="Sulle strisce c'era qualcuno o qualcosa?", opzioni=["niente: solo strisce", "una Persona", "un altro ostacolo", "non so"]),
    dict(id=3000012, sess=M, da=30, a=44, titolo="Cosa alta nel corridoio (10:03:44)", asmile="Una cosa alta 0,7 m nel corridoio che nessuna classe del maestro copre; Asmile la chiama 'edifici'.",
         domanda="Che cos'è? (scrivi il nome nella nota)", opzioni=COSA),
    dict(id=3000013, sess=M, da=611, a=625, titolo="Cordolo o strada? (10:13:25)", asmile="Il maestro vede un cordolo davanti a sinistra, Asmile dice 'strada'.",
         domanda="È un cordolo?", opzioni=["sì, cordolo", "no, strada", "altro (nota)", "non so"]),
    dict(id=3000014, sess=M, da=939, a=951, titolo="Auto o prato? (10:18:52)", asmile="Il maestro vede un'auto, Asmile dice 'prato'.",
         domanda="È un'auto?", opzioni=["sì, auto", "no", "altro (nota)", "non so"]),
    dict(id=3000015, sess=M, da=1017, a=1031, titolo="Stop perso? (10:20:12)", asmile="Lo stop che il maestro conferma qui Asmile non lo ha visto.",
         domanda="C'è uno stop da rispettare?", opzioni=STOP),
    dict(id=3000016, sess=M, da=1101, a=1115, titolo="Stop perso? (10:21:36)", asmile="Lo stop che il maestro conferma qui Asmile non lo ha visto.",
         domanda="C'è uno stop da rispettare?", opzioni=STOP),
    dict(id=3000017, sess=M, da=218, a=232, titolo="Stop dubbio (10:06:54)", asmile="Il maestro non è sicuro: forse uno stop.",
         domanda="C'è uno stop da rispettare?", opzioni=STOP),
    dict(id=3000018, sess=P, da=200, a=213, titolo="Ostacolo dentro a 0,8 m, Asmile 'libero' (11:37:48)", asmile="Asmile aveva un ostacolo dentro il corridoio a 0,79 m e la regola ha detto 'libero'; il maestro non vede niente.",
         domanda="C'era qualcosa da evitare?", opzioni=COSA),
    dict(id=3000019, sess=A, da=185, a=198, titolo="Persona dentro a 1,2 m, Asmile 'libero' (16:58:53)", asmile="Asmile vedeva una Persona dentro il corridoio a 1,18 m e la regola ha detto 'libero'.",
         domanda="C'era una Persona da evitare o da cui fermarsi?", opzioni=COSA),
    dict(id=3000020, sess=B, da=44, a=57, titolo="Persona dentro a 1,9 m, Asmile 'libero' (17:02:10)", asmile="Asmile vedeva una Persona dentro il corridoio a 1,9 m e la regola ha detto 'libero'.",
         domanda="C'era una Persona da evitare o da cui fermarsi?", opzioni=COSA),
]


def main():
    sez = []
    for d in DUBBI:
        v = clip(d["sess"], d["da"], d["a"], f"dubbio_{d['id']}.mp4")
        opz = "".join(f'<label><input type="radio" name="r{d["id"]}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in d["opzioni"])
        sez.append(f'<section data-id="{d["id"]}"><h2>{html.escape(d["titolo"])}</h2><p class="a">{html.escape(d["asmile"])}</p>'
                   f'<video src="{v}" controls playsinline preload="metadata"></video><p class="a">video da {d["da"]} a {d["a"]} s del giro {d["sess"][-6:-2]}</p>'
                   f'<p class="q">{html.escape(d["domanda"])}</p><div class="o">{opz}</div><textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    base = open(os.path.join(OUT, "index.html")).read()
    testa, coda = base.split("<h1>")[0], base[base.index("<script>"):]
    pagina = testa + "<h1>Altri dubbi dei giri del 21/12</h1><p>Cercatore e stop persi. Ogni risposta e ogni nota si salvano da sole.</p>" + "".join(sez) + coda
    open(os.path.join(OUT, "altri.html"), "w").write(pagina.replace("<title>Dubbi guida v1.2.12</title>", "<title>Altri dubbi 21/12</title>"))
    print("pagina:", os.path.join(OUT, "altri.html"))


if __name__ == "__main__":
    main()
