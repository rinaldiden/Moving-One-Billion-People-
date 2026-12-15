#!/usr/bin/env python3
"""dubbi_v1_2_7.py — (15/12) pagina dei DUBBI VERI (max 5, numeri 9950+) della prova delle regole v1.2.7 (D028) sui giri 11/12 e 14/12.
Usa le clip gia' fatte dal maestro (_clip_casi_001/<sessione>/ep_c_*.mp4); risposte che si salvano da sole (POST /casi/<sessione>/risposta)
nel registro della sessione 18:13. Uso: python3 training/virtuale/dubbi_v1_2_7.py
"""
import html, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
P = os.path.join(ASM, "asmile-loggers", "_clip_casi_001", "session_20261214_181315")
from dubbi_giro_1412c import JS as _JS          # noqa: E402

SI_NO = ["giusta l'emergenza", "bastava frenare dolce / rallentare", "niente: non c'era pericolo"]
DUBBI = [
    (9950, "../session_20261211_143045/ep_c_20109.mp4",
     "11/12 14:46:27 — in curva a 10 km/h, muri e un'auto ACCANTO al percorso curvo. La v1.2.6 frenava 'fino a fermi'; la v1.2.7 (D028.3/D028.4: "
     "il percorso curvo li lascia di lato) solo RALLENTA. Tu qui hai frenato forte (4 m/s2) e hai scritto «doveva centrare 001 nel corridoio corretto». Cosa doveva fare il freno?",
     ["rallentare va bene: il problema era la posizione (sterzo/corridoio)", "doveva frenare fino a fermi", "non ricordo"]),
    (9951, "../session_20261211_143045/ep_c_21488.mp4",
     "11/12 14:48:48 — vado a 5 km/h, due persone a 1,3-1,8 m ENTRANO da destra a 0,5-0,6 m/s. La v1.2.7 fa EMERGENZA (E4, persone che convergono vicine). Va bene?", SI_NO),
    (9952, "../session_20261214_142603/ep_c_27098.mp4",
     "14/12 14:35:06 — vado a 3,5 km/h, una bici a 1,8 m entra da sinistra a 0,6-0,7 m/s. La v1.2.7 fa EMERGENZA (E4). Va bene?", SI_NO),
    (9953, "../session_20261211_143045/ep_c_27036.mp4",
     "11/12 14:57:59 — arrivo a casa a 8 km/h, una bici a 1,8 m davanti/da sinistra. La v1.2.7 fa EMERGENZA (E4) per 0,4 s. Tu hai frenato piano (0,8 m/s2). Era da emergenza?", SI_NO),
    (9954, "../session_20261214_142603/ep_c_26002.mp4",
     "14/12 14:33:16 — muro a 5 m davanti in curva a 10 km/h. La v1.2.6 frenava subito 'fino a fermi'; la v1.2.7 (D020/D028.3) prima rallenta, poi FRENA quando vede che il "
     "muro RESTA nel corridoio curvo e si avvicina: frena 0,3 s prima di te invece di 1,2 s. Va bene cosi'?",
     ["sì, giudicare nel tempo va bene", "no, qui doveva frenare subito", "frenare subito ma piano, poi forte se resta"]),
]


def main():
    sec = []
    for n, clip, dom, opz in DUBBI:
        r = "".join(f"<label><input type=radio name=r{n} value='{html.escape(o, quote=True)}'> {html.escape(o)}</label>" for o in opz)
        sec.append(f"<section id=e{n}><h3><b class=n>{html.escape(dom)}</b></h3><video src={clip} controls preload=metadata playsinline></video>"
                   f"<div class=voto>{r}<textarea id=n{n} placeholder='se vuoi, scrivi'></textarea><span id=s{n} class=k></span></div></section>")
    h = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Dubbi v1.2.7</title><style>"
         "body{font:16px system-ui;margin:16px;background:#111;color:#eee;max-width:1300px}section{background:#1b1b1b;border-radius:8px;padding:10px 14px;margin:14px 0}"
         "section.fatto{outline:2px solid #3a3}video{width:100%;max-width:1280px}label{display:block;margin:4px 0}textarea{width:100%;height:45px;background:#111;color:#eee;"
         "border:1px solid #555}.k{color:#aaa;font-size:13px}b.n{color:#ffd27a}a{color:#ffb000}</style>"
         f"<h1>Regole v1.2.7 — solo i {len(DUBBI)} dubbi</h1><p class=k>Prova delle regole nuove (D028) sui giri 11/12 e 14/12: il resto è nel rapporto "
         "training/virtuale/v1_2_7_regole_filtri.md. Si salva da solo.</p><p><b id=cont></b></p>"
         + "".join(sec) + _JS.replace("pagina: 'dubbi_1813'", "pagina: 'dubbi_v127'"))
    out = os.path.join(P, "dubbi_v127.html")
    open(out, "w").write(h)
    print("dubbi:", len(DUBBI), "->", out)


if __name__ == "__main__":
    main()
