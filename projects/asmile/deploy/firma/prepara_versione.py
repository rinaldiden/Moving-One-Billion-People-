#!/usr/bin/env python3
"""prepara_versione.py — pacchetto di versione di Asmile da firmare (Mac, nessun accesso al Pi).

Raccoglie TUTTO quello che va a bordo della guida e scrive:
    <out>/files/<percorso relativo a projects/asmile>/...      (copia dei file, sola lettura)
    <out>/manifest.json                                        (versione, data, commit, sha256 di ogni file, chi firma)
La firma (manifest.json.sig) la mette Daniele con firma_versione.sh. Il Pi controlla firma + ogni sha256 (pi/sicurezza).

Cosa entra: pi/{autonomous,braking,sensors,steering,power,buzzer,camera,logging} (senza test_*), pi/sicurezza,
deploy/giro_001, config/*.json|yaml di bordo (senza PROPOSTA/vecchi), le regole deterministiche, i file che il manifesto
config/asmile_<unita>.json nomina (calibrazione, montaggio, limiti sterzo) e i MODELLI ONNX in uso (nome, byte, sha256).
Mai segreti/IP: stesso controllo SEGRETI di training/hf/pubblica_hf.py (letto da la', una sola fonte). Se un file lo
fa scattare il pacchetto NON si crea.

Uso:  python3 deploy/firma/prepara_versione.py [--versione V] [--unita asmile-001] [--out CARTELLA]
      python3 deploy/firma/prepara_versione.py --controlla <cartella>     (il manifest descrive esattamente la cartella?)
"""
import argparse, ast, datetime, hashlib, json, os, re, shutil, subprocess, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM_DEFAULT = os.path.abspath(os.path.join(QUI, "..", ".."))
MODELLI_DEFAULT = os.path.expanduser("~/.asmile_seg_models/pi")
OUT_DEFAULT = os.path.expanduser("~/asmile_rilasci")          # FUORI dal repo: i pacchetti non vanno su git
FIRMATARIO = "Daniele Rinaldi (chiave asmile-rilascio)"
NAMESPACE = "asmile-release"

CARTELLE_PI = ["autonomous", "braking", "sensors", "steering", "power", "buzzer", "camera", "logging", "sicurezza"]
ESTENSIONI = {".py", ".sh", ".json", ".yaml", ".yml", ".service", ".target", ".conf", ".c", ".md", ".patch", ".txt", ".csv"}
ESCLUDI_NOME = re.compile(r"(^test_|^prova_|__pycache__|\.pyc$|\.DS_Store|PROPOSTA|\.fino_|\.bak$|\.orig$|~$)")
CONFIG_ESCLUDI = re.compile(r"(PROPOSTA|\.fino_|VALIDA_|asmile2|hw1)")
REGOLE_EXTRA = ["training/virtuale/regole_asmile.py", "training/freno/regole_da_daniele.json"]   # le regole deterministiche


def carica_segreti(asm):
    """L'espressione SEGRETI di training/hf/pubblica_hf.py, senza importarlo (richiede huggingface_hub)."""
    src = open(os.path.join(asm, "training", "hf", "pubblica_hf.py")).read()
    for n in ast.parse(src).body:
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "SEGRETI":
            return eval(compile(ast.Expression(n.value), "SEGRETI", "eval"), {"re": re})
    raise SystemExit("non trovo SEGRETI in pubblica_hf.py")


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(asm, *a):
    try:
        return subprocess.run(["git", "-C", asm] + list(a), capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception:
        return ""


def raccogli(asm, unita, modelli_dir):
    """-> lista di (percorso_relativo, percorso_assoluto, tipo)."""
    trovati = {}

    def aggiungi(rel, tipo):
        ab = os.path.join(asm, rel)
        if os.path.isfile(ab) and not os.path.islink(ab):
            trovati.setdefault(rel, (rel, ab, tipo))

    for c in CARTELLE_PI:
        for dp, dn, fn in os.walk(os.path.join(asm, "pi", c)):
            dn[:] = sorted(d for d in dn if not ESCLUDI_NOME.search(d))
            for f in sorted(fn):
                if ESCLUDI_NOME.search(f) or os.path.splitext(f)[1] not in ESTENSIONI:
                    continue
                aggiungi(os.path.relpath(os.path.join(dp, f), asm), "sicurezza" if c == "sicurezza" else "codice")
    gdir = os.path.join(asm, "deploy", "giro_001")
    for f in sorted(os.listdir(gdir)) if os.path.isdir(gdir) else []:
        if not ESCLUDI_NOME.search(f):
            aggiungi(f"deploy/giro_001/{f}", "codice")
    cdir = os.path.join(asm, "config")
    for f in sorted(os.listdir(cdir)):
        if os.path.splitext(f)[1] in (".json", ".yaml") and not CONFIG_ESCLUDI.search(f):
            aggiungi(f"config/{f}", "config")
    for rel in REGOLE_EXTRA:
        aggiungi(rel, "regole")
    # i file che il manifesto dell'unita' nomina (calibrazione, montaggio, limiti sterzo) e i modelli
    mani = os.path.join(cdir, f"asmile_{unita.split('-')[-1]}.json")
    modelli = []
    if os.path.isfile(mani):
        M = json.load(open(mani))
        for k in ("calib", "montaggio", "limiti_sterzo"):
            if M.get(k):
                aggiungi(M[k], "config")
        for nome, pk in (M.get("pacchetti") or {}).items():
            if isinstance(pk, dict) and pk.get("modello"):
                modelli.append(pk["modello"])
    return list(trovati.values()), modelli


def prepara(a):
    asm = os.path.abspath(a.repo)
    segreti = carica_segreti(ASM_DEFAULT if not os.path.exists(os.path.join(asm, "training", "hf", "pubblica_hf.py")) else asm)
    file_, modelli = raccogli(asm, a.unita, a.modelli)
    if not file_:
        raise SystemExit("nessun file raccolto")
    commit = git(asm, "rev-parse", "HEAD") or "n/d"
    sporchi = []
    if commit != "n/d":
        for riga in git(asm, "status", "--porcelain", "--", *[r for r, _, _ in file_]).splitlines():
            sporchi.append(riga[3:])
    # segreti: se scatta, niente pacchetto
    for rel, ab, tipo in file_:
        try:
            for i, l in enumerate(open(ab, errors="ignore"), 1):
                if segreti.search(l):
                    raise SystemExit(f"STOP segreti/IP in {rel}:{i} — pulire il file prima di firmare (nessun pacchetto creato)")
        except UnicodeDecodeError:
            pass
    ver = a.versione or (datetime.datetime.now().strftime("%Y%m%d-%H%M") + "-" + (commit[:7] if commit != "n/d" else "nogit"))
    if not re.fullmatch(r"[A-Za-z0-9._-]{3,64}", ver):
        raise SystemExit("versione: solo lettere, cifre, . _ - (3-64 caratteri)")
    out = os.path.abspath(a.out or os.path.join(OUT_DEFAULT, ver))
    if os.path.exists(out):
        raise SystemExit(f"{out} esiste gia': le versioni non si riscrivono")
    voci = []
    for rel, ab, tipo in file_:
        voci.append({"percorso": rel, "sha256": sha256_file(ab), "byte": os.path.getsize(ab), "tipo": tipo,
                     "eseguibile": bool(os.stat(ab).st_mode & 0o111)})
    for nome in modelli:
        ab = os.path.join(a.modelli, nome)
        if not os.path.isfile(ab):
            raise SystemExit(f"modello in uso mancante: {ab}")
        voci.append({"percorso": f"modelli/{nome}", "sha256": sha256_file(ab), "byte": os.path.getsize(ab), "tipo": "modello",
                     "eseguibile": False, "origine": ab if a.scrivi_origine else None})
    for v in voci:
        if v.get("origine") is None:
            v.pop("origine", None)
    voci.sort(key=lambda v: v["percorso"])
    manifest = {"formato": 1, "versione": ver, "unita": a.unita,
                "creato_il_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "commit": commit, "file_modificati_rispetto_al_commit": sorted(sporchi),
                "firmatario": FIRMATARIO, "namespace_firma": NAMESPACE,
                "totale_file": len(voci), "totale_byte": sum(v["byte"] for v in voci), "file": voci}
    os.makedirs(os.path.join(out, "files"))
    for v in voci:
        src = os.path.join(a.modelli, v["percorso"][len("modelli/"):]) if v["tipo"] == "modello" else os.path.join(asm, v["percorso"])
        dst = os.path.join(out, "files", v["percorso"])
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
        os.chmod(dst, 0o755 if v["eseguibile"] else 0o644)
        if sha256_file(dst) != v["sha256"]:
            raise SystemExit(f"{v['percorso']} e' cambiato mentre lo copiavo: riprova")
    with open(os.path.join(out, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    print(f"pacchetto {ver}: {len(voci)} file, {manifest['totale_byte']/1e6:.1f} MB, commit {commit[:10]}")
    print(f"  modelli: {', '.join(modelli) or '-'}")
    if sporchi:
        print(f"  ATTENZIONE: {len(sporchi)} file del pacchetto differiscono dal commit (non salvati in git):")
        for s in sporchi[:15]:
            print("    ", s)
    print(f"  cartella: {out}\nProssimo passo: deploy/firma/firma_versione.sh {out}")


def controlla(cartella):
    """Il manifest descrive ESATTAMENTE la cartella files/ (stessi file, stessi sha256)?"""
    m = json.load(open(os.path.join(cartella, "manifest.json")))
    attesi = {v["percorso"]: v for v in m["file"]}
    visti = set()
    for dp, dn, fn in os.walk(os.path.join(cartella, "files")):
        for f in fn:
            visti.add(os.path.relpath(os.path.join(dp, f), os.path.join(cartella, "files")))
    err = [f"in piu': {p}" for p in sorted(visti - set(attesi))] + [f"manca: {p}" for p in sorted(set(attesi) - visti)]
    for p in sorted(visti & set(attesi)):
        if sha256_file(os.path.join(cartella, "files", p)) != attesi[p]["sha256"]:
            err.append(f"cambiato: {p}")
    if err:
        print("Il pacchetto NON coincide col manifest:\n  " + "\n  ".join(err[:20]), file=sys.stderr)
        raise SystemExit(1)
    print(f"controllo ok: {len(attesi)} file coincidono col manifest")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--versione")
    ap.add_argument("--unita", default="asmile-001")
    ap.add_argument("--out")
    ap.add_argument("--repo", default=ASM_DEFAULT)
    ap.add_argument("--modelli", default=MODELLI_DEFAULT)
    ap.add_argument("--scrivi-origine", action="store_true", help="annota nel manifest il percorso del modello sul Mac (di norma no)")
    ap.add_argument("--controlla")
    a = ap.parse_args()
    if a.controlla:
        controlla(a.controlla)
    else:
        prepara(a)


if __name__ == "__main__":
    main()
