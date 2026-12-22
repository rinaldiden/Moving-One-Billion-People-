#!/usr/bin/env python3
"""stop_giri_nuovi.py — D071 Fase 1.2 (fronte stop): il maestro dello stop (skill maestro §7, stop_maestro.fai_sessione) su tutti i
giri #001 gia' scaricati sul Mac e mai fatti. I logger02 sul Mac sono tutti gia' fatti (22/12 08:20).
Un lavoro pesante alla volta: prende il lucchetto del maestro (coda_maestro/.lock, lo stesso di SAM 3 e di etichetta_d071 del
fronte cordolo) per UNA sessione e lo lascia 20 s fra una e l'altra. Solo CPU (2 thread), nice.
Dubbi automatici a Daniele SPENTI (STOP_DUBBI=0): i positivi li guardo prima io a occhio; a Daniele vanno solo i veri dubbi (max 5).
Esclusi:
  - giri vietati (fuga.vietata: rigioco 01-03/12 e 07/12, test vero 02/12 15:44, prova/val del dataset);
  - giri prima del rimontaggio delle camere del 02/12 (01/12, 02/12 11:38 e 11:58): la calib in uso e' quella dopo il rimontaggio;
  - doppioni: giro_20261219_1446_video = session_20261030_180037 (stessi fotogrammi); session_20261030_180037_173bc839 e' un pezzo
    di session_20261030_180037_2e060235 (prima ora del 21/12, prima della 10:03).
Uso: nohup ~/.asmile_depth_venv/bin/python stop_giri_nuovi.py > ~/.asmile_seg_models/pi/bordo_snello/d071_stop/giri_nuovi.log 2>&1 &
"""
import fcntl, json, os, sys, time, traceback
os.environ.setdefault("STOP_DUBBI", "0"); os.environ.setdefault("STOP_THREADS", "2")
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "perception_pipeline", "stop"), os.path.join(ASM, "agents", "ricerche", "bordo_snello")]
import stop_maestro as S, fuga

GIRI = ["session_20261202_144304", "session_20261202_154213", "session_20261215_185449", "session_20261216_094321",
        "session_20261216_095007", "session_20261216_154351", "session_20261216_170033", "session_20261216_174444",
        "session_20261030_180225", "session_20261030_180335", "session_20261030_180037", "session_20261219_180454",
        "session_20261030_180037_2e060235"]
LOCK = os.path.join(ASM, "training", "perception_pipeline", "coda_maestro", ".lock")


def main():
    os.nice(5)
    for nome in GIRI:
        fatte = json.load(open(S.FATTE)) if os.path.exists(S.FATTE) else {}
        if "asmile-001/" + nome in fatte or fuga.vietata(nome):
            print(nome, "saltato (fatto o vietato)", flush=True); continue
        lk = open(LOCK, "w"); print(time.strftime("%H:%M:%S"), nome, "aspetto il lucchetto", flush=True); fcntl.flock(lk, fcntl.LOCK_EX)
        t0 = time.time()
        try:
            r = S.fai_sessione("asmile-001", nome)
            v = dict(quando=time.strftime("%Y-%m-%dT%H:%M"), eventi=len(r.get("eventi", [])), set=r.get("set"), d071="fase 1.2")
        except Exception as ex:
            traceback.print_exc(); v = dict(quando=time.strftime("%Y-%m-%dT%H:%M"), errore=repr(ex)[:300], d071="fase 1.2")
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN); lk.close()
        fatte = json.load(open(S.FATTE)) if os.path.exists(S.FATTE) else {}
        fatte["asmile-001/" + nome] = v; json.dump(fatte, open(S.FATTE, "w"), indent=1, default=float)
        print(time.strftime("%H:%M:%S"), nome, v, "in", round(time.time() - t0), "s", flush=True)
        time.sleep(20)
    print("FINITO", time.strftime("%H:%M:%S"), flush=True)


if __name__ == "__main__":
    main()
