#!/usr/bin/env python3
"""tabella.py — TABELLA fonti x classi della copia veloce: rimisura ogni run sul test vero con gli scarti finali (scarti.json)
e mette accanto il test fisso di round4 (12 macro). Riga di riferimento = Asmile in uso (round4 c1, nessun allenamento).
Scrive risultati_fonti.csv accanto a questo file (in git) e stampa la tabella.
Uso: tabella.py [run ...]      (default: tutte le cartelle in ~/.asmile_seg_models/pi/copia_veloce/runs con migliore.pt)
"""
import csv, json, os, sys
import torch

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import test_vero as TV  # noqa: E402

RUNS = os.path.expanduser("~/.asmile_seg_models/pi/copia_veloce/runs")
C1 = os.path.expanduser("~/.asmile_seg_models/pi/runs/ddrnet23slim_r4_512x288_c1_guaina")
MACRO = ("persona", "linea_stop", "strisce", "ostacolo", "veicolo", "strada", "marciapiede_cordolo", "bici", "linee", "vetro")


def main():
    nomi = sys.argv[1:] or sorted(d for d in os.listdir(RUNS) if os.path.exists(os.path.join(RUNS, d, "migliore.pt")) and d != "prova_codice")
    dev = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    rows_tv = TV.indice()
    righe = []
    for nome in ["c1_in_uso"] + nomi:
        ck = os.path.join(C1, "migliore.pt") if nome == "c1_in_uso" else os.path.join(RUNS, nome, "migliore.pt")
        tv = TV.valuta(TV.carica(ck, dev), dev, rows_tv)
        json.dump(tv, open(os.path.join(RUNS, nome, "test_vero.json") if nome != "c1_in_uso" else os.path.join(RUNS, "c1_in_uso", "test_vero.json"), "w"), indent=1)
        rj = os.path.join(C1 if nome == "c1_in_uso" else os.path.join(RUNS, nome), "risultati.json")
        r = json.load(open(rj)) if os.path.exists(rj) else {}
        fisso = r.get("prova_asmile-001", {}).get("macro", {})
        riga = dict(run=nome, fonti=(r.get("copia_veloce") or {}).get("fonti", "-") if nome != "c1_in_uso" else "Asmile in uso",
                    minuti=r.get("minuti_allenamento", 0))
        for q in ("giorno", "sera"):
            for g in TV.GRUPPI:
                x = tv.get(q, {}).get(g, {})
                riga[f"{q}_{g}_richiamo"] = x.get("richiamo_oggetti"); riga[f"{q}_{g}_iou"] = x.get("iou")
                riga[f"{q}_{g}_falsi"] = x.get("falsi_per_img"); riga[f"{q}_{g}_n"] = x.get("oggetti")
        riga["fisso_media"] = fisso.get("miou_presenti")
        for m in MACRO:
            riga[f"fisso_{m}"] = fisso.get("per_classe", {}).get(m)
        righe.append(riga)
    with open(os.path.join(HERE, "risultati_fonti.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(righe[0].keys())); w.writeheader()
        for r in righe:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    fm = lambda v: "  -  " if v is None else f"{v:.2f}"
    for q in ("giorno", "sera"):
        print(f"\n== {q}: richiamo oggetti / IoU / falsi per img")
        print(f"{'run':16s} " + " ".join(f"{g:>20s}" for g in TV.GRUPPI))
        for r in righe:
            print(f"{r['run']:16s} " + " ".join(f"{fm(r[f'{q}_{g}_richiamo'])}/{fm(r[f'{q}_{g}_iou'])}/{fm(r[f'{q}_{g}_falsi'])}".rjust(20) for g in TV.GRUPPI))
    print("\n== test fisso round4 (macro IoU)")
    print(f"{'run':16s} {'media':>6s} " + " ".join(f"{m[:10]:>10s}" for m in MACRO))
    for r in righe:
        print(f"{r['run']:16s} {fm(r['fisso_media']):>6s} " + " ".join(f"{fm(r[f'fisso_{m}']):>10s}" for m in MACRO))


if __name__ == "__main__":
    main()
