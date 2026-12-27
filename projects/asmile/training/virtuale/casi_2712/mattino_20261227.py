#!/usr/bin/env python3
"""mattino_20261227.py — PAGINA DEL MATTINO per Daniele (27/12/2026), servita da training/set_manovre/pagina_risposte.py su
http://localhost:8765/casi/mattino_20261227/

Cosa fa: copia le clip gia' fatte (v1320_dubbi_giro, session_20261227_162138, session_20261227_171213) DENTRO la cartella
asmile-loggers/_clip_casi_001/mattino_20261227/ (niente sottocartelle: il server le rifiuta) e scrive index.html.
Le domande (max 5) hanno id 27131-27135 e si salvano da sole (POST /casi/mattino_20261227/risposta).
I testi sono scritti qui a mano a partire da agents/casi/E2*.md, agents/rapporti/proposta_prossima_versione.md,
.collegio/DECISION_LOG.md (D110) e agents/errori/registro_errori.jsonl; il controllo `controlla()` legge il registro errori e
FALLISCE se uno stato scritto qui non e' quello del registro (cosi' la pagina non inventa stati).
Niente tocca il Pi, il freno o lo sterzo. Dati e video restano locali (mai su git).

Uso: python3 training/virtuale/casi_2712/mattino_20261227.py        (rifa' la pagina; --senza-controllo per saltare il registro)
"""
import html, json, os, shutil, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASMILE = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
CLIP = os.path.join(ASMILE, "asmile-loggers", "_clip_casi_001")
DEST = os.path.join(CLIP, "mattino_20261227")
REG = os.path.join(ASMILE, "agents", "errori", "registro_errori.jsonl")
PAGINA = "mattino_20261227"

# (cartella, file) -> nome dentro la pagina
COPIE = {
    "e256_paletto.mp4": ("session_20261227_162138", "ep_27228.mp4"),
    "e256_paletto.jpg": ("session_20261227_162138", "ep_27228.jpg"),
    "veicolo_sx.mp4": ("v1320_dubbi_giro", "g1.mp4"),
    "veicolo_sx.jpg": ("v1320_dubbi_giro", "g1.jpg"),
    "emerg_a.mp4": ("v1320_dubbi_giro", "g2a.mp4"),
    "emerg_a.jpg": ("v1320_dubbi_giro", "g2a.jpg"),
    "emerg_b.mp4": ("v1320_dubbi_giro", "g2b.mp4"),
    "emerg_b.jpg": ("v1320_dubbi_giro", "g2b.jpg"),
    "e257_auto.mp4": ("session_20261227_171213", "ep_27360.mp4"),
    "e257_auto.jpg": ("session_20261227_171213", "ep_27360.jpg"),
    "pausa_287.mp4": ("session_20261227_162138", "ep_27256.mp4"),
    "pausa_287.jpg": ("session_20261227_162138", "ep_27256.jpg"),
}

# stato che la pagina scrive per ogni caso: (comparto, stato nel registro errori, riga semplice)
CASI = [
    ("E235", "8", "aperto", "Sterzo: i 5 bip «verso sbagliato» e la corsa a 35 A erano il manubrio tenuto contro il motore (mano o ruota), non il motore al contrario.", "caso_E235.html"),
    ("E236", "7", "aperto", "Regole: 2 emergenze su 4 («muri/porta nel corridoio curvo») su cose che la bici ha poi superato. Daniele: «stava uscendo dal corridoio». Nessuna riparazione ancora.", "caso_E236.html"),
    ("E237", "deploy", "chiuso", "Il riassunto del giro leggeva i sensori dell'avvio prima (data finta). Riparato e con test.", None),
    ("E240", "7", "aperto", "Regola CC: stringe curve già a 15-31 gradi con un ostacolo di lato. Il confronto in ampere che hai chiesto è nel caso.", "caso_E240.html"),
    ("E241", "3", "aperto", "Muri a destra visti meno che a sinistra (circa un terzo in meno, da vicino), in tutti i giri. Primo tentativo di riparazione NON passato (peggiorava 3 frenate vere): codice tolto. Serve la misura col metro (vedi «Cose da fare con le mani»).", "caso_E241.html"),
    ("E242", "8", "aperto", "Sterzo: una correzione chiesta nella pausa di 0,5 s dopo una corsa spariva senza lasciare traccia. Riparata solo nel registro: ora lascia la riga «pausa». PRONTO DA FIRMARE.", "caso_E242.html"),
    ("E244", "8", "aperto", "Sterzo spento per errore 59 s (giro 17:12): il motore era giudicato guasto da un solo campione. Riparata (tentativo 3), i due critici PASSANO. PRONTO DA FIRMARE.", "caso_E244.html"),
    ("E245", "deploy", "aperto", "Il riassunto del giro leggeva solo la prima ora dei sensori (il file ruota ogni ora): strumento del Mac, non tocca la bici. Aperto.", None),
    ("E265", "5", "aperto", "Filtri (gravità alta): VETO sulla regola «mai scartare una manovra di Daniele»: 7 manovre vere scartate dai filtri. Aperto, non riparato.", None),
    ("E256", "4", "aperto", "Tracce: un paletto sul percorso, visto a 6,4 m, poi la traccia si perde e nessuna frenata. Aperto (domanda 1 qui sotto).", None),
    ("E257", "8", "aperto", "Freno: morde davvero solo a 35-40 gradi, la precarica sta a 20-25. Auto ferma al centro di notte frenata tardi, fermo a 1,6-2 m (non un quasi-contatto). Aspetta una decisione (domanda 2).", None),
    ("E259", "4", "aperto", "Tracce: legato a E256 (stesso paletto: la lista si svuota e riparte con id nuovi, tutti scartati). Aperto.", None),
    ("E230", "8", "aperto", "Freno: tetto del freno a 0 per «IMU morta» con la bici FERMA mentre Asmile chiede frenata (giro 26/12). Aperto.", None),
    ("E258", "6", "aperto", "Corridoio: giusto fino a ~3 m, a 5 m sbaglia di oltre mezzo metro un campione su 4 (23-30 %). Il critico del caso ha detto PASSA dopo un veto.", None),
]


def controlla():
    """Ogni stato scritto sopra deve coincidere con `errori.py aperti` (sola lettura, NON `errori.py stato`, che scrive).
    «aperto» = l'id e' fra gli aperti; «chiuso» = l'id NON c'e' ed e' nel registro. Fallisce se no."""
    import re, subprocess
    out = subprocess.run([sys.executable, os.path.join(ASMILE, "agents", "errori.py"), "aperti"], capture_output=True,
                         text=True, stdin=subprocess.DEVNULL, timeout=60).stdout
    aperti = set(re.findall(r"^(E\d+) \[", out, re.M))
    nel_reg = set(re.findall(r'"id": "(E\d+)"', open(REG).read()))
    sbagli = [(i, st) for i, _c, st, _t, _l in CASI
              if (st == "aperto" and i not in aperti) or (st == "chiuso" and (i in aperti or i not in nel_reg))]
    if sbagli:
        raise SystemExit("STATO NON COERENTE con errori.py aperti (id, scritto): %s" % sbagli)
    # E271: ogni aperto di gravita' alta dei comparti di guida 1-8 dei giri 1.3.2 (da E235) deve stare nella pagina
    # (E265 mancava); ble/deploy/hw/metodo sono lavori a parte, non casi dei giri
    alti = set(i for i in re.findall(r"^(E\d+) \[[1-8]\|alta\|", out, re.M) if int(i[1:]) >= 235)
    mancanti = sorted(alti - set(c[0] for c in CASI))
    if mancanti:
        raise SystemExit("APERTI DI GRAVITA' ALTA FUORI DALLA PAGINA: %s" % mancanti)


E = html.escape


def domanda(n, titolo, clips, contesto, scelte, domanda_txt):
    video = "".join(f"<video src={c}.mp4 poster={c}.jpg controls preload=none playsinline></video>" for c in clips)
    rad = "".join(f"<label><input type=radio name=r{n} value='{E(s, quote=True)}'> {E(s)}</label>" for s in scelte)
    return (f"<section id=e{n}><h3>{E(titolo)}</h3>{video}<p class=ctx>{contesto}</p>"
            f"<div class=voto><b>{E(domanda_txt)}</b><br>{rad}<br>"
            f"<textarea id=n{n} placeholder='nota (si salva da sola)'></textarea><span id=s{n} class=k></span></div></section>")


def pagina():
    righe_casi = "".join(
        "<li><b>{id}</b> (comparto {c}) - <span class={cl}>{st}</span>: {t}{lnk}</li>".format(
            id=i, c=c, st=("chiuso" if st == "chiuso" else "aperto"), cl=("ok" if st == "chiuso" else "ap"), t=E(t),
            lnk=(f" <a href='/casi/{'session_20261227_171213' if i == 'E244' else 'session_20261227_162138'}/{l}'>caso</a>" if l else ""))
        for i, c, st, t, l in CASI)
    q = []
    q.append(domanda(27131, "1 - Un paletto sul percorso: quando deve frenare Asmile? (giro 16:21, 151 s)", ["e256_paletto"],
        "Caso E256. A 6,4 m Asmile vede un paletto nero a circa 0,7 m dal centro, la bici curva a destra, e per lui è «libero»: nessuna frenata. "
        "Il paletto è ben visibile (non è il buio). Nella clip la bici lo passa a circa mezzo metro (a occhio, NON misurato). "
        "La tua regola del 14/12 dice «paletto davanti = frenare sempre»: qui serve dire cosa vuol dire «davanti».",
        ["Frena (dolce) se il paletto sta dentro la larghezza della bici (circa 0,55 m per lato dal centro)",
         "Frena (dolce) se sta entro 1 m dal centro, anche se la curva lo allontana",
         "Frena solo se il percorso vero della bici ci va contro",
         "Non so"],
        "Dove deve stare il paletto perché Asmile freni?"))
    q.append(domanda(27132, "2 - Il freno morde solo a 35-40 gradi: come lo tariamo? (giro 17:12, auto ferma, 303 s)", ["e257_auto"],
        "Caso E257. Misurato su 4 giorni: fino a 25 gradi il freno non frena, da 25 a 35 poco, il freno serio comincia a 35-40 gradi. "
        "La precarica oggi sta a 20 gradi apposta per non strisciare. Perdiamo circa 0,6 s a ogni frenata di Asmile. "
        "Nella clip (di notte) l'auto ferma al centro viene vista tardi e la bici si ferma a 1,6-2 m dal paraurti (a occhio). "
        "Qui NON si prova e NON si cambia niente: scegli solo la strada da studiare. Qualsiasi cambio al freno resta sotto i 50 gradi e va firmato da te.",
        ["Studiate di alzare la precarica (attesa più vicina al morso, anche se le pastiglie sfiorano)",
         "Lasciate la precarica a 20: se serve si sistema la meccanica (camma/pastiglie) con le mani",
         "Prima la prova a passo d'uomo con il mio vai, poi decido",
         "Non so"],
        "Quale strada tenere per il freno?"))
    q.append(domanda(27133, "3 - Veicolo fermo a sinistra: frenare, spostarsi a destra, o tutte e due? (giro 17:12, 169,6 s)", ["veicolo_sx"],
        "Era la domanda 6 della pagina di prima, rimessa perché non hai risposto (e include la 4). Il veicolo è una Smart parcheggiata a sinistra, ferma. "
        "Il verde (dove la bici è andata) passa a destra a pochi decimetri. In questo giro lo sterzo di Asmile era spento per errore (E244), "
        "quindi lo spostamento a destra non è partito: Asmile ha frenato e l'emergenza vera è scattata a 2,9 m. Qui chiediamo la REGOLA, non cosa faceva il pilota.",
        ["Solo frenare",
         "Spostarsi a destra rallentando, senza frenata forte",
         "Tutte e due: spostarsi a destra E frenare",
         "Non so"],
        "Con un'auto ferma sul bordo a pochi metri e la strada libera a destra, cosa deve fare Asmile? (Le distanze da cui far scattare la regola, per esempio 4-5 m, sono solo un'ipotesi nostra: la regola la scegli tu.)"))
    q.append(domanda(27134, "4 - Conferma di regola: un muro vero che il percorso lascia da parte (giro 17:12, 31 s e 321 s)", ["emerg_a", "emerg_b"],
        "Era la domanda 5 di prima, ora è una conferma. Hai già detto due cose: per la porta (27122) «stava uscendo dal corridoio»; per l'angolo (27123) «dovevi correggere traiettoria verso dx». "
        "Qui due volte la regola MR dà EMERGENZA: nella prima clip «muri da 4,0 a 3,0 m», nella seconda «muri a 4,1 m», nel corridoio curvo. "
        "Nelle clip il muro è vero e vicino ma il verde lo lascia da parte (la strada gira) e la frenata fatta è stata dolce. È il caso E236/E258: il corridoio giallo segue il manubrio di adesso e in curva sbaglia.",
        ["Sì, vale per ogni muro: se il percorso vero lo lascia da parte basta la frenata dolce (e correggere la traiettoria)",
         "No: con un muro così vicino in curva l'emergenza è giusta",
         "Dipende (scrivo da cosa nella nota)",
         "Non so"],
        "Hai detto così per la porta: vale per ogni muro che il percorso vero lascia da parte?"))
    q.append(domanda(27135, "5 - La pausa di 0,5 s dopo una corsa dello sterzo: la accorciamo a 0,3 s? (giro 16:21, 287 s)", ["pausa_287"],
        "Casi E242/E236. Dopo ogni corsa dello sterzo il servizio aspetta 0,5 s prima di accettarne un'altra (anti-oscillazione). "
        "In 35 giri 53 richieste sono state perse davvero in quella pausa; con 0,3 s se ne recuperano 45. Nella clip la tua correzione a destra "
        "(«dovevi correggere traiettoria verso dx») cadeva proprio nella pausa. Cambia il motore dello sterzo: sarebbe un caso a parte con prova di oscillazione e la tua firma. "
        "Qui decidi solo se vale la pena studiarlo.",
        ["Sì, studiate 0,3 s (prova di oscillazione, poi la mia firma)",
         "No, lasciate 0,5 s",
         "Un altro valore (scrivo nella nota)",
         "Non so"],
        "Studiamo la pausa a 0,3 s?"))
    domande_html = "".join(q)

    css = """body{font:16px/1.45 system-ui;margin:16px;background:#111;color:#eee;max-width:1100px}h1{font-size:24px}h2{margin-top:34px;color:#9cf;border-top:2px solid #444;padding-top:14px}
h3{color:#ffd27a}video{width:100%;max-width:900px;display:block;margin:6px 0}.k{font-size:13px;color:#aaa;margin-left:8px}a{color:#8cf}
section{border-top:1px solid #444;padding:10px 0 18px}.ctx{color:#ccc}.voto{background:#202a20;border-radius:6px;padding:10px 12px;margin-top:8px}
.voto label{display:block;margin:5px 0}textarea{width:100%;max-width:900px;height:48px;margin-top:6px;background:#111;color:#eee;border:1px solid #555;font:15px system-ui}
.fatto{outline:2px solid #3a3}.box{background:#1a2030;border-radius:6px;padding:8px 14px;margin:10px 0}.ap{color:#fb6}.ok{color:#7d7}.fir{color:#ffd27a}
li{margin:5px 0}.att{background:#2a1f1a;border-radius:6px;padding:8px 14px;margin:10px 0}@media (max-width:600px){body{margin:8px}}"""

    js = """const BASE = location.pathname.replace(/[^/]*$/, '');
function val(nome){ const x = document.querySelector('input[name='+nome+']:checked'); return x ? x.value : null; }
async function salva(n){
  const motivo = val('r'+n), nota = document.getElementById('n'+n).value;
  if(!motivo && nota === '' && !document.getElementById('e'+n).classList.contains('fatto')) return;
  const body = {frenata: n, motivo: motivo, nota: JSON.stringify({nota: nota, pagina: '%s'})};
  const r = await fetch(BASE + 'risposta', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  document.getElementById('s'+n).textContent = r.ok ? 'salvato ✓' : 'NON salvato';
  if(r.ok) document.getElementById('e'+n).classList.add('fatto'); conta();
}
const _tm = {};
document.addEventListener('change', ev => { const m = /^r(\\d+)$/.exec(ev.target.name || ''); if (m) salva(+m[1]); });
document.addEventListener('input', ev => { const m = /^n(\\d+)$/.exec(ev.target.id || ''); if (!m) return;
  clearTimeout(_tm[m[1]]); document.getElementById('s'+m[1]).textContent = '...'; _tm[m[1]] = setTimeout(() => salva(+m[1]), 1200); });
function conta(){ document.getElementById('cont').textContent = document.querySelectorAll('section.fatto').length + ' risposte su ' + document.querySelectorAll('section[id^=e]').length; }
(async () => {
  try { const R = await (await fetch(BASE + 'risposte')).json();
    for (const [k0, x] of Object.entries(R)) { const n = +k0; const sec = document.getElementById('e'+n); if(!sec) continue;
      sec.classList.add('fatto'); document.getElementById('s'+n).textContent = 'già salvato ✓';
      for (const i of sec.querySelectorAll('input[name=r'+n+']')) if (i.value === x.motivo) i.checked = true;
      try { const k = JSON.parse(x.nota||'{}'); if(k.nota) document.getElementById('n'+n).value = k.nota; } catch(e){} }
  } catch(e) {}
  conta(); })();""" % PAGINA

    mani = """
<ol>
<li><b>Misura col metro: dove stanno le due camere rispetto al centro della bici</b> (caso E241). <i>Perché:</i> oggi Asmile suppone la coppia centrata (metà della distanza fra le camere, 9,8 cm): non è mai stato misurato. È quello che blocca la riparazione dei muri a destra. <i>Come:</i> bici ferma; metro dal centro del telaio/manubrio al centro di ogni obiettivo (oppure un oggetto noto sull'asse della bici a 3 m: nella vista deve venire a zero). <i>Tempo (stima nostra):</i> 10-15 minuti. Non muove niente.</li>
<li><b>Prova del freno a passo d'uomo</b> (caso E257) - SOLO se rispondi «prima la prova» alla domanda 2. <i>Perché:</i> confermare dove il freno morde davvero (20/25/30/35/40 gradi). <i>Come:</i> la prepariamo noi, la fai tu con la bici spinta a passo d'uomo. <b>Muove il freno: io non lo muovo mai da solo; massimo 50 gradi; qui la bici NON sta ferma: spinta a passo d'uomo, tu alla bici, solo col tuo «vai», massimo 50 gradi.</b> <i>Tempo (stima nostra):</i> 30-40 minuti con te alla bici. Non la facciamo se non lo chiedi tu.</li>
<li><b>Cambiare l'IMU (MPU6050), con cavo e connettore</b> - decisione D106, <u>non adesso</u>: al prossimo intervento in cui si apre #001 per altro. <i>Perché:</i> il sensore va in blocco da solo (03/12, 24/12, 25/12, 26/12) e ferma anche la corrente del servo. Fino ad allora c'è il tampone nel software. Si ordina solo col tuo ok sul totale. <i>Tempo:</i> dentro l'intervento già previsto. In quell'occasione si decide anche se spostare il cicalino dal bus I2C (proposta, decidi tu).</li>
<li><b>Servo del freno con ritorno di posizione</b> (voce 3 della lista, «da valutare dopo»): servono 3 misure con te alla bici (coppia a 20/35/50 gradi, tempo 0-50 gradi, ritorno della camma). <b>Muovono il freno: solo col tuo «vai», da fermo, massimo 50 gradi.</b> Non urgente: stessa apertura dell'IMU.</li>
</ol>"""

    corpo = f"""<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Mattino 27/12 - Asmile</title><style>{css}</style>
<h1>Buongiorno Daniele - pagina del 27/12</h1>
<p class=k>Frasi corte. Le risposte si salvano da sole mentre scrivi: niente bottone. <b id=cont></b></p>

<h2>1 - Cosa è successo dall'ultima pagina</h2>
<p class=k>L'ultima pagina che hai visto è «giro 16:21, 3 domande» (<a href='/casi/v1320_dubbi_giro/'>v1320_dubbi_giro</a>). Hai risposto alle domande 1-3 (17:24-17:27). Le domande 4-6 (giro 17:12) sono rimaste senza risposta: sono rimesse qui sotto, domande 3 e 4.</p>
<div class=box><b>a) I giri.</b> Due giri con la 1.3.2 il 27/12, guidava tuo fratello: il primo alle 16:21 (108 episodi), il secondo alle 17:12 (90 episodi). Nel secondo lo sterzo di Asmile è rimasto spento per errore per 59 secondi (E244). Pagine episodi: <a href='/casi/session_20261227_162138/'>giro 16:21</a> - <a href='/casi/session_20261227_171213/'>giro 17:12</a>.</div>
<div class=box><b>b) I casi</b> (14 che ho letto; lo stato è quello di errori.py aperti, controllato dallo script):<ul>{righe_casi}</ul></div>
<div class=box><b>c) Pronti da firmare:</b> <span class=fir>E244</span> (giudizio del motore sterzo, versione t3) ed <span class=fir>E242</span> (riga «pausa» nel registro sterzo). Sono nell'albero <code>~/asmile_rilasci/sorgente_v133</code>. Nessuna firma è stata scritta da noi e non c'è un bottone qui.</div>

<h2>2 - La proposta della prossima versione (1.3.3)</h2>
<div class=att><b>È pronta, ma aspetta i prossimi giri come hai deciso (D110).</b> Tu hai detto: «adesso non andiamo subito alla 3.3. domani e dopo faccio qualche giro con asmile poi accorpiamo qualche uscita e vediamo qualcosa in più e poi deployamo». Quindi niente sul Pi adesso e niente firma da questa pagina.</div>
<p><b>Cosa migliora:</b></p><ul>
<li><b>E244</b>: lo sterzo non viene più spento per errore da un solo campione lento. Sul giro 17:12 28 decisioni tornano disponibili; sul giro 16:21 nessuna cambia. I due critici (attuazione e sicurezza) PASSANO sul t3.</li>
<li><b>E242</b>: una correzione di sterzo scartata nella pausa di 0,5 s ora scrive una riga «pausa». <b>La bici fa le stesse cose di prima</b>: cambia solo il registro. In 35 giri rigiocati: richieste perse senza traccia da 133 a 0; tutte le altre decisioni uguali.</li></ul>
<p><b>Cosa NON è provato:</b></p><ul>
<li>Niente è stato provato sul Pi né su strada: solo test e rigiochi sul Mac. Il costo della nuova riga è misurato sul Mac (circa 6,5 microsecondi), non sul Pi.</li>
<li>E244: se una mano o la strada spinge il manubrio verso il target di 0,25 gradi per 2 letture, il motore resta giudicato «ok» (46 casi su 64 nel test). Una corrente finta sopra 1 A o l'encoder sterzo congelato col motore che gira non sono coperti. C'è una regola nuova proposta (fermare la corsa se il motore gira e il manubrio no): non è fatta, decidi tu quando.</li></ul>
<p><b>Residui da dichiarare in firma:</b></p><ul>
<li>La correzione a destra che volevi a 286,8 s NON partirebbe neanche con la 1.3.3: la regola O2 la sostituisce con «frena» (caso E236, regole, ancora aperto).</li>
<li>Accorciare la pausa a 0,3 s recupererebbe 45 delle 53 richieste perse, ma cambia il motore: non è in questa versione (domanda 5).</li>
<li>Due test già rossi anche sulla 1.3.2 (cadenza «9 scritture», E252; aggancio al comparto 8 mancante): non sono di queste correzioni.</li>
<li>Gli strumenti del Mac (riassunto_giro.py, lati_dx_sx.py) conterebbero le righe «pausa» come ombra: caso E262, da sistemare prima di leggere i giri della 1.3.3.</li>
<li>Non ci sono ancora le riparazioni di E241 (primo tentativo non passato), E256/E259, E257, E258, E236, E240, E235, E265, E230: la 1.3.3 oggi contiene solo E244 ed E242.</li></ul>

<h2>3 - Cinque domande</h2>
<p class=k>Ogni clip va da 4 secondi prima a 2,5 dopo (il momento è al secondo 4). <span style='color:#ffdc00'>GIALLO</span> = corridoio di Asmile; <span style='color:#3f3'>VERDE</span> = dove la bici è andata davvero; <span style='color:#fa0'>ARANCIO</span> = oggetti tenuti da Asmile; grigio = scartati. Al giro guidava tuo fratello: non ti chiedo cosa volevi fare, ti chiedo cosa DEVE fare Asmile. «Non so» va benissimo.</p>
{domande_html}

<h2>4 - Cose da fare con le mani</h2>
<p class=k>La più importante prima. Tempi: stime nostre, non misurate.</p>{mani}
<script>{js}</script>"""
    return corpo


def main():
    if "--senza-controllo" not in sys.argv:
        controlla()
    os.makedirs(DEST, exist_ok=True)
    for dst, (cart, nome) in COPIE.items():
        src = os.path.join(CLIP, cart, nome)
        if not os.path.exists(src):
            raise SystemExit("manca la clip: " + src)
        shutil.copy2(src, os.path.join(DEST, dst))
    ids = [27131, 27132, 27133, 27134, 27135]
    prec = os.path.join(ASMILE, "training", "set_manovre")
    for f in os.listdir(prec):                      # gli id nuovi non devono collidere con quelli gia' usati nelle risposte
        if f.startswith("risposte_daniele_") and f.endswith(".jsonl") and "mattino" not in f:
            for riga in open(os.path.join(prec, f)):
                if any(('"frenata": %d' % i) in riga for i in ids):
                    raise SystemExit("id gia' usato in " + f)
    with open(os.path.join(DEST, "index.html"), "w") as f:
        f.write(pagina())
    print("scritta", os.path.join(DEST, "index.html"))


if __name__ == "__main__":
    main()
