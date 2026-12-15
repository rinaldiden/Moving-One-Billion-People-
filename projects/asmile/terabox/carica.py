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


SBLOCCA = imp.BASE / "_terabox" / "sblocca.txt"


def sbloccati():
    """14/12 Daniele: «hai qui sul Mac video che possono stare su TeraBox già passati? falli andare». Giorni già lavorati
    dal maestro ma con un passo vecchio mai segnato (ombra freno): una riga '<unita> <giorno>  # motivo' li lascia salire."""
    try:
        return {tuple(r.split("#")[0].split()[:2]) for r in SBLOCCA.read_text().splitlines() if r.split("#")[0].split()}
    except OSError:
        return set()


TIENI = imp.BASE / "_terabox" / "tieni.txt"


def tenuti():
    """15/12 (sbaglio del capo): il video del giro 14/12 18:13 e' salito su TeraBox ed e' stato tolto dal Mac mentre lo si
    rigiocava per la v1.2.7. I video di #001 dell'ULTIMO giorno con video restano sempre sul Mac (servono finche' la versione
    nuova non e' installata e rigiocata); altri giorni si tengono con una riga '<unita> <giorno>  # motivo' in tieni.txt."""
    try:
        t = {tuple(r.split("#")[0].split()[:2]) for r in TIENI.read_text().splitlines() if r.split("#")[0].split()}
    except OSError:
        t = set()
    giorni = sorted(k for (u, k) in imp.gruppi() if u == "asmile-001" and "+" not in k and k.isdigit())
    if giorni:
        t.add(("asmile-001", giorni[-1]))
    return t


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
    sess, giri = set(), []
    for p in fs:
        if p.name == "video_right.h264":
            giri.append(p)               # 07/12: giro_*/video_right.h264 (deploy giro ombra): prima era la "sessione video",
        elif p.name.endswith("_right.h264"):     # mai in coda al maestro -> tutto il 30/11 (12 GB) fermo sul Mac per sempre
            sess.add(p.name[:-len("_right.h264")])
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
    for g in giri:
        # il giro conta come lavorato solo se i suoi video sono COPIE IDENTICHE (byte per byte) di una sessione del giorno,
        # gia' controllata sopra (giro_avoid_20261130_1626 = session_20261130_155957_39cced83). Altrimenti aspetta.
        if not all(copia_identica(g.with_name(f"video_{lato}.h264"), [q for q in fs if q.name.startswith("session_")
                                                                       and q.name.endswith(f"_{lato}.h264")])
                   for lato in ("left", "right")):
            return False
    return True


def copia_identica(p, candidati):
    """p e' byte per byte uguale a uno dei candidati? (risultato in cache per percorso+byte+data: confronto pieno una volta)"""
    import filecmp
    cache_f = imp.OUT / "copie_identiche.json"
    try:
        cache = json.loads(cache_f.read_text())
    except (OSError, ValueError):
        cache = {}
    if not p.exists():
        return False
    k = f"{p}|{p.stat().st_size}|{int(p.stat().st_mtime)}"
    if k not in cache:
        cache[k] = next((str(q) for q in candidati if q.stat().st_size == p.stat().st_size
                         and filecmp.cmp(p, q, shallow=False)), "")
        cache_f.write_text(json.dumps(cache, indent=1))
    return bool(cache[k]) and Path(cache[k]).exists()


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


def da_fare(dici=True):
    st = imp.registro()
    oggi = date.today().strftime("%Y%m%d")
    su = gia_su_terabox()
    for (u, k), fs in sorted(imp.gruppi().items()):
        if k == oggi:
            continue
        if (u, k) in tenuti():
            if dici:
                print(f"{u} {k}: lo tengo sul Mac (ultimo giro o tieni.txt)", flush=True)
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
        if (u, k.split("+")[0]) not in sbloccati() and not maestro_ha_finito(u, fs):
            if dici:
                print(f"{u} {k}: aspetto il maestro (ombra freno non ancora fatta su tutte le sessioni)", flush=True)
            continue
        yield u, k, fs


def pacchi_pronti(u, k, fs):
    """07/12: se il giro prima e' caduto a meta', i pacchi di questo gruppo sono gia' sul disco: si riusano (stessi byte ->
    tb.carica riprende dai blocchi mancanti) invece di rifarli da capo, purche' i file siano ancora gli stessi."""
    mp = imp.OUT / "out" / u / f"{u}_{k}.manifest.json"
    if imp.registro().get((u, k), {}).get("stato") != "impacchettato" or not mp.exists():
        return None
    man = json.loads(mp.read_text())
    t_pacco = time.mktime(time.strptime(man["creato"], "%Y-%m-%dT%H:%M:%S"))
    ora = {p.relative_to(imp.BASE).as_posix(): p.stat() for p in fs}
    if set(ora) != {f["percorso"] for f in man["file"]}:
        return None
    if any(ora[f["percorso"]].st_size != f["byte"] or ora[f["percorso"]].st_mtime > t_pacco for f in man["file"]):
        return None
    if any(not (mp.parent / pc["nome"]).exists() or (mp.parent / pc["nome"]).stat().st_size != pc["byte"] for pc in man["pacchi"]):
        return None
    print(f"{u} {k}: riuso i pacchi gia' fatti ({len(man['pacchi'])})", flush=True)
    return mp


def uno(tb, u, k, fs):
    dest = cartella(u, k, fs)
    tb.mkdir(dest)
    t0 = time.time()
    caricati = []
    gia = {x["server_filename"]: int(x["size"]) for x in tb.lista(dest)}

    def su(loc):
        if loc.name in caricati:
            return
        print(f"  {loc.name} {loc.stat().st_size/1e9:.2f} GB -> {dest}", flush=True)
        # un pacco con lo stesso nome gia' su TeraBox = caricamento vecchio di questo gruppo MAI verificato (i gruppi
        # verificati non si rifanno: le aggiunte prendono un nome nuovo) -> si sostituisce sempre (i pacchi rifatti hanno
        # byte diversi anche a parita' di taglia: l'intestazione gzip porta l'ora)
        tb.carica(loc, f"{dest}/{loc.name}",
                  lambda i, n: print(f"    {loc.name}: blocco {i}/{n} ({100*i//n}%)", flush=True) if i % 50 == 0 or i == n else None,
                  sovrascrivi=loc.name in gia)
        caricati.append(loc.name)
        loc.unlink()                                 # 07/12: su e verificato -> il .tar temporaneo via subito (disco)
    mp = pacchi_pronti(u, k, fs)
    if mp:
        for pc in json.loads(mp.read_text())["pacchi"]:
            su(mp.parent / pc["nome"])
    else:
        mp = imp.impacchetta(u, k, fs, al_pacco=su)
    man = json.loads(mp.read_text())
    tb.carica(mp, f"{dest}/{mp.name}", sovrascrivi=mp.name in gia)
    su = {x["server_filename"]: int(x["size"]) for x in tb.lista(dest)}
    for pc in man["pacchi"]:
        if su.get(pc["nome"]) != pc["byte"]:
            raise RuntimeError(f"{pc['nome']}: su TeraBox {su.get(pc['nome'])} byte, attesi {pc['byte']}")
    mb = sum(p["byte"] for p in man["pacchi"]) / 1e6
    imp.scrivi_registro({"unita": u, "giorno": k, "stato": "verificato", "terabox": dest, "pacchi": caricati,
                         "byte": man and sum(f["byte"] for f in man["file"]), "file": len(man["file"]),
                         "manifest": mp.relative_to(imp.BASE).as_posix(),
                         "mb_s": round(mb / max(1, time.time() - t0), 1)})
    (imp.OUT / "ultimo_progresso").touch()        # 07/12: per sorveglia_fermo
    # i .tar temporanei sono gia' stati tolti uno per uno dopo la verifica; il manifest resta sul Mac (e' piccolo)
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
    if a[0] == "tutti":
        try:
            giro_tutti()
        finally:
            sorveglia_fermo()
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


def giro_tutti():
    """07/12 Daniele: "terabox non deve fermarsi mai". Un gruppo che cade (rete, TeraBox lento) non ferma piu' gli altri:
    si scrive l'errore e si passa al prossimo; launchd rilancia tutto ogni 15 min e la ripresa riparte dai blocchi mancanti."""
    import traceback
    for (u, k), r in imp.registro().items():     # verificati prima della regola "cancella dopo TeraBox"
        if r.get("stato") == "verificato":
            cancella_originali(u, k, json.loads((imp.BASE / r["manifest"]).read_text()))
    lista = list(da_fare())
    if not lista:
        return
    tb = None
    for u, k, fs in lista:
        try:
            tb = tb or TeraBox()
            uno(tb, u, k, fs)
        except Exception:
            print(f"{u} {k}: CADUTO, riprovo al prossimo giro\n{traceback.format_exc()}", flush=True)
            tb = None                            # sessione nuova al prossimo gruppo (token scaduto, rete caduta)


ORE_FERMO, ORE_TRA_AVVISI = 2, 6


def sorveglia_fermo():
    """Se ci sono gruppi pronti (maestro finito) e niente e' stato verificato da piu' di 2 ore, avvisa Daniele
    (agents/avvisa.py: Terminale + registro, e Telegram del Doppio), al massimo ogni 6 ore."""
    try:
        prog, avv = imp.OUT / "ultimo_progresso", imp.OUT / "ultimo_avviso"
        attesa = [(u, k) for u, k, _ in da_fare(dici=False)]
        if not attesa or not prog.exists():
            prog.touch()                         # niente in attesa = tutto a posto: l'orologio riparte da adesso
            return
        ore = (time.time() - prog.stat().st_mtime) / 3600
        if ore < ORE_FERMO or (avv.exists() and time.time() - avv.stat().st_mtime < ORE_TRA_AVVISI * 3600):
            return
        import subprocess
        sys.path.insert(0, str(imp.BASE.parent / "agents"))
        import avvisa
        testo = (f"TeraBox fermo da {ore:.0f} ore: {len(attesa)} gruppi di video pronti non riescono a salire "
                 f"({', '.join(f'{u} {k}' for u, k in attesa[:4])}). Il Mac non libera spazio. "
                 f"Log: projects/asmile/asmile-loggers/_terabox/carica.log (se dice 'sessione scaduta' rilancia terabox/login.py)")
        subprocess.run([sys.executable, str(imp.BASE.parent / "agents" / "avvisa.py"), "info", testo], timeout=60)
        ok, out = avvisa.telegram(testo, "guarda il log di TeraBox o rilancia terabox/login.py")
        avvisa.registra("telegram", f"[terabox] {'inviato' if ok else 'NON inviato: ' + out[:120]}")
        avv.touch()
        print("AVVISO a Daniele:", testo, flush=True)
    except Exception as e:
        print("sorveglia_fermo:", repr(e)[:300], flush=True)


if __name__ == "__main__":
    main()
