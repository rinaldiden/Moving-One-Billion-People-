#!/usr/bin/env python3
"""bordi_tabella.py — tabelle Markdown per BORDI_REGISTRO.md dalle prove in ~/.asmile_seg_models/pi/bordi/runs/<tag>/
(bordi.json di bordi_misura.py, risultati.json/test_vero.json/linea_occhio.json di bordi_train.py, confronto.json di confronta.py).
Uso: bordi_tabella.py c1_rif k0_controllo k1_riempi ..."""
import json, os, sys

R = os.path.expanduser("~/.asmile_seg_models/pi/bordi/runs")
G = ("persona", "veicolo", "bici", "palo_ostacolo", "marciapiede_cordolo", "strada", "muro")


def j(p):
    return json.load(open(p)) if os.path.exists(p) else {}


def main():
    tags = sys.argv[1:]
    print("| prova | " + " | ".join(G) + " | tutte | BF3 presi persona/veicolo/palo |")
    print("|---" * (len(G) + 3) + "|")
    for t in tags:
        b = j(os.path.join(R, t, "bordi.json")).get("bordo", {}).get("tutti", {})
        if not b:
            continue
        cel = [f"{b[g]['bf3']:.3f} / {b[g]['biou']:.3f}" if g in b else "-" for g in G]
        pr = "/".join(f"{b[g].get('bf3_presi', 0):.3f}" for g in ("persona", "veicolo", "palo_ostacolo"))
        print(f"| {t} | " + " | ".join(cel) + f" | {b['tutte']['bf3']:.3f} | {pr} |")
    print()
    print("| prova | media macro | persona | linea_stop | ostacolo | veicolo | strada | marc/cordolo | pericolo corridoio | stop Daniele | falsi allarmi | persona t.vero g/s | linea a occhio g/s (falsi/img) | edifici->veicolo | panchina IoU | cancello |")
    print("|---" * 16 + "|")
    for t in tags:
        r = j(os.path.join(R, t, "risultati.json")).get("prova_asmile-001", {}).get("macro", {})
        if not r:
            continue
        m = r["per_classe"]; tv = j(os.path.join(R, t, "test_vero.json")); lo = j(os.path.join(R, t, "linea_occhio.json"))
        s = j(os.path.join(R, t, "sicurezza.json")) if t == "c1_rif" else None
        c = j(os.path.join(R, t, "confronto.json"))
        eg = j(os.path.join(R, t, "bordi.json")).get("bordo", {}).get("_errori_grossi", {})
        txt = open(os.path.join(R, t, "cancello.txt")).read() if os.path.exists(os.path.join(R, t, "cancello.txt")) else ""
        def dopo(chiave):
            for l in txt.splitlines():
                if l.startswith(chiave):
                    return l.split("->")[-1].strip()
            return "-"
        if s:
            per, stop, fa = s["fotogramma_pericolo_corridoio"]["richiamo"], s["eventi_veri"]["stop_daniele"]["visti"], s["fotogramma_pericolo_corridoio"]["falsi_allarmi"]
        else:
            per, stop, fa = dopo("richiamo pericolo"), dopo("stop di Daniele"), dopo("falsi allarmi")
        ln = lambda q: f"{lo.get(q, {}).get('presi', '-')}/{lo.get(q, {}).get('fotogrammi_con_linea', '-')} ({lo.get(q, {}).get('falsi_per_img', '-')})"
        print(f"| {t} | {r['miou_presenti']:.3f} | {m['persona']:.3f} | {m['linea_stop']:.3f} | {m['ostacolo']:.3f} | {m['veicolo']:.3f} | "
              f"{m['strada']:.3f} | {m['marciapiede_cordolo']:.3f} | {per} | {stop} | {fa} | "
              f"{tv.get('giorno', {}).get('persona', {}).get('iou', '-')}/{tv.get('sera', {}).get('persona', {}).get('iou', '-')} | "
              f"{ln('giorno')} {ln('sera')} | {eg.get('edifici_muri_come_veicolo', '-')} | {eg.get('iou_classi', {}).get('panchina', '-')} | "
              f"{c.get('verdetto', 'riferimento' if t == 'c1_rif' else '-')} |")


if __name__ == "__main__":
    main()
