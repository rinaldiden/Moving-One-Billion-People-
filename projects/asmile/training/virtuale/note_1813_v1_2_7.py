#!/usr/bin/env python3
"""note_1813_v1_2_7.py — (15/12, solo Mac) per ognuna delle note di Daniele sul giro 14/12 18:13 (D028, confronto_giro_1412c.md §8):
cosa decide la v1.2.6 rigiocata e cosa la v1.2.7 nella finestra della nota (da 4 s prima a 1 s dopo), dai rigiochi di rigioca_v1_2_7.py.
Uso: python training/virtuale/note_1813_v1_2_7.py [--prima v126 --dopo v127]   -> stampa + asmile-loggers/_maestro_v1_2_7/note_1813.json
"""
import argparse, json, os

QUI = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(QUI, "..", "..", "asmile-loggers", "_maestro_v1_2_7")
GRAV = {"niente": 0, "allerta": 1, "sterzo_correzione": 2, "rallenta": 3, "frena_dolce": 4, "stop_linea": 5, "emergenza": 6}
NOTE = [  # (t della nota, ora, cosa voleva Daniele, da 's' prima, a 's' dopo)
    (15901.1, "18:14:57", "muro dritto: frenare", 4.0, 1.0),
    (16083.8, "18:18:00", "sterzo a sx tenuto troppo", 4.0, 1.0),
    (16091.4, "18:18:07", "fermato invece di rallentare, in ritardo: al massimo rallentare", 4.0, 1.0),
    (16150.0, "18:19:06", "persone che convergono vicine: EMERGENZA", 3.0, 1.0),
    (16160.0, "18:19:16", "muro in curva che si allontana: non frenare, tenerlo d'occhio", 4.0, 1.0),
    (16201.2, "18:19:57", "sterzo a dx su strada dritta: niente", 3.0, 1.0),
    (16270.5, "18:21:06", "auto che entra: emergenza coi tempi giusti", 4.0, 1.0),
    (16297.7, "18:21:34", "fermato senza motivo: al massimo rallentare fra i paletti", 4.0, 1.0),
    (16314.4, "18:21:50", "signora che entra: frenare (prima)", 3.0, 2.0),
    (16343.0, "18:22:19", "muro e grata: frenare", 4.0, 1.0),
    (16357.0, "18:22:33", "cestino: frenava Asmile? (si')", 4.0, 1.0),
    (16373.6, "18:22:49", "dritti contro il muro: frenare", 4.0, 1.0),
    (16528.8, "18:25:25", "auto parcheggiate, il corridoio passa: non fermare", 4.0, 1.0),
    (16538.6, "18:25:34", "nessun veicolo entra di lato: niente C6", 4.0, 1.0),
    (16555.3, "18:25:51", "paletti: rallentare e centrare, solo un po' prima", 4.0, 1.0),
]


def finestra(ser, t0, t1):
    w = [x for x in ser if t0 <= x["t"] <= t1]
    seg = []
    for x in w:
        k = (x["az"], x["reg"])
        if seg and seg[-1]["k"] == k:
            seg[-1]["t1"] = x["t"]; seg[-1]["n"] += 1
        else:
            seg.append(dict(k=k, t0=x["t"], t1=x["t"], n=1, mot=x["mot"][:120], v=x["v"], sl=x.get("sl")))
    freni = [x for x in w if x["az"] in ("frena_dolce", "stop_linea", "emergenza")]
    mx = max(w, key=lambda q: (GRAV[q["az"]], -q["t"])) if w else None
    return dict(segmenti=[dict(az=s["k"][0], reg=s["k"][1], t0=s["t0"], t1=s["t1"], n=s["n"], v=s["v"], mot=s["mot"], sterzo=s["sl"]) for s in seg
                          if s["k"][0] not in ("niente",)],
                primo_freno=None if not freni else freni[0]["t"], sec_freno=round(0.2 * len(freni), 1),
                max=None if mx is None else f"{mx['az']} [{mx['reg']}]", sterzo=sorted({x["sl"] for x in w if x.get("sl")}))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--prima", default="v126"); ap.add_argument("--dopo", default="v127")
    a = ap.parse_args()
    A = json.load(open(os.path.join(OUT, f"rigioco_g1412c_{a.prima}.json")))["serie"]
    B = json.load(open(os.path.join(OUT, f"rigioco_g1412c_{a.dopo}.json")))["serie"]
    out = []
    for t, ora, voleva, pr, do in NOTE:
        fa, fb = finestra(A, t - pr, t + do), finestra(B, t - pr, t + do)
        out.append(dict(t=t, ora=ora, voleva=voleva, prima=fa, dopo=fb))
        print(f"\n{ora} ({t}) — {voleva}")
        for nome, f in ((a.prima, fa), (a.dopo, fb)):
            pf = "-" if f["primo_freno"] is None else f"{f['primo_freno'] - t:+.1f} s"
            print(f"  {nome}: max {f['max']}, primo freno {pf}, freno {f['sec_freno']} s, sterzo {f['sterzo']}")
            for s in f["segmenti"][:8]:
                print(f"     {s['t0'] - t:+.1f}..{s['t1'] - t:+.1f} v{s['v']:.1f} {s['az']} [{s['reg']}] {s['mot'][:100]}")
    json.dump(out, open(os.path.join(OUT, "note_1813.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
