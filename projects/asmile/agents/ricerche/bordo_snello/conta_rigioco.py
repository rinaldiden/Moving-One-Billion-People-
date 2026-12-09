#!/usr/bin/env python3
"""conta_rigioco.py — asmile-bordo-snello 09/12: somma i numeri UFFICIALI del rigioco (le righe DOPO/v1.1 stampate da asmile_nuovo
e confronto_v11, cioe' V5.misura: prese / falsi allarmi / emergenze) per ogni variante, e confronta frenata per frenata con l'in
uso (snIU). Niente somme a mano (errore del 09/12: 42/44 invece di 40/42).
Uso: conta_rigioco.py [--base=snIUr] snIU snq2pv snq2pw ...  (base = variante di riferimento, default snIU)"""
import json, os, re, sys

O = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/rigioco")
ASM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))


def ufficiali(tag):
    t = open(os.path.join(O, f"{tag}.txt")).read()
    md5 = re.findall(r"^md5 (?:fine )?(.*)$", t, re.M)
    per = {}
    for m in re.finditer(r"(session_\S+): PRIMA .*?DOPO prese (\d+) in piu' (\d+) .*?emerg (\d+)", t):
        per[m.group(1)] = tuple(map(int, m.group(2, 3, 4)))
    for m in re.finditer(r"(session_\S+): minuti .*?v1\.1 prese (\d+) in piu' (\d+) emerg (\d+)", t):
        per[m.group(1)] = tuple(map(int, m.group(2, 3, 4)))
    return per, md5


def frenate(tag):
    out = {}
    r = json.load(open(os.path.join(ASM, "training", "virtuale", f"risultati_asmile_nuovo_bsn_{tag}.json")))
    for s, v in r["sessioni"].items():
        for f in v["frenate_daniele"]:
            out[(s[-15:], f["video"])] = f["dopo"] == "SI"
    for s in ("session_20261207_165941", "session_20261207_171444"):
        c = json.load(open(os.path.join(ASM, "asmile-loggers", "_confronti_v11", f"{s}_bsn_{tag}.json")))
        for f in c["frenate_daniele"]:
            out[(s[-15:], f["video"])] = f["v11"] == "SI"
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    base = "snIU"
    if args and args[0].startswith("--base="):
        base = args.pop(0).split("=", 1)[1]
    tags = args or [base]
    B = frenate(base)
    for t in tags:
        per, md5 = ufficiali(t)
        tot = [sum(v[i] for v in per.values()) for i in range(3)]
        X = frenate(t)
        perse = [k for k in B if B[k] and not X.get(k)]; nuove = [k for k in B if X.get(k) and not B[k]]
        print(json.dumps(dict(tag=t, giri=len(per), prese=tot[0], falsi=tot[1], emergenze=tot[2], md5_stabili=len(set(md5)) == 1,
                              perse_vs_in_uso=perse, nuove_vs_in_uso=nuove, per_giro={k[-15:]: v for k, v in per.items()})))
