#!/usr/bin/env python3
"""ombra_segui.py — maestro (30/11): OGNI VIDEO NUOVO di #001 passa dal set in ombra del freno contro ostacoli.
Cerca le sessioni (asmile-loggers/asmile-001/ e la cartella di appoggio del riscarico TeraBox) senza estratto in
_ombra_freno/, aspetta che i due h264 siano completi (taglia uguale al manifest TeraBox, oppure ferma da 60 s), lancia lo
stadio A (ombra_estrai_001.py) una sessione alla volta e alla fine lo stadio B (ombra_analisi_001.py) su tutto.
Uso: ombra_segui.py [--una-volta]     (launchd dal 10/12: --una-volta ogni 5 min e poi esce, niente memoria quando non lavora - Daniele)"""
import glob, json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
CARTELLE = [LOGS, os.path.join(ASM, "asmile-loggers", "_terabox", "streaming", "asmile-001")]
OUT = os.path.join(LOGS, "_ombra_freno")
MAN = os.path.join(ASM, "asmile-loggers", "_terabox", "out", "asmile-001")
PY = sys.executable


def taglie_manifest():
    t = {}
    for m in glob.glob(os.path.join(MAN, "*.manifest.json")):
        for x in json.load(open(m))["file"]:
            t[os.path.basename(x["percorso"])] = x["byte"]
    return t


def pronte(tm):
    for cart in CARTELLE:
        for sd in sorted(glob.glob(os.path.join(cart, "session_*"))):
            if not os.path.isdir(sd):
                continue
            s = os.path.basename(sd)
            if os.path.exists(os.path.join(sd, ".non_salvare")):
                continue                                  # Daniele 09/12: sessioni d'officina di #001, non vanno al maestro
            if os.path.exists(os.path.join(OUT, s + ".jsonl")) or os.path.exists(os.path.join(OUT, s + ".salto")):
                continue
            vids = [os.path.join(cart, f"{s}_{lato}.h264") for lato in ("left", "right")]
            if not all(os.path.exists(p) for p in vids + [os.path.join(sd, "frames_left.csv")]):
                continue
            ferme = lambda ore: all(time.time() - os.path.getmtime(v) > ore * 3600 for v in vids)
            if not os.path.exists(os.path.join(sd, "metadata.json")):
                # 04/12: senza metadata.json (registrazione interrotta o non copiata) l'ombra non parte mai e TeraBox
                # aspettava per sempre: dopo 6 h ferme scrivo il motivo; se si ricostruisce, cancellare il .salto
                if cart == LOGS and ferme(6):
                    open(os.path.join(OUT, s + ".salto"), "w").write(
                        "manca metadata.json: orologio video-sensori non agganciabile. Ricostruiscilo (stesso avvio di "
                        "un'altra sessione o registro di Asmile) e cancella questo .salto\n")
                    print("ombra:", s, "SALTO manca metadata.json", flush=True)
                continue
            # manifest TeraBox vecchio (caricamento parziale) != file intero: in LOGS bastano 1 h ferme (04/12, 29/11)
            ok = all(os.path.getsize(v) == tm[os.path.basename(v)] if os.path.basename(v) in tm
                     else time.time() - os.path.getmtime(v) > 60 for v in vids) or (cart == LOGS and ferme(1))
            if ok:
                yield s, cart


def giro():
    tm, fatte = taglie_manifest(), 0
    os.makedirs(OUT, exist_ok=True)
    for s, cart in pronte(tm):
        print("ombra:", s, flush=True)
        r = subprocess.run([PY, os.path.join(HERE, "ombra_estrai_001.py"), s, "--dir", cart], capture_output=True, text=True)
        righe = [l for l in r.stdout.splitlines() if l.startswith(("fatto", "SALTO", "sensori"))]
        print("  ", " | ".join(righe), flush=True)
        if any(l.startswith("SALTO") for l in righe) or r.returncode:
            open(os.path.join(OUT, s + ".salto"), "w").write("\n".join(righe) + "\n" + r.stderr[-2000:])
        fatte += 1
    if fatte:
        subprocess.run([PY, os.path.join(HERE, "ombra_analisi_001.py")])
        import fcntl                                                          # SAM 3: un solo processo alla volta (RAM)
        with open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            subprocess.run([PY, os.path.join(HERE, "ombra_classi_001.py")])  # SAM 3 sui momenti che contano
    return fatte


if __name__ == "__main__":
    while True:
        giro()
        if "--una-volta" in sys.argv:
            break
        time.sleep(60)
