"""registra_decisioni.py — registro unico delle decisioni di Daniele sui casi dubbi (cancello umano).

Prende un CSV di risposte (frenata, motivo_daniele, bottone, nota), chiude i casi in queue/ (status=resolved,
resolution=...) e aggiunge ogni decisione a decisioni_daniele.jsonl, che non si riscrive mai: si aggiunge soltanto.
Il maestro e gli agenti leggono da lì; se Daniele cambia idea, l'ultima riga per caso vince.

uso: python3 registra_decisioni.py <risposte.csv> <unita> <sessione> [uso]
     es. python3 registra_decisioni.py ../../set_manovre/perche_daniele_frenate_001_20261125.csv asmile-001 session_20261125_095037
"""
import csv, glob, json, os, sys, time

QDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "queue")
REG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decisioni_daniele.jsonl")

# chi può usare la decisione: le frenate di prova servono solo al COME del freno, mai al maestro del perché
USO = {"frenata_di_prova": "solo_freno_come"}


def main(path, unita, sessione):
    casi = {}
    for f in glob.glob(os.path.join(QDIR, "*.json")):
        d = json.load(open(f))
        c = d.get("contesto") or {}
        if c.get("unita") == unita and d.get("session") == sessione and c.get("frenata") is not None:
            casi[int(c["frenata"])] = (f, d)
    gia = set()
    if os.path.exists(REG):
        for r in open(REG):
            x = json.loads(r)
            gia.add((x["unita"], x["sessione"], x["frenata"], x["motivo"], x["nota"]))
    nuove = 0
    with open(REG, "a") as out:
        for r in csv.DictReader(open(path)):
            n, motivo, nota = int(r["frenata"]), r["motivo_daniele"], r.get("nota", "").strip()
            if (unita, sessione, n, motivo, nota) in gia:
                continue
            f, d = casi.get(n, (None, None))
            x = dict(quando=time.strftime("%Y-%m-%dT%H:%M:%S"), unita=unita, sessione=sessione, frenata=n,
                     caso_id=d["id"] if d else None, domanda=d["question"] if d else None,
                     motivo=motivo, bottone=r.get("bottone", ""), nota=nota,
                     uso=USO.get(motivo, "maestro_perche+freno_come"), fonte=os.path.basename(path))
            out.write(json.dumps(x, ensure_ascii=False) + "\n")
            nuove += 1
            if d:
                d["status"] = "resolved"
                d["resolution"] = dict(motivo=motivo, nota=nota, uso=x["uso"], quando=x["quando"], da="Daniele")
                json.dump(d, open(f, "w"), ensure_ascii=False, indent=1)
    print(f"{nuove} decisioni nuove nel registro; casi in coda di questa sessione: {len(casi)}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
