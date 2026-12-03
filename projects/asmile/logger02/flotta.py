"""Indirizzi dei logger HW3 letti da flotta.csv, che e' un file LOCALE (fuori da git).
Sicurezza (Daniele 03/12: "sui repo nessun indirizzo deve comparire"): il repo e' pubblico, quindi IP di casa, IP Tailscale
e MAC stanno solo in logger02/flotta.csv sul Mac; nel repo c'e' il modello flotta.csv.example con le stesse colonne.
Uso: from flotta import ip_a, ip_b   (logger02/ deve essere nel sys.path)."""
import csv, pathlib

FLOTTA = pathlib.Path(__file__).resolve().parent / "flotta.csv"


def riga(nome="logger02"):
    """La riga di flotta.csv per quel logger (dict), None se il file o il logger non ci sono."""
    try:
        with open(FLOTTA) as f:
            for r in csv.DictReader(f):
                if r.get("nome") == nome:
                    return r
    except OSError:
        pass
    return None


def _col(nome, col):
    r = riga(nome)
    return (r or {}).get(col) or None


def ip_a(nome="logger02"):
    """IP di casa della scheda A."""
    return _col(nome, "ip_a")


def ip_b(nome="logger02"):
    """IP di casa della scheda B."""
    return _col(nome, "ip_b")


def tailscale(nome="logger02"):
    """IP Tailscale della scheda A (vuoto se non c'e')."""
    return _col(nome, "tailscale")


def serve(valore, cosa="l'indirizzo della scheda A"):
    """Esce con un messaggio chiaro se l'indirizzo non c'e' (flotta.csv mancante)."""
    if not valore:
        raise SystemExit(f"manca {cosa}: passalo a mano o crea {FLOTTA} (modello: flotta.csv.example, file locale fuori da git)")
    return valore
