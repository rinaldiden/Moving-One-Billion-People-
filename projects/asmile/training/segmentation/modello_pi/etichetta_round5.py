#!/usr/bin/env python3
"""etichetta_round5.py — ETICHETTE SAM 3 per il ROUND5 (Daniele 04/12: "alleniamo il nuovo Asmile e vediamo se ha migliorato").
Il rigioco della catena di bordo (training/virtuale/rigioca_corridoio_v5.py) ha mostrato che Asmile quasi non vede il CARTELLO
STOP e vede cosi' cosi' la LINEA DI STOP. I giri dopo il round4 (02/12 14:43, 15:42, 15:44) hanno i fotogrammi gia' ritagliati
nel dataset condiviso (costruisci.py) ma SENZA etichette: qui SAM 3 (etichetta_sam3.py, stesse frasi e stesse regole) le fa,
PRIMA i fotogrammi vicini (+-1,5 s) a un cartello/linea di stop che il maestro ha gia' trovato a 1 Hz (_seg_auto/<sess>/
objects_left.csv, stesso orologio t_ms), poi 1 su 3 degli altri.
  treno  -> dataset condiviso _dataset_corridoio (lab/ + sam3_index.jsonl in coda, come aggiorna_modello.sh)
  giro   -> seconda prova round4 (prova_giro0312 = session_20261203_114254, MAI nel train): i fotogrammi vicini agli stop
            ancora senza etichetta, per misurare cartello e linea di stop su piu' di 5 immagini.
Le due sessioni di PROVA del rigioco (03/12 17:13 e 17:34) qui NON entrano mai.
Un SAM 3 alla volta: lucchetto coda_maestro/.lock (dentro etichetta_sam3.main).
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/segmentation/modello_pi/etichetta_round5.py treno|giro [--solo-stop]
"""
import argparse, csv, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
SEG = os.path.join(ASM, "asmile-loggers", "_seg_auto")
TRENO = ("session_20261202_144304", "session_20261202_154400", "session_20261202_154213")
MAI = ("session_20261203_171330", "session_20261203_173452")
VICINO_MS = 1500


def tempi_stop(sess):
    f = os.path.join(SEG, sess, "objects_left.csv")
    if not os.path.exists(f):
        return []
    return sorted(int(r["t_ms"]) for r in csv.DictReader(open(f)) if r["classe"] in ("stop sign", "stop line") and float(r["conf"] or 0) >= 0.5)


def scegli(rows, fatti, solo_stop, ogni=3):
    out_stop, out_altri = [], []
    per = {}
    for r in rows:
        per.setdefault(r["sessione"], []).append(r)
    for sess, rr in per.items():
        ts = tempi_stop(sess)
        k = 0
        for r in rr:
            if r["file"] in fatti:
                continue
            t = int(r["t_ms"])
            if any(abs(t - x) <= VICINO_MS for x in ts):
                out_stop.append(r)
            else:
                if k % ogni == 0:
                    out_altri.append(r)
                k += 1
    return out_stop, ([] if solo_stop else out_altri)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dove", choices=["treno", "giro"]); ap.add_argument("--solo-stop", action="store_true")
    ap.add_argument("--ogni", type=int, default=3); ap.add_argument("--conta", action="store_true", help="dice quanti e basta")
    a = ap.parse_args()
    import etichetta_sam3 as E
    if a.dove == "treno":
        out = E.OUT; man = E.MANIFEST
        rows = [r for r in csv.DictReader(open(man)) if r["sessione"] in TRENO]
    else:
        out = os.path.expanduser("~/.asmile_seg_models/pi/prova_giro0312"); man = os.path.join(out, "manifest.csv")
        rows = list(csv.DictReader(open(man)))
    assert not any(r["sessione"] in MAI for r in rows)
    idx = os.path.join(out, "sam3_index.jsonl")
    fatti = {json.loads(l)["file"] for l in open(idx)} if os.path.exists(idx) else set()
    st, al = scegli(rows, fatti, a.solo_stop or a.dove == "giro", a.ogni)
    print(f"{a.dove}: {len(rows)} righe, {len(fatti & {r['file'] for r in rows})} gia' etichettate, vicino agli stop {len(st)}, "
          f"altri {len(al)} -> ~{(len(st) + len(al)) * 4.4 / 60:.0f} min di SAM 3", flush=True)
    if a.conta:
        return
    campi = list(rows[0].keys())
    for nome, sel in (("stop", st), ("altri", al)):
        if not sel:
            continue
        tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
        w = csv.DictWriter(tmp, fieldnames=campi); w.writeheader(); w.writerows(sel); tmp.close()
        print(f"== {nome}: {len(sel)} fotogrammi", flush=True)
        E.OUT = out; E.MANIFEST = tmp.name
        sys.argv = ["etichetta_sam3.py", "--logger-ogni", "1"]
        E.main()
        os.remove(tmp.name)


if __name__ == "__main__":
    main()
