#!/usr/bin/env python3
"""rigioca_moto_relativo.py — rigioca la POLICY (pi/autonomous/policy) sul REGISTRO DI BORDO di Asmile
(asmile-loggers/asmile-001/_asmile_bordo/asmile_*.jsonl: campioni ~3 Hz con v ruota e oggetti d/xr0/xr1/h/classe/fonte)
e la confronta con le frenate VERE di Daniele (training/set_manovre/manovre_001.csv, stesso orologio t_ms del giro).
Daniele 04/12 (R3 moto relativo + frenata dritta dosata sulla decelerazione di chi ci precede): conta le frenate/emergenze
in moto PRIMA e DOPO la regola (--radice = albero con la policy di prima, es. estratto da git) e lista:
  - episodi tolti dalla regola (la policy di prima frenava, la nuova resta in ALLERTA), con minuto del video;
  - PERICOLOSI: frenate di Daniele che la policy di prima copriva (STOP/EMERGENZA entro ANTICIPO_S prima .. TOLL_S dopo
    l'inizio) e la nuova no.
Uso: python3 rigioca_moto_relativo.py [--radice <albero policy prima>] [--json uscita.json]
     (senza --radice usa la policy di questo repo; per il confronto lancia due volte o usa --confronta <albero prima>)"""
import argparse, csv, glob, importlib, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
BORDO = os.path.join(ASM, "asmile-loggers", "asmile-001", "_asmile_bordo")
LOGS = os.path.join(ASM, "asmile-loggers", "asmile-001")
MANOVRE = os.path.join(ASM, "training", "set_manovre", "manovre_001.csv")
IN_MOTO, ANTICIPO_S, TOLL_S, GAP_S = 1.0, 2.0, 0.5, 0.6
MOBILI = {"persona", "bici", "veicolo", "animale"}


def carica_policy(radice):
    """(carica, Mondo, Policy) dall'albero 'radice' (cartella che contiene pi/autonomous e config)."""
    aut = os.path.join(radice, "pi", "autonomous")
    for k in [m for m in sys.modules if m == "policy" or m.startswith("policy.") or m.startswith("avoid_collision")
              or m in ("corridoio", "soglie")]:
        del sys.modules[k]
    sys.path.insert(0, aut)
    try:
        par = importlib.import_module("policy.parametri"); mon = importlib.import_module("policy.mondo")
        sta = importlib.import_module("policy.stati")
    finally:
        sys.path.remove(aut)
    return par.carica, mon.Mondo, sta.Policy


def campioni(f, solo_mobili=False):
    """--solo-mobili: solo persone/bici/veicoli/animali, per misurare la regola R3 senza le emergenze dei muri (problema a parte)."""
    out = []
    for l in open(f, errors="ignore"):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") in ("campione", "pronto", "stretto", "frenata", "emergenza") and r.get("t_ms") is not None:
            bl = [dict(d=o["d"], xr0=o["xr0"], xr1=o["xr1"], h=o.get("h"), classe=o.get("classe"), fonte=o.get("fonte", "stereo"))
                  for o in (r.get("oggetti") or []) if o.get("d") is not None and o.get("xr0") is not None and o["d"] > 0
                  and (not solo_mobili or o.get("classe") in MOBILI)]
            out.append((r["t_ms"] / 1000, float(r.get("v") or 0.0), bl, r.get("cosa")))
    out.sort(key=lambda x: x[0])
    return out


def gira(cs, trio):
    carica, Mondo, Policy = trio
    P = carica(); m, p, out = Mondo(P), Policy(P), []
    for t, v, bl, _ in cs:
        o = p.passo(t, m.aggiorna(t, v, bl))
        out.append((t, v, o["stato"], o.get("allerta", False), o["motivo"], (o.get("critico") or {}).get("cat")))
    return out


def episodi(serie, attivo):
    ep, cur = [], None
    for x in serie:
        if attivo(x):
            if cur and x[0] - cur[1] <= GAP_S:
                cur[1] = x[0]; cur[2].append(x)
            else:
                if cur:
                    ep.append(cur)
                cur = [x[0], x[0], [x]]
    if cur:
        ep.append(cur)
    return ep


def frenate_daniele(t0, t1, giorno):
    out = []
    for r in csv.DictReader(open(MANOVRE)):
        if r["tipo"] == "frenata" and r["chi"] == "Daniele" and giorno in r["file_sensori"]:
            t = int(r["t_ms"]) / 1000
            if t0 <= t <= t1:
                out.append((t, r["classe"], float(r["v0_kmh"] or 0), float(r["dec_picco"] or 0)))
    return out


def scarto_registro(f):
    """wall - t_ms del registro di bordo (s): identifica l'avvio del Pi (t_ms = CLOCK_BOOTTIME riparte a ogni avvio)."""
    for l in open(f, errors="ignore"):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("t_wall") and r.get("t_ms") is not None:
            return r["t_wall"] - r["t_ms"] / 1000
    return None


def video_di(t, off=None):
    """(sessione, mm:ss) del video #001 dello STESSO AVVIO (metadata wall_minus_boottime entro 2 s da off) che copre t."""
    for fl in glob.glob(os.path.join(LOGS, "session_*", "frames_left.csv")):
        md = os.path.join(os.path.dirname(fl), "metadata.json")
        if off is not None:
            try:
                if abs(json.load(open(md))["clock_map_start"]["wall_minus_boottime_s"] - off) > 2.0:
                    continue
            except (OSError, KeyError, ValueError):
                continue
        try:
            with open(fl) as fh:
                next(fh); a = int(next(fh).split(",")[1]) / 1000
            with open(fl, "rb") as fh:
                fh.seek(0, 2); n = fh.tell(); fh.seek(max(0, n - 300)); b = int(fh.read().decode().strip().splitlines()[-1].split(",")[1]) / 1000
        except (StopIteration, ValueError, IndexError):
            continue
        if a <= t <= b and abs(b - a) < 7200:
            s = t - a
            return os.path.basename(os.path.dirname(fl)), f"{int(s // 60):02d}:{s % 60:04.1f}"
    return None, None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--confronta", help="albero con la policy di PRIMA (cartella con pi/ e config/)")
    ap.add_argument("--json"); ap.add_argument("--solo-mobili", action="store_true"); a = ap.parse_args()
    dopo_t = carica_policy(ASM)
    prima_t = carica_policy(a.confronta) if a.confronta else None
    rapp = dict(registri=[], tolti=[], pericolosi=[], aggiunti=[])
    agisce = lambda x: x[2] in ("STOP", "EMERGENZA") and x[1] > IN_MOTO
    for f in sorted(glob.glob(os.path.join(BORDO, "asmile_*.jsonl"))):
        cs = campioni(f, a.solo_mobili)
        if len(cs) < 20:
            continue
        giorno = os.path.basename(f).split("_")[1]; off = scarto_registro(f)
        dopo = gira(cs, dopo_t); prima = gira(cs, prima_t) if prima_t else dopo
        e_d, e_p = episodi(dopo, agisce), episodi(prima, agisce)
        all_d = episodi(dopo, lambda x: x[3] and x[1] > IN_MOTO)
        em = lambda ep: sum(any(x[2] == "EMERGENZA" for x in e[2]) for e in ep)
        dan = frenate_daniele(cs[0][0], cs[-1][0], giorno)
        cop = lambda ser, t: any(agisce(x) for x in ser if t - ANTICIPO_S <= x[0] <= t + TOLL_S)
        rapp["registri"].append(dict(file=os.path.relpath(f, ASM), campioni=len(cs), frenate_daniele=len(dan),
                                     episodi_prima=len(e_p), emergenze_prima=em(e_p), episodi_dopo=len(e_d), emergenze_dopo=em(e_d),
                                     allerte_dopo=len(all_d),
                                     secondi_frena_prima=round(sum(b[0] - a_[0] for a_, b in zip(prima, prima[1:]) if agisce(a_)), 1),
                                     secondi_frena_dopo=round(sum(b[0] - a_[0] for a_, b in zip(dopo, dopo[1:]) if agisce(a_)), 1),
                                     daniele_coperte_prima=sum(cop(prima, t) for t, *_ in dan),
                                     daniele_coperte_dopo=sum(cop(dopo, t) for t, *_ in dan)))
        for e in e_p:                                  # episodi di prima spariti dopo
            if not any(agisce(x) for x in dopo if e[0] - 0.3 <= x[0] <= e[1] + 0.3):
                st = [x for x in prima if e[0] <= x[0] <= e[1]]
                cats = sorted({x[5] for x in st if x[5]}); sess, mm = video_di(e[0], off)
                al = [x for x in dopo if e[0] <= x[0] <= e[1] and x[3]]
                rapp["tolti"].append(dict(registro=os.path.basename(f), sessione=sess, video=mm, t_s=round(e[0], 1),
                                          durata_s=round(e[1] - e[0], 1), v_kmh=round(max(x[1] for x in st) * 3.6, 1),
                                          prima=sorted({x[2] for x in st}), motivo_prima=st[0][4], categorie=cats,
                                          dopo=("ALLERTA: " + al[0][4]) if al else sorted({x[2] for x in dopo if e[0] <= x[0] <= e[1]})))
        for e in e_d:                                  # episodi nuovi (frenata per decelerazione di chi precede)
            if not any(agisce(x) for x in prima if e[0] - 0.3 <= x[0] <= e[1] + 0.3):
                st = [x for x in dopo if e[0] <= x[0] <= e[1]]; sess, mm = video_di(e[0], off)
                rapp["aggiunti"].append(dict(registro=os.path.basename(f), sessione=sess, video=mm, t_s=round(e[0], 1),
                                             durata_s=round(e[1] - e[0], 1), motivo=st[0][4]))
        for e in all_d:                                # casi simili (R3): ALLERTA per chi va come noi / si allontana
            st = [x for x in dopo if e[0] <= x[0] <= e[1] and x[3]]; sess, mm = video_di(e[0], off)
            pr_ = [x for x in prima if e[0] <= x[0] <= e[1]]
            rapp.setdefault("allerte", []).append(dict(
                registro=os.path.basename(f), sessione=sess, video=mm, t_s=round(e[0], 1), durata_s=round(e[1] - e[0], 1),
                v_kmh=round(max(x[1] for x in st) * 3.6, 1), motivo=st[0][4], stati_dopo=sorted({x[2] for x in st}),
                prima=sorted({x[2] for x in pr_}),
                prima_agiva_per_mobile=sum(1 for x in pr_ if agisce(x) and x[5] in ("vulnerabile", "bici", "veicolo")),
                daniele_frena=any(e[0] - ANTICIPO_S <= td <= e[1] + TOLL_S for td, *_ in dan)))
        for t, cl, v0, dp in dan:
            if cop(prima, t) and not cop(dopo, t):
                sess, mm = video_di(t, off)
                rapp["pericolosi"].append(dict(registro=os.path.basename(f), sessione=sess, video=mm, t_s=round(t, 1),
                                               classe=cl, v0_kmh=v0, dec_picco=dp,
                                               dopo=[x[4] for x in dopo if t - ANTICIPO_S <= x[0] <= t + TOLL_S][:3]))
    print(json.dumps(rapp, ensure_ascii=False, indent=1))
    if a.json:
        json.dump(rapp, open(a.json, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
