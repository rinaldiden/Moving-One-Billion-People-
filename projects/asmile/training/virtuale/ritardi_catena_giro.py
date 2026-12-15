#!/usr/bin/env python3
"""ritardi_catena_giro.py — per ogni frenata chiesta da Asmile in moto, i tempi tratto per tratto (v1.2.7, 15/12).

  fotogramma (t_ms dello scatto)  -> decisione (t_mono del messaggio, prima delle regole)
  -> richiesta scritta (fine delle regole: riga asmile_v1 dello stesso seq) -> letta dal limiter (prima riga attivo_* con quel seq)
  -> primo comando al servo (angolo che sale) -> angolo di morso (MORSO_DEG, sopra si vede la decelerazione nel giro 14/12 18:13)
  e per lo sterzo: fotogramma -> scelta del servizio sterzo (= primo set_current al VESC, ritardo_ms ~1 ms dopo).

Uso: python3 ritardi_catena_giro.py CARTELLA_REGISTRI [--json out.json]
Legge solo: asmile_*.jsonl, attivo_*.csv, sterzo_*.jsonl. Tutti gli orologi sono CLOCK_MONOTONIC = BOOTTIME del Pi (s).
"""
import argparse
import csv
import glob
import json
import os
import statistics as S

MORSO_DEG = (24.0, 33.0)        # 24 = morso del 25/11 (21-24); 33 = sopra la decel del giro 14/12 18:13 supera 0,2 m/s2 in mediana
V_MOTO = 0.5


def q(xs, p):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    return round(xs[min(len(xs) - 1, int(p * len(xs)))], 1)


def riassunto(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return dict(n=0)
    return dict(n=len(xs), p50=round(S.median(xs), 1), p95=q(xs, 0.95), max=round(max(xs), 1))


def carica(d):
    fa = sorted(glob.glob(os.path.join(d, "asmile_*.jsonl")))[0]
    v1 = {}
    for ln in open(fa):
        try:
            r = json.loads(ln)
        except ValueError:
            continue
        if r.get("cosa") == "asmile_v1" and r.get("seq") is not None:
            v1[r["seq"]] = r
    att = list(csv.DictReader(open(sorted(glob.glob(os.path.join(d, "attivo_*.csv")))[0])))
    st = []
    for p in glob.glob(os.path.join(d, "sterzo_2*.jsonl")):
        for ln in open(p):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("cosa") == "sterzo_scelta" and r.get("attivo") and r.get("t_ms_asmile"):
                st.append(r)
    return v1, att, st


def f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def frenate(v1, att):
    out = []
    prima = {}
    for i, r in enumerate(att):                  # prima riga in cui il limiter vede ogni seq
        s = r.get("av_seq")
        if s and s not in prima:
            prima[s] = i
    prec = None
    for i, r in enumerate(att):
        req = r.get("av_req")
        nuova = req in ("frenata", "emergenza") and prec not in ("frenata", "emergenza")
        prec = req
        if not nuova or (f(r["v"]) or 0) < V_MOTO or not r.get("av_seq"):
            continue
        s = r["av_seq"]
        il = prima.get(s, i)
        t_letta = f(att[il]["t"])
        ang0 = f(att[max(0, il - 1)]["angolo"]) or 0.0     # angolo del ciclo PRIMA della lettura (nella riga letta e' gia' il comando nuovo)
        t_foto = f(r["av_t_ms"]) / 1000.0
        t_dec = f(r["av_t_mono"])
        rv = v1.get(int(s))
        t_scr = rv["t_mono"] if rv else None
        t_cmd = t_m1 = t_m2 = None
        for k in range(il, min(len(att), il + 250)):          # stesso ciclo della lettura = 0 ms
            a = f(att[k]["angolo"]) or 0.0
            t = f(att[k]["t"])
            if t_cmd is None and a > ang0 + 0.2:
                t_cmd = t
            if t_m1 is None and a >= MORSO_DEG[0]:
                t_m1 = t
            if t_m2 is None and a >= MORSO_DEG[1]:
                t_m2 = t
                break
        ms = lambda a, b: None if (a is None or b is None) else (b - a) * 1000.0
        out.append(dict(seq=int(s), livello=r["av_livello"], regola=r.get("av_regola"), v=f(r["v"]), ang0=ang0,
                        foto_decisione=ms(t_foto, t_dec), decisione_scritta=ms(t_dec, t_scr), scritta_letta=ms(t_scr, t_letta),
                        letta_comando=ms(t_letta, t_cmd), foto_comando=ms(t_foto, t_cmd),
                        comando_morso24=ms(t_cmd, t_m1), comando_morso33=ms(t_cmd, t_m2), foto_morso33=ms(t_foto, t_m2)))
    return out


def sterzate(st):
    return [dict(foto_vesc=r["t_mono"] * 1000.0 - r["t_ms_asmile"], regola=r.get("regola")) for r in st]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cartella")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    v1, att, st = carica(a.cartella)
    fr = frenate(v1, att)
    sz = sterzate(st)
    tratti = ["foto_decisione", "decisione_scritta", "scritta_letta", "letta_comando", "foto_comando",
              "comando_morso24", "comando_morso33", "foto_morso33"]
    res = {"frenate_in_moto": len(fr), "tratti_ms": {k: riassunto([x[k] for x in fr]) for k in tratti},
           "angolo_di_partenza": riassunto([x["ang0"] for x in fr]),
           "sterzo_foto_vesc_ms": riassunto([x["foto_vesc"] for x in sz])}
    print(json.dumps(res, indent=1))
    if a.json:
        json.dump(dict(res, frenate=fr, sterzate=sz), open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
