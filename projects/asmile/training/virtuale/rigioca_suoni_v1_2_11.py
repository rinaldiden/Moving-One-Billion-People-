"""rigioca_suoni_v1_2_11 — quante volte suonerebbero il TRILLO «ombra» (sensor_hub fermo) e il suono della FRENATA DI EMERGENZA,
prima e dopo la v1.2.11, sui registri veri di #001 (punto 7 e 9 di V1_2_11_DA_FARE.md, lavoro sensori_suoni).

Trillo: GuardiaHub VERA (asmile/velocita.py dell'albero) chiamata ogni 10 ms come il vigile del thread del hub, con le righe del CSV del
hub come le vedeva il Pi (t_hub = ultima riga scritta almeno 3 ms prima). Regola v1.2.10 = l'OMBRA dura >= 1 s; regola v1.2.11 = il BUCO
del hub (eta') arriva a 1 s. "Hub nuovo" = le stesse righe ogni 20 ms senza i buchi I2C (cosi' scrive il hub v1.2.11: prova sul mock
max 25 ms anche con lo stallo da 1 s).
Emergenza: livello mandato da Asmile al limiter (attivo_*.csv del limiter: av_livello per av_seq) -> suoni.EpisodiEmergenza; per ogni
suono: velocita', regola, e se il bip dello sterzo teneva il buzzer in quel momento (sterzo_*.jsonl buzzer_on/off: l'emergenza aspetta
il lock fino a 1,0 s).

Uso:  python3 rigioca_suoni_v1_2_11.py --albero ALBERO_v1_2_11 [--out prove_v1_2_11/sensori_suoni/rigioco_suoni.json]
Solo CPU, pochi secondi.
"""
import argparse
import csv
import json
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
ASM = os.path.abspath(os.path.join(QUI, "..", ".."))
REG = os.path.join(ASM, "asmile-loggers.noindex", "asmile-001")
GIRI = {
    "20261219_1805_v1.2.10_sera": dict(
        dir=os.path.join(REG, "giro_20261219_1805_registri"), t0_video_ms=11961733,
        hub="sensors_20261219_173808.csv", asmile="asmile_20261219_180455.jsonl", attivo="attivo_20261219_180453.csv",
        sterzo="sterzo_20261219_180455.jsonl"),
    "20261219_1446_v1.2.9_giorno": dict(
        dir=os.path.join(REG, "giro_20261219_1446_registri", "raw"), t0_video_ms=None,
        hub="sensors/sensors_20261030_180026_dccc93f6.csv", asmile="asmile/asmile_20261030_180042.jsonl",
        attivo="limiter_v3/attivo_20261030_180035.csv", sterzo="asmile/sterzo_20261030_180042.jsonl"),
}
LATENZA_S = 0.003


def jsonl(p):
    out = []
    for l in open(p, errors="ignore"):
        try:
            out.append(json.loads(l))
        except ValueError:
            pass
    return out


def righe_hub(path, t0, t1):
    t = []
    with open(path, errors="ignore") as f:
        r = csv.reader(f); i = next(r).index("t_ms")
        for c in r:
            try:
                x = int(c[i]) / 1000.0
            except (ValueError, IndexError):
                continue
            if t0 <= x <= t1:
                t.append(x)
    return t


def trilli(V, t_righe, t0, t1):
    """-> dict(episodi_hub, vecchia=[t], nuova=[t], buchi=[s]) con GuardiaHub vera e il vigile a 10 ms."""
    g = V.GuardiaHub()
    soglia = getattr(V, "TRILLO_HUB_S", 1.0)
    trh = getattr(V, "trillo_hub", lambda e, s=soglia: e is not None and e >= s)
    k, n = 0, len(t_righe)
    t = t0; t_hub = None
    ent = None; bip_v = bip_n = False; avvio = True
    out = dict(episodi_hub=[], vecchia=[], nuova=[])
    while t <= t1:
        while k < n and t_righe[k] <= t - LATENZA_S:
            t_hub = t_righe[k]; k += 1
        cambiato = g.passo(t, t_hub)
        if cambiato and g.ombra and not avvio:
            ent, bip_v, bip_n = t, False, False
        if cambiato and not g.ombra:
            if ent is not None:
                out["episodi_hub"].append((round(ent, 3), round(t - ent, 3)))
            ent, avvio = None, False
        if g.ombra and ent is not None:
            if not bip_v and t - ent >= 1.0:
                bip_v = True; out["vecchia"].append(round(ent, 3))
            if not bip_n and trh(g.eta):
                bip_n = True; out["nuova"].append(round(ent, 3))
        t = round(t + 0.01, 6)
    d = [b - a for a, b in zip(t_righe, t_righe[1:])]
    out["buchi_hub_s"] = sorted(round(x, 3) for x in d if x > 0.06)
    return out


def senza_buchi(t_righe):
    """il hub v1.2.11: una riga ogni 20 ms anche dentro i buchi I2C (le colonne IMU/INA vuote, la riga c'e')."""
    out = [t_righe[0]]
    for x in t_righe[1:]:
        while x - out[-1] > 0.03:
            out.append(round(out[-1] + 0.02, 3))
        out.append(x)
    return out


class _Ep:
    """copia di suoni.EpisodiEmergenza (se l'albero non l'ha: v1.2.10)."""
    def __init__(self, fine_s=2.0):
        self.fine_s, self.t_ult, self.n = fine_s, None, 0

    def passo(self, t, livello):
        if livello != "emergenza":
            return False
        nuovo = self.t_ult is None or t - self.t_ult > self.fine_s
        self.t_ult = t
        self.n += nuovo
        return nuovo


def emergenze(S, attivo, sterzo, t0_video):
    ep = (getattr(S, "EpisodiEmergenza", None) or _Ep)()
    seq_prec = None; suoni = []; frame_em = 0
    bip = []                                                         # (t_on, t_off) del bip dello sterzo
    on = None
    for d in jsonl(sterzo):
        if d.get("cosa") == "buzzer_on":
            on = d["t_ms"] / 1000.0
        elif d.get("cosa") == "buzzer_off" and on is not None:
            bip.append((on, d["t_ms"] / 1000.0)); on = None
    for r in csv.DictReader(open(attivo, errors="ignore")):
        if r.get("av_vivo") != "True" or not r.get("av_seq") or r["av_seq"] == seq_prec:
            continue
        seq_prec = r["av_seq"]
        try:
            t = float(r["av_t_ms"]) / 1000.0 if r.get("av_t_ms") else float(r["t"])
        except ValueError:
            continue
        liv = r.get("av_livello") or None
        frame_em += liv == "emergenza"
        if ep.passo(t, liv):
            occ = [b for a, b in bip if a <= t < b]
            suoni.append(dict(t_mono_s=round(t, 3), t_video_s=None if t0_video is None else round(t - t0_video / 1000.0, 1),
                              v_ms=float(r["v"]) if r.get("v") else None, regola=r.get("av_regola"),
                              bip_sterzo_occupato=bool(occ), attesa_s=round(occ[0] - t, 3) if occ else 0.0,
                              ceduto=bool(occ) and occ[0] - t > 1.0))
    return dict(richieste_in_emergenza=frame_em, suoni=len(suoni), suoni_v_sopra_1ms=sum(1 for s in suoni if (s["v_ms"] or 0) > 1.0),
                ceduti_per_bip=sum(1 for s in suoni if s["ceduto"]), dettaglio=suoni)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--albero", default=os.path.expanduser("~/asmile_rilasci/_albero_v1_2_10"))
    ap.add_argument("--out", default=os.path.join(QUI, "prove_v1_2_11", "sensori_suoni", "rigioco_suoni.json"))
    a = ap.parse_args()
    sys.path.insert(0, os.path.join(a.albero, "pi", "autonomous"))
    from asmile import velocita as V, suoni as S
    ris = dict(albero=a.albero, velocita=V.VERSIONE, soglia_trillo_s=getattr(V, "TRILLO_HUB_S", None),
               emergenza_in_suoni="emergenza" in S.PATTERN, giri={})
    for nome, g in GIRI.items():
        js = jsonl(os.path.join(g["dir"], g["asmile"]))
        t0 = js[0]["t_ms_reg"] / 1000.0; t1 = js[-1]["t_ms_reg"] / 1000.0
        reali = [d for d in js if d.get("cosa") == "asmile_ombra" and d.get("entra") and "sensor_hub fermo" in (d.get("motivo") or "")]
        th = righe_hub(os.path.join(g["dir"], g["hub"]), t0 - 5, t1 + 5)
        prima = trilli(V, th, t0, t1)
        dopo = trilli(V, senza_buchi(th), t0, t1)
        em = emergenze(S, os.path.join(g["dir"], g["attivo"]), os.path.join(g["dir"], g["sterzo"]), g["t0_video_ms"])
        tv = (lambda x: round(x - g["t0_video_ms"] / 1000.0, 1)) if g["t0_video_ms"] else (lambda x: round(x, 1))
        ris["giri"][nome] = dict(
            durata_s=round(t1 - t0, 1), righe_hub=len(th), buchi_hub_s=prima["buchi_hub_s"],
            ombra_hub_registro_pi=len(reali), ombra_hub_rigioco=len(prima["episodi_hub"]),
            trillo_regola_v1_2_10_ombra_1s=len(prima["vecchia"]), trillo_regola_v1_2_11_buco_1s=len(prima["nuova"]),
            trillo_hub_nuovo=len(dopo["nuova"]), trillo_hub_nuovo_regola_vecchia=len(dopo["vecchia"]),
            trilli_v1_2_10_t=[tv(x) for x in prima["vecchia"]], trilli_v1_2_11_t=[tv(x) for x in prima["nuova"]],
            durate_ombra_s=[d for _, d in prima["episodi_hub"]], emergenza=em)
        e = ris["giri"][nome]
        print("%s: buchi hub %d, ombra hub %d (registro Pi %d) | trillo v1.2.10 %d, v1.2.11 %d, con hub nuovo %d | emergenza: %d suoni "
              "(%d sopra 1 m/s, %d ceduti al bip) su %d richieste" % (
                  nome, len(e["buchi_hub_s"]), e["ombra_hub_rigioco"], e["ombra_hub_registro_pi"], e["trillo_regola_v1_2_10_ombra_1s"],
                  e["trillo_regola_v1_2_11_buco_1s"], e["trillo_hub_nuovo"], em["suoni"], em["suoni_v_sopra_1ms"], em["ceduti_per_bip"],
                  em["richieste_in_emergenza"]))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(ris, open(a.out, "w"), indent=1, ensure_ascii=False)
    print("->", a.out)


if __name__ == "__main__":
    main()
