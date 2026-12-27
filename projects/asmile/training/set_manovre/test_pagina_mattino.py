#!/usr/bin/env python3
"""test_pagina_mattino.py — il server pagina_risposte.py serve la pagina del mattino (mattino_AAAAMMGG).
Fallisce se SESS_RE non accetta `mattino_\\d{8}`. Usa una porta libera, una cartella finta e una sessione finta
(mattino_20990101): le righe scritte si cancellano alla fine. Non tocca la pagina vera.
Uso: python3 training/set_manovre/test_pagina_mattino.py"""
import json, os, shutil, sys, tempfile, threading, urllib.request, urllib.error
from http.server import ThreadingHTTPServer

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)
import pagina_risposte as P                                   # noqa: E402

SESS = "mattino_20990101"


def main():
    tmp = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmp, SESS))
    open(os.path.join(tmp, SESS, "index.html"), "w").write("<!doctype html><title>prova</title>")
    open(os.path.join(tmp, SESS, "clip.mp4"), "wb").write(bytes(range(256)) * 4)
    P.CASI = tmp
    out = P.out_sessione(SESS)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), P.H)
    porta = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{porta}/casi/{SESS}/"
    ko = []
    try:
        def ok(nome, cond):
            print(("OK  " if cond else "KO  ") + nome)
            if not cond: ko.append(nome)
        try:
            r = urllib.request.urlopen(base)
            ok("GET index.html 200", r.status == 200 and b"prova" in r.read())
        except urllib.error.HTTPError as e:
            ok(f"GET index.html 200 (preso {e.code})", False)
        try:
            rq = urllib.request.Request(base + "clip.mp4", headers={"Range": "bytes=10-19"})
            r = urllib.request.urlopen(rq)
            d = r.read()
            ok("GET clip con Range 206 e 10 byte", r.status == 206 and d == bytes(range(10, 20)))
        except urllib.error.HTTPError as e:
            ok(f"GET clip con Range 206 (preso {e.code})", False)
        try:
            rq = urllib.request.Request(base + "risposta", data=json.dumps({"frenata": 1, "motivo": "x", "nota": "n"}).encode(),
                                        headers={"Content-Type": "application/json"})
            ok("POST /risposta 200", urllib.request.urlopen(rq).status == 200)
            ok("riga scritta in risposte_daniele_<sessione>.jsonl", os.path.exists(out + ".jsonl")
               and json.loads(open(out + ".jsonl").readline())["frenata"] == 1)
            ok("GET /risposte rilegge la risposta", json.load(urllib.request.urlopen(base + "risposte")).get("1", {}).get("motivo") == "x")
        except urllib.error.HTTPError as e:
            ok(f"POST /risposta (preso {e.code})", False)
        # niente altro di nuovo: un nome qualsiasi resta rifiutato
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{porta}/casi/mattino_abc/")
            ok("nome non valido rifiutato", False)
        except urllib.error.HTTPError:
            ok("nome non valido rifiutato", True)
    finally:
        srv.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)
        for ext in (".jsonl", ".csv"):
            if os.path.exists(out + ext): os.remove(out + ext)
    print("ESITO:", "ROSSO " + ", ".join(ko) if ko else "VERDE")
    return 1 if ko else 0


if __name__ == "__main__":
    sys.exit(main())
