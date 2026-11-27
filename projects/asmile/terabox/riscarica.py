#!/usr/bin/env python3
"""Rimette sul Mac un giorno caricato su TeraBox, IDENTICO (sha256 di ogni file dal manifest), per il maestro.
I file tornano agli stessi percorsi di prima in asmile-loggers/. Pacchi scaricati uno alla volta e poi tolti.
Uso: python riscarica.py <unita> <chiave>      es. logger02 20261126   (chiave = come nel registro)
"""
import hashlib, json, sys, tarfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import impacchetta as imp
from tb import TeraBox


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    u, k = sys.argv[1:]
    r = [x for x in (json.loads(l) for l in imp.REG.read_text().splitlines() if l.strip())
         if x["unita"] == u and x["giorno"] == k and x.get("terabox")]
    if not r:
        sys.exit(f"{u} {k}: non risulta su TeraBox")
    r = r[-1]
    man = json.loads((imp.BASE / r["manifest"]).read_text())
    tb, tmp = TeraBox(), imp.OUT / "riscarico"
    tmp.mkdir(parents=True, exist_ok=True)
    pezzi = {}
    for nome in r["pacchi"]:
        loc = tmp / nome
        print("scarico", nome, flush=True)
        tb.scarica(f"{r['terabox']}/{nome}", loc)
        with tarfile.open(loc) as t:
            for m in t.getmembers():
                if ".part" in m.name.rsplit("/", 1)[-1]:
                    t.extract(m, tmp, filter="data")                           # pezzi di un file enorme: li riunisco dopo
                    pezzi[m.name] = tmp / m.name
                else:
                    t.extract(m, imp.BASE, filter="data")
        loc.unlink()
    for f in man["file"]:
        p = imp.BASE / f["percorso"]
        if "pezzi" in f:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("wb") as o:
                for x in f["pezzi"]:
                    with pezzi[x].open("rb") as q:
                        for b in iter(lambda: q.read(8 << 20), b""):
                            o.write(b)
                    pezzi[x].unlink()
        h = hashlib.sha256()
        with p.open("rb") as fh:
            for b in iter(lambda: fh.read(8 << 20), b""):
                h.update(b)
        if h.hexdigest() != f["sha256"]:
            sys.exit(f"DIVERSO: {f['percorso']}")
    print(f"{u} {k}: {len(man['file'])} file rimessi in {imp.BASE}, sha256 tutti identici")


if __name__ == "__main__":
    main()
