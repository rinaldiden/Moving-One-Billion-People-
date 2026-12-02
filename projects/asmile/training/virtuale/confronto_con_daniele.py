#!/usr/bin/env python3
"""confronto_con_daniele.py — il giro in OMBRA contro quello che ha fatto DANIELE davvero (02/12: "vedere se il piccolino
esegue quello che eseguo io realmente, e se c'e' differenza correggi").

Ingressi: un registro avoid_collision_*.jsonl del giro (stesso orologio t_ms del sensor_hub) e le frenate di Daniele
estratte dai sensori (training/set_manovre/manovre_001.csv: frenata/umano e frenata/stop_umano; NON il limiter).
Per ogni frenata di Daniele nel giro: avoid e policy (rigiocata) volevano frenare fra ANTICIPO_S prima e l'inizio?
Per ogni episodio di frenata della policy / di avoid in moto: Daniele ha frenato entro TOLL_S? se no = frenata in piu'
(da guardare nel video: o la policy vede un pericolo che Daniele ignora, o frena per niente).
INTERVENTI di Daniele (REGOLA 02/12: sempre, anche quando il piccolino comanda): giri dell'interruttore (registro copiato in
/data/logging/switch da ombra_giro) e, quando la macchina comanda, frenate piu' forti del comandato (sensori: servo + decel).
Uscita: tabella markdown su stdout (la mette dopo_il_giro.sh nel rapporto) + json accanto al registro.
Uso: python3 confronto_con_daniele.py <registro_avoid.jsonl>
"""
import csv, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ASM = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ASM, "pi", "autonomous"))
from policy.parametri import carica   # noqa: E402
from policy.mondo import Mondo        # noqa: E402
from policy.stati import Policy       # noqa: E402

ANTICIPO_S, TOLL_S = 2.0, 2.0
MANOVRE = os.path.join(ASM, "training", "set_manovre", "manovre_001.csv")
SENSORI = os.path.join(ASM, "asmile-loggers", "asmile-001", "_sensors", "sensors")
SWITCH = os.path.join(ASM, "asmile-loggers", "asmile-001", "registri_ombra", "switch")
PIU_FORTE_MS2, PIU_FORTE_S = 0.5, 0.5


def interventi(t0, t1, giorni, comandi):
    """i momenti in cui Daniele interviene: giri dell'interruttore; quando la macchina comanda, frenata piu' forte di quella
    comandata (decelerazione misurata > comandata + PIU_FORTE_MS2 per PIU_FORTE_S col servo attivo). -> [(t, tipo, dettaglio)]"""
    import datetime, glob
    out, scarti = [], []
    righe = []
    for f in sorted(glob.glob(os.path.join(SENSORI, "sensors_*.csv"))):
        if giorni and not any(g.replace("-", "") in os.path.basename(f) for g in giorni) and "20261030" not in os.path.basename(f):
            continue
        try:
            for r in csv.DictReader(open(f)):
                try:
                    t = int(r["t_ms"]) / 1000.0
                except (ValueError, TypeError):
                    continue
                if t0 - 5 <= t <= t1 + 5:
                    righe.append((t, r))
                    if len(scarti) < 2000 and r.get("wall"):
                        try:
                            scarti.append(datetime.datetime.fromisoformat(r["wall"]).timestamp() - t)
                        except ValueError:
                            pass
        except OSError:
            continue
    if scarti and os.path.isdir(SWITCH):
        sc = sorted(scarti)[len(scarti) // 2]
        for f in glob.glob(os.path.join(SWITCH, "*.csv")):
            for r in csv.DictReader(open(f)):
                try:
                    t = datetime.datetime.fromisoformat(r["timestamp"]).timestamp() - sc
                except (ValueError, KeyError):
                    continue
                if t0 <= t <= t1:
                    out.append((round(t, 2), "interruttore", f"{r.get('event')} -> {r.get('state')}"))
    if comandi:                                     # solo se qualcosa ha comandato davvero (comanda=true)
        # servo ATTIVO = brake_out_cmd diverso da 'free' (i gradi restano all'ultimo valore anche a pin libero); decelerazione
        # dalla RUOTA con la stessa lettura delle manovre (soglie_dalle_guide.load, SG 1,5 s): il limiter in ombra non la scrive
        sys.path.insert(0, os.path.join(ASM, "training", "eventi"))
        try:
            import soglie_dalle_guide as G
        except ImportError as e:                    # serve pandas/scipy: dopo_il_giro.sh usa l'interprete che li ha
            out.append((t0, "avviso", f"frenate piu' forti non misurate: {e}"))
            return sorted(out)
        import numpy as np
        attivo = {round(t, 2): (r.get("brake_out_cmd") or "free") != "free" for t, r in righe}
        nomi = sorted({os.path.basename(f)[8:-4] for f in glob.glob(os.path.join(SENSORI, "sensors_*.csv"))})
        for nome in nomi:
            try:
                d = G.load(nome, 0.3374)
            except Exception:
                continue
            d = d[(d.t >= t0) & (d.t <= t1)]
            if not len(d):
                continue
            inizio = None
            ct = np.array([c[0] for c in comandi]); ca = np.array([c[1] for c in comandi])
            for t, a in zip(d.t.values, d.a.values):
                k = np.searchsorted(ct, t)
                vic = [j for j in (k - 1, k) if 0 <= j < len(ct) and abs(ct[j] - t) <= 0.3]
                voluto = max(ca[j] for j in vic) if vic else None
                forte = attivo.get(round(t, 2), False) and voluto is not None and -a > voluto + PIU_FORTE_MS2
                if forte and inizio is None:
                    inizio = t
                elif not forte and inizio is not None:
                    if t - inizio >= PIU_FORTE_S:
                        out.append((round(inizio, 2), "frenata_piu_forte", f"{t - inizio:.1f} s oltre il comandato"))
                    inizio = None
    return sorted(out)


def episodi(serie, gap=0.5):
    out, cur = [], None
    for t, on in serie:
        if on and cur is None:
            cur = [t, t]
        elif on:
            cur[1] = t
        elif cur and t - cur[1] > gap:
            out.append(tuple(cur)); cur = None
    if cur:
        out.append(tuple(cur))
    return out


def main():
    reg = sys.argv[1]
    P = carica(); mondo, pol = Mondo(P), Policy(P)
    s_pol, s_av, vel, giorni, comandi = [], [], [], set(), []
    for l in open(reg):
        try:
            r = json.loads(l)
        except ValueError:
            continue
        if r.get("cosa") not in ("campione", "pronto", "frenata", "emergenza", "stretto") or r.get("t_ms") is None:
            continue
        t, v = r["t_ms"] / 1000.0, float(r.get("v") or 0.0)
        if r.get("t_wall"):
            import datetime
            giorni.add(datetime.datetime.fromtimestamp(r["t_wall"]).strftime("%Y-%m-%d"))
        blobs = [dict(d=b[0], xr0=b[1], xr1=b[2], h=b[3], fonte="stereo") for b in (r.get("blob") or [])]
        o = pol.passo(t, mondo.aggiorna(t, v, blobs, cieco=bool(r.get("cieco"))))
        s_pol.append((t, o["stato"] in ("STOP", "EMERGENZA") or (o["a_voluta"] or 0) > 0.05))
        s_av.append((t, r["cosa"] in ("frenata", "emergenza")))
        if r.get("comanda") and (r.get("a_voluta") or 0) > 0:
            comandi.append((t, float(r["a_voluta"])))
        vel.append((t, v))
    if not s_pol:
        print("registro vuoto"); return
    t0, t1 = s_pol[0][0], s_pol[-1][0]
    fren = []
    for r in csv.DictReader(open(MANOVRE)):
        try:
            t = int(float(r["t_ms"])) / 1000.0
        except ValueError:
            continue
        # stesso orologio t_ms ma un altro avvio = un altro giorno: si tiene solo la data del giro (orologio finto del Pi: la
        # data falsa 2026-10-30 compare in tutti e due, quindi resta coerente)
        if r["tipo"] == "frenata" and r["classe"] in ("umano", "stop_umano") and t0 <= t <= t1 and (not giorni or r.get("ora", "")[:10] in giorni):
            fren.append((t, r["classe"], float(r["v0_kmh"] or 0), r.get("ora", "")))
    def vuole(serie, a, b):
        return any(on for t, on in serie if a <= t <= b)
    righe, presi_p, presi_a, mancate = [], 0, 0, []
    for t, cl, v0, ora in fren:
        p, a = vuole(s_pol, t - ANTICIPO_S, t + 0.3), vuole(s_av, t - ANTICIPO_S, t + 0.3)
        presi_p += p; presi_a += a
        if not p:
            mancate.append(round(t, 2))
        righe.append(f"| {ora[11:19] or round(t, 1)} | {cl} | {v0:.1f} | {'si' if p else '**no**'} | {'si' if a else 'no'} |")
    in_moto = lambda a, b: max((v for t, v in vel if a <= t <= b), default=0) >= 5 / 3.6
    def in_piu(serie):
        ep = [e for e in episodi(serie) if in_moto(*e)]
        return ep, [e for e in ep if not any(e[0] - TOLL_S <= t <= e[1] + TOLL_S for t, *_ in fren)]
    ep_p, piu_p = in_piu(s_pol); ep_a, piu_a = in_piu(s_av)
    intv = interventi(t0, t1, giorni, comandi)
    out = dict(registro=os.path.basename(reg), interventi=[dict(t=t, tipo=k, dettaglio=d) for t, k, d in intv], frenate_daniele=len(fren), policy_le_anticipa=presi_p, avoid_le_anticipa=presi_a,
               episodi_policy_in_moto=len(ep_p), policy_in_piu=len(piu_p), episodi_avoid_in_moto=len(ep_a), avoid_in_piu=len(piu_a),
               policy_in_piu_t=[round(e[0], 2) for e in piu_p], policy_mancate_t=mancate, giorni=sorted(giorni),
               nota="t in secondi dell'orologio t_ms del sensor_hub; li legge aggiungi_difficili.py (disaccordi = esempi difficili)")
    json.dump(out, open(reg[:-6] + "_confronto_daniele.json", "w"), indent=1)
    print(f"## Ombra contro Daniele — {os.path.basename(reg)}\n")
    print(f"Frenate di Daniele nel giro: **{len(fren)}**. Le anticipa (entro {ANTICIPO_S:.0f} s prima): policy **{presi_p}**, avoid {presi_a}.")
    print(f"Episodi di frenata in moto: policy {len(ep_p)} (di cui **{len(piu_p)} senza una frenata di Daniele**), avoid {len(ep_a)} ({len(piu_a)} senza).\n")
    if righe:
        print("| ora | tipo | km/h | policy | avoid |\n|---|---|---|---|---|"); print("\n".join(righe))
    print(f"\nInterventi di Daniele: {len(intv)}" + ("" if comandi else " (giro in ombra: conta l'interruttore; 'frenata piu' forte del comandato' vale quando la macchina comanda)"))
    for t, k, d in intv[:30]:
        print(f"- {t:.1f} s: {k} ({d})")
    if piu_p:
        print("\nFrenate in piu' della policy (da guardare nel video, t_ms/1000): " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in piu_p[:30]))


if __name__ == "__main__":
    main()
