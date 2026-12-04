#!/usr/bin/env python3
"""pagina_casi.py — TUTTI i casi dubbi aperti del maestro su una pagina locale cliccabile (Daniele 30/11: "dammi la
possibilita' di rispondere mentre prosegui coi lavori"). Ogni risposta: riga in decisioni_daniele.jsonl (si aggiunge e
basta, l'ultima riga per caso vince, come registra_decisioni.py) + caso in queue/ chiuso (status=resolved, resolution).
Uso: python3 pagina_casi.py [--porta 8766]   ->  http://localhost:8766/"""
import argparse, glob, hashlib, html, json, os, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
QDIR, REG = os.path.join(HERE, "queue"), os.path.join(HERE, "decisioni_daniele.jsonl")
ORDINE = {"ombra_freno": 0, "perche": 1, "2-verification": 2}
AZ_ORDINE = {"sterzo": 0, "corridoio": 1, "allerta": 2, "niente": 3, "freno": 4}   # 04/12: prima i casi dove il maestro propone sterzo


def maestro(c):
    """(testo della proposta, indice del bottone proposto o None, azione) del maestro sul caso, o None se non c'e'.
    Ombra: riga 'MAESTRO...' di spiega_casi_ombra.py; perche: le letture regola + VLM (senza bottone)."""
    ci = c.get("candidate_interpretations") or []
    mae = next((x for x in ci if str(x.get("reading", "")).startswith("MAESTRO")), None)
    if mae:
        r = mae["reading"]; testo = r.split(":", 1)[1].strip() if ":" in r[:40] else r
        return dict(testo=testo, proposta=mae.get("proposta"), azione=mae.get("azione"), conf=mae.get("confidence"), riga=mae)
    let = [x.get("reading", "") for x in ci if x.get("reading")]
    return dict(testo="; ".join(let), proposta=None, azione=None, conf=None, riga=None) if let else None


def nascosta(c):
    """Daniele 04/12: 1 caso su 5 la proposta resta nascosta finche' non rispondi (accordo vista/nascosta = il maestro ti
    trascina?). Scelta stabile per caso: sha1 dell'id % 5 == 0."""
    return int(hashlib.sha1(c["id"].encode()).hexdigest(), 16) % 5 == 0


def ref_img(c):
    """percorso dell'immagine del caso: alcuni casi vecchi hanno una descrizione dopo il percorso ('... .jpg (unita ...)')."""
    r = (c.get("frame_ref") or "").split(" (")[0].strip()
    return r if r and os.path.exists(os.path.join(ASM, r)) else None


def aperti():
    cs = []
    for f in glob.glob(os.path.join(QDIR, "*.json")):
        d = json.load(open(f))
        if d.get("status") == "open":
            cs.append(d)
    az = lambda c: AZ_ORDINE.get((maestro(c) or {}).get("azione"), 9)
    cs.sort(key=lambda c: (ORDINE.get(c.get("stage"), 9), az(c), c.get("session", ""), str(c.get("frame_range"))))
    return cs


def pagina():
    cs = aperti()
    o = ['<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Casi dubbi</title>'
         '<style>body{font-family:system-ui;background:#111;color:#eee;margin:16px}.c{border:1px solid #444;border-radius:8px;padding:12px;'
         'margin:14px 0;max-width:1000px}img{max-width:100%;border-radius:6px}h2{font-size:14px;color:#9cf}.s{color:#fa0}'
         'button{display:block;width:100%;text-align:left;margin:5px 0;padding:9px;border-radius:6px;border:1px solid #555;background:#222;'
         'color:#eee;font-size:15px;cursor:pointer}button:hover{background:#2d4a6a}textarea{width:100%;background:#1a1a1a;color:#eee;'
         'border:1px solid #555;border-radius:6px}.ok{color:#6d6}.m{background:#1d2a1d;border-left:4px solid #6c6;padding:8px;border-radius:4px}button.p{border:2px solid #6c6;background:#1f3a1f}</style>',
         f'<h1>Casi dubbi aperti: {len(cs)}</h1><p>Clicca la risposta (la nota e\' facoltativa). Ogni risposta va subito nel registro delle tue decisioni.</p>',
         '<p style="color:#9cf">' + html.escape(riga_accordo()) + '</p>']
    for i, c in enumerate(cs, 1):
        o.append(f'<div class=c id="c{c["id"]}"><h2>#{i} · <span class=s>{html.escape(c.get("stage", ""))}</span> · '
                 f'{html.escape(c.get("session", ""))} · fotogrammi {html.escape(str(c.get("frame_range")))}</h2>')
        clip = (c.get("contesto") or {}).get("clip")
        if clip and os.path.exists(os.path.join(ASM, clip)):          # spezzone di video della frenata (casi 'perche')
            o.append(f'<video controls muted loop playsinline preload=metadata width=100% src="/clip/{c["id"]}"></video>')
        if ref_img(c):
            o.append(f'<img loading=lazy src="/img/{c["id"]}">')
        o.append(f'<p><b>{html.escape(c.get("question", ""))}</b></p>')
        ci = c.get("candidate_interpretations") or []
        m = maestro(c); hid = bool(m) and nascosta(c)
        prop = m["proposta"] if m and not hid else None
        if hid:
            o.append('<p style="color:#fc6">🙈 Qui la proposta del maestro e\' nascosta finche\' non rispondi (1 caso su 5: misura se ti trascina).</p>')
        elif m and m["riga"] is not None:
            az = (m["azione"] or "").upper()
            o.append('<p class=m>🧑‍🏫 <b>Il maestro propone' + (f': {html.escape(az)}' if az else '') + '</b> — ' + html.escape(m["testo"])
                     + (f' <span style="color:#999">(sicuro al {int(100 * (m["conf"] or 0))}%)</span>' if m["conf"] is not None else '')
                     + '</p>')
        elif m:
            o.append('<p style="color:#999">' + html.escape(m["testo"]) + '</p>')
        altre = [x for x in ci if m and x is not m["riga"] and m["riga"] is not None and not str(x.get("reading", "")).startswith("MAESTRO")]
        if altre and not hid:
            o.append('<p style="color:#777">' + html.escape("; ".join(x.get("reading", "") for x in altre)) + '</p>')
        o.append(f'<textarea id="n{c["id"]}" rows=2 placeholder="scrivi qui (Invio = manda la nota da sola; oppure clicca una risposta, la nota va con lei)" '
                 f'onkeydown="if(event.key===\'Enter\'&&!event.shiftKey){{event.preventDefault();r(\'{c["id"]}\',0)}}"></textarea>'
                 f'<button onclick="r(\'{c["id"]}\',0)">✉️ manda solo la nota (risposta libera)</button>')
        for k, opt in enumerate(c.get("options") or [], 1):
            pr = k == prop
            o.append(f'<button {"class=p " if pr else ""}onclick="r(\'{c["id"]}\',{k})">{k}. {html.escape(str(opt))}'
                     f'{" ← proposta del maestro" if pr else ""}</button>')
        o.append('</div>')
    o.append('<script>function r(id,k){fetch("/risposta",{method:"POST",body:new URLSearchParams({id:id,k:k,'
             'nota:document.getElementById("n"+id).value})}).then(x=>x.text().then(t=>{if(!x.ok)throw t;document.getElementById("c"+id).innerHTML='
             '"<p class=ok>registrato: "+t+"</p>"})).catch(e=>alert("NON registrato: "+e))}</script>')
    return "\n".join(o)


def registra(cid, k, nota):
    f = os.path.join(QDIR, cid + ".json")
    d = json.load(open(f))
    if k == 0:
        if not nota.strip():
            raise ValueError("nota vuota")
        opt = "risposta libera"
    else:
        opt = (d.get("options") or [])[k - 1]
    c = d.get("contesto") or {}
    m = maestro(d)
    # 04/12 Daniele: proposta vista o nascosta, e accordo fra la tua risposta e la proposta (solo se c'e' un bottone proposto)
    prova = dict(proposta_nascosta=bool(m) and nascosta(d), proposta_maestro=(m or {}).get("proposta"),
                 azione_maestro=(m or {}).get("azione"),
                 accordo=(k == m["proposta"]) if m and m.get("proposta") and k else None)
    riga = dict(quando=time.strftime("%Y-%m-%dT%H:%M:%S"), unita=c.get("unita", "asmile-001"), sessione=d.get("session"),
                frenata=c.get("frenata"), caso_id=cid, stage=d.get("stage"), domanda=d.get("question"), motivo=opt, bottone=k,
                nota=nota, uso=c.get("uso", "maestro_perche+freno_come"), fonte="pagina_casi.py", **prova)
    with open(REG, "a") as r:
        r.write(json.dumps(riga, ensure_ascii=False) + "\n")
    d["status"], d["resolution"] = "resolved", dict(scelta=opt, bottone=k, nota=nota, quando=riga["quando"], fonte="pagina_casi.py", **prova)
    tmp = f + ".tmp"
    json.dump(d, open(tmp, "w"), indent=1, ensure_ascii=False); os.replace(tmp, f)
    if prova["proposta_nascosta"]:          # dopo la risposta si vede cosa avrebbe proposto
        k_m = m.get("proposta"); acc = "d'accordo" if prova["accordo"] else "diverso"
        return (opt + f" — il maestro avrebbe proposto: {(m.get('azione') or '').upper()} {m['testo']}"
                + (f" (bottone {k_m}: {acc})" if k_m else ""))
    return opt


def riga_accordo():
    import accordo_proposte
    return accordo_proposte.riassunto()


class H(BaseHTTPRequestHandler):
    def _out(self, code, body, ctype="text/html; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/clip/"):
            d = json.load(open(os.path.join(QDIR, os.path.basename(self.path) + ".json")))
            b = open(os.path.join(ASM, d["contesto"]["clip"]), "rb").read()
            rg = self.headers.get("Range")                       # Chrome chiede pezzi (Range) per far scorrere il video
            if rg and rg.startswith("bytes="):
                a, _, z = rg[6:].partition("-")
                a = int(a or 0); z = int(z) if z else len(b) - 1
                self.send_response(206); self.send_header("Content-Type", "video/mp4"); self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {a}-{z}/{len(b)}"); self.send_header("Content-Length", str(z - a + 1))
                self.end_headers(); self.wfile.write(b[a:z + 1]); return
            return self._out(200, b, "video/mp4")
        if self.path.startswith("/img/"):
            cid = os.path.basename(self.path)
            d = json.load(open(os.path.join(QDIR, cid + ".json")))
            return self._out(200, open(os.path.join(ASM, ref_img(d)), "rb").read(), "image/jpeg")
        self._out(200, pagina())

    def do_POST(self):
        q = parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
        try:
            self._out(200, html.escape(registra(os.path.basename(q["id"][0]), int(q["k"][0]), q.get("nota", [""])[0])))
        except Exception as e:
            self._out(400, "errore: %s" % e)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--porta", type=int, default=8766); a = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", a.porta), H).serve_forever()
