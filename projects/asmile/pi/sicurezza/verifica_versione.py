#!/usr/bin/env python3
"""verifica_versione.py — controllo a bordo: la versione di guida e' quella firmata da Daniele, byte per byte?

Solo libreria standard + ssh-keygen (c'e' gia' sul Pi, funziona senza rete). Controlla:
  1. firma ed25519 di manifest.json con la chiave pubblica (messa da Daniele sul Pi, root in sola lettura);
  2. ogni file del manifest esiste ed ha lo sha256 (e i byte) scritto nel manifest;
  3. non c'e' NIENTE in piu' (file, link simbolici, cartelle estranee) e il nome della cartella e' la versione del manifest.
Se qualcosa non torna: codice di uscita != 0, /data/sicurezza/stato.json con armabile=false, riga in verifica.log,
hook allarme (buzzer + messaggio da inviare a rete accesa). La guida NON si arma.

Uso:  verifica_versione.py <cartella_versione> [--pub FILE] [--stato-dir D] [--no-stato] [--solo-firma]
Codici: 0 ok | 10 firma non valida | 11 file cambiato | 12 file mancante o in piu' | 13 manifest illeggibile
        14 chiave pubblica assente | 15 cartella/versione incoerente | 16 ssh-keygen mancante
"""
import argparse, hashlib, json, os, subprocess, sys, time

PUB_DEFAULT = os.environ.get("ASMILE_PUB", "/etc/asmile/chiave_pubblica_rilascio.pub")
STATO_DIR_DEFAULT = os.environ.get("ASMILE_SIC", "/data/sicurezza")
HOOK_DEFAULT = os.environ.get("ASMILE_HOOK_ALLARME", os.path.join(os.path.dirname(os.path.abspath(__file__)), "allarme.sh"))
SSH_KEYGEN = os.environ.get("ASMILE_SSH_KEYGEN", "ssh-keygen")
PRINCIPAL, NAMESPACE = "asmile-rilascio", "asmile-release"


class Rifiuto(Exception):
    def __init__(self, codice, motivo, file_=None):
        super().__init__(motivo)
        self.codice, self.motivo, self.file = codice, motivo, file_ or []


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def verifica(cartella, pub=PUB_DEFAULT, solo_firma=False):
    """Ritorna il dict {versione, manifest_sha256, file} o alza Rifiuto."""
    real = os.path.realpath(cartella)
    man_p, sig_p, files = os.path.join(real, "manifest.json"), os.path.join(real, "manifest.json.sig"), os.path.join(real, "files")
    if not os.path.isfile(pub):
        raise Rifiuto(14, f"chiave pubblica assente: {pub}")
    if not (os.path.isfile(man_p) and os.path.isfile(sig_p) and os.path.isdir(files)):
        raise Rifiuto(12, "manca manifest.json, manifest.json.sig o files/")
    extra_top = sorted(set(os.listdir(real)) - {"manifest.json", "manifest.json.sig", "files"})
    if extra_top:
        raise Rifiuto(12, "elementi estranei nella cartella della versione", extra_top)
    raw = open(man_p, "rb").read()
    # 1) firma
    try:
        r = subprocess.run([SSH_KEYGEN, "-Y", "verify", "-f", pub, "-I", PRINCIPAL, "-n", NAMESPACE, "-s", sig_p],
                           input=raw, capture_output=True, timeout=20)
    except FileNotFoundError:
        raise Rifiuto(16, "ssh-keygen non trovato")
    except subprocess.TimeoutExpired:
        raise Rifiuto(10, "ssh-keygen: tempo scaduto")
    if r.returncode != 0:
        raise Rifiuto(10, "FIRMA NON VALIDA (manifest non firmato da Daniele o modificato)")
    try:
        m = json.loads(raw)
        voci = {v["percorso"]: v for v in m["file"]}
        ver = m["versione"]
        if m.get("formato") != 1 or len(voci) != len(m["file"]):
            raise ValueError("formato")
    except (ValueError, KeyError, TypeError):
        raise Rifiuto(13, "manifest firmato ma illeggibile")
    if os.path.basename(real) != ver:
        raise Rifiuto(15, f"la cartella si chiama {os.path.basename(real)} ma il manifest dice {ver}")
    if solo_firma:
        return {"versione": ver, "manifest_sha256": hashlib.sha256(raw).hexdigest(), "file": len(voci)}
    # 2-3) file
    visti, strani = set(), []
    for dp, dn, fn in os.walk(files):
        for n in dn + fn:
            p = os.path.join(dp, n)
            if os.path.islink(p):
                strani.append("link: " + os.path.relpath(p, files))
        for n in fn:
            p = os.path.join(dp, n)
            if not os.path.islink(p):
                visti.add(os.path.relpath(p, files))
    if strani:
        raise Rifiuto(12, "link simbolici nella versione", strani)
    in_piu, mancano = sorted(visti - set(voci)), sorted(set(voci) - visti)
    if mancano:
        raise Rifiuto(12, f"{len(mancano)} file mancanti", mancano[:20])
    if in_piu:
        raise Rifiuto(12, f"{len(in_piu)} file in piu' (non firmati)", in_piu[:20])
    cambiati = []
    for rel, v in voci.items():
        p = os.path.join(files, rel)
        if os.path.getsize(p) != v["byte"] or sha256_file(p) != v["sha256"]:
            cambiati.append(rel)
    if cambiati:
        raise Rifiuto(11, f"{len(cambiati)} file diversi dal manifest firmato", sorted(cambiati)[:20])
    return {"versione": ver, "manifest_sha256": hashlib.sha256(raw).hexdigest(), "file": len(voci)}


def scrivi_stato(stato_dir, obj, log_riga):
    try:
        os.makedirs(stato_dir, exist_ok=True)
        tmp = os.path.join(stato_dir, "stato.json.tmp")
        with open(tmp, "w") as f:
            json.dump(obj, f, indent=1)
        os.replace(tmp, os.path.join(stato_dir, "stato.json"))
        lp = os.path.join(stato_dir, "verifica.log")
        if os.path.exists(lp) and os.path.getsize(lp) > 1_000_000:
            os.replace(lp, lp + ".1")
        with open(lp, "a") as f:
            f.write(log_riga + "\n")
    except OSError as e:
        print(f"[verifica] non riesco a scrivere lo stato: {e}", file=sys.stderr)


def allarme(hook, motivo):
    if not hook or not os.path.exists(hook):
        return
    try:
        subprocess.run(["/bin/sh", hook, motivo], timeout=10, capture_output=True,
                       env=dict(os.environ, ASMILE_MOTIVO=motivo))
    except Exception:
        pass


def esegui(cartella, pub=PUB_DEFAULT, stato_dir=STATO_DIR_DEFAULT, scrivi=True, solo_firma=False, hook=HOOK_DEFAULT):
    """Come main ma ritorna il codice; usata da ab.py."""
    t = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        ris = verifica(cartella, pub, solo_firma)
        if scrivi:
            scrivi_stato(stato_dir, {"armabile": True, "codice": 0, "versione": ris["versione"], "manifest_sha256": ris["manifest_sha256"],
                                     "file": ris["file"], "cartella": os.path.realpath(cartella), "ora": t, "monotonic_s": time.monotonic()},
                         f"{t} OK versione={ris['versione']} file={ris['file']}")
        return 0, ris
    except Rifiuto as e:
        if scrivi:
            scrivi_stato(stato_dir, {"armabile": False, "codice": e.codice, "motivo": e.motivo, "file_problematici": e.file,
                                     "cartella": os.path.realpath(cartella), "ora": t},
                         f"{t} RIFIUTO codice={e.codice} {e.motivo} {e.file[:5]}")
            allarme(hook, e.motivo)
        return e.codice, {"motivo": e.motivo, "file": e.file}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cartella")
    ap.add_argument("--pub", default=PUB_DEFAULT)
    ap.add_argument("--stato-dir", default=STATO_DIR_DEFAULT)
    ap.add_argument("--no-stato", action="store_true", help="solo controllo (es. un pacchetto da installare): non tocca lo stato di guida")
    ap.add_argument("--solo-firma", action="store_true")
    a = ap.parse_args()
    codice, ris = esegui(a.cartella, a.pub, a.stato_dir, not a.no_stato, a.solo_firma)
    if codice == 0:
        print(f"[verifica] OK versione {ris['versione']} ({ris['file']} file, manifest {ris['manifest_sha256'][:12]})")
    else:
        print(f"[verifica] RIFIUTO ({codice}): {ris['motivo']}", file=sys.stderr)
        for f in ris["file"][:10]:
            print("   ", f, file=sys.stderr)
    sys.exit(codice)


if __name__ == "__main__":
    main()
