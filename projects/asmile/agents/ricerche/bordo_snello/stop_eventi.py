#!/usr/bin/env python3
"""stop_eventi.py — asmile-bordo-snello 10/12 (Daniele: «deve riconoscere gli stop a terra», REQUISITO DURO della v1.2.1).
Misura SOLO la VISIONE sugli stop dei giri del rigioco (mai allenati): per ogni frenata di Daniele con causa 'stop' (registro del
rigioco: risultati_asmile_nuovo_bsn_<tag>.json e _confronti_v11/<sess>_bsn_<tag>.json), fra 8 s prima e 1 s dopo l'inizio della
frenata, per ogni variante:
  - px_max: pixel 'linea di stop' (classe 33) nella meta' bassa centrale dell'ingresso 512x288;
  - vista10: esiste un fotogramma con >= 300 px di linea di stop la cui distanza (mediana della Z della stereo di bordo sui pixel
    della linea, griglia 36x64) e' <= 10 m -> "stop visto entro 10 m prima della linea";
  - s_prima: quanti secondi prima della frenata di Daniele la linea e' vista (>= 300 px) per la prima volta;
  - L1: la regola di bordo STOP (L1, regole v1.2 commit d000b1b6) scatta nella finestra? con che distanza?
Riferimento "c'e' davvero una linea": NON c'e' una verita' a occhio per tutti gli eventi -> evento 'con linea' = almeno una variante
la vede entro 10 m (unione), piu' i casi con linea certa (101: 171330 07:57.9 detto da Daniele; 165941 01:15.6, riga 3 di V1_2_CANDIDATI). Richiamo = viste10 / eventi con linea.
NON VERIFICATO a occhio sugli eventi diversi dal 101: da guardare.
Uso: stop_eventi.py snIUr sns3b0 sns3b1 sns4m0 ...  (prima = c1 in uso)"""
import csv, json, os, sys
import numpy as np

ASM = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
DANIELE_LINEA = {("session_20261203_171330", "07:57.9"),     # caso 101, Daniele 10/12
                 ("session_20261207_165941", "01:15.6")}     # linea a terra (V1_2_CANDIDATI riga 3: c1 non la vede; P17)


def t0(sess):
    for r in csv.DictReader(open(os.path.join(ASM, "asmile-loggers", "asmile-001", sess, "frames_right.csv"))):
        return int(r["t_ms"]) / 1000.0


def eventi(tag):
    ev = []
    r = json.load(open(os.path.join(ASM, "training", "virtuale", f"risultati_asmile_nuovo_bsn_{tag}.json")))
    for s, v in r["sessioni"].items():
        for f in v["frenate_daniele"]:
            if f["causa"] == "stop":
                m, x = f["video"].split(":"); ev.append((s, f["video"], t0(s) + 60 * int(m) + float(x)))
    for s in ("session_20261207_165941", "session_20261207_171444"):
        c = json.load(open(os.path.join(ASM, "asmile-loggers", "_confronti_v11", f"{s}_bsn_{tag}.json")))
        for f in c["frenate_daniele"]:
            if f["causa"] == "stop":
                ev.append((s, f["video"], float(f["t"])))
    return ev


def misura(tag, ev):
    out = {}; cache = {}
    for s, vid, t in ev:
        if s not in cache:
            z = np.load(os.path.join(RUN, f"ricca_{s}_{tag}.npz")); cache = {s: (z["t_ms"] / 1000.0, z["classi"], z["Z"])}
        tt, C, Z = cache[s]
        w = np.where((tt >= t - 8) & (tt <= t + 1))[0]
        px_max, vista10, prima, dmin = 0, False, None, None
        for i in w:
            m = C[i] == 33; m[:144] = False; m[:, :128] = False; m[:, 384:] = False
            n = int(m.sum()); px_max = max(px_max, n)
            if n >= 300:
                prima = tt[i] if prima is None else prima
                ms = m.reshape(36, 8, 64, 8).any((1, 3)); zz = Z[i][ms]; zz = zz[np.isfinite(zz) & (zz > 0)]
                if zz.size:
                    d = float(np.median(zz)); dmin = d if dmin is None else min(dmin, d)
                    vista10 = vista10 or d <= 10.0
        rr = json.load(open(os.path.join(RUN, f"nuovo_{s}_bsn_{tag}.json")))
        l1 = [x for x in rr["serie"] if t - 8 <= x[0] <= t + 1 and x[3] == "L1"]
        out[(s, vid)] = dict(px_max=px_max, vista10=vista10, s_prima=None if prima is None else round(t - prima, 1),
                             d_min=None if dmin is None else round(dmin, 1), L1=(round(t - l1[0][0], 1), l1[0][4][:22]) if l1 else None)
    return out


if __name__ == "__main__":
    tags = sys.argv[1:]; ev = eventi(tags[0])
    R = {tag: misura(tag, ev) for tag in tags}
    con_linea = [k for k in R[tags[0]] if any(R[t][k]["vista10"] for t in tags) or (k in DANIELE_LINEA)]
    for s, vid, _ in ev:
        k = (s, vid)
        print(s[-15:], vid, "LINEA" if k in con_linea else "-    ", " | ".join(
            f"{t}: px {R[t][k]['px_max']} v10 {'si' if R[t][k]['vista10'] else 'no'} prima {R[t][k]['s_prima']} L1 {R[t][k]['L1']}" for t in tags))
    print(json.dumps({t: dict(richiamo_entro10=f"{sum(R[t][k]['vista10'] for k in con_linea)}/{len(con_linea)}",
                              L1_negli_eventi_con_linea=sum(1 for k in con_linea if R[t][k]['L1'])) for t in tags}))
