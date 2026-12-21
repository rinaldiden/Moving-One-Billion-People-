#!/usr/bin/env python3
"""dubbi_gruppi.py — i gruppi di decisioni PROBABILI del maestro (D066) da confermare con Daniele, i più grandi prima (max 5 per volta).
Una risposta vale per tutto il gruppo (stesso giro, stesso motivo). Pagina: http://localhost:8765/casi/session_20261221_100308/gruppi.html
(risposte id 3000101+ nello stesso file di risposte). Uso: python3 dubbi_gruppi.py [n_gruppi=5]
"""
import collections, html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dubbi_v1212 import OUT, clip, ASM  # noqa: E402

DEC = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_maestro.jsonl")
NOMI = {"curva_ostacolo_esce_dal_corridoio_vero": "in curva il muro esce dal tuo corridoio vero: non andava frenato",
        "bici_quasi_ferma_manovra": "bici quasi ferma, in manovra: non andava frenato",
        "ostacolo_che_non_c_era": "l'ostacolo non c'era (pavé, riflesso, 'vetro' a terra): non andava frenato",
        "ostacolo_vero_fuori_traiettoria_vera": "ostacolo vero ma fuori dalla tua traiettoria: non andava frenato",
        "passaggio_stretto_daniele_passa": "passaggio stretto: ci passi tenendo il centro, non andava frenato"}
GIRO = {"100308": "10:03", "113424": "11:34", "165542": "16:55", "170120": "17:01"}
OPZ = ["sì, il motivo è giusto (vale per tutto il gruppo)", "no: lì andava frenato", "dipende: guardali uno per uno", "non so"]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    g = collections.defaultdict(list)
    for d in (json.loads(l) for l in open(DEC) if l.strip()):
        if d.get("stato_prova") == "probabile":
            g[(d["sessione"], d.get("gruppo") or d.get("motivo"), d.get("motivo"))].append(d)
    sez = []
    for i, ((sess, gr, mot), casi) in enumerate(sorted(g.items(), key=lambda kv: -len(kv[1]))[:n]):
        idn = 3000101 + i
        vid = ""
        for j, c in enumerate(casi[:2]):
            t0, t1 = c["t_video_s"] if isinstance(c["t_video_s"], list) else (c["t_video_s"], c["t_video_s"])
            da, a = max(0, int(t0) - 6), int(t1) + 4
            vid += f'<video src="{clip(sess, da, a, f"gruppo_{idn}_{j}.mp4")}" controls playsinline preload="metadata"></video><p class="a">caso {j + 1}: da {da} a {a} s</p>'
        quando = ", ".join(f"{(c['t_video_s'][0] if isinstance(c['t_video_s'], list) else c['t_video_s']):.0f}" for c in casi)
        testo = (f"Il maestro propone: {NOMI.get(mot, mot)}. Il gruppo ha {len(casi)} casi nel giro delle {GIRO.get(sess[-6:], sess)} "
                 f"(secondi: {quando}). Fiducia del maestro sotto 0,8, o il freno di Asmile frenava già: senza la tua conferma non è una lezione.")
        opz = "".join(f'<label><input type="radio" name="r{idn}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in OPZ)
        sez.append(f'<section data-id="{idn}"><h2>Gruppo {i + 1}: {html.escape(NOMI.get(mot, mot))} ({len(casi)} casi, giro {GIRO.get(sess[-6:])})</h2>'
                   f'<p class="a">{html.escape(testo)}</p>{vid}<p class="q">Il motivo del maestro è giusto per questi casi?</p><div class="o">{opz}</div>'
                   f'<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    base = open(os.path.join(OUT, "index.html")).read()
    pagina = (base.split("<h1>")[0].replace("<title>Dubbi guida v1.2.12</title>", "<title>Gruppi da confermare</title>")
              + "<h1>Gruppi da confermare (D066)</h1><p>Il maestro propone un motivo ma non è provato abbastanza. Una risposta vale per tutto il gruppo; "
                "ti mostro due casi per gruppo.</p>" + "".join(sez) + base[base.index("<script>"):])
    open(os.path.join(OUT, "gruppi.html"), "w").write(pagina)
    print("pagina:", os.path.join(OUT, "gruppi.html"), len(sez), "gruppi")


if __name__ == "__main__":
    main()
