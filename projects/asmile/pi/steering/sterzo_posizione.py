#!/usr/bin/env python3
"""sterzo_posizione.py — #001: ULTIMA POSIZIONE dello sterzo salvata in /data e ricontrollata all'avvio (Daniele 08/12).

Perche': dall'08/12 l'unico AMT22 sta sull'uscita della 1:5 e sul manubrio non c'e' piu' nessun encoder. Se l'encoder perde lo
zero, slitta sull'albero o la cinghia viene rimontata spostata, il Pi non avrebbe modo di accorgersene. Allora:
  - il daemon SPI (amt22_spi_sterzo.py) salva la posizione in /data/sterzo_ultima_pos_<unita>.json mentre gira (quando cambia di
    almeno 1 grado di manubrio, al massimo ogni 2 s) e quando si ferma;
  - all'avvio legge l'encoder da FERMO e la confronta con quella salvata: se differisce di piu' di SOGLIA_GRADI di manubrio,
    o manca, o e' di un'altra epoca, scrive lo stato "NON OK" in /tmp/sterzo_posizione_stato.json;
  - chi comanda il motore (sterzo_fluido_001, impulso_verso_001, vesc_return_centro_001) chiama via_libera(cal) e RIFIUTA se lo
    stato non e' OK (o e' di un altro avvio del Pi, o del daemon che non gira piu').
  - Daniele guarda il manubrio e, se la lettura torna, conferma a mano:  python3 sterzo_posizione.py conferma
Niente salto di dente da controllare (Daniele: "il dente non lo facciamo saltare"): qui si guarda solo la posizione all'avvio.

Uso:  python3 sterzo_posizione.py stato       (sola lettura)
      python3 sterzo_posizione.py conferma    (Daniele alla bici: scrive "confermo" dopo aver guardato il manubrio)
Solo json/os/time: gira sul Pi senza dipendenze nuove.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sterzo_calib as SC

UNITA = "asmile-001"
DATA_DIR = "/data"
STATO = "/tmp/sterzo_posizione_stato.json"
ENC_T = "/tmp/encoder_steer_t"          # "pos t_monotonic t_boot_ms seq n_err pid" scritto dal daemon SPI
SOGLIA_GRADI = 5.0                      # gradi di MANUBRIO fra salvata e letta all'avvio: oltre = avviso e rifiuto (DA DECIDERE con Daniele)
SALVA_OGNI_GRADI = 1.0                  # il daemon salva se la posizione cambia di almeno questo...
SALVA_MIN_S = 2.0                       # ...e non piu' spesso di cosi' (scritture su SD)
FRESCO_S = 0.1                          # lettura del daemon piu' vecchia = encoder non letto


def file_pos(unita=UNITA, data_dir=None):
    return os.path.join(data_dir or DATA_DIR, f"sterzo_ultima_pos_{unita}.json")


def boot_id():
    try:
        return open("/proc/sys/kernel/random/boot_id").read().strip()
    except OSError:
        return "sconosciuto"


def _scrivi_atomico(path, d, sync=True):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f)
        if sync:
            f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


def carica(unita=UNITA, data_dir=None):
    try:
        with open(file_pos(unita, data_dir)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def salva(raw, cal=None, unita=UNITA, data_dir=None, perche="giro"):
    """Salva la posizione (raw encoder) con epoca e ora. Mai eccezioni verso il daemon: ritorna True/False."""
    try:
        _scrivi_atomico(file_pos(unita, data_dir), dict(raw=int(raw), epoca=(cal or {}).get("epoca"), t_wall=round(time.time(), 3),
                                                         quando=time.strftime("%Y-%m-%dT%H:%M:%S"), perche=perche))
        return True
    except OSError:
        return False


def differenza_gradi(raw, salvato, cal):
    """gradi di manubrio fra due letture (encoder sulla 1:5: niente giro avvolto, differenza diretta)."""
    return abs(SC.passi(int(raw), cal) - SC.passi(int(salvato), cal)) * SC.gradi_per_passo(cal)


def controlla_avvio(raw, cal, salvato, soglia_gradi=SOGLIA_GRADI):
    """(ok, perche) per la posizione letta all'avvio. cal = calib di bordo (None se l'epoca non e' completa)."""
    if cal is None:
        return False, "calib sterzo non valida (epoca incompleta o assente): il motore non si muove, la lettura si'"
    if salvato is None:
        return False, "nessuna posizione salvata (primo avvio dopo il montaggio?): guarda il manubrio e conferma a mano"
    if salvato.get("epoca") != cal.get("epoca"):
        return False, f"posizione salvata nell'epoca {salvato.get('epoca')!r}, oggi {cal.get('epoca')!r}: conferma a mano"
    dg = differenza_gradi(raw, salvato["raw"], cal)
    if dg > soglia_gradi:
        return False, (f"encoder {raw} contro {salvato['raw']} salvato il {salvato.get('quando')}: {dg:.1f} gradi di manubrio "
                       f"(> {soglia_gradi:g}). Encoder slittato, zero perso o manubrio girato a Pi spento? Guarda e conferma a mano")
    return True, f"posizione {raw} uguale alla salvata entro {dg:.1f} gradi di manubrio"


def scrivi_stato(ok, perche, raw=None, salvato=None, pid=None, confermato=False, path=STATO):
    d = dict(ok=bool(ok), perche=perche, raw_avvio=raw, raw_salvato=(salvato or {}).get("raw"), boot_id=boot_id(),
             pid_daemon=pid if pid is not None else os.getpid(), confermato=confermato, t_wall=round(time.time(), 3),
             quando=time.strftime("%Y-%m-%dT%H:%M:%S"))
    _scrivi_atomico(path, d, sync=False)
    return d


def leggi_daemon(path=ENC_T):
    """(pos, eta_s, pid) dall'ultima riga del daemon SPI, o None."""
    try:
        with open(path) as f:
            x = f.readline().split()
        pos, t = int(x[0]), float(x[1])
        pid = int(x[5]) if len(x) > 5 else None
        return pos, time.monotonic() - t, pid
    except (OSError, ValueError, IndexError):
        return None


def _vivo(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0); return True
    except PermissionError:
        return True
    except OSError:
        return False


def via_libera(cal, path=STATO, enc_t=ENC_T):
    """(ok, perche) per chi comanda il motore: stato del daemon OK (o confermato) in QUESTO avvio del Pi, daemon vivo, lettura fresca."""
    try:
        with open(path) as f:
            st = json.load(f)
    except (OSError, ValueError):
        return False, f"manca {path}: il daemon SPI (amt22_spi_sterzo.py) non ha fatto il controllo d'avvio"
    if st.get("boot_id") != boot_id():
        return False, "stato della posizione di un altro avvio del Pi: rifiuto"
    if not st.get("ok"):
        return False, f"posizione all'avvio NON OK: {st.get('perche')} -> python3 sterzo_posizione.py conferma"
    d = leggi_daemon(enc_t)
    if d is None or d[1] > FRESCO_S:
        return False, "encoder sterzo non letto dal daemon SPI (vecchio o assente): rifiuto"
    if st.get("pid_daemon") and d[2] and st["pid_daemon"] != d[2] and not st.get("confermato"):
        return False, "il daemon SPI e' ripartito dopo il controllo d'avvio: rifiuto (riavviarlo da fermo rifa' il controllo)"
    return True, st.get("perche", "")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    modo = argv[0] if argv else "stato"
    try:
        cal = SC.calib_bordo(UNITA)
    except SC.CalibSterzoErrore as e:
        cal = None; print(f"calib sterzo: {e}")
    if modo == "stato":
        try:
            print(json.dumps(json.load(open(STATO)), indent=1))
        except (OSError, ValueError):
            print(f"nessuno stato in {STATO}")
        print("ultima salvata:", carica())
        d = leggi_daemon()
        print("lettura daemon:", d if d is None else f"pos {d[0]} ({d[1] * 1000:.0f} ms fa)")
        if cal:
            print("via libera:", via_libera(cal))
        return
    if modo != "conferma":
        sys.exit("uso: sterzo_posizione.py stato|conferma")
    if cal is None:
        sys.exit("conferma rifiutata: prima la calib sterzo valida (epoca completa e /data/steering_limits)")
    if not sys.stdin.isatty():
        sys.exit("stdin non e' un terminale: la conferma la scrive Daniele a mano")
    d = leggi_daemon()
    if d is None or d[1] > FRESCO_S:
        sys.exit("encoder non letto dal daemon SPI: avvialo prima")
    p0 = d[0]
    time.sleep(1.0)
    d1 = leggi_daemon()
    if d1 is None or abs(d1[0] - p0) > SC.passi_da_gradi_manubrio(0.2, cal):
        sys.exit("manubrio in movimento: tienilo fermo e ripeti")
    print(f"encoder {d1[0]} = {SC.gradi(d1[0], cal):+.1f} gradi di manubrio dal centro ({'destra' if SC.gradi(d1[0], cal) > 0 else 'sinistra'})")
    print("GUARDA il manubrio: e' davvero li'? (dritto = 0; finecorsa a circa +-50)")
    if input("scrivi 'confermo' se la lettura torna (altro = no): ").strip().lower() != "confermo":
        sys.exit("non confermato: niente motore. Se non torna: rifare set-zero / epoca con Daniele")
    salva(d1[0], cal, perche="conferma Daniele")
    scrivi_stato(True, f"confermato a mano da Daniele a {d1[0]}", raw=d1[0], salvato=carica(), pid=d1[2], confermato=True)
    print("confermato: stato OK, posizione salvata")


if __name__ == "__main__":
    main()
