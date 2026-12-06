#!/usr/bin/env python3
"""ab.py — A/B su UN solo Pi: versioni immutabili su /data + ritorno automatico alla "buona".

  /data/asmile/versioni/<ver>/   copie immutabili (manifest + firma + files/), scritte una volta sola
  /data/asmile/attiva  -> versioni/<ver>   quella che i servizi lanciano (via avvia_attiva.sh)
  /data/asmile/buona   -> versioni/<ver>   l'ultima che ha passato il controllo E N minuti di funzionamento sano
  /data/asmile/prova.json                  stato della versione in prova (minuti sani, avvii, motivo)

Comandi (tutti da root sul Pi; nessuno riavvia il Pi o i servizi):
  installa <cartella_pacchetto>   solo da FERMO (interruttore OFF + ruota ferma); verifica firma+hash, copia in una cartella
                                  NUOVA, riverifica, la rende di sola lettura, poi sposta "attiva". Non tocca mai le altre versioni.
  ripristina                      attiva = buona (solo da FERMO).
  avvio                           al boot: se attiva non passa il controllo -> buona; se in prova e troppi avvii senza conferma -> buona.
  sorveglia [--loop]              in prova: controlla firma/hash, servizi, limiter; dopo N minuti sani promuove a "buona";
                                  al primo guasto torna da sola alla "buona".
  stato
Variabili (per la prova a banco): ASMILE_BASE ASMILE_SIC ASMILE_RUN ASMILE_PUB ASMILE_SYSTEMCTL ASMILE_BUONA_MIN
ASMILE_UNITA (servizi che devono restare sani) ASMILE_UNITA_GUASTO (servizi che, se caduti, bocciano la versione).
"""
import argparse, json, os, shutil, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verifica_versione as vv
import modo

BASE = os.environ.get("ASMILE_BASE", "/data/asmile")
SIC = os.environ.get("ASMILE_SIC", "/data/sicurezza")
PUB = os.environ.get("ASMILE_PUB", "/etc/asmile/chiave_pubblica_rilascio.pub")
OBBLIGATORIO = os.environ.get("ASMILE_OBBLIG", "/etc/asmile/controllo_obbligatorio")
SYSTEMCTL = os.environ.get("ASMILE_SYSTEMCTL", "systemctl")
BUONA_MIN = float(os.environ.get("ASMILE_BUONA_MIN", "10"))
MAX_AVVII_PROVA = int(os.environ.get("ASMILE_MAX_AVVII", "3"))
UNITA_SANE = [u for u in os.environ.get("ASMILE_UNITA", "sensor_hub.service,master_switch.service").split(",") if u]
UNITA_GUASTO = [u for u in os.environ.get("ASMILE_UNITA_GUASTO",
                "sensor_hub.service,master_switch.service,ombra_giro.service,speed_limiter_v3.service").split(",") if u]
STATO_LIMITER = os.environ.get("ASMILE_STATO_LIMITER", "/run/speed_limiter_v3.state")
VERS = os.path.join(BASE, "versioni")
PROVA = os.path.join(BASE, "prova.json")


def log(msg):
    print("[ab]", msg)
    try:
        os.makedirs(SIC, exist_ok=True)
        with open(os.path.join(SIC, "ab.log"), "a") as f:
            f.write(time.strftime("%F %T ") + msg + "\n")
    except OSError:
        pass


def link(nome):
    try:
        return os.path.basename(os.readlink(os.path.join(BASE, nome)))
    except OSError:
        return None


def imposta_link(nome, ver):
    """Atomico: o vale il vecchio o il nuovo, mai niente in mezzo."""
    tmp = os.path.join(BASE, f".{nome}.nuovo")
    try:
        os.unlink(tmp)
    except OSError:
        pass
    os.symlink(os.path.join("versioni", ver), tmp)
    os.replace(tmp, os.path.join(BASE, nome))


def leggi_prova():
    try:
        return json.load(open(PROVA))
    except (OSError, ValueError):
        return {}


def scrivi_prova(p):
    tmp = PROVA + ".tmp"
    with open(tmp, "w") as f:
        json.dump(p, f, indent=1)
    os.replace(tmp, PROVA)


def controlla(ver, scrivi):
    cod, ris = vv.esegui(os.path.join(VERS, ver), PUB, SIC, scrivi=scrivi)
    return cod == 0, ris


def sistemctl(*a):
    try:
        return subprocess.run([SYSTEMCTL] + list(a), capture_output=True, text=True, timeout=20)
    except Exception:
        return None


def chattr(*a):
    """Best effort: su ext4 (il Pi) rende immutabile; dove chattr non c'e' (Mac) resta il solo chmod."""
    try:
        subprocess.run(["chattr"] + list(a), capture_output=True)
    except OSError:
        pass


def rendi_immutabile(d, definitivo=False):
    """Prima del rename: tutto in sola lettura TRANNE la cartella radice (per spostarla serve poterla scrivere).
    Dopo il rename (definitivo=True): anche la radice, poi chattr +i (ext4; dove manca resta il chmod)."""
    for dp, dn, fn in os.walk(d, topdown=False):
        for f in fn:
            p = os.path.join(dp, f)
            os.chmod(p, 0o555 if os.stat(p).st_mode & 0o111 else 0o444)
        if dp != d or definitivo:
            os.chmod(dp, 0o555)
    if definitivo:
        chattr("-R", "+i", d)


def rendi_cancellabile(d):
    chattr("-R", "-i", d)
    for dp, dn, fn in os.walk(d):
        os.chmod(dp, 0o755)
        for f in fn:
            try:
                os.chmod(os.path.join(dp, f), 0o644)
            except OSError:
                pass


# ------------------------------------------------------------------ installa
def installa(pkg):
    ok, perche = modo.fermo_ok()
    if not ok:
        log(f"RIFIUTO installazione: non sono da FERMO ({perche})")
        return 30
    pr = leggi_prova()
    if pr.get("stato") == "in_prova":
        log(f"RIFIUTO: la versione {pr.get('versione')} e' ancora in prova; aspetta la conferma o il ritorno alla buona")
        return 31
    cod, ris = vv.esegui(pkg, PUB, SIC, scrivi=False)
    if cod != 0:
        log(f"RIFIUTO pacchetto: {ris['motivo']} {ris['file'][:5]}")
        vv.allarme(vv.HOOK_DEFAULT, "installazione rifiutata: " + ris["motivo"])
        return 40
    ver = ris["versione"]
    dest = os.path.join(VERS, ver)
    if os.path.exists(dest):
        log(f"RIFIUTO: la versione {ver} esiste gia' (le versioni non si riscrivono: serve un nome nuovo)")
        return 41
    os.makedirs(VERS, exist_ok=True)
    tot = sum(v["byte"] for v in json.load(open(os.path.join(pkg, "manifest.json")))["file"])
    if shutil.disk_usage(BASE).free < 2 * tot + 50_000_000:
        log("RIFIUTO: spazio insufficiente su /data")
        return 42
    cantiere = os.path.join(VERS, ".in_corso", ver)
    if os.path.exists(os.path.dirname(cantiere)):
        rendi_cancellabile(os.path.dirname(cantiere)); shutil.rmtree(os.path.dirname(cantiere))
    os.makedirs(os.path.dirname(cantiere))
    try:
        shutil.copytree(os.path.realpath(pkg), cantiere, symlinks=False)
        cod, ris2 = vv.esegui(cantiere, PUB, SIC, scrivi=False)      # la COPIA, non l'originale
        if cod != 0:
            raise RuntimeError("la copia non passa il controllo: " + ris2["motivo"])
        for v in json.load(open(os.path.join(cantiere, "manifest.json")))["file"]:
            os.chmod(os.path.join(cantiere, "files", v["percorso"]), 0o755 if v["eseguibile"] else 0o644)
        rendi_immutabile(cantiere)
        os.sync() if hasattr(os, "sync") else None
        os.rename(cantiere, dest)
        rendi_immutabile(dest, definitivo=True)
    except Exception as e:
        log(f"ERRORE installazione {ver}: {e}; non cambio niente")
        rendi_cancellabile(os.path.dirname(cantiere)); shutil.rmtree(os.path.dirname(cantiere), ignore_errors=True)
        return 43
    shutil.rmtree(os.path.dirname(cantiere), ignore_errors=True)
    prec = link("attiva")
    if link("buona") is None and prec and controlla(prec, False)[0]:
        imposta_link("buona", prec)
        log(f"nessuna 'buona' prima: assumo {prec} (controllata ma NON provata sul campo)")
    scrivi_prova({"stato": "in_prova", "versione": ver, "precedente": prec, "sano_s": 0.0, "avvii": 0,
                  "installata": time.strftime("%F %T"), "restart_base": {}})
    imposta_link("attiva", ver)
    log(f"INSTALLATA {ver} ({ris['file']} file); attiva={ver}, buona={link('buona')}. I servizi la useranno al prossimo avvio: "
        f"nessun riavvio fatto. Diventa 'buona' dopo {BUONA_MIN:g} min sani.")
    return 0


def ripristina():
    ok, perche = modo.fermo_ok()
    if not ok:
        log(f"RIFIUTO ripristino manuale: non sono da FERMO ({perche})")
        return 30
    return 0 if torna_alla_buona("ripristino manuale") else 20


# ------------------------------------------------------------------ rollback
def torna_alla_buona(motivo):
    b, a = link("buona"), link("attiva")
    if b is None or not controlla(b, False)[0]:
        log(f"ROLLBACK IMPOSSIBILE ({motivo}): nessuna versione buona valida -> guida NON armata")
        if a:
            controlla(a, True)           # scrive stato armabile=false col motivo vero
        pr = leggi_prova(); pr.update({"stato": "respinta_senza_buona", "motivo": motivo}); scrivi_prova(pr)
        vv.allarme(vv.HOOK_DEFAULT, f"{motivo}; nessuna versione buona: guida non armata")
        return False
    if a != b:
        imposta_link("attiva", b)
    pr = leggi_prova()
    pr.update({"stato": "respinta" if a != b else pr.get("stato", "ok"), "respinta": a, "motivo": motivo, "tornata_a": b,
               "quando": time.strftime("%F %T")})
    scrivi_prova(pr)
    controlla(b, True)                    # stato.json: armabile con la buona
    log(f"ROLLBACK: {a} -> {b} ({motivo})")
    vv.allarme(vv.HOOK_DEFAULT, f"versione {a} respinta ({motivo}): tornato a {b}")
    return True


# ------------------------------------------------------------------ boot
def avvio():
    a = link("attiva")
    if a is None:
        if os.path.exists(OBBLIGATORIO):
            log("nessuna versione attiva e il controllo e' obbligatorio: guida NON armata")
            vv.scrivi_stato(SIC, {"armabile": False, "codice": 12, "motivo": "nessuna versione attiva"}, "RIFIUTO nessuna versione attiva")
            return 20
        log("nessuna versione installata: modo storico (controllo non ancora obbligatorio)")
        return 0
    ok, ris = controlla(a, True)
    if not ok:
        return 0 if torna_alla_buona(f"controllo fallito al boot: {ris['motivo']}") else 20
    pr = leggi_prova()
    if pr.get("stato") == "in_prova" and pr.get("versione") == a:
        pr["avvii"] = pr.get("avvii", 0) + 1
        scrivi_prova(pr)
        if pr["avvii"] > MAX_AVVII_PROVA:
            return 0 if torna_alla_buona(f"{pr['avvii']} avvii in prova senza conferma (blocchi o riavvii)") else 20
    log(f"avvio: attiva={a} controllata ok")
    return 0


# ------------------------------------------------------------------ sorveglianza
def unita_caduta():
    for u in UNITA_GUASTO:
        r = sistemctl("is-failed", u)
        if r is not None and r.returncode == 0:
            return f"servizio {u} caduto"
    try:
        if '"CADUTO"' in open(STATO_LIMITER).read():
            return "speed_limiter caduto (stato CADUTO)"
    except OSError:
        pass
    return None


def restart_attuali():
    out = {}
    for u in UNITA_GUASTO:
        r = sistemctl("show", "-p", "NRestarts", "--value", u)
        try:
            out[u] = int((r.stdout or "").strip()) if r is not None else 0
        except ValueError:
            out[u] = 0
    return out


def sorveglia_una_volta(dt):
    pr = leggi_prova()
    if pr.get("stato") != "in_prova":
        return "nulla"
    a = link("attiva")
    if a != pr.get("versione"):
        return "nulla"
    ok, ris = controlla(a, True)
    if not ok:
        torna_alla_buona(f"controllo fallito in prova: {ris['motivo']}")
        return "rollback"
    guasto = unita_caduta()
    rs = restart_attuali()
    if not pr.get("restart_base"):
        pr["restart_base"] = rs
    elif any(rs.get(u, 0) > pr["restart_base"].get(u, 0) for u in rs):
        guasto = guasto or "un servizio si e' riavviato da solo durante la prova"
    if guasto:
        torna_alla_buona(guasto)
        return "rollback"
    sani = True
    for u in UNITA_SANE:
        r = sistemctl("is-active", u)
        if r is None or r.returncode != 0:
            sani = False
    if sani:
        pr["sano_s"] = pr.get("sano_s", 0.0) + dt
    if pr["sano_s"] >= BUONA_MIN * 60:
        imposta_link("buona", a)
        pr.update({"stato": "confermata", "confermata": time.strftime("%F %T")})
        scrivi_prova(pr)
        log(f"CONFERMATA {a}: {pr['sano_s']/60:.1f} min sani -> buona={a}")
        return "confermata"
    scrivi_prova(pr)
    return "in_prova"


def sorveglia(loop, intervallo):
    if not loop:
        print(sorveglia_una_volta(intervallo)); return 0
    t = time.monotonic()
    while True:
        time.sleep(intervallo)
        n = time.monotonic()
        r = sorveglia_una_volta(min(n - t, 2 * intervallo)); t = n
        if r in ("confermata", "rollback"):
            log(f"sorveglianza finita: {r}")
            time.sleep(intervallo * 6)       # poi resta a guardare solo il controllo del boot; evita il giro a vuoto


def stato():
    print(json.dumps({"attiva": link("attiva"), "buona": link("buona"), "prova": leggi_prova(),
                      "versioni": sorted(x for x in os.listdir(VERS) if not x.startswith(".")) if os.path.isdir(VERS) else [],
                      "modo": modo.leggi_modo()}, indent=1))
    return 0


def main():
    ap = argparse.ArgumentParser()
    s = ap.add_subparsers(dest="c", required=True)
    s.add_parser("installa").add_argument("pacchetto")
    for n in ("ripristina", "avvio", "stato"):
        s.add_parser(n)
    sv = s.add_parser("sorveglia")
    sv.add_argument("--loop", action="store_true")
    sv.add_argument("--intervallo", type=float, default=10.0)
    a = ap.parse_args()
    r = {"installa": lambda: installa(a.pacchetto), "ripristina": ripristina, "avvio": avvio, "stato": stato,
         "sorveglia": lambda: sorveglia(a.loop, a.intervallo)}[a.c]()
    sys.exit(r or 0)


if __name__ == "__main__":
    main()
