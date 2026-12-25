#!/usr/bin/env python3
"""esame_v1_2_21.py — (24/12 sera, solo Mac, Pi non toccato) rigioco delle REGOLE D082.1-D082.11 (giro 24/12 17:26 col maestro).

Stesso metodo di esame_v1_2_11.py (lo riusa): la visione di bordo rifatta sul video negli istanti delle righe 'asmile_v1' del registro
(cache npz, UNA volta, col pacchetto che girava quel giorno), poi le regole di un albero rigiocate sulla cache: BASE = v1.2.20b
(~/asmile_rilasci/sorgente_v1220b, regole uguali alla 1.2.18 sul Pi) e NUOVA = ~/asmile_rilasci/sorgente_v1221.
Giri: g1637 / g1642 (16/12 giorno, cache gia' fatte), g1134 (21/12 11:34, v1.2.11), g1726 (24/12 17:26, v1.2.18, notte).

  bordo  <giro>                      cache della visione (solo g1134 e g1726: le altre ci sono)
  regole <giro> --albero <dir> --tag <t>
  confronta --base <t> --nuova <t>   episodi di freno/emergenza/sterzo NUOVI o TOLTI per giro, con le frenate vere di Daniele
                                     -> v1_2_21_regole/confronto_<base>_<nuova>.json + .md
Uso: nice -n 10 ~/.asmile_depth_venv/bin/python training/virtuale/v1_2_21_regole/esame_v1_2_21.py bordo g1726 < /dev/null
"""
import argparse, json, os, sys

QUI = os.path.dirname(os.path.abspath(__file__))
TV = os.path.abspath(os.path.join(QUI, ".."))
sys.path.insert(0, TV)
import esame_v1_2_11 as E  # noqa: E402

LOGS = E.LOGS
CACHE = os.path.join(LOGS, "_maestro_v1_2_21")
E.RIG = os.path.join(CACHE, "rigiochi_regole")
_BO = os.path.join(LOGS, "_asmile_bordo")
_SE = os.path.join(LOGS, "_sensors", "sensors")
E.GIRI.update({
    "g1134": dict(sess=os.path.join(LOGS, "session_20261221_113424"), npz=os.path.join(CACHE, "session_20261221_113424", "bordo_video.npz"),
                  reg=[os.path.join(_BO, "asmile_20261221_113427.jsonl")], sens=os.path.join(_SE, "sensors_20261030_180022_6824f070.csv"),
                  quando="2026-12-21T11:34:00", pkg=os.path.expanduser("~/asmile_rilasci/_albero_v1_2_11")),
    "g1726": dict(sess=os.path.join(LOGS, "session_20261224_172619"), npz=os.path.join(CACHE, "session_20261224_172619", "bordo_video.npz"),
                  reg=[os.path.join(_BO, "asmile_20261224_172623.jsonl")], sens=os.path.join(_SE, "sensors_20261030_180021_8a3e5c02.csv"),
                  quando="2026-12-24T17:26:00", notte=True, pkg=os.path.expanduser("~/asmile_rilasci/_albero_v1_2_18")),
})
GIRI_ESAME = ("g1637", "g1642", "g1134", "g1726")
FRENI = ("frena_dolce", "stop_linea", "emergenza")


def episodi(S, cond, gap=0.6):
    eps, cur = [], None
    for s in S:
        if cond(s) and s["v"] >= 0.5:
            if cur and s["t"] - cur["t1"] <= gap:
                cur["t1"] = s["t"]; cur["regole"].add(s["reg"]); cur["n"] += 1
            else:
                cur = dict(t0=s["t"], t1=s["t"], regole={s["reg"]}, kmh=round(s["v"] * 3.6, 1), mot=s["mot"][:140], n=1); eps.append(cur)
    return eps


def _sovr(e, eps, m=0.5):
    return any(x["t0"] - m <= e["t1"] and e["t0"] <= x["t1"] + m for x in eps)


def confronta(base, nuova):
    out = {}
    for g in GIRI_ESAME:
        try:
            A, B = E._carica(g, base), E._carica(g, nuova)
        except FileNotFoundError:
            continue
        t0 = A[0]["t"] if A else 0.0
        vere = E.frenate_vere(A)
        tipi = dict(freno=lambda s: s["az"] in FRENI, emergenza=lambda s: s["az"] == "emergenza",
                    sterzo=lambda s: bool(s.get("sl")), stop=lambda s: s["az"] == "stop_linea")
        r = dict(decisioni=[len(A), len(B)], frenate_vere_daniele=len(vere))
        for k, f in tipi.items():
            ea, eb = episodi(A, f), episodi(B, f)
            nuovi = [e for e in eb if not _sovr(e, ea)]
            tolti = [e for e in ea if not _sovr(e, eb)]
            fmt = lambda e: dict(tv=round(e["t0"] - t0, 1), dur=round(e["t1"] - e["t0"], 1), kmh=e["kmh"], regole=sorted(e["regole"]),
                                 motivo=e["mot"], daniele_frena=_sovr(e, vere, 1.0))
            r[k] = dict(prima=len(ea), dopo=len(eb), nuovi=[fmt(e) for e in nuovi], tolti=[fmt(e) for e in tolti])
        out[g] = r
    p = os.path.join(QUI, f"confronto_{base}_{nuova}")
    json.dump(out, open(p + ".json", "w"), indent=1, default=list)
    L = [f"# Rigioco regole {base} -> {nuova}", ""]
    for g, r in out.items():
        L.append(f"## {g} (decisioni {r['decisioni'][0]}/{r['decisioni'][1]}, frenate vere {r['frenate_vere_daniele']})")
        for k in ("freno", "emergenza", "stop", "sterzo"):
            x = r[k]
            L.append(f"- {k}: {x['prima']} -> {x['dopo']} episodi; nuovi {len(x['nuovi'])}, tolti {len(x['tolti'])}")
            for tag, lst in (("NUOVO", x["nuovi"]), ("TOLTO", x["tolti"])):
                for e in lst:
                    L.append(f"  - {tag} {e['tv']} s ({e['dur']} s, {e['kmh']} km/h, {'/'.join(e['regole'])})"
                             f"{' [Daniele frena]' if e['daniele_frena'] else ''}: {e['motivo'][:110]}")
        L.append("")
    open(p + ".md", "w").write("\n".join(L))
    print("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cosa", choices=("bordo", "regole", "confronta"))
    ap.add_argument("giro", nargs="?")
    ap.add_argument("--albero"); ap.add_argument("--tag"); ap.add_argument("--base"); ap.add_argument("--nuova")
    a = ap.parse_args()
    if a.cosa == "bordo":
        E.BASE = E.GIRI[a.giro]["pkg"]
        E.bordo(a.giro)
    elif a.cosa == "regole":
        E.regole(a.giro, a.albero, a.tag)
    else:
        confronta(a.base, a.nuova)


if __name__ == "__main__":
    main()
