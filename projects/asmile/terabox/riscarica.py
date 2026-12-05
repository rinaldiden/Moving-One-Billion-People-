#!/usr/bin/env python3
"""Rimette sul Mac un giorno caricato su TeraBox, IDENTICO (sha256 di ogni file dal manifest), per il maestro.
I file tornano agli stessi percorsi di prima in asmile-loggers/. Pacchi scaricati uno alla volta e poi tolti.
Uso: python riscarica.py <unita> <chiave> [--solo-dati]     es. logger02 20261126   (chiave = come nel registro)
     --solo-dati: rimette solo i file che non sono video (sensori, registri, metadata) e solo se mancano (04/12)
     python riscarica.py tutti-dati [unita]: --solo-dati su ogni giorno che ha dati mancanti sul Mac
     python riscarica.py sessioni <unita> <chiave> <sessione...>: solo i file di quelle sessioni (05/12)
     python riscarica.py tutti-sensori [unita]: solo sensori (_sensors/*.csv) e registri di bordo (_asmile_bordo/) mancanti,
         leggendo i pacchi IN FLUSSO e fermandosi all'ultimo file voluto (stanno all'inizio dei pacchi: 1,4 GB invece di 29 GB
         per #001; TeraBox scarica a 40-130 KB/s). Daniele 04/12: "guarda anche tutti i sensori dei giorni prima".
"""
import hashlib, json, sys, tarfile, time, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import impacchetta as imp
from tb import TeraBox


VIDEO = (".h264", ".mp4", ".mkv", ".avi", ".mjpeg")


def dati_mancanti(man):
    return [f for f in man["file"] if not f["percorso"].lower().endswith(VIDEO) and not (imp.BASE / f["percorso"]).exists()]


def sensore(p):
    return ("/_sensors/" in p and p.endswith(".csv")) or "/_asmile_bordo/" in p


def uno_flusso(u, k, man, r, voglio):
    """Scarica l'INIZIO del pacco su disco (a pezzi da 16 MB, con Range: dopo una caduta riprende dal punto, non da zero)
    e dopo ogni pezzo legge il tar.gz fin dove arriva, rimettendo i file voluti interi. Si ferma quando li ha tutti."""
    tb = TeraBox()
    sha = {f["percorso"]: f["sha256"] for f in man["file"]}
    tmp = imp.OUT / "riscarico"
    tmp.mkdir(parents=True, exist_ok=True)
    for nome in r["pacchi"]:
        resta = {f["percorso"] for f in man["file"] if f["percorso"] in voglio and nome in f["pacco"]
                 and not (imp.BASE / f["percorso"]).exists()}
        if not resta:
            continue
        remoto = f"{r['terabox']}/{nome}"
        tot = int([x for x in tb.lista(r["terabox"]) if x.get("path") == remoto][0]["size"])
        loc = tmp / (nome + ".inizio")
        print(f"{u} {k}: {nome} ({tot/1e6:.0f} MB) per {len(resta)} file", flush=True)
        cadute = 0
        while resta and cadute < 40:
            gia = loc.stat().st_size if loc.exists() else 0
            if gia < tot:
                try:
                    url = tb._ok(tb.s.get("https://www.terabox.com/api/filemetas", params=dict(
                        tb.q, target=json.dumps([remoto]), dlink="1"), timeout=60), "filemetas")["info"][0]["dlink"]
                    fino = min(tot, gia + (16 << 20)) - 1
                    with tb.s.get(url, stream=True, timeout=120, headers={"Range": f"bytes={gia}-{fino}"}) as resp:
                        resp.raise_for_status()
                        if gia and resp.status_code != 206:
                            raise RuntimeError("il server non riprende (niente 206)")
                        with open(loc, "ab") as o:
                            for b_ in resp.iter_content(1 << 20):
                                o.write(b_)
                except Exception as e:
                    cadute += 1
                    print(f"  caduta a {gia/1e6:.0f} MB ({e.__class__.__name__}), riprendo", flush=True)
                    time.sleep(10)
                    continue
            # leggo il tar fin dove arriva il pezzo scaricato
            try:
                with tarfile.open(loc, mode="r|gz") as t:
                    for m in t:
                        if m.name in resta and not (imp.BASE / m.name).exists():
                            dst = imp.BASE / m.name
                            tmpf = dst.with_name(dst.name + ".riscarico")
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            h = hashlib.sha256()
                            with t.extractfile(m) as src, tmpf.open("wb") as o:
                                for b_ in iter(lambda: src.read(8 << 20), b""):
                                    o.write(b_); h.update(b_)
                            if h.hexdigest() != sha[m.name]:
                                tmpf.unlink(); raise EOFError("file a meta'")
                            tmpf.rename(dst)
                            resta.discard(m.name)
                            print(f"  rimesso {m.name} ({m.size/1e6:.1f} MB, letti {loc.stat().st_size/1e6:.0f} MB del pacco)", flush=True)
                        if not resta:
                            break
            except (EOFError, tarfile.ReadError, OSError, zlib.error):
                pass                                        # il pezzo finisce a meta' di un file: serve il pezzo dopo
            if loc.stat().st_size >= tot:
                break
        loc.unlink(missing_ok=True)
        if resta:
            print(f"  NON rimessi {len(resta)} file da {nome}: {sorted(resta)[:3]}", flush=True)


def main():
    a = sys.argv[1:]
    if a and a[0] == "tutti-sensori":
        reg = [json.loads(l) for l in imp.REG.read_text().splitlines() if l.strip()]
        for m in sorted((imp.OUT / "out").glob("*/*.manifest.json")):
            u = m.parent.name
            if len(a) >= 2 and u != a[1]:
                continue
            man = json.loads(m.read_text())
            voglio = {f["percorso"] for f in man["file"] if sensore(f["percorso"]) and not (imp.BASE / f["percorso"]).exists()}
            k = m.name[len(u) + 1:-len(".manifest.json")]
            r = [x for x in reg if x["unita"] == u and x["giorno"] == k and x.get("terabox")]
            if voglio and r:
                uno_flusso(u, k, man, r[-1], voglio)
        return
    if a and a[0] == "sessioni" and len(a) >= 4:
        # 05/12 (Daniele: "usa quelli con piu' stop per allenare"): solo i file di alcune sessioni (video + sidecar),
        # leggendo l'inizio del pacco con ripresa come tutti-sensori
        u, k, sess = a[1], a[2], a[3:]
        man = json.loads((imp.OUT / "out" / u / f"{u}_{k}.manifest.json").read_text())
        voglio = {f["percorso"] for f in man["file"] if any(s in f["percorso"] for s in sess)
                  and not (imp.BASE / f["percorso"]).exists()}
        reg = [json.loads(l) for l in imp.REG.read_text().splitlines() if l.strip()]
        r = [x for x in reg if x["unita"] == u and x["giorno"] == k and x.get("terabox")]
        if voglio and r:
            uno_flusso(u, k, man, r[-1], voglio)
        return
    if a and a[0] == "tutti-dati":
        for m in sorted((imp.OUT / "out").glob("*/*.manifest.json")):
            man = json.loads(m.read_text())
            u = m.parent.name
            if (len(a) < 2 or u == a[1]) and dati_mancanti(man):
                uno(u, m.name[len(u) + 1:-len(".manifest.json")], True)
        return
    solo = "--solo-dati" in a
    a = [x for x in a if x != "--solo-dati"]
    if len(a) != 2:
        sys.exit(__doc__)
    uno(*a, solo)


def uno(u, k, solo):
    r = [x for x in (json.loads(l) for l in imp.REG.read_text().splitlines() if l.strip())
         if x["unita"] == u and x["giorno"] == k and x.get("terabox")]
    if not r:
        sys.exit(f"{u} {k}: non risulta su TeraBox")
    r = r[-1]
    man = json.loads((imp.BASE / r["manifest"]).read_text())
    voglio = {f["percorso"] for f in dati_mancanti(man)} if solo else None
    if solo and not voglio:
        return
    tb, tmp = TeraBox(), imp.OUT / "riscarico"
    tmp.mkdir(parents=True, exist_ok=True)
    pezzi = {}
    for nome in r["pacchi"]:
        loc = tmp / nome
        print("scarico", nome, flush=True)
        tb.scarica(f"{r['terabox']}/{nome}", loc)
        with tarfile.open(loc) as t:
            for m in t.getmembers():
                if voglio is not None and m.name not in voglio:
                    continue
                if ".part" in m.name.rsplit("/", 1)[-1]:
                    t.extract(m, tmp, filter="data")                           # pezzi di un file enorme: li riunisco dopo
                    pezzi[m.name] = tmp / m.name
                else:
                    t.extract(m, imp.BASE, filter="data")
        loc.unlink()
    for f in man["file"]:
        if voglio is not None and f["percorso"] not in voglio:
            continue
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
    print(f"{u} {k}: {len(voglio) if solo else len(man['file'])} file rimessi in {imp.BASE}, sha256 tutti identici")


if __name__ == "__main__":
    main()
