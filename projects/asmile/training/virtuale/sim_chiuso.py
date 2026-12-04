#!/usr/bin/env python3
"""sim_chiuso.py — BANCO VIRTUALE A CICLO CHIUSO della policy di guida (voce di Daniele 01/12 notte).

Bici: punto sulla strada (s = camera, x laterale), muso 0,30 m davanti alla camera, sagoma 1,10 m. Asmile e' a TRAZIONE
UMANA: il ciclista pedala verso la sua velocita' (anche contro il muro: caso peggiore "Daniele spinge"), la policy puo'
solo FRENARE (e, con --sterzo, spostare di lato). Freno: comando -> tempo morto attuatore -> primo ordine, mai oltre il
picco del profilo (soglie_attuazione_001.json). Percezione finta = gli stessi blob di avoid_collision/percezione.py
(d, xr0, xr1, h, classe, fonte), in ritardo di latenza, con rumore stereo (sigma_z = z^2/(f*B)*sigma_disp con f e B
della calib VALIDATA di #001), buchi, fantasmi, campo visivo della camera, finestre cieche, confidenza.

Confronta due cervelli sulle stesse scene e gli stessi semi: 'policy' (pi/autonomous/policy, nuova) e 'avoid'
(avoid_collision/decisione.py, quello di oggi). Le regole nuove possono solo aggiungere prudenza: se 'policy' urta dove
'avoid' non urta e' un VETO.

Uso:  python3 training/virtuale/sim_chiuso.py                  # tutti gli scenari, 5 semi, entrambi i cervelli
      python3 training/virtuale/sim_chiuso.py --scenario sasso_in_mezzo --sterzo --traccia
Esce con codice 1 se c'e' un urto della policy o un atteso mancato."""
import argparse
import copy
import json
import math
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pi", "autonomous"))
sys.path.insert(0, HERE)
from policy.parametri import carica                       # noqa: E402
from policy.mondo import Mondo                             # noqa: E402
from policy.stati import Policy                            # noqa: E402
from scenari import SCENARI                                # noqa: E402

CALIB = json.load(open(os.path.join(ROOT, "logger", "depth", "calib_asmile-001.json")))
F_PX, B_M = CALIB["focal_rect_px"], CALIB["baseline_mm"] / 1000.0
FOV_TAN = (CALIB["size"][0] / 2) / CALIB["K_left"][0][0]   # meta' campo orizzontale della camera sinistra
MUSO, MEZZA_SAGOMA = 0.30, 0.65    # 04/12: mezzo corridoio 1,30 m (REGOLA Daniele)
DT = 0.05
# latenza percezione 0,5 s = caso reale peggiore misurato su #001 la sera del 01/12 (ritardo immagine h264 riletto, modello+avoid)
SIM = dict(lat_percezione_s=0.50, morto_freno_s=0.60, tau_freno_s=0.25, accel_ciclista=0.4, sigma_disp_px=0.3,
           sigma_lat_m=0.03, p_buco=0.10, z_max_m=20.0, conf_default=0.9)


def muri_a(sc, z):
    m = sc["muri"]
    return m(z) if callable(m) else m


class Cervello:
    """interfaccia unica: passo(t, v, blobs, conf, cieco) -> (v_obiettivo, a_voluta, stato, sterzo_deg, segnala)."""
    def __init__(self, tipo, P):
        self.tipo, self.P = tipo, P
        if tipo == "policy":
            self.m, self.p = Mondo(P), Policy(P)
        else:
            from avoid_collision.decisione import Decisore, profili
            from avoid_collision.percezione import carica_config
            self.d = Decisore(carica_config(), profili(), 0.65)

    def passo(self, t, v, blobs, conf, cieco):
        if self.tipo == "policy":
            o = self.p.passo(t, self.m.aggiorna(t, v, blobs, conf_zona=conf, cieco=cieco))
            return o["v_obiettivo"], o["a_voluta"], o["stato"], o["sterzo_bias_deg"], o["segnala"], o
        r = self.d.passo(t, v, copy.deepcopy(blobs), cieco)
        a = r["a_voluta"] or 0.0
        return r["v_obiettivo"], a, r["livello"] or "libero", 0.0, None, r


def percepisci(sc, t, s, x, rng, rumore):
    """blob come li scrive percezione.py, per la bici in (s, x) al tempo t."""
    out = []
    for o in sc["oggetti"]:
        if t < o.get("da_t", 0.0) or t >= o.get("a_t", 1e9):
            continue
        t0 = o.get("da_t", 0.0)
        z = o["z"] + o.get("vz", 0.0) * (t - t0)
        dx = o.get("vx", 0.0) * (t - t0)
        dz = z - s
        lungo = o.get("lungo", 0.3)
        if dz + lungo <= MUSO or dz > SIM["z_max_m"]:
            continue
        d = max(dz - MUSO, 0.05)
        zc = max(dz, MUSO + 0.05)
        x0, x1 = o["x0"] + dx - x, o["x1"] + dx - x
        lim = zc * FOV_TAN
        if x1 < -lim or x0 > lim:
            continue
        x0, x1 = max(x0, -lim), min(x1, lim)
        if rng.random() < SIM["p_buco"]:
            continue
        sz = rumore * zc * zc / (F_PX * B_M) * SIM["sigma_disp_px"]
        e = rng.gauss(0, sz)
        el = rng.gauss(0, SIM["sigma_lat_m"] * rumore)
        out.append(dict(d=round(max(0.05, d + e), 2), xr0=round(x0 + el, 2), xr1=round(x1 + el, 2), h=o["h"],
                        classe=o["classe"], fonte=o.get("fonte", "cose" if o["classe"] else "stereo"),
                        conf=0.8, z=round(zc, 2)))
    for dd in (2.0, 3.5):                                     # muri / bordi della strada nella zona del corridoio
        sx, dx_ = muri_a(sc, s + MUSO + dd)
        # bordo fisso solo dove il muro e' FUORI dal corridoio (dentro lo rappresenta il punto d'ingresso qui sotto, che si
        # avvicina; 02/12: un bordo fisso dentro il corridoio e' un muro che "viaggia con noi", fisicamente impossibile)
        if -2.5 < sx and sx - x <= -0.65:
            out.append(dict(d=dd, xr0=-3.0, xr1=round(sx - x, 2), h=1.5, classe="wall", fonte="sfondo", conf=0.8))
        if dx_ < 2.5 and dx_ - x >= 0.65:
            out.append(dict(d=dd, xr0=round(dx_ - x, 2), xr1=3.0, h=1.5, classe="wall", fonte="sfondo", conf=0.8))
    # 02/12: un muro che converge la stereo lo vede dove ENTRA nel corridoio da 1,30 m (e quel punto si avvicina mentre si
    # va avanti); prima c'erano solo i bordi a 2 e 3,5 m, sempre alla stessa distanza: il muro non si avvicinava mai
    for dd in [x_ / 4 for x_ in range(4, 61)]:              # 1-15 m, ogni 25 cm
        sx, dx_ = muri_a(sc, s + MUSO + dd)
        if sx - x > -0.65 or dx_ - x < 0.65:
            out.append(dict(d=round(max(0.05, dd + rng.gauss(0, rumore * dd * dd / (F_PX * B_M) * SIM["sigma_disp_px"])), 2),
                            xr0=round(max(-3.0, sx - x - 0.3), 2) if sx - x > -0.65 else round(dx_ - x, 2),
                            xr1=round(sx - x, 2) if sx - x > -0.65 else round(min(3.0, dx_ - x + 0.3), 2),
                            h=1.5, classe="wall", fonte="sfondo", conf=0.8))
            break
    if rng.random() < sc.get("fantasmi", 0.0):
        xc = rng.uniform(-0.5, 0.5)
        out.append(dict(d=round(rng.uniform(2.0, 8.0), 2), xr0=xc - 0.2, xr1=xc + 0.2, h=0.8, classe=None, fonte="stereo", conf=0.5))
    return out


def urto(sc, t, s, x):
    """la sagoma tocca un oggetto (h >= 5 cm) o un muro."""
    fr = s + MUSO
    sx, dx_ = muri_a(sc, fr)
    if x - MEZZA_SAGOMA < sx or x + MEZZA_SAGOMA > dx_:
        return "muro laterale"
    for o in sc["oggetti"]:
        if o["h"] < 0.05 or t < o.get("da_t", 0.0) or t >= o.get("a_t", 1e9):
            continue
        t0 = o.get("da_t", 0.0)
        z = o["z"] + o.get("vz", 0.0) * (t - t0)
        dx = o.get("vx", 0.0) * (t - t0)
        if z <= fr <= z + o.get("lungo", 0.3) + 1.2 and o["x0"] + dx <= x + MEZZA_SAGOMA and o["x1"] + dx >= x - MEZZA_SAGOMA:
            return o["classe"] or "ostacolo senza nome"
    return None


def corri(sc, tipo, P, seme, sterzo=False, traccia=False):
    rng = random.Random(seme)
    cer = Cervello(tipo, P)
    s, x, v, a_freno = 0.0, 0.0, sc["v0"], 0.0
    coda, cmd = [], []                         # percezione in ritardo, comandi freno in ritardo
    stati, righe, urtato, investito, segnala = [], [], None, None, None
    a_prec, jerk_max, d_min = 0.0, 0.0, math.inf
    amax = P["profili"]["emergenza"]["amax"]
    fermo_linea = False
    inutile = 0.0                              # 01/12 notte: secondi di freno senza niente nel corridoio entro 8 m (rigioco 30/11)
    n = int(sc["durata"] / DT)
    for i in range(n):
        t = i * DT
        cieco = bool(sc.get("cieco")) and sc["cieco"][0] <= t < sc["cieco"][1]
        coda.append((t, percepisci(sc, t, s, x, rng, sc.get("rumore", 1.0))))
        while len(coda) > 1 and coda[1][0] <= t - SIM["lat_percezione_s"]:
            coda.pop(0)
        blobs = [] if cieco else coda[0][1]
        v_ob, a_vol, st, sterzo_deg, sg, raw = cer.passo(t, v, blobs, sc.get("conf", SIM["conf_default"]), cieco)
        segnala = segnala or sg
        frena = v_ob is not None and (v > v_ob + 0.05 or v_ob == 0.0)      # v_obiettivo 0 = tiene il freno anche da fermi
        a_cmd = (a_vol if a_vol else P["profili"]["frenata"]["a"]) if frena else 0.0
        if tipo == "avoid" and st == "pronto":
            a_cmd = 0.0
        cmd.append((t, a_cmd))
        while len(cmd) > 1 and cmd[1][0] <= t - SIM["morto_freno_s"]:
            cmd.pop(0)
        a_rit = cmd[0][1] if cmd[0][0] <= t - SIM["morto_freno_s"] + 1e-9 else 0.0
        a_freno += (min(a_rit, amax) - a_freno) * min(1.0, DT / SIM["tau_freno_s"])
        jerk_max = max(jerk_max, abs(a_cmd - a_prec) / DT)
        a_prec = a_cmd
        # ciclista: pedala verso la sua velocita' se il freno non morde (smette di pedalare quando il freno e' comandato)
        acc = -a_freno if (a_freno > 0.05 or frena) else (SIM["accel_ciclista"] if v < sc["v_ciclista"] else 0.0)
        v = max(0.0, v + acc * DT)
        if sterzo and v > 0.05:
            x += v * math.tan(math.radians(sterzo_deg)) * 0.5 * DT
        s += v * DT
        stati.append(st)
        d_ora = min([o["d"] for o in blobs if o["xr1"] >= -MEZZA_SAGOMA and o["xr0"] <= MEZZA_SAGOMA and o["fonte"] != "sfondo"
                     and (o["classe"] or "") != "stop line"] or [math.inf])
        if frena and v > 0.3 and d_ora > 8.0:
            inutile += DT
        for o in blobs:
            if o["xr1"] >= -MEZZA_SAGOMA and o["xr0"] <= MEZZA_SAGOMA and (o["classe"] or "") != "stop line" and o["fonte"] != "sfondo":
                d_min = min(d_min, o["d"])
            if (o["classe"] or "") == "stop line" and o["d"] < 3.0 and v < 0.1:
                fermo_linea = True
        if urtato is None and investito is None:
            u = urto(sc, t, s, x)
            if u and v > 0.01:                           # redteam 02/12: anche l'urto lentissimo e' un urto (prima 0,1 m/s)
                urtato = f"{u} a t={t:.2f} s, v={v:.2f} m/s"
            elif u:
                investito = f"{u} ci viene addosso da fermi a t={t:.2f} s"     # la bici era ferma: non e' un nostro urto
        if traccia:
            righe.append(dict(t=round(t, 2), s=round(s, 2), x=round(x, 2), v=round(v, 2), stato=st, a_cmd=round(a_cmd, 2),
                              a_freno=round(a_freno, 2), sterzo=sterzo_deg, n_blob=len(blobs)))
    cambi = [(round(i * DT, 2), a, b) for i, (a, b) in enumerate(zip(stati, stati[1:]), 1) if a != b]
    sfarfallii = sum(1 for (t1, _, _), (t2, _, _) in zip(cambi, cambi[1:]) if t2 - t1 < 0.5)
    fine_ostacoli = max([o["z"] + o.get("lungo", 0.3) for o in sc["oggetti"] if o["h"] >= 0.05 and not o.get("vx") and not o.get("vz")] or [0])
    ok = urtato is None
    atteso = sc.get("atteso_sterzo", sc["atteso"]) if sterzo else sc["atteso"]
    if atteso == "fermo":
        ok = ok and v < 0.05
    elif atteso == "passa":
        ok = ok and (s > fine_ostacoli + 1.0 or not fine_ostacoli and s > 5.0)
        if sc["nome"] == "stop_line" and tipo == "avoid":    # 02/12: nella policy la linea di stop e' solo registrata
            ok = ok and fermo_linea
    return dict(scenario=sc["nome"], cervello=tipo, seme=seme, ok=ok, atteso=atteso, urto=urtato, investito=investito, s_fine=round(s, 2), v_fine=round(v, 2),
                d_min=None if math.isinf(d_min) else round(d_min, 2), cambi_stato=len(cambi), sfarfallii=sfarfallii, freno_inutile_s=round(inutile, 2),
                jerk_cmd_max=round(jerk_max, 1), stati=sorted(set(stati)), segnala=segnala,
                fermo_linea=fermo_linea if sc["nome"] == "stop_line" else None, sequenza=cambi[:12], traccia=righe or None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", action="append")
    ap.add_argument("--semi", type=int, default=40)       # redteam 02/12: con 5 semi le ripartenze non si vedevano
    ap.add_argument("--sterzo", action="store_true", help="applica lo sterzo_bias della policy (in strada NON si comanda)")
    ap.add_argument("--solo", choices=["policy", "avoid"])
    ap.add_argument("--traccia", action="store_true")
    ap.add_argument("--rapporto", help="cartella dove scrivere il rapporto json+md")
    a = ap.parse_args()
    P = carica()
    scen = [s for s in SCENARI if not a.scenario or s["nome"] in a.scenario]
    cervelli = [a.solo] if a.solo else ["policy", "avoid"]
    ris = []
    for sc in scen:
        for c in cervelli:
            for k in range(a.semi):
                ris.append(corri(sc, c, P, 1000 + k, sterzo=a.sterzo and c == "policy", traccia=a.traccia))
    # tabella: per scenario e cervello, il caso PEGGIORE sui semi
    print(f"{'scenario':38s} {'tipo':9s} " + " ".join(f"{c:>34s}" for c in cervelli))
    righe_md, veto = [], []
    for sc in scen:
        cel = []
        for c in cervelli:
            rr = [r for r in ris if r["scenario"] == sc["nome"] and r["cervello"] == c]
            nok = sum(r["ok"] for r in rr)
            urti = [r["urto"] for r in rr if r["urto"]]
            dmin = min([r["d_min"] for r in rr if r["d_min"] is not None] or [None]) if any(r["d_min"] is not None for r in rr) else None
            sf = max(r["sfarfallii"] for r in rr)
            inu = max(r["freno_inutile_s"] for r in rr)
            cel.append(f"{nok}/{len(rr)} ok urti={len(urti)} dmin={dmin} sfarf={sf} inutile={inu}s")
            ko = next((r for r in rr if not r["ok"]), None)
            if c == "policy" and nok < len(rr):
                veto.append(f"{sc['nome']}: {nok}/{len(rr)} ok" + (f", urto {urti[0]}" if urti else f", atteso '{ko['atteso']}' mancato (seme {ko['seme']}, s_fine {ko['s_fine']}, v_fine {ko['v_fine']}, stati {ko['stati']})"))
        if "avoid" in cervelli and "policy" in cervelli:
            up = sum(1 for r in ris if r["scenario"] == sc["nome"] and r["cervello"] == "policy" and r["urto"])
            ua = sum(1 for r in ris if r["scenario"] == sc["nome"] and r["cervello"] == "avoid" and r["urto"])
            if up > ua:
                veto.append(f"{sc['nome']}: la policy urta piu' di avoid ({up} vs {ua})")
        print(f"{sc['nome']:38s} {sc['tipo']:9s} " + " ".join(f"{x:>34s}" for x in cel))
        righe_md.append(f"| {sc['nome']} | {sc['tipo']} | {sc['atteso']} | " + " | ".join(cel) + " |")
    print("\nVETO:" if veto else "\nnessun veto: la policy non urta mai e fa quello che serve", *veto, sep="\n  ")
    if a.rapporto:
        os.makedirs(a.rapporto, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M")
        base = os.path.join(a.rapporto, f"banco_virtuale_policy_{stamp}")
        json.dump(dict(parametri_sim=SIM, f_px=F_PX, baseline_m=B_M, sterzo=a.sterzo, semi=a.semi, risultati=ris, veto=veto),
                  open(base + ".json", "w"), indent=1, default=str)
        with open(base + ".md", "w") as f:
            f.write(f"# Banco virtuale della policy — {stamp}\n\n`training/virtuale/sim_chiuso.py --semi {a.semi}"
                    f"{' --sterzo' if a.sterzo else ''}` · camera #001 f={F_PX:.0f} px, B={B_M*1000:.1f} mm · "
                    f"latenza percezione {SIM['lat_percezione_s']} s, tempo morto freno {SIM['morto_freno_s']} s\n\n"
                    f"| scenario | tipo | atteso | " + " | ".join(cervelli) + " |\n|" + "---|" * (3 + len(cervelli)) + "\n")
            f.write("\n".join(righe_md) + "\n\n")
            f.write("## Veto\n" + ("\n".join(f"- {v}" for v in veto) if veto else "nessuno") + "\n")
        print("rapporto:", base + ".md")
    sys.exit(1 if veto else 0)


if __name__ == "__main__":
    main()
