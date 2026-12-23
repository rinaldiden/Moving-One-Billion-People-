#!/usr/bin/env python3
"""run_all.py — suite unica di Asmile (V-23): trova tutti i test_*.py, li esegue, salva l'esito.

Uso:  python3 verify/run_all.py [--timeout 120] [--python /usr/bin/python3] [--solo SOTTOSTRINGA] [--elenco]
Scrive verify/results/tests_<data>.json (+ .md di riassunto). Esce 0 solo se nessun file e' fail o could-not-run.

Regole (tutte nel codice, non nelle intenzioni):
- Discovery: tutti i test_*.py del progetto, tranne copie in pi/autonomous/proposte/ (si tiene SOLO l'ultima
  cartella asmile_v*), dati locali (asmile-loggers*, terabox), ambienti (.venv, site-packages, node_modules),
  componenti di terzi (managed_components) e la Fonderia.
- Senza hardware: un file che importa moduli I2C/SPI/UART/GPIO/camera/BLE o apre /dev/{tty,i2c,spidev,gpiochip,video}
  NON viene eseguito: esito `skipped` col motivo. (Mai muovere un servo o un motore da una suite.)
  Stesso trattamento per ssh/sudo/Telegram/posta: non si parla col mondo da qui.
- Esiti per file: pass | fail | skipped | could-not-run. `could-not-run` (dipendenza mancante, timeout, errore di
  raccolta, nessun test trovato) NON e' mai pass e fa uscire con codice 1.
- Le cartelle in proposte/asmile_v* sono overlay parziali: i loro test vogliono la radice del sorgente completo
  (--radice-sorgente o ASMILE_RADICE_SORGENTE, sola lettura, privata). Senza, quei test sono could-not-run: mai pass.
- pytest per primo; se non raccoglie nulla il file e' provato come script (python file.py: i test di Asmile sono spesso script con assert).
"""
import argparse, datetime, fnmatch, hashlib, json, os, re, subprocess, sys, time

QUI = os.path.dirname(os.path.abspath(__file__))
PROGETTO = os.path.dirname(QUI)
OUT_DEFAULT = os.path.join(QUI, "results")
ESCLUDI_DIR = {".git", ".venv", "venv", "site-packages", "node_modules", "managed_components", "__pycache__",
               "asmile-loggers", "asmile-loggers.noindex", "terabox", "fonderia", "runs"}
PROPOSTE = os.path.join("pi", "autonomous", "proposte")

HW_IMPORT = re.compile(r"^\s*(?:import|from)\s+(smbus2?|spidev|lgpio|RPi|serial|pigpio|gpiozero|picamera2|pyvesc|bluepy|bleak|can)\b", re.M)
HW_DEV = re.compile(r"/dev/(?:tty\w*|i2c-?\w*|spidev[\w.]*|gpiochip\w*|video\w*|serial\w*)")
MONDO = re.compile(r"\bssh\s+\S|scrivi_a_daniele|propose_send|smtplib|api\.telegram\.org|[\"']sudo[\"']|\bsudo\s+\S")


def ultima_versione(proposte_dir):
    """Cartella asmile_v<a>_<b>_<c> piu' recente (confronto numerico), o None."""
    best, bk = None, None
    try:
        nomi = os.listdir(proposte_dir)
    except OSError:
        return None
    for n in nomi:
        m = re.fullmatch(r"asmile_v(\d+)_(\d+)_(\d+)", n)
        if m and os.path.isdir(os.path.join(proposte_dir, n)):
            k = tuple(int(x) for x in m.groups())
            if bk is None or k > bk:
                best, bk = n, k
    return best


def scopri(radice=PROGETTO):
    ultima = ultima_versione(os.path.join(radice, PROPOSTE))
    trovati = []
    for dp, dn, fn in os.walk(radice):
        rel = os.path.relpath(dp, radice)
        dn[:] = sorted(d for d in dn if d not in ESCLUDI_DIR)
        if rel.startswith(PROPOSTE):
            parti = rel.split(os.sep)
            quarta = parti[3] if len(parti) > 3 else None
            if quarta is not None and quarta != ultima:
                dn[:] = []
                continue
        for f in sorted(fn):
            if fnmatch.fnmatch(f, "test_*.py"):
                trovati.append(os.path.relpath(os.path.join(dp, f), radice))
    return sorted(trovati), ultima


def motivo_skip(path_assoluto):
    try:
        src = open(path_assoluto, encoding="utf-8", errors="replace").read()
    except OSError as e:
        return None
    m = HW_IMPORT.search(src)
    if m:
        return "richiede hardware: import %s" % m.group(1)
    m = HW_DEV.search(src)
    if m:
        return "richiede hardware: %s" % m.group(0)
    m = MONDO.search(src)
    if m:
        return "parla col mondo esterno: %s" % m.group(0).strip()
    return None


def scegli_python(richiesto):
    for p in [richiesto, sys.executable, "/usr/bin/python3"]:
        if not p:
            continue
        try:
            r = subprocess.run([p, "-c", "import pytest"], capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if r.returncode == 0:
            return p
    return None


def coda(txt, n=600):
    txt = (txt or "").strip()
    return txt[-n:]


def _cartella_proposta(rel):
    """pi/autonomous/proposte/asmile_vX_Y_Z se il file sta li' sotto, altrimenti None."""
    parti = rel.split(os.sep)
    if rel.startswith(PROPOSTE) and len(parti) > 3:
        return os.sep.join(parti[:4])
    return None


def esegui_file(py, rel, timeout, radice_sorgente=None):
    ass = os.path.join(PROGETTO, rel)
    cwd = os.path.dirname(ass)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", ASMILE_VERIFY="1", PYTHONPATH=cwd + os.pathsep + PROGETTO)
    t0 = time.time()
    try:
        r = subprocess.run([py, "-m", "pytest", "-q", "-x", "--no-header", "-p", "no:cacheprovider", ass],
                           cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
        modo = "pytest"
        out = (r.stdout or "") + (r.stderr or "")
        # nessun test raccolto, o (per i test di una proposta) import non risolto perche' vogliono la radice sorgente
        # come argomento: si provano come script, passando la cartella della proposta come radice.
        proposta = _cartella_proposta(rel)
        riprova = r.returncode == 5 or (proposta and r.returncode != 0 and ("ERROR collecting" in out or "ImportError while importing" in out))
        if riprova:
            argv = [py, ass] + ([radice_sorgente or os.path.join(PROGETTO, proposta)] if proposta else [])
            r = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
            modo = "script"
            out = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return {"esito": "could-not-run", "motivo": "timeout %ds" % timeout, "s": round(time.time() - t0, 1)}
    s = round(time.time() - t0, 1)
    rc = r.returncode
    if rc == 0:
        n = re.search(r"(\d+) passed", out)
        sk = re.search(r"(\d+) skipped", out)
        if modo == "pytest" and sk and not n:
            return {"esito": "skipped", "motivo": "tutti i test saltati dal file: " + sk.group(0), "s": s, "modo": modo}
        return {"esito": "pass", "modo": modo, "s": s, "test": int(n.group(1)) if n else None,
                "saltati_nel_file": int(sk.group(1)) if sk else 0}
    mod = re.search(r"(ModuleNotFoundError|ImportError)[^\n]*", out)
    if mod and ("error during collection" in out or "Traceback" in out and modo == "script" or "ERROR collecting" in out):
        return {"esito": "could-not-run", "motivo": mod.group(0)[:200], "s": s, "modo": modo}
    if rc == 2 and ("error during collection" in out or "ERROR collecting" in out):
        return {"esito": "could-not-run", "motivo": "errore di raccolta pytest", "s": s, "modo": modo, "coda": coda(out)}
    if rc == 4:
        return {"esito": "could-not-run", "motivo": "uso pytest errato", "s": s, "modo": modo, "coda": coda(out)}
    if modo == "script" and re.search(r"the following arguments are required", out):
        return {"esito": "could-not-run", "motivo": "e' uno strumento che chiede argomenti/dati (" + re.search(r"required: ([^\n]*)", out).group(1) + ")", "s": s, "modo": modo}
    f = re.search(r"(\d+) failed", out)
    return {"esito": "fail", "modo": modo, "s": s, "rc": rc, "test_falliti": int(f.group(1)) if f else None, "coda": coda(out)}


def sha_file(p):
    with open(p, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()[:16]


def git_testa():
    try:
        h = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROGETTO, capture_output=True, text=True, timeout=20).stdout.strip()
        d = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=PROGETTO, capture_output=True, text=True, timeout=60).stdout
        return h, len([l for l in d.splitlines() if l.strip()])
    except (OSError, subprocess.TimeoutExpired):
        return None, None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--python", default=None)
    ap.add_argument("--radice-sorgente", default=os.environ.get("ASMILE_RADICE_SORGENTE"),
                    help="radice del sorgente COMPLETO della versione in prova (le cartelle in proposte/ sono overlay parziali; "
                         "i test della proposta la vogliono come argomento). Solo lettura. Il percorso non finisce nel risultato.")
    ap.add_argument("--solo", default=None, help="solo i file il cui percorso contiene questa stringa")
    ap.add_argument("--elenco", action="store_true", help="mostra cosa verrebbe eseguito e salta, senza eseguire")
    ap.add_argument("--out", default=OUT_DEFAULT)
    ap.add_argument("--data", default=datetime.date.today().isoformat())
    a = ap.parse_args(argv)
    files, ultima = scopri()
    if a.solo:
        files = [f for f in files if a.solo in f]
    py = scegli_python(a.python)
    if py is None and not a.elenco:
        print("nessun interprete con pytest trovato", file=sys.stderr)
        return 3
    testa, sporchi_prima = git_testa()
    risultati = []
    for i, rel in enumerate(files, 1):
        mot = motivo_skip(os.path.join(PROGETTO, rel))
        if mot:
            r = {"esito": "skipped", "motivo": mot}
        elif a.elenco:
            r = {"esito": "da-eseguire"}
        else:
            r = esegui_file(py, rel, a.timeout, a.radice_sorgente)
        r["file"] = rel
        risultati.append(r)
        print("[%d/%d] %-13s %s %s" % (i, len(files), r["esito"], rel, r.get("motivo", "")), flush=True)
    conta = {}
    for r in risultati:
        conta[r["esito"]] = conta.get(r["esito"], 0) + 1
    _, sporchi_dopo = git_testa()
    doc = {"data": a.data, "ora": datetime.datetime.now().isoformat(timespec="seconds"), "git_testa": testa,
           "python": py, "radice_sorgente_data": bool(a.radice_sorgente), "ultima_versione_proposte": ultima, "timeout_s": a.timeout, "totale_file": len(files),
           "conteggio": conta, "file_modificati_dalla_suite": (None if sporchi_prima is None else sporchi_dopo - sporchi_prima),
           "run_all_sha256": sha_file(os.path.abspath(__file__)), "file": risultati}
    if not a.elenco:
        os.makedirs(a.out, exist_ok=True)
        base = os.path.join(a.out, "tests_%s" % a.data)
        with open(base + ".json", "w") as f:
            json.dump(doc, f, indent=1, ensure_ascii=False)
        with open(base + ".md", "w") as f:
            f.write("# Suite unica Asmile %s (git %s)\n\n%s\n\nFile: %d. Esiti: %s\n\n" % (a.data, testa, "Ultima versione in proposte/: %s" % ultima, len(files), conta))
            for esito in ("fail", "could-not-run", "skipped"):
                f.write("## %s\n" % esito)
                for r in risultati:
                    if r["esito"] == esito:
                        f.write("- `%s` %s\n" % (r["file"], r.get("motivo", "")))
                f.write("\n")
    print("\nESITO:", conta)
    return 0 if not (conta.get("fail") or conta.get("could-not-run")) else 1


if __name__ == "__main__":
    sys.exit(main())
