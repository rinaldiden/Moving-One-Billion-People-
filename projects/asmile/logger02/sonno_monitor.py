#!/usr/bin/env python3
"""sonno_monitor.py — Daniele 18/12: «lo monitoriamo qualche giorno e vediamo se e' perfetto» (firmware hw3-def-20261218-dorme:
il logger deve dormire; si accende solo se la bici si muove davvero).

Legge i registri gia' scaricati dal Mac (asmile-loggers/<unita>/errori_*.log e sensors_*.csv) dal giorno --dal e, per ogni
accensione vera, scrive: ora, causa del risveglio, minuti accesa, quota di tempo in moto; piu' i risvegli a vuoto che il firmware
ha riaddormentato da solo e le ripartenze dopo la protezione batteria. "Perfetto" = nessuna accensione completa con la bici ferma.
Rapporto in logger02/SONNO_MONITOR.md; se c'e' un'accensione a vuoto scrive a Daniele su Telegram (una volta per accensione).
Uso: python3 sonno_monitor.py [--dal auto|AAAA-MM-GG] [--unita logger02] [--telegram]
--dal auto (launchd): dal caricamento del firmware sulla A scritto in DEPLOY_LOG.md; finche' non c'e', non fa niente.
Solo lettura di file locali: non tocca il logger."""
import argparse, collections, csv, datetime, glob, json, os, re, subprocess

QUI = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(QUI, "..", "asmile-loggers")
MD = os.path.join(QUI, "SONNO_MONITOR.md")
GIA = os.path.join(QUI, ".sonno_monitor_avvisati.json")          # accensioni gia' segnalate (locale)
SPIEGATE = os.path.join(QUI, "sonno_spiegate.json")              # {sessione: perche'} accensioni spiegate da Daniele (es. l'ha mosso lui)
TG = os.path.expanduser("~/progetti/doppio/telegram-brain/scrivi_a_daniele.py")


def moto(unita, sess):
    """(minuti, % in moto) dai sensors_<sess>_*.csv: in moto = un asse del giroscopio sopra 5 gradi/s."""
    n = mv = 0
    for f in sorted(glob.glob(os.path.join(LOGS, unita, f"sensors_{sess}_*.csv"))):
        for r in csv.DictReader(open(f)):
            try:
                g = max(abs(float(r[k])) for k in ("imu_gx_dps", "imu_gy_dps", "imu_gz_dps"))
            except (KeyError, ValueError, TypeError):
                continue
            n += 1; mv += g > 5
    return (round(n / 50 / 60, 1), round(100 * mv / n, 1)) if n else (None, None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dal", default="auto")
    ap.add_argument("--versione", default="hw3-def-20261218-dorme")
    ap.add_argument("--unita", default="logger02")
    ap.add_argument("--telegram", action="store_true")
    a = ap.parse_args()
    if a.dal == "auto":
        ok = [r.split("|")[1].strip() for r in open(os.path.join(QUI, "DEPLOY_LOG.md"))
              if f"{a.unita} A" in r and a.versione in r.split("|")[4] and "| ok" in r]
        if not ok:
            print(f"{a.versione} non ancora caricata sulla A di {a.unita}: niente da controllare")
            return
        a.dal = ok[0]
    dal = re.sub(r"[-: ]", "", a.dal)[:12]
    avvii = collections.OrderedDict()
    for f in sorted(glob.glob(os.path.join(LOGS, a.unita, "errori_*.log"))):
        m = re.search(r"errori_(\d{8}_\d{6})_", f)
        if not m or m.group(1).replace("_", "")[:len(dal)] < dal:
            continue
        sess = m.group(1)
        for riga in open(f, errors="replace"):
            p = riga.rstrip("\n").split(",", 2)
            if len(p) < 3:
                continue
            testo = re.sub(r"^[WEI] \(\d+\) ", "", p[2])
            if testo.startswith("imu: risveglio: causa"):
                c = re.search(r"causa (\d+) \(([^)]*)\).*moto (\d)", testo)
                avvii.setdefault(sess, {})["causa"] = f"{c.group(2)}, moto IMU {c.group(3)}" if c else testo[:60]
            elif "risvegli senza moto vero" in testo:
                avvii.setdefault(sess, {})["a_vuoto_riaddormentati"] = int(re.search(r"(\d+) risvegli", testo).group(1))
            elif "tornata pronta" in testo or "ripartita da sola" in testo:
                avvii.setdefault(sess, {})["dopo_batteria"] = testo
            elif "per batteria a" in testo:
                avvii.setdefault(sess, {})["batteria_prima"] = testo
    if not avvii:
        print("nessun registro dal", a.dal)
    righe, vuoti = [], []
    tot_riadd = 0
    try:
        spiegate = json.load(open(SPIEGATE))
    except (OSError, ValueError):
        spiegate = {}
    for sess, d in avvii.items():
        if "causa" not in d:
            continue                                   # file della scheda B o pezzi senza la riga d'avvio
        minuti, pct = moto(a.unita, sess)
        tot_riadd += d.get("a_vuoto_riaddormentati", 0)
        esito = "giro" if pct and pct >= 1 else ("A VUOTO" if pct is not None else "sensori mancanti")
        if esito == "A VUOTO" and sess in spiegate:
            esito = f"ok: {spiegate[sess]}"
        if esito == "A VUOTO":
            vuoti.append(sess)
        righe.append(f"| {sess[:4]}-{sess[4:6]}-{sess[6:8]} {sess[9:11]}:{sess[11:13]} | {d['causa']} | {minuti} | {pct} | "
                     f"{d.get('a_vuoto_riaddormentati', 0)} | {'si' if 'dopo_batteria' in d else ''} | **{esito}** |")
    oggi = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [f"# Sonno di {a.unita} dal {a.dal} (firmware che deve dormire)", "",
         f"Aggiornato {oggi}. Perfetto = nessuna accensione completa con la bici ferma.", "",
         f"- accensioni complete: {len(righe)}; **a vuoto: {len(vuoti)}**",
         f"- risvegli a vuoto riaddormentati dal firmware prima di camere e wifi: {tot_riadd}", "",
         "| quando | causa | minuti | % in moto | riaddormentati prima | dopo protezione batteria | esito |",
         "|---|---|---|---|---|---|---|"] + righe
    open(MD, "w").write("\n".join(L) + "\n")
    print("\n".join(L[:6]))
    if a.telegram and vuoti:
        try:
            gia = set(json.load(open(GIA)))
        except (OSError, ValueError):
            gia = set()
        nuovi = [s for s in vuoti if s not in gia]
        if nuovi:
            subprocess.run([os.path.expanduser("~/progetti/doppio/telegram-brain/.venv/bin/python"), TG, "--agente", "maestro (sonno logger02)", "--progetto", "asmile",
                            "--motivo", f"{a.unita} si e' acceso del tutto con la bici ferma: {', '.join(nuovi)}. Il firmware nuovo non e' ancora perfetto.",
                            "--chiedi", "niente da fare adesso: guardo il registro e ti dico la causa"], timeout=60)
            json.dump(sorted(gia | set(nuovi)), open(GIA, "w"))


if __name__ == "__main__":
    main()
