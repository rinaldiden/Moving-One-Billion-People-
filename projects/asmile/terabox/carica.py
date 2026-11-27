#!/usr/bin/env python3
"""Carica su TeraBox i giorni di registrazione, uno alla volta (disco del Mac): impacchetta -> carica pacchi + manifest
-> verifica (blocchi md5 controllati dal server + byte uguali) -> registro "verificato" -> toglie i .tar temporanei.
Gli ORIGINALI restano: si cancellano solo quando il maestro ha finito quel giorno (cancella.py, su ok di Daniele).

Cartelle (Daniele 27/11): /asmile-video/<AAAA-MM-GG>/<asmiles|loggers>/<unita>/
Il giorno di oggi si salta (lo scarico dai mezzi puo' essere ancora in corso).

Uso:  python carica.py piano | prossimo | tutti | giorno <unita> <chiave>
"""
import sys, time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import impacchetta as imp
from tb import TeraBox

RADICE = "/asmile-video"
CHI = {"asmile-001": "asmiles", "asmile-logger": "loggers", "logger02": "loggers"}
NOME = {"asmile-logger": "logger001"}            # nome nuovo dell'unita' (il nome della cartella locale resta)


def giorno_di(u, k, fs):
    if imp.RE_DATA.fullmatch(k):
        return f"{k[:4]}-{k[4:6]}-{k[6:]}"
    d = date.fromtimestamp(min(p.stat().st_mtime for p in fs))       # file senza data (bootNNNN): giorno dello scarico
    return d.isoformat()


def cartella(u, k, fs):
    return f"{RADICE}/{giorno_di(u, k, fs)}/{CHI[u]}/{NOME.get(u, u)}"


def da_fare():
    st = imp.registro()
    oggi = date.today().strftime("%Y%m%d")
    for (u, k), fs in sorted(imp.gruppi().items()):
        if k == oggi or st.get((u, k), {}).get("stato") in ("verificato", "elaborato", "cancellato"):
            continue
        yield u, k, fs


def uno(tb, u, k, fs):
    dest = cartella(u, k, fs)
    mp = imp.impacchetta(u, k, fs)
    import json
    man = json.loads(mp.read_text())
    tb.mkdir(dest)
    t0 = time.time()
    caricati = []
    for pc in man["pacchi"]:
        loc = mp.parent / pc["nome"]
        print(f"  {pc['nome']} {pc['byte']/1e9:.2f} GB -> {dest}")
        tb.carica(loc, f"{dest}/{pc['nome']}",
                  lambda i, n: print(f"    {pc['nome']}: blocco {i}/{n} ({100*i//n}%)", flush=True) if i % 50 == 0 or i == n else None)
        caricati.append(pc["nome"])
    tb.carica(mp, f"{dest}/{mp.name}")
    su = {x["server_filename"]: int(x["size"]) for x in tb.lista(dest)}
    for pc in man["pacchi"]:
        if su.get(pc["nome"]) != pc["byte"]:
            raise RuntimeError(f"{pc['nome']}: su TeraBox {su.get(pc['nome'])} byte, attesi {pc['byte']}")
    mb = sum(p["byte"] for p in man["pacchi"]) / 1e6
    imp.scrivi_registro({"unita": u, "giorno": k, "stato": "verificato", "terabox": dest, "pacchi": caricati,
                         "byte": man and sum(f["byte"] for f in man["file"]), "file": len(man["file"]),
                         "manifest": mp.relative_to(imp.BASE).as_posix(),
                         "mb_s": round(mb / max(1, time.time() - t0), 1)})
    for pc in man["pacchi"]:
        (mp.parent / pc["nome"]).unlink()            # i .tar temporanei; il manifest resta sul Mac (e' piccolo)
    print(f"{u} {k}: verificato su TeraBox in {dest} ({mb:.0f} MB, {mb/max(1, time.time()-t0):.1f} MB/s)")


def main():
    a = sys.argv[1:] or ["piano"]
    if a[0] in ("prossimo", "tutti"):        # 27/11: lo rilancia launchd ogni 15 min e al login: mai due insieme
        import fcntl
        imp.OUT.mkdir(parents=True, exist_ok=True)
        global _lock
        _lock = open(imp.OUT / "carica.lock", "w")
        try:
            fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
    if a[0] == "piano":
        for u, k, fs in da_fare():
            print(f"{cartella(u, k, fs):55s} {len(fs):6d} file {sum(p.stat().st_size for p in fs)/1e9:6.2f} GB")
        return
    tb = TeraBox()
    if a[0] == "giorno" and len(a) == 3:
        fs = imp.gruppi().get((a[1], a[2])) or sys.exit("gruppo vuoto")
        uno(tb, a[1], a[2], fs)
    elif a[0] in ("prossimo", "tutti"):
        for u, k, fs in da_fare():
            uno(tb, u, k, fs)
            if a[0] == "prossimo":
                return
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
