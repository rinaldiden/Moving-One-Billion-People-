#!/usr/bin/env python3
"""dubbi_gruppi.py — i gruppi di decisioni PROBABILI del maestro (D066) da confermare con Daniele, i più grandi prima (max 5 per volta).
Una risposta vale per tutto il gruppo (stesso giro, stesso motivo). Pagina: http://localhost:8765/casi/session_20261221_100308/gruppi.html
(risposte id 3000101+ nello stesso file di risposte). Uso: python3 dubbi_gruppi.py [n_gruppi=5]
21/12 D067 (seconda pagina): conta solo l'ULTIMA riga per caso (le correzioni gonfiavano i gruppi), id nuovi 3000111+ per i gruppi
(le risposte 3000101-3000105 restano valide), i casi RISPIEGATI con l'immagine evidenziata (campo 'immagine') in una sezione a parte
(id 3000121), e la domanda 3000012 di nuovo con il fotogramma e il segmento evidenziato (stesso id: la risposta nuova vince).
"""
import collections, html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dubbi_v1212 import OUT, clip, ASM  # noqa: E402

DEC = os.path.join(ASM, "training", "perception_pipeline", "casi_dubbi", "decisioni_maestro.jsonl")
NOMI = {"curva_ostacolo_esce_dal_corridoio_vero": "in curva il muro esce dal tuo corridoio vero: non andava frenato",
        "bici_quasi_ferma_manovra": "bici quasi ferma, in manovra: non andava frenato",
        "ostacolo_che_non_c_era": "l'ostacolo non c'era (pavé, riflesso, 'vetro' a terra): non andava frenato",
        "ostacolo_vero_fuori_traiettoria_vera": "ostacolo vero ma fuori dalla tua traiettoria: non andava frenato",
        "passaggio_stretto_daniele_passa": "passaggio stretto: ci passi tenendo il centro, non andava frenato",
        "persona_o_veicolo_fuori_traiettoria_o_si_allontana": "Persona o veicolo di lato o che si allontana: non andava frenato",
        "bici_quasi_ferma_ma_andava_frenato": "bici quasi ferma, ma come mi hai detto per 11:34 e 16:55 lì andava frenato",
        "tornante_daniele_si_ferma_da_solo": "tornante: ti fermi da solo, bastava rallentare (niente emergenza)"}
GIRO = {"100308": "10:03", "113424": "11:34", "165542": "16:55", "170120": "17:01"}
OPZ = ["sì, il motivo è giusto (vale per tutto il gruppo)", "no: lì andava frenato", "dipende: guardali uno per uno", "non so"]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    g = collections.defaultdict(list)
    ultime = {}
    for d in (json.loads(l) for l in open(DEC) if l.strip()):
        ultime[d.get("caso_id")] = d
    rispiegati = [d for d in ultime.values() if d.get("immagine") and d.get("stato_prova") == "probabile"]
    for d in ultime.values():
        if d.get("stato_prova") == "probabile" and not d.get("immagine"):
            g[(d["sessione"], d.get("gruppo") or d.get("motivo"), d.get("motivo"))].append(d)
    sez = []
    for i, ((sess, gr, mot), casi) in enumerate(sorted(g.items(), key=lambda kv: -len(kv[1]))[:n]):
        idn = 3000111 + i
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
    # casi rispiegati con il fotogramma e l'ostacolo evidenziato (D067: «non capisco cosa intendi»)
    if rispiegati:
        imgs = "".join(f'<img src="{html.escape(os.path.basename(d["immagine"]))}" style="max-width:100%;margin:6px 0">'
                       for d in sorted(rispiegati, key=lambda d: d["t_video_s"][0]))
        opz = "".join(f'<label><input type="radio" name="r3000121" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in
                      ["sì, ora è chiaro e i motivi sono giusti", "no: lì andava frenato", "dipende (scrivi quali nella nota)", "non so"])
        sez.append('<section data-id="3000121"><h2>Rispiegato: 11:34 "l\'ostacolo non c\'era" (tu: «non capisco cosa intendi»)</h2>'
                   '<p class="a">Per ogni caso il fotogramma con evidenziato in giallo quello per cui Asmile ha frenato. In 3 casi l\'ostacolo '
                   'davvero non c\'era (pavé o terra vuota); in 3 mi correggo: c\'era, ma era di lato o era il muro della curva.</p>'
                   f'{imgs}<p class="q">Adesso i motivi sono giusti?</p><div class="o">{opz}</div>'
                   '<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    # D065 contro D067: curva lenta in manovra col muro che esce dal percorso (le due risposte di Daniele si contraddicono)
    CURVE_LENTE = [("session_20261221_113424", 96.0, 98.1, "11:34, 96 s: 4 km/h, curva di 45 gradi, muro davanti all'esterno"),
                   ("session_20261221_113424", 508.9, 511.3, "11:34, 509 s: 3,6 km/h, tornante di 115 gradi contro il muro"),
                   ("session_20261221_165542", 188.5, 188.9, "16:55, 188 s: 3,5 km/h, angolo di 56 gradi nel vicolo")]
    vid = ""
    for j, (sess, t0, t1, txt) in enumerate(CURVE_LENTE):
        da, a_ = max(0, int(t0) - 6), int(t1) + 4
        vid += (f'<video src="{clip(sess, da, a_, f"curva_lenta_{j}.mp4")}" controls playsinline preload="metadata"></video>'
                f'<p class="a">{html.escape(txt)} (video da {da} a {a_} s; Asmile frena a {t0:.0f} s)</p>')
    opz = "".join(f'<label><input type="radio" name="r3000122" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in
                  ["frenare (dolce): anche piano, il muro davanti va rispettato", "no: in curva il muro esce dal percorso, basta girare",
                   "rallentare un po', non frenare", "dipende (nota)"])
    sez.append('<section data-id="3000122"><h2>Curva lenta in manovra col muro che esce dal percorso: frenare o no?</h2>'
               '<p class="a">Due tue risposte qui si toccano: «in curva il muro esce dal tuo corridoio vero» (11:34, confermato) e «bici '
               'quasi ferma in manovra: lì andava frenato» (11:34 e 16:55). In questi 3 casi vai piano (3,5-4 km/h) e giri, e il muro '
               'davanti esce dal tuo percorso. Il maestro non sa quale delle due vale.</p>'
               f'{vid}<p class="q">Curva lenta in manovra col muro che esce dal percorso: frenare o no?</p><div class="o">{opz}</div>'
               '<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    im12 = "rispiega_3000012_37s.jpg"
    if os.path.exists(os.path.join(OUT, im12)):
        opz = "".join(f'<label><input type="radio" name="r3000012" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in
                      ["cartellone/pannello appoggiato al muro: ostacolo di lato", "è dentro la mia strada: ostacolo vero", "niente (non è un ostacolo)", "non so"])
        sez.append('<section data-id="3000012"><h2>10:03 a 37 s: la "cosa alta" nel corridoio, con il segmento evidenziato</h2>'
                   f'<img src="{im12}" style="max-width:100%"><p class="q">Che cos\'è il pezzo in rosso? (scrivi il nome nella nota se non c\'è)</p>'
                   f'<div class="o">{opz}</div><textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    base = open(os.path.join(OUT, "index.html")).read()
    pagina = (base.split("<h1>")[0].replace("<title>Dubbi guida v1.2.12</title>", "<title>Gruppi da confermare</title>")
              + "<h1>Gruppi da confermare (D066)</h1><p>Il maestro propone un motivo ma non è provato abbastanza. Una risposta vale per tutto il gruppo; "
                "ti mostro due casi per gruppo.</p>" + "".join(sez) + base[base.index("<script>"):])
    open(os.path.join(OUT, "gruppi.html"), "w").write(pagina)
    print("pagina:", os.path.join(OUT, "gruppi.html"), len(sez), "gruppi")


if __name__ == "__main__":
    main()
