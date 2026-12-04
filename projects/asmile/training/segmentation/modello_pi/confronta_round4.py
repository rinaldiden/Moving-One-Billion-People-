#!/usr/bin/env python3
"""confronta_round4.py — round2 / round3 / candidati sulla STESSA prova, con INTERVALLI (bootstrap) per sapere se una
differenza e' vera o rumore (03/12: sulla prova #001 la linea di stop c'e' in 5 immagini, il cartello stop in 3, e parte
delle etichette 'persona' di SAM 3 sono sbagliate: senza intervallo si insegue il rumore).

Ingresso: le uscite di valuta_onnx.py --per-immagine (json + npz accanto). Ogni modello = 'nome=file.json:modello.onnx'.
Bootstrap a BLOCCHI: le immagini di una sessione sono fotogrammi vicini e si somigliano, quindi si ricampionano blocchi
di --blocco immagini consecutive (default 10), 1000 volte; IoU = somma tp / somma (tp+fp+fn) sul campione.
Per ogni candidato: differenza contro il riferimento (il primo) e intervallo al 90%; 'VERO+' se l'intervallo sta sopra 0,
'VERO-' se sta sotto, '~' altrimenti.
CRITERIO "top" (Daniele/coordinatore 03/12): batte round2 E round3 su tutte le classi deboli, macro >= 0,50, bordi macro
>= 0,15, accordo int8 >= 0,95, ms int8 Mac 4 thread <= 15; persona/veicolo/ostacolo/strada mai giu'.
Uso: confronta_round4.py r2=a.json:r2_fp32.onnx r3=b.json:r3_fp32.onnx r4=c.json:r4_fp32.onnx [--int8 r4=c.json:r4_int8.onnx]
     [--unita asmile-001] [--blocco 10] [--n 1000]
"""
import argparse, json, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CL = json.load(open(os.path.join(HERE, "classi_pi.json")))["classi"]
NOMI = [v["chiave"] for v in CL]
MN = json.load(open(os.path.join(HERE, "macro_avoid.json")))["macro"]
DEBOLI_MACRO = ["persona", "linea_stop", "strisce", "bici", "animale"]
MAI_GIU = ["persona", "veicolo", "ostacolo", "strada"]
DEBOLI_CL = ["cose:person", "cose:child", "cose:stroller", "cose:stop sign", "cose:stop line", "sfondo:strisce", "cose:bicycle",
             "cose:motorcycle", "cose:dog", "cose:cat", "cose:animal", "cose:pothole", "sfondo:tombino", "cose:bollard",
             "cose:chain", "cose:gate", "cose:barrier", "cose:truck"]


def carica(spec, u):
    nome, rest = spec.split("=", 1); js, onnx = rest.split(":", 1)
    d = json.load(open(js)); k = [m for m in d["modelli"] if os.path.basename(m) == os.path.basename(onnx)][0]
    z = np.load(js[:-5] + ".npz")
    b = os.path.basename(onnx)
    return dict(nome=nome, js=d["modelli"][k], res=d["modelli"][k][f"prova_{u}"], cl=z[f"{b}|{u}|cl"], ma=z[f"{b}|{u}|ma"],
                file=z[f"{b}|{u}|file"])


def iou(a, idx=None):
    """a: (N, 5, K) tp fn fp bi bu -> IoU (K,), bordi (K,)"""
    s = a.sum(0) if idx is None else a[idx].sum(0)
    den = s[0] + s[1] + s[2]
    return np.where(den > 0, s[0] / np.maximum(den, 1), np.nan), np.where(s[4] > 0, s[3] / np.maximum(s[4], 1), np.nan)


def campioni(n, blocco, nb, rng):
    starts = np.arange(0, n, blocco)
    for _ in range(nb):
        sc = rng.choice(starts, size=len(starts), replace=True)
        yield np.concatenate([np.arange(s, min(s + blocco, n)) for s in sc])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("modelli", nargs="+"); ap.add_argument("--int8", action="append", default=[])
    ap.add_argument("--unita", default="asmile-001"); ap.add_argument("--blocco", type=int, default=10); ap.add_argument("--n", type=int, default=1000)
    a = ap.parse_args()
    M = [carica(s, a.unita) for s in a.modelli]
    I8 = {s.split("=", 1)[0]: carica(s, a.unita) for s in a.int8}
    for m in M[1:]:
        assert (m["file"] == M[0]["file"]).all(), "prove diverse: stessi file richiesti"
    n = len(M[0]["file"]); rng = np.random.RandomState(0)
    idxs = list(campioni(n, a.blocco, a.n, rng))
    print(f"PROVA {a.unita}: {n} immagini; bootstrap {a.n} x blocchi da {a.blocco}; intervallo 90%")
    ref = M[0]

    def tabella(chiave, nomi, sel):
        ids = [nomi.index(x) for x in sel]
        head = f"{'':22s}" + "".join(f"{m['nome']:>9s}" for m in M) + "".join(f"  {m['nome']}-{ref['nome']} [90%]          " for m in M[1:])
        print(head)
        bs = {m["nome"]: np.array([iou(m[chiave], ix)[0][ids] for ix in idxs]) for m in M}
        for j, c in enumerate(sel):
            vals = [iou(m[chiave])[0][ids[j]] for m in M]
            s = f"{c:22s}" + "".join(f"{v:9.3f}" for v in vals)
            for m in M[1:]:
                d = bs[m["nome"]][:, j] - bs[ref["nome"]][:, j]
                d = d[~np.isnan(d)]
                if len(d) == 0:
                    s += f"  {'-':30s}"; continue
                lo, hi = np.percentile(d, [5, 95]); dd = vals[M.index(m)] - vals[0]
                tag = "VERO+" if lo > 0 else ("VERO-" if hi < 0 else "~")
                s += f"  {dd:+.3f} [{lo:+.3f},{hi:+.3f}] {tag:5s}"
            print(s)
    print("\n== MACRO (IoU)"); tabella("ma", MN, MN)
    print("\n== CLASSI deboli (IoU)"); tabella("cl", NOMI, DEBOLI_CL)
    print("\n== medie")
    for m in M:
        r = m["res"]; i8 = I8.get(m["nome"])
        ms = [x for x in (i8 or m)["js"].get("ms_mac_cpu") or [] if x["thread"] == 4]
        print(f"{m['nome']:8s} macro {r['macro']['miou_presenti']:.3f}  61cl {r['miou_presenti']:.3f}  bordi macro {r['bordi']['macro']['media']:.3f}"
              f"  bordi 61cl {r['bordi']['media']:.3f}  corridoio {r['corridoio']['macro']['miou_presenti']:.3f}"
              + (f" | int8 macro {i8['res']['macro']['miou_presenti']:.3f} bordi {i8['res']['bordi']['macro']['media']:.3f}"
                 f" accordo {i8['res'].get('accordo_pixel_col_primo')} ms4 {ms[0]['p50'] if ms else '-'}" if i8 else ""))
    print("\n== BORDI per macro (Boundary IoU 3 px)")
    print(f"{'':22s}" + "".join(f"{m['nome']:>9s}" for m in M))
    for j, c in enumerate(MN):
        print(f"{c:22s}" + "".join(f"{(m['res']['bordi']['macro']['per_classe'][c] or 0):9.3f}" for m in M))
    # tombino vs buca (Daniele: i tombini a filo strada NON sono ostacoli)
    t, b = NOMI.index("sfondo:tombino"), NOMI.index("cose:pothole")
    print("\n== tombino vs buca (dalla confusione)")
    for m in M:
        cm = np.array(m["res"]["confusione"])
        print(f"{m['nome']:8s} tombino visto come buca {cm[t, b] / max(cm[t].sum(), 1):.3f}   buca vista come tombino {cm[b, t] / max(cm[b].sum(), 1):.3f}"
              f"   tombino giusto {cm[t, t] / max(cm[t].sum(), 1):.3f}   buca giusta {cm[b, b] / max(cm[b].sum(), 1):.3f}")
    # criterio
    if len(M) >= 3:
        c = M[-1]; mc = c["res"]["macro"]["per_classe"]; no = []
        for m in M[:-1]:
            mm = m["res"]["macro"]["per_classe"]
            for k in DEBOLI_MACRO:
                if (mc[k] or 0) <= (mm[k] or 0):
                    no.append(f"{k}: {c['nome']} {mc[k]:.3f} non batte {m['nome']} {mm[k]:.3f}")
            for k in MAI_GIU:
                if (mc[k] or 0) < (mm[k] or 0) - 0.01:
                    no.append(f"{k} giu' contro {m['nome']}: {mm[k]:.3f} -> {mc[k]:.3f}")
        if c["res"]["macro"]["miou_presenti"] < 0.50:
            no.append(f"macro {c['res']['macro']['miou_presenti']:.3f} < 0,50")
        if c["res"]["bordi"]["macro"]["media"] < 0.15:
            no.append(f"bordi macro {c['res']['bordi']['macro']['media']:.3f} < 0,15")
        i8 = I8.get(c["nome"])
        if i8:
            if (i8["res"].get("accordo_pixel_col_primo") or 0) < 0.95:
                no.append(f"accordo int8 {i8['res'].get('accordo_pixel_col_primo')} < 0,95")
            ms = [x for x in i8["js"].get("ms_mac_cpu") or [] if x["thread"] == 4]
            if ms and ms[0]["p50"] > 15:
                no.append(f"ms int8 4 thread {ms[0]['p50']} > 15")
        else:
            no.append("int8 non misurato")
        print("\nCRITERIO top per " + c["nome"] + ": " + ("PASSA" if not no else "NON PASSA:\n  - " + "\n  - ".join(no)))


if __name__ == "__main__":
    main()
