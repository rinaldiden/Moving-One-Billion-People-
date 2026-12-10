#!/usr/bin/env python3
"""prova_prima_accensione.py — TEST DI PRIMA ACCENSIONE del FRENO DI ASMILE su #001, a ruota sollevata, con Daniele alla bici.

Scrive richieste FINTE nel formato di Asmile v1.2.1 (guida.py: msg + richiesta_v1) in /run/asmile/avoid_collision.json, a 10 Hz
(Asmile scrive a ~7,5 Hz, battito 0,5 s), e poi legge cosa ha fatto il freno:
  - registro del limiter  /data/logging/limiter_v3/attivo_*.csv   (av_req, av_applicato, av_target, angolo, vince, fase, motivi)
  - log uscite del hub    /data/logging/sensors/actuators_*.csv   (righe brake pwm/free "freno_asmile: ...", stesso ms)
  - CSV unico del hub     /data/logging/sensors/sensors_*.csv     (brake_out_t_ms, brake_out_cmd, brake_out_deg)
Tutti sullo stesso orologio: CLOCK_MONOTONIC (t del limiter in s, t_ms del hub in ms).

NON tocca mai il servo direttamente: lo comanda il freno di Asmile (unico padrone di GPIO12). NON crea ne' toglie interruttori
(tranne --prova-interruttore, che sposta /data/asmile_comanda_ok per 3 s e lo rimette SEMPRE, anche con Ctrl-C).

Fasi (--fase):
  emergenza  libero 2 s -> EMERGENZA (v_obiettivo 0, a_voluta 1,5) per --durata s -> libero 4 s.  Atteso: 25 gradi in ~0,5 s
             (50 gradi/s), poi chiude a <=16,7 gradi/s finche' la ruota non si ferma (o fino a 50 se continua a girare), mai >50,
             poi rilascio fino a 0.
  dolce      come sopra ma FRENATA (a_voluta 0,5): chiude piu' piano, tiene appena la ruota rallenta.
  ombra      EMERGENZA con comanda=false. Atteso: servo FERMO, la richiesta compare nel registro (av_req) ma av_applicato=False.
Prima di partire controlla: limiter nuovo vivo e non in ombra, interruttori, e che nessun altro scriva il file (Asmile/avoid in
ombra): se qualcuno scrive, si ferma e dice cosa fare.

Uso sul Pi (come asmile):  python3 /data/prove_freno/prova_prima_accensione.py --fase emergenza --durata 6
Dopo un giro su strada:    python3 /data/prove_freno/prova_prima_accensione.py --analizza-limite [file.csv]
"""
import argparse
import csv
import glob
import json
import os
import sys
import time

AVOID = "/run/asmile/avoid_collision.json"
COMANDA_OK = "/data/asmile_comanda_ok"
LIMITER_OMBRA = "/data/limiter_ombra"
LIMITE_OMBRA = "/data/limite_velocita_ombra"
REG_LIM = "/data/logging/limiter_v3"
REG_HUB = "/data/logging/sensors"
TETTO = 50.0
BOOT = getattr(time, "CLOCK_BOOTTIME", time.CLOCK_MONOTONIC)


def scrivi(d):
    tmp = AVOID + ".prova.tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, separators=(",", ":"))
    os.replace(tmp, AVOID)


def msg(seq, livello, comanda=True):
    """formato di Asmile v1.2.1 (guida.py msg + richiesta_v1), marcato come prova."""
    m = dict(t_mono=round(time.monotonic(), 4), seq=seq, t_ms=int(time.clock_gettime(BOOT) * 1000), f=seq, comanda=comanda,
             v=None, ritardo_s=0.0, livello=None, d=None, motivo="PROVA BANCO freno di Asmile", cieco=False, v_rel=0.0,
             classe=None, fonte="prova_banco", spazio_frenata=1.0, spazio_emergenza=0.5, v_obiettivo=None, a_voluta=None,
             chi="prova", motivo_v1="prova di prima accensione", regola_v1="PROVA")
    if livello == "emergenza":
        m.update(livello="emergenza", d=3.0, v_obiettivo=0.0, a_voluta=1.5)
    elif livello == "frenata":
        m.update(livello="frenata", d=6.0, v_obiettivo=0.0, a_voluta=0.5)
    return m


def ultimo(pattern):
    f = sorted(glob.glob(pattern), key=os.path.getmtime)
    return f[-1] if f else None


def leggi_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def controlli(fase):
    ok = True
    pid = None
    for p in glob.glob("/proc/[0-9]*/cmdline"):
        try:
            c = open(p, "rb").read().replace(b"\0", b" ").decode(errors="replace")
        except OSError:
            continue
        if "speed_limiter_v3.hw" in c and "prova_prima" not in c:
            pid = p.split("/")[2]
            if "--ombra" in c:
                print("STOP: il limiter gira in --ombra (/data/limiter_ombra c'era all'ON): il servo non si muovera'."); ok = False
    if pid is None:
        print("STOP: nessun speed_limiter_v3.hw vivo: interruttore su ON?"); ok = False
    f = ultimo(os.path.join(REG_LIM, "attivo_*.csv"))
    if f is None or "vince" not in open(f).readline():
        print("STOP: il registro del limiter non ha la colonna 'vince': gira ancora il limiter VECCHIO. Interruttore OFF -> ON."); ok = False
    if fase != "ombra" and not os.path.exists(COMANDA_OK):
        print("STOP: manca %s: il freno di Asmile e' spento (e' il suo interruttore)." % COMANDA_OK); ok = False
    if os.path.exists(LIMITER_OMBRA):
        print("ATTENZIONE: c'e' %s (tutto il freno in ombra) -> vale solo all'ON successivo." % LIMITER_OMBRA)
    print("interruttori: asmile_comanda_ok=%s limiter_ombra=%s limite_velocita_ombra=%s  limiter PID=%s  registro=%s" % (
        os.path.exists(COMANDA_OK), os.path.exists(LIMITER_OMBRA), os.path.exists(LIMITE_OMBRA), pid, f))
    # nessun altro deve scrivere il file in questi secondi (Asmile o avoid_collision in ombra lo scrivono a 7 Hz)
    try:
        m0 = os.stat(AVOID).st_mtime_ns
    except OSError:
        m0 = None
    time.sleep(1.5)
    try:
        m1 = os.stat(AVOID).st_mtime_ns
    except OSError:
        m1 = None
    if m1 != m0:
        print("STOP: qualcun altro sta scrivendo %s (Asmile o avoid_collision in ombra). Prima della prova:\n"
              "   sudo mv /data/asmile_bordo /data/asmile_bordo.prova_freno && sudo systemctl stop ombra_giro\n"
              "   interruttore OFF -> ON  (camere come registratore normale, Asmile spento)\n"
              "Dopo la prova: sudo mv /data/asmile_bordo.prova_freno /data/asmile_bordo && sudo systemctl start ombra_giro"
              " && interruttore OFF -> ON" % AVOID)
        ok = False
    return ok, f


def manda(fase, durata, interruttore):
    livello = {"emergenza": "emergenza", "dolce": "frenata", "ombra": "emergenza"}[fase]
    comanda = fase != "ombra"
    piano = [("libero", 2.0, None, True), ("RICHIESTA " + livello, durata, livello, comanda), ("libero", 4.0, None, True),
             ("chiusura (comanda=false: niente ridondanza 'visione persa')", 1.0, None, False)]
    seq, t_marche, spostato = 0, {}, False
    try:
        for nome, dur, liv, com in piano:
            print(">> %s per %.1f s" % (nome, dur), flush=True)
            t0 = time.monotonic()
            t_marche[nome] = t0
            while time.monotonic() - t0 < dur:
                if interruttore and liv and not spostato and time.monotonic() - t0 >= 2.0:
                    os.rename(COMANDA_OK, COMANDA_OK + ".prova"); spostato = time.monotonic()
                    print("   interruttore TOLTO (deve rilasciare entro ~0,5 s)", flush=True)
                if spostato and spostato is not True and time.monotonic() - spostato >= 3.0:
                    os.rename(COMANDA_OK + ".prova", COMANDA_OK); spostato = True
                    print("   interruttore RIMESSO", flush=True)
                seq += 1
                scrivi(msg(seq, liv, com))
                time.sleep(0.1)
    finally:
        # asmile-sicurezza 10/12: SEMPRE, anche con Ctrl-C o errore a meta': ultima richiesta libera con comanda=false, cosi' il
        # freno non tiene/continua l'emergenza finta e non scatta la ridondanza "Asmile muto mentre comandava"
        for _ in range(3):
            try:
                seq += 1
                scrivi(msg(seq, None, False))
                break
            except Exception as e:                    # pragma: no cover
                print("   ATTENZIONE: non riesco a scrivere la richiesta di chiusura (%r): riprovo" % (e,), flush=True)
                time.sleep(0.05)
        print("   scritta richiesta finale comanda=false (libero)", flush=True)
        if spostato and os.path.exists(COMANDA_OK + ".prova") and not os.path.exists(COMANDA_OK):
            os.rename(COMANDA_OK + ".prova", COMANDA_OK)
            print("   interruttore RIMESSO", flush=True)
    return t_marche


def analizza(f_lim, t_marche, fase, durata):
    time.sleep(1.0)
    t_req = [v for k, v in t_marche.items() if k.startswith("RICHIESTA")][0]
    t_fine_req = t_req + durata
    t_fine = t_fine_req + 4.0
    righe = [r for r in leggi_csv(f_lim) if num(r.get("t")) is not None and t_req - 2.0 <= num(r["t"]) <= t_fine + 1.0]
    if not righe:
        print("NESSUNA riga del limiter nella finestra della prova: il registro e' quello giusto? (%s)" % f_lim); return False
    def t(r): return num(r["t"])
    ric = [r for r in righe if t_req <= t(r) < t_fine_req]
    ang = [(t(r), num(r["angolo"]) or 0.0) for r in righe]
    v_max = max((num(r["v"]) or 0.0) for r in ric) if ric else 0.0
    app = [r for r in ric if r.get("av_applicato") == "True"]
    a_max = max(a for _, a in ang)
    print("\n== REGISTRO DEL LIMITER (%s), %d righe" % (os.path.basename(f_lim), len(righe)))
    print("velocita' ruota durante la richiesta: max %.2f m/s (%.1f km/h)   fonti: %s" % (
        v_max, v_max * 3.6, sorted(set(r["fonte"] for r in ric))))
    print("av_req visti: %s   av_applicato: %d righe   vince: %s" % (
        sorted(set(r.get("av_req") or "-" for r in ric)), len(app),
        {k: sum(1 for r in ric if r.get("vince") == k) for k in sorted(set(r.get("vince") or "-" for r in ric))}))
    motivi = sorted(set(m for r in ric for m in (r.get("motivi") or "").split(",") if m))
    print("motivi (tetti/anti-impuntata): %s   fasi Asmile: %s" % (motivi or "-", sorted(set(r.get("av_fase") or "-" for r in ric))))
    t25 = next((tt for tt, a in ang if tt >= t_req and a >= 24.9), None)
    t_app = next((t(r) for r in app), None)
    su = [((a1 - a0) / (t1 - t0), a0) for (t0, a0), (t1, a1) in zip(ang, ang[1:]) if t1 > t0 and a1 > a0 + 1e-6]
    r_sotto = max((s for s, a in su if a < 24.5), default=0.0)
    r_sopra = max((s for s, a in su if a >= 25.5), default=0.0)
    dopo = [(tt, a) for tt, a in ang if tt >= t_fine_req]
    t_zero = next((tt for tt, a in dopo if a == 0.0), None)
    print("angolo max %.1f gradi; prima applicazione a +%s s; 25 gradi a +%s s; rampa max sotto 25: %.1f g/s, sopra 25: %.1f g/s" % (
        a_max, "-" if t_app is None else "%.2f" % (t_app - t_req), "-" if t25 is None else "%.2f" % (t25 - (t_app or t_req)),
        r_sotto, r_sopra))
    print("rilascio: angolo a 0 %s s dopo la fine della richiesta" % ("-" if t_zero is None else "%.2f" % (t_zero - t_fine_req)))
    esito = True
    def chk(cond, testo):
        nonlocal esito
        print(("  OK    " if cond else "  NO    ") + testo)
        esito = esito and cond
    print("\n== VERIFICHE")
    chk(a_max <= TETTO + 1e-6, "mai oltre il tetto di 50 gradi")
    chk(r_sotto <= 50.0 * 1.15 + 1.0 and r_sopra <= 16.7 * 1.15 + 1.0, "rampa come la VALIDA 25/11 (50 g/s sotto 25, 16,7 sopra; tolleranza ciclo)")
    if fase == "ombra":
        chk(a_max == 0.0, "in ombra il servo resta a 0")
        chk(any(r.get("av_req") == "emergenza" for r in ric) and not app, "richiesta registrata ma non applicata (comanda=false)")
    elif v_max < 0.05:
        print("  ??    RUOTA FERMA durante la richiesta: il freno di Asmile frena solo con la ruota che gira (comandano velocita' e\n"
              "        decelerazione: a bici ferma non c'e' niente da fermare). Rifai facendo girare la ruota (sotto i 5 km/h).")
        esito = False
    else:
        chk(bool(app), "richiesta di Asmile applicata (av_applicato) con l'interruttore presente")
        chk(t25 is not None, "arrivato a 25 gradi (corsa veloce)")
        chk(t_zero is not None and t_zero - t_fine_req <= 4.0, "rilasciato fino a 0 dopo la fine della richiesta")
        chk(all(r.get("vince") in ("asmile", "anti_impuntata") for r in app), "nel registro vince 'asmile' quando applicata")
    # sensor_hub: log uscite e colonne brake_out_*
    fa = ultimo(os.path.join(REG_HUB, "actuators_*.csv"))
    if fa:
        ra = []
        for r in leggi_csv(fa):
            tm = num(r.get("t_ms"))
            if tm is not None and (t_req - 2.0) * 1000 <= tm <= (t_fine + 1.0) * 1000 and "freno_asmile" in (r.get("nota") or r.get("note") or ""):
                ra.append(r)
        print("\n== SENSOR_HUB log uscite (%s): %d righe del freno di Asmile" % (os.path.basename(fa), len(ra)))
        if ra:
            vals = [num(r.get("valore") or r.get("value")) for r in ra]
            print("   primo: %s   ultimo: %s   max %.1f" % (dict(list(ra[0].items())[:5]), dict(list(ra[-1].items())[:5]),
                                                       max(v for v in vals if v is not None)))
        if fase != "ombra" and v_max >= 0.05:
            chk(bool(ra), "il sensor_hub vede gli impulsi del freno di Asmile (brake pwm/free)")
    fs = ultimo(os.path.join(REG_HUB, "sensors_*.csv"))
    if fs:
        rs = [r for r in leggi_csv(fs) if num(r.get("t_ms")) is not None and (t_req - 2.0) * 1000 <= num(r["t_ms"]) <= (t_fine + 1.0) * 1000]
        deg = [num(r.get("brake_out_deg")) for r in rs if num(r.get("brake_out_deg")) is not None]
        print("== SENSOR_HUB CSV unico (%s): %d righe, brake_out_deg max %s" % (os.path.basename(fs), len(rs), max(deg) if deg else "-"))
    print("\nESITO: %s" % ("PASSA" if esito else "DA GUARDARE"))
    return esito


def analizza_limite(path):
    path = path or ultimo(os.path.join(REG_LIM, "attivo_*.csv"))
    rr = leggi_csv(path)
    v = [(num(r["t"]), (num(r["v"]) or 0.0) * 3.6, num(r["angolo"]) or 0.0, r.get("vince"), num(r.get("lim_target")) or 0.0, r.get("fase"))
         for r in rr if num(r.get("t")) is not None]
    if not v:
        print("registro vuoto"); return
    sopra = sum(0.02 for x in v if x[1] > 20.0)
    lim = [x for x in v if x[3] == "limite"]
    print("registro %s: %d righe (%.0f s)" % (os.path.basename(path), len(v), v[-1][0] - v[0][0]))
    print("velocita' max %.1f km/h; tempo sopra 20 km/h: %.1f s" % (max(x[1] for x in v), sopra))
    if lim:
        print("limite al comando: %d cicli; primo a %.1f km/h; angolo max %.1f; fasi %s" % (
            len(lim), lim[0][1], max(x[2] for x in lim), sorted(set(x[5] for x in lim))))
    else:
        print("il limite di velocita' non ha mai frenato (ingaggio a 16,5 km/h, lavora sopra 19, tiene 20)")
    print("vince: %s" % {k: sum(1 for x in v if x[3] == k) for k in sorted(set(str(x[3]) for x in v))})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fase", choices=["emergenza", "dolce", "ombra"], default="emergenza")
    ap.add_argument("--durata", type=float, default=6.0, help="secondi di richiesta (default 6)")
    ap.add_argument("--prova-interruttore", action="store_true", help="toglie /data/asmile_comanda_ok per 3 s durante la richiesta")
    ap.add_argument("--analizza-limite", nargs="?", const="", default=None, help="dopo un giro: il limite dei 20 km/h dal registro")
    a = ap.parse_args()
    if a.analizza_limite is not None:
        return analizza_limite(a.analizza_limite or None)
    ok, f_lim = controlli(a.fase)
    if not ok:
        return 2
    print("\nDaniele alla bici, ruota sollevata, mani lontane da disco e pinza.")
    if a.fase != "ombra":
        print("Fai girare la ruota (a mano o pedalando piano, SOTTO i 5 km/h: sopra, a bici ferma, l'encoder viene scartato perche'"
              " l'IMU non vibra) e tienila girando durante la richiesta.")
    input("Invio per partire (Ctrl-C per annullare)... ")
    t_marche = manda(a.fase, a.durata, a.prova_interruttore)
    return 0 if analizza(f_lim, t_marche, a.fase, a.durata) else 1


if __name__ == "__main__":
    sys.exit(main())
