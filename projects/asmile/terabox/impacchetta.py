#!/usr/bin/env python3
"""Video + sensori timestampati -> pacchi per TeraBox (Daniele 27/11/2026: i video non restano sul Mac).

Per ogni unità (asmile-001, asmile-logger, logger02) e ogni GIORNO di registrazione mette insieme TUTTO quello che
serve al maestro: video (.h264), frame CSV, sensori, ruota, attuatori, salute/errori, metadata. Niente derivati
(_seg*, _work...: restano sul Mac, sono piccoli). Pacchi .tar.gz (Daniele 27/11: comprimere; video -4%, CSV -76%,
senza perdite: lo sha256 di ogni file nel manifest lo prova alla decompressione) sotto LIMITE
(piano gratuito TeraBox: 4 GB per file). Un file più grande del limite viene tagliato in pezzi .partNN e il manifest
dice come riunirlo.

Ogni gruppo ha un manifest JSON: per file percorso, byte, sha256, pacco; per pacco byte e sha256. Il registro
_terabox/registro.jsonl tiene lo stato di ogni gruppo: impacchettato -> caricato -> verificato -> elaborato -> cancellato.
Gli ORIGINALI non si toccano qui: si cancellano solo con cancella.py (verificato su TeraBox + maestro finito).

Uso:
  python3 impacchetta.py piano              # gruppi, byte, pacchi previsti (non scrive niente)
  python3 impacchetta.py prossimo           # impacchetta il primo gruppo non ancora impacchettato (uno alla volta: disco)
  python3 impacchetta.py gruppo logger02 20261127
"""
import gzip, hashlib, json, os, re, sys, tarfile, time
from collections import defaultdict
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "asmile-loggers"
UNITA = ["asmile-001", "asmile-logger", "logger02"]
OUT = BASE / "_terabox"
REG = OUT / "registro.jsonl"
LIMITE = int(os.environ.get("TB_LIMITE", 3_800_000_000))   # sotto i 4 GB del piano gratuito, con margine
TAGLIO = int(os.environ.get("TB_TAGLIO", 1_000_000_000))   # pezzi di un file troppo grande
RE_DATA = re.compile(r"(20\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01]))")
RE_BOOT = re.compile(r"(boot\d{4})")
SCARTA = {".DS_Store", ".da_copiare.txt"}   # 07/12: .da_copiare.txt = lista di lavoro dello scarico, riscritta a ogni giro (33 aggiunte inutili)
DERIVATI = {"_ombra_freno"}       # 30/11: lavoro del maestro sul Mac (derivati), mai impacchettati ne' cancellati con gli originali


DATE_FINTE = {"20261030"}          # 02/12: data dell'orologio del Pi senza rete (session_20261030_18002x, sensors_20261030_...)


def chiave(rel: str, p: Path = None) -> str:
    m = RE_DATA.search(rel)
    if m and m.group(1) in DATE_FINTE and p is not None:
        # 02/12: tutte le date finte finivano nello stesso giorno 20261030, gia' 'cancellato' dal primo pacco -> le sessioni
        # arrivate dopo non venivano mai caricate (29 GB fermi sul Mac). Si raggruppano per giorno di arrivo sul Mac.
        return "finta" + date.fromtimestamp(p.stat().st_mtime).strftime("%Y%m%d")
    if m:
        return m.group(1)
    m = RE_BOOT.search(rel)
    return m.group(1) if m else "senza_data"


def ferma(p: Path) -> bool:
    """video di una sessione segnata ferma da training/perception_pipeline/filtro_fermi.py (<sessione>/<sessione>.ferma.json)"""
    s = re.sub(r"_(left|right)$", "", p.stem)
    return (p.parent / s / f"{s}.ferma.json").exists()


def gruppi():
    g = defaultdict(list)
    for u in UNITA:
        for p in sorted((BASE / u).rglob("*")):
            if not p.is_file() or p.name in SCARTA or p.name.endswith(".part") or DERIVATI & set(p.relative_to(BASE).parts):
                continue                                  # .part = scarico ancora in corso
            if p.suffix == ".h264" and ferma(p):
                continue                                  # 04/12 Daniele: video fermi = niente da estrarre, non vanno su TeraBox
            rel = p.relative_to(BASE).as_posix()
            g[(u, chiave(rel, p))].append(p)
    return g


def registro():
    st = {}
    if REG.exists():
        for l in REG.read_text().splitlines():
            if l.strip():
                r = json.loads(l)
                st[(r["unita"], r["giorno"])] = r
    return st


def scrivi_registro(r):
    OUT.mkdir(parents=True, exist_ok=True)
    r["quando"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    with REG.open("a") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")


def sha256(p: Path, da=0, n=None) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        f.seek(da)
        resto = n if n is not None else p.stat().st_size - da
        while resto > 0:
            b = f.read(min(8 << 20, resto))
            if not b:
                break
            h.update(b)
            resto -= len(b)
    return h.hexdigest()


def piano():
    st = registro()
    tot = 0
    for (u, k), fs in sorted(gruppi().items()):
        b = sum(p.stat().st_size for p in fs)
        tot += b
        stato = st.get((u, k), {}).get("stato", "-")
        print(f"{u:14s} {k:12s} {len(fs):6d} file {b/1e9:7.2f} GB  ~{max(1, -(-b // LIMITE))} pacchi  [{stato}]")
    print(f"totale {tot/1e9:.1f} GB")


def impacchetta(u, k, fs, al_pacco=None):
    """al_pacco(path): chiamata appena un pacco e' chiuso (07/12: carica.py lo manda su subito e lo toglie, cosi' sul disco
    c'e' al massimo un pacco temporaneo alla volta invece di tutto il giorno: 12 GB in piu' col Mac a 16 GB liberi)."""
    dest = OUT / "out" / u
    dest.mkdir(parents=True, exist_ok=True)
    nome = f"{u}_{k}"
    man = {"unita": u, "giorno": k, "creato": time.strftime("%Y-%m-%dT%H:%M:%S"), "limite_pacco": LIMITE,
           "file": [], "pacchi": []}
    # voci: (percorso dentro il tar, file, offset, byte); i file enormi diventano pezzi
    voci = []
    for p in fs:
        rel = p.relative_to(BASE).as_posix()
        n = p.stat().st_size
        if n <= LIMITE:
            voci.append((rel, p, 0, n))
            man["file"].append({"percorso": rel, "byte": n, "sha256": sha256(p)})
        else:
            pezzi = []
            for i, da in enumerate(range(0, n, TAGLIO)):
                q = min(TAGLIO, n - da)
                voci.append((f"{rel}.part{i:02d}", p, da, q))
                pezzi.append(f"{rel}.part{i:02d}")
            man["file"].append({"percorso": rel, "byte": n, "sha256": sha256(p), "pezzi": pezzi})
    pacco, usati, idx = None, 0, 0
    dove = {}

    def chiudi():
        nonlocal pacco
        if pacco:
            t, path = pacco
            gz = t.fileobj
            raw = gz.fileobj
            t.close()
            gz.close()
            raw.close()
            man["pacchi"].append({"nome": path.name, "byte": path.stat().st_size, "sha256": sha256(path)})
            pacco = None
            if al_pacco:
                al_pacco(path)

    for arc, p, da, n in voci:
        if pacco is None or usati + n + 1_000_000 > LIMITE:
            chiudi()
            path = dest / f"{nome}_p{idx:02d}.tar.gz"
            idx += 1
            # 07/12: gzip con mtime=0 -> rifare lo stesso pacco da' gli STESSI byte (prima l'ora finiva nell'intestazione):
            # dopo una caduta tb.carica riprende dai blocchi mancanti e TeraBox riconosce i pacchi gia' su
            gz = gzip.GzipFile(filename="", fileobj=open(path, "wb"), mode="wb", compresslevel=6, mtime=0)
            pacco, usati = (tarfile.open(fileobj=gz, mode="w", format=tarfile.PAX_FORMAT), path), 0
        ti = tarfile.TarInfo(arc)
        ti.size, ti.mtime = n, int(p.stat().st_mtime)
        with p.open("rb") as f:
            f.seek(da)
            pacco[0].addfile(ti, _Finestra(f, n))
        usati += n + 1024
        dove[arc] = pacco[1].name
    chiudi()
    for f in man["file"]:
        f["pacco"] = sorted({dove[x] for x in f.get("pezzi", [f["percorso"]])})
    mp = dest / f"{nome}.manifest.json"
    mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    scrivi_registro({"unita": u, "giorno": k, "stato": "impacchettato", "file": len(fs),
                     "byte": sum(x["byte"] for x in man["file"]), "pacchi": [x["nome"] for x in man["pacchi"]],
                     "manifest": mp.relative_to(BASE).as_posix()})
    print(f"{nome}: {len(fs)} file -> {len(man['pacchi'])} pacchi in {dest}")
    return mp


class _Finestra:
    """legge solo n byte da un file aperto (per i pezzi dei file enormi)"""
    def __init__(self, f, n):
        self.f, self.resto = f, n

    def read(self, k=-1):
        if self.resto <= 0:
            return b""
        k = self.resto if k < 0 else min(k, self.resto)
        b = self.f.read(k)
        self.resto -= len(b)
        return b


def main():
    a = sys.argv[1:] or ["piano"]
    if a[0] == "piano":
        piano()
    elif a[0] == "prossimo":
        st = registro()
        for (u, k), fs in sorted(gruppi().items()):
            if (u, k) not in st:
                impacchetta(u, k, fs)
                return
        print("niente da impacchettare")
    elif a[0] == "gruppo" and len(a) == 3:
        fs = gruppi().get((a[1], a[2]))
        if not fs:
            sys.exit(f"gruppo {a[1]} {a[2]} vuoto")
        impacchetta(a[1], a[2], fs)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
