#!/usr/bin/env python3
"""Carica su TeraBox i giorni di registrazione, uno alla volta (disco del Mac): impacchetta -> carica pacchi + manifest
-> verifica (blocchi md5 controllati dal server + byte uguali) -> registro "verificato" -> toglie i .tar temporanei.
Daniele 27/11: verificato su TeraBox -> gli originali di quel giorno si cancellano dal Mac (solo i file del manifest, e
solo se byte e data non sono cambiati dopo l'impacchettamento). Per rielaborare: riscarica.py li rimette identici.

Cartelle (Daniele 27/11): /asmile-video/<AAAA-MM-GG>/<asmiles|loggers>/<unita>/
Il giorno di oggi si salta (lo scarico dai mezzi puo' essere ancora in corso).

Uso:  python carica.py piano | prossimo | tutti | giorno <unita> <chiave>
"""
import json, sys, time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import impacchetta as imp
from tb import TeraBox

RADICE = "/asmile-video"
CHI = {"asmile-001": "asmiles", "asmile-logger": "loggers", "logger02": "loggers"}
NOME = {"asmile-logger": "logger001"}            # nome nuovo dell'unita' (il nome della cartella locale resta)


def giorno_di(u, k, fs):
    k = k.split("+agg")[0]                                            # aggiunta di un giorno gia' caricato: stessa cartella
    if k.startswith("finta"):                                         # date finte: giorno di arrivo sul Mac
        return f"{k[5:9]}-{k[9:11]}-{k[11:]}"
    if imp.RE_DATA.fullmatch(k):
        return f"{k[:4]}-{k[4:6]}-{k[6:]}"
    d = date.fromtimestamp(min(p.stat().st_mtime for p in fs))       # file senza data (bootNNNN): giorno dello scarico
    return d.isoformat()


def cartella(u, k, fs):
    return f"{RADICE}/{giorno_di(u, k, fs)}/{CHI[u]}/{NOME.get(u, u)}"


OMBRA = imp.BASE / "asmile-001" / "_ombra_freno"
FATTI = imp.BASE.parent / "training" / "perception_pipeline" / "coda_maestro" / "fatti"


def maestro_ha_finito(u, fs):
    """Daniele 30/11: su TeraBox si manda solo DOPO tutto il lavoro del maestro (segmentazione, depth, manovre, perche',
    casi dubbi, traiettoria, ombra freno + sterzate: training/perception_pipeline/maestro_auto.py), cosi' non si riscarica.
    Per #001: ogni sessione video del giorno deve avere il suo stato in coda_maestro/fatti/ (senza errore) e l'estratto in
    ombra del freno (o un .salto col motivo scritto)."""
    if u != "asmile-001":
        # logger (Daniele 30/11): servono per le situazioni e le cose nuove -> prima la segmentazione del maestro
        # (training/perception_pipeline/maestro_logger.py) su ogni video della camera che si segmenta
        vids = [p for p in fs if p.suffix == ".h264" and (u != "logger02" or "_A_" in p.name)]
        segni = imp.BASE / "_seg_auto" / "loggers" / u
        return all((segni / (p.stem + ".fatto")).exists() or (segni / (p.stem + ".fallito")).exists() for p in vids)
    sess = {p.name[:-len("_right.h264")] for p in fs if p.name.endswith("_right.h264")}
    sys.path.insert(0, str(imp.BASE.parent / "training" / "perception_pipeline"))
    import doppioni                      # 04/12: copie tagliate di una corsa: non si segmentano, non devono bloccare il giorno
    dop = doppioni.carica()
    for s in sess:
        if f"{u}/{s}" in dop:
            continue
        if (imp.BASE / u / s / f"{s}.ferma.json").exists():
            continue                     # 04/12 filtro_fermi: sessione ferma, il maestro non la lavora (i video non si caricano)
        f = FATTI / f"{u}_{s}.json"
        st = json.loads(f.read_text()) if f.exists() else {}
        if not st or str(st.get("esito", "")).startswith("errore") or not st.get("passi", {}).get("segmentazione"):
            return False
        if not ((OMBRA / f"{s}.jsonl").exists() or (OMBRA / f"{s}.salto").exists()):
            return False
        if s not in inventario_corridoio():
            return False                 # 04/12: fotogrammi del corridoio non ancora salvati (dataset_corridoio/costruisci.py)
    return True


def inventario_corridoio():
    """sessioni #001 gia' viste da dataset_corridoio/costruisci.py (prese o scartate col motivo)."""
    import csv
    f = imp.BASE.parent / "training" / "segmentation" / "dataset_corridoio" / "inventario_sessioni.csv"
    return {r["sessione"] for r in csv.DictReader(f.open())} if f.exists() else set()


def gia_su_terabox():
    """percorso -> byte di ogni file in un manifest (giorni e aggiunte gia' impacchettati)."""
    import json
    man = {}
    for m in (imp.OUT / "out").glob("*/*.manifest.json"):
        for x in json.loads(m.read_text())["file"]:
            man[x["percorso"]] = x["byte"]
    return man


def da_fare():
    st = imp.registro()
    oggi = date.today().strftime("%Y%m%d")
    su = gia_su_terabox()
    for (u, k), fs in sorted(imp.gruppi().items()):
        if k == oggi:
            continue
        if st.get((u, k), {}).get("stato") in ("verificato", "elaborato", "cancellato"):
            # 04/12: file arrivati DOPO che il giorno era gia' caricato (2,4 GB: giri del 29/11, clip logger02, ombra_*.csv)
            # restavano sul Mac per sempre. Vanno su in un'aggiunta <giorno>+aggN nella stessa cartella di TeraBox.
            nuovi = [p for p in fs if su.get(p.relative_to(imp.BASE).as_posix()) != p.stat().st_size]
            if not nuovi:
                continue
            n = 1
            while st.get((u, f"{k}+agg{n}"), {}).get("stato") in ("verificato", "elaborato", "cancellato"):
                n += 1
            k, fs = f"{k}+agg{n}", nuovi
        if st.get((u, k), {}).get("stato") in ("verificato", "elaborato", "cancellato"):
            continue
        if not maestro_ha_finito(u, fs):
            print(f"{u} {k}: aspetto il maestro (ombra freno non ancora fatta su tutte le sessioni)", flush=True)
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
    cancella_originali(u, k, man)


VIDEO = (".h264", ".mp4", ".mkv", ".avi", ".mjpeg")


def cancella_originali(u, k, man):
    """Dal Mac si tolgono SOLO i video. Daniele 04/12: "tutte le sessioni di 001 hanno tutti i sensori, e sono quelle con cui
    stiamo allenando" -> sensori, registri di bordo, metadata e csv (3 GB in tutto) restano sempre sul Mac per il maestro."""
    import json
    via, tenuti = 0, []
    t_pacco = time.mktime(time.strptime(man["creato"], "%Y-%m-%dT%H:%M:%S"))
    for f in man["file"]:
        p = imp.BASE / f["percorso"]
        if not p.exists() or not p.name.lower().endswith(VIDEO):
            continue
        st = p.stat()
        if st.st_size != f["byte"] or st.st_mtime > t_pacco:     # cambiato dopo l'impacchettamento: lo tengo
            tenuti.append(f["percorso"])
            continue
        p.unlink()
        via += f["byte"]
    for d in sorted({(imp.BASE / f["percorso"]).parent for f in man["file"]}, key=lambda x: -len(x.parts)):
        try:
            if d != imp.BASE / u:
                d.rmdir()                            # solo se vuota
        except OSError:
            pass
    imp.scrivi_registro({"unita": u, "giorno": k, "stato": "cancellato", "liberati_byte": via, "tenuti": tenuti})
    print(f"{u} {k}: tolti dal Mac {via/1e9:.2f} GB" + (f", tenuti {len(tenuti)} file cambiati" if tenuti else ""))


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
        import json
        for (u, k), r in imp.registro().items():     # verificati prima della regola "cancella dopo TeraBox"
            if r.get("stato") == "verificato":
                cancella_originali(u, k, json.loads((imp.BASE / r["manifest"]).read_text()))
        for u, k, fs in da_fare():
            uno(tb, u, k, fs)
            if a[0] == "prossimo":
                return
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
