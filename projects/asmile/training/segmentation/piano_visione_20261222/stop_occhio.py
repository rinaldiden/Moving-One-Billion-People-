#!/usr/bin/env python3
"""stop_occhio.py — D071 Fase 1.2: i positivi NUOVI del maestro dello stop si guardano a occhio PRIMA di entrare nel set.
  tavole   per ogni evento positivo nuovo (righe di indice.jsonl non presenti in indice_prima_d071.jsonl) una tavola png locale con i
           fotogrammi dell'evento (etichetta stop in verde) -> d071_stop/occhio/<sessione>_<t0>.png ; elenco in occhio/eventi.json
  applica  legge occhio/esiti.json {"<sessione>/<t0>": {"esito": "si"|"no"|"dubbio", "perche": ...}}:
           si = resta positivo; no = le righe diventano NEGATIVE (etichetta 1 -> 0) e l'evento va in verifiche_a_occhio.json;
           "togli": [[a, b], ...] (secondi video) = fotogrammi di un evento vero con l'etichetta fuori posto: escono;
           dubbio o non guardato = le righe escono dal set (in indice_dubbi_d071.jsonl) finche' non risponde Daniele.
Tempi in verifiche_a_occhio.json: secondi dal primo fotogramma della camera right (tempi_video), come gli altri.
Niente immagini su git."""
import json, os, sys
import numpy as np, cv2
QUI = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(QUI, "..", "..", ".."))
sys.path[:0] = [os.path.join(ASM, "training", "perception_pipeline", "stop"), os.path.join(ASM, "training", "perception_pipeline")]
import stop_maestro as S, tempi_video
O = os.path.expanduser("~/.asmile_seg_models/pi/bordo_snello/d071_stop/occhio/")


def nuove():
    prima = {l.strip() for l in open(os.path.join(S.SET, "indice_prima_d071.jsonl"))}
    return [json.loads(l) for l in open(os.path.join(S.SET, "indice.jsonl")) if l.strip() not in prima]


def chiave(r):
    return f"{r['sessione']}/{r['provenienza'].get('t0')}"


def t_primo(sess):
    t = tempi_video.tempi(os.path.join(S.LOGS, "asmile-001", sess, "frames_right.csv"))
    return t[0] / 1000.0 if t else 0.0


def tavole():
    os.makedirs(O, exist_ok=True); R = nuove(); ev = {}
    for r in R:
        if r["tipo"] == "positivo":
            ev.setdefault(chiave(r), []).append(r)
    el = {}
    for k, rr in ev.items():
        rr = sorted(rr, key=lambda r: r["t"]); t0v = t_primo(rr[0]["sessione"])
        sel = rr if len(rr) <= 6 else [rr[i] for i in np.linspace(0, len(rr) - 1, 6).astype(int)]
        im = []
        for r in sel:
            g = cv2.imread(os.path.join(S.SET, r["img"]), 0); l = cv2.imread(os.path.join(S.SET, r["lab"]), 0)
            c = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR); m = l == 1; c[m] = (0.5 * c[m] + [0, 120, 0]).astype(np.uint8)
            cv2.putText(c, f"{r['t'] - t0v:.1f}s", (5, 20), 0, 0.6, (0, 255, 255), 2); im.append(c)
        while len(im) % 2:
            im.append(np.zeros_like(im[0]))
        f = O + k.replace("/", "_") + ".png"; cv2.imwrite(f, np.vstack([np.hstack(im[i:i + 2]) for i in range(0, len(im), 2)]))
        el[k] = dict(file=f, n=len(rr), t_video=(round(rr[0]["t"] - t0v, 1), round(rr[-1]["t"] - t0v, 1)),
                     prove=rr[0]["provenienza"].get("prove"), osm=rr[0]["provenienza"].get("osm"))
    json.dump(el, open(O + "eventi.json", "w"), indent=1, default=str)
    neg = sum(1 for r in R if r["tipo"] != "positivo")
    print("righe nuove", len(R), "eventi positivi", len(el), "negativi", neg)
    for k, v in el.items():
        print(k, v["n"], v["t_video"], v["prove"])


def applica():
    E = json.load(open(O + "esiti.json")); R = nuove(); el = json.load(open(O + "eventi.json"))
    prima = [l for l in open(os.path.join(S.SET, "indice_prima_d071.jsonl"))]
    tenute, dubbi, occ = [], [], json.load(open(S.OCCHIO)); T0 = {}
    for r in R:
        if r["tipo"] != "positivo":
            tenute.append(r); continue
        e = E.get(chiave(r), {}).get("esito")
        tv = r["t"] - T0.setdefault(r["sessione"], t_primo(r["sessione"]))
        if e == "si" and any(a <= tv <= b for a, b in E[chiave(r)].get("togli", [])):
            dubbi.append(r); continue                                    # evento vero ma etichetta fuori posto in quel fotogramma
        if e == "si":
            r["provenienza"]["occhio"] = "si (d071)"; tenute.append(r)
        elif e == "no":
            lp = os.path.join(S.SET, r["lab"]); l = cv2.imread(lp, 0); l[l == 1] = 0; cv2.imwrite(lp, l)
            r["tipo"] = "negativo"; r["px0"] = int(r.get("px0", 0)) + int(r.get("px1", 0)); r["px1"] = 0
            r["provenienza"]["perche"] = ["guardato a occhio 22/12 (d071): " + E[chiave(r)].get("perche", "non stop")]; tenute.append(r)
        else:
            dubbi.append(r)
    for k, v in E.items():
        sess = k.split("/")[0]
        if v["esito"] in ("si", "no") and k in el:
            a, b = el[k]["t_video"]
            lst = occ.setdefault(sess, [])
            if not any(abs(x["a"] - (a - 1)) < 0.5 for x in lst):
                lst.append(dict(a=round(a - 1, 1), b=round(b + 1, 1), esito=v["esito"], perche=v.get("perche", "") + " (occhio, d071 22/12)"))
    json.dump(occ, open(S.OCCHIO, "w"), indent=1, ensure_ascii=False)
    tmp = os.path.join(S.SET, "indice.jsonl.tmp")
    with open(tmp, "w") as f:
        f.writelines(prima); f.writelines(json.dumps(r) + "\n" for r in tenute)
    os.replace(tmp, os.path.join(S.SET, "indice.jsonl"))
    with open(os.path.join(S.SET, "indice_dubbi_d071.jsonl"), "w") as f:
        f.writelines(json.dumps(r) + "\n" for r in dubbi)
    print("tenute", len(tenute), "(positivi", sum(r["tipo"] == "positivo" for r in tenute), ") fuori per dubbio", len(dubbi))


if __name__ == "__main__":
    {"tavole": tavole, "applica": applica}[sys.argv[1]]()
