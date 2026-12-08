#!/usr/bin/env python3
"""studia_ingressi.py — STUDIO NEL TEMPO di chi entra nel corridoio (Daniele 08/12, video v1.1 165941 01:18.4 f1176, correzione 2:
"allargare la visuale vicino: sotto 5 m chi e' nel cono dell'immagine e si muove verso il corridoio = da tenere d'occhio, pronto ad
azionare; 5-10 m verifica e stai pronto; oltre 10 m conta solo chi e' nel corridoio. Creare uno studio nel tempo di queste dinamiche per
dare ad Asmile distanze e situazioni di azione preventiva").

Legge i rigiochi della catena di bordo (asmile_nuovo / confronto_v11: ~/.asmile_seg_models/pi/runs/tempo_v5/nuovo_<sess>_<tag>.json,
oggetti TRACCIATI per fotogramma a 5 Hz: distanza, bordi rispetto al corridoio 1,30 m, velocita' laterale propria dei bordi) e i sensori
di Daniele (asmile-loggers/_maestro_video/<sess>.jsonl: velocita', decelerazione, frenata). Per ogni traccia di persona/bici/veicolo:
  - PRIMO MOMENTO in cui va verso il corridoio (bordo interno verso il centro >= 0,20 m/s tolti 2 sigma, seguita >= 0,6 s): distanza d0,
    distanza dal bordo del corridoio gap0, velocita' laterale v0, tempo che le servirebbe per entrare t_in = gap0 / v0, nostro tempo di
    arrivo t_arr = d0 / v;
  - se ENTRA davvero nel corridoio (gap <= 0) entro 4 s e quando; se Daniele FRENA (in frenata o decel > 0,8 m/s2) da 0,5 s prima del
    primo momento fino a 1 s dopo l'ingresso (o 3 s se non entra).
Poi per fascia di distanza (< 5 m, 5-10 m, > 10 m): quante entrano, quante volte Daniele frena, distanze/gap/velocita' tipiche, anticipo
(secondi fra il primo segnale e l'ingresso) e, per soglie candidate del margine C6 (t_in <= t_arr + m) e della fascia laterale, quante
entrate vere prende la regola e quanti allarmi su chi non entra -> distanze e soglie consigliate.
Uscite: training/virtuale/studio_ingressi.json + .md. Solo Mac, secondi.
Uso: ~/.asmile_depth_venv/bin/python training/virtuale/studia_ingressi.py [--tag v1_1c] [--sessioni a,b] [--tag-sess sess=tag,...]
"""
import argparse, json, os
import numpy as np

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
RUN = os.path.expanduser("~/.asmile_seg_models/pi/runs/tempo_v5")
MV = os.path.join(ASM, "asmile-loggers", "_maestro_video")
HW = 0.65
SESSIONI = {"session_20261203_114254": "v1_1c", "session_20261203_171330": "v1_1c", "session_20261203_173452": "v1_1c",
            "session_20261201_151327": "v1_1c", "session_20261130_155957_39cced83": "v1_1c",
            "session_20261207_165941": "v11c", "session_20261207_171444": "v11c"}
FASCE = (("sotto 5 m", 0.0, 5.0), ("5-10 m", 5.0, 10.0), ("oltre 10 m", 10.0, 99.0))
V_MIN, ETA_MIN, ENTRA_ENTRO = 0.20, 0.6, 4.0


def bordo(o):
    """(gap dal bordo del corridoio (<= 0 dentro), velocita' del bordo interno verso il centro, sigma)."""
    if o["xr0"] + o["xr1"] >= 0:
        return o["xr0"] - HW, -o.get("vx0", 0.0), o.get("sx0", 9.0)
    return -HW - o["xr1"], o.get("vx1", 0.0), o.get("sx1", 9.0)


def studia(sess, tag):
    f = os.path.join(RUN, f"nuovo_{sess}_{tag}.json")
    if not os.path.exists(f):
        return None
    nv = json.load(open(f))
    L = [json.loads(l) for l in open(os.path.join(MV, f"{sess}.jsonl"))]
    fot = {round(x["t_ms"] / 1000, 2): x for x in L if x.get("tipo") == "fotogramma"}
    tt = np.array(sorted(fot)); t0 = L[0]["t0_ms"] / 1000
    def daniele(t):
        r = fot[tt[int(np.argmin(abs(tt - t)))]]
        return r["v"], bool(r.get("in_frenata")) or (-r.get("acc", 0) > 0.8 and r["v"] > 1.0)
    tracce = {}
    for s, vk in zip(nv["serie"], nv["viste"]):
        for o in vk:
            if "cat" not in o or o["cat"] not in ("vulnerabile", "veicolo") or not o.get("tenuto"):
                continue
            g, vin, sg = bordo(o)
            tracce.setdefault((o["cat"], o["id"]), []).append(dict(t=s[0], v=s[1], d=o["d"], gap=g, vin=vin, sg=sg, eta=o["eta_s"],
                                                                   classe=o["classe"], az=s[2], reg=s[3]))
    ep = []
    for (cat, tid), h in tracce.items():
        h.sort(key=lambda q: q["t"])
        primo = next((q for q in h if q["gap"] > 0 and q["eta"] >= ETA_MIN and q["vin"] - 2 * q["sg"] >= V_MIN), None)
        if primo is None:
            continue
        dentro = next((q for q in h if q["t"] > primo["t"] and q["gap"] <= 0 and q["t"] - primo["t"] <= ENTRA_ENTRO), None)
        fine = dentro["t"] + 1.0 if dentro else primo["t"] + 3.0
        fr = [daniele(t)[1] for t in np.arange(primo["t"] - 0.5, fine + 0.01, 0.2)]
        v = max(primo["v"], 0.3); vin = max(primo["vin"], 1e-3)
        asm = [q for q in h if primo["t"] - 0.5 <= q["t"] <= fine]
        ep.append(dict(sessione=sess, video=f"{int((primo['t'] - t0) // 60):02d}:{(primo['t'] - t0) % 60:04.1f}", cat=cat, classe=primo["classe"],
                       d0=round(primo["d"], 2), gap0=round(primo["gap"], 2), v_lat=round(primo["vin"], 2), v_noi=round(primo["v"], 2),
                       t_in=round(primo["gap"] / vin, 2), t_arr=round(primo["d"] / v, 2), entra=dentro is not None,
                       anticipo_s=round(dentro["t"] - primo["t"], 2) if dentro else None, d_ingresso=round(dentro["d"], 2) if dentro else None,
                       daniele_frena=any(fr), asmile=sorted({q["reg"] for q in asm if q["az"] in ("rallenta", "frena_dolce", "emergenza")})))
    return ep


def riassunto(ep):
    out = {}
    for nome, a, b in FASCE:
        e = [x for x in ep if a <= x["d0"] < b]
        en = [x for x in e if x["entra"]]; ne = [x for x in e if not x["entra"]]
        q = lambda xs, k, p: round(float(np.percentile([x[k] for x in xs], p)), 2) if xs else None
        out[nome] = dict(episodi=len(e), entrano=len(en), non_entrano=len(ne),
                         daniele_frena_se_entra=sum(x["daniele_frena"] for x in en), daniele_frena_se_non_entra=sum(x["daniele_frena"] for x in ne),
                         gap0_entrano_p50=q(en, "gap0", 50), gap0_entrano_p90=q(en, "gap0", 90), gap0_non_entrano_p50=q(ne, "gap0", 50),
                         v_lat_entrano_p50=q(en, "v_lat", 50), v_lat_non_entrano_p50=q(ne, "v_lat", 50),
                         anticipo_s_p50=q(en, "anticipo_s", 50), anticipo_s_p10=q(en, "anticipo_s", 10),
                         d_ingresso_p50=q(en, "d_ingresso", 50))
    return out


def soglie(ep):
    """per fascia: margine C6 m (t_in <= t_arr + m) e fascia laterale G (gap0 <= G): entrate prese / allarmi su chi non entra."""
    out = {}
    for nome, a, b in FASCE:
        e = [x for x in ep if a <= x["d0"] < b]
        if not e:
            continue
        righe = []
        for G in (0.5, 1.0, 1.35, 2.0, 3.0, 6.0):
            for m in (0.0, 0.5, 1.0, 2.0):
                sel = [x for x in e if x["gap0"] <= G and x["t_in"] <= x["t_arr"] + m]
                tp = sum(x["entra"] for x in sel); fp = len(sel) - tp; ne = sum(x["entra"] for x in e)
                righe.append(dict(fascia_m=G, margine_s=m, entrate_prese=tp, entrate_tot=ne, allarmi_non_entra=fp,
                                  presa_pct=round(100 * tp / ne, 1) if ne else None, precisione_pct=round(100 * tp / len(sel), 1) if sel else None))
        # consiglio: la fascia/margine piu' stretti che prendono >= 90% delle entrate (se non basta: il massimo), a parita' meno allarmi
        ok = [r for r in righe if r["presa_pct"] is not None and r["presa_pct"] >= 90.0]
        best = min(ok, key=lambda r: (r["allarmi_non_entra"], r["fascia_m"], r["margine_s"])) if ok else (max(righe, key=lambda r: (r["presa_pct"] or 0, -r["allarmi_non_entra"])) if righe else None)
        out[nome] = dict(tabella=righe, consiglio=best)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag-sess", default="", help="sess=tag,... (default: SESSIONI)")
    a = ap.parse_args()
    S = dict(SESSIONI)
    for kv in filter(None, a.tag_sess.split(",")):
        k, v = kv.split("="); S[k] = v
    ep, usate = [], []
    for sess, tag in S.items():
        e = studia(sess, tag)
        if e is not None:
            ep += e; usate.append(f"{sess} ({tag})")
    R = dict(_nota=__doc__.split("\n")[0], sessioni=usate, episodi=len(ep), fasce=riassunto(ep), soglie=soglie(ep), lista=ep)
    json.dump(R, open(os.path.join(QUI, "studio_ingressi.json"), "w"), indent=1, ensure_ascii=False)
    md = ["# Studio nel tempo: chi entra nel corridoio (08/12)", "",
          "Script: `training/virtuale/studia_ingressi.py` (correzione 2 di Daniele, video v1.1 165941 01:18.4). Giri: " + ", ".join(usate) + ".",
          "Dati: oggetti tracciati dalla catena di bordo v1.1 corretta (5 Hz) e sensori di Daniele. Episodio = una persona/bici/veicolo FUORI dal "
          "corridoio 1,30 m che va verso di lui (bordo interno >= 0,20 m/s tolti 2 sigma, seguita >= 0,6 s). Entra = arriva nel corridoio entro 4 s. "
          "Daniele frena = in frenata o decel > 0,8 m/s2 da 0,5 s prima a 1 s dopo l'ingresso.", "",
          f"Episodi: **{len(ep)}**.", "",
          "| fascia (distanza al primo segnale) | episodi | entrano | Daniele frena (entrano / non entrano) | gap dal corridoio p50 / p90 (entrano) | gap p50 (non entrano) | vel. laterale p50 entrano / non | anticipo p50 / p10 | distanza all'ingresso p50 |",
          "|---|---|---|---|---|---|---|---|---|"]
    for nome, s in R["fasce"].items():
        md.append(f"| {nome} | {s['episodi']} | {s['entrano']} | {s['daniele_frena_se_entra']} / {s['daniele_frena_se_non_entra']} | {s['gap0_entrano_p50']} / {s['gap0_entrano_p90']} m | "
                  f"{s['gap0_non_entrano_p50']} m | {s['v_lat_entrano_p50']} / {s['v_lat_non_entrano_p50']} m/s | {s['anticipo_s_p50']} / {s['anticipo_s_p10']} s | {s['d_ingresso_p50']} m |")
    md += ["", "## Soglie consigliate (la fascia laterale e il margine C6 piu' stretti che prendono >= 90% delle entrate con meno allarmi)", "",
           "| fascia distanza | fascia laterale G (m dal bordo) | margine C6 (t_in <= t_arr + m) | entrate prese | allarmi su chi non entra | precisione |", "|---|---|---|---|---|---|"]
    for nome, s in R["soglie"].items():
        c = s["consiglio"]
        if c:
            md.append(f"| {nome} | {c['fascia_m']} | {c['margine_s']} s | {c['entrate_prese']}/{c['entrate_tot']} ({c['presa_pct']}%) | {c['allarmi_non_entra']} | {c['precisione_pct']}% |")
    md += ["", "Tabelle complete (tutte le coppie G, m) in `studio_ingressi.json`. Episodi uno per uno:", "",
           "| giro | video | classe | d0 m | gap0 m | v lat m/s | t_in s | t_arr s | entra | anticipo s | Daniele frena | Asmile (regole che frenano) |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for x in sorted(ep, key=lambda x: (x["sessione"], x["video"])):
        md.append(f"| {x['sessione'][-6:]} | {x['video']} | {x['classe']} | {x['d0']} | {x['gap0']} | {x['v_lat']} | {x['t_in']} | {x['t_arr']} | {'SI' if x['entra'] else 'no'} | "
                  f"{x['anticipo_s'] if x['anticipo_s'] is not None else ''} | {'SI' if x['daniele_frena'] else 'no'} | {', '.join(x['asmile'])} |")
    open(os.path.join(QUI, "studio_ingressi.md"), "w").write("\n".join(md) + "\n")
    print(json.dumps(R["fasce"], indent=1, ensure_ascii=False))
    for nome, s in R["soglie"].items():
        print(nome, s["consiglio"])


if __name__ == "__main__":
    main()
