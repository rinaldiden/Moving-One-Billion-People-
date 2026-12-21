#!/usr/bin/env python3
"""dubbi_fermate.py — fermate a zero col freno di Asmile divise per CLASSE, due video per classe (Daniele 21/12 ~22:30: «non scegli
niente ora. mi apri lista dei casi suddivisi per classi con due spezzoni di video e da lì vediamo come comportarci con il freno. stop,
macchine, semaforo, muro o altro»). Dati: fermate_a_zero.json (fermate_a_zero.py). Pagina: http://localhost:8765/casi/session_20261221_100308/fermate.html
(risposte id 3000201+). Per classe: quante, ostacolo ancora davanti, quando riparte Daniele, quante volte Asmile rifrena alla ripartenza.
"""
import html, json, os, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dubbi_v1212 import OUT, clip, LOGS, GIRI_DAL  # noqa: E402

QUI = os.path.dirname(os.path.abspath(__file__))
FISSI = {"alberi", "paletto", "ostacolo (non auto: forma)", "ostacolo", "edifici", "porta", "fioriera", "griglia", "cancello", "ringhiera"}
NOMI = {"muri": "Muri", "veicolo": "Macchine e veicoli", "persona": "Persone", "bici": "Bici", "stop": "Stop",
        "animale": "Animali", "fissi": "Altri ostacoli fissi (alberi, paletti, porte, fioriere, cancelli…)"}
OPZ = ["rilascia subito: riparto io, anche se l'ostacolo è ancora lì",
       "tieni il freno finché l'ostacolo non si sposta",
       "rilascia, e alla ripartenza vai piano: rifrena solo se serve davvero",
       "dipende: scrivo nella nota"]


def classe(f):
    c = f.get("causa") or {}
    if (c.get("regola") or "").startswith("L") or "STOP" in (c.get("motivo") or ""):
        return "stop"
    k = (c.get("ogg") or {}).get("classe") or "?"
    return "fissi" if k in FISSI else k


def ha_video(s):
    return os.path.exists(os.path.join(LOGS, f"{s}_right.h264")) and os.path.exists(os.path.join(LOGS, s, "frames_right.csv"))


def main():
    F = [f for f in json.load(open(os.path.join(QUI, "fermate_a_zero.json")))["fermate"] if f.get("asmile_frena")]
    per = {}
    for f in F:
        per.setdefault(classe(f), []).append(f)
    sez = []
    for i, (k, casi) in enumerate(sorted(per.items(), key=lambda kv: -len(kv[1]))):
        idn = 3000201 + i
        davanti = sum(1 for f in casi if ((f.get("dopo") or {}).get("stesso") or 0) >= 0.5)
        rip = [f["aspetta_s"] for f in casi if f.get("ripartito") and f.get("aspetta_s") is not None and f["aspetta_s"] < 120]
        rif = sum(1 for f in casi if f.get("rifrena"))
        # due esempi con il video sul Mac: uno in cui Asmile rifrena alla ripartenza, uno in cui no (se ci sono)
        # solo giri della versione in prova (dubbi_v1212.GIRI_DAL): niente video vecchi (Daniele 21/12)
        con = [f for f in casi if ha_video(f["sess"]) and f["sess"].split("_")[1] >= GIRI_DAL]
        es = ([x for x in con if x.get("rifrena")][:1] + [x for x in con if not x.get("rifrena")][:1]) or con[:2]
        if len(es) < 2:
            es = con[:2]
        if not es:
            sez.append(f'<section><h2>{html.escape(NOMI.get(k, k))}</h2><p class="a">{len(casi)} fermate dal 14/12, nessuna nei giri di oggi: niente video.</p></section>')
            continue
        vid = ""
        for j, f in enumerate(es):
            s = f["s_video"]; da, a = max(0, int(s) - 6), int(s) + 9
            mot = (f.get("causa") or {}).get("motivo") or ""
            rf = f.get("rifrena")
            dopo = (f"poi Asmile ri-frena dopo {rf['dopo_s']:.1f} s ({rf.get('regola')}: {rf.get('motivo', '')[:60]})" if rf else "poi non ri-frena")
            vid += (f'<video src="{clip(f["sess"], da, a, f"fermata_{idn}_{j}.mp4")}" controls playsinline preload="metadata"></video>'
                    f'<p class="a">giro {html.escape(f.get("giro", ""))}, fermata a {s:.0f} s (video da {da} a {a} s). Asmile: «{html.escape(mot[:110])}»; {html.escape(dopo)}.</p>')
        stat = (f"{len(casi)} fermate a zero col freno di Asmile dal 14/12. Ostacolo ancora davanti dopo la fermata: {davanti}. "
                f"Tu riparti dopo {statistics.median(rip):.1f} s (mediana). " if rip else f"{len(casi)} fermate. ") + \
               f"Alla ripartenza Asmile ri-frena {rif} volte."
        opz = "".join(f'<label><input type="radio" name="r{idn}" value="{html.escape(o)}"> {html.escape(o)}</label>' for o in OPZ)
        sez.append(f'<section data-id="{idn}"><h2>{html.escape(NOMI.get(k, k))}</h2><p class="a">{html.escape(stat)}</p>{vid}'
                   f'<p class="q">Dopo una fermata per questa classe, come deve fare il freno?</p><div class="o">{opz}</div>'
                   f'<textarea placeholder="nota (si salva da sola)"></textarea><span class="s"></span></section>')
    base = open(os.path.join(OUT, "index.html")).read()
    pagina = (base.split("<h1>")[0].replace("<title>Dubbi guida v1.2.12</title>", "<title>Fermate per classe</title>")
              + "<h1>Fermate a zero, per classe</h1><p>IN SOSPESO (D068 bis). Numeri: tutte le fermate dal 14/12; video: solo giri di oggi. Due video per classe: "
                "da lì decidiamo come comportarsi dopo la fermata. Semafori: nessuna fermata (Asmile oggi non li riconosce). "
                "Ogni risposta e ogni nota si salvano da sole.</p>" + "".join(sez) + base[base.index("<script>"):])
    open(os.path.join(OUT, "fermate.html"), "w").write(pagina)
    print("pagina:", os.path.join(OUT, "fermate.html"), {k: len(v) for k, v in per.items()})


if __name__ == "__main__":
    main()
