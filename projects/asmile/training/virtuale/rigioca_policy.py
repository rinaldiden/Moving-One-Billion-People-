#!/usr/bin/env python3
"""rigioca_policy.py — rigioca la POLICY deterministica (pi/autonomous/policy) su un registro VERO di avoid_collision
(/data/logging/avoid_collision/*.jsonl, ogni campione ha t_ms, v e i blob della stereo [d, xr0, xr1, h]) e la mette a
confronto con quello che avoid ha deciso in quel giro (notte 01/12, critico: "il rigioco sui registri veri da' un numero
reale"). Niente bici, niente Pi: stessi ostacoli, stessa velocita' misurata, decisione diversa.

Episodio = tratto continuo in cui chi decide NON e' in crociera (policy: stato != NORMALE; avoid: livello
frenata/emergenza/stretto/pronto). Per ogni episodio: inizio, durata, velocita', ostacolo piu' vicino, e se l'altro
decisore nello stesso tratto (+-1 s) ha fatto qualcosa. Il rapporto conta: episodi solo-avoid (frenate che la policy
non avrebbe fatto), solo-policy, comuni; e le EMERGENZE di avoid non coperte dalla policy (da guardare una per una:
o la policy sbaglia o avoid frenava per niente, come i muri in curva del 30/11).
Uso: python3 rigioca_policy.py <registro_avoid.jsonl> [--rapporto agents/rapporti] [--frenate frenate_giro.txt]
"""
import argparse, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from policy.parametri import carica   # noqa: E402
from policy.mondo import Mondo        # noqa: E402
from policy.stati import Policy       # noqa: E402

LIV_AVOID = ("frenata", "emergenza", "stretto", "pronto")


def episodi(serie, attivo, gap_s=0.5):
    """serie: [(t, valore, extra)] -> lista di (t0, t1, [extra...]) dei tratti con attivo(valore)."""
    out, cur = [], None
    for t, val, ex in serie:
        if attivo(val):
            if cur and t - cur[1] <= gap_s:
                cur[1] = t; cur[2].append(ex)
            else:
                if cur:
                    out.append(tuple(cur))
                cur = [t, t, [ex]]
    if cur:
        out.append(tuple(cur))
    return out


def sovrapposto(e, altri, marg=1.0):
    return any(a[0] - marg <= e[1] and e[0] <= a[1] + marg for a in altri)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("registro"); ap.add_argument("--rapporto", default=None)
    a = ap.parse_args()
    P = carica(); mondo, pol = Mondo(P), Policy(P)
    s_pol, s_av = [], []
    stati = {}
    for l in open(a.registro):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") not in ("campione",) + LIV_AVOID or r.get("t_ms") is None:
            continue
        t, v = r["t_ms"] / 1000.0, float(r.get("v") or 0.0)
        blobs = [dict(d=b[0], xr0=b[1], xr1=b[2], h=b[3], fonte="stereo") for b in (r.get("blob") or [])]
        o = pol.passo(t, mondo.aggiorna(t, v, blobs, cieco=bool(r.get("cieco"))))
        dmin = min((b["d"] for b in blobs if b["d"] > 0), default=None)
        ex = dict(t=round(t, 2), v_kmh=round(v * 3.6, 1), d=dmin)
        s_pol.append((t, o["stato"], dict(ex, stato=o["stato"], v_ob=o.get("v_obiettivo"), a=o.get("a_voluta"))))
        s_av.append((t, r["cosa"], dict(ex, livello=r["cosa"], motivo=r.get("motivo"))))
        stati[o["stato"]] = stati.get(o["stato"], 0) + 1
    ep_p = episodi(s_pol, lambda s: s != "NORMALE")
    ep_a = episodi(s_av, lambda s: s in LIV_AVOID and s != "pronto")
    em_a = episodi(s_av, lambda s: s == "emergenza")
    solo_a = [e for e in ep_a if not sovrapposto(e, ep_p)]
    solo_p = [e for e in ep_p if not sovrapposto(e, ep_a)]
    em_scop = [e for e in em_a if not sovrapposto(e, [p for p in ep_p if any(x["stato"] in ("EMERGENZA", "STOP")
                                                                           for x in p[2])])]
    def riga(e, chiave):
        xs = e[2]; vmax = max(x["v_kmh"] for x in xs); ds = [x["d"] for x in xs if x["d"] is not None]
        tipi = sorted({x[chiave] for x in xs})
        return f"t {e[0]:.1f}-{e[1]:.1f} s ({e[1] - e[0]:.1f} s), v max {vmax} km/h, ostacolo min {min(ds) if ds else '-'} m, {'/'.join(tipi)}"
    t0 = s_pol[0][0] if s_pol else 0
    # falsi allarmi probabili: la policy vuole fermarsi/frenare ma la bici (guidata da Daniele) andava davvero
    FERMA = ("EMERGENZA", "STOP")
    sec = {"in_moto": 0.0, "policy_ferma_in_moto": 0.0, "avoid_frena_in_moto": 0.0, "policy_decel_in_moto": 0.0, "policy_fuori_normale_in_moto": 0.0}
    for k in range(1, len(s_pol)):
        dt = min(0.5, s_pol[k][0] - s_pol[k - 1][0])
        if s_pol[k][2]["v_kmh"] >= 5.0:
            sec["in_moto"] += dt
            sec["policy_ferma_in_moto"] += dt if s_pol[k][1] in FERMA else 0.0
            sec["avoid_frena_in_moto"] += dt if s_av[k][1] in ("frenata", "emergenza") else 0.0
            # redteam 02/12: conta anche CAUTO e ogni decelerazione chiesta, non solo STOP/EMERGENZA
            sec["policy_decel_in_moto"] += dt if (s_pol[k][2]["a"] or 0) > 0.05 else 0.0
            sec["policy_fuori_normale_in_moto"] += dt if s_pol[k][1] != "NORMALE" else 0.0
    out = [f"# Rigioco policy deterministica su {os.path.basename(a.registro)}", "",
           f"campioni {len(s_pol)}, durata {(s_pol[-1][0] - t0) if s_pol else 0:.0f} s; parametri config/policy_001.json",
           f"stati della policy (campioni): {json.dumps(stati)}", "",
           f"**in moto (>= 5 km/h, guidava Daniele): {sec['in_moto']:.0f} s; la policy avrebbe voluto fermarsi/frenare per "
           f"{sec['policy_ferma_in_moto']:.0f} s ({100 * sec['policy_ferma_in_moto'] / max(1, sec['in_moto']):.0f}%), avoid per "
           f"{sec['avoid_frena_in_moto']:.0f} s ({100 * sec['avoid_frena_in_moto'] / max(1, sec['in_moto']):.0f}%)**", "",
           f"**la policy CHIEDE DECELERAZIONE (qualsiasi stato, anche CAUTO) per {sec['policy_decel_in_moto']:.0f} s "
           f"({100 * sec['policy_decel_in_moto'] / max(1, sec['in_moto']):.0f}%); fuori da NORMALE per {sec['policy_fuori_normale_in_moto']:.0f} s "
           f"({100 * sec['policy_fuori_normale_in_moto'] / max(1, sec['in_moto']):.0f}%)**", "",
           "| | episodi |", "|---|---|",
           f"| avoid (frenata/emergenza/stretto) | {len(ep_a)} |", f"| policy (fuori crociera) | {len(ep_p)} |",
           f"| comuni (+-1 s) | {len(ep_a) - len(solo_a)} |", f"| solo avoid | {len(solo_a)} |", f"| solo policy | {len(solo_p)} |",
           f"| EMERGENZE di avoid | {len(em_a)} |", f"| emergenze avoid senza stop/frenata della policy | {len(em_scop)} |", "",
           "## Emergenze di avoid senza stop della policy (da guardare una per una nel video)"]
    out += [f"- {riga(e, 'motivo')}" for e in em_scop] or ["- nessuna"]
    out += ["", "## Solo avoid"] + ([f"- {riga(e, 'livello')}" for e in solo_a] or ["- nessuno"])
    out += ["", "## Solo policy"] + ([f"- {riga(e, 'stato')}" for e in solo_p] or ["- nessuno"])
    testo = "\n".join(out)
    print(testo)
    if a.rapporto:
        os.makedirs(a.rapporto, exist_ok=True)
        p = os.path.join(a.rapporto, f"rigioco_policy_{os.path.basename(a.registro)[:-6]}.md")
        open(p, "w").write(testo + "\n"); print("->", p)


if __name__ == "__main__":
    main()
