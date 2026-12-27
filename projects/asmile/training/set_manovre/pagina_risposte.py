"""pagina_risposte.py — pagina locale sul Mac per le risposte di Daniele alle frenate #001 del 25/11 (stessa pagina
dell'artifact, ma video serviti da qui con Range per Safari). Le risposte vanno in
training/set_manovre/risposte_daniele_frenate_001_20261125.jsonl (storico) e .csv (ultima risposta per frenata).

Dal 26/11 serve anche i casi dubbi del maestro automatico, una sessione per volta (casi_sessione_001.py):
  /casi/                    elenco delle sessioni con casi
  /casi/<sessione>/         pagina della sessione (asmile-loggers/_clip_casi_001/<sessione>/index.html)
  POST /casi/<sessione>/risposta  -> training/set_manovre/risposte_daniele_<sessione>.jsonl + .csv (registra_decisioni.py)
La pagina del 25/11 su / resta com'era.

uso: python3 pagina_risposte.py [porta]   →  apri http://localhost:8765
"""
import csv, json, os, re, sys, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CLIP = os.path.join(ROOT, "asmile-loggers", "_clip_frenate_001_20261125")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "risposte_daniele_frenate_001_20261125")
CASI = os.path.join(ROOT, "asmile-loggers", "_clip_casi_001")
SESS_RE = re.compile(r"^/casi/(session_\d{8}_\d{6}|v\d{4}_[a-z_]+|mattino_\d{8})/(.*)$")   # 24/12: pagine di versione (v1221_frenate); 27/12: pagina del mattino


def out_sessione(sess):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), f"risposte_daniele_{sess}")


def leggi(out=None):
    out = out or OUT
    r = {}
    if os.path.exists(out + ".jsonl"):
        for riga in open(out + ".jsonl"):
            x = json.loads(riga)
            r.setdefault(x["frenata"], {}).update({k: v for k, v in x.items() if v is not None})
    return r


def scrivi_csv(r, out=None):
    with open((out or OUT) + ".csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frenata", "motivo_daniele", "nota", "quando"])
        for n in sorted(r):
            w.writerow([n, r[n].get("motivo", ""), r[n].get("nota", ""), r[n].get("quando", "")])


class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=CLIP, **k)

    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _casi(self):
        """(sessione, percorso file) per /casi/<sessione>/..., altrimenti None"""
        m = SESS_RE.match(self.path.split("?")[0])
        if not m: return None
        nome = m.group(2) or "index.html"
        if "/" in nome or nome.startswith("."): return m.group(1), None
        return m.group(1), os.path.join(CASI, m.group(1), nome)

    def do_GET(self):
        if self.path.split("?")[0] in ("/casi", "/casi/"):
            sess = sorted(d for d in os.listdir(CASI) if os.path.exists(os.path.join(CASI, d, "index.html"))) if os.path.isdir(CASI) else []
            def n_casi(s):                     # le pagine di domande fatte a mano non hanno casi.json: si elencano lo stesso
                try:
                    return f"{len(json.load(open(os.path.join(CASI, s, 'casi.json'))))} casi"
                except (OSError, ValueError):
                    return "domande"
            righe = "".join(f'<li><a href="/casi/{s}/">{s}</a> ({n_casi(s)}, '
                            f'{len(leggi(out_sessione(s)))} risposte)</li>' for s in reversed(sess))
            b = f"<!doctype html><meta charset=utf-8><title>Casi dubbi</title><h1>Casi dubbi del maestro</h1><ul>{righe or '<li>nessuno</li>'}</ul>".encode()
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
            return
        c = self._casi()
        if c and self.path.split("?")[0].endswith("/risposte"):
            return self._json(leggi(out_sessione(c[0])))
        if self.path == "/":
            self.path = "/locale.html"
        if self.path == "/risposte":
            return self._json(leggi())
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        p = self.translate_path(self.path) if not c else c[1]
        if c and (not p or not os.path.isfile(p)):
            return self._json({"errore": "non trovato"}, 404)
        if c and not m:
            with open(p, "rb") as f: data = f.read()
            self.send_response(200); self.send_header("Content-Type", self.guess_type(p))
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
            return
        if m and os.path.isfile(p):   # Safari vuole i video a pezzi
            size = os.path.getsize(p)
            a = int(m.group(1)); b = int(m.group(2)) if m.group(2) else size - 1
            b = min(b, size - 1)
            with open(p, "rb") as f:
                f.seek(a); data = f.read(b - a + 1)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(p))
            self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        return super().do_GET()

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def do_POST(self):
        c = self._casi()
        if c and self.path.split("?")[0].endswith("/risposta"):
            out = out_sessione(c[0])
        elif self.path == "/risposta":
            out = OUT
        else:
            return self._json({"errore": "no"}, 404)
        x = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        x = {"frenata": int(x["frenata"]), "motivo": x.get("motivo"), "nota": x.get("nota"),
             "quando": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(out + ".jsonl", "a") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
        scrivi_csv(leggi(out), out)
        self._json({"ok": True})


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://localhost:{porta}  (clip: {CLIP})")
    ThreadingHTTPServer(("127.0.0.1", porta), H).serve_forever()
