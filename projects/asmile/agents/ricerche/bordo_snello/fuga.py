#!/usr/bin/env python3
"""fuga.py — asmile-bordo-snello 10/12: controllo della FUGA DI DATI prima di ogni allenamento dello studente (P18: extra0812 aveva
fotogrammi di due giri del rigioco). Due controlli, scritti nel log e bloccanti:
  1) PER NOME: nessuna sessione di allenamento contiene l'ora di uno dei 7 giri del rigioco (anche con suffissi, es. _39cced83),
     ne' e' fra prova/val/escluse di split_round3 o del test vero (154400 + i giri 03/12 del rigioco);
  2) PER INDICE: nessun fotogramma di allenamento (unita/sessione/fNNNNNN) e' nel test fisso, nel test vero o in un giro del rigioco
     (confronto file per file con lab_allineate/indice.jsonl), e due fotogrammi di allenamento della stessa sessione non hanno lo
     stesso indice di un fotogramma di prova a meno di 30 fotogrammi (2 s) -> se succede, si ferma.
Uso: python3 fuga.py <extra.jsonl> [...]   (controlla il train di c1 + i file extra passati), uscita 0 = pulito."""
import json, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.normpath(os.path.join(QUI, "..", "..", ".."))
MP = os.path.join(ASM, "training", "segmentation", "modello_pi")
DC = os.path.join(ASM, "asmile-loggers", "_dataset_corridoio")
PI = os.path.expanduser("~/.asmile_seg_models/pi")
RIGIOCO_ORE = ("20261203_114254", "20261203_171330", "20261203_173452", "20261201_151327", "20261130_155957",
               "20261207_165941", "20261207_171444")
TEST_VERO_ORE = ("20261202_154400",)


def split():
    return json.load(open(os.path.join(MP, "split_round3.json")))


def train_c1():
    """Le stesse righe di train di bordi_train.py (dati_round4, split_round3, 114254 escluso)."""
    os.environ.setdefault("ASMILE_SEG_DATI", os.path.join(PI, "dati_round4")); os.environ.setdefault("ASMILE_SEG_SPLIT", os.path.join(MP, "split_round3.json"))
    sys.path.insert(0, MP); sys.path.insert(0, os.path.join(MP, "..", "copia_veloce"))
    import train as T
    sp = split(); _, rows = T.carica_indice(0.05)
    esc = set(sp.get("escluse", [])) | {"session_20261203_114254"}
    return [r for r in rows if r["sessione"] not in sp["prova"] and r["sessione"] not in sp["val"] and r["sessione"] not in esc]


def vietata(s):
    sp = split()
    return s in set(sp["prova"]) | set(sp["val"]) | set(sp.get("escluse", [])) or any(o in s for o in RIGIOCO_ORE + TEST_VERO_ORE)


def controlla(sessioni, chi=""):
    cattive = sorted({s for s in sessioni if vietata(s)})
    if cattive:
        raise SystemExit(f"FUGA DI DATI ({chi}): sessioni vietate nell'allenamento: {cattive}")
    return True


def chiave(f):
    p = f.split(os.sep)            # img/<unita>/<sess>/fNNNNNN.png
    return p[-2], int(p[-1][1:7])


def controlla_file(files, chi=""):
    test = {}
    for l in open(os.path.join(PI, "bordo_snello", "maestro", "lab_allineate", "indice.jsonl")):
        r = json.loads(l)
        if r["insieme"] != "train":
            s, i = chiave(r["file"]); test.setdefault(s, []).append(i)
    vicini = []
    for f in files:
        s, i = chiave(f)
        if any(o in s for o in RIGIOCO_ORE):
            vicini.append((s, i, "giro del rigioco"))
        for j in test.get(s, []):
            if abs(i - j) < 30:
                vicini.append((s, i, f"test a {abs(i - j)} fotogrammi")); break
    if vicini:
        raise SystemExit(f"FUGA DI DATI per indice ({chi}): {len(vicini)} fotogrammi, es. {vicini[:5]}")
    return True


def main():
    tr = train_c1(); files = [r["file"] for r in tr]; sess = [r["sessione"] for r in tr]
    for p in sys.argv[1:]:
        for l in open(p):
            r = json.loads(l); files.append(r["file"]); sess.append(r["sessione"])
    controlla(sess, "nome"); controlla_file(files, "indice")
    print(f"PULITO: {len(files)} fotogrammi, {len(set(sess))} sessioni; nessuna dei 7 giri del rigioco ({', '.join(RIGIOCO_ORE)}), "
          f"di prova/val/escluse o del test vero; nessun fotogramma a meno di 30 dal test fisso/vero.")


if __name__ == "__main__":
    main()
