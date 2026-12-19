#!/usr/bin/env python3
"""maestro_logger.py — il maestro sui video dei LOGGER (Daniele 30/11): i logger servono per le SITUAZIONI e per imparare
cose nuove da segmentare; a guidare il maestro impara da asmile #001 (maestro_auto.py). Quando la proiezione del percorso
dalla sola visione sara' stimabile, qui si aggiungera' anche quella.

Per ogni video nuovo dei logger (logger02: camera A, clip_<data>_A_<n>.h264; logger001: *.h264) fa girare la segmentazione
del maestro (training/segmentation/seg_teacher_student.py: SAM 3 cose + sfondo Mapillary, classi di classi.json) a 3 fotogrammi al secondo (Daniele 30/11: sempre 3 Hz) e scrive il segno di fatto
asmile-loggers/_seg_auto/loggers/<unita>/<video>.fatto. Le sessioni di calibrazione (logger/depth/registro_calib.json) non si segmentano: hanno
solo il segno di fatto, con scritto perche'. TeraBox (terabox/carica.py) carica un giorno di un logger solo
quando tutti i suoi video hanno il segno di fatto. Uno alla volta (lock), un video che fallisce lascia .fallito col motivo.
Dal 14/12, a segmentazione ferma, gira anche il modulo STOP (stop_dopo: stop/stop_maestro.py + stop/riallena_testa.py).
Uso: maestro_logger.py [--una-volta]     (launchd dal 10/12: --una-volta ogni 5 min e poi esce, niente memoria quando non lavora - Daniele)"""
import glob, os, subprocess, sys, time, fcntl
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGS = os.path.join(ROOT, "asmile-loggers")
OUT = os.path.join(LOGS, "_seg_auto", "loggers")
VENV = os.path.expanduser("~/.asmile_depth_venv/bin/python")
UNITA = ["logger02", "asmile-logger"]
HZ = "1"                         # Daniele 03/12: 1 fotogramma al secondo (era 3 dal 30/11), anche per i logger nuovi


def fps_clip(v):
    """fps veri dalla clip (logger02: <clip>_frames.csv, t_us); se non c'e', 15."""
    import csv
    f = v[:-5] + "_frames.csv"
    try:
        t = [int(r[1]) for r in list(csv.reader(open(f)))[1:300]]
        return round((len(t) - 1) / ((t[-1] - t[0]) / 1e6), 2)
    except Exception:
        return 15.0


def non_salvare():
    """prefissi data_ora in asmile-loggers/.non_salvare_logger02 (le stesse che pull_from_loggers non scarica)."""
    try:
        return [r.strip() for r in open(os.path.join(LOGS, ".non_salvare_logger02")) if r.strip() and not r.startswith("#")]
    except OSError:
        return []


def rimandate(unita):
    """prefissi data_ora in asmile-loggers/.rimanda_<unita> ancora in attesa: righe '<prefisso> <fino AAAA-MM-GGTHH:MM>'
    (Daniele 11/12: 'tieni fermo fino a lunedi' alle 3.00 la segmentazione e il lavoro sul video di stamattina'). Passata
    l'ora la riga non conta piu' e il video entra da solo nella coda."""
    import datetime
    out = []
    try:
        for r in open(os.path.join(LOGS, f".rimanda_{unita}")):
            p = r.split()
            if len(p) >= 2 and not r.startswith("#") and datetime.datetime.now() < datetime.datetime.fromisoformat(p[1]):
                out.append(p[0])
    except (OSError, ValueError):
        pass
    return out


def video_da_fare(unita):
    """video completi (niente .part, fermi da 2 min) della camera che si segmenta."""
    for v in sorted(glob.glob(os.path.join(LOGS, unita, "**", "*.h264"), recursive=True)):
        n = os.path.basename(v)
        if unita == "logger02" and "_A_" not in n:
            continue                                      # logger02: basta la camera A per le situazioni
        if unita == "logger02" and any(x in n for x in non_salvare()):
            continue                                      # Daniele 09/12: sessioni d'officina segnate da non salvare
        if any(x in n for x in rimandate(unita)):
            continue                                      # Daniele 11/12: in attesa fino all'ora scritta
        if os.path.exists(v + ".part") or time.time() - os.path.getmtime(v) < 120:
            continue
        base = os.path.join(OUT, unita, n[:-5])
        if os.path.exists(base + ".fatto") or os.path.exists(base + ".fallito"):
            continue
        yield v


def segmenta(unita, v):
    n = os.path.basename(v)[:-5]
    if unita == "logger02" and "_A_" in n:
        sess, cam = n[:n.index("_A_")], n[n.index("_A_") + 1:]          # clip_<data> + A_<n>
    else:
        sess, cam = n.rsplit("_", 1) if "_" in n else (n, "v")
    sess_path = os.path.join(os.path.dirname(v), sess)
    out = os.path.join(OUT, unita)
    os.makedirs(out, exist_ok=True)
    r = subprocess.run([VENV, os.path.join(ROOT, "training", "segmentation", "seg_teacher_student.py"), sess_path,
                        "--cam", cam, "--out", out, "--hz", HZ, "--fps", str(fps_clip(v))],
                       capture_output=True, text=True, cwd=ROOT)
    segno = os.path.join(out, n + (".fatto" if r.returncode == 0 else ".fallito"))
    open(segno, "w").write(r.stdout[-1500:] + "\n" + r.stderr[-1500:])
    if r.returncode == 0:
        # 03/12 Daniele: segmenti NON conosciuti su tutta la clip a 1 Hz. cose_nuove salta da sola le unita' senza calib validata
        # e lo scrive in cose_nuove_saltato.json (logger02: solo CANDIDATO). Un suo errore non rende fallita la segmentazione.
        cn = subprocess.run([VENV, os.path.join(ROOT, "training", "set_manovre", "cose_nuove.py"), "--sess", sess, "--unita", unita,
                             "--cn", os.path.join(out, sess, f"cn_{cam}"), "--registra", "--out", os.path.join(LOGS, "_cose_nuove", unita, n)],
                            capture_output=True, text=True, cwd=ROOT)
        open(segno, "a").write("\ncose_nuove rc=%d: %s" % (cn.returncode, (cn.stdout or cn.stderr)[-300:].strip()))
    return r.returncode == 0


sys.path.insert(0, os.path.join(ROOT, "logger", "depth"))
from registro_calib import sessione_di_calibrazione   # noqa: E402  (Daniele 05/12: sessioni del tabellone = calibrazione)

LOCK_SAM3 = os.path.join(HERE, "coda_maestro", ".lock")     # lo stesso del maestro automatico: mai due SAM 3 insieme (RAM)


def giro():
    fatti = 0
    for u in UNITA:
        for v in video_da_fare(u):
            cal = sessione_di_calibrazione(u, v)
            if cal:                                       # Daniele 05/12: il tabellone e' calibrazione, non un giro
                os.makedirs(os.path.join(OUT, u), exist_ok=True)
                open(os.path.join(OUT, u, os.path.basename(v)[:-5] + ".fatto"), "w").write(
                    "sessione di CALIBRAZIONE, non segmentata (non e' un giro): " + cal["nota"] + "\n")
                print(time.strftime("%H:%M:%S"), u, os.path.basename(v), "calibrazione: saltato", flush=True)
                continue
            if glob.glob(os.path.join(HERE, "coda_maestro", "*.json")):
                return fatti                              # prima le sessioni di #001 (il maestro impara a guidare da li')
            lk = open(LOCK_SAM3, "w")
            try:
                fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return fatti                              # il maestro automatico sta lavorando: riprovo al prossimo giro
            try:
                ok = segmenta(u, v)
            finally:
                lk.close()
            print(time.strftime("%H:%M:%S"), u, os.path.basename(v), "ok" if ok else "FALLITO", flush=True)
            fatti += 1
    return fatti


def stop_dopo():
    """14/12 (Daniele: «troviamo il modo di migliorare sugli stop... tu maestro devi fare tutto da solo»): finita la segmentazione,
    il modulo STOP (stop/stop_maestro.py) gira su UNA sessione nuova per volta (logger02 con tutte le clip A fatte, #001 dall'11/12):
    etichette stop giuste + negativi difficili nel set stop, casi davvero dubbi raggruppati nella coda. Poi riallena_testa.py
    controlla se il set e' cresciuto abbastanza (15 eventi positivi o 300 negativi nuovi) e, se si', riallena la testa stop con
    il cancello (la candidata non va mai sul Pi da sola). Un lavoro pesante alla volta: stesso lucchetto di SAM 3, 2 thread, nice."""
    if glob.glob(os.path.join(HERE, "coda_maestro", "*.json")):
        return
    lk = open(LOCK_SAM3, "w")
    try:
        fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return
    try:
        env = dict(os.environ, STOP_THREADS="2")
        log = open(os.path.join(OUT, "stop.log"), "a")
        subprocess.run(["nice", "-n", "10", VENV, os.path.join(HERE, "stop", "stop_maestro.py"), "nuove", "1"], cwd=ROOT, env=env,
                       stdout=log, stderr=subprocess.DEVNULL, timeout=3 * 3600)
    finally:
        lk.close()                                       # riallena_testa prende da se' lo stesso lucchetto
    subprocess.run(["nice", "-n", "10", VENV, os.path.join(HERE, "stop", "riallena_testa.py")], cwd=ROOT,
                   stdout=open(os.path.join(OUT, "stop.log"), "a"), stderr=subprocess.STDOUT, timeout=3 * 3600)


def situazioni_dopo():
    """17/12 (Daniele: «segmenti nuovi, situazioni e altre cose che trovi tieni tutto fin quando alleniamo il nuovo modello»):
    a segmentazione ferma, se ci sono clip dei logger segmentate dopo l'ultimo registro, rifa' il registro delle situazioni
    (registro_situazioni.py: solo CPU leggera, niente SAM 3; legge anche _seg_auto/loggers/logger02)."""
    reg = os.path.join(HERE, "03_situations", "registro_situazioni.jsonl")
    ogg = glob.glob(os.path.join(OUT, "*", "clip_*", "objects_*.csv"))
    if not ogg or (os.path.exists(reg) and os.path.getmtime(reg) >= max(map(os.path.getmtime, ogg))):
        return
    py = next((p for p in ("/opt/homebrew/bin/python3.14", "/opt/homebrew/bin/python3.13", "/opt/homebrew/bin/python3")
               if subprocess.run([p, "-c", "import pandas"], capture_output=True).returncode == 0), None)
    if py:
        subprocess.run(["nice", "-n", "10", py, os.path.join(HERE, "registro_situazioni.py")], cwd=ROOT,
                       stdout=open(os.path.join(OUT, "situazioni.log"), "a"), stderr=subprocess.STDOUT, timeout=1800)
        # D042 (17/12): reazione di chi guida sul logger (IMU) + registro di confronto logger<->#001 (la verita' e' #001); stesso interprete
        for sc in ("reazione_logger.py", os.path.join("03_situations", "confronto_logger_001.py")):
            try:
                subprocess.run(["nice", "-n", "10", py, os.path.join(HERE, sc)], cwd=ROOT,
                               stdout=open(os.path.join(OUT, "situazioni.log"), "a"), stderr=subprocess.STDOUT, timeout=900)
            except Exception as e:
                print(f"{sc}: {e}", file=sys.stderr)


if __name__ == "__main__":
    if "--solo-notte" in sys.argv and 7 <= time.localtime().tm_hour < 22:
        sys.exit(0)                                       # Daniele 19/12: i video dei logger passano di notte (22-7), di giorno il Mac serve a #001
    os.makedirs(OUT, exist_ok=True)
    lock = open(os.path.join(OUT, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("maestro logger gia' al lavoro")
    while True:
        if giro() == 0:
            stop_dopo()                                   # solo quando la segmentazione non ha lavorato in questo giro (Mac libero)
            situazioni_dopo()
        if "--una-volta" in sys.argv:
            break
        time.sleep(60)
