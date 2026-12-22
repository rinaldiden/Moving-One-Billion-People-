#!/usr/bin/env python3
"""con_lucchetto.py <comando...> — esegue il comando tenendo il lucchetto del maestro (coda_maestro/.lock): un lavoro pesante alla volta
sul Mac, insieme a SAM 3 e a etichetta_d071 del fronte cordolo."""
import fcntl, os, subprocess, sys, time
ASM = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
lk = open(os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock"), "w")
print(time.strftime("%H:%M:%S"), "aspetto il lucchetto", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
print(time.strftime("%H:%M:%S"), "lucchetto preso", flush=True)
r = subprocess.call(sys.argv[1:]); fcntl.flock(lk, fcntl.LOCK_UN); print(time.strftime("%H:%M:%S"), "fatto", r, flush=True); sys.exit(r)
