"""schema_asmile.py — schema logico a blocchi di Asmile (stesso sistema dello schema GROMA di capomastro: corsie, rombi neri =
decide una Persona, verde = registro/archivio, rosso = sicurezza, ambra tratteggiato = da costruire). Daniele 03/12: "mappa
logica a blocchi per vedere i flussi: chi decide cosa, telecamere, azionamenti".
Uso: python3 docs/architettura/schema_asmile.py USCITA.html   (pagina pronta da pubblicare come Artifact)"""
import html, sys

W, H = 1100, 1240
PX, AX, AL, AR, BX, MX = 104, 424, 318, 530, 754, 980     # centri: persona, asmile, asmile sx/dx, bordo, mac
out = []


def T(x, y, testo, cls="t", anchor="middle"):
    righe = testo.split("\n"); y0 = y - (len(righe) - 1) * 8
    out.append(f'<text class="{cls}" x="{x}" y="{y0}" text-anchor="{anchor}" dominant-baseline="middle">' +
               "".join(f'<tspan x="{x}" dy="{0 if i == 0 else 16}">{html.escape(r)}</tspan>' for i, r in enumerate(righe)) + "</text>")


def box(cx, cy, testo, k="proc", w=200, h=48):
    out.append(f'<rect class="{k}" x="{cx-w/2}" y="{cy-h/2}" width="{w}" height="{h}" rx="{18 if k == "store" else 6}"/>')
    T(cx, cy, testo, "t inv" if k == "uomo" else "t")
    return dict(cx=cx, cy=cy, w=w, h=h)


def rombo(cx, cy, testo, w=200, h=80, uomo=False):
    out.append(f'<polygon class="{"rombo uomo" if uomo else "rombo"}" points="{cx},{cy-h/2} {cx+w/2},{cy} {cx},{cy+h/2} {cx-w/2},{cy}"/>')
    T(cx, cy, testo, "t inv" if uomo else "t"); return dict(cx=cx, cy=cy, w=w, h=h)


def freccia(punti, etichetta=None, ex=0, ey=0, cls="f", anchor="start"):
    out.append(f'<polyline class="{cls}" points="{" ".join(f"{x},{y}" for x, y in punti)}" marker-end="url(#m)"/>')
    if etichetta:
        T(ex, ey, etichetta, "e", anchor)


b = lambda n: n["cy"] + n["h"] / 2
t = lambda n: n["cy"] - n["h"] / 2
r = lambda n: n["cx"] + n["w"] / 2
l = lambda n: n["cx"] - n["w"] / 2
giu = lambda a, c, et=None: freccia([(a["cx"], b(a)), (c["cx"], t(c))], et, a["cx"] + 8, b(a) + 12)

# corsie
for x0, w0, tit, sub in ((8, 192, "PERSONA", "Daniele"), (208, 432, "ASMILE SU #001", "un processo: vede e decide"),
                         (648, 212, "ATTUATORI E SICUREZZA", "processi di bordo"), (868, 224, "MAC · IL MAESTRO", "allena e aggiorna")):
    out.append(f'<rect class="corsia" x="{x0}" y="8" width="{w0}" height="{H-16}" rx="10"/>')
    T(x0 + w0 / 2, 30, tit, "h"); T(x0 + w0 / 2, 47, sub, "e")

# --- avvio
P1 = box(PX, 100, "Interruttore ON", "uomo", w=160)
B0 = box(BX, 100, "master_switch:\nON avvia · OFF libera freno", w=196, h=52)
freccia([(r(P1), P1["cy"]), (l(B0), B0["cy"])])
A1 = box(AX, 100, "Due camere OV9281\nsincronizzate · 15 fps", w=210, h=52)
freccia([(l(B0), B0["cy"] + 18), (r(A1) + 0, B0["cy"] + 18)], "avvia Asmile", 548, 136, anchor="middle")
A2 = box(AX, 190, "camere: fotogramma in memoria\nsubito + video per il maestro", w=250, h=52)
giu(A1, A2)
M1 = box(MX, 190, "Video + sensori\n(Mac, TeraBox)", "store", w=190, h=52)
freccia([(r(A2), A2["cy"]), (l(M1), M1["cy"])], "dopo il giro", 760, 176, anchor="middle")
A3 = box(AX, 280, "ingresso: rettifica\n+ ritaglio 512×288", w=210, h=52)
giu(A2, A3)
B1 = box(BX, 280, "sensor_hub 50 Hz: IMU,\nruota, sterzo, GPS, freno", w=196, h=52)
R1 = box(AX + 165, 280, "ritmo: Hz\nda 5V e °C", "fine", w=96, h=52)
# depth e segmentazione in parallelo
A4 = box(AL, 380, "depth: Asmile stereo\n1,9% al metro · ogni coppia", w=200, h=52)
A5 = box(AR, 380, "segmentazione: 61 classi\n3 Hz · ombre = strada", w=196, h=52)
freccia([(AX - 40, b(A3)), (AL, t(A4))]); freccia([(AX + 40, b(A3)), (AR, t(A5))])
A6 = box(AX, 480, "guida: oggetti nel corridoio\n1,30 m fino a 15 m · fermo / contro / via", w=300, h=52)
freccia([(AL, b(A4)), (AX - 60, t(A6))]); freccia([(AR, b(A5)), (AX + 60, t(A6))])
freccia([(B1["cx"], b(B1)), (B1["cx"], A6["cy"]), (r(A6), A6["cy"])], "velocità, corridoio curvo", B1["cx"] - 8, 440, anchor="end")
A7 = box(AX, 575, "decisione + regole del maestro:\nlibero · pronto · frenata · emergenza", w=300, h=52)
giu(A6, A7)
A8 = rombo(AX, 680, "Comanda?\nfile di Daniele e\nlimiter non in ombra", w=230, h=96, uomo=True)
giu(A7, A8)
A9 = box(AL + 10, 800, "Registro di Asmile:\nogni decisione col perché", "store", w=200, h=52)
freccia([(A8["cx"] - 40, b(A8) - 18), (A9["cx"], t(A9))], "no: ombra", A9["cx"] - 70, 760, anchor="start")
# freno
B2 = box(BX, 680, "speed_limiter_v3\npadrone unico del freno", w=196, h=52)
freccia([(r(A8), A8["cy"]), (l(B2), B2["cy"])], "sì: richiesta", r(A8) + 4, A8["cy"] - 12)
freccia([(BX + 60, b(B1)), (BX + 60, t(B2))], "ruota: limite 15 km/h", BX + 66, 600)
B3 = rombo(BX, 790, "Limiter\nin ombra?", w=160, h=72)
giu(B2, B3)
B3n = box(BX + 0, 880, "Servo freno ≤ 50°\n→ pinza idraulica", w=196, h=52)
freccia([(B3["cx"], b(B3)), (B3n["cx"], t(B3n))], "no", B3["cx"] + 8, b(B3) + 12)
B3s = box(BX - 140, 880, "registra,\nnon frena", "fine", w=100, h=48)
freccia([(l(B3), B3["cy"]), (B3s["cx"], B3["cy"]), (B3s["cx"], t(B3s))], "sì (oggi)", l(B3) - 6, B3["cy"] - 12, anchor="end")
B4 = box(BX, 975, "Sterzo VESC · 60 A fase\nprofilo curva, poi strada A→B", "fare", w=196, h=52)
freccia([(r(A7), A7["cy"] + 10), (630, A7["cy"] + 10), (630, B4["cy"]), (l(B4), B4["cy"])], "da costruire", 624, 940, cls="f trat", anchor="end")
B5 = box(BX, 1070, "Watchdog indipendente\n(ESP32) · visione persa\n→ passo d'uomo", "stop", w=196, h=64)
P2 = box(PX, 975, "Mani sul manubrio:\nriprende sempre", "uomo", w=160, h=52)
P3 = box(PX, 1070, "Interruttore OFF:\nfreno libero, tutto chiuso", "uomo", w=170, h=52)
freccia([(r(P3), P3["cy"]), (l(B5) - 4, P3["cy"])], None)
# --- il maestro e gli aggiornamenti
M2 = box(MX, 290, "Maestro: SAM 3, stereo\ntarata col metro, perché\ndelle frenate di Daniele", w=200, h=66)
giu(M1, M2)
M3 = box(MX, 390, "Allena Asmile:\ndepth, segmentazione", w=190, h=52)
giu(M2, M3)
M4 = rombo(MX, 495, "Esame del metro\n+ confronto con\nDaniele: passa?", w=200, h=96)
giu(M3, M4)
freccia([(l(M4) + 16, M4["cy"] - 14), (884, M4["cy"] - 14), (884, M3["cy"]), (l(M3), M3["cy"])], "no", 890, 450, cls="f trat")
M5 = box(MX, 610, "Hugging Face privato +\nmanifesto dei pacchetti", "store", w=200, h=52)
freccia([(M4["cx"], b(M4)), (M5["cx"], t(M5))], "sì", M4["cx"] + 8, b(M4) + 12)
P4 = rombo(PX, 720, "Daniele:\nvai?", w=150, h=72, uomo=True)
freccia([(M5["cx"], b(M5)), (M5["cx"], 720), (r(P4) + 4, 720)], "chiede il vai", 760, 708, anchor="middle")
M6 = box(MX, 820, "Deploy dal Mac: controlli\nsicurezza, md5, copia .bak", w=200, h=52)
freccia([(P4["cx"], b(P4)), (P4["cx"], 820), (l(M6), 820)], "sì", P4["cx"] + 8, 800)
M7 = box(MX, 920, "OTA firmato A/B: firma\nall'armo, rollback da solo", "fare", w=200, h=52)
giu(M6, M7)
A10 = box(AX + 60, 920, "Pacchetti a versione\n(root in sola lettura)", "store", w=210, h=52)
freccia([(l(M6), M6["cy"] + 14), (r(A10), A10["cy"] - 10)], "installa", 760, 868, anchor="middle")
freccia([(A10["cx"], t(A10)), (A10["cx"], b(A8) + 20)], cls="f trat")
M8 = box(MX, 1020, "Ogni giro migliora Asmile\n(nuovi video → maestro)", "fine", w=200, h=52)
freccia([(M8["cx"] + 100, M8["cy"]), (1084, M8["cy"]), (1084, M1["cy"]), (r(M1), M1["cy"])], cls="f trat")
freccia([(M7["cx"], b(M7)), (M8["cx"], t(M8))])

svg = (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Schema logico di Asmile: persona, Asmile di bordo, attuatori, maestro">'
       '<defs><marker id="m" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
       '<path d="M0,0 L10,5 L0,10 z" class="punta"/></marker></defs>' + "".join(out) + "</svg>")

CHI = [("Accendere, spegnere, riprendere il manubrio", "Daniele", "Interruttore e mani: vincono su tutto, sempre."),
       ("Cosa c'è davanti e a che distanza", "Asmile (depth + segmentazione)", "Due camere, esame del metro 1,9%."),
       ("Frenare o no, e quanto", "Asmile propone, il limiter esegue", "Oggi in ombra: registra, non frena."),
       ("Limite 15 km/h", "speed_limiter_v3", "Encoder della ruota, padrone unico del servo freno."),
       ("Dare il comando ad Asmile", "Daniele", "Solo con il suo file e il limiter fuori dall'ombra."),
       ("Quale versione gira a bordo", "Daniele dice vai, il Mac installa", "Manifesto dei pacchetti, copia .bak, rollback."),
       ("Se una versione nuova è buona", "Esame del metro + confronto con Daniele", "Se non passa non si pubblica.")]
FARE = [("Si sta migliorando", ["Asmile depth: più dati da tutti i giri, fascia 10-15 m sotto il 3%",
                                "Decisione: niente emergenze per persone e cose ferme di lato",
                                "Asmile a bordo: prova con le camere vere, carico e ms sul Pi"]),
        ("Da costruire", ["Sterzo dentro Asmile: curva di piazza Salis, poi strada da A a B",
                          "OTA firmato A/B con rollback da solo e firma controllata all'armo",
                          "Watchdog indipendente su ESP32, rete spenta in guida",
                          "Freno e sensori dentro l'architettura di Asmile come pacchetti"]),
        ("Hardware", ["Riduzione 1:20 e AS5047P per lo sterzo (coppia, niente scatti)",
                      "ESP32 guardiano non riflashabile dal Pi",
                      "Trigger hardware FSIN per le camere (oggi sync software 0,02 ms)"])]

righe = "".join(f"<tr><td>{html.escape(a)}</td><td><b>{html.escape(c)}</b></td><td>{html.escape(n)}</td></tr>" for a, c, n in CHI)
fare = "".join(f'<div class="col"><h2>{html.escape(tit)}</h2><ul>' + "".join(f"<li>{html.escape(x)}</li>" for x in v) + "</ul></div>"
               for tit, v in FARE)
pagina = f'''<title>Schema logico Asmile</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;600;700&display=swap">
<style>
/* stesso sistema dello schema GROMA (capomastro): corsie, rombo nero = decide una Persona */
:root {{ --bg:#f6f7f8; --ink:#1b1f24; --tenue:#5b6470; --linea:#59616b; --pan:#ffffff; --corsia:#eef0f2;
        --store:#e3f0ea; --store-b:#2f7d5b; --stop:#fbe4e1; --stop-b:#b3402f; --fine:#f1f2f4; --fare:#fbefd9; --fare-b:#9a5b00; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#101317; --ink:#e6e9ed; --tenue:#9aa3ad; --linea:#8d96a1;
        --pan:#1b2027; --corsia:#151a20; --store:#16291f; --store-b:#5fbf93; --stop:#33191a; --stop-b:#f08a7a; --fine:#1d2229;
        --fare:#33270f; --fare-b:#f0b45a; color-scheme:dark; }} }}
:root[data-theme="dark"] {{ --bg:#101317; --ink:#e6e9ed; --tenue:#9aa3ad; --linea:#8d96a1; --pan:#1b2027; --corsia:#151a20;
        --store:#16291f; --store-b:#5fbf93; --stop:#33191a; --stop-b:#f08a7a; --fine:#1d2229; --fare:#33270f; --fare-b:#f0b45a; color-scheme:dark; }}
body {{ background:var(--bg); color:var(--ink); font:15px/1.5 "IBM Plex Sans","Helvetica Neue",Arial,sans-serif; }}
main {{ max-width:1120px; margin:0 auto; padding-block:24px 48px; padding-left:max(16px, env(safe-area-inset-left, 0px));
        padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
h1 {{ font-size:24px; margin:0 0 4px; text-wrap:balance; }} .sub {{ color:var(--tenue); margin:0 0 12px; max-width:70ch; }}
h2 {{ font-size:15px; margin:0 0 8px; text-transform:uppercase; letter-spacing:.5px; }}
.leg {{ display:flex; flex-wrap:wrap; gap:14px; font-size:13px; margin-bottom:14px; }}
.leg i {{ display:inline-block; width:22px; height:14px; border-radius:3px; vertical-align:-2px; margin-right:5px; border:1.5px solid var(--linea); }}
.schema {{ overflow-x:auto; }} svg {{ width:100%; min-width:760px; height:auto; display:block; }}
.corsia {{ fill:var(--corsia); }} .proc {{ fill:var(--pan); stroke:var(--linea); stroke-width:1.5; }}
.uomo {{ fill:var(--ink); stroke:var(--ink); }} .store {{ fill:var(--store); stroke:var(--store-b); stroke-width:1.6; }}
.stop {{ fill:var(--stop); stroke:var(--stop-b); stroke-width:1.5; }} .fine {{ fill:var(--fine); stroke:var(--linea); stroke-width:1; stroke-dasharray:3 3; }}
.fare {{ fill:var(--fare); stroke:var(--fare-b); stroke-width:1.5; stroke-dasharray:6 4; }}
.rombo {{ fill:var(--pan); stroke:var(--linea); stroke-width:1.5; }} .rombo.uomo {{ fill:var(--ink); }}
.t {{ fill:var(--ink); font-size:13px; }} .t.inv {{ fill:var(--bg); font-weight:600; }}
.h {{ fill:var(--ink); font-size:13px; font-weight:700; letter-spacing:.6px; }} .e {{ fill:var(--tenue); font-size:12px; }}
.f {{ fill:none; stroke:var(--linea); stroke-width:1.5; }} .f.trat {{ stroke-dasharray:6 4; }} .punta {{ fill:var(--linea); }}
section {{ margin-top:28px; }} .tab {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; background:var(--pan); font-size:14px; }}
th, td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--corsia); vertical-align:top; }}
th {{ font-size:12px; text-transform:uppercase; letter-spacing:.5px; color:var(--tenue); }}
.cols {{ display:grid; grid-template-columns:repeat(3, minmax(0, 1fr)); gap:16px; }}
.col {{ background:var(--pan); border:1px solid var(--corsia); border-radius:8px; padding:14px; min-width:0; }}
.col ul {{ margin:0; padding-left:18px; }} .col li {{ margin:0 0 6px; font-size:14px; }}
@media (max-width:760px) {{ .cols {{ grid-template-columns:1fr; }} }}
</style>
<main>
<h1>Schema logico di Asmile</h1>
<p class="sub">Asmile, la guida autonoma che democratizza la libertà di movimento. A sinistra chi decide, al centro il software di bordo
(un processo a pacchetti), a destra freno, sterzo e sicurezza, in fondo a destra il maestro che allena e aggiorna. Tratteggio = anello
che si richiude o pezzo da costruire.</p>
<div class="leg"><span><i style="background:var(--ink)"></i>decide una Persona</span><span><i style="background:var(--pan)"></i>processo (fatto)</span>
<span><i style="background:var(--store);border-color:var(--store-b)"></i>registro o archivio</span><span><i style="background:var(--stop);border-color:var(--stop-b)"></i>sicurezza</span>
<span><i style="background:var(--fare);border-color:var(--fare-b);border-style:dashed"></i>da costruire</span><span><i style="background:var(--fine);border-style:dashed"></i>esito o stato</span></div>
<div class="schema">{svg}</div>
<section><h2>Chi decide cosa</h2><div class="tab"><table><thead><tr><th>Decisione</th><th>Chi</th><th>Come</th></tr></thead><tbody>{righe}</tbody></table></div></section>
<section class="cols">{fare}</section>
</main>'''
open(sys.argv[1], "w").write(pagina)
