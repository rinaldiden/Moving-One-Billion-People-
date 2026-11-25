"""pagina_risposte.py — pagina locale sul Mac per le risposte di Daniele alle frenate #001 del 25/11 (stessa pagina
dell'artifact, ma video serviti da qui con Range per Safari). Le risposte vanno in
training/set_manovre/risposte_daniele_frenate_001_20261125.jsonl (storico) e .csv (ultima risposta per frenata).

uso: python3 pagina_risposte.py [porta]   →  apri http://localhost:8765
"""
import csv, json, os, re, sys, time
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CLIP = os.path.join(ROOT, "asmile-loggers", "_clip_frenate_001_20261125")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "risposte_daniele_frenate_001_20261125")


def leggi():
    r = {}
    if os.path.exists(OUT + ".jsonl"):
        for riga in open(OUT + ".jsonl"):
            x = json.loads(riga)
            r.setdefault(x["frenata"], {}).update({k: v for k, v in x.items() if v is not None})
    return r


def scrivi_csv(r):
    with open(OUT + ".csv", "w", newline="") as f:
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

    def do_GET(self):
        if self.path == "/":
            self.path = "/locale.html"
        if self.path == "/risposte":
            return self._json(leggi())
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        p = self.translate_path(self.path)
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
        if self.path != "/risposta":
            return self._json({"errore": "no"}, 404)
        x = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        x = {"frenata": int(x["frenata"]), "motivo": x.get("motivo"), "nota": x.get("nota"),
             "quando": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(OUT + ".jsonl", "a") as f:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
        scrivi_csv(leggi())
        self._json({"ok": True})


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    print(f"http://localhost:{porta}  (clip: {CLIP})")
    ThreadingHTTPServer(("127.0.0.1", porta), H).serve_forever()
